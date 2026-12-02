"""Seal complete timed outputs of two fixed open Korean readers, one signed source at a time."""
import argparse
from hashlib import sha256
import json
from math import gcd
from pathlib import Path
import sys

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
AUDITIONS = HERE.parents[1]
PREVIOUS = AUDITIONS / "nov15-reference/readback"
sys.path.insert(0, str(PREVIOUS))
import recognize as previous

ROOT = previous.ROOT
WORK = ROOT / "work/dec02-spectrum/original-nov15-reference/article-readback"
PROTOCOL = "e1274a1184e3270425cf93d4f0caeeaa4d65e27420398353373edfd64d44888a"
PREVIOUS_CODE = "2c69613a756a127ae6854d542fc4c2092e02cc785e6780c18b46566bdace8705"
RANGES_PIN = "419c6f1dd428da21f6ac7847ed7087fa29b6621d09a2eff982947c4b47a2a2a9"
RELEASE = "feb28028d64f12048c84c97df24301124917395e5ad4e6001a73eff4d83a5462"
SIGNED_WAV = "b50b404a0a87280b1ffc1a42d87d27b57f19a13a20051c681eef0582a20b6cd9"
RATE = previous.RATE


def source_identity(name, path, pin):
    if name == "iq":
        source = ROOT / "work/original-iq-listening/3205-speech.wav"
        release = previous.read(previous.checked(AUDITIONS / "bundled-stable/3205.json", RELEASE))
        runs = previous.read(previous.checked(PREVIOUS / "narrow-lines/query.json", RANGES_PIN))
        ranges = runs["received_ranges"]
        range_bytes = json.dumps(ranges, sort_keys=True, separators=(",", ":")).encode()
        record = release["audio"]["speech"]
        assert record["sha256"] == SIGNED_WAV and record["profile"] == "pitch_synchronous_bundled_speech"
        assert sha256(range_bytes).hexdigest() == record["range_sha256"] and len(ranges) == 26
        assert record["received_words"] == sum(n for _, n in ranges) == 8376
        return previous.checked(source, SIGNED_WAV), dict(iq=release["iq"], release=RELEASE,
                                                           received_ranges=ranges)
    if path is None or pin is None:
        raise ValueError("An article source requires its file and published byte pin")
    query = previous.read(HERE / "iq.json")
    previous.checked(WORK / "iq.json", query["raw_sha256"])
    assert query["protocol"] == PROTOCOL and query["source"] == SIGNED_WAV
    return previous.checked(path, pin), dict(blind_iq=previous.digest(HERE / "iq.json"))


def run(name, path, pin):
    previous.checked(HERE / "protocol.md", PROTOCOL)
    previous.checked(PREVIOUS / "recognize.py", PREVIOUS_CODE)
    source, identity = source_identity(name, path, pin)
    audio, sample_rate = sf.read(source, always_2d=True)
    if name == "iq":
        assert sample_rate == 32000 and audio.shape == (6297600, 1)
    divisor = gcd(RATE, sample_rate)
    samples = resample_poly(audio.mean(axis=1), RATE // divisor, sample_rate // divisor)
    decode, models = previous.models()
    chunks = {}
    for start in range(0, len(samples), previous.DURATION):
        end = min(len(samples), start + previous.DURATION)
        left = max(0, start - previous.CONTEXT)
        right = min(len(samples), end + previous.CONTEXT)
        section = samples[left:right]
        gain = min(.1 / max(1e-12, np.sqrt(np.mean(section**2))),
                   .95 / max(1e-12, np.max(abs(section))))
        pcm = np.rint(32768 * gain * section).astype("<i2")
        key = str(len(chunks))
        chunks[key] = dict(left=left/RATE, right=right/RATE, center=[start/RATE, end/RATE],
                           pcm=sha256(pcm.tobytes()).hexdigest(), tokens=decode(pcm))
        print(name, "sealed interval", key, flush=True)
    WORK.mkdir(parents=True, exist_ok=True)
    raw = WORK / f"{name}.json"
    previous.save(raw, dict(chunks=chunks))
    counts = {reader: sum(len(r["tokens"][reader]) for r in chunks.values())
              for reader in ("ctc", "vosk")}
    seal = dict(protocol=PROTOCOL, stage=name, code=previous.digest(Path(__file__)),
                reader_code=PREVIOUS_CODE, models=models, source=previous.digest(source),
                signed_seconds=len(audio)/sample_rate, original_rate=sample_rate,
                original_channels=audio.shape[1], samples_at_16khz=len(samples),
                raw_sha256=previous.digest(raw), unfiltered_including_context=counts,
                chunk_pcm={key: row["pcm"] for key, row in chunks.items()}, **identity)
    previous.save(HERE / f"{name}.json", seal)
    print("Sealed", name, seal["raw_sha256"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=["iq", "article-1", "article-2"])
    parser.add_argument("--source", type=Path)
    parser.add_argument("--sha256")
    args = parser.parse_args()
    run(args.name, args.source, args.sha256)
