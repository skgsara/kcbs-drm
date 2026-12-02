"""Measure VOICED trajectory smoothing in the fixed pulse and LPC speech synthesizer."""
import argparse
from dataclasses import replace
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
from pystoi import stoi
from scipy.signal import lfilter, resample_poly
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[2]
PREVIOUS = ACOUSTICS / "pulse-lpc-waveform/voiced"
spec = importlib.util.spec_from_file_location("bounded_waveform", PREVIOUS / "run.py")
voiced = importlib.util.module_from_spec(spec)
spec.loader.exec_module(voiced)
parent = voiced.parent
sys.path.insert(0, str(parent.ROOT / "scripts"))
from evs_pitch_trajectory import estimate_trajectory

PROTOCOL = "a5100776c91cc0c2b9cbb133e2069706de02eea737dc227271f5f51bec8057b0"
ARMS = ("midpoint", "ordered", "shuffled")
FILTERS = ("predicted", "oracle")
METRICS = ("estoi", "within_100_cents", "mean_abs_reference_lag_correlation_error")


def estimates(words, known, ordinal):
    low, high, change = voiced.voiced_pitch_bounds(words, known)
    midpoint = (low + high) / 2
    bounded = np.flatnonzero(np.isfinite(low).all(axis=1) & np.isfinite(high).all(axis=1))
    mode = words[bounded, 0]
    rng = np.random.default_rng([20261218, 310, ordinal])
    order = np.arange(len(bounded))
    for octet in np.unique(mode):
        at = np.flatnonzero(mode == octet)
        order[at] = rng.permutation(at)
    result = {"midpoint": midpoint}
    for key, permutation in (("ordered", np.arange(len(bounded))), ("shuffled", order)):
        selected = bounded[permutation]
        candidate = midpoint.copy()
        candidate[selected] = estimate_trajectory(bounded, low[selected], high[selected])
        result[key] = candidate
    exact = np.isfinite(change[:, 1:])
    checks = {}
    for key, period in result.items():
        violation = float(np.max(np.abs((np.diff(period, axis=1) - change[:, 1:])[exact]), initial=0))
        if violation > 1e-8 or np.any(period < low - 1e-8) or np.any(period > high + 1e-8):
            raise ValueError(f"inconsistent direct intervals or within-word lag changes in {key}")
        checks[key] = violation
    return result, high-low, dict(complete_bound_words=len(bounded), exact_changes_checked=int(exact.sum()),
                                  max_direct_step_error_samples=checks)


def drive(words, ordinal, registered):
    known = np.broadcast_to(parent.VISIBLE, words.shape)
    modes = words[:, 0]
    core = parent.core_field_words(words, known)
    carrier, feedback = parent.adaptive.observed_inputs(core, known)
    full, tracks = parent.fixed_codebook_pulses(core, known)
    partial, sample_mask = voiced.partial_fixed_codebook_pulses(core, known)
    full_mask = np.tile(tracks, (1, 1, 16))
    if not sample_mask[full_mask].all() or np.any(partial[~sample_mask]):
        raise ValueError("inconsistent direct pulse coverage")
    np.testing.assert_array_equal(full[full_mask], partial[full_mask])
    _, energy = parent.scaled_innovation_energy(core, known)
    _, _, factor = parent.joint_gains(core, known)
    seen = np.maximum.accumulate(np.where(np.isfinite(factor), np.arange(4), -1), axis=1)
    held = np.take_along_axis(factor, np.maximum(seen, 0), axis=1)
    amplitude = np.where(seen >= 0, held, 1.) * np.power(10., np.nan_to_num(energy.astype(float))[:, None] / 20.)
    rms = np.sqrt((full.astype(float) ** 2).mean(axis=-1))
    gain = np.divide(amplitude * np.sqrt(tracks.mean(axis=-1)), rms, out=np.zeros_like(rms), where=rms > 0)
    signal = parent.adaptive.previous.Carrier((partial * gain[..., None]).reshape(-1, 256), carrier.eligible, modes)

    delays, width, counts = estimates(words, known, ordinal)
    midpoint = delays["midpoint"]
    added = (~np.isfinite(feedback.lag) & np.isfinite(midpoint) & (width <= 16)
             & (feedback.selector >= 0) & (feedback.gain_source >= 0) & carrier.eligible[:, None])
    coverage = dict(extra_delay_by_subframe=added.sum(axis=0).tolist(), extra_bounded_feedback=int(added.sum()),
                    old_feedback=int(feedback.enabled.sum()), additional_observed_samples=int((sample_mask & ~full_mask).sum()),
                    additional_nonzero_samples=int((sample_mask & ~full_mask & (partial != 0)).sum()))
    if any(value != registered["coverage"][key] for key, value in coverage.items()):
        raise ValueError("predecessor excitation coverage differs")
    if counts["exact_changes_checked"] != registered["coverage"]["exact_changes_checked"]:
        raise ValueError("predecessor direct change counts differ")
    counts.update(coverage)
    counts["changed_vs_midpoint"] = {key: int((added & (np.abs(d - midpoint) > 1e-8)).sum())
                                     for key, d in delays.items()}
    prepared = {}
    for key, lag in delays.items():
        active = replace(feedback, lag=np.where(added, lag, feedback.lag), enabled=feedback.enabled | added)
        prepared[key] = parent.adaptive.resynthesize(signal, active).pulses.reshape(-1, 4, 64)
    return prepared, counts


