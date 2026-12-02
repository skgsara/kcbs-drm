"""Average interior received words for a same-token comparison against centre words."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from io import BytesIO
import json
from pathlib import Path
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
sys.path.insert(0, str(HERE.parent))
import evaluate as base


def interior(events):
    frames, labels, centres = [], [], []
    for event in events:
        chosen = base.selected([event])
        if not chosen:
            continue
        centre, label = chosen[0]
        # Frame k spans [k*20, (k+1)*20] ms.
        first = int(np.ceil((event["start"] + 0.010)*50 - 1e-8))
        stop = int(np.floor((event["end"] - 0.010)*50 + 1e-8))
        if stop-first >= 3 and first <= centre < stop:
            frames.append(np.arange(first, stop))
            labels.append(label)
            centres.append(centre)
    return frames, labels, centres


def encode(row):
    frames, labels, centres = interior(row["manual_events"])
    if not frames:
        return None
    k = np.concatenate(frames)
    raw, rate = sf.read(BytesIO(row["audio"]["bytes"]), dtype="float64")
    if rate != 16000 or raw.ndim != 1:
        raise ValueError("unexpected input format")
    up = resample_poly(raw, 2, 1)
    gain = min(0.1 / np.sqrt(np.mean(up**2)), 10**(-1/20) / np.max(np.abs(up)))
    pcm = np.clip(np.rint(32768 * gain * up), -32768, 32767).astype("<i2")
    with TemporaryDirectory() as temp:
        src, stream = (Path(temp) / name for name in ("in.pcm", "out.192"))
        pcm.tofile(src)
        subprocess.run([base.ENCODER, "-q", "-max_band", "SWB", "13200", "32", src, stream],
                       check=True, capture_output=True)
        words = base.direct_words(stream)
    if len(words) != (len(pcm)-310+639)//640:
        raise ValueError("unexpected compensated frame count")
    offsets = (k*320 + 160)[:, None] + np.arange(-320, 320)
    if np.min(offsets) < 0 or np.max(offsets) >= len(raw):
        raise ValueError("spectrum outside signal")
    power = np.abs(np.fft.rfft(raw[offsets] * np.hanning(640), 1024)) ** 2
    spectrum = np.log(np.maximum(power @ base.mel_weights().T, 1e-12))
    lengths = np.asarray([len(f) for f in frames])
    return (words[k], spectrum-spectrum.mean(axis=1, keepdims=True), lengths, np.asarray(labels),
            k == np.repeat(centres, lengths), row["speaker_id"], row["utterance_id"],
            base.normalized(row["transcript"]))


def prepare(parquet, cache, workers):
    import pyarrow.parquet as pq
    if base.digest(parquet) != base.SHA or base.digest(base.ENCODER) != base.ENCODER_SHA:
        raise ValueError("input or encoder checksum mismatch")
    data = pq.ParquetFile(parquet)
    names = ["speaker_id","utterance_id","transcript"]
    metadata = data.read(columns=names).to_pylist()
    splits, ngroups = base.prompt_halves(metadata)
    rows = (r for b in data.iter_batches(batch_size=24, columns=names+["audio","manual_events"]) for r in b.to_pylist())
    with ProcessPoolExecutor(workers) as pool:
        results = [v for v in pool.map(encode, rows, chunksize=5) if v is not None]
    words, clean, lengths, label, centre, speaker, uid, script = zip(*results)
    counts = [len(i) for i in label]
    if len(set(zip(speaker, uid))) != len(results):
        raise ValueError("duplicate utterance")
    np.savez_compressed(cache, words=np.vstack(words), clean=np.vstack(clean), lengths=np.concatenate(lengths),
                        y=np.concatenate(label), centre=np.concatenate(centre), speaker=np.repeat(speaker, counts),
                        uid=np.repeat(uid, counts), script=np.repeat(script, counts),
                        half=np.repeat([splits[u] for u in uid], counts), groups=ngroups, sources=len(results),
                        parquet_sha=base.SHA, encoder_sha=base.ENCODER_SHA)
    print(f"Prepared {sum(counts)} tokens from {len(results)} utterances", flush=True)


def setup(cache):
    with np.load(cache) as file:
        data = {k:file[k] for k in file.files}
    if str(data["parquet_sha"]) != base.SHA or str(data["encoder_sha"]) != base.ENCODER_SHA:
        raise ValueError("cache provenance mismatch")
    words = data["words"]
    if words[:, ~base.DIRECT].any():
        raise ValueError("unexpected opaque octet")
    mode = words[:, 0] >> 3
    mdct = mode >= 29
    mode_features = np.column_stack((mode[:,None] == np.arange(32), mdct & ((words[:,0]&4)==0),
                                     mdct & ((words[:,0]&4)!=0))).astype(float)
    direct = base.physical_features(words, np.broadcast_to(base.DIRECT, words.shape)).astype(float)
    data["token"] = np.repeat(np.arange(len(data["y"])), data["lengths"])
    if not np.all(np.bincount(data["token"][data["centre"]], minlength=len(data["y"])) == 1):
        raise ValueError("each token must have one centre")
    return data, dict(direct=direct, cat=base.categorical(words[:,base.DIRECT]), mode=mode_features,
                      octet0=base.categorical(words[:,:1]), clean=data["clean"])


def pooling(tokens, n_tokens):
    n = len(tokens)
    weight = 1/np.bincount(tokens, minlength=n_tokens)[tokens]
    return sparse.csr_matrix((weight, (tokens, np.arange(n))), shape=(n_tokens, n))


def fit_predict(train, frame_test, numeric, categorical, raw, pooled, y, weights):
    train_blocks, held_blocks = [], []
    if numeric:
        x = pooled[numeric][train]
        mean, scale = x.mean(axis=0), np.maximum(x.std(axis=0), 0.1)
        train_blocks.append((x-mean)/scale)
        held_blocks.append((raw[numeric][frame_test]-mean)/scale)
    if categorical:
        train_blocks.append(pooled[categorical][train])
        held_blocks.append(raw[categorical][frame_test])
    if len(train_blocks) > 1:
        x, xt = sparse.hstack(train_blocks).tocsr(), sparse.hstack(held_blocks).tocsr()
    else:
        x, xt = train_blocks[0], held_blocks[0]
    model = Ridge(alpha=20, solver="lsqr", tol=1e-6, max_iter=1500)
    model.fit(x, np.eye(6)[y[train]], sample_weight=weights)
    return model.predict(xt)


def move_frames(octet, token, rng):
    mapping = np.arange(len(octet))
    for value in np.unique(octet):
        group = np.flatnonzero(octet == value)
        ids, counts = np.unique(token[group], return_counts=True)
        if len(ids) == 1:
            continue
        # A circular shift of grouped tokens by the largest block size
        # achieves a complete derangement if no token occupies over half.
        groups = [rng.permutation(group[token[group] == i]) for i in rng.permutation(ids)]
        ordered = np.concatenate(groups)
        largest = counts.max()
        offset = (rng.integers(largest, len(group)-largest+1) if largest <= len(group)//2 else largest)
        mapping[ordered] = np.roll(ordered, offset)
    if not np.array_equal(octet, octet[mapping]):
        raise ValueError("shuffle changed first octet")
    return mapping


def accuracy(matrix):
    true_counts = matrix.sum(axis=-1)
    if np.any(true_counts == 0):
        raise ValueError("empty test class")
    return (np.diagonal(matrix, axis1=-2, axis2=-1)/true_counts).mean(axis=-1)


def evaluate_arm(arm, data, raw):
    y, speaker, uid, script, half = (data[k] for k in ("y","speaker","uid","script","half"))
    selection = data["centre"] if arm == "centre" else np.ones(len(data["token"]), bool)
    tokens = data["token"][selection]
    pool = pooling(tokens,len(y))
    blocks = {k:v[selection] for k,v in raw.items()}
    pooled = {k:pool@v for k,v in blocks.items()}
    names = {"direct":("direct","cat"), "mode":("mode",None), "octet0":(None,"octet0"), "clean":("clean",None)}
    rng = np.random.default_rng(61722)
    scores = {}
    for sp in base.SPEAKERS:
        matrices = {k:np.zeros((6,6),int) for k in names}
        shuffles = np.zeros((base.N_DRAWS,6,6),int)
        moved_frames = 0
        for h in (0,1):
            train, test = (speaker!=sp)&(half!=h), (speaker==sp)&(half==h)
            if any(set(c[train]) & set(c[test]) for c in (speaker,uid,script)):
                raise ValueError("leakage")
            weights = base.cell_weights(speaker[train],y[train])
            frame_test = test[tokens]
            ti = np.flatnonzero(test)
            local = np.searchsorted(ti,tokens[frame_test])
            aggregate = pooling(local,len(ti))
            for key,(numeric,cat) in names.items():
                logits = fit_predict(train,frame_test,numeric,cat,blocks,pooled,y,weights)
                matrices[key] += confusion_matrix(y[test], (aggregate@logits).argmax(axis=1), labels=base.LABELS)
                if key != "direct":
                    continue
                octet = data["words"][selection,0][frame_test]
                for j in range(base.N_DRAWS):
                    mapping = move_frames(octet,local,rng)
                    pred = (aggregate@logits[mapping]).argmax(axis=1)
                    moved_frames += int(np.sum(local[mapping] != local))
                    shuffles[j] += confusion_matrix(y[test],pred,labels=base.LABELS)
        scores[sp] = {k:float(accuracy(m)) for k,m in matrices.items()}
        scores[sp].update(shuffle=float(accuracy(shuffles).mean()),
                          moved_fraction=moved_frames/(base.N_DRAWS*int(np.sum(speaker[tokens]==sp))),
                          confusion={k:m.tolist() for k,m in matrices.items()},
                          mean_shuffle_confusion=shuffles.mean(axis=0).tolist())
    return scores


def verify_centres(data, parent_cache):
    expected = json.loads((HERE.parent / "result.json").read_text())["token_cache_sha256"]
    if base.digest(parent_cache) != expected:
        raise ValueError("parent token-cache fingerprint mismatch")
    keys = list(zip(data["speaker"], data["uid"], data["y"]))
    centres = data["centre"]
    words = data["words"][centres]
    clean = data["clean"][centres]
    with np.load(parent_cache) as parent:
        candidates = {}
        for j, (s, u, vowel) in enumerate(zip(parent["speaker"], parent["uid"], parent["y"])):
            candidates.setdefault((s, u, vowel), []).append(j)
        parent_words, parent_clean = parent["words"], parent["clean"]
        worst = 0.
        for i, key in enumerate(keys):
            matches = [j for j in candidates[key] if np.array_equal(words[i], parent_words[j])
                       and np.allclose(clean[i], parent_clean[j], atol=1e-10, rtol=0)]
            if len(matches) != 1:
                raise ValueError("failed unique centre provenance match")
            j = matches[0]
            candidates[key].remove(j)
            worst = max(worst, float(np.abs(clean[i]-parent_clean[j]).max()))
    return dict(matched=len(keys), parent_cache_sha256=expected, max_clean_log_power_difference=worst)


def run(cache, parent_cache=None):
    data, raw = setup(cache)
    verified = verify_centres(data, parent_cache) if parent_cache is not None else None
    arms = {arm:evaluate_arm(arm,data,raw) for arm in ("centre","pool")}
    models = ("direct","mode","octet0","shuffle","clean")
    medians = {arm:{key:float(np.median([r[key] for r in scores.values()])) for key in models}
               for arm,scores in arms.items()}
    direct_gain = {s:arms["pool"][s]["direct"]-arms["centre"][s]["direct"] for s in base.SPEAKERS}
    advantage = {s:arms["pool"][s]["direct"]-max(arms["pool"][s][k] for k in ("mode","octet0","shuffle"))
                 for s in base.SPEAKERS}
    effect = float(np.median(list(direct_gain.values())))
    margin = float(np.median(list(advantage.values())))
    clean_ok = medians["pool"]["clean"] >= 0.55
    return dict(corpus_sha256=base.SHA, encoder_sha256=base.ENCODER_SHA, source_url=base.SOURCE,
                script_sha256=base.digest(Path(__file__)), parent_script_sha256=base.digest(HERE.parent/"evaluate.py"),
                protocol_sha256=base.digest(HERE/"protocol.md"), cache_sha256=base.digest(cache),
                verified_centres=verified, tokens=len(data["y"]), frames=len(data["words"]), utterances=int(data["sources"]),
                prompt_groups=int(data["groups"]), frame_count_histogram=dict(sorted(Counter(map(int,data["lengths"])).items())),
                counts={s:np.bincount(data["y"][data["speaker"]==s],minlength=6).tolist() for s in base.SPEAKERS},
                classes=base.VOWELS, per_speaker=arms, medians=medians, direct_gain=direct_gain,
                pooled_advantage=advantage, median_direct_gain=effect, median_pooled_advantage=margin,
                material_duration_gain=(effect>=0.05 and sum(v>0 for v in direct_gain.values())>=5),
                pooled_clean_gate=clean_ok,
                pooled_material_gate=(clean_ok and margin>=0.10 and sum(v>0 for v in advantage.values())>=5))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("parquet",type=Path)
    p.add_argument("cache",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--workers",type=int,default=3)
    p.add_argument("--centre-cache", type=Path, help="verify centre observations against the parent experiment")
    args = p.parse_args()
    if not args.cache.exists():
        prepare(args.parquet,args.cache,args.workers)
    result = run(args.cache, args.centre_cache)
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print(result["medians"],flush=True)
