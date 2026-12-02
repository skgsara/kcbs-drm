"""Evaluate the two frozen, speaker-disjoint Seoul Corpus vowel folds."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.metrics import confusion_matrix

from prepare import HERE, CLASSES, FOLDS, LABEL_SHA, base
sys.path.insert(0, str(HERE.parent/"vowel-natural"/"duration"))
import evaluate_duration as duration

MODELS = {"direct": ("direct", "cat"), "mode": ("mode", None),
          "octet0": (None, "octet0"), "clean": ("clean", None)}
DRAWS = 32
SOUND_SHA = "62809cbc76651c857f0d1042f7d8678eb53eaf070bd19c91430a4db5b4eb2e30"


def load(root):
    metadata, parts = {}, []
    for speaker in sorted(FOLDS[0]+FOLDS[1]):
        directory = root/"prepared"/speaker
        doc = json.loads((directory/"manifest.json").read_text())
        if doc["recording"][:3] != speaker or doc["encoder_sha256"] != base.ENCODER_SHA:
            raise ValueError(f"unexpected stream or speaker for {speaker}")
        path = directory/"tokens.npz"
        if base.digest(path) != doc["files"]["tokens.npz"]:
            raise ValueError(f"token cache checksum mismatch for {speaker}")
        with np.load(path, allow_pickle=False) as data:
            part = {k:data[k] for k in data.files}
        part["speaker"] = np.repeat(speaker, len(part["y"]))
        parts.append(part)
        metadata[speaker] = doc
    d = {k:np.concatenate([p[k] for p in parts]) for k in parts[0]}
    words = d["words"]
    d["token"] = np.repeat(np.arange(len(d["y"])), d["length"])
    centers = np.bincount(d["token"][d["centre"]], minlength=len(d["y"]))
    if words[:, ~base.DIRECT].any() or np.any(centers != 1):
        raise ValueError("direct mask or frame-centre mismatch")
    mode = words[:, 0] >> 3
    mdct = mode >= 29
    modes = np.column_stack((mode[:, None] == np.arange(32), mdct & ((words[:,0]&4)==0), mdct & ((words[:,0]&4)!=0)))
    parts = np.array_split(words, max(1, int(np.ceil(len(words)/2048))))
    direct = np.vstack([base.physical_features(w, np.broadcast_to(base.DIRECT, w.shape)) for w in parts]).astype(float)
    raw = dict(direct=direct, cat=base.categorical(words[:,base.DIRECT]), mode=modes.astype(float),
               octet0=base.categorical(words[:,:1]), clean=d["clean"])
    return d, raw, metadata


def balanced(matrix):
    sums = matrix.sum(axis=-1)
    if np.any(sums == 0):
        return None
    return float((np.diag(matrix)/sums).mean())


def evaluate_arm(data, raw, center_only):
    y, speakers = data["y"], data["speaker"]
    select = data["centre"] if center_only else np.ones(len(data["words"]), bool)
    tokens = data["token"][select]
    pool = duration.pooling(tokens, len(y))
    blocks = {key: value[select] for key, value in raw.items()}
    pooled = {key:pool@value for key, value in blocks.items()}
    first = data["words"][select,0]
    rng = np.random.default_rng(61722)
    per_speaker, folds = {}, []
    for held, training in (FOLDS, FOLDS[::-1]):
        train, test = np.isin(speakers, training), np.isin(speakers, held)
        if np.any(train & test) or not np.all(train | test):
            raise ValueError("invalid train/test split")
        counts = Counter(zip(speakers[train], y[train]))
        weights = np.array([1/counts[sp,label] for sp,label in zip(speakers[train],y[train])])
        weights /= weights.mean()
        frame_test = test[tokens]
        logits = {key:duration.fit_predict(train, frame_test, n, c, blocks, pooled, y, weights)
                  for key, (n,c) in MODELS.items()}
        fold_matrices = {key:np.zeros((6,6), int) for key in MODELS}
        fold_shuffle = np.zeros((DRAWS,6,6),int)
        for speaker in held:
            target = np.flatnonzero(speakers == speaker)
            f = speakers[tokens[frame_test]] == speaker
            local = np.searchsorted(target, tokens[frame_test][f])
            aggregate = duration.pooling(local, len(target))
            matrices = {key:confusion_matrix(y[target], (aggregate@value[f]).argmax(axis=1), labels=base.LABELS)
                        for key,value in logits.items()}
            scores = {key:balanced(matrix) for key,matrix in matrices.items()}
            for key in MODELS:
                fold_matrices[key] += matrices[key]
            shuffle = np.zeros((DRAWS,6,6),int)
            moved = 0
            direct = logits["direct"][f]
            for j in range(DRAWS):
                mapping = duration.move_frames(first[frame_test][f], local, rng)
                moved += np.count_nonzero(local[mapping] != local)
                pred = (aggregate@direct[mapping]).argmax(axis=1)
                shuffle[j] = confusion_matrix(y[target], pred, labels=base.LABELS)
            fold_shuffle += shuffle
            scores["shuffle"] = balanced(shuffle.mean(axis=0))
            if scores["direct"] is not None:
                scores["advantage"] = scores["direct"] - max(scores[k] for k in ("mode", "octet0", "shuffle"))
            per_speaker[speaker] = dict(scores=scores, tokens=len(target),
                                        moved_fraction=float(moved/(DRAWS*len(local))))
        folds.append(dict(train=training, held=held, train_tokens=int(train.sum()), test_tokens=int(test.sum()),
                          scores={**{key:balanced(m) for key,m in fold_matrices.items()},
                                  "shuffle":balanced(fold_shuffle.mean(axis=0))},
                          confusion={key:m.tolist() for key,m in fold_matrices.items()},
                          shuffle_confusion=fold_shuffle.mean(axis=0).tolist()))
    scored = [v["scores"] for v in per_speaker.values() if v["scores"]["direct"] is not None]
    medians = {key:float(np.median([v[key] for v in scored])) for key in scored[0]}
    positive = sum(s["advantage"] > 0 for s in scored)
    return dict(folds=folds, speakers=per_speaker, medians=medians, positive=positive,
                scored_speakers=len(scored), passed=(medians["clean"]>=.55 and medians["advantage"]>=.10
                                                     and positive >= .75*len(scored)))


def score(root):
    if base.digest(root/"sound.tgz") != SOUND_SHA:
        raise ValueError("sound archive SHA-256 mismatch")
    data, raw, provenance = load(root)
    arms = {name:evaluate_arm(data, raw, name=="centre") for name in ("centre","interior")}
    gains = [arms["interior"]["speakers"][s]["scores"]["direct"]-arms["centre"]["speakers"][s]["scores"]["direct"]
             for s in sorted(provenance) if arms["centre"]["speakers"][s]["scores"]["direct"] is not None]
    mode = data["words"][:,0] >> 3
    scripts = [HERE/"prepare.py", Path(__file__).resolve(), HERE/"protocol.md",
               Path(base.__file__), Path(duration.__file__)]
    script_root = HERE.parents[3]
    for name in ("physical_features", "prepare_korean", "check_evs_origin", "evs_direct_acoustics", "evs_direct_gains",
                 "evs_direct_pulses", "evs_direct_subframe_pitch", "evs_direct_tbe", "received_acoustic_fields"):
        scripts.append(Path(sys.modules[name].__file__))
    return dict(corpus_url="https://www.openslr.org/113/", label_archive_sha256=LABEL_SHA, sound_archive_sha256=SOUND_SHA,
                scripts_sha256={str(p.relative_to(script_root)):base.digest(p) for p in scripts},
                provenance=provenance, classes=CLASSES,
                tokens=len(data["y"]), interior_frames=len(mode),
                frames_per_token=dict(sorted(Counter(map(int,data["length"])).items())),
                counts={s:np.bincount(data["y"][data["speaker"]==s],minlength=6).tolist() for s in sorted(provenance)},
                direct_interior_mode_index_counts=dict(sorted(Counter(map(int,mode)).items())),
                arms=arms, median_interior_minus_centre=float(np.median(gains)),
                positive_interior_minus_centre=sum(v>0 for v in gains))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = score(args.corpus.resolve())
    args.output.write_text(json.dumps(result, indent=2)+"\n")
    print({k:v["medians"] for k,v in result["arms"].items()}, flush=True)
