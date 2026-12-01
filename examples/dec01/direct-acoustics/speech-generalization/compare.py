"""Compare the registered directly observed spectral predictor with additional training speech."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from pystoi import stoi
from scipy import sparse
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "synthesis"))
import score as original

FRAME_BUDGET = 24_000
CHUNK = 1_024
DEFAULT_MANIFEST = original.ROOT / "work/dec01-iq/speech-generalization/extra/manifest.json"


def file_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def fair_quotas(capacities, budget):
    quotas = dict.fromkeys(sorted(capacities), 0)
    remaining = min(sum(capacities.values()), budget)
    while remaining:
        active = [k for k in quotas if quotas[k] < capacities[k]]
        share, extra = divmod(remaining, len(active))
        for i, k in enumerate(active):
            seats = min(capacities[k] - quotas[k], share + int(i < extra))
            quotas[k] += seats
            remaining -= seats
    return quotas


def select_rows(entries):
    """Use rational integer arithmetic to choose the protocol's midpoint grid."""
    languages = sorted({r["language"] for r in entries})
    duration = {lang: sum(r["frames"] for r in entries if r["language"] == lang) for lang in languages}
    quotas = fair_quotas(duration, FRAME_BUDGET)
    selections = {}
    for lang in languages:
        n, total = quotas[lang], duration[lang]
        chosen = (2 * np.arange(n, dtype=np.int64) + 1) * total // (2 * n) if n else np.array([], dtype=int)
        offset = 0
        for r in sorted((r for r in entries if r["language"] == lang), key=lambda r: r["id"]):
            start, end = np.searchsorted(chosen, [offset, offset + r["frames"]])
            selections[r["id"]] = chosen[start:end] - offset
            offset += r["frames"]
    return selections


def recording_rows(path, expected_frames, centers):
    features, labels = [], []
    with np.load(path, allow_pickle=False) as data:
        words, pcm = data["direct_octets"], data["pcm"]
        if (words.shape != (expected_frames, 33) or words.dtype != np.uint8
                or pcm.shape != (expected_frames * original.HOP,) or pcm.dtype != np.int16):
            raise ValueError(f"invalid speech data shapes or types in {path.name}")
        visible = np.arange(33) % 3 != 1
        if np.any(words[:, ~visible]):
            raise ValueError(f"expected zero placeholders for unavailable octets in {path.name}")
        mask = np.broadcast_to(visible, words.shape)
        if "direct_octet_mask" in data:
            supplied = data["direct_octet_mask"]
            if (supplied.shape not in ((33,), words.shape) or supplied.dtype != bool
                    or not np.broadcast_to(supplied, words.shape)[:, visible].all()):
                raise ValueError(f"missing expected directly observed training octets in {path.name}")
        for begin in range(0, expected_frames, CHUNK):
            end = min(begin + CHUNK, expected_frames)
            first, last = np.searchsorted(centers, [begin, end])
            if first == last:
                continue
            # One extra frame provides full context for the three-frame features
            # and the half-frame overlap on each side of the spectral target.
            left, right = max(0, begin - 1), min(expected_frames, end + 1)
            local = centers[first:last] - left
            features.append(original.acoustic_features(words[left:right], mask[left:right])[local])
            pcm_window = pcm[left * original.HOP:right * original.HOP]
            labels.append(original.spectral_labels(pcm_window)[local])
    return features, labels


def read_extra(manifest_path):
    manifest_path = manifest_path.resolve()
    entries = json.loads(manifest_path.read_text())["sources"]
    if (not entries or len({r["id"] for r in entries}) != len(entries)
            or len({r["npz"] for r in entries}) != len(entries)
            or any(not isinstance(r["frames"], int) or r["frames"] <= 0 for r in entries)):
        raise ValueError("invalid extra source manifest")
    selections = select_rows(entries)
    matrices, bands = [], []
    # Periodically pack small recording matrices so count does not grow with corpus size.
    pending_x, pending_y = [], []
    speakers, language_counts = set(), {}
    for r in sorted(entries, key=lambda r: (r["language"], r["id"])):
        file = (manifest_path.parent / r["npz"]).resolve()
        if not file.is_relative_to(manifest_path.parent) or file_digest(file) != r["sha256"]:
            raise ValueError(f"record path or digest mismatch: {r['id']}")
        speaker = r["speaker"]
        if speaker:
            speakers.add(speaker)
        counts = language_counts.setdefault(r["language"], Counter())
        counts.update(recordings=1, available_frames=r["frames"], retained_frames=len(selections[r["id"]]))
        batch_x, batch_y = recording_rows(file, r["frames"], selections[r["id"]])
        pending_x.extend(batch_x)
        pending_y.extend(batch_y)
        if len(pending_x) >= 64:
            matrices.append(sparse.vstack(pending_x, format="csr"))
            bands.append(np.concatenate(pending_y))
            pending_x, pending_y = [], []
    if pending_x:
        matrices.append(sparse.vstack(pending_x, format="csr"))
        bands.append(np.concatenate(pending_y))
    extra_x, extra_y = sparse.vstack(matrices, format="csr"), np.concatenate(bands)
    total = sum(r["frames"] for r in entries)
    if len(extra_y) != min(total, FRAME_BUDGET) or len(extra_y) != extra_x.shape[0]:
        raise ValueError("sampling budget mismatch")
    info = dict(manifest_sha256=file_digest(manifest_path), recordings=len(entries), distinct_speakers=len(speakers),
                available_frames=total, available_seconds=total / 50, retained_frames=len(extra_y),
                languages=language_counts, full_size_met=len(speakers) >= 8 and total >= 90_000)
    return extra_x, extra_y, info


