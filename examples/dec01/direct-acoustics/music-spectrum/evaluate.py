"""Measure music spectral reconstruction on the five pinned A1 development recordings."""
import argparse
import json
from dataclasses import dataclass
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy import sparse
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE.parent / "speech-generalization"),
                str(ROOT / "examples/nov30/byte-sensitivity"), str(ROOT / "scripts")]
from compare import file_digest, original, spectrum_shape_db
import build_mask_benchmark as bench
from check_evs_origin import PROJECTED_OCTETS
import steady

NAMES = ("librosa-brahms", "librosa-fishin", "librosa-vibeace", "wangjaesan-02-seashore", "nov27-programme")


@dataclass
class Music:
    name: str
    x: sparse.csr_matrix
    bands: np.ndarray
    modes: np.ndarray
    pcm: np.ndarray
    curve: list
    provenance: dict


def prepare(name, cache):
    source, = [s for s in bench.SOURCES if s["name"] == name and s["split"] == "syn-dev"]
    pinned = json.loads((cache / (name + ".json")).read_bytes())
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        pcm, receipt = bench.source_audio(source, cache, tmp)
        frames, stream = bench.encode(bench.normalise(pcm)[0], tmp, name)
        if (receipt["sha256"] != pinned["input_sha256"] or file_digest(stream) != pinned["encoder_stream_sha256"]
                or frames.shape != (pinned["frames"], 33)):
            raise ValueError(f"pinned A1 source mismatch for {name}")
        clean = steady.decode(frames, np.ones(len(frames), bool), tmp).astype("<i2")
    assert len(clean) == len(frames) * original.HOP
    mask = np.broadcast_to(np.isin(np.arange(33), PROJECTED_OCTETS), frames.shape)
    observed = np.where(mask, frames, np.uint8(0))
    rows = json.loads((cache / (name + ".curves.json")).read_bytes())["rows"]
    curve = []
    for percentage in steady.ERASURE:
        values = [r["lsd_lo"] for r in rows if r["strategy"] == f"erasure_{percentage}"]
        if len(values) != 3:
            raise ValueError(f"incomplete calibration at {percentage}")
        curve.append(float(np.mean(values)))
    if np.any(np.diff(curve) <= 0):
        raise ValueError(f"nonmonotone low-band calibration for {name}")
    return Music(name, original.acoustic_features(observed, mask), original.spectral_labels(clean),
                 observed[:, 0], clean, curve, {k: pinned[k] for k in ("input_sha256", "encoder_stream_sha256")})


def predict(target, donors):
    x = sparse.vstack([item.x for item in donors], format="csr")
    bands = np.concatenate([item.bands for item in donors])
    used = np.bincount(x.indices, minlength=x.shape[1]) > 0
    model = Ridge(alpha=50., solver="lsqr", tol=1e-5, max_iter=500).fit(x[:, used], bands)
    return np.clip(model.predict(target.x[:, used]), bands.min(axis=0), bands.max(axis=0))


