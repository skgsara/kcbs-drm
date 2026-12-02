"""Freeze 38 seconds of November 28 DRM-only spectral estimates and matched controls."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "synthesis"))
import score as spectral

DRM_HASH = "0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0"
MODEL_HASH = "872ea667c3fc14732eb518b9d2bb819880ccebac212450931e18a97d9fd20c30"
PROTOCOL_HASH = "29221958d4d58a7cdd1aec72c7e125341ba92659ed7f0c67b1b3f624f3073a77"
EDGES = (200, 350, 500, 700, 950, 1250, 1650, 2150, 2800, 3400)
FIRST_TICK = 3 * 43914151
VISIBLE = np.arange(33) % 3 != 1


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def validate_capture(path, receiver):
    report = json.loads((receiver / "report.json").read_text())
    recorded, rate = sf.read(report["source"], dtype="float32")
    if (digest(path) != DRM_HASH or recorded.shape != (3600000, 2) or rate != 12000
            or not np.array_equal(recorded, np.fromfile(path, "<f4").reshape(-1, 2))):
        raise ValueError("receiver input differs from the pinned DRM CF32")
    signal = json.loads((receiver / "signalling.json").read_text())
    if {row["service_id"] for row in signal["fac_services"]} != {"A00002"}:
        raise ValueError("unexpected service")
    return signal["blocks"]


def predict_bands(words, weights):
    matrix = spectral.acoustic_features(words, np.broadcast_to(VISIBLE, words.shape))
    observed = matrix[:, weights["band_keep"]]
    return np.clip(observed @ weights["band_coef"].T + weights["band_intercept"],
                   weights["band_low"], weights["band_high"])[1:-1]


def am_band_shape(bands):
    hz = np.fft.rfftfreq(spectral.WIDTH, 1 / spectral.RATE)
    # Same 25-Hz bin grid in the model and reference. Each FFT grid includes DC.
    log_magnitudes = np.stack([np.interp(spectral.BIN_MEL, spectral.CENTERS, row)
                               for row in bands])
    power = np.exp(2 * log_magnitudes)
    band_power = np.stack([power[:, (lo <= hz) & (hz < hi)].mean(axis=1)
                           for lo, hi in zip(EDGES[:-1], EDGES[1:])], axis=1)
    log_power = np.log(band_power)
    return log_power - log_power.mean(axis=1, keepdims=True)


def bin_shape(bands):
    return am_band_shape(bands).reshape(190, 10, 9).mean(axis=1)


def extract(receiver):
    projection = receiver / "transport/direct-slots.npz"
    with np.load(projection, allow_pickle=False) as data:
        ticks = data["ticks"].astype(np.int64)
        raw, mask = data["direct_octets"], data["direct_octet_mask"]
        if (ticks[0] != FIRST_TICK or not np.all(np.diff(ticks) > 0)
                or raw.shape != (len(ticks), 20, 33) or raw.dtype != np.uint8
                or mask.shape != raw.shape or mask.dtype != bool):
            raise ValueError("unexpected native timeline or matrix")
        coords = ((ticks - FIRST_TICK)[:, None] * 20 + np.arange(20)).ravel()
        need = np.arange(76*50 - 1, 114*50 + 1)
        idx = np.searchsorted(coords, need)
        if (not np.array_equal(coords[idx], need)
                or not np.all(mask.reshape(-1, 33)[idx] == VISIBLE)):
            raise ValueError("the fixed window and one context frame on each side must be received")
        words = np.zeros((len(idx), 33), np.uint8)
        words[:, VISIBLE] = raw.reshape(-1, 33)[idx][:, VISIBLE]
    return words, digest(projection)


def predict(capture, receiver, model, output):
    if digest(model) != MODEL_HASH or digest(HERE / "protocol.md") != PROTOCOL_HASH:
        raise ValueError("unexpected model or protocol")
    blocks = validate_capture(capture, receiver)
    words, projection = extract(receiver)
    with np.load(model, allow_pickle=False) as data:
        weights = {k: data[k] for k in ("band_coef", "band_keep", "band_intercept", "band_low", "band_high")}
    bands = predict_bands(words, weights)
    ordered = bin_shape(bands)
    modes = words[1:-1, 0]
    groups = [np.flatnonzero(modes == mode) + 1 for mode in np.unique(modes)]
    rng = np.random.Generator(np.random.PCG64(2026120201))
    shuffles = []
    for _ in range(199):
        identities = np.arange(len(words))
        for group in groups:
            identities[group] = rng.permutation(group)
        permuted = words[identities]
        if not np.array_equal(permuted[:, 0], words[:, 0]):
            raise AssertionError("mode changed")
        shuffles.append(bin_shape(predict_bands(permuted, weights)))
    controls = np.stack(shuffles)
    output.mkdir(parents=True, exist_ok=False)
    frozen = output / "spectra.npz"
    np.savez_compressed(frozen, ordered=ordered, controls=controls, log_bands=bands, modes=modes)
    receipt = dict(protocol_sha256=PROTOCOL_HASH, model_sha256=MODEL_HASH,
                   predictor_sha256=digest(Path(__file__)), drm_cf32_sha256=DRM_HASH,
                   native_projection_sha256=projection, native_blocks=blocks,
                   spectra_sha256=digest(frozen), nominal_drm_seconds=[76, 114],
                   first_tick=FIRST_TICK, frame_count=len(modes), complete_context_frames=2,
                   mode_octet_histogram={f"{modes[g[0]-1]:02x}": len(g) for g in groups},
                   predictors=len(controls)+1, binned_shape_dimensions=list(ordered.shape),
                   control_rms_temporal_and_band_std_about_mean=float(np.sqrt(controls.var(axis=0).mean())))
    (output / "inference.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("drm_cf32", "receiver", "model", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    predict(args.drm_cf32, args.receiver, args.model, args.output)
