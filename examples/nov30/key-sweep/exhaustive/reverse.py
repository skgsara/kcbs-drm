"""Reverse role of the exhaustive family: key = an encoding of the group counter, plaintext = a fixed secret.

    ks(c) = ext( E_{K(c)}(P) )   (dir E)      or      ks(c) = ext( D_{K(c)}(P) )   (dir D)

Because the key is known for every group, the secret plaintext is recovered exactly by one block operation per group:
P = D_{K(c)}(ext(ks)) (dir E) or E_{K(c)}(ext(ks)) (dir D). This tests every 32-bit integer k at once, for every
plaintext key set of the forward role, without enumerating them; and it tests every fixed 128-bit P as well (P is
the same in every group <=> the recovered blocks collide).

Tests per (cipher, counter-key encoding, extraction, dir), on the 865 March groups (screen) and each November capture
(confirm, has_trailer rows only):
  int32      the recovered block is enc(k) for some 32-bit k under a plaintext key set (o0, o4, o8, o12, r4, hexl,
             hexu, hexl2, hexu2): chance <= 2^-96 per group
  fixed128   two groups recover the same 128-bit block (chance ~2^-108 over 865 groups)
  struct     >= 9 bytes 0x00 or 0xFF in a recovered block
  score      match.score of the best-guess fixed plaintext P = block of the first group, on all other groups
Controls: counter derangement (K(c) of another group) must not flag; four planted corpora (both ciphers, both dirs,
random encoding, extraction, plaintext key set and k) must flag on every test.

    python3 reverse.py [--rows N]      -> work/key-sweep/exhaustive/reverse.json
"""
import argparse
import subprocess
import sys
import tempfile
from collections import Counter

import numpy as np

import lib

CIPHERS = ['aes', 'sm4']
PT_SETS = ['o0', 'o4', 'o8', 'o12', 'r4', 'hexl', 'hexu', 'hexl2', 'hexu2']
HEXL, HEXU = set(b'0123456789abcdef'), set(b'0123456789ABCDEF')


def key_encodings():
    E = {}
    for f in lib.FORMS:
        E[f] = lambda c, f=f: lib.form_block(c, f)
    E['rep4be'] = lambda c: int(c).to_bytes(4, 'big') * 4
    E['rep4le'] = lambda c: int(c).to_bytes(4, 'little') * 4
    E['hexl'] = lambda c: f'{int(c):08x}'.encode() + bytes(8)
    E['hexu'] = lambda c: f'{int(c):08X}'.encode() + bytes(8)
    E['hexl2'] = lambda c: f'{int(c):08x}'.encode() * 2
    E['hexu2'] = lambda c: f'{int(c):08X}'.encode() * 2
    E['dec'] = lambda c: str(int(c)).encode().ljust(16, b'\0')
    E['dec10'] = lambda c: f'{int(c):010d}'.encode().ljust(16, b'\0')
    E['dec16'] = lambda c: f'{int(c):016d}'.encode()
    return E


# nominal registered counter-key encodings inside the list above
REGISTERED_KEY_ENCODINGS = ['be0', 'le0', 'be12', 'le12', 'rep4be', 'rep4le']


def int32_class(b):
    """All (plaintext key set, k) such that the block is that key set's encoding of k."""
    b = bytes(b)
    out = []
    for off in (0, 4, 8, 12):
        if b[:off] == bytes(off) and b[off + 4:] == bytes(12 - off):
            out.append((f'o{off}', int.from_bytes(b[off:off + 4], 'big')))
    if b[0:4] == b[4:8] == b[8:12] == b[12:16]:
        out.append(('r4', int.from_bytes(b[:4], 'big')))
    for name, alpha in (('hexl', HEXL), ('hexu', HEXU)):
        if all(x in alpha for x in b[:8]):
            if b[8:] == bytes(8):
                out.append((name, int(b[:8], 16)))
            if b[8:] == b[:8]:
                out.append((name + '2', int(b[:8], 16)))
    return out


def struct(b):
    return max(b.count(0), b.count(255))


def recover(cipher, keyenc, ext, dr, counters, ks):
    E = key_encodings()[keyenc]
    X = lib.EXTRACTIONS[ext]
    return [lib.ecb(cipher, E(c), X(k.tobytes()), dec=dr == 'E') for c, k in zip(counters, ks)]


