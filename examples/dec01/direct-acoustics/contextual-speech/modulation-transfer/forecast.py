"""Fit on eight Seoul speakers, then freeze every waveform before evaluation."""
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

import modulation as mod

HERE = Path(__file__).resolve().parent
AC = HERE.parents[1]
ROOT = AC.parents[2]
FIELD = ROOT / "work/dec02-spectrum"
WORK = FIELD / "modulation-transfer"
PARENT = HERE.parent / "waveform-objective/headroom"
PROTOCOL = "f8e3bb3841316a6d9ad5eb0d921a6bdcbc3d7fb94cc66b243edfc26bfd6b640c"


def sha(p):
    with p.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def checked(p, pin):
    if sha(p) != pin:
        raise ValueError(f"Digest mismatch at {p}")
    return p


def read(p):
    return json.loads(p.read_bytes())


def save(p, x):
    p.write_text(json.dumps(x, indent=2, allow_nan=False) + "\n")


def load_source(row):
    fs, wave = wavfile.read(checked(ROOT / row["path"], row["sha256"]))
    if fs != 32000 or wave.ndim != 1 or wave.dtype != np.int16:
        raise ValueError("Unexpected protected speech format")
    return wave


def fit(sources):
    meta = read(checked(AC / "waveform-speech-objective/level-calibration/fresh-eight.json",
                        "e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249"))
    decoder = checked(ROOT / "work/evs_gcc_independent/EVS_dec", meta["decoder_sha256"])
    inputs = {}
    pairs = []
    with TemporaryDirectory(dir=WORK) as tmp:
        for info in meta["sources"]:
            name = info["source"]
            src = sources[name]["candidate"]
            wave = load_source(src)
            stream = checked(FIELD / "speaker-diversity/holdouts" / name / "speech.192", info["reference_stream_sha256"])
            pcm = Path(tmp) / f"{name}.pcm"
            subprocess.run([decoder, "-q", "32", stream, pcm], check=True, capture_output=True)
            stock = np.fromfile(checked(pcm, info["reference_pcm_s16le_sha256"]), "<i2")
            if stock.shape != wave.shape:
                raise ValueError("Training timelines disagree")
            pairs.append((mod.envelopes(wave), mod.envelopes(stock)))
            inputs[name] = dict(source=src["sha256"], stock=sha(pcm), samples=len(wave))
    if set(inputs) != {f"s{i:02}" for i in range(5, 41, 5)}:
        raise ValueError("Different donor panel")
    weights = mod.fit(pairs)
    np.savez_compressed(WORK / "transfer.npz", weights=weights)
    return weights, inputs


def main():
    checked(HERE / "protocol.md", PROTOCOL)
    registry = PARENT / "forecasts.json"
    sources = read(registry)["sources"]
    WORK.mkdir(parents=True, exist_ok=True)
    weights, donors = fit(sources)
    out = dict(protocol=PROTOCOL, transform=sha(Path(mod.__file__)), entry=sha(Path(__file__)),
               previous_registry=sha(registry), weights=sha(WORK / "transfer.npz"), donors=donors, forecasts={})
    rng = np.random.default_rng(20261202)
    test = rng.integers(-15000, 15000, 640 * 16, dtype=np.int16)
    test[640:1280] = 0
    identity, _ = mod.predict(test, weights * 0)
    np.testing.assert_array_equal(identity["candidate"], test)
    assert not np.any(mod.correction(np.ones((180, mod.BANDS)), weights))
    for name, treatments in sources.items():
        if name in donors:
            continue
        row = treatments["candidate"]
        wave = load_source(row)
        synth, limited = mod.predict(wave, weights)
        out["forecasts"][name] = {"input": row["sha256"], "samples": len(wave), "limited_samples": limited}
        for arm, signal in synth.items():
            file = WORK / f"{name}-{arm}.wav"
            wavfile.write(file, 32000, signal)
            out["forecasts"][name][arm] = sha(file)
        print(name, len(wave), flush=True)
    save(WORK / "sealed.json", out)


if __name__ == "__main__":
    main()
