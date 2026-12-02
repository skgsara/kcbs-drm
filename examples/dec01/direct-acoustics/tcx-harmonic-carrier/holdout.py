"""Hold each public A1 music recording out of a two-recording acoustic spectrum fit."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy import sparse
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
MUSIC = HERE.parent / "on-air-music-quality"
sys.path[:0] = [str(MUSIC), str(HERE.parent / "speech-generalization")]
from predict import DONORS, VISIBLE, digest, model, synthesize
from evaluate import PERCENT, lsd
from prepare_korean import direct_words
from carrier import field_evidence, render, shuffle_evidence

BINARIES = model.ROOT / "work/evs_gcc_independent"


@dataclass
class Recording:
    name: str
    stream: Path
    words: np.ndarray
    features: sparse.csr_matrix
    provenance: dict


def prepare(name, filename, cache, scratch):
    manifest = json.loads((cache / (name + ".json")).read_text())
    source = cache / "sources" / name / filename
    if digest(source) != manifest["input_sha256"]:
        raise ValueError(f"{name} input digest mismatch")
    scratch.mkdir()
    stream = model.envelope.create_stream(source, 90, BINARIES / "EVS_cod", scratch)
    if digest(stream) != manifest["encoder_stream_sha256"]:
        raise ValueError(f"{name} stream digest mismatch")
    words = direct_words(stream)
    if len(words) != manifest["frames"] or np.any(words[:, ~VISIBLE]):
        raise ValueError(f"{name} frame count or projection mismatch")
    x = model.acoustic_features(words, np.broadcast_to(VISIBLE, words.shape))
    return Recording(name, stream, words, x, dict(input_sha256=manifest["input_sha256"],
                     encoder_stream_sha256=manifest["encoder_stream_sha256"]))


def stock_pcm(recording):
    path = recording.stream.parent / "stock.pcm"
    subprocess.run([BINARIES / "EVS_dec", "-q", "32", recording.stream, path], check=True, capture_output=True)
    frame_pcm = np.fromfile(path, "<i2").reshape(-1, model.HOP)
    if len(frame_pcm) != len(recording.words):
        raise ValueError(f"{recording.name} reference length mismatch")
    return frame_pcm


def fit_spectrum(donors):
    features = sparse.vstack([s.features for s in donors], format="csr")
    bands = np.concatenate([model.spectral_labels(stock_pcm(s).ravel()) for s in donors])
    keep = np.bincount(features.indices, minlength=features.shape[1]) > 0
    ridge = Ridge(alpha=50., solver="lsqr", tol=1e-5, max_iter=500).fit(features[:, keep], bands)
    return ridge, keep, bands.min(axis=0), bands.max(axis=0)


def render_direct(fitted, words, features):
    """Target authority stops at the direct projection and its derived feature matrix."""
    ridge, keep, low, high = fitted
    bands = np.clip(ridge.predict(features[:, keep]), low, high)
    coords = np.arange(len(words), dtype=np.int64)
    bounds = field_evidence(words)
    control = shuffle_evidence(bounds, words[:, 0])
    if any((a is None) != (b is None) for a, b in zip(bounds, control, strict=True)):
        raise ValueError("shuffle changed eligible frame times")
    signals = {
        "noise": synthesize(bands, coords),
        "ordered": render(bands, coords, bounds),
        "within_mode_shuffle": render(bands, coords, control),
    }
    evidence = dict(eligible=sum(a is not None for a in bounds),
                    interval_pairs_changed=sum(a != b for a, b in zip(bounds, control, strict=True)))
    return signals, evidence, sha256(bands.astype("<f4").tobytes()).hexdigest()


def curve(path, name):
    rows = json.loads(path.read_text())["rows"]
    means = []
    for percentage in PERCENT:
        r = [r for r in rows if r["source"] == name and r["strategy"] == f"erasure_{percentage}"]
        if sorted(x["draw"] for x in r) != [0, 1, 2]:
            raise ValueError(f"{name} calibration is incomplete")
        means.append(float(np.mean([x["lsd_lo"] for x in r])))
    if np.any(np.diff(means) <= 0):
        raise ValueError(f"{name} calibration is nonmonotone")
    return means


def measure(target, donors, cache):
    signals, evidence, bands_hash = render_direct(fit_spectrum(donors), target.words, target.features)
    reference = stock_pcm(target)
    curve_file = cache / (target.name + ".curves.json")
    calibration = curve(curve_file, target.name)
    arms = {}
    for name, signal in signals.items():
        if signal.shape != reference.shape or not np.isfinite(signal).all():
            raise ValueError(f"{name} invalid candidate waveform")
        rounded = np.rint(signal)
        q = np.clip(rounded, -32768, 32767).astype("<i2")
        loss, active = lsd(q, reference)
        if active == 0:
            raise ValueError("no active reference frames")
        eq = ">75" if loss > calibration[-1] else float(np.interp(loss, calibration, PERCENT))
        arms[name] = dict(lsd_low_db=loss, equivalent_erasure_percent=eq, active_frames=active,
                          clipped_fraction=float(np.mean((rounded < -32768) | (rounded > 32767))),
                          waveform_sha256=sha256(q.tobytes()).hexdigest())
    return dict(target=target.name, donors=[d.name for d in donors], frames=len(target.words), **evidence,
                **target.provenance, decoded_pcm_sha256=sha256(reference.tobytes()).hexdigest(),
                predicted_spectrum_sha256=bands_hash, calibration_sha256=digest(curve_file),
                lsd_low_erasure_curve_db=calibration, arms=arms,
                benefit_vs_noise_db=arms["noise"]["lsd_low_db"] - arms["ordered"]["lsd_low_db"],
                benefit_vs_shuffle_db=arms["within_mode_shuffle"]["lsd_low_db"] - arms["ordered"]["lsd_low_db"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a1", type=Path, default=model.BASELINE)
    parser.add_argument("--output", type=Path, default=HERE / "holdout-result.json")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp, threadpool_limits(limits=1):
        pool = [prepare(name, file, args.a1, Path(tmp) / name) for name, file in DONORS]
        folds = []
        for target in pool:
            folds.append(measure(target, [s for s in pool if s is not target], args.a1))
            print(f"{target.name} complete", flush=True)
    medians = {key: float(np.median([f[key] for f in folds]))
               for key in ("benefit_vs_noise_db", "benefit_vs_shuffle_db")}
    rates = [f["arms"]["ordered"]["equivalent_erasure_percent"] for f in folds]
    median_erasure = sorted(rates, key=lambda x: 100 if x == ">75" else x)[1]
    passed = min(medians.values()) >= 0.10 and all(f[k] > 0 for f in folds for k in medians)
    files = (Path(__file__), HERE / "holdout-protocol.md", HERE / "carrier.py", MUSIC / "predict.py",
             MUSIC / "evaluate.py", HERE.parent / "speech-generalization/prepare_korean.py",
             model.HERE / "score.py", model.PREPARER, model.ROOT / "scripts/evs_direct_tcx_pitch.py",
             BINARIES / "EVS_cod", BINARIES / "EVS_dec")
    receipt = dict(folds=folds, erasure_percent=list(PERCENT), median_paired=medians,
                   median_ordered_equivalent_erasure_percent=median_erasure, material_benefit=passed,
                   median_below_25_percent=median_erasure != ">75" and median_erasure < 25,
                   hashes={str(p.relative_to(model.ROOT)): digest(p) for p in files})
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
