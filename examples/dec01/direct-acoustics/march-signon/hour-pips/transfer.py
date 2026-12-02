"""Check a four-event time signal before passing the proposed test to off-air audio."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy import signal


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT / "examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity"))
import artist_runtime

RATE = 32000
HOP = RATE // 50
FREQUENCIES = (150, 275, 400, 475, 550, 625, 700, 825, 950)
VISIBLE = np.arange(33) % 3 != 1
PROTOCOL = "431b6e617d7deb70b10efb371c5f648e3c4b288a5138a98ed30fd175360abebb"


def digest(data):
    return sha256(data).hexdigest()


def generate():
    rng = np.random.default_rng(2026120711)
    labels = rng.permutation([550, 550, 550, *FREQUENCIES])
    wave = rng.normal(0, 32767 * 10 ** (-42 / 20), len(labels) * 10 * RATE)
    for i, hz in enumerate(labels):
        amp = 32767 * 10 ** ((-12 - 4 * (i % 4)) / 20)
        for j in range(4):
            length = round(RATE * (0.2 if j < 3 else 2))
            tone = np.sin(2 * np.pi * hz * (1 if j < 3 else 2) * np.arange(length) / RATE + rng.uniform(0, 2*np.pi))
            taper = .5 - .5 * np.cos(np.linspace(0, np.pi, round(.005 * RATE)))
            tone[:len(taper)] *= taper
            tone[-len(taper):] *= taper[::-1]
            start = (i * 10 + 2 + j) * RATE
            wave[start:start+length] += amp * tone
    return np.rint(wave).astype("<i2"), labels


def stock_estimate(work, encoder, original):
    source, stream = work / "authored.pcm", work / "authored.192"
    source.write_bytes(original.tobytes())
    subprocess.run([encoder, "-q", "-max_band", "SWB", "13200", "32", source, stream],
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
    raw = np.fromfile(stream, "<u2").reshape(-1, 266)
    n = len(original) // HOP
    if len(raw) not in (n, n+1) or not (raw[:, :2] == [0x6b21, 264]).all():
        raise ValueError("Unrecognized authored stock stream")
    known = raw[:n, 2:][:, np.repeat(VISIBLE, 8)]
    if not np.isin(known, [0x7f, 0x81]).all():
        raise ValueError("Invalid directly carried authored bits")
    words = np.zeros((n, 33), dtype=np.uint8)
    words[:, VISIBLE] = np.packbits(known == 0x81, axis=1)
    models = (artist_runtime.refine.baseline.load_model(), artist_runtime.model(), artist_runtime.bass_models())
    native = np.arange(880000, 880000 + n, dtype=np.int64)
    synth = np.concatenate(list(artist_runtime.synthesize(words, native, models))).ravel()
    if len(synth) != len(original):
        raise ValueError("Truncated receiver estimate")
    (work / "music.pcm").write_bytes(synth.astype("<i2").tobytes())
    return synth, digest(words[:, VISIBLE].tobytes()), len(raw)


def powers(wave):
    n = 4 * HOP
    # Pad for a time axis with window-center zero on the first sample.
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(wave, (n//2, n//2)), n)[::HOP]
    fft_freq = np.fft.rfftfreq(n, 1 / RATE)
    centers = sorted(set([*FREQUENCIES, *(2*f for f in FREQUENCIES)]))
    uses = {}
    for freq in centers:
        target = np.abs(fft_freq - freq) <= 25
        shoulder = (np.abs(fft_freq - (freq-75)) <= 25) | (np.abs(fft_freq - (freq+75)) <= 25)
        uses[freq] = target, shoulder
    series = {f: [] for f in centers}
    for off in range(0, len(frames), 800):
        fft = np.fft.rfft(frames[off:off+800] * signal.windows.hann(n, sym=False), axis=1)
        energy = np.abs(fft * (2 / n)) ** 2 + 1
        for f, (target, shoulder) in uses.items():
            ratio = 10 * np.log10(energy[:, target].sum(axis=1) / (.5 * energy[:, shoulder].sum(axis=1)))
            series[f].append(ratio)
    return {key: np.r_[0., np.cumsum(np.concatenate(values))] for key, values in series.items()}


def scores(series, hz, finals, spacing=50):
    finals = np.asarray(finals, dtype=int)
    values = np.zeros(finals.shape, float)
    for j in range(4):
        onset = finals - (3-j) * spacing
        lo, hi = (2, 8) if j < 3 else (10, 90)
        cum = series[hz if j < 3 else 2*hz]
        mean = (cum[onset+hi] - cum[onset+lo]) / (hi-lo)
        values += np.clip(mean, -30, 30) / 4
    return values


def local(series, hz, center, spacing=50):
    return float(max(scores(series, hz, np.arange(center-2, center+3), spacing)))


def row(series, hz, center, wrong):
    fixed = local(series, hz, center)
    frequencies = {f: local(series, f, center) for f in FREQUENCIES}
    false_cadence = [local(series, hz, center, s) for s in (30, 70)]
    off_time = max(local(series, hz, q) for q in wrong)
    predicted = max(frequencies, key=frequencies.get)
    alt_freq = max(v for f, v in frequencies.items() if f != hz)
    return dict(hz=int(hz), final_seconds=center/50, score_db=fixed,
                highest_alternative_frequency_score_db=alt_freq, strongest_frequency_hz=predicted,
                max_false_cadence_score_db=max(false_cadence), max_wrong_clock_score_db=off_time,
                passed=fixed>max(0, alt_freq, max(false_cadence), off_time))


def synthetic(wave, labels):
    series = powers(wave)
    rows = []
    for i, hz in enumerate(labels):
        base = i*500
        center = base + 250
        wrong = [base+j for j in range(152, 399) if abs(j-250) >= 20]
        rows.append(row(series, hz, center, wrong))
    positives = sum(r["passed"] for r in rows if r["hz"] == 550)
    others = sum(r["passed"] for r in rows if r["hz"] != 550)
    false_550 = sum(r["strongest_frequency_hz"] == 550 for r in rows if r["hz"] != 550)
    return dict(rows=rows, passing_550=positives, passing_other=others, false_550=false_550)


def references(folder):
    receipt = json.loads((HERE.parent / "reference/templates.json").read_text())
    results = {}
    for name, time in (("williams", 88.76), ("reiff",145.05)):
        info = receipt["sources"][name]
        path = folder / info["file"]
        if digest(path.read_bytes()) != info["sha256"]:
            raise ValueError("Changed source " + name)
        clip_start = int(time) - 9
        output = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", str(path),
                    "-ss", str(clip_start), "-t", "20", "-map", "0:a:0", "-ar", str(RATE), "-ac", "1", "-f", "s16le", "pipe:1"],
                    stderr=subprocess.DEVNULL)
        center = round(50 * (time - clip_start))
        data = powers(np.frombuffer(output, "<i2"))
        item = row(data, 550, center, [center+delta for delta in (-250, -100, 100, 250)])
        item.update(reference_clock_seconds=time, decoded_window_start_seconds=clip_start, sha256=info["sha256"])
        results[name] = item
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scratch",type=Path)
    p.add_argument("references",type=Path)
    p.add_argument("output",type=Path)
    a = p.parse_args()
    if digest((HERE/"protocol.md").read_bytes()) != PROTOCOL:
        raise ValueError("Registration changed")
    a.scratch.mkdir(parents=True,exist_ok=False)
    raw, labels = generate()
    enc = ROOT / "work/evs_gcc_independent/EVS_cod"
    synth, visible_hash, stock_words = stock_estimate(a.scratch, enc, raw)
    measurements = {k:synthetic(v, labels) for k,v in (("source",raw),("projected_music",synth))}
    arch = references(a.references)
    c, r = measurements["source"], measurements["projected_music"]
    gates = dict(source=c["passing_550"]+c["passing_other"] == len(labels),
                 independent_archives=all(i["passed"] for i in arch.values()),
                 receiver=r["passing_550"]>=3 and r["passing_other"]>=6 and r["false_550"]<=1)
    result = dict(protocol_sha256=PROTOCOL, encoder_sha256=digest(enc.read_bytes()), seed=2026120711,
                  stock_frames=stock_words, scored_frames=len(synth)//HOP, projection_bytes_per_frame=22,
                  model_sha256=[artist_runtime.refine.baseline.MODEL_SHA256, artist_runtime.ARTIST_SHA,
                                artist_runtime.BASS_SHA, artist_runtime.PERIOD_SHA],
                  original_pcm_sha256=digest(raw.tobytes()), projection_sha256=visible_hash,
                  music_pcm_sha256=digest(synth.astype("<i2").tobytes()), archives=arch,
                  synthetic=measurements, gates=gates, permits_march_scoring=all(gates.values()))
    with a.output.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    main()