def assess(ordinal, source, sources, expected, cache, render):
    words = parent.direct_words(cache / source.name / "speech.192")
    excitation, counts = drive(words, ordinal, expected)
    donors = [s for s in sources if s is not source]
    predicted = parent.predict(donors, source.features)
    voiced_mode = (source.mode & 0xfc) == 0x58
    centers = np.flatnonzero(voiced_mode[:-2] & voiced_mode[1:-1] & voiced_mode[2:]) + 1
    corr, peaks, active = voiced.autocorrelation(source.pcm, centers)
    strengths = corr[np.arange(len(centers)), peaks]
    accept = active & (strengths >= .60)
    centers, peaks, strengths = centers[accept], peaks[accept], strengths[accept]
    if len(centers) != expected["coverage"]["reference_periodic_centers"]:
        raise ValueError("predecessor periodicity mask changed")
    counts.update(recording_frames=len(words), periodic_reference_windows=len(centers))
    result = {}
    for name, filter_values in (("predicted", predicted), ("oracle", source.filters)):
        filt = np.zeros((len(words), 4, 17))
        filt[..., 0] = 1
        filt[source.slots] = filter_values
        baseline = expected["arms"][name + "_both"]
        if parent.wave_hash(filt) != baseline["lpc_sha256"]:
            raise ValueError("predecessor LPC filters differ")
        result[name] = {}
        for arm in ARMS:
            wave = resample_poly(lfilter([1.], [1., -.68], render(excitation[arm], filt)), 5, 2)
            if wave.shape != source.pcm.shape or not np.isfinite(wave).all():
                raise ValueError("incomplete or nonfinite synthesis")
            np.random.seed(20261202 + ordinal)
            score = dict(estoi=float(stoi(source.pcm.astype(float), wave, 32000, extended=True)),
                         **voiced.pitch_metrics(wave, centers, strengths, peaks), wave_sha256=parent.wave_hash(wave),
                         lpc_sha256=parent.wave_hash(filt), excitation_sha256=parent.wave_hash(excitation[arm]))
            if arm == "midpoint":
                for key, old in baseline.items():
                    same = abs(score[key] - old) < 1e-10 if isinstance(old, float) else score[key] == old
                    if not same:
                        raise ValueError(f"{source.name} {name} midpoint {key} differs from frozen baseline")
            result[name][arm] = score
    print(source.name, {k: [round(v[a]["estoi"], 6) for a in ARMS] for k, v in result.items()}, flush=True)
    return dict(recording=source.name, **source.hashes, coverage=counts, arms=result)


def summarize(folds):
    contrasts = {}
    for filt in FILTERS:
        contrasts[filt] = {}
        for control in ("midpoint", "shuffled"):
            contrasts[filt][control] = {}
            for metric in METRICS:
                deltas = [f["arms"][filt]["ordered"][metric] - f["arms"][filt][control][metric] for f in folds]
                contrasts[filt][control][metric] = dict(per_source=deltas, mean=float(np.mean(deltas)),
                                                        median=float(np.median(deltas)))
    compared = list(contrasts["predicted"].values())
    meaningful = all(min(c["estoi"]["per_source"]) > 0 and c["estoi"]["median"] >= .02 for c in compared)
    periodic = all(min(c["within_100_cents"]["per_source"]) > 0 for c in compared)
    return contrasts, bool(meaningful), bool(periodic)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="fresh JSON output path")
    parser.add_argument("--cache", type=Path, default=parent.ROOT/"work/dec01-iq/issue4-acelp/run1")
    parser.add_argument("--trace-cache", type=Path, default=parent.ROOT/"work/dec01-iq/speech-endpoint-control")
    args = parser.parse_args()
    if parent.file_hash(HERE / "protocol.md") != PROTOCOL:
        raise ValueError("registered waveform comparison changed")
    baseline = json.loads((PREVIOUS / "result.json").read_bytes())["folds"]
    references = json.loads((ACOUSTICS / "speech-endpoint-control/receipt.json").read_bytes())["folds"]
    with threadpool_limits(limits=1), TemporaryDirectory() as temporary:
        sources = [parent.prepare(f, i, args.cache, args.trace_cache) for i, f in enumerate(references)]
        render = parent.native_render(Path(temporary))
        scored = []
        for i, (s, expected) in enumerate(zip(sources, baseline, strict=True)):
            if s.name != expected["target"] or any(s.hashes[key] != expected[key] for key in s.hashes):
                raise ValueError("development target identity differs")
            scored.append(assess(i, s, sources, expected, args.cache, render))
    contrasts, meaningful, periodic = summarize(scored)
    files = [Path(__file__), HERE/"protocol.md", parent.ROOT/"scripts/evs_pitch_trajectory.py",
             HERE.parent/"protocol.md", HERE.parent/"result.json",
             PREVIOUS/"run.py", PREVIOUS/"result.json", PREVIOUS.parent/"evaluate.py", PREVIOUS.parent/"all_pole.c"]
    receipt = dict(folds=scored, paired_ordered_minus_control=contrasts, material_waveform_improvement=meaningful,
                   consistent_donor_periodicity_improvement=periodic,
                   sha256={str(path.resolve().relative_to(parent.ROOT)):parent.file_hash(path) for path in files})
    with args.output.open("x") as stream:
        stream.write(json.dumps(receipt, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
