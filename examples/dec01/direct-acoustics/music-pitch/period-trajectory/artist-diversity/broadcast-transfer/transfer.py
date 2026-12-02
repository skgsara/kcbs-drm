"""Forecast at native reception times, then score the registered intervals offline."""
import argparse
import json
from math import gcd
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "physical-switch"))
import hybrid
from estimate_kcbs_speech import observed

r = hybrid.r
BASE = r.BASE
OUT = r.WORK / "broadcast-transfer"
REGISTER = "9cedc27ad55b8da2576f0df12ac2c480f14c42bb65c046b6683c9e8ebab5e7c7"
SWITCH = "c46ab184fca8e87517d846b660a00351e169cf586d2dc8235795c7b4e12e607c"
ARMS = ("deployed", "diverse", "hybrid")
SOURCES = {
    "3205": (r.ROOT / "work/dec01-iq/nov27-research/rf-3205/transport/direct-slots.npz",
             "14278c29def1ddaaf3a56a9e9b3ba6c6751873c444c4f3cc88aa11880ef3ff06"),
    "duet": (BASE / "nov19-received-period/170940/diversity/transport/direct-slots.npz",
             "9bb9ce39101017af2f932b9b9bead99be3fece59f7994e111e3827ae5516f17d"),
}
WINDOWS = {"early": ("3205", 2631293280, 120, 124.8531875)}
WINDOWS.update({f"duet-{s}": ("duet", 2597250360 + s * 50, 500, s - 16.04)
                for s in (20, 30, 40, 50)})


def forecast():
    OUT.mkdir(parents=True, exist_ok=False)
    assets = hybrid.load()
    manifest = {}
    for key, (path, pin) in SOURCES.items():
        coords, words = observed(r.checked(path, pin))
        sections = np.split(np.arange(len(coords)), np.flatnonzero(np.diff(coords) != 1) + 1)
        records = {}
        for idx in sections:
            run = words[idx]
            states = hybrid.sequences(run, assets[2], assets[4])
            coarse = np.concatenate(list(hybrid.artist.refine.iter_run(run, coords[idx], assets[:2])))
            for arm in ARMS:
                audio = np.concatenate(list(hybrid.artist.enhance(run, coarse, r.physical.HZ[states[arm]], assets[3])))
                records.setdefault(arm + "_audio", []).append(audio)
                records.setdefault(arm + "_sequence", []).append(states[arm])
            records.setdefault("support", []).append(states["support"])
        dest = OUT / (key + ".npz")
        np.savez_compressed(dest, coords=coords, **{k: np.concatenate(v) for k, v in records.items()})
        manifest[key] = dict(source=pin, forecast=r.digest(dest), runs=len(sections), words=len(coords))
    r.write(OUT / "forecasts.json", dict(protocol=REGISTER, switch=SWITCH, script=r.digest(Path(__file__)), sources=manifest))


