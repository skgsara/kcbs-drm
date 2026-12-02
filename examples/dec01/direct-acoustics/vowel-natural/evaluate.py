"""Speaker- and prompt-disjoint vowel identification from received EVS octets."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy import sparse
from scipy.signal import resample_poly
from sklearn.linear_model import Ridge
from sklearn.metrics import confusion_matrix
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "speech-generalization"))
from physical_features import DIRECT, physical_features
from prepare_korean import direct_words

SHA = "d32d420a56b6631ce19a9172a8ee9678582fb4536714add3253f380cb3dd93ec"
SOURCE = ("https://huggingface.co/datasets/chikingsley/l2-arctic-manual-v5.0-16k/resolve/"
          "b7261545bc4e4a02910e9c85c659eb866e00db7a/data/validation-00000-of-00001.parquet")
SPEAKERS = ("MBMPS", "NCC", "SVBI", "THV", "YBAA", "YDCK")
VOWELS = ("AA", "AE", "EH", "IH", "IY", "UW")
ENCODER = ROOT / "work/evs_gcc_independent/EVS_cod"
ENCODER_SHA = "3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7"
LABELS = np.arange(len(VOWELS))
N_DRAWS = 32


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def prompt_halves(rows):
    # Connected components also block alternate punctuation/spellings of a given ID.
    parent = {}
    def root(node):
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node
    for row in rows:
        uid, script = row["utterance_id"], normalized(row["transcript"])
        parent[root(("text", script))] = root(("id", uid))
    by_component = {}
    for row in rows:
        uid = row["utterance_id"]
        by_component.setdefault(root(("id", uid)), set()).add(uid)
    halves = {}
    for group in by_component.values():
        half = hashlib.sha256(min(group).encode()).digest()[0] % 2
        halves.update(dict.fromkeys(group, half))
    return halves, len(by_component)


def normalized(transcript):
    return " ".join(re.findall(r"[a-z0-9]+", transcript.lower()))


def selected(events):
    result = []
    for e in events:
        start, end = e["start"], e["end"]
        label = e["perceived_phoneme"]
        if (label not in VOWELS or e["error_type"] != "correct"
                or label != e["canonical_phoneme"] or end - start < 0.07 - 1e-8):
            continue
        # One 20-ms frame centred at (k + 0.5)*0.02. Ties go to later frame.
        k = int(np.floor((start + end) * 25 + 1e-10))
        center = 0.02 * (k + 0.5)
        if min(center-start, end-center) >= 0.025 - 1e-8:
            result.append((k, VOWELS.index(label)))
    return result


def mel_weights():
    limits = 2595 * np.log10(1 + np.array([100, 7600]) / 700)
    edges = 700 * (10 ** (np.linspace(*limits, 34) / 2595) - 1)
    hz = np.fft.rfftfreq(1024, 1/16000)[None, :]
    low, mid, high = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    return np.maximum(np.minimum((hz-low)/(mid-low), (high-hz)/(high-mid)), 0)


def encode_row(row):
    examples = selected(row["manual_events"])
    if not examples:
        return None
    k, y = np.asarray(examples, dtype=int).T
    raw, rate = sf.read(BytesIO(row["audio"]["bytes"]), dtype="float64")
    if rate != 16000 or raw.ndim != 1 or abs(len(raw)/rate-row["audio_duration_sec"]) > 0.001:
        raise ValueError("unexpected input rate/length")
    up = resample_poly(raw, 2, 1)
    gain = min(0.1 / np.sqrt(np.mean(up**2)), 10**(-1/20) / np.max(np.abs(up)))
    pcm = np.clip(np.rint(32768 * gain * up), -32768, 32767).astype("<i2")
    with TemporaryDirectory() as temp:
        src, stream = (Path(temp) / name for name in ("in.pcm", "out.192"))
        pcm.tofile(src)
        subprocess.run([ENCODER, "-q", "-max_band", "SWB", "13200", "32", src, stream],
                       check=True, capture_output=True)
        words = direct_words(stream)
    # Stock lib_enc/encoder.c skips 9.6875 ms at 32 kHz to align the bitstream.
    if len(words) != (len(pcm) - 310 + 639) // 640:
        raise ValueError("unexpected encoder frame count")
    offsets = (k * 320 + 160)[:, None] + np.arange(-320, 320)
    if np.min(offsets) < 0 or np.max(offsets) >= len(raw):
        raise ValueError("spectral window outside source")
    power = np.abs(np.fft.rfft(raw[offsets] * np.hanning(640), 1024)) ** 2
    spectrum = np.log(np.maximum(power @ mel_weights().T, 1e-12))
    return (y, words[k], spectrum - spectrum.mean(axis=1, keepdims=True),
            row["speaker_id"], row["utterance_id"], normalized(row["transcript"]))


def prepare(parquet, cache, workers):
    import pyarrow.parquet as pq
    if digest(parquet) != SHA or digest(ENCODER) != ENCODER_SHA:
        raise ValueError("source/encoder hash differs from protocol")
    data = pq.ParquetFile(parquet)
    names = ["speaker_id", "utterance_id", "transcript"]
    metadata = data.read(columns=names).to_pylist()
    if len(metadata) != 899 or {r["speaker_id"] for r in metadata} != set(SPEAKERS):
        raise ValueError("unexpected public partition")
    splits, group_count = prompt_halves(metadata)
    rows = (row for batch in data.iter_batches(batch_size=24, columns=names + [
        "audio", "manual_events", "audio_duration_sec"]) for row in batch.to_pylist())
    with ProcessPoolExecutor(workers) as pool:
        results = [v for v in pool.map(encode_row, rows, chunksize=5) if v is not None]
    y, words, clean, speaker, uid, script = zip(*results)
    lengths = [len(a) for a in y]
    if len(set(zip(speaker, uid))) != len(results):
        raise ValueError("duplicate utterance IDs within speaker")
    np.savez_compressed(cache, y=np.concatenate(y), words=np.vstack(words), clean=np.vstack(clean),
                        speaker=np.repeat(speaker, lengths), uid=np.repeat(uid, lengths),
                        script=np.repeat(script, lengths), half=np.repeat([splits[u] for u in uid], lengths),
                        group_count=group_count, included=len(results), source_sha=SHA, encoder_sha=ENCODER_SHA)
    print(f"Prepared {sum(lengths)} tokens from {len(results)} eligible utterances", flush=True)


def categorical(x):
    n, width = x.shape
    columns = (x.astype(np.int32) + 256 * np.arange(width)).ravel()
    return sparse.csr_matrix((np.full(columns.size, 2.), (np.repeat(np.arange(n), width), columns)),
                             shape=(n, width * 256))


def features(train, test, direct, cat, mode, byte0, clean):
    def standardized(a):
        mean, scale = a[train].mean(axis=0), np.maximum(a[train].std(axis=0), 0.1)
        return (a[train]-mean)/scale, (a[test]-mean)/scale
    dx, dt = standardized(direct)
    return {
        "direct": (sparse.hstack((dx, cat[train])).tocsr(), sparse.hstack((dt, cat[test])).tocsr()),
        "mode": standardized(mode), "octet0": (byte0[train], byte0[test]), "clean": standardized(clean),
    }


def cell_weights(speaker, label):
    counts = Counter(zip(speaker, label))
    if len(counts) != 5 * len(VOWELS):
        raise ValueError("training cell missing")
    w = np.asarray([1/counts[sp, target] for sp, target in zip(speaker, label)])
    return w/w.mean()


def shifted_predictions(pred, octet, rng):
    mapped = np.arange(len(pred))
    for mode in np.unique(octet):
        members = np.flatnonzero(octet == mode)
        if len(members) > 1:
            seq = rng.permutation(members)
            mapped[seq] = np.roll(seq, rng.integers(1, len(seq)))
    return pred[mapped], np.sum(mapped != np.arange(len(mapped)))


def score(cache):
    with np.load(cache) as data:
        if str(data["source_sha"]) != SHA or str(data["encoder_sha"]) != ENCODER_SHA:
            raise ValueError("invalid cached provenance")
        y, words, clean, speaker, uid, script, half = (data[key] for key in
            ("y", "words", "clean", "speaker", "uid", "script", "half"))
        groups, included = int(data["group_count"]), int(data["included"])
    if words[:, ~DIRECT].any() or np.count_nonzero(DIRECT) != 22:
        raise ValueError("bad received-octet mask")
    mask = np.broadcast_to(DIRECT, words.shape)
    direct = physical_features(words, mask).astype(np.float64)
    mode_idx = words[:, 0] >> 3
    mdct = mode_idx >= 29
    mode = np.column_stack((mode_idx[:, None] == np.arange(32),
                            mdct & ((words[:, 0] & 4) == 0), mdct & ((words[:, 0] & 4) != 0)))
    cat, byte0 = categorical(words[:, DIRECT]), categorical(words[:, :1])
    per_speaker = {}
    rng = np.random.default_rng(61722)
    for sp in SPEAKERS:
        matrices = {name: np.zeros((6, 6), int) for name in ("direct", "mode", "octet0", "clean")}
        shuffle_matrices = np.zeros((N_DRAWS, 6, 6), int)
        swb_matrices = {name: np.zeros((6, 6), int) for name in matrices}
        swb_shuffle = np.zeros_like(shuffle_matrices)
        movable = 0
        splits = []
        for h in (0, 1):
            train, test = (speaker != sp) & (half != h), (speaker == sp) & (half == h)
            if any(set(col[train]) & set(col[test]) for col in (speaker, uid, script)):
                raise ValueError("evaluation leakage")
            # 3GPP TS 26.443 rom_com.c, acelp_sig_tbl 13.2 kb/s row.
            swb = np.isin(mode_idx[test], [10, 11, 12, 13, 14, 19, 20, 25, 26, 27, 28, 31])
            splits.append(dict(test_half=h, train_tokens=int(train.sum()), test_tokens=int(test.sum()),
                               train_prompts=len(set(uid[train])), test_prompts=len(set(uid[test]))))
            for name, (x, xt) in features(train, test, direct, cat, mode, byte0, clean).items():
                model = Ridge(alpha=20, solver="lsqr", tol=1e-6, max_iter=1500)
                model.fit(x, np.eye(6)[y[train]], sample_weight=cell_weights(speaker[train], y[train]))
                prediction = model.predict(xt).argmax(axis=1)
                matrices[name] += confusion_matrix(y[test], prediction, labels=LABELS)
                swb_matrices[name] += confusion_matrix(y[test][swb], prediction[swb], labels=LABELS)
                if name == "direct":
                    for j in range(N_DRAWS):
                        shuffled, moved = shifted_predictions(prediction, words[test, 0], rng)
                        shuffle_matrices[j] += confusion_matrix(y[test], shuffled, labels=LABELS)
                        swb_shuffle[j] += confusion_matrix(y[test][swb], shuffled[swb], labels=LABELS)
                    movable += int(moved)
        rates = {name: float(np.mean(np.diag(m)/m.sum(axis=1))) for name, m in matrices.items()}
        shuffle_scores = (np.diagonal(shuffle_matrices, axis1=1, axis2=2) / shuffle_matrices.sum(axis=2)).mean(axis=1)
        rates["shuffle"] = float(shuffle_scores.mean())
        rates["advantage"] = rates["direct"] - max(rates[x] for x in ("mode","octet0","shuffle"))
        swb_scores = {name: float(np.mean(np.diag(m)/m.sum(axis=1))) for name, m in swb_matrices.items()}
        swb_scores["shuffle"] = float(np.mean(np.diagonal(swb_shuffle, axis1=1, axis2=2) / swb_shuffle.sum(axis=2)))
        per_speaker[sp] = dict(scores=rates, swb_scores=swb_scores, swb_counts=swb_matrices["direct"].sum(axis=1).tolist(), counts=matrices["direct"].sum(axis=1).tolist(), splits=splits,
                               movable=movable, shuffle_sd=float(shuffle_scores.std()),
                               confusion={n: m.tolist() for n,m in matrices.items()},
                               mean_shuffle_confusion=shuffle_matrices.mean(axis=0).tolist())
    med = {k: float(np.median([r["scores"][k] for r in per_speaker.values()])) for k in rates}
    positive = sum(r["scores"]["advantage"] > 0 for r in per_speaker.values())
    mode_hist = Counter(map(int, mode_idx))
    return dict(source_url=SOURCE, source_sha256=SHA, encoder_sha256=ENCODER_SHA, encoded_utterances=included,
                eligible_tokens=len(y), prompt_groups=groups, vowel_order=VOWELS, mode_index_counts=dict(sorted(mode_hist.items())),
                per_speaker=per_speaker, medians=med, positive_speakers=positive, clean_gate=med["clean"]>=0.55,
                material_direct_gate=med["clean"]>=0.55 and med["advantage"]>=0.10 and positive>=5,
                protocol_sha256=digest(HERE/"protocol.md"), script_sha256=digest(Path(__file__)),
                feature_script_sha256=digest(HERE.parent/"speech-generalization"/"physical_features.py"),
                token_cache_sha256=digest(cache))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("parquet", type=Path)
    p.add_argument("cache", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--workers", type=int, default=3)
    args = p.parse_args()
    if not args.cache.exists():
        prepare(args.parquet, args.cache, args.workers)
    result = score(args.cache)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(result["medians"], flush=True)
