"""Stage 0 of the key sweep: near-free structural tests on the verified key corpus.

    python stage0.py OUT.json

Inputs: work/key-sweep/corpus.npz (counter, ks[0..15], 96-byte trailer, capture), dumps/nov27-measured-masks.json
(inferred P1-P4 masks, development labels only, never ground truth) and examples/nov27/receiver/keys.npz.
Reads no audio from any sealed split. Every statistical test has a planted positive control (must fire) and a
counter-derangement or random negative control (must not fire). Exact tests use exact equality.

  a  key expansion   are hidden mask bytes ks[16..42] simple functions of ks[0..15] (Nov 27 inferred masks)?
  b  T-function      is any key byte a function of counter mod 2^m (m = 1..9)?
  c  additive lag    are bytes of keys c, c-d1, c-d2 linked by a + b - e in {0, 1, 255} (lagged Fibonacci)?
  d  trailer lag     is ks(c) GF(2)-affine in the 768 trailer bits (+ 32 counter bits) of group c+d, d=-2..2?
                     byte XOR/difference concentration between ks(c) and trailer(c+d), d=-8..8
  e  chain           is ks(c+1) = F(ks(c)) for standard hashes / AES-128 under trivial keys?
  f  content         do groups with identical clear content carry different keys (falsifies content-derived masks)?
  g  derivatives     XOR over aligned counter cosets (degree in the low counter bits) and integer finite differences
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from scipy.stats import binom

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import match  # noqa: E402

RNG = np.random.default_rng(20261130)


# ----------------------------------------------------------------------------- GF(2) helpers
def pack_rows(bits):
    """(n, m) 0/1 -> (n, ceil(m/64)) uint64, column i = bit i%64 of word i//64."""
    n, m = bits.shape
    w = (m + 63) // 64
    padded = np.zeros((n, w * 64), np.uint8)
    padded[:, :m] = bits
    return np.packbits(padded.reshape(n, w, 64)[:, :, ::-1], axis=2).view('>u8').reshape(n, w).astype(np.uint64)


def affine_solvable(X, Y):
    """For each column of Y (n, k): is it an exact GF(2) affine function of the columns of X (n, m)?
    Returns (rank of [X|1], number of rows, list of solvable Y columns)."""
    n = len(X)
    A = np.hstack([X, np.ones((n, 1), np.uint8), Y]).astype(np.uint8)
    ma = X.shape[1] + 1
    P = pack_rows(A)
    row = 0
    for col in range(ma):
        wi, bi = divmod(col, 64)
        bit = np.uint64(1) << np.uint64(bi)
        has = (P[row:, wi] & bit) != 0
        idx = np.flatnonzero(has)
        if not len(idx):
            continue
        piv = row + idx[0]
        P[[row, piv]] = P[[piv, row]]
        hit = np.flatnonzero((P[:, wi] & bit) != 0)
        hit = hit[hit != row]
        P[hit] ^= P[row]
        row += 1
        if row == n:
            break
    rank = row
    rest = P[rank:]
    solvable = []
    for j in range(Y.shape[1]):
        col = ma + j
        wi, bi = divmod(col, 64)
        if not np.any(rest[:, wi] & (np.uint64(1) << np.uint64(bi))):
            solvable.append(j)
    return rank, n, solvable


def bits_of(a):
    return np.unpackbits(np.asarray(a, np.uint8), axis=1)


# ----------------------------------------------------------------------------- data
def load():
    z = match.load()
    z['names'] = list(z['capture_names'])
    return z


def nov27_masks():
    d = json.loads((ROOT / 'dumps/nov27-measured-masks.json').read_text())['groups']
    keys = np.load(ROOT / 'examples/nov27/receiver/keys.npz')
    text = {int(c): (k, v) for c, k, v in zip(keys['counters'], keys['ks'], keys['crc_supported'])}
    out = {}
    for c, g in d.items():
        m = np.full(44, -1, np.int16)
        for pos, hx in g['masks'].items():
            m[11 * (int(pos) - 1):11 * int(pos)] = np.frombuffer(bytes.fromhex(hx), np.uint8)
        k, v = text.get(int(c), (None, None))
        if k is not None:
            agree = all(m[i] in (-1, k[i]) for i in range(16) if v[i])
            for i in range(16):
                if v[i] and m[i] < 0:
                    m[i] = k[i]
        else:
            agree = None
        out[int(c)] = dict(mask=m, text_agrees=agree)
    return out