def spectrum_shape_db(truth, predicted):
    """Median centered 32-band RMS error, giving each target frame equal weight."""
    difference = predicted.astype(np.float64) - truth.astype(np.float64)
    centered = difference - difference.mean(axis=1, keepdims=True)
    return float(20 / np.log(10) * np.median(np.sqrt(np.mean(centered ** 2, axis=1))))


def run_arm(target, donors, ordinal, extra=None):
    parts_x, parts_y = [s.inputs for s in donors], [s.labels for s in donors]
    if extra is not None:
        parts_x.append(extra[0])
        parts_y.append(extra[1])
    x, y = sparse.vstack(parts_x, format="csr"), np.concatenate(parts_y)
    keep = np.bincount(x.indices, minlength=x.shape[1]) > 0
    model = Ridge(alpha=50., solver="lsqr", tol=1e-5, max_iter=500)
    model.fit(x[:, keep], y)
    predictions = np.clip(model.predict(target.inputs[:, keep]), y.min(axis=0), y.max(axis=0))
    shuffled = np.random.Generator(np.random.PCG64([20261203, ordinal])).permutation(len(predictions))
    measurements = {}
    for name, estimate in (("ordered", predictions), ("time_shuffled", predictions[shuffled])):
        waveform = original.synthesize(estimate, ordinal)
        if waveform.shape != target.pcm.shape or not np.isfinite(waveform).all():
            raise ValueError("invalid synthesis length or values")
        # pystoi perturbs normalization with machine epsilon using NumPy's global RNG.
        np.random.seed(20261205 + ordinal)
        measurements[name] = dict(estoi=float(stoi(target.pcm.astype(np.float64), waveform, original.RATE, extended=True)),
                                  spectral_shape_rmse_db=spectrum_shape_db(target.labels, estimate))
    return dict(training_rows=x.shape[0], nonempty_columns=int(keep.sum()),
                max_solver_iterations=int(max(model.n_iter_)), **measurements)


def script_hashes():
    files = [Path(__file__), HERE / "protocol.md", original.HERE / "score.py", original.PREPARER,
             original.HERE / "receipt.json", original.ROOT / "scripts/evs_direct_acoustics.py",
             original.ROOT / "work/evs_gcc_independent/EVS_dec", original.ROOT / "work/evs_gcc_independent/EVS_cod"]
    return {str(f.relative_to(original.ROOT)): file_digest(f) for f in files}


def compare(args):
    prior = json.loads((original.HERE / "receipt.json").read_bytes())["folds"]
    data = [original.prepare(i, args.baseline, original.ROOT / "work/evs_gcc_independent") for i in range(len(prior))]
    extra = None if args.baseline_only else read_extra(args.manifest)
    folds = []
    for i, target in enumerate(data):
        row = prior[i]
        if (target.name != row["target"] or any(row[k] != v for k, v in target.hashes.items())
                or len(target.pcm) != row["samples"]):
            raise ValueError(f"{target.name}: reference mismatch")
        donors = [s for j, s in enumerate(data) if i != j]
        base = run_arm(target, donors, i)
        for name, orig in (("ordered", "observed"), ("time_shuffled", "shuffled")):
            if abs(base[name]["estoi"] - row["estoi"][orig]) > 1e-8:
                raise ValueError(f"{target.name}: baseline eSTOI did not reproduce")
        fold = dict(target=target.name, language="ko" if i == 0 else "en", frames=target.inputs.shape[0],
                    held_out_samples=len(target.pcm), a1_donors=[s.name for s in donors], **target.hashes, baseline=base)
        if extra is not None:
            aug = run_arm(target, donors, i, extra[:2])
            fold.update(augmented=aug, delta_estoi=aug["ordered"]["estoi"] - base["ordered"]["estoi"],
                        delta_spectral_shape_rmse_db=(aug["ordered"]["spectral_shape_rmse_db"]
                                                      - base["ordered"]["spectral_shape_rmse_db"]),
                        augmented_minus_shuffled_estoi=aug["ordered"]["estoi"] - aug["time_shuffled"]["estoi"])
        folds.append(fold)
        print(target.name, "complete", flush=True)
    result = dict(study="Extra open training speech for directly observed acoustic features",
                  hashes=script_hashes(), folds=folds)
    if extra is not None:
        result["extra"] = extra[2]
        augmentation_gain = float(np.median([f["delta_estoi"] for f in folds]))
        better_shape = sum(f["delta_spectral_shape_rmse_db"] < 0 for f in folds)
        augmented_median = float(np.median([f["augmented"]["ordered"]["estoi"] for f in folds]))
        shuffled_gain = np.array([f["augmented_minus_shuffled_estoi"] for f in folds])
        improvement = augmentation_gain >= 0.02 and better_shape >= 3
        demonstration = (extra[2]["full_size_met"] and improvement and augmented_median >= 0.60
                         and folds[0]["augmented"]["ordered"]["estoi"] >= 0.60
                         and float(np.median(shuffled_gain)) >= 0.05 and bool(np.all(shuffled_gain > 0)))
        result["summary"] = dict(median_baseline_estoi=float(np.median([f["baseline"]["ordered"]["estoi"] for f in folds])),
                                 median_augmented_estoi=augmented_median, median_estoi_gain=augmentation_gain,
                                 sources_with_better_spectral_shape=better_shape,
                                 median_augmented_minus_shuffled_estoi=float(np.median(shuffled_gain)),
                                 improvement_criteria_met=improvement, broadcast_demonstration_eligible=demonstration)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    p.add_argument("--baseline", type=Path, default=original.BASELINE)
    p.add_argument("--baseline-only", action="store_true")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    with threadpool_limits(limits=1):
        compare(args)


if __name__ == "__main__":
    main()
