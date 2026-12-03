#!/usr/bin/env python3
"""Role-0 EVS syntax audit of candidate 16-byte text-tail keys.

A key's first eleven bytes unmask all fifteen role-0 words of its group. The traced stock EVS
decoder (TS 26.443 floating point, one added stderr line per frame reporting bfi and BER_detect)
decodes those words with every other slot erased. A flagged word is a syntax failure. Zero flags
is a necessary condition only: decoder syntax does not see every field, and nothing here checks
ks[11..15].

    python scripts/group_key_audit.py --build              # builds work/evs_traced/EVS_dec_traced

Library use: `role0_flags(items, decoder)` with items = [(du_row (3, 716) uint8, ks (16,) uint8)].
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'work/ref/evs/src/c-code'
TRACED = ROOT / 'work/evs_traced/EVS_dec_traced'

PACKET_STARTS = [(7 if r == 0 else 40 if r == 1 else 73 if r == 2 else 106) + 131*c
                 for c in range(5) for r in range(4)]
MODE_POSITIONS = [(2 + c) if r == 0 else ((39 if r == 1 else 72 if r == 2 else 105) + 131*c)
                  for c in range(5) for r in range(4)]
KEYED = np.arange(0, 32, 3)
SPACER = 4      # erased slots between audited groups in one decoder call


def build(out=TRACED):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    src = (SRC/'lib_dec/decoder.c').read_bytes()
    anchor = b"            /* convert 'float' output data to 'short' */"
    if src.count(anchor) != 1:
        raise RuntimeError('unexpected decoder.c; expected one output-conversion anchor')
    line = (b'fprintf(stderr,"TRACE,%ld,%d,%d,%d,%d\\n",frame,(int)st->bfi,(int)st->BER_detect,'
            b'(int)st->core,(int)st->codec_mode);\n')
    traced = out.parent/'decoder_traced.c'
    traced.write_bytes(src.replace(anchor, b'            ' + line + anchor))
    files = sorted(str(p) for p in (SRC/'lib_com').glob('*.c'))
    files += sorted(str(p) for p in (SRC/'lib_dec').glob('*.c') if p.name != 'decoder.c')
    args = ['-O2', '-std=gnu99', '-fno-strict-aliasing']
    args += ['-I'+str(SRC/s) for s in ('lib_com', 'lib_dec', 'lib_enc')]
    args += [str(traced)] + files + ['-lm', '-o', str(out)]
    subprocess.run(['gcc'] + args, check=True, capture_output=True)
    return out


def group_words(du_row):
    """Mode bytes (60,) and masked 32-byte payloads (60, 32) of one complete group."""
    payload = np.zeros((60, 32), np.uint8)
    modes = np.zeros(60, np.uint8)
    for phase in range(3):
        for j, (begin, mode) in enumerate(zip(PACKET_STARTS, MODE_POSITIONS)):
            payload[phase*20 + j] = du_row[phase, begin:begin+32]
            modes[phase*20 + j] = du_row[phase, mode]
    return modes, payload


def unmask(payload, ks16):
    """Apply ks[0..10] to role 0 and ks[11..15] to role-1 bytes j = 0..4 (copy)."""
    out = payload.copy()
    slot = np.arange(60) % 4
    out[np.ix_(np.flatnonzero(slot == 0), KEYED)] ^= ks16[:11]
    out[np.ix_(np.flatnonzero(slot == 1), KEYED[:5])] ^= ks16[11:16]
    return out


def write_g192(path, frames, keep):
    bits = np.unpackbits(frames, axis=1)
    with open(path, 'wb') as f:
        for b, good in zip(bits, keep):
            if good:
                f.write(np.array([0x6b21, 264], '<u2').tobytes())
                f.write(np.where(b, 0x81, 0x7f).astype('<u2').tobytes())
            else:
                f.write(np.array([0x6b20, 0], '<u2').tobytes())


def decode_trace(frames, keep, decoder=TRACED, rate=16):
    with tempfile.TemporaryDirectory() as tmp:
        stream, raw = os.path.join(tmp, 's.192'), os.path.join(tmp, 's.raw')
        write_g192(stream, frames, keep)
        p = subprocess.run([str(decoder), '-q', '-no_delay_cmp', str(rate), stream, raw],
                           capture_output=True, timeout=3600)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors='replace')[-1500:])
    rows = [list(map(int, m.split(','))) for m in re.findall(r'TRACE,([^\n]*)', p.stderr.decode(errors='replace'))]
    data = np.array(rows, dtype=int)
    if len(data) != len(keep):
        raise RuntimeError(f'decoder traced {len(data)} frames for {len(keep)} slots')
    return data


def role0_flags(items, decoder=TRACED):
    """Number of flagged role-0 words for each (du_row, ks16[, present]) item, decoded in one call.

    present: optional (3,) bool; role-0 words of absent phases are not decoded.
    """
    frames, keep, owner = [], [], []
    for n, item in enumerate(items):
        du_row, ks16 = item[0], item[1]
        present = np.ones(3, bool) if len(item) < 3 or item[2] is None else np.asarray(item[2], bool)
        modes, payload = group_words(du_row)
        plain = unmask(payload, np.asarray(ks16, np.uint8))
        f = np.zeros((60 + SPACER, 33), np.uint8)
        f[:60, 0] = modes
        f[:60, 1:] = plain
        k = np.zeros(60 + SPACER, bool)
        k[:60:4] = True
        k[:60] &= np.repeat(present, 20)
        frames.append(f)
        keep.append(k)
        owner.append(np.full(60 + SPACER, n))
    if not frames:
        return np.zeros(0, int)
    frames, keep, owner = np.concatenate(frames), np.concatenate(keep), np.concatenate(owner)
    data = decode_trace(frames, keep, decoder)
    flagged = ((data[:, 1] != 0) | (data[:, 2] != 0)) & keep
    return np.bincount(owner[flagged], minlength=len(items))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--build', action='store_true')
    a = ap.parse_args()
    if a.build:
        print(build())


if __name__ == '__main__':
    main()