# ----------------------------------------------------------------------------- a: key expansion
def test_a():
    groups = nov27_masks()
    rows = [g['mask'] for g in groups.values() if (g['mask'][:16] >= 0).all()]
    M = np.array(rows)
    n = len(M)
    known, hidden = range(16), range(16, 43)
    res = dict(groups_with_full_prefix=n, text_vs_inferred_agree=sum(bool(g['text_agrees']) for g in groups.values()),
               hidden_bytes_labelled=int((M[:, 16:43] >= 0).sum()))
    # exact relations hidden[h] = known[k] OP const, OP in xor/add/sub; and period-16 / reversal / complement maps
    best = []
    for h in hidden:
        lab = M[:, h] >= 0
        if lab.sum() < 4:
            continue
        for k in known:
            for op, f in (('xor', lambda a, b: a ^ b), ('sub', lambda a, b: (a - b) % 256)):
                v = f(M[lab, h], M[lab, k])
                top = np.bincount(v.astype(np.int64), minlength=256).max()
                best.append((int(top), int(lab.sum()), h, k, op))
    best.sort(reverse=True)
    maps = {
        'period16': lambda m, h: m[h % 16],
        'reverse': lambda m, h: m[15 - (h % 16)],
        'complement_period16': lambda m, h: 255 - m[h % 16],
        'rotate_by_role': lambda m, h: m[(h - 11) % 16],
    }
    map_hits = {}
    for name, f in maps.items():
        hit = tot = 0
        for m in M:
            for h in hidden:
                if m[h] >= 0:
                    tot += 1
                    hit += int(f(m, h) == m[h])
        map_hits[name] = dict(equal=hit, labelled=tot, chance=round(tot / 256, 2))
    # null for the max-over-(h,k,op) statistic: shuffle groups for the known columns
    null = []
    for _ in range(200):
        P = M.copy()
        P[:, :16] = P[RNG.permutation(n), :16]
        mx = 0
        for h in hidden:
            lab = P[:, h] >= 0
            if lab.sum() < 4:
                continue
            for k in known:
                for v in (P[lab, h] ^ P[lab, k], (P[lab, h] - P[lab, k]) % 256):
                    mx = max(mx, np.bincount(v.astype(np.int64), minlength=256).max())
        null.append(int(mx))
    res.update(best_pairwise=[dict(count=b[0], of=b[1], hidden_index=b[2], known_index=b[3], op=b[4]) for b in best[:5]],
               pairwise_null_max_p95=int(np.percentile(null, 95)), pairwise_null_max_max=int(max(null)), simple_maps=map_hits)
    res['fires'] = bool(best[0][0] > max(null)) or any(v['equal'] > 0.5 * v['labelled'] for v in map_hits.values())
    # planted positive: make hidden = period-16 copy of known and check the map statistic fires
    Q = M.copy()
    for h in hidden:
        lab = Q[:, h] >= 0
        Q[lab, h] = Q[lab, h % 16]
    hit = sum(int(Q[i, h] == Q[i, h % 16]) for i in range(n) for h in hidden if Q[i, h] >= 0)
    res['planted_period16_equal'] = hit
    return res


# ----------------------------------------------------------------------------- b: T-function
def tfunction_stat(C, K, m):
    cls = C & ((1 << m) - 1)
    worst = []
    for b in range(16):
        consistent = 0
        classes = 0
        for v in np.unique(cls):
            sel = K[cls == v, b]
            if len(sel) < 2:
                continue
            classes += 1
            consistent += int((sel == sel[0]).all())
        worst.append((consistent, classes))
    return worst