def target_audio(key):
    from scipy.signal import resample_poly
    import soundfile as sf
    if key == "duet":
        path = BASE / "nov19-received-period/reference/170940-audio.wav"
        pin = "5e328208aba100fa72ccf8a752cd02c034fb6154b651ffd168e596212fca6e18"
    else:
        path = BASE / "music-period-trajectory/performance/track01.flac"
        pin = r.read(path.parent / "results.json", "c475b01f11c58e4610224dcd9289c4e050770ad88fecee869413eb4e8d2aa212")["cd_sha256"]
    y, fs = sf.read(r.checked(path, pin), always_2d=True)
    d = gcd(fs, 32000)
    return resample_poly(y.mean(axis=1) * 32768, 32000 // d, fs // d), pin


def periods_for_received(pcm, coordinates, periods):
    hz = np.zeros(len(coordinates))
    for idx in np.split(np.arange(len(coordinates)), np.flatnonzero(np.diff(coordinates) != 1) + 1):
        hz[idx] = periods(pcm[idx].ravel(), 32000)[0]
    return hz


def score():
    from evaluate import ANCHOR, active, full_distance, periods, spectra
    receipt = json.loads((OUT / "forecasts.json").read_bytes())
    if receipt["protocol"] != REGISTER or receipt["switch"] != SWITCH:
        raise ValueError("Forecast provenance changed")
    for k, row in receipt["sources"].items():
        r.checked(OUT / (k + ".npz"), row["forecast"])
    rows, references, totals = {}, {}, {}
    for key in SOURCES:
        ref, references[key] = target_audio(key)
        with np.load(OUT / (key + ".npz"), allow_pickle=False) as src:
            coords = src["coords"]
            signed = {k: src[k + "_audio"] for k in ARMS}
            heard = {k: periods_for_received(v, coords, periods) for k, v in signed.items()}
            interior = np.r_[False, np.diff(coords) == 1] & np.r_[np.diff(coords) == 1, False]
            for name, (source, start, n, seconds) in WINDOWS.items():
                if key != source:
                    continue
                ix = np.flatnonzero((coords >= start) & (coords < start + n) & interior)
                j = coords[ix] - start
                results = {}
                for lag in (0, 2):
                    sample = round((seconds + lag) * 32000)
                    truth = ref[sample:sample+n*640].reshape(n,640)
                    target, strength, rms = periods(truth.ravel(), 32000)
                    good = (strength[j] >= .55) & (rms[j] > rms.max() * 10**(-50/20))
                    use = active(truth.ravel())[j]
                    base_spec = spectra(signed["deployed"][ix].ravel())[use][:, ANCHOR]
                    ref_spec = spectra(truth[j].ravel())[use][:, ANCHOR]
                    gain = float(np.sqrt(np.sum(base_spec**2) / np.sum(ref_spec**2)))
                    arms = {}
                    for arm in ARMS:
                        estimates = {"signed": heard[arm][ix], "sequence": r.physical.HZ[src[arm + "_sequence"][ix]]}
                        measures = {}
                        for output, hz in estimates.items():
                            errors = np.full(np.sum(good), np.inf)
                            measurable = hz[good] > 0
                            errors[measurable] = np.abs(1200*np.log2(hz[good][measurable] / target[j][good][measurable]))
                            measures[output] = dict(hits=int(np.sum(errors<=100)), finite=int(measurable.sum()),
                                                    median_absolute_cents=float(np.median(errors[measurable])) if measurable.any() else None)
                            totals.setdefault((key, lag, arm, output), []).extend(errors.tolist())
                        arms[arm] = dict(full_db=full_distance(signed[arm][ix].ravel(), truth[j].ravel()*gain, use), **measures)
                    results[str(lag)] = dict(eligible=int(good.sum()), gain=gain, spectral_words=int(use.sum()), arms=arms)
                rows[name] = dict(native=start, total=n, received_interiors=len(ix), reference_s=seconds, shift_seconds=results)
    pooled = {}
    for (key, lag, arm, output), errors in totals.items():
        arr = np.array(errors)
        pooled.setdefault(key, {}).setdefault(str(lag), {}).setdefault(arm, {})[output] = dict(
            hits=int(np.sum(arr<=100)), total=len(arr), median_absolute_cents=float(np.median(arr[np.isfinite(arr)])))
    passed = {key: pooled[key]["0"]["hybrid"]["signed"]["hits"] - pooled[key]["0"]["deployed"]["signed"]["hits"] for key in SOURCES}
    r.write(OUT / "results.json", dict(protocol=REGISTER, forecast_manifest=r.digest(OUT/"forecasts.json"), references=references,
            windows=rows, pooled=pooled, signed_hit_change=passed, both_broadcasts_pass=min(passed.values())>=0 and max(passed.values())>0))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["forecast", "score"])
    args = p.parse_args()
    r.checked(HERE / "protocol.md", REGISTER)
    r.checked(Path(hybrid.__file__), SWITCH)
    with threadpool_limits(1):
        {"forecast":forecast, "score":score}[args.stage]()
