"""128-EEA2 with every 32-bit integer key (4 zero-padded placements), screened exactly on one March group.

    nice -n 5 python int32.py EEA2_INT32_BIN LIBGPP REFS_DIR OUT.json [--threads 2] [--hi 4294967296]

1. KAT: the scanner's VAES key schedule + encryption path reproduces keystream blocks 1-2 of all six
   3GPP TS 33.401 C.1 128-EEA2 test sets.
2. Planted control: a random integer key / placement / COUNT variant / BEARER / DIRECTION / block / output transform
   generates the 'key' of the first March group with the KAT-certified library; the scan must report exactly it.
3. Negative: the real key of a different March group assigned to the first group's counter (derangement).
4. Screen: real ks of the first March group under each inverse output transform (identity, bswap32 words, bitrev8;
   all involutions). Any hit is re-scored on all 865 March groups with match.score and must reproduce >= 2 groups.
"""
import argparse
import ctypes
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import kat as katmod  # noqa: E402
import match  # noqa: E402
import sweep  # noqa: E402


def placed(K, p):
    k = bytearray(16)
    b = K.to_bytes(4, 'big' if p in (0, 2) else 'little')
    k[(12 if p >= 2 else 0):(16 if p >= 2 else 4)] = b
    return bytes(k)


def inv_t(x, t):
    return sweep.apply_transform(bytes(x), t).tobytes()


def run_scan(binary, c0, lo, hi, threads, targets):
    args = [binary, '--scan', str(c0), str(lo), str(hi), str(threads)] + [f'{k}:{v.hex()}' for k, v in targets]
    t0 = time.time()
    p = subprocess.run(args, capture_output=True, text=True, check=True)
    hits = [json.loads(ln) for ln in p.stdout.split('\n') if ln.strip()]
    return hits, time.time() - t0, p.stderr.strip().split('\n')[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('binary')
    ap.add_argument('lib')
    ap.add_argument('refs')
    ap.add_argument('out')
    ap.add_argument('--threads', type=int, default=2)
    ap.add_argument('--hi', type=int, default=2**32)
    args = ap.parse_args()
    rng = np.random.default_rng(32_2026_1130)
    L = sweep.lib(args.lib)
    rep = dict(placements=['K BE in bytes 0..3', 'K LE in bytes 0..3', 'K BE in bytes 12..15 (128-bit integer)', 'K LE in bytes 12..15'],
               count_variants=sweep.COUNTS, bearers=[0, 1], directions=[0, 1], blocks=['KS[0:16] (T1)', 'KS[16:32] (T2)'],
               transforms=sweep.TRANSFORMS)
    # 1. KAT of the VAES path
    t = (Path(args.refs) / '133401.txt').read_text(errors='replace')
    kat = []
    for s in katmod.split_sets(katmod.body_lines(t), r'^C\.1\s+128-EEA2', r'^C\.2\s'):
        f = katmod.parse_fields(s['lines'])
        out = subprocess.run([args.binary, '--kat', f['key'], f['count'], str(int(f['bearer'], 16)), str(int(f['direction'], 16))],
                             capture_output=True, text=True, check=True).stdout.split()
        want = [kb.hex() for kb in f['keystream_blocks'][:2]]
        kat.append(dict(primitive='AES-128 VAES path / 128-EEA2', source='3GPP TS 33.401 V19.2.0 Annex C.1 test set %d keystream blocks 1-2' % s['set'],
                        key=f['key'], count=f['count'], expected=want, got=out, passed=out == want))
    rep['kat'] = kat
    if not all(k['passed'] for k in kat) or len(kat) != 6:
        rep['verdict'] = 'not tested (KAT failed)'
        Path(args.out).write_text(json.dumps(rep, indent=1))
        sys.exit(1)
    z = match.load()
    names = list(z['capture_names'])
    sel = (z['capture'] == names.index('march16-idle')) & z['has_trailer']
    order = np.argsort(z['counter'][sel])
    counters = np.ascontiguousarray(z['counter'][sel][order], np.uint32)
    real = np.ascontiguousarray(z['ks'][sel][order], np.uint8)
    c0 = int(counters[0])
    # 2. planted
    Kp, pp, vp, bp, dp, jp, tp = (int(rng.integers(args.hi)), int(rng.integers(4)), int(rng.integers(7)),
                                  int(rng.integers(2)), int(rng.integers(2)), int(rng.integers(2)), int(rng.integers(3)))
    planted_ks = sweep.predict(L, 1, np.frombuffer(placed(Kp, pp), np.uint8), vp, bp, dp, tp, jp, counters)
    targets = [('real/identity', real[0].tobytes()), ('real/bswap32-words', inv_t(real[0], 1)), ('real/bitrev8', inv_t(real[0], 2)),
               ('negative/derangement', real[int(rng.integers(1, len(real)))].tobytes()),
               ('planted', inv_t(planted_ks[0], tp))]
    rep['first_group_counter'] = c0
    rep['planted'] = dict(K=Kp, placement=pp, count_variant=sweep.COUNTS[vp], bearer=bp, direction=dp, block=jp,
                          transform=sweep.TRANSFORMS[tp])
    # quick planted check on a small window first (catches a broken scanner before the long run)
    w0 = max(0, Kp - 2**20)
    hits, dt, _ = run_scan(args.binary, c0, w0, min(args.hi, w0 + 2**21), args.threads, targets)
    rep['planted_window_hits'] = hits
    print('planted window', hits, flush=True)
    hits, dt, tail = run_scan(args.binary, c0, 0, args.hi, args.threads, targets)
    rep['scan_seconds'] = round(dt, 1)
    rep['scan_log'] = tail
    rep['keys_scanned'] = args.hi
    rep['tuples_tested'] = args.hi * 4 * 7 * 2 * 2 * 2 * 3
    # over the full 32-bit range the LE placements enumerate the same 16-byte keys as the BE placements
    # (K <-> bswap32(K)), so the distinct keys are the 2^33 - 1 keys with one nonzero 4-byte end word
    full = args.hi == 2**32
    rep['distinct_keys'] = 2 * args.hi - 1 if full else None
    rep['distinct_tuples'] = (2 * args.hi - 1) * 7 * 2 * 2 * 2 * 3 if full else None
    rep['hits'] = hits
    pl = [h for h in hits if h['target'] == 'planted']
    rep['planted_found'] = any(h['K'] == Kp and h['placement'] == pp and h['count_variant'] == vp and h['bearer'] == bp
                               and h['direction'] == dp and h['block'] == jp for h in pl)
    rep['negative_hits'] = [h for h in hits if h['target'].startswith('negative')]
    confirmed = []
    for h in hits:
        if not h['target'].startswith('real'):
            continue
        tt = sweep.TRANSFORMS.index(h['target'].split('/')[1])
        pred = sweep.predict(L, 1, np.frombuffer(placed(h['K'], h['placement']), np.uint8), h['count_variant'], h['bearer'],
                             h['direction'], tt, h['block'], counters)
        confirmed.append(dict(hit=h, march=match.score(pred, real, family_size=rep['tuples_tested'] // 3)))
    rep['real_hits_rescored'] = confirmed
    ok = rep['planted_found'] and not rep['negative_hits']
    rep['verdict'] = ('HIT' if any(c['march']['exact16'] >= 2 for c in confirmed) else 'null') if ok else 'invalid controls'
    Path(args.out).write_text(json.dumps(rep, indent=1, default=str))
    print(json.dumps({k: rep[k] for k in ('planted', 'planted_found', 'negative_hits', 'scan_seconds', 'verdict')}, default=str))


if __name__ == '__main__':
    main()