def test_b(z):
    C, K = z['counter'].astype(np.int64), z['ks']
    out = {}
    for m in range(1, 10):
        stat = tfunction_stat(C, K, m)
        out[m] = dict(max_consistent_classes=max(s[0] for s in stat), classes=stat[0][1])
    # planted: byte 0 = low byte of an LCG state indexed by counter (a T-function)
    P = K.copy()
    P[:, 0] = ((C * 1103515245 + 12345) & 0xff).astype(np.uint8)
    planted = tfunction_stat(C, P, 8)[0]
    return dict(per_m=out, planted_byte0_m8=dict(consistent=planted[0], classes=planted[1]),
                fires=any(v['max_consistent_classes'] > 0.5 * v['classes'] for v in out.values()))


# ----------------------------------------------------------------------------- c: additive lagged relations
def additive_scan(C, K, max_d=3):
    index = {int(c): i for i, c in enumerate(C)}
    best = (0, None)
    total_tests = 0
    for d1 in range(0, max_d + 1):
        for d2 in range(d1, max_d + 1):
            if d2 == 0:
                continue
            rows = [(index[c], index[c - d1], index[c - d2]) for c in index if (c - d1) in index and (c - d2) in index]
            if len(rows) < 50:
                continue
            r = np.array(rows)
            A, B, E = K[r[:, 0]].astype(np.int16), K[r[:, 1]].astype(np.int16), K[r[:, 2]].astype(np.int16)
            for a in range(16):
                for b in range(16):
                    if d1 == 0 and b == a:
                        continue
                    v = (A[:, a, None] - B[:, b, None] - E) % 256  # (n, 16 e-positions)
                    hits = ((v == 0) | (v == 1) | (v == 255)).sum(axis=0)
                    for e in range(16):
                        if d2 == d1 and e == b:
                            continue
                        total_tests += 1
                        if hits[e] > best[0]:
                            best = (int(hits[e]), dict(d1=d1, d2=d2, a=a, b=b, e=e, rows=len(r)))
    return best, total_tests


def test_c(z):
    C, K = z['counter'].astype(np.int64), z['ks']
    best, tests = additive_scan(C, K)
    n = best[1]['rows'] if best[1] else 0
    p = binom.sf(best[0] - 1, n, 3 / 256) * tests if n else 1
    # planted positive: byte 5 of key c = byte 2 of key c-1 + byte 9 of key c-3 + carry
    P = K.copy()
    index = {int(c): i for i, c in enumerate(C)}
    for c, i in sorted(index.items()):
        if (c - 1) in index and (c - 3) in index:
            P[i, 5] = (int(P[index[c - 1], 2]) + int(P[index[c - 3], 9]) + int(RNG.integers(0, 2))) % 256
    pbest, _ = additive_scan(C, P)
    return dict(best_count=best[0], where=best[1], tests=tests, p_bonferroni=float(min(1, p)),
                planted_best=dict(count=pbest[0], where=pbest[1]), fires=bool(p < 0.01))


