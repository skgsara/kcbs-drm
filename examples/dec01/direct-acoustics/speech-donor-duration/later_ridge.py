"""Reproduce the four unmodified donor-only Ridge models on later Seoul speech."""
import argparse
from hashlib import sha256, file_digest
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

import numpy as np
from scipy import sparse
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
ROOT = ACOUSTICS.parents[2]
sys.path.insert(0, str(ACOUSTICS / "speech-generalization"))
import compare as training
from prepare_korean import direct_words, prior

WORK = ROOT / "work/dec02-spectrum/speech-donor-duration"
OLD = ROOT / "work/dec02-spectrum/intelligibility-training/ridge"
BEFORE = ROOT / "work/dec01-iq/seoul-speech/prepared"
BASE = ROOT / "work/dec02-spectrum/partial-speech-rf/model.npz"
REGISTERED = "79cb624920788de01a09a7cae998d05ca47665d0d4e68ada7929eff5e0880a6d"
BASE_HASH = "872ea667c3fc14732eb518b9d2bb819880ccebac212450931e18a97d9fd20c30"
DONORS = ("s01", "s06", "s07", "s12", "s16", "s17", "s21", "s22", "s26", "s31", "s32", "s37")
VISIBLE = np.arange(33) % 3 != 1
FIELDS = ("band_keep", "band_coef", "band_intercept", "band_low", "band_high")


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def check(path, expected):
    if digest(path) != expected:
        raise ValueError(f"Invalid registered input {path}")


def save_json(path, row):
    with NamedTemporaryFile("w", dir=path.parent, delete=False) as out:
        json.dump(row, out, indent=2, allow_nan=False)
        out.write("\n")
    Path(out.name).replace(path)


def features(words):
    if words.shape[1:] != (33,) or words.dtype != np.uint8 or words[:, ~VISIBLE].any():
        raise ValueError("Expected 22 projected clear octets and zero-filled unknown columns")
    return prior.acoustic_features(words, np.broadcast_to(VISIBLE, words.shape))


def fit_or_load(fold, output, registration):
    donors = [row for i, row in enumerate(registration["A1"]) if i != fold]
    source_info = dict(excluded_A1=registration["A1"][fold]["name"], donors=donors,
                       extra=registration["RAVDESS"])
    if fold == 0:
        check(BASE, BASE_HASH)
        with np.load(BASE, allow_pickle=False) as archive:
            metadata = json.loads(str(archive["metadata"]))
            if ([r["source"] for r in metadata["donors"]] != [r["name"] for r in donors]
                    or metadata["augmentation"] != source_info["extra"]):
                raise ValueError("Frozen fold-0 model has different training sources")
            weights = {name: archive[name] for name in FIELDS}
        return weights, dict(source_info, trained_model_sha256=BASE_HASH, origin="registered archive")
    # Access only this particular fold's three allowed training recordings.
    x, y = [], []
    for row in donors:
        directory = ROOT / "work/dec01-iq/issue4-acelp/run1" / row["name"]
        stream, pcm = directory / "speech.192", directory / "clean.pcm"
        check(stream, row["stream_sha256"])
        check(pcm, row["pcm_sha256"])
        x.append(features(direct_words(stream)))
        y.append(prior.spectral_labels(np.fromfile(pcm, "<i2")))
    extra_x, extra_y, info = training.read_extra(training.DEFAULT_MANIFEST)
    if info != registration["RAVDESS"] or len(extra_y) != 24000:
        raise ValueError("Different RAVDESS training augmentation")
    design = sparse.vstack([*x, extra_x], format="csr")
    labels = np.concatenate([*y, extra_y])
    keep = np.bincount(design.indices, minlength=design.shape[1]) > 0
    model = Ridge(alpha=50., solver="lsqr", tol=1e-5, max_iter=500).fit(design[:, keep], labels)
    weights = dict(band_keep=keep, band_coef=model.coef_, band_intercept=model.intercept_,
                   band_low=labels.min(axis=0), band_high=labels.max(axis=0))
    fingerprint = {name: sha256(a.tobytes()).hexdigest() for name, a in weights.items()}
    return weights, dict(source_info, origin="refit registered design", array_sha256=fingerprint)


def predict(words, weights):
    design = features(words)[:, weights["band_keep"]]
    bands = np.clip(design @ weights["band_coef"].T + weights["band_intercept"],
                    weights["band_low"], weights["band_high"])
    if bands.shape != (len(words), 32) or bands.dtype != np.float32 or not np.isfinite(bands).all():
        raise ValueError("Invalid Ridge predictions")
    return bands


