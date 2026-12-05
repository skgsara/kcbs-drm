#!/usr/bin/env python3
"""Are the EVS words of a re-aired item byte-identical between its two DRM airings?

    python airing_identity.py OUT.json --a KEYED.192:FIRST_COUNTER ... --b TRANSPORT_DIR ...

A side: good frames of keyed-listener G.192 streams (role 0 exact, role-1 ACELP partly filled; the 22 octets
that are never masked are received bytes in every kept frame). B side: every received word of the receiver's
data units (masked bytes stay masked). The test needs no key: it compares the 22 never-masked octets (mode
byte and the 21 payload octets off the j0..j10 grid). If the DRM plays stored bitstreams, frames at the same
item position match at one constant slot lag; if it re-encodes, nothing matches beyond trivial frames.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import MODE_POSITIONS, PACKET_STARTS  # noqa: E402

CLEAR = [0] + [1 + p for p in range(32) if not (p % 3 == 0 and p <= 30)]
assert len(CLEAR) == 22


def g192_frames(path, first_counter):
    raw = np.fromfile(path, '<u2')
    i, slot, out = 0, 0, []
    while i < len(raw):
        sync, n = raw[i], raw[i+1]
        if sync == 0x6b21 and n == 264:
            bits = (raw[i+2:i+2+264] == 0x81).astype(np.uint8)
            out.append((first_counter*60 + slot, np.packbits(bits)))
        i += 2 + n
        slot += 1
    return out


def transport_words(tdir):
    d = np.load(Path(tdir)/'data_units.npz')
    out = {}
    for c, ph, du in zip(d['counters'], d['phases'], d['du']):
        for j, (begin, mode) in enumerate(zip(PACKET_STARTS, MODE_POSITIONS)):
            w = np.concatenate([[du[mode]], du[begin:begin+32]]).astype(np.uint8)
            out[int(c)*60 + int(ph)*20 + j] = w
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--a', nargs='+', required=True)
    ap.add_argument('--b', nargs='+', required=True)
    ap.add_argument('--lag', type=float, default=3451.9, help='expected airing spacing, s')
    ap.add_argument('--band', type=float, default=150.0, help='search band around it, s')
    args = ap.parse_args()
    a = {}
    for spec in args.a:
        path, fc = spec.rsplit(':', 1)
        for s, w in g192_frames(path, int(fc)):
            a[s] = w
    b = {}
    for t in args.b:
        b.update(transport_words(t))
    bkeys = collections.Counter(bytes(w[CLEAR]) for w in b.values())
    akeys = collections.Counter(bytes(w[CLEAR]) for w in a.values())
    index = collections.defaultdict(list)
    for s, w in b.items():
        index[bytes(w[CLEAR])].append(s)
    exact, lags = 0, collections.Counter()
    for s, w in a.items():
        k = bytes(w[CLEAR])
        if bkeys[k] > 2 or akeys[k] > 2:
            continue
        for sb in index.get(k, []):
            exact += 1
            lags[sb - s] += 1
    # near matches at every lag in the band: fraction of the 22 octets equal, per lag
    bs = np.array(sorted(b)); bw = np.stack([b[s][CLEAR] for s in bs])
    pos = {s: i for i, s in enumerate(bs)}
    lo, hi = int((args.lag - args.band)*50), int((args.lag + args.band)*50)
    as_ = np.array(sorted(a)); aw = np.stack([a[s][CLEAR] for s in as_])
    best = []
    for lag in range(lo, hi + 1):
        idx = [(i, pos[s + lag]) for i, s in enumerate(as_) if s + lag in pos]
        if len(idx) < 50:
            continue
        ia, ib = map(np.array, zip(*idx))
        eq = (aw[ia] == bw[ib]).mean(axis=1)
        best.append((float(np.mean(eq >= 20/22)), float(eq.mean()), lag, len(idx)))
    best.sort(reverse=True)
    # chance level of octet equality: random pairs
    rng = np.random.default_rng(20261205)
    ra, rb = rng.integers(0, len(aw), 20000), rng.integers(0, len(bw), 20000)
    chance = float((aw[ra] == bw[rb]).mean())
    res = dict(a_frames=len(a), b_words=len(b), clear_octets=CLEAR,
               exact_matches_nontrivial=exact, exact_lags_top=lags.most_common(10),
               band_s=[args.lag - args.band, args.lag + args.band], lags_tested=len(best),
               top_lags=[dict(frac_ge20of22=x[0], mean_octet_eq=x[1], lag_slots=x[2], lag_s=x[2]/50, pairs=x[3])
                         for x in best[:10]],
               octet_eq_chance=chance)
    Path(args.out).write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != 'clear_octets'}, indent=1))


if __name__ == '__main__':
    main()
