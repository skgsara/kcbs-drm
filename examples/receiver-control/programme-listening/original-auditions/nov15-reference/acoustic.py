"""Compare sealed IQ listening output with independent recordings on a fixed clock."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import convolve1d
from scipy.signal import correlate
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
FIELD = ROOT / "work/dec02-spectrum"
OUT = FIELD / "original-nov15-comparison"
ARCHIVE = FIELD / "original-nov15-reference"
REGISTER = "a7b2f325e89f4725684669144fc6815ce4db11b61c1f2f33cdb63332aee56363"
EDGES = (100, 220, 400, 700, 1100, 1700, 2700, 4000)
STEP = .05


def digest(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def record(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def features(y, rate, received=None):
    """Return seven log-band levels on the original physical sample clock."""
    hop = round(STEP * rate)
    n = round(.08 * rate)
    windows = np.lib.stride_tricks.sliding_window_view(y, n)[::hop]
    starts = hop * np.arange(len(windows))
    good = np.ones(len(starts), dtype=bool)
    if received is not None:
        missing = np.r_[0, np.cumsum(~received)]
        first = starts * 50 // rate
        last = (starts + n - 1) * 50 // rate
        good = missing[last + 1] == missing[first]
    bins = np.fft.rfftfreq(n, 1/rate)
    indices = np.searchsorted(bins, EDGES)
    levels = np.empty((len(windows), len(EDGES)-1))
    taper = np.hanning(n)
    for a in range(0, len(windows), 2048):
        piece = windows[a:a+2048]
        power = abs(np.fft.rfft(piece * taper))**2
        for band, (lo, hi) in enumerate(zip(indices, indices[1:])):
            levels[a:a+len(piece), band] = np.log(np.maximum(power[:, lo:hi].sum(1), 1e-16))
    kernel = np.ones(21)
    count = convolve1d(good.astype(float), kernel, mode="constant")
    total = convolve1d(levels * good[:, None], kernel, axis=0, mode="constant")
    valid = good & (count >= 11)
    centered = levels - total / np.maximum(count, 1)[:, None]
    centered[~valid] = 0
    return centered, valid, .04 + starts/rate


def mask_for(item):
    mask = np.zeros(item["timeline_slots"], dtype=bool)
    for lo, length in item["received_ranges"]:
        mask[lo:lo + length] = True
    return mask


def freeze():
    run = FIELD / "broadcast-prosody/current-3205"
    receipt = json.loads((run / "report.json").read_bytes())
    prior = json.loads((HERE.parent / "current/replays.json").read_bytes())["3205"]
    assert digest(run / "report.json") == prior["report_sha256"]
    iq = ROOT / "work/captures" / prior["excerpt"]["source_iq_name"]
    assert digest(iq) == receipt["iq_sha256"] == prior["iq"]
    mask = mask_for(receipt["music"]["files"][0])
    assert int(mask.sum()) == 8368
    values = {"word_mask": mask}
    waves = {}
    for key in ("speech", "music"):
        item, = receipt[key]["files"]
        path = run / item["file"]
        pcm, rate = sf.read(path, dtype="int16")
        assert digest(path) == item["sha256"] == prior["whole_wavs"][key]["wav_sha256"]
        assert not np.any(pcm.reshape(len(mask), -1)[~mask])
        assert sha256(pcm.tobytes()).hexdigest() == prior["whole_wavs"][key]["signed_pcm_sha256"]
        levels, good, times = features(pcm/32768., rate, mask)
        assert "times" not in values or np.array_equal(times, values["times"])
        values.update({key: levels, "times": times, "eligible": good})
        waves[key] = {"wav": digest(path), "profile": receipt[key]["profile"],
                      "projection": receipt[key]["projection_sha256"]}
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "queries.npz"
    np.savez_compressed(path, **values)
    record(HERE / "query.json", dict(protocol=REGISTER, archive=digest(path), iq=digest(iq),
           first_native_word=item["first_native_tick"]*20+item["first_slot"], seconds=len(mask)/50,
           received_words=int(mask.sum()), eligible_duration=float(good.sum()*STEP),
           even_odd_seconds=[float((good & ((times//10)%2 == p)).sum()*STEP) for p in (0,1)],
           band_edges=EDGES, feature_window_seconds=.08, step_seconds=STEP, waves=waves))


def scores(reference, query, mask):
    """Pearson across the same supported samples at every clock, then average bands."""
    if len(reference) < len(query):
        raise ValueError("Reference too short")
    m = mask.astype(float)
    selected = query[mask]
    x = (query - selected.mean(axis=0)) * m[:, None]
    parts = []
    for b, r in enumerate(reference.T):
        xy = correlate(r, x[:, b], mode="valid", method="fft")
        rsum = correlate(r, m, mode="valid", method="fft")
        rsq = correlate(r*r, m, mode="valid", method="fft")
        variance = np.maximum(0, rsq-rsum**2 / len(selected))
        denominator = np.sqrt(variance * np.dot(x[:, b], x[:, b]))
        parts.append(np.divide(xy, denominator, out=np.zeros_like(xy), where=denominator > 1e-10))
    return np.mean(parts, axis=0)


def placements(reference, q):
    even = (q["times"] // 10) % 2 == 0
    masks = [q["eligible"] & phase for phase in (even, ~even)]
    levels, good, _ = features(*reference)
    assert np.all(good)
    music = [scores(levels, q["music"], m) for m in masks]
    idx = int(music[0].argmax())
    positions = np.arange(len(music[0]))
    independent = [int(s.argmax()) for s in music]
    excluded = abs(positions - idx) * STEP >= 5
    def row(s):
        j = int(np.flatnonzero(excluded)[s[excluded].argmax()])
        return dict(at_selected=float(s[idx]), best=float(s.max()), best_s=int(s.argmax())*STEP,
                    displaced_best=float(s[j]), displaced_s=j*STEP, margin=float(s[idx]-s[j]))
    result = dict(discovery_s=idx*STEP, support_s=[float(m.sum()*STEP) for m in masks],
                  music=[row(s) for s in music])
    # Check the fast search by direct Pearson at discovery and independent validation.
    for mask, tests, j in zip(masks, music, independent):
        for i in {idx, j}:
            direct = np.mean([np.corrcoef(x, y)[0, 1] for x, y in zip(
                q["music"][mask].T, levels[i:i+len(mask)][mask].T)])
            np.testing.assert_allclose(tests[i], direct, atol=1e-8)
    if "speech" in q:
        result["speech"] = [row(scores(levels, q["speech"], m)) for m in masks]
    result["passes_scores_and_clock"] = bool(abs(independent[1]-idx)*STEP <= .25
        and all(r["at_selected"] >= .25 and r["margin"] >= .05 for r in result["music"]))
    return result


def load_audio(path):
    y, rate = sf.read(path, always_2d=True)
    return y.mean(axis=1), rate


def control():
    pins = {"170940": "5e328208aba100fa72ccf8a752cd02c034fb6154b651ffd168e596212fca6e18",
            "173139": "201767fd7f877f1561dea1c0a0794fbe331fca0eb1cdbf674445fc95ec7cf7be"}
    run = FIELD / "percussion/half-hop/duet-production"
    item, = json.loads((run/"report.json").read_bytes())["files"]
    wave = run / item["file"]
    assert digest(wave) == item["sha256"] == "1880a697fd03507e540ee16cde1030d99b805b4ae64f3d4034577bc8f3ce97f9"
    y, rate = load_audio(wave)
    mask = mask_for(item)[1000:3000]
    f, m, t = features(y[20*rate:60*rate], rate, mask)
    results = {}
    for key, pin in pins.items():
        path = FIELD / "nov19-received-period/reference" / (key+"-audio.wav")
        assert digest(path) == pin
        results[key] = placements(load_audio(path), {"music": f, "eligible": m, "times": t})
    correct, wrong = results["170940"], results["173139"]
    passed = correct["passes_scores_and_clock"] and abs(correct["discovery_s"]-3.96) <= .25 and (
        correct["music"][0]["at_selected"] > wrong["music"][0]["at_selected"] + .05)
    record(HERE / "control.json", dict(queries=digest(HERE/"query.json"), source=digest(wave),
           reference_sha256=pins, expected_s=3.96, duration=40, results=results, passed=bool(passed)))


def evaluate():
    seal = json.loads((HERE/"query.json").read_bytes())
    assert digest(OUT/"queries.npz") == seal["archive"]
    ctrl = json.loads((HERE/"control.json").read_bytes())
    sets = {"filename": ("utc","kst"), "hourly_sensitivity": ("utc-hourly","kst-hourly")}
    with np.load(OUT/"queries.npz", allow_pickle=False) as q:
        result = {}
        for group, names in sets.items():
            tracks = {}
            for name in names:
                path = ARCHIVE/(name+"-12000-mono.wav")
                tracks[name] = placements(load_audio(path), q)
                tracks[name]["wav"] = digest(path)
            winner = max(names, key=lambda k:tracks[k]["music"][0]["at_selected"])
            r = tracks[winner]
            passes = ctrl["passed"] and r["passes_scores_and_clock"] and min(r["support_s"]) >= 40
            result[group] = dict(tracks=tracks, selected=winner, passes=bool(passes))
    record(HERE/"acoustic-results.json", dict(protocol=REGISTER, query=digest(HERE/"query.json"),
           code=digest(Path(__file__)), control=digest(HERE/"control.json"), results=result))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("freeze","control","evaluate"))
    assert digest(HERE/"comparison-protocol.md") == REGISTER
    {"freeze": freeze, "control": control, "evaluate": evaluate}[p.parse_args().stage]()
