"""Compare 32 kHz final synthesized PCM with the previously verified 12 kHz AM."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

from study import HERE, PROTOCOL, digest, pcm_hash, wave_shape, write_json

PUBLIC = HERE.parents[4] / "examples/nov28/four-frequency/member-100239"
sys.path.insert(0, str(PUBLIC))
import mode_timing as timing

ARMS = {"speech-pulse": "speech", "speech-noise": "speech", "music": "music"}


def read_shapes(work, pinned):
    estimates, summary = {}, {}
    for name, folder in ARMS.items():
        base = work / folder
        npz, wav = base / (name + ".npz"), base / (name + ".wav")
        if digest(npz) != pinned[name]["npz"] or digest(wav) != pinned[name]["wav"]:
            raise ValueError("waveform or frozen shape changed")
        rate, fs = wavfile.read(wav)
        with np.load(npz, allow_pickle=False) as data:
            shapes = data["shape"]
            if rate != 32000 or not np.array_equal(wave_shape(fs), shapes[0]) or pcm_hash(fs) != data["wave_sha256"][0]:
                raise ValueError("ordered spectrum disagrees with rendered PCM")
            if shapes.shape != (40,190,9) or len(set(data["wave_sha256"].tolist())) != 40:
                raise ValueError("invalid matched permutations")
        estimates[name] = shapes
        summary[name] = dict(peak_full_scale=float(np.abs(fs).max()), above_full_scale=int((abs(fs) > 1).sum()),
                             ordered_pcm_sha256=pcm_hash(fs))
    return estimates, summary


def coef(x, y):
    x = x - x.mean(axis=0)
    y = y - y.mean(axis=0)
    return (x*y).sum(axis=0) / np.sqrt(np.square(x).sum(axis=0)*np.square(y).sum(axis=0))


def population(values, score):
    return dict(n=len(values), median=float(np.median(values)), q99=float(np.quantile(values,.99)),
                maximum=float(np.max(values)), at_least_observed=int(np.sum(values >= score)))


def compare(work, frozen, am, out):
    pinned = json.loads(frozen.read_text())
    if digest(HERE / "protocol.md") != PROTOCOL or pinned["protocol_sha256"] != PROTOCOL:
        raise ValueError("different registration")
    predictions, meta = read_shapes(work, pinned["arms"])
    prior = json.loads((HERE.parent / "result.json").read_text())
    if digest(am) != prior["reference_am_wav_sha256"]:
        raise ValueError("AM PCM differs from previous independent radio reference")
    reference = timing.am_features(am)[(3800-263):(5700-263)].reshape(190,10,9).mean(axis=1)
    halves = (slice(0,95), slice(95,None))
    scores, half_scores, arms = {}, {}, {}
    for name, shapes in predictions.items():
        x = shapes[0]
        ordered_band = coef(x,reference)
        scores[name] = np.array([timing.mean_correlation(s, reference) for s in shapes])
        half_scores[name] = np.array([[timing.mean_correlation(s[h], reference[h]) for h in halves] for s in shapes])
        true, true_halves = scores[name][0], half_scores[name][0]
        ctrl = population(scores[name][1:], true)
        offsets = [timing.mean_correlation(x, np.roll(reference, shift, axis=0)) for shift in range(19,172)]
        displaced = population(np.array(offsets), true)
        arms[name] = dict(**meta[name], score=true, bands=ordered_band.tolist(), halves=true_halves.tolist(),
                          displaced=displaced, mode_shuffle=ctrl,
                          mode_shuffle_per_half=[population(half_scores[name][1:, h], true_halves[h]) for h in range(2)],
                          score_minus_shuffle_q99=true-ctrl["q99"], score_minus_displacement_q99=true-displaced["q99"],
                          passed=bool(true >= .16 and min(true_halves) >= .08 and
                                      true-max(ctrl["q99"], displaced["q99"]) >= .04))
    delta = scores["speech-pulse"] - scores["speech-noise"]
    delta_halves = (half_scores["speech-pulse"] - half_scores["speech-noise"])[0]
    matched = population(delta[1:], delta[0])
    quality = prior["reference_quality"]
    write_json(out, dict(protocol_sha256=PROTOCOL, inference_sha256=digest(frozen), scorer_sha256=digest(Path(__file__)),
                         estimated_pcm_rate_hz=32000, am_rate_hz=12000, samples_each_waveform=1902*640,
                         evaluated_seconds=38, bins=190, checked_20ms_centers=1900, nominal_lag_s=-5.26,
                         ordered_and_controls=arms, paired_pulse_minus_noise=dict(
                             delta=float(delta[0]), half_deltas=delta_halves.tolist(), mode_shuffle_delta=matched,
                             pulse_specific_advantage=bool(delta[0]-matched["q99"] >= .02 and min(delta_halves)>0)),
                         am_reference=dict(sha256=digest(am), informative_six_second_windows=quality["informative_six_second_windows"],
                                           upper_lower_shape_r=quality["upper_lower_mean_correlation"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "frozen", "am", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    compare(args.work, args.frozen, args.am, args.out)
