"""Measure pitch smoothing against stock pitch and acoustic periodicity in four open A1 readings."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import check as parent
from evs_pitch_trajectory import estimate_trajectory

ROOT = parent.ROOT
PROTOCOL = "5813a99791b40aa20bca1e7abd5128e220786f1598cf3e08fb725da439740976"
TARGETS = ("stock", "yin")


def predict(stream, ordinal):
    raw = np.fromfile(stream, "<u2").reshape(-1, 266)
    if not np.all(raw[:, :2] == [0x6b21, 264]):
        raise ValueError("expected complete A1 words")
    visible = np.arange(33) % 3 != 1
    words = np.zeros((len(raw), 33), np.uint8)
    words[:, visible] = np.packbits(raw[:, 2:][:, np.repeat(visible, 8)] == 0x81, axis=1)
    low, high, delta = parent.voiced_pitch_bounds(words, np.broadcast_to(visible, words.shape))
    frames = np.flatnonzero(np.isfinite(low).all(axis=1))
    low, high, delta = low[frames], high[frames], delta[frames, 1:]
    mode = words[frames, 0]
    ordered = estimate_trajectory(frames, low, high)
    known = np.isfinite(delta)
    max_step_error = float(np.max(np.abs((np.diff(ordered, axis=1) - delta)[known]), initial=0))
    if max_step_error > 1e-10 or np.any(ordered < low - 1e-10) or np.any(ordered > high + 1e-10):
        raise ValueError("ordered estimate violated received information")

    strata = [np.flatnonzero(mode == m) for m in np.unique(mode)]
    rng = np.random.default_rng([20261218, 310, ordinal])
    shuffled = []
    for _ in range(31):
        permutation = np.arange(len(frames))
        for positions in strata:
            permutation[positions] = rng.permutation(positions)
        restored = np.empty_like(ordered)
        restored[permutation] = estimate_trajectory(frames, low[permutation], high[permutation])
        shuffled.append(restored)
    lengths = [len(run) for run in np.split(frames, np.flatnonzero(np.diff(frames) != 1) + 1)]
    coverage = dict(frames_in_recording=len(words), bounded_words=len(frames), runs=len(lengths),
                    singleton_words=lengths.count(1), longest_run_words=max(lengths),
                    directly_known_adjacent_subframe_changes=int(known.sum()), max_direct_change_error_samples=max_step_error)
    estimates = dict(arithmetic_midpoint=(low + high) / 2, geometric_midpoint=np.sqrt(low * high), ordered=ordered)
    return frames, estimates, shuffled, coverage


def ground_truth(frames, stream, pcm_file, probe, temp):
    trace_pcm = temp / "trace.pcm"
    trace = subprocess.run([probe, "-q", "32", stream, trace_pcm], check=True, capture_output=True, text=True)
    if parent.digest(trace_pcm) != parent.digest(pcm_file):
        raise ValueError("stock trace changed the reference waveform")
    lookup = {frame: i for i, frame in enumerate(frames)}
    lag = np.full((len(frames), 4), np.nan)
    for line in trace.stderr.splitlines():
        fields = line.split()
        if fields[:1] == ["PIT"] and (frame := int(fields[1])) in lookup:
            i, sub = lookup[frame], int(fields[2])
            if np.isfinite(lag[i, sub]):
                raise ValueError("duplicate stock lag coordinate")
            lag[i, sub] = float(fields[6])
    if not np.isfinite(lag).all():
        raise ValueError("missing reference lag")
    pcm = np.fromfile(pcm_file, "<i2").astype(np.float64)
    audio = resample_poly(pcm, 2, 5)
    centers = frames[:, None] * 256 + np.arange(4) * 64 + 32
    inside = (centers >= 256) & (centers + 256 <= len(audio))
    windows = np.lib.stride_tricks.sliding_window_view(audio, 512)
    yin = np.full_like(lag, np.nan)
    yin[inside] = parent.measure_period(windows[centers[inside] - 256])
    return dict(stock=lag, yin=yin)


def scores(estimated, reference):
    finite = np.isfinite(reference)
    error = np.abs(12 * np.log2(estimated[finite] / reference[finite]))
    return dict(median_absolute_semitones=float(np.median(error)), within_one_semitone=float(np.mean(error <= 1)))


def source_result(entry, a1, ordinal, probe, temp):
    name = entry["name"]
    stream, pcm = a1 / name / "speech.192", a1 / name / "clean.pcm"
    if parent.digest(stream) != entry["stream_sha256"] or parent.digest(pcm) != entry["clean_sha256"]:
        raise ValueError(f"{name} input hash mismatch")
    frames, estimates, shuffled, coverage = predict(stream, ordinal)
    references = ground_truth(frames, stream, pcm, probe, temp)
    record = dict(name=name, stream_sha256=entry["stream_sha256"], clean_pcm_sha256=entry["clean_sha256"], **coverage)
    for key, reference in references.items():
        conditions = {arm: scores(x, reference) for arm, x in estimates.items()}
        draws = [scores(x, reference) for x in shuffled]
        conditions["shuffled_neighbors"] = {k: float(np.mean([draw[k] for draw in draws])) for k in draws[0]}
        record[key] = dict(scoreable_subframes=int(np.isfinite(reference).sum()), scores=conditions,
                           shuffled_within_one_semitone=[draw["within_one_semitone"] for draw in draws])
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="fresh JSON output")
    parser.add_argument("--a1", type=Path, default=ROOT / "work/dec01-iq/issue4-acelp/run1")
    args = parser.parse_args()
    if parent.digest(HERE / "protocol.md") != PROTOCOL:
        raise ValueError("registered protocol changed")
    source_list = HERE.parent.parent / "issue4-acelp/result.json"
    entries = json.loads(source_list.read_bytes())["sources"]
    with TemporaryDirectory() as folder, threadpool_limits(limits=1):
        temp = Path(folder)
        probe = parent.stock_probe(temp)
        records = [source_result(entry, args.a1, i, probe, temp) for i, entry in enumerate(entries)]
    summary = {}
    material = True
    names = ("arithmetic_midpoint", "geometric_midpoint", "ordered", "shuffled_neighbors")
    for target in TARGETS:
        table = np.array([[r[target]["scores"][arm]["within_one_semitone"] for arm in names] for r in records])
        effect = table[:, 2] - table[:, 0]
        superior = bool((table[:, [2]] > table[:, [0, 1, 3]]).all())
        summary[target] = dict(source_mean_within_one_semitone=dict(zip(names, table.mean(axis=0), strict=True)),
                               ordered_minus_arithmetic_mean=float(effect.mean()),
                               ordered_minus_geometric_mean=float(np.mean(table[:, 2] - table[:, 1])),
                               ordered_minus_shuffle_mean=float(np.mean(table[:, 2] - table[:, 3])),
                               ordered_beats_all_controls_on_all_sources=superior)
        material &= superior and effect.mean() >= .02
    inputs = [Path(__file__), ROOT / "scripts/evs_pitch_trajectory.py", HERE.parent / "check.py", source_list,
              ROOT / "scripts/evs_voiced_pitch_bounds.py", ROOT / "scripts/test_evs_direct_subframe_pitch.py"]
    receipt = dict(protocol_sha256=PROTOCOL, sha256={str(p.relative_to(ROOT)): parent.digest(p) for p in inputs},
                   recordings=records, aggregate=summary, meets_registered_benefit=bool(material))
    with args.output.open("x") as out:
        out.write(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
