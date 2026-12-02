"""Fit the source-balanced northern donor correction and seal target-free forecasts."""
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt
from threadpoolctl import threadpool_limits

from baseline import broadcast
from fetch import HERE, WORK
from estimate_kcbs_speech import DIRECT

NAMES = ("address", "weather", "snow", "nov28")
ARMS = ("baseline", "static", "candidate", "shuffled")
BOUNDARIES = (250, 500, 1500, 4000)
HOP = 640


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def split(pcm):
    previous = np.zeros(len(pcm), float)
    bands = []
    for f in BOUNDARIES:
        low = sosfiltfilt(butter(6, f, btype="lowpass", fs=32000, output="sos"), pcm)
        bands.append(low - previous)
        previous = low
    bands.append(pcm - previous)
    return np.column_stack(bands)


def power_db(bands):
    return 10 * np.log10(np.maximum((bands.reshape(-1, HOP, 5) ** 2).mean(axis=1), 32. ** 2))


def features(words, db):
    assert words.shape == (len(db), 33) and not words[:, ~DIRECT].any()
    bits = np.unpackbits(words[:, DIRECT], axis=1).astype(float)
    extended = np.pad(bits, ((2, 2), (0, 0)), mode="edge")
    local = sum(extended[i:i + len(bits)] for i in range(5)) / 5
    return np.column_stack((db, np.eye(32)[words[:, 0] >> 3], local))


def read_data(name):
    if name == "nov28":
        path, words, _ = broadcast()
    else:
        root = WORK / "prepared" / name
        words = np.load(root / "words.npy", allow_pickle=False)
        path = WORK / "baseline" / name / "protected.wav"
    rate, wave = wavfile.read(path)
    assert rate == 32000 and wave.dtype == np.int16 and len(wave) == len(words) * HOP
    bands = split(wave)
    db = power_db(bands)
    return wave, words, bands, db, features(words, db)


def donor(name, admitted):
    wave, words, bands, db, x = read_data(name)
    ref = np.fromfile(WORK / "prepared" / name / "stock.pcm", "<i2")
    assert len(ref) == len(wave)
    target = power_db(split(ref)) - db
    target = np.clip(target - target.mean(axis=1, keepdims=True), -12, 12)
    mask = np.repeat([b["admitted"] for b in admitted], 400)
    mask &= (wave.astype(float).reshape(-1, HOP) ** 2).mean(axis=1) >= (32768 * 10 ** (-48/20)) ** 2
    return x[mask], target[mask]


def fit(screen):
    names = screen["donor_programmes"]
    xy = [donor(name, screen["sources"][name]) for name in names]
    nrows = [len(a) for a, _ in xy]
    assert len(names) >= 2 and min(nrows) > 0
    w = np.concatenate([np.full(n, 1/(len(names) * n)) for n in nrows])
    x = np.vstack([a for a, _ in xy])
    y = np.vstack([b for _, b in xy])
    mu = w @ x
    sd = np.maximum(.1, np.sqrt(w @ ((x - mu) ** 2)))
    z = np.clip((x - mu) / sd, -4, 4)
    zmu = w @ z
    z -= zmu
    target = w @ y
    coeff = np.linalg.solve(z.T @ (w[:, None] * z) + .1 * np.eye(z.shape[1]), z.T @ (w[:, None] * (y - target)))
    model = dict(mu=mu, sd=sd, zmu=zmu, target=target, coeff=coeff)
    np.savez(WORK / "weights.npz", **model)
    return model, dict(zip(names, nrows))


def apply(wave, bands, pred):
    pred = pred - pred.mean(axis=1, keepdims=True)
    pred = .5 * np.clip(pred, -6, 6)
    pad = np.pad(pred, ((2, 2), (0, 0)), mode="edge")
    pred = sum(c * pad[i:i + len(pred)] for i, c in enumerate((1, 2, 3, 2, 1))) / 9
    out = wave.astype(float)
    word_t = np.arange(len(pred)) * HOP + (HOP - 1)/2
    for i in range(5):
        gain = np.interp(np.arange(len(out)), word_t, pred[:, i])
        out += bands[:, i] * np.expm1((np.log(10) / 20) * gain)
    return np.clip(np.rint(out), -31456, 31456).astype("<i2")


def gains(x, model):
    z = np.clip((x - model["mu"]) / model["sd"], -4, 4) - model["zmu"]
    return z @ model["coeff"] + model["target"]


def candidate(wave, words, model):
    bands = split(wave)
    return apply(wave, bands, gains(features(words, power_db(bands)), model))


def forecasts(model, name):
    wave, words, bands, db, x = read_data(name)
    pred = gains(x, model)
    shuffled = pred.copy()
    rng = np.random.default_rng(26020314)
    for mode in np.unique(words[:, 0]):
        pos = np.flatnonzero(words[:, 0] == mode)
        shuffled[pos] = pred[rng.permutation(pos)]
    out = WORK / "forecasts" / name
    out.mkdir(exist_ok=False, parents=True)
    np.testing.assert_array_equal(apply(wave, bands, np.zeros_like(pred)), wave)
    arr = dict(baseline=wave, static=apply(wave, bands, np.broadcast_to(model["target"], pred.shape)),
               candidate=apply(wave, bands, pred), shuffled=apply(wave, bands, shuffled))
    records = {}
    for arm, saved in arr.items():
        p = out / (arm + ".wav")
        wavfile.write(p, 32000, saved)
        records[arm] = dict(path=str(p.relative_to(WORK)), sha256=digest(p), samples=len(saved),
                            peak=int(np.max(np.abs(saved.astype(np.int32)))), rail_samples=int(np.count_nonzero((saved == -32768) | (saved == 32767))))
    return records


if __name__ == "__main__":
    with threadpool_limits(1):
        screening = json.loads((WORK / "screen.json").read_bytes())
        params, counts = fit(screening)
        output = {name: forecasts(params, name) for name in NAMES}
    result = dict(sources=output, donor_train_words=counts, baseline_receipt_sha256=digest(WORK / "baseline.json"),
                  source_screen_sha256=digest(WORK / "screen.json"), frozen_weights_sha256=digest(WORK / "weights.npz"),
                  model_code_sha256=digest(Path(__file__)), protocol_sha256=digest(HERE / "protocol.md"),
                  methods_sha256=digest(HERE / "methods.md"))
    with (WORK / "forecasts.json").open("x") as out:
        out.write(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
