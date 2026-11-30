"""3gpp family of the key sweep: is ks[0..15] a 3GPP confidentiality keystream (or SRTP AES-CM) under a dictionary key?

    nice -n 5 python sweep.py LIBGPP KAT.json OUTDIR [--threads 2] [--keys N] [--only CONS]

Constructions (C engine in gpp.c, each certified by kat.py; a construction whose KAT failed is 'not tested'):
  0 128-EEA1 / UEA2 (SNOW 3G)   1 128-EEA2 (AES-128-CTR, T1 = COUNT||BEARER||DIR||0^26||0^64)
  2 128-EEA3 (ZUC)              3 UEA1 = KASUMI f8      4 SRTP AES-CM (RFC 3711), packet index = counter variant
Dictionary: specials, 12 strings x {UTF-8, UTF-16LE, UTF-16BE} x {zero-pad, repeat, MD5, SHA-1, SHA-256, SM3},
every 16-byte key of the KAT documents, and each of those with the bytes of every 32-bit word reversed.
Per key, for cons 0..3: COUNT in {c, c-1, c+1, 3c, 3c+1, 3c+2, bswap32(c)} x BEARER 0..31 x DIRECTION 0/1;
for SRTP: {RFC 3711 KDF with SRTP labels 0/2, SRTCP labels 3/5, key used directly with zero salt} x SSRC in {0..31,
'KCBS'} x the same 7 index variants (master salt = 0, kdr = 0).
Then output transform {identity, byte swap within 32-bit words, bit reversal within bytes} x extraction
{KS[0:16], KS[16:32], KS[44:60], KS[0::3], KS[1::3], KS[2::3]} (first 16 bytes of each).
Screened on the 865 exact March 16 labels; target sets per run: real keys, counter-derangement negative (real keys
assigned to permuted counters), and a key planted by the same construction for the real March counters.
"""
import argparse
import ctypes
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import binom

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import match  # noqa: E402

CONS = ['128-EEA1 (SNOW 3G)', '128-EEA2 (AES-128-CTR)', '128-EEA3 (ZUC)', 'UEA1 (KASUMI f8)', 'SRTP AES-CM (RFC 3711)']
KAT_NEEDS = [['SNOW 3G', 'SNOW 3G f8 (UEA2 = 128-EEA1)'], ['AES-128 (AES-NI)', '128-EEA2'], ['ZUC', '128-EEA3'],
             ['KASUMI', 'KASUMI f8 (UEA1)'], ['AES-128 (AES-NI)', 'SRTP AES-CM keystream', 'SRTP KDF (AES-CM PRF)']]
COUNTS = ['c', 'c-1', 'c+1', '3c', '3c+1', '3c+2', 'bswap32(c)']
TRANSFORMS = ['identity', 'bswap32-words', 'bitrev8']
EXTRACTIONS = ['KS[0:16]', 'KS[16:32]', 'KS[44:60]', 'KS[0::3]', 'KS[1::3]', 'KS[2::3]']
SRTP_MODES = ['kdf-srtp(labels 0,2)', 'kdf-srtcp(labels 3,5)', 'direct(salt 0)']
SSRCS = list(range(32)) + [0x4B434253]
NT, NE = 3, 6
N_TESTS = 288          # match.score: 16 byte_equal + 16 xor + 16 add + 240 perm
RNG = np.random.default_rng(3_2026_1130)


def dims(cons):
    return (7, 32, 2) if cons < 4 else (3, 33, 7)


def hyp_per_key(cons):
    a, b, c = dims(cons)
    return a * b * c * NT * NE


def decode(cons, h, keynames):
    a_, b_, c_ = dims(cons)
    e = h % NE; h //= NE
    t = h % NT; h //= NT
    c = h % c_; h //= c_
    b = h % b_; h //= b_
    a = h % a_; k = h // a_
    d = dict(construction=CONS[cons], key=keynames[k], transform=TRANSFORMS[t], extraction=EXTRACTIONS[e])
    if cons < 4:
        d.update(count=COUNTS[a], bearer=b, direction=c)
    else:
        d.update(kdf=SRTP_MODES[a], ssrc=SSRCS[b], index=COUNTS[c])
    return d, (k, a, b, c, t, e)