def predict(cipher, keyenc, ext, dr, counters, P):
    E = key_encodings()[keyenc]
    X = lib.EXTRACTIONS[ext]
    return np.array([np.frombuffer(X(lib.ecb(cipher, E(c), P, dec=dr == 'D')), np.uint8) for c in counters])


def analyse(cipher, keyenc, ext, dr, counters, ks, family_size):
    blocks = recover(cipher, keyenc, ext, dr, counters, ks)
    i32 = [(r, cls) for r, b in enumerate(blocks) for cls in int32_class(b)]
    dup = [b.hex() for b, n in Counter(blocks).items() if n > 1]
    st = [struct(b) for b in blocks]
    sc = lib.match.score(predict(cipher, keyenc, ext, dr, counters[1:], blocks[0]), ks[1:], family_size)
    flag = bool(i32 or dup or max(st) >= 9 or sc['flag'])
    return dict(cipher=cipher, keyenc=keyenc, ext=ext, dir=dr, rows=len(blocks), int32=i32[:20], n_int32=len(i32),
                fixed128_duplicates=dup[:20], n_dup=len(dup), max_struct=int(max(st)), score=sc, flag=flag,
                _blocks=blocks)


def all_hypotheses():
    return [(c, k, e, d) for c in CIPHERS for k in key_encodings() for e in lib.EXTRACTIONS for d in 'ED']


def cross_check(samples):
    """exh.c on (key, block) pairs taken from this computation must agree with the library cipher."""
    with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False) as f:
        for s in samples:
            f.write(f"{s['key']} {s['inp']}\n")
        name = f.name
    out = {}
    for cipher in CIPHERS:
        sub = [s for s in samples if s['cipher'] == cipher]
        with open(name + cipher, 'w') as f:
            for s in sub:
                f.write(f"{s['key']} {s['inp']}\n")
        lines = subprocess.run([str(lib.EXH), 'katfile', cipher, name + cipher], capture_output=True, text=True,
                               check=True).stdout.split('\n')
        ok = 0
        for s, ln in zip(sub, lines):
            e, d, lanes = ln.split()
            ok += (e == lib.ecb(cipher, bytes.fromhex(s['key']), bytes.fromhex(s['inp'])).hex()
                   and d == lib.ecb(cipher, bytes.fromhex(s['key']), bytes.fromhex(s['inp']), dec=True).hex() and lanes == '1')
        out[cipher] = dict(n=len(sub), agree=ok)
    return out