def diagnostic_waveforms(target, predicted, ordinal):
    """Change amplitude or phase independently in a shared reference STFT."""
    hop, width = original.HOP, original.WIDTH
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(target.pcm, (hop // 2, hop // 2)), width)[::hop]
    rng = np.random.default_rng([20261202, ordinal])
    outputs = {k: np.zeros(len(target.pcm) + hop) for k in ("all_magnitudes_noise", "estimated_true_phase", "identity")}
    norm = np.zeros_like(outputs["identity"])
    for i, frame in enumerate(frames):
        true = np.fft.rfft(frame * original.WINDOW)
        phase = rng.uniform(-np.pi, np.pi, len(true))
        phase[[0, -1]] = np.where(phase[[0, -1]] >= 0, 0, np.pi)
        magnitude = np.exp(np.interp(original.BIN_MEL, original.CENTERS, predicted[i]))
        phases_and_magnitudes = (np.abs(true) * np.exp(1j * phase), magnitude * np.exp(1j * np.angle(true)), true)
        window = slice(i * hop, i * hop + width)
        for out, spec in zip(outputs.values(), phases_and_magnitudes, strict=True):
            out[window] += np.fft.irfft(spec) * original.WINDOW
        norm[window] += original.WINDOW ** 2
    valid = slice(hop // 2, hop // 2 + len(target.pcm))
    return {key: samples[valid] / norm[valid] for key, samples in outputs.items()}


def measure(sources, index):
    target = sources[index]
    donors = [source for source in sources if source is not target]
    predicted = predict(target, donors)
    rng = np.random.default_rng([20261211, index])
    order = np.arange(len(predicted))
    for mode in np.unique(target.modes):
        loc = np.flatnonzero(target.modes == mode)
        order[loc] = rng.permutation(loc)
    controls = diagnostic_waveforms(target, predicted, index)
    arms, spectra = {}, {}
    for key, labels in (("ordered", predicted), ("within_mode_shuffle", predicted[order]), ("true_bands", target.bands)):
        controls[key] = original.synthesize(labels, index)
        if key != "true_bands":
            spectra[key] = dict(shape_rmse_db=spectrum_shape_db(target.bands, labels),
                                log_band_level_spearman=float(spearmanr(labels.mean(1), target.bands.mean(1)).statistic))
    for key, wave in controls.items():
        if wave.shape != target.pcm.shape or not np.all(np.isfinite(wave)):
            raise ValueError("invalid output waveform")
        rounded = np.rint(wave)
        quantized = np.clip(rounded, -32768, 32767).astype("<i2")
        if key == "identity" and not np.array_equal(quantized, target.pcm):
            raise ValueError("identity STFT failed to reproduce PCM")
        lsd = steady.metrics(quantized.astype(np.float32), target.pcm.astype(np.float32), False)["lsd_lo"]
        arms[key] = dict(lsd_lo_db=lsd, equivalent_erasure_percent=equivalent(lsd, target.curve),
                         saturated_fraction=float(np.mean((rounded < -32768) | (rounded > 32767))))
    return dict(target=target.name, donors=[s.name for s in donors], frames=len(predicted), **target.provenance,
                lsd_lo_erasure_calibration_db=target.curve, arms=arms, spectrum=spectra)


def equivalent(lsd, curve):
    return ">75" if lsd > curve[-1] else float(np.interp(lsd, curve, steady.ERASURE))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--a1", type=Path, default=original.BASELINE)
    args = p.parse_args()
    with threadpool_limits(1):
        sources = [prepare(name, args.a1) for name in NAMES]
        folds = []
        for i in range(len(sources)):
            folds.append(measure(sources, i))
            print(sources[i].name, "complete", flush=True)
    medians = {}
    for key in folds[0]["arms"]:
        values = [f["arms"][key] for f in folds]
        erasures = sorted((r["equivalent_erasure_percent"] for r in values), key=lambda x: 76 if x == ">75" else x)
        medians[key] = dict(lsd_lo_db=float(np.median([r["lsd_lo_db"] for r in values])), equivalent_erasure_percent=erasures[2])
    gains = [f["arms"]["within_mode_shuffle"]["lsd_lo_db"] - f["arms"]["ordered"]["lsd_lo_db"] for f in folds]
    def below_25(value):
        return isinstance(value, (int, float)) and value < 25
    paths = (Path(__file__), HERE / "protocol.md", original.HERE / "score.py",
             HERE.parent / "speech-generalization/compare.py", ROOT / "examples/nov30/byte-sensitivity/steady.py",
             bench.EVS_COD, bench.EVS_DEC)
    result = dict(protocol_sha256=file_digest(HERE / "protocol.md"), files={str(x.relative_to(ROOT)): file_digest(x) for x in paths},
                  erasure_calibration_percent=list(steady.ERASURE), folds=folds, medians=medians,
                  paired_lsd_benefit_db=gains, broadcast_music_demo_eligible=bool(min(gains) > 0 and
                  below_25(medians["ordered"]["equivalent_erasure_percent"]) and
                  below_25(folds[-1]["arms"]["ordered"]["equivalent_erasure_percent"])))
    with args.output.open("x") as f:
        f.write(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
