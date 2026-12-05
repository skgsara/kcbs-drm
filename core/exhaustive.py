#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Exhaustive small-sequence differential test of the clean-room KCBS-2 core against the oracle.

Clean-room, derived from core/SPEC.md. Every sequence of L record symbols, at each of the three
group offsets, is written as one input file with its own disjoint counter range; a batch of such
files is given to the original tool (scripts/salvage_msc_packets.py, used as a black box) and to
kcbs_salvage in one call each, and their transports (data units, packet rows, complete groups)
must be identical. Because the files are independent and use disjoint counters, a batch comparison
is exactly the comparison of every sequence in it.

Symbols (the record at sequence position i has nominal phase (offset + i) % 3 and, if phase 0,
counter base + (offset + i) // 3):
  1111 1001 1000 0001 1011 1101 0000 0111   CRC-good packet masks (bit string, packet 0 first)
  D     all four packets good but the data-unit CRC wrong
  H0..H3  all packets good, header octet of that packet replaced by 0x55
  Hp    packets 0 and 3 good, packet 3's header wrong
  Hq    packets 0, 2, 3 good; packet 1 damaged and ALSO carrying a wrong header (harmless)
  N3    phase nibble 3, all packets good, unit CRC good;  N3p: the same with packets 0 and 3 good
  O     a 100-octet record
  _     the record is missing (the nominal position still advances)

    python3 core/exhaustive.py L SYMBOL[,SYMBOL...] [--batch N]
"""
import argparse
import itertools
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fuzzgen  # noqa: E402
import transport_to_npz as T  # noqa: E402

ROOT = HERE.parent
ORACLE = ROOT / 'scripts' / 'salvage_msc_packets.py'
CLI = Path(os.environ.get('KCBS_SALVAGE', HERE / 'kcbs_salvage')).resolve()

MASKS = ('1111', '1001', '1000', '0001', '1011', '1101', '0000', '0111')


def build_record(rng, ph, c, sym):
    du = bytearray(rng.getrandbits(8) for _ in range(716))
    du[1] = (ph << 4) | (du[1] & 15)
    mask, hd, bad_du, nib = '1111', {}, False, None
    if sym in MASKS:
        mask = sym
    elif sym == 'D':
        bad_du = True
    elif sym[0] == 'H' and sym[1:].isdigit():
        hd = {int(sym[1]): 0x55}
    elif sym == 'Hp':
        mask, hd = '1001', {3: 0x55}
    elif sym == 'Hq':
        mask, hd = '1011', {1: 0x55}
    elif sym == 'N3':
        nib = 3
    elif sym == 'N3p':
        nib, mask = 3, '1001'
    elif sym == 'O':
        return bytes(100)
    else:
        raise ValueError(sym)
    if nib is not None:
        du[1] = (nib << 4) | (du[1] & 15)
    if ph == 0:
        du[664:668] = c.to_bytes(4, 'big')
    cr = fuzzgen.crc16(bytes(du[:714])) ^ (0x1234 if bad_du else 0)
    du[714], du[715] = cr >> 8, cr & 255
    hdrs = list(fuzzgen.HDR)
    for k, v in hd.items():
        hdrs[k] = v
    rec = bytearray(fuzzgen.pack(bytes(du), hdrs))
    for k in range(4):
        if mask[k] != '1':
            rec[182 * k + 1 + 7] ^= 0x10        # payload bit flip: packet CRC fails
    return bytes(rec)


def sequences(L, symbols):
    base = 100000
    for off in range(3):
        for syms in itertools.product(symbols, repeat=L):
            yield off, syms, base
            base += 10


def build_file(rng, off, syms, base):
    recs = []
    for pos, sym in enumerate(syms):
        if sym is None:
            continue
        ph = (off + pos) % 3
        recs.append(build_record(rng, ph, base + (off + pos) // 3, sym))
    return fuzzgen.dump_bytes(recs)


def run_batch(items, seed, workdir):
    rng = random.Random(seed)
    paths = []
    for i, (off, syms, base) in enumerate(items):
        p = workdir / ('s%d.msc.bin' % i)
        p.write_bytes(build_file(rng, off, syms, base))
        paths.append(str(p))
    o = subprocess.run([sys.executable, str(ORACLE), *paths, '--out', str(workdir / 'o'), '--transport-only',
                        '--save-packets'], cwd=ROOT, capture_output=True, text=True)
    if o.returncode:
        return ['oracle failed: ' + (o.stderr.strip().splitlines() or [''])[-1]]
    c = subprocess.run([str(CLI), '-o', str(workdir / 'c.kct'), *paths], capture_output=True, text=True)
    if c.returncode:
        return ['core failed: ' + c.stderr.strip()]
    t = T.read_kct((workdir / 'c.kct').read_bytes())
    du, pk, gr = T.to_arrays(t)
    diffs = []
    for name, mine, keys in (('data_units', du, ('counters', 'phases', 'du')),
                             ('packets', pk, ('ticks', 'packets', 'packet_ok')),
                             ('groups', gr, ('counters', 'du', 'tails'))):
        z = np.load(workdir / 'o' / (name + '.npz'))
        for k in keys:
            if z[k].dtype != mine[k].dtype or not np.array_equal(z[k], mine[k]):
                diffs.append('%s.%s' % (name, k))
    return diffs


def run(L, symbols, batch=300, progress=False):
    items = list(sequences(L, symbols))
    bad, t0 = [], time.time()
    for b in range(0, len(items), batch):
        with tempfile.TemporaryDirectory(dir=os.environ.get('KCBS_TMP')) as td:
            d = run_batch(items[b:b + batch], 7000 + b, Path(td))
        if d:
            bad.append((b, d))
        if progress:
            print('batch %d/%d  mismatching batches %d  %.0fs' % (b // batch + 1, -(-len(items) // batch),
                                                                  len(bad), time.time() - t0), flush=True)
    return len(items), bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('L', type=int)
    ap.add_argument('symbols')
    ap.add_argument('--batch', type=int, default=300)
    a = ap.parse_args(argv)
    syms = [None if s == '_' else s for s in a.symbols.split(',')]
    n, bad = run(a.L, syms, a.batch, progress=True)
    print(json.dumps(dict(sequences=n, mismatching_batches=len(bad), detail=bad[:5])))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