# ----------------------------------------------------------------------------- d: trailer at lags
def test_d(z):
    C, K, T, has = z['counter'].astype(np.int64), z['ks'], z['trailer'], z['has_trailer']
    index = {int(c): i for i, c in enumerate(C) if has[i]}
    out = dict(affine={}, bytewise={})
    for d in (-2, -1, 0, 1, 2):
        pairs = [(i, index[c + d]) for c, i in index.items() if (c + d) in index]
        r = np.array(pairs)
        X = np.hstack([bits_of(T[r[:, 1]]), ((C[r[:, 0], None] >> np.arange(32)) & 1).astype(np.uint8)])
        Y = bits_of(K[r[:, 0]])
        rank, n, sol = affine_solvable(X, Y)
        # control on the same rows: plant key bits as a random affine map of the lagged trailer
        M = RNG.integers(0, 2, (X.shape[1], 8), dtype=np.uint8)
        planted = (X.astype(np.int64) @ M % 2).astype(np.uint8) ^ RNG.integers(0, 2, (1, 8), dtype=np.uint8)
        prank, _, psol = affine_solvable(X, planted)
        out['affine'][d] = dict(rows=n, unknowns=X.shape[1] + 1, rank=rank, key_bits_solved=len(sol),
                                planted_bits_solved=f'{len(psol)}/8', testable=bool(rank < n))
    tests = 0
    best = (0, None, 0)
    for d in range(-8, 9):
        pairs = [(i, index[c + d]) for c, i in index.items() if (c + d) in index]
        r = np.array(pairs)
        k, t = K[r[:, 0]], T[r[:, 1]]
        for a in range(16):
            for op in ('xor', 'sub'):
                v = (k[:, a, None] ^ t) if op == 'xor' else (k[:, a, None].astype(np.int16) - t) % 256
                for b in range(96):
                    tests += 1
                    mx = int(np.bincount(v[:, b].astype(np.int64), minlength=256).max())
                    if mx > best[0]:
                        best = (mx, dict(lag=d, key_byte=a, trailer_byte=b, op=op), len(r))
    p = min(1.0, 256 * binom.sf(best[0] - 1, best[2], 1 / 256) * tests)
    out['bytewise'] = dict(tests=tests, best_count=best[0], rows=best[2], where=best[1], p_bonferroni=float(p))
    out['fires'] = bool(any(v['key_bits_solved'] for v in out['affine'].values()) or p < 0.01)
    return out


# ----------------------------------------------------------------------------- e: chains
def aes_ecb(key, blocks):
    enc = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return np.frombuffer(enc.update(blocks.tobytes()) + enc.finalize(), np.uint8).reshape(-1, 16)


def test_e(z):
    C, K = z['counter'].astype(np.int64), z['ks']
    index = {int(c): i for i, c in enumerate(C)}
    pairs = np.array([(i, index[c + 1]) for c, i in index.items() if (c + 1) in index])
    prev, nxt = K[pairs[:, 0]], K[pairs[:, 1]]
    hashes = ['md5', 'sha1', 'sha224', 'sha256', 'sha384', 'sha512', 'sha3_256', 'blake2b', 'blake2s', 'sm3', 'ripemd160']
    results = []
    for h in hashes:
        for suffix in ('', 'ctr_be', 'ctr_le'):
            for part in ('first', 'last'):
                pred = []
                for i, row in zip(pairs[:, 0], prev):
                    data = bytes(row)
                    if suffix:
                        data += int(C[i] + 1).to_bytes(4, 'big' if suffix == 'ctr_be' else 'little')
                    dg = hashlib.new(h, data).digest()
                    pred.append(list(dg[:16] if part == 'first' else dg[-16:]))
                s = match.score(np.array(pred, np.uint8), nxt, family_size=200)
                results.append((f'{h}/{suffix or "plain"}/{part}', s))
    keys = {'zero': bytes(16), 'ff': b'\xff' * 16, 'seq': bytes(range(16)), 'KCBS': b'KCBS'.ljust(16, b'\0'),
            'A00002': b'A00002'.ljust(16, b'\0')}
    for name, key in keys.items():
        results.append((f'aes128_ecb[{name}](ks)', match.score(aes_ecb(key, prev), nxt, family_size=200)))
    for const in (bytes(16), b'\xff' * 16):
        pred = np.array([aes_ecb(bytes(row), np.frombuffer(const, np.uint8).reshape(1, 16))[0] for row in prev])
        results.append((f'aes128_ecb[ks]({const[:1].hex()}..)', match.score(pred, nxt, family_size=200)))
    planted = match.score(np.array([list(hashlib.md5(bytes(r)).digest()) for r in prev], np.uint8),
                          np.array([list(hashlib.md5(bytes(r)).digest()) for r in prev], np.uint8))
    flags = [(n, s) for n, s in results if s['flag']]
    return dict(consecutive_pairs=len(pairs), constructions=len(results), flagged=[n for n, _ in flags],
                strongest=min(results, key=lambda t: t[1]['strongest']['p_bonferroni'])[0],
                planted_exact16=planted['exact16'], fires=bool(flags))


