"""Emit a file-only EF0201 recording with the 22 visible EVS octets of one minute of Korean speech."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from project_evs_group import DIRECT_COLUMNS, WORD_OFFSETS
from salvage_msc_packets import PACKET_HEADERS, crc

FIRST_COUNTER = 1_500_000
N_FRAMES = 3000
SEEDS = {"a": 2026122101, "b": 2026122102}
HYUN = ROOT / "work/dec01-iq/issue4-acelp/run1/librivox-ko-hyun-01/speech.192"
HYUN_SHA = "b4c2bfb0b5d55bc439e1ca05ad2cdb24079229e290916e1cce4704b534f1cbf3"
MODULATOR = ROOT / "work/dec01-iq/vowel-rf-transmitter/msc_to_iq"


def digest(path):
    with Path(path).open("rb") as stream:
        return sha256(stream.read()).hexdigest()


def visible_words(stream):
    if digest(stream) != HYUN_SHA:
        raise ValueError("source differs from the published A1 Korean Hyun encoding")
    rows = np.fromfile(stream, "<u2", count=N_FRAMES * 266).reshape(N_FRAMES, 266)
    if not np.all(rows[:, :2] == [0x6b21, 264]):
        raise ValueError("expected a continuous 13.2 kb/s source")
    visible = rows[:, 2:][:, np.repeat(DIRECT_COLUMNS, 8)]
    if int(DIRECT_COLUMNS.sum()) != 22 or not np.isin(visible, [0x7f, 0x81]).all():
        raise ValueError("invalid labels on the 22 common octets")
    return np.packbits(visible == 0x81, axis=1)


def pack(visible, seed):
    rng = np.random.default_rng(seed)
    filler = rng.integers(0, 256, size=(len(visible), 11), dtype=np.uint8)
    words = np.empty((len(visible), 33), dtype=np.uint8)
    words[:, DIRECT_COLUMNS] = visible
    words[:, ~DIRECT_COLUMNS] = filler
    packets = bytearray()
    for row, block in enumerate(words.reshape(-1, 20, 33)):
        ordinal, phase = divmod(row, 3)
        unit = np.zeros(716, dtype=np.uint8)
        unit[1] = phase << 4
        unit[WORD_OFFSETS] = block
        if phase == 0:
            stamp = (FIRST_COUNTER + ordinal).to_bytes(4, "big")
            unit[664:668] = np.frombuffer(stamp, np.uint8)
        unit[714:] = np.frombuffer(crc(unit[:714]).to_bytes(2, "big"), np.uint8)
        for header, piece in zip(PACKET_HEADERS, unit.reshape(4, 179), strict=True):
            packet = bytes([header]) + piece.tobytes()
            packets.extend(packet + crc(packet).to_bytes(2, "big"))
    return bytes(packets), filler


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("variant", choices=SEEDS)
    p.add_argument("output", type=Path, help="fresh directory for one transmitter")
    p.add_argument("--encoder-stream", type=Path, default=HYUN)
    p.add_argument("--modulator", type=Path, default=MODULATOR)
    args = p.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    visible = visible_words(args.encoder_stream)
    rows, filler = pack(visible, SEEDS[args.variant])
    submitted, iq = output / "rows.bin", output / "challenge.wav"
    submitted.write_bytes(rows)
    modulator = args.modulator.resolve(strict=True)
    with (output / "modulation.log").open("w") as log:
        subprocess.run([modulator, submitted, iq], cwd=output, stdout=log, stderr=subprocess.STDOUT, check=True)
    info = sf.info(iq)
    if (info.frames, info.channels, info.samplerate) != ((30 + N_FRAMES // 20 + 24) * 19200, 2, 48000):
        raise ValueError("unexpected RF timeline")
    receipt = dict(variant=args.variant, filler_seed=SEEDS[args.variant], source="librivox-ko-hyun-01",
                   encoded_source_sha256=HYUN_SHA, source_word_range=[0, N_FRAMES],
                   first_counter=FIRST_COUNTER, last_counter=FIRST_COUNTER + N_FRAMES//60 - 1,
                   source_direct_octets=int(visible.size), source_direct_sha256=sha256(visible.tobytes()).hexdigest(),
                   filler_octets=int(filler.size), filler_sha256=sha256(filler.tobytes()).hexdigest(),
                   data_rows=N_FRAMES//20, leading_guard_rows=30, trailing_guard_rows=24,
                   submitted_packets_sha256=digest(submitted), modulator_sha256=digest(modulator),
                   iq_sha256=digest(iq), iq_pairs=info.frames, iq_rate_hz=info.samplerate)
    (output/"sender.json").write_text(json.dumps(receipt, indent=2)+"\n")


if __name__ == "__main__":
    main()