def fit(fold, work):
    out = work / "ridge"
    out.mkdir(parents=True, exist_ok=True)
    check(OLD / "manifest.json", REGISTERED)
    registry = json.loads((OLD / "manifest.json").read_bytes())
    weights, training_info = fit_or_load(fold, out, registry)
    excluded = registry["A1"][fold]["name"]
    previous = next(row["outputs"] for row in registry["fits"] if row["excluded_A1"] == [excluded])
    pins = {Path(row["file"]).stem: row for row in previous}
    results = {}
    for name in DONORS:
        stream = BEFORE / name / "speech.192"
        check(stream, registry["Seoul"][name]["stream_sha256"])
        words = direct_words(stream)
        if (words.shape != (12000, 33)
                or sha256(words[:, VISIBLE].tobytes()).hexdigest() != registry["Seoul"][name]["direct_octets_sha256"]):
            raise ValueError(f"{name} unmatched early direct projection")
        # Include one additional word for the final retained spectral feature's right context.
        actual = predict(words[:2401], weights)[:2400]
        pin = pins[name]
        prior_path = OLD / pin["file"]
        check(prior_path, pin["sha256"])
        reference = np.load(prior_path, allow_pickle=False)
        error = float(np.max(np.abs(actual - reference)))
        if error > 1e-5:
            raise ValueError(f"Fold {fold} {name} original Ridge has drifted by {error}")
        results[name] = dict(max_abs_error=error, byte_identical=np.array_equal(actual, reference),
                             earlier_bands_sha256=pin["sha256"], original_stream_sha256=registry["Seoul"][name]["stream_sha256"])
    model_dir = out / "models"
    model_dir.mkdir(exist_ok=True)
    path = model_dir / f"fold-{fold}.npz"
    with NamedTemporaryFile("wb", dir=model_dir, delete=False) as store:
        np.savez_compressed(store, **weights)
    Path(store.name).replace(path)
    record = dict(fold=fold, model_sha256=digest(path), original_manifest_sha256=REGISTERED,
                  training=training_info, original_donor_prefix_checks=results)
    save_json(model_dir / f"fold-{fold}.json", record)
    print(f"Fold {fold} validated on all 12 earlier donor prefixes", flush=True)


def project(fold, work):
    out = work / "ridge"
    model_dir = out / "models"
    report = json.loads((model_dir / f"fold-{fold}.json").read_bytes())
    path = model_dir / f"fold-{fold}.npz"
    check(path, report["model_sha256"])
    with np.load(path, allow_pickle=False) as archive:
        weights = {name: archive[name] for name in FIELDS}
    dest = out / f"fold-{fold}"
    dest.mkdir(exist_ok=True)
    outputs = {}
    for name in DONORS:
        directory = work / "later" / name
        pin = json.loads((directory / "manifest.json").read_bytes())
        if pin["speaker"] != name or pin["frames"] != 12000:
            raise ValueError("Unexpected later speaker or duration")
        stream = directory / "speech.192"
        check(stream, pin["files"]["speech.192"])
        words = direct_words(stream)
        if words.shape != (12000, 33) or sha256(words[:, VISIBLE].tobytes()).hexdigest() != pin["direct_octets_sha256"]:
            raise ValueError(f"Different projected bytes for {name}")
        bands = predict(words, weights)
        path = dest / (name + ".npy")
        with NamedTemporaryFile("wb", dir=dest, delete=False) as store:
            np.save(store, bands, allow_pickle=False)
        Path(store.name).replace(path)
        outputs[name] = dict(frames=len(bands), direct_octets_sha256=pin["direct_octets_sha256"],
                             source_flac_sha256=pin["source_sha256"], stream_sha256=pin["files"]["speech.192"],
                             manifest_sha256=digest(directory / "manifest.json"), sha256=digest(path))
    save_json(out / f"fold-{fold}.json", dict(report, later=outputs, script_sha256=digest(Path(__file__))))
    print(f"Fold {fold} complete, 12 x 12,000 frames", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("fit", "project"))
    parser.add_argument("--fold", type=int, choices=range(4), required=True)
    parser.add_argument("--work", type=Path, default=WORK)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        (fit if args.stage == "fit" else project)(args.fold, args.work)
