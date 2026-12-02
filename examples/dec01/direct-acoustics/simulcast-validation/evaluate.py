"""Offline scoring of the frozen estimand against the independently received AM."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parents[3] / "examples/nov28/four-frequency/member-100239"
sys.path.insert(0, str(PUBLIC))
import mode_timing as timing
from receive_am import RATE, SOURCE_SHA256, demod, quality, receive

SPECTRA_HASH = "b79ffeed15b86a05a46959bea5314eb81b7fffb5ae9952aaafd393402c8833cf"
REGISTERED = "29221958d4d58a7cdd1aec72c7e125341ba92659ed7f0c67b1b3f624f3073a77"
START_AM = 76*50 - 263
END_AM = 114*50 - 263


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def coefficients(x, y):
    x = x - x.mean(axis=0)
    y = y - y.mean(axis=0)
    return (x*y).sum(axis=0) / np.sqrt(np.square(x).sum(axis=0)*np.square(y).sum(axis=0))


def null_stats(scores, real):
    scores = np.asarray(scores)
    return dict(n=len(scores), median=float(np.median(scores)), q99=float(np.quantile(scores, .99)),
                maximum=float(scores.max()), at_least_observed=int(np.sum(scores >= real)))


def reference_quality(src, expected):
    if digest(src) != SOURCE_SHA256:
        raise ValueError("unexpected AM capture")
    iq = np.fromfile(src, "<c8")
    seconds = iq[71*RATE:108*RATE].reshape(-1, RATE)
    spectra = np.abs(np.fft.fft(seconds * np.hanning(RATE), axis=1)) ** 2
    grid = np.arange(-100, 101)
    peaks = grid[np.argmax(spectra[:, grid], axis=1)]
    median = float(np.median(peaks))
    width = 480
    start = 240*np.arange(START_AM, END_AM) - 120
    frames = np.lib.stride_tricks.sliding_window_view(iq, width)[start]
    # A local carrier rotation per analysis window suffices for magnitude spectra.
    rotation = np.exp(-2j * np.pi * median * np.arange(width) / RATE)
    rf = np.abs(np.fft.fft(frames * np.hanning(width) * rotation, axis=1)) ** 2
    hz = np.fft.fftfreq(width, 1 / RATE)
    def side(sign):
        bands = np.stack([np.log(np.maximum(1e-20, rf[:, (sign*hz >= lo) & (sign*hz < hi)].mean(axis=1)))
                          for lo, hi in zip(timing.BAND_EDGES[:-1], timing.BAND_EDGES[1:])], axis=1)
        return (bands - bands.mean(axis=1, keepdims=True)).reshape(190, 10, 9).mean(axis=1)
    lower, upper = side(-1), side(1)
    times = START_AM / 50 + np.arange(6)*6
    channel = demod(iq)
    six = [dict(start_seconds=float(t), **quality(channel, t)) for t in times]
    return dict(whole_seconds_measured=len(seconds), median_carrier_hz=median,
                carrier_hz_range=[int(peaks.min()), int(peaks.max())],
                strongest_bin_near_center_seconds=int(np.sum(np.argmax(spectra, axis=1) == peaks % RATE)),
                informative_six_second_windows=sum(row["informative"] for row in six), quality=six,
                upper_lower_mean_correlation=timing.mean_correlation(lower, upper),
                upper_envelope_mean_correlation=timing.mean_correlation(upper, expected),
                lower_envelope_mean_correlation=timing.mean_correlation(lower, expected))


def evaluate(frozen, am, out):
    receipt = json.loads((frozen / "inference.json").read_text())
    if (digest(frozen / "spectra.npz") != SPECTRA_HASH or receipt["spectra_sha256"] != SPECTRA_HASH
            or receipt["protocol_sha256"] != REGISTERED or digest(HERE / "protocol.md") != REGISTERED):
        raise ValueError("the estimates and registration must already be frozen")
    out.mkdir(parents=True, exist_ok=False)
    wav = out / "6100.wav"
    am_receipt = receive(am, wav)
    earlier = json.loads((PUBLIC / "mode-holdout.json").read_text())
    if am_receipt["wav_sha256"] != earlier["source_am_sha256"]:
        raise ValueError("different demodulation from published AM reference")
    features = timing.am_features(wav)
    y = features[START_AM:END_AM].reshape(190, 10, 9).mean(axis=1)
    with np.load(frozen / "spectra.npz", allow_pickle=False) as data:
        x, shuffles, modes = (data[k] for k in ("ordered", "controls", "modes"))
    if x.shape != y.shape or len(shuffles) != 199 or not np.isfinite(y).all():
        raise ValueError("invalid coverage")
    coef = coefficients(x, y)
    metric = timing.mean_correlation
    r = metric(x, y)
    halves = [metric(x[s], y[s]) for s in (slice(0, 95), slice(95, None))]
    displaced = null_stats([metric(x, np.roll(y, k, axis=0)) for k in range(19, 172)], r)
    shuffled = null_stats([metric(shuffle, y) for shuffle in shuffles], r)
    templates_path = PUBLIC / "mode-templates.npy"
    if digest(templates_path) != timing.TEMPLATE_HASH:
        raise ValueError("unexpected published mode template")
    timeline = np.full(114*50, -1)
    timeline[76*50:] = modes
    mode = timing.Measurement(timeline, np.load(templates_path, allow_pickle=False), features)
    mode_score = mode.score(76, 114, -263, displacements=True)
    published = earlier["results"][0]["measured"]
    if any(not np.allclose(mode_score[k], published[k], rtol=1e-10, atol=1e-10) for k in published):
        raise ValueError("fixed public timing control did not reproduce")
    margins = [r - null["q99"] for null in (displaced, shuffled)]
    result = dict(protocol_sha256=REGISTERED, frozen_spectra_sha256=SPECTRA_HASH,
                  scorer_sha256=digest(Path(__file__)), am_cf32_sha256=am_receipt["source_sha256"],
                  reference_am_wav_sha256=am_receipt["wav_sha256"], native_origin_tick=receipt["first_tick"],
                  drm_nominal_seconds=[76,114], am_file_seconds=[START_AM/50, END_AM/50],
                  lag_seconds=-5.26, bins=190, slots=1900, bin_duration_seconds=.2,
                  frequency_edges_hz=timing.BAND_EDGES, ordered_mean_correlation=r,
                  ordered_band_correlations=coef.tolist(), ordered_half_correlations=halves,
                  time_displacement_controls=displaced, within_exact_mode_controls=shuffled,
                  ordered_minus_displaced_q99=margins[0], ordered_minus_mode_shuffle_q99=margins[1],
                  passed=bool(r >= .16 and min(halves) >= .08 and min(margins) >= .04),
                  mode_template_check=mode_score, reference_quality=reference_quality(am, y))
    (out / "result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen", "am_cf32", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    evaluate(args.frozen, args.am_cf32, args.output)
