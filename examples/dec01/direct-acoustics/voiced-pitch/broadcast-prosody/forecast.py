"""Freeze the single-receiver speech pitch query before opening either AM sideband."""
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
AC = HERE.parents[1]
ROOT = AC.parents[2]
FIELD = ROOT / "work/dec02-spectrum"
WORK = FIELD / "broadcast-prosody"
RX = FIELD / "programme-listening/expanded/cf32"
PROTOCOL = "f946778961d243e72acf42b16b1aa649b8f1422934b7d21fa312423569e5667f"
PANELS = ((57, 76), (95, 114), (6, 12), (38, 51), (54, 57), (76, 95))


def sha(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def checked(path, pin):
    if sha(path) != pin:
        raise ValueError(f"Different input: {path}")
    return path


def main():
    checked(HERE / "protocol.md", PROTOCOL)
    WORK.mkdir(parents=True, exist_ok=True)
    manifest = read(checked(RX / "report.json", "fb0b816986ca4371a9cd6ce3b4d811bcd82d187d2ffed502ab9104d9ef57101a"))
    radio = checked(RX / manifest["receiver_report"], manifest["receiver_report_sha256"])
    native = read(radio)
    item = manifest["music"]["files"][0]
    origin = 20 * item["first_native_tick"] + item["first_slot"]
    n = item["timeline_slots"]
    pitch = np.full(n, np.nan)
    family = np.zeros(n, np.uint8)
    hashes = {}
    for kind, key in enumerate(("estimated_voiced_pitch", "direct_generic_pitch"), start=1):
        path = radio.parent / native[key]["file"]
        hashes[key] = sha(path)
        with np.load(path, allow_pickle=False) as d:
            index = 20 * d["ticks"].astype("i8") + d["slots"] - origin
            if kind == 1:
                local = d["estimated_pitch_hz"][:, 3]
                ok = np.isfinite(local)
            else:
                lags = d["lag_samples"][:, :, 1]
                ok = np.isfinite(lags).all(axis=1) & (lags[:, 0] == lags[:, 1])
                local = 12800 / lags[:, 0]
            if np.any((index[ok] < 0) | (index[ok] >= n)) or np.any(family[index[ok]]):
                raise ValueError("Overlapping or invalid native coordinates")
            pitch[index[ok]] = local[ok]
            family[index[ok]] = kind
    np.savez_compressed(WORK / "pitch.npz", origin=origin, hz=pitch, family=family)
    tone = np.zeros(n * 640, "<i2")
    boundaries = np.flatnonzero(np.diff(np.r_[False, family > 0, False])).reshape(-1, 2)
    for a, b in boundaries:
        frequency = np.repeat(pitch[a:b], 640)
        theta = 2 * np.pi * np.cumsum(np.r_[0, frequency[:-1]]) / 32000
        x = 8192 * np.sin(theta)
        ramp = np.sin(np.linspace(0, np.pi / 2, 96)) ** 2
        x[:96] *= ramp
        x[-96:] *= ramp[::-1]
        tone[a*640:b*640] = np.rint(x)
    wavfile.write(WORK / "pitch.wav", 32000, tone)
    default = manifest["speech"]["files"][0]
    checked(RX / default["file"], default["sha256"])
    save(WORK / "sealed.json", dict(protocol=PROTOCOL, extractor=sha(Path(__file__)), single_iq=manifest["iq_sha256"],
         source_report=sha(radio), native_fields=hashes, projection=manifest["music"]["projection_sha256"], first_word=origin,
         words=n, pitch=sha(WORK / "pitch.npz"), tone=sha(WORK / "pitch.wav"), speech=default["sha256"],
         counts_by_family={"VOICED": int((family == 1).sum()), "GENERIC_unique": int((family == 2).sum())},
         intervals={f"{a}-{b}": int(np.isfinite(pitch[50*a:50*b]).sum()) for a, b in PANELS}))


if __name__ == "__main__":
    main()
