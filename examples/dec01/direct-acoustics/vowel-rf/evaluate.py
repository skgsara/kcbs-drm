"""Compare direct, shuffled, mode-only and decoded-spectral predictors on the RF control."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy import sparse
from sklearn.linear_model import Ridge
from sklearn.metrics import confusion_matrix

from generate import (CENTERS, DIRECT_COLUMNS, FIRST_COUNTER, FRAMES_PER_TOKEN, HERE, N_FRAMES, ROOT,
                      TEMPLATES, TEST, TOKENS_PER_VOICE, TRAIN, file_hash)
sys.path.insert(0, str(HERE.parent / "synthesis"))
import score as acoustic


def center_features(words, available):
    mask = np.broadcast_to(DIRECT_COLUMNS, words.shape) & available[:, None]
    x = acoustic.acoustic_features(words, mask)
    cols = x.shape[1] // 3
    x = x[:, cols:2 * cols]
    # Average each token's ten interior EVS frames. The regression receives no voice or position feature.
    columns = (np.arange(TOKENS_PER_VOICE)[:, None] * FRAMES_PER_TOKEN + CENTERS).ravel()
    indptr = np.arange(TOKENS_PER_VOICE + 1) * len(CENTERS)
    pool = sparse.csr_matrix((np.full(len(columns), 1 / len(CENTERS)), columns, indptr),
                             shape=(TOKENS_PER_VOICE, N_FRAMES))
    return pool @ x


def receive_test(path):
    """Select the scheduled groups using relative public coordinates, preserving all gaps."""
    with np.load(path, allow_pickle=False) as z:
        ticks, received, masks = (z[k] for k in ("ticks", "direct_octets", "direct_octet_mask"))
    count = N_FRAMES * len(TEST)
    values = np.zeros((count, 33), np.uint8)
    known = np.zeros_like(values, bool)
    inside = (ticks >= 3 * FIRST_COUNTER) & (ticks < 3 * FIRST_COUNTER + count // 20)
    rows = ticks[inside] - 3 * FIRST_COUNTER
    if len(rows) != len(np.unique(rows)) or np.any(masks[..., ~DIRECT_COLUMNS]):
        raise ValueError("duplicate radio coordinates or non-projected octet")
    values.reshape(-1, 20, 33)[rows] = received[inside]
    known.reshape(-1, 20, 33)[rows] = masks[inside]
    return values, known


def targets(labels):
    return np.column_stack((np.eye(len(TEMPLATES))[labels[:, 0].astype(int)], labels[:, 1:]))


def measure(actual, predicted):
    truth = actual[:, :6].argmax(axis=1)
    predicted_class = predicted[:, :6].argmax(axis=1)
    cm = confusion_matrix(truth, predicted_class, labels=np.arange(6))
    if not cm.sum(axis=1).all():
        raise ValueError("primary scoring requires examples for every class")
    mae = np.mean(np.abs(predicted[:, 6:] - actual[:, 6:]), axis=0)
    return dict(tokens=len(truth), balanced_accuracy=float(np.mean(cm.diagonal() / cm.sum(axis=1))),
                confusion=cm.tolist(), f1_mae_hz=float(mae[0]), f2_mae_hz=float(mae[1]))


def ridge_fit(x, y):
    model = Ridge(alpha=1., solver="lsqr", max_iter=1000, tol=1e-8)
    return model.fit(x, y)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("reception", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    sender = json.loads((args.work / "sender.json").read_bytes())
    if file_hash(args.work / "challenge.wav") != sender["iq_sha256"] or sender["protocol_sha256"] != file_hash(HERE / "protocol.md"):
        raise ValueError("IQ or reference protocol has changed")
    radio, mask = receive_test(args.reception / "direct-slots.npz")
    good = mask[:, DIRECT_COLUMNS].all(axis=1)
    actual, direct, modes, spectra, shuffled, keep, receipts = [], [], [], [], [], [], []
    for i, record in enumerate(sender["source_voices"]):
        folder = args.work / f"voice-{i:02d}"
        if file_hash(folder / "source.npz") != record["source_npz_sha256"] or file_hash(folder / "reference.raw") != record["reference_sha256"]:
            raise ValueError("voice input digest mismatch")
        with np.load(folder / "source.npz", allow_pickle=False) as a:
            sender_words, labels = a["direct"], a["labels"]
        interior = np.arange(TOKENS_PER_VOICE)[:, None] * FRAMES_PER_TOKEN + CENTERS
        pcm = np.fromfile(folder / "reference.raw", "<i2")
        spectra.append(acoustic.spectral_labels(pcm)[interior].mean(1))
        if i < len(TRAIN):
            words = sender_words
            available = np.ones(N_FRAMES, bool)
        else:
            offset = (i - len(TRAIN)) * N_FRAMES
            end = offset + N_FRAMES
            words = radio[offset:end]
            available = good[offset:end]
            evidence = mask[offset:end]
            mismatches = int(np.count_nonzero(words[evidence] != sender_words[evidence]))
            if mismatches:
                raise ValueError(f"{mismatches} radio-to-sender directly observed octet mismatches")
            receipts.append(dict(voice=i, compared_octets=int(evidence.sum()), mismatches=mismatches,
                                 complete_frames=int(available.sum()), scored_tokens=int(available[interior].all(1).sum())))
            permuted = words.copy()
            rng = np.random.default_rng(20261215 + i)
            for mode in np.unique(words[available, 0]):
                selected = np.flatnonzero(available & (words[:, 0] == mode))
                permuted[selected, 1:] = words[rng.permutation(selected), 1:]
            shuffled.append(center_features(permuted, available))
        keep.append(available[interior].all(1))
        hist = np.stack([np.bincount(words[indices, 0], minlength=256) / len(indices) for indices in interior])
        modes.append(hist)
        actual.append(targets(labels))
        direct.append(center_features(words, available))

    n = len(TRAIN)
    y = np.concatenate(actual[:n])
    training = sparse.vstack(direct[:n], format="csr")
    active = np.unique(training.indices)
    observed = ridge_fit(training[:, active], y)
    mode_model = ridge_fit(np.concatenate(modes[:n]), y)
    bands = np.concatenate(spectra[:n]).astype(np.float64)
    mean, std = bands.mean(0), bands.std(0).clip(.001)
    reference = ridge_fit((bands - mean) / std, y)
    predictions = {"direct": [], "within_mode_shuffle": [], "mode_only": [], "reference_pcm_bands": []}
    expected = []
    by_voice = []
    for i in range(n, n + len(TEST)):
        good_tokens = keep[i]
        values = dict(direct=observed.predict(direct[i][:, active]),
                      within_mode_shuffle=observed.predict(shuffled[i-n][:, active]),
                      mode_only=mode_model.predict(modes[i]), reference_pcm_bands=reference.predict((spectra[i] - mean) / std))
        reference_y = actual[i][good_tokens]
        expected.append(reference_y)
        result = dict(voice=i)
        for arm, prediction in values.items():
            predictions[arm].append(prediction[good_tokens])
            result[arm] = measure(reference_y, prediction[good_tokens])
        by_voice.append(result)
    pooled = {k: measure(np.concatenate(expected), np.concatenate(v)) for k, v in predictions.items()}
    score = pooled["direct"]["balanced_accuracy"]
    eligible = (score >= .60 and score - max(pooled[k]["balanced_accuracy"] for k in ("within_mode_shuffle", "mode_only")) >= .10
                and all(v["direct"]["balanced_accuracy"] > 1/6 for v in by_voice))
    result = dict(study="isolated six-way artificial vowels through file-only DRM IQ", sender=sender,
                  receiver_report=json.loads((args.reception / "report.json").read_bytes()), coverage=receipts,
                  hashes={p.name: file_hash(p) for p in (HERE / "evaluate.py", HERE / "receive.py",
                          acoustic.HERE / "score.py", args.reception / "direct-slots.npz")},
                  template_f1_f2_f3_hz=TEMPLATES.tolist(), training_voices=n, evaluation_voices=len(TEST),
                  per_voice=by_voice, pooled=pooled, authored_discrimination_criterion_met=bool(eligible))
    with args.output.open("x") as f:
        f.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: [v["balanced_accuracy"], v["f1_mae_hz"], v["f2_mae_hz"]] for k, v in pooled.items()}))


if __name__ == "__main__":
    main()
