"""Evaluate the fixed broadcast delay without choosing windows by their waveform score."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.fft import rfft, irfft, next_fast_len
from scipy.signal import hilbert, resample_poly
import soundfile as sf

from freeze import HERE, NATIVE_ORIGIN, PROTOCOL, WAVE, digest, envelope, write_json
from check_pcm import waveform_quality
sys.path.insert(0, str(HERE.parents[4] / "examples/nov28/four-frequency/member-100239"))
from receive_am import SOURCE_SHA256, demod, quality

MANIFEST = "f3eb96c2f89e7ddcf437acb6f9408bcdb043e3baf4848818735096138e3561de"
DELAY = -326
RATE = 12800
RADIUS = RATE//2
LAGS = np.arange(-RADIUS, RADIUS + 1)
FALSE_DELAYS = (abs(LAGS) <= .48 * RATE) & (abs(LAGS - DELAY) >= .02 * RATE)


def pulse_measure(x, modes, y, start, grid):
    """Fixed analytic-envelope score and matched nulls at the same single delay."""
    rng = np.random.default_rng([20261202, 1011, grid])
    scores = np.zeros(200)
    ordered = np.zeros(len(LAGS))
    for piece in np.array_split(np.arange(len(x)), 4):
        words = x[piece]
        count = int(np.any(words, axis=1).sum())
        i = start + 256 * piece[0] - RADIUS
        ref = y[i:i + words.size + 2*RADIUS].astype(np.float32)
        if count < 10 or len(ref) != words.size + 2*RADIUS:
            raise ValueError("insufficient quarter support or comparison extent")
        n = next_fast_len(len(ref))
        spectrum = rfft(ref, n)
        groups = [np.flatnonzero(modes[piece] == mode) for mode in np.unique(modes[piece])]
        order = np.arange(len(piece))
        for draw in range(len(scores)):
            if draw:
                for group in groups:
                    order[group] = rng.permutation(group)
            lag_curve = irfft(spectrum * np.conj(rfft(words[order].ravel(), n)), n)[:len(LAGS)]
            analytic = abs(hilbert(lag_curve / (16*count))) / 4
            scores[draw] += analytic[RADIUS + DELAY]
            if draw == 0:
                ordered += analytic
    return dict(fixed=float(scores[0]), local_shuffle_max=float(scores[1:].max()),
                local_shuffle_q99=float(np.quantile(scores[1:], .99)),
                shuffles_at_least_fixed=int((scores[1:]>=scores[0]).sum()),
                wrong_delay_max=float(ordered[FALSE_DELAYS].max()))


def evaluate(frozen, native, iq, am_path, out):
    if digest(frozen / "manifest.json") != MANIFEST:
        raise ValueError("DRM-only freeze differs")
    meta = json.loads((frozen / "manifest.json").read_text())
    obs = frozen / "observed.npz"
    wav = native / "estimated-speech/estimate-001.wav"
    if (digest(obs) != meta["observed_sha256"] or digest(wav) != WAVE or digest(HERE / "protocol.md") != PROTOCOL
            or digest(am_path) != envelope.pulses.AM or digest(iq) != SOURCE_SHA256):
        raise ValueError("source or reference hash differs")
    with np.load(obs, allow_pickle=False) as data:
        x, modes = data["pulses"], data["modes"]
    samples, rate = sf.read(wav)
    am, ref_rate = sf.read(am_path)
    if (rate, ref_rate, samples.ndim, am.ndim) != (32000,12000,1,1):
        raise ValueError("unexpected sample rate or layout")
    rf = demod(np.fromfile(iq, "<c8"))
    y = envelope.pulses.filtered(resample_poly(am, 16, 15))
    rows = []
    for item in meta["windows"]:
        lo, hi = item["slots"]
        start, end = item["seconds"]
        first = start - 5.26 + DELAY/RATE
        number = (hi-lo)//300
        checks = [quality(rf, first + 6*j) for j in range(number)]
        passed = sum(c["informative"] for c in checks)
        eligible = passed >= (2*number+2)//3
        row = dict(**item, expected_am_seconds=[first, end-5.26+DELAY/RATE],
                   am_quality_windows=number, am_quality_passes=passed, am_quality_eligible=eligible,
                   am_checks=checks)
        if item["pulse_eligible"]:
            row["pulse"] = pulse_measure(x[lo:hi], modes[lo:hi], y, round((start - 5.26)*RATE), item["grid_index"])
        if eligible and item["pulse_eligible"]:
            row["waveform"] = waveform_quality(samples[lo*640:hi*640], am, lo + NATIVE_ORIGIN, NATIVE_ORIGIN, DELAY)
        rows.append(row)
        print(f"grid {item['grid_index']:02}: RF {passed}/{number}, pulses {item['pulse_eligible']}", flush=True)
    eligible = [row for row in rows if "waveform" in row]
    threshold = max((row["pulse"]["local_shuffle_max"] for row in eligible), default=None)
    for row in rows:
        row["fixed_pulse_association"] = bool("waveform" in row and row["pulse"]["fixed"] > max(
            threshold, row["pulse"]["wrong_delay_max"]))
    matched = [row for row in rows if row["fixed_pulse_association"]]
    def total(rs):
        return sum(r["slots"][1]-r["slots"][0] for r in rs)/50
    summary = dict(candidate_intervals=len(rows), candidate_seconds=total(rows),
                   pulse_eligible_seconds=meta["eligible_seconds_before_am"],
                   reference_and_pulse_eligible_intervals=len(eligible),
                   reference_and_pulse_eligible_seconds=total(eligible),
                   validated_intervals=len(matched), validated_seconds=total(matched),
                   validated_ranges_drm_seconds=[r["seconds"] for r in matched],
                   pooled_shuffles=len(eligible)*199, global_null_max=threshold)
    if matched:
        for key in ("fixed","shifted"):
            summary["median_validated_window_estoi_"+key] = float(np.median([r["waveform"][key] for r in matched]))
    write_json(out, dict(protocol_sha256=PROTOCOL, freeze_manifest_sha256=MANIFEST, actual_waveform_sha256=WAVE,
               production_model_sha256=meta["model_sha256"], reference_am_sha256=envelope.pulses.AM,
               raw_am_cf32_sha256=SOURCE_SHA256, scorer_sha256=digest(Path(__file__)),
               waveform_scorer_sha256=digest(HERE/"check_pcm.py"), fixed_offset_seconds=-5.26,
               fixed_additional_samples_12800=DELAY, summary=summary, windows=rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen","native","iq","am","out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    evaluate(args.frozen,args.native,args.iq,args.am,args.out)