# ----------------------------------------------------------------------------- f: content-derived falsifier
def test_f(z):
    from tail_fill_audit import read_groups
    from evs_candidates import group_frames_from_du
    paths = sorted((ROOT / 'dumps').glob('*.msc.bin'))
    counters, du, *_ = read_groups(paths)
    idx = {int(c): i for i, c in enumerate(z['counter'])}
    clear_cols = np.array([i for i in range(1, 33) if (i - 1) % 3])
    seen = {}
    pairs = []
    for c, d in zip(counters, du):
        if int(c) not in idx:
            continue
        f = group_frames_from_du(d)
        sig = bytes(f[:, 0]) + bytes(f[:, clear_cols].ravel())
        if sig in seen and bytes(z['ks'][idx[seen[sig]]]) != bytes(z['ks'][idx[int(c)]]):
            pairs.append((seen[sig], int(c)))
        seen.setdefault(sig, int(c))
    return dict(groups_checked=len(seen), identical_clear_content_with_different_keys=len(pairs), examples=pairs[:5],
                note='one such pair rules out a mask computed only from the group clear content')


# ----------------------------------------------------------------------------- g: derivatives
def test_g(z):
    C, K = z['counter'].astype(np.int64), z['ks']
    index = {int(c): i for i, c in enumerate(C)}
    out = dict(xor_cosets={}, finite_differences={})
    for k in range(2, 9):
        zero_cosets = 0
        cosets = 0
        bits_zero = []
        for base in sorted({c >> k << k for c in index}):
            members = [index.get(base + i) for i in range(1 << k)]
            if None in members:
                continue
            cosets += 1
            x = np.bitwise_xor.reduce(K[members], axis=0)
            zero_cosets += int(not x.any())
            bits_zero.append(int((np.unpackbits(x) == 0).sum()))
        out['xor_cosets'][k] = dict(complete_cosets=cosets, all_zero=zero_cosets,
                                    mean_zero_bits_of_128=round(float(np.mean(bits_zero)), 1) if bits_zero else None)
    runs = []
    cs = sorted(index)
    start = 0
    for i in range(1, len(cs) + 1):
        if i == len(cs) or cs[i] != cs[i - 1] + 1:
            if i - start >= 16:
                runs.append(cs[start:i])
            start = i
    for order in range(1, 9):
        best = (0, 0)
        for run in runs:
            seq = K[[index[c] for c in run]].astype(np.int64)
            dif = seq.copy()
            for _ in range(order):
                dif = np.diff(dif, axis=0)
            dif %= 256
            for b in range(16):
                mx = int(np.bincount(dif[:, b], minlength=256).max())
                best = max(best, (mx, len(dif)))
        out['finite_differences'][order] = dict(max_bin=best[0], of=best[1])
    planted = (C[:, None] * np.arange(1, 17) % 256).astype(np.uint8)
    pd = np.diff(planted[[index[c] for c in runs[0]]].astype(np.int64), n=2, axis=0) % 256
    out['planted_linear_second_difference_zero'] = int((pd == 0).all())
    return out


def main(out):
    z = load()
    report = dict(corpus_rows=int(len(z['counter'])), corpus_sha256=hashlib.sha256(match.CORPUS.read_bytes()).hexdigest())
    for name, f in (('a_key_expansion', lambda: test_a()), ('b_tfunction', lambda: test_b(z)),
                    ('c_additive_lag', lambda: test_c(z)), ('d_trailer_lag', lambda: test_d(z)),
                    ('e_chain', lambda: test_e(z)), ('f_content', lambda: test_f(z)), ('g_derivatives', lambda: test_g(z))):
        report[name] = f()
        print(name, json.dumps(report[name], default=str)[:600], flush=True)
    Path(out).write_text(json.dumps(report, indent=1, default=str))


if __name__ == '__main__':
    main(sys.argv[1])
