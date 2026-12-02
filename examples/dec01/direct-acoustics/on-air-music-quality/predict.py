"""Train the three-donor acoustic model and predict one receiver's direct projection in memory."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from scipy import sparse
from sklearn.linear_model import Ridge

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "synthesis"))
import score as model

VISIBLE = np.arange(33) % 3 != 1
DONORS = (
    ("librosa-brahms", "Hungarian_Dance_number_5_-_Allegro_in_F_sharp_minor_(string_orchestra).hq.ogg"),
    ("librosa-fishin", "Karissa_Hobbs_-_Lets_Go_Fishin.hq.ogg"),
    ("librosa-vibeace", "Kevin_MacLeod_-_Vibe_Ace.hq.ogg"),
)
PROJECTIONS = {
    "3205": ("c3a47ab1cbe110e3cb428660273dc3204acad4dd489a1a2d0509b5c49fa7190c",
             "14278c29def1ddaaf3a56a9e9b3ba6c6751873c444c4f3cc88aa11880ef3ff06"),
    "6140": ("9f708e4e206605ad934d9dcddeb183b7f0a011f631b7a998674aa74c5662c6ab",
             "8b4cd5ad3caa7ca69fe1240158d1d437df0ab35d3fa78e7a1312deaede12346c"),
}
digest = model.envelope.sha256


def train(cache):
    xx, yy, sources = [], [], []
    binaries = model.ROOT / "work/evs_gcc_independent"
    for name, filename in DONORS:
        pinned = json.loads((cache / (name + ".json")).read_text())
        source = cache / "sources" / name / filename
        if digest(source) != pinned["input_sha256"]:
            raise ValueError(f"invalid {name} source")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            stream = model.envelope.create_stream(source, 90, binaries / "EVS_cod", tmp)
            if digest(stream) != pinned["encoder_stream_sha256"]:
                raise ValueError(f"invalid {name} encoding")
            rows = np.fromfile(stream, "<u2").reshape(-1, 266)
            if len(rows) != pinned["frames"] or not np.all(rows[:, :2] == [0x6b21, 264]):
                raise ValueError("invalid donor frames")
            raw = tmp / "stock.pcm"
            subprocess.run([binaries / "EVS_dec", "-q", "32", stream, raw], capture_output=True, check=True)
            words = np.zeros((len(rows), 33), np.uint8)
            words[:, VISIBLE] = np.packbits(rows[:, 2:][:, np.repeat(VISIBLE, 8)] == 0x81, axis=1)
            mask = np.broadcast_to(VISIBLE, words.shape)
            xx.append(model.acoustic_features(words, mask))
            yy.append(model.spectral_labels(np.fromfile(raw, "<i2")))
            sources.append(dict(name=name, frames=len(words), input_sha256=digest(source),
                                stream_sha256=digest(stream), pcm_sha256=digest(raw)))
    x, y = sparse.vstack(xx, format="csr"), np.concatenate(yy)
    keep = np.bincount(x.indices, minlength=x.shape[1]) > 0
    fit = Ridge(alpha=50., solver="lsqr", tol=1e-5, max_iter=500).fit(x[:, keep], y)
    return (fit, keep, y.min(axis=0), y.max(axis=0)), sources


def synthesize(bands, coords):
    hop, width = model.HOP, model.WIDTH
    out = np.zeros(len(coords) * hop + hop)
    norm = np.zeros_like(out)
    for i, (b, coord) in enumerate(zip(bands, coords, strict=True)):
        coord = int(coord)
        rng = np.random.Generator(np.random.PCG64([20261212, coord & 0xffffffff, coord >> 32]))
        phase = rng.uniform(-np.pi, np.pi, len(model.BIN_MEL))
        phase[[0, -1]] = np.where(phase[[0, -1]] >= 0, 0., np.pi)
        mag = np.exp(np.interp(model.BIN_MEL, model.CENTERS, b))
        win = slice(i*hop, i*hop + width)
        out[win] += np.fft.irfft(mag*np.exp(1j*phase)) * model.WINDOW
        norm[win] += model.WINDOW ** 2
    sl = slice(hop // 2, hop // 2 + len(coords)*hop)
    return (out[sl] / norm[sl]).reshape(-1, hop)


def infer_one(fit_bundle, projection):
    """Caller supplies one receiver only; no reference ledger, targets or calibration."""
    with np.load(projection, allow_pickle=False) as data:
        ticks = data["ticks"].astype(np.int64)
        raw, mask = data["direct_octets"], data["direct_octet_mask"]
        if raw.shape != (len(ticks), 20, 33) or raw.dtype != np.uint8 or mask.shape != raw.shape or mask.dtype != bool:
            raise ValueError("invalid projection")
        available = mask[:, :, VISIBLE].all(axis=2)
        coordinates = (ticks[:, None]*20 + np.arange(20))[available]
        words = np.where(VISIBLE, raw[available], np.uint8(0))
    if len(coordinates) == 0 or np.any(np.diff(coordinates) <= 0):
        raise ValueError("empty, repeated or unordered slot coordinates")
    runs = np.split(np.arange(len(coordinates)), np.flatnonzero(np.diff(coordinates) != 1) + 1)
    fit, used, lo, hi = fit_bundle
    pred = np.empty((len(words), model.BANDS), np.float32)
    for run in runs:
        x = model.acoustic_features(words[run], np.broadcast_to(VISIBLE, words[run].shape))
        pred[run] = np.clip(fit.predict(x[:, used]), lo, hi)
    modes = words[:, 0]
    rng = np.random.Generator(np.random.PCG64([20261211, 4]))
    order = np.arange(len(modes))
    for mode in np.unique(modes):
        same = np.flatnonzero(modes == mode)
        order[same] = rng.permutation(same)
    arms = {}
    for arm, bands in (("ordered", pred), ("within_mode_shuffle", pred[order])):
        audio = np.empty((len(words), model.HOP), np.float64)
        for run in runs:
            audio[run] = synthesize(bands[run], coordinates[run])
        arms[arm] = dict(log_bands=bands, waveform=audio)
    interior = np.zeros(len(words), bool)
    for run in runs:
        interior[run[2:-2]] = True
    return dict(coordinates=coordinates, interior=interior, runs=len(runs), arms=arms)
