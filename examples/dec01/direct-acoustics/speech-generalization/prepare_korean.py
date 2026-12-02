"""Prepare the registered FLEURS Korean training subset from a pinned local archive."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "synthesis"))
import score as prior

ARCHIVE_SHA = "496edcb5323e75b4a2830f5b5623684a0baf86d3728101853fd4fe503372157c"
URL = ("https://huggingface.co/datasets/google/fleurs/resolve/"
       "70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/ko_kr/audio/dev.tar.gz")
VISIBLE = np.arange(33) % 3 != 1


def direct_words(stream):
    rows = np.fromfile(stream, dtype="<u2").reshape(-1, 266)
    if not np.all(rows[:, 0] == 0x6b21) or not np.all(rows[:, 1] == 264):
        raise ValueError("unexpected EVS format")
    result = np.zeros((len(rows), 33), dtype=np.uint8)
    bits = rows[:, 2:][:, np.repeat(VISIBLE, 8)]
    if not np.isin(bits, [0x7f, 0x81]).all():
        raise ValueError("invalid G.192 symbol")
    result[:, VISIBLE] = np.packbits(bits == 0x81, axis=1)
    return result


def prepare(archive, dest):
    sha256 = prior.envelope.sha256
    if sha256(archive) != ARCHIVE_SHA:
        raise ValueError("Korean archive digest mismatch")
    dest.mkdir(parents=True, exist_ok=False)
    entries = []
    samples = 0
    binaries = prior.ROOT / "work/evs_gcc_independent"
    with tarfile.open(archive, "r|gz") as contents, TemporaryDirectory(dir=dest) as temp:
        scratch = Path(temp)
        for member in contents:
            if not member.isfile() or not member.name.endswith(".wav"):
                continue
            wav = scratch / "input.wav"
            wav.write_bytes(contents.extractfile(member).read())
            info = sf.info(wav)
            if info.channels != 1 or info.samplerate != 16000:
                raise ValueError("unexpected FLEURS WAV format")
            stream = prior.envelope.create_stream(wav, None, binaries / "EVS_cod", scratch)
            pcm = scratch / "reference.pcm"
            subprocess.run([binaries / "EVS_dec", "-q", "32", stream, pcm], capture_output=True, check=True)
            direct = direct_words(stream)
            output = np.fromfile(pcm, dtype="<i2")
            if output.size != len(direct) * 640:
                raise ValueError("inconsistent decoded length")
            npz = dest / f"ko-{len(entries):04d}.npz"
            np.savez_compressed(npz, direct_octets=direct, pcm=output)
            entries.append(dict(id=member.name, frames=len(direct), input_frames=info.frames, npz=npz.name,
                                source_sha256=sha256(wav), sha256=sha256(npz)))
            samples += info.frames
            if samples >= 25 * 60 * 16000:
                break
    if not entries:
        raise ValueError("empty Korean training archive")
    result = dict(dataset="Google FLEURS Korean, publicly designated dev split, used here exclusively for training",
                  url=URL, license="CC BY 4.0", source_rate_hz=16000, input_seconds=samples / 16000,
                  archive_sha256=ARCHIVE_SHA, encoder_sha256=sha256(binaries / "EVS_cod"),
                  decoder_sha256=sha256(binaries / "EVS_dec"), sources=entries)
    (dest / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Prepared {len(entries)} Korean utterances, {samples / 16000:.2f} seconds")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.archive, args.output)