# ----------------------------------------------------------------------------- dictionary
def fit16(b, how):
    if how == 'zpad':
        return (b + bytes(16))[:16]
    if how == 'repeat':
        return (b * (16 // len(b) + 1))[:16]
    if how == 'md5':
        return hashlib.md5(b).digest()
    if how == 'sha1':
        return hashlib.sha1(b).digest()[:16]
    if how == 'sha256':
        return hashlib.sha256(b).digest()[:16]
    if how == 'sm3':
        return hashlib.new('sm3', b).digest()[:16]
    raise ValueError(how)


def dictionary(kat):
    keys = {}

    def add(name, k):
        assert len(k) == 16
        keys.setdefault(bytes(k), name)
    add('zero', bytes(16))
    add('all-FF', b'\xff' * 16)
    add('00..0F', bytes(range(16)))
    add('0F..00', bytes(range(15, -1, -1)))
    words = ['KCBS', 'KCBS2', 'KCBS-2', 'A00002', 'DPRK', 'Korea', 'Pyongyang', 'Juche', 'DRM', 'drm',
             '조선중앙방송', '조선중앙제2라지오방송']
    for w in words:
        for enc in ('utf-8', 'utf-16le', 'utf-16be'):
            b = w.encode(enc)
            for how in ('zpad', 'repeat', 'md5', 'sha1', 'sha256', 'sm3'):
                add(f'{how}({w!r}.{enc})', fit16(b, how))
    for v in kat['vectors']:
        for fld in ('key', 'session_key', 'master_key'):
            if fld in v and v['primitive'] not in ('note',):
                k = bytes.fromhex(v[fld])
                if len(k) == 16:
                    add(f'testkey({v["source"][:60]})', k)
    # implementation-endianness variant: every key also with the bytes of each 32-bit word reversed
    # (a u32-word key loaded little-endian, e.g. SNOW 3G K[i] filled by memcpy on x86)
    for k, nm in list(keys.items()):
        add(f'bswap32w({nm})', np.frombuffer(k, np.uint8).reshape(4, 4)[:, ::-1].tobytes())
    names = list(keys.values())
    arr = np.frombuffer(b''.join(keys.keys()), np.uint8).reshape(-1, 16)
    return arr, names


# ----------------------------------------------------------------------------- C library
def lib(path):
    L = ctypes.CDLL(str(path))
    P = ctypes.c_void_p
    L.engine.argtypes = [ctypes.c_int, ctypes.c_int, P, ctypes.c_int, P, ctypes.c_int, P, P, ctypes.c_int]
    L.predict.argtypes = [ctypes.c_int, P, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                          ctypes.c_int, P, P]
    L.keystream64.argtypes = [ctypes.c_int, P, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint32, P]
    L.stats.argtypes = [P, P, ctypes.c_int, P]
    for f in ('eea1_keystream', 'eea2_keystream', 'eea3_keystream', 'kasumi_f8_keystream'):
        getattr(L, f).argtypes = [ctypes.c_char_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_int, P, ctypes.c_int]
    L.aes128_block.argtypes = [ctypes.c_char_p, ctypes.c_char_p, P]
    L.srtp_kdf.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, P, ctypes.c_int]
    return L


def ptr(a):
    return a.ctypes.data_as(ctypes.c_void_p)


def predict(L, cons, key, a, b, c, t, e, counters):
    out = np.zeros((len(counters), 16), np.uint8)
    key = np.ascontiguousarray(key, np.uint8)
    cnt = np.ascontiguousarray(counters, np.uint32)
    L.predict(cons, ptr(key), a, b, c, t, e, len(cnt), ptr(cnt), ptr(out))
    return out


def ks64(L, cons, key, a, b, c, counter):
    out = np.zeros(64, np.uint8)
    key = np.ascontiguousarray(key, np.uint8)
    L.keystream64(cons, ptr(key), a, b, c, counter, ptr(out))
    return out.tobytes()


def count_variant(v, c):
    c = int(c)
    return [c, c - 1, c + 1, 3 * c, 3 * c + 1, 3 * c + 2, int.from_bytes(c.to_bytes(4, 'big'), 'little')][v] % 2**32


def engine_path_check(L, rng):
    """The engine's precomputed-schedule paths must equal the KAT-certified standalone functions; SRTP's IV is
    rebuilt here from the RFC 3711 4.1.1 integer formula and encrypted with the KAT-certified AES block."""
    bad = 0
    fns = ['eea1_keystream', 'eea2_keystream', 'eea3_keystream', 'kasumi_f8_keystream']
    for _ in range(40):
        key = rng.integers(0, 256, 16, dtype=np.uint8)
        c = int(rng.integers(0, 2**32))
        for cons in range(4):
            v, b, d = int(rng.integers(7)), int(rng.integers(32)), int(rng.integers(2))
            buf = ctypes.create_string_buffer(64)
            getattr(L, fns[cons])(key.tobytes(), count_variant(v, c), b, d, buf, 64)
            bad += buf.raw != ks64(L, cons, key, v, b, d, c)
        m, s, v = int(rng.integers(3)), int(rng.integers(33)), int(rng.integers(7))
        if m < 2:
            ke, ksalt = ctypes.create_string_buffer(16), ctypes.create_string_buffer(14)
            L.srtp_kdf(key.tobytes(), bytes(14), [0, 3][m], ke, 16)
            L.srtp_kdf(key.tobytes(), bytes(14), [2, 5][m], ksalt, 14)
            ek, salt = ke.raw, ksalt.raw
        else:
            ek, salt = key.tobytes(), bytes(14)
        iv = (int.from_bytes(salt, 'big') << 16) ^ (SSRCS[s] << 64) ^ (count_variant(v, c) << 16)
        want = b''
        for j in range(4):
            blk = ctypes.create_string_buffer(16)
            L.aes128_block(ek, ((iv + j) % 2**128).to_bytes(16, 'big'), blk)
            want += blk.raw
        bad += want != ks64(L, 4, key, m, s, v, c)
    return bad


def apply_transform(ks, t):
    ks = np.frombuffer(ks, np.uint8)
    if t == 1:
        return ks.reshape(-1, 4)[:, ::-1].reshape(-1)
    if t == 2:
        return np.array([int(f'{x:08b}'[::-1], 2) for x in ks], np.uint8)
    return ks


def extract(ks, e):
    return [ks[0:16], ks[16:32], ks[44:60], ks[0::3][:16], ks[1::3][:16], ks[2::3][:16]][e]


def derangement(n, rng):
    while True:
        p = rng.permutation(n)
        if not np.any(p == np.arange(n)):
            return p


def pvals(n):
    c = np.arange(n + 2)
    pb = binom.sf(c - 1, n, 1 / 256)
    return pb, np.minimum(1.0, 256 * pb)


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('lib')
    ap.add_argument('kat')
    ap.add_argument('outdir')
    ap.add_argument('--threads', type=int, default=2)
    ap.add_argument('--keys', type=int, default=0, help='limit dictionary size (benchmark)')
    ap.add_argument('--only', type=int, nargs='*', default=None)
    args = ap.parse_args()
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    L = lib(args.lib)
    kat = json.loads(Path(args.kat).read_text())
    kat_ok = [all(kat['summary'].get(p, {}).get('all_passed') for p in need) for need in KAT_NEEDS]
    z = match.load()
    names = list(z['capture_names'])
    mi = names.index('march16-idle')
    sel = (z['capture'] == mi) & z['has_trailer']
    order = np.argsort(z['counter'][sel])
    counters = np.ascontiguousarray(z['counter'][sel][order], np.uint32)
    real = np.ascontiguousarray(z['ks'][sel][order], np.uint8)
    n = len(counters)
    keys, keynames = dictionary(kat)
    if args.keys:
        keys, keynames = keys[:args.keys], keynames[:args.keys]
    perm = derangement(n, RNG)
    neg = np.ascontiguousarray(real[perm])
    path_bad = engine_path_check(L, RNG)
    cons_list = args.only if args.only is not None else list(range(5))
    family = int(sum(len(keys) * hyp_per_key(c) for c in range(5)))
    pb, p256 = pvals(n)
    report = dict(rows=n, capture='march16-idle', counter_range=[int(counters[0]), int(counters[-1])],
                  dictionary_keys=len(keys), family_size=family, tests_per_hypothesis=N_TESTS,
                  bonferroni_m=family * N_TESTS, engine_path_mismatches=int(path_bad),
                  kat_ok={CONS[i]: bool(kat_ok[i]) for i in range(5)}, constructions={})
    (out / 'dictionary.json').write_text(json.dumps([dict(name=nm, key=k.tobytes().hex()) for nm, k in zip(keynames, keys)], indent=0))
    print(f'rows {n}, keys {len(keys)}, family {family}, engine path mismatches {path_bad}', flush=True)
    if path_bad:
        print('engine path check failed; refusing to run')
        sys.exit(1)
    for cons in cons_list:
        rec = dict(hypotheses=len(keys) * hyp_per_key(cons), kat_passed=bool(kat_ok[cons]))
        report['constructions'][CONS[cons]] = rec
        if not kat_ok[cons]:
            rec['verdict'] = 'not tested (KAT failed)'
            continue
        # planted positive control: a dictionary key and random parameters of this construction
        a_, b_, c_ = dims(cons)
        pk = int(RNG.integers(len(keys)))
        pa, pbb, pc, pt, pe = (int(RNG.integers(a_)), int(RNG.integers(b_)), int(RNG.integers(c_)),
                               int(RNG.integers(NT)), int(RNG.integers(NE)))
        planted = predict(L, cons, keys[pk], pa, pbb, pc, pt, pe, counters)
        planted_h = ((((pk * a_ + pa) * b_ + pbb) * c_ + pc) * NT + pt) * NE + pe
        targets = np.ascontiguousarray(np.stack([real, neg, planted]))
        H = len(keys) * hyp_per_key(cons)
        res = np.zeros((H, 3, 3), np.uint16)
        t0 = time.time()
        L.engine(cons, len(keys), ptr(np.ascontiguousarray(keys)), n, ptr(counters), 3, ptr(targets), ptr(res), args.threads)
        dt = time.time() - t0
        np.savez_compressed(out / f'stats_cons{cons}.npz', stats=res, keys=keys, counters=counters,
                            planted=np.array([pk, pa, pbb, pc, pt, pe]), derangement=perm)
        rec['seconds'] = round(dt, 1)
        for g, gname in enumerate(['real', 'negative_derangement', 'planted']):
            ex, be, xa = res[:, g, 0].astype(int), res[:, g, 1].astype(int), res[:, g, 2].astype(int)
            praw = np.minimum(pb[be], p256[xa])
            pbonf = np.minimum(1.0, praw * N_TESTS * family)
            flag = (ex >= 2) | (pbonf < 0.01)
            best = int(np.lexsort((praw, -ex))[0])          # most exact rows first, then smallest p
            bd, idx = decode(cons, best, keynames)
            # re-score the strongest hypothesis with match.score itself
            target = [real, neg, planted][g]
            ms = match.score(predict(L, cons, keys[idx[0]], *idx[1:], counters), target, family_size=family)
            r = dict(flagged=int(flag.sum()), exact16_ge2=int((ex >= 2).sum()), max_exact16=int(ex.max()),
                     strongest=dict(hypothesis=bd, exact16=int(ex[best]), max_byte_or_perm_equal=int(be[best]),
                                    max_xor_or_add_const=int(xa[best]), p_raw=float(praw[best]),
                                    p_bonferroni=float(pbonf[best]), match_score=ms),
                     max_byte_or_perm_equal=int(be.max()), max_xor_or_add_const=int(xa.max()),
                     flagged_examples=[decode(cons, int(h), keynames)[0] | dict(exact16=int(ex[h]))
                                       for h in np.flatnonzero(flag)[:12]])
            if gname == 'planted':
                r['planted_hypothesis'] = decode(cons, planted_h, keynames)[0]
                r['planted_exact16'] = int(ex[planted_h])
                r['planted_found'] = bool(ex[planted_h] == n and flag[planted_h])
                r['other_exact16_ge2'] = int((ex >= 2).sum() - (ex[planted_h] >= 2))
            rec[gname] = r
        # whitened planted: the same planted keys XOR a constant byte vector must flag via xor_const (near miss)
        wvec = RNG.integers(1, 256, 16, dtype=np.uint8)
        wm = match.score(predict(L, cons, keys[pk], pa, pbb, pc, pt, pe, counters), planted ^ wvec, family_size=family)
        rec['planted_whitened_match_score'] = wm
        # cross-check C statistics against match.score on random hypotheses
        mism = 0
        for h in RNG.integers(0, H, 25):
            _, idx = decode(cons, int(h), keynames)
            pr = predict(L, cons, keys[idx[0]], *idx[1:], counters)
            for g, target in enumerate([real, neg, planted]):
                eq = pr == target
                perm_eq = max(int((pr[:, i] == target[:, j]).sum()) for i in range(16) for j in range(16))
                xa = max(max(np.bincount(pr[:, j] ^ target[:, j], minlength=256).max(),
                             np.bincount((target[:, j].astype(np.int16) - pr[:, j]).astype(np.uint8), minlength=256).max())
                         for j in range(16))
                mism += (int(eq.all(1).sum()), perm_eq, int(xa)) != tuple(int(x) for x in res[h, g])
        rec['c_vs_python_stat_mismatches_of_75'] = mism
        rr = rec['real']
        rec['verdict'] = ('HIT' if rr['exact16_ge2'] else 'flag' if rr['flagged'] else 'null') \
            if rec['planted']['planted_found'] and not rec['negative_derangement']['flagged'] and mism == 0 else 'invalid controls'
        print(f"{CONS[cons]}: {H} hyps in {dt:.0f}s; real flagged {rr['flagged']} (exact>=2: {rr['exact16_ge2']}), "
              f"strongest p_bonf {rr['strongest']['p_bonferroni']:.3g}; negative flagged {rec['negative_derangement']['flagged']}; "
              f"planted found {rec['planted']['planted_found']}; stat mismatches {mism}; verdict {rec['verdict']}", flush=True)
        (out / 'sweep.json').write_text(json.dumps(report, indent=1, default=str))
    (out / 'sweep.json').write_text(json.dumps(report, indent=1, default=str))


if __name__ == '__main__':
    main()
