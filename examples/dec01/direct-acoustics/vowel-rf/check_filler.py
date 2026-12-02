"""Repeat the authored RF control after inverting every unavailable sender octet."""
from hashlib import sha256
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from generate import DIRECT_COLUMNS, FIRST_COUNTER, HERE, N_FRAMES, PACKET_HEADERS, TEST, WORD_OFFSETS, crc, file_hash


def reversed_rows(path):
    source = np.fromfile(path, np.uint8).reshape(-1, 4, 182)
    rows = bytearray()
    hidden = WORD_OFFSETS[:, ~DIRECT_COLUMNS]
    if len(np.unique(hidden)) != hidden.size:
        raise ValueError("duplicate payload offsets")
    for group in source:
        if group[:, 0].tolist() != list(PACKET_HEADERS) or any(crc(p[:-2]) != int.from_bytes(p[-2:], "big") for p in group):
            raise ValueError("invalid authored packet or checksum")
        unit = group[:, 1:-2].reshape(716).copy()
        if crc(unit[:714]) != int.from_bytes(unit[714:], "big"):
            raise ValueError("invalid authored data unit checksum")
        unit[hidden] ^= 255
        unit[714:] = np.frombuffer(crc(unit[:714]).to_bytes(2, "big"), np.uint8)
        for header, payload in zip(PACKET_HEADERS, unit.reshape(4, 179), strict=True):
            body = bytes([header]) + payload.tobytes()
            rows.extend(body + crc(body).to_bytes(2, "big"))
    return rows


def data_slots(path):
    with np.load(path, allow_pickle=False) as z:
        ticks = z["ticks"]
        first = FIRST_COUNTER * 3
        select = (ticks >= first) & (ticks < first + len(TEST) * N_FRAMES // 20)
        return [z[key][select] for key in ("ticks", "direct_octets", "direct_octet_mask")]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("original", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--modulator", type=Path, required=True)
    args = p.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    raw = output / "rows.bin"
    raw.write_bytes(reversed_rows(args.original / "rows.bin"))
    iq = output / "challenge.wav"
    subprocess.run([args.modulator.resolve(), raw, iq], cwd=output, check=True, stdout=subprocess.DEVNULL)
    rx = output / "rx"
    subprocess.run([sys.executable, "-B", HERE / "receive.py", iq, rx], check=True)
    challenge = data_slots(rx / "direct-slots.npz")
    baseline = data_slots(args.original / "rx/direct-slots.npz")
    for x, y in zip(baseline, challenge, strict=True):
        np.testing.assert_array_equal(x, y)
    if not np.all(challenge[2][..., DIRECT_COLUMNS]) or challenge[2].shape != (len(TEST)*N_FRAMES//20, 20, 33):
        raise ValueError("incomplete observation of authored test frames")
    report = dict(changed_input_octets=len(TEST)*N_FRAMES*int((~DIRECT_COLUMNS).sum()),
                  identical_direct_octets=int(challenge[2].sum()), matching_groups=len(challenge[0])//3,
                  original_iq_sha256=file_hash(args.original / "challenge.wav"), altered_iq_sha256=file_hash(iq),
                  altered_rows_sha256=file_hash(raw), projected_octets_sha256=sha256(challenge[1].tobytes()).hexdigest())
    if report["original_iq_sha256"] == report["altered_iq_sha256"]:
        raise ValueError("changed payload unexpectedly produced the same IQ")
    (output / "receipt.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