def main(rows=None):
    H = all_hypotheses()
    fam = len(H)
    rng = np.random.default_rng([lib.SEED, 77])
    res = dict(family_size=fam, hypotheses=len(H), key_encodings=list(key_encodings()), registered_key_encodings=REGISTERED_KEY_ENCODINGS,
               plaintext_sets=PT_SETS, extractions=list(lib.EXTRACTIONS), screen={}, confirm={}, negative={}, planted=[])
    d = lib.load_capture('march16-idle')
    c, ks = d['counter'][:rows], d['ks'][:rows]
    perm = lib.derangement(len(c), lib.SEED + 2)
    flagged, samples = [], []
    strongest = None
    for h in H:
        a = analyse(*h, c, ks, fam)
        blocks = a.pop('_blocks')
        key = key_encodings()[h[1]](c[0])
        samples.append(dict(cipher=h[0], key=key.hex(), inp=lib.EXTRACTIONS[h[2]](ks[0].tobytes()).hex()))
        res['screen']['/'.join(h)] = a
        if a['flag']:
            flagged.append('/'.join(h))
        if strongest is None or a['score']['strongest']['p_bonferroni'] < strongest[1]['score']['strongest']['p_bonferroni']:
            strongest = ('/'.join(h), a)
        n = analyse(h[0], h[1], h[2], h[3], c[perm], ks, fam)
        n.pop('_blocks')
        res['negative']['/'.join(h)] = dict(flag=n['flag'], n_int32=n['n_int32'], n_dup=n['n_dup'], max_struct=n['max_struct'],
                                            p_bonferroni=n['score']['strongest']['p_bonferroni'], exact16=n['score']['exact16'])
        del blocks
    res['screen_flagged'] = flagged
    res['negative_flagged'] = [k for k, v in res['negative'].items() if v['flag']]
    res['strongest'] = dict(hypothesis=strongest[0], score=strongest[1]['score'], max_struct=strongest[1]['max_struct'])
    res['max_struct_overall'] = max(v['max_struct'] for v in res['screen'].values())
    # November confirmation (all hypotheses: it is cheap) on has_trailer rows of each capture
    z = lib.match.load()
    names = lib.capture_names()
    for ci, name in enumerate(names):
        if name == 'march16-idle':
            continue
        m = (z['capture'] == ci) & z['has_trailer']
        o = np.argsort(z['counter'][m])
        cc, kk = z['counter'][m][o].astype(np.int64)[:rows], z['ks'][m][o][:rows]
        if len(cc) < 2:
            res['confirm'][name] = dict(rows=int(len(cc)), flagged=[], max_struct=None,
                                        note='excluded: no has_trailer rows (all-zero trailer rows are always masked)')
            continue
        fl, mx = [], 0
        for h in H:
            a = analyse(*h, cc, kk, fam)
            a.pop('_blocks')
            mx = max(mx, a['max_struct'])
            if a['flag']:
                fl.append(dict(h='/'.join(h), n_int32=a['n_int32'], n_dup=a['n_dup'], max_struct=a['max_struct'],
                               exact16=a['score']['exact16'], p_bonferroni=a['score']['strongest']['p_bonferroni']))
        res['confirm'][name] = dict(rows=int(len(cc)), flagged=fl, max_struct=mx)
    # planted controls: plant ks = ext(E/D_{K(c)}(P)) on the March counters, P = enc(k) under a random plaintext key set
    for cipher in CIPHERS:
        for dr in 'ED':
            ke = list(key_encodings())[int(rng.integers(len(key_encodings())))]
            ext = list(lib.EXTRACTIONS)[int(rng.integers(len(lib.EXTRACTIONS)))]
            ps = PT_SETS[int(rng.integers(len(PT_SETS)))]
            k = int(rng.integers(0, 2**32))
            P = lib.key_bytes(ps, k)
            planted_ks = predict(cipher, ke, ext, dr, c, P)
            a = analyse(cipher, ke, ext, dr, c, planted_ks, fam)
            a.pop('_blocks')
            found = all(any(cls == (ps, k) for rr, cls in a['int32'] if rr == r) for r in range(min(20, len(c))))
            found = found and a['n_int32'] >= len(c) and a['n_dup'] >= 1 and a['score']['exact16'] == len(c) - 1 and a['score']['flag']
            # the derangement negative on the planted corpus must not flag
            n = analyse(cipher, ke, ext, dr, c[perm], planted_ks, fam)
            n.pop('_blocks')
            res['planted'].append(dict(cipher=cipher, dir=dr, keyenc=ke, ext=ext, pt_set=ps, k=k, P=P.hex(), found=bool(found),
                                       n_int32=a['n_int32'], n_dup=a['n_dup'], exact16=a['score']['exact16'], flag=a['flag'],
                                       deranged_flag=n['flag'], deranged_exact16=n['score']['exact16']))
    res['cross_check_exh_vs_library'] = cross_check(samples)
    res['tuples'] = dict(per_hypothesis_int32=len(PT_SETS) * 2**32, int32_tuples=len(H) * len(PT_SETS) * 2**32,
                         registered_int32_tuples=2 * len(REGISTERED_KEY_ENCODINGS) * 2 * 3 * 2**32,
                         note='registered: 2 ciphers x 6 counter-key encodings x 2 dirs x {o0,o12,r4} x 2^32, extraction id; '
                              'int32_tuples counts all encodings, extractions and the 9 plaintext key sets')
    res['ok'] = (not res['negative_flagged'] and all(p['found'] and not p['deranged_flag'] for p in res['planted'])
                 and all(v['agree'] == v['n'] for v in res['cross_check_exh_vs_library'].values()))
    lib.dump(res, lib.OUT / ('reverse.json' if rows is None else f'reverse_rows{rows}.json'))
    print(f"reverse: {len(H)} hypotheses, screen flagged={flagged}, negative flagged={res['negative_flagged']}, "
          f"planted found={[p['found'] for p in res['planted']]}, deranged planted flag={[p['deranged_flag'] for p in res['planted']]}, "
          f"max_struct={res['max_struct_overall']}, strongest={res['strongest']['hypothesis']} "
          f"p_bonf={res['strongest']['score']['strongest']['p_bonferroni']:.3g}, "
          f"november flagged={ {k: len(v['flagged']) for k, v in res['confirm'].items()} }, cross={res['cross_check_exh_vs_library']} ok={res['ok']}")
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--rows', type=int, default=None)
    a = ap.parse_args()
    sys.exit(0 if main(a.rows)['ok'] else 1)
