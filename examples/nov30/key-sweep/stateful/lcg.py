"""Stateful family, part 2: the 48-bit LCG (drand48 family / java.util.Random) running continuously.

    python lcg.py   -> work/key-sweep/stateful/lcg.json

Model. One LCG s' = (0x5DEECE66D s + 0xB) mod 2^48 runs continuously at the transmitter; each 1.2 s group consumes
B bytes (B in {16,32,44,48,64,88,96,128,132,176}) and ks[0..15] sits at some offset inside them. Inside one key the
bytes are then consecutive outputs, so every key can be tested on its own (no counter needed) and the B/offset
choice only matters for the cross-group continuation, which is run for any key whose state is recovered.

Extractions (output = state bits):
  words  le32/be32 of next(32) = s>>16 (Java nextInt / nextBytes, mrand48, jrand48) and of s>>17 (lrand48, nrand48),
         at the 4 byte alignments; Java nextLong = (next(32)<<32) + (int)next(32) as LE/BE bytes at the 2 alignments
         that keep a whole 32-bit word inside the key. One exact 32-bit word fixes the top 32 (31) state bits; the
         low 16 (17) bits are brute forced and the remaining 12 key bytes are checked.
  bytes  one byte per LCG step at strides 1, 2, 3 (stride 2 = (int)(nextDouble()*256), drand48()*256 two-step doubles
         are not stride 2 for drand48, which uses one step per double):
         low8 of s>>16 (bits 16..23, nextInt() & 0xff), low8 of s>>17 (bits 17..24, lrand48() % 256): brute force of
         the 16 (17) low bits below the first byte, exact;
         byte1/byte2 of s>>16 (bits 24..31, 32..39), byte1/byte2 of s>>17 (bits 25..32, 33..40) and top8 (bits 40..47:
         Java nextInt(256), (int)(drand48()*256), next(32)>>24, lrand48()>>23): the state modulo 2^(w+8) is a
         truncated-LCG problem, solved by Babai rounding on an LLL-reduced lattice (exact rationals), then verified
         on all 16 bytes.
A recovered state that reproduces all 16 bytes is a within-key hit; it is then continued across groups with
B bytes per group for every B and the next March key is predicted (counter-aware). Hit = exact 16-byte reproduction
on >= 2 March groups.
"""
import json
import sys
from fractions import Fraction

import numpy as np

from common import OUT, derangement, dump, march_rows, match

A = 0x5DEECE66D
C = 0xB
M48 = 1 << 48
MASK48 = M48 - 1
AINV = pow(A, -1, M48)
B_LIST = [16, 32, 44, 48, 64, 88, 96, 128, 132, 176]


def step(x):
    return (A * x + C) & MASK48


def back(x):
    return (AINV * (x - C)) & MASK48


def srand48_state(s):
    return ((s & 0xffffffff) << 16) | 0x330E


def java_scramble(seed):
    return (seed ^ A) & MASK48


def jump_params(k, mod=M48):
    """(a^k, c_k) with s_{n+k} = a^k s_n + c_k (mod mod), k >= 0."""
    ak, ck = 1, 0
    a, c = A % mod, C % mod
    while k:
        if k & 1:
            ak, ck = (ak * a) % mod, (ck * a + c) % mod
        a, c = (a * a) % mod, (c * a + c) % mod
        k >>= 1
    return ak, ck


# ------------------------------------------------------------------------------------------- rendering
WORD_EXT = {  # name -> (shift, kind)
    'o32_le': (16, 'le'), 'o32_be': (16, 'be'), 'o31_le': (17, 'le'), 'o31_be': (17, 'be'),
    'jlong_le': (16, 'jle'), 'jlong_be': (16, 'jbe'),
}


def render_words(s1, ext, nsteps):
    """s1: (N,) uint64 states of the first output step. Returns (N, 4*nsteps) uint8 byte stream."""
    shift, kind = WORD_EXT[ext]
    s = s1.copy()
    vals = []
    for _ in range(nsteps):
        vals.append((s >> np.uint64(shift)) & np.uint64(0xffffffff))
        s = (s * np.uint64(A) + np.uint64(C)) & np.uint64(MASK48)
    V = np.stack(vals, 1)
    if kind in ('le', 'be'):
        by = V.astype('<u4').view(np.uint8).reshape(len(s1), -1, 4)
        if kind == 'be':
            by = by[:, :, ::-1]
        return by.reshape(len(s1), -1)
    # Java nextLong: (long) a << 32 + (int) b  (b sign-extended)
    a = V[:, 0::2].astype(np.int64)
    b = V[:, 1::2].astype(np.int64)
    b = np.where(b >= 1 << 31, b - (1 << 32), b)
    a = np.where(a >= 1 << 31, a - (1 << 32), a)
    L = ((a << 32) + b).astype(np.uint64)
    by = L.astype('<u8').view(np.uint8).reshape(len(s1), -1, 8)
    if kind == 'jbe':
        by = by[:, :, ::-1]
    return by.reshape(len(s1), -1)


def word_classes():
    """(ext, offset class r, index j of an exact 32-bit output word fully inside the key, its key byte position)."""
    out = []
    for ext in ('o32_le', 'o32_be', 'o31_le', 'o31_be'):
        for r in range(4):  # key starts r bytes into word 0
            j = 0 if r == 0 else 1
            out.append((ext, r, j, 4 * j - r))
    for ext in ('jlong_le', 'jlong_be'):
        # key starts r bytes into long 0; the low 32 bits of a long are exactly next(32) of its second step
        for r in (0, 4):
            if ext == 'jlong_le':
                # LE long: bytes 0..3 = low word (step 2k+1), 4..7 = high word (+carry)
                j, pos = (1, 0) if r == 0 else (3, 4)
            else:
                # BE long: bytes 0..3 = high word (+carry), 4..7 = low word (step 2k+1)
                j, pos = (1, 4) if r == 0 else (1, 0)
            out.append((ext, r, j, pos))
    return out


def word_from_key(key, pos, ext):
    b = key[pos:pos + 4]
    if ext in ('o32_le', 'o31_le', 'jlong_le'):
        return int.from_bytes(bytes(b), 'little')
    return int.from_bytes(bytes(b), 'big')


def recover_words(K, ext, r, j, pos):
    """For every key: brute force the hidden low bits of step j's state; return dict row -> state of step 0."""
    shift = WORD_EXT[ext][0]
    nlow = shift
    u = np.arange(1 << nlow, dtype=np.uint64)
    hits, best = {}, {}
    # back-step j times: s0 = AINV^j (s_j - c_j)
    aj, cj = jump_params(j)
    ajinv = pow(aj, -1, M48)
    nsteps = 6
    for row, key in enumerate(K):
        w = word_from_key(key, pos, ext)
        if shift == 17 and w >> 31:
            w &= 0x7fffffff  # a 31-bit output cannot have its top bit set: no hit possible, keep a best guess
        sj = (np.uint64(w) << np.uint64(shift)) | u
        s0 = ((sj - np.uint64(cj)) * np.uint64(ajinv)) & np.uint64(MASK48)
        best[row] = int(s0[0])
        # cheap filter: the next exact word (step j+1 for plain words, step j+2 for longs), always inside the key
        nxt = 1 if ext.startswith('o') else 2
        assert pos + 4 * nxt + 4 <= 16
        ak, ck = jump_params(nxt)
        sn = (sj * np.uint64(ak) + np.uint64(ck)) & np.uint64(MASK48)
        w2 = word_from_key(key, pos + 4 * nxt, ext)
        keep = ((sn >> np.uint64(shift)) & np.uint64(0xffffffff)) == np.uint64(w2)
        cand = s0[keep]
        if not len(cand):
            continue
        st = render_words(cand, ext, nsteps)
        nm = (st[:, r:r + 16] == key[None, :]).sum(1)
        best[row] = int(cand[int(np.argmax(nm))])
        if nm.max() == 16:
            hits[row] = best[row]
    return hits, best


# ------------------------------------------------------------------------------------------- byte windows
BYTE_WINDOWS = {'o32_low8': 16, 'o31_low8': 17, 'o32_byte1': 24, 'o31_byte1': 25, 'o32_byte2': 32, 'o31_byte2': 33,
                'top8': 40}


def render_bytes(s0, w, stride, n=16, mod_bits=48):
    """s0: python int state (mod 2^mod_bits) of the first byte's step -> n bytes of bits [w, w+8)."""
    mod = 1 << mod_bits
    ak, ck = jump_params(stride, mod)
    out = []
    s = s0
    for _ in range(n):
        out.append((s >> w) & 0xff)
        s = (ak * s + ck) % mod
    return out


def brute_bytes(K, w, stride):
    """Exact search for windows with w <= 17: the first byte fixes bits [w, w+8); brute force the w low bits."""
    mod_bits = w + 8
    mod = np.uint64((1 << mod_bits) - 1)
    ak, ck = jump_params(stride, 1 << mod_bits)
    u = np.arange(1 << w, dtype=np.uint64)
    hits, best = {}, {}
    for row, key in enumerate(K):
        s = (np.uint64(int(key[0])) << np.uint64(w)) | u
        alive = np.arange(len(u))
        cur = s
        best[row] = int(s[0])
        for i in range(1, 16):
            cur = (cur * np.uint64(ak) + np.uint64(ck)) & mod
            m = ((cur >> np.uint64(w)) & np.uint64(0xff)) == np.uint64(int(key[i]))
            if not m.any():
                break
            alive, cur = alive[m], cur[m]
            best[row] = int(s[alive[0]])
        else:
            hits[row] = best[row]
    return hits, best


def lll(Bm, delta=Fraction(99, 100)):
    """LLL with exact rational Gram-Schmidt coefficients updated in place (Cohen, Alg. 2.6.3 in rational form)."""
    b = [list(map(int, r)) for r in Bm]
    n = len(b)

    def dot(x, y):
        return sum(p * q for p, q in zip(x, y))

    bs, mu, Bn = [], [[Fraction(0)] * n for _ in range(n)], [Fraction(0)] * n
    for i in range(n):
        v = [Fraction(x) for x in b[i]]
        for j in range(i):
            mu[i][j] = dot(b[i], bs[j]) / Bn[j]
            v = [p - mu[i][j] * q for p, q in zip(v, bs[j])]
        bs.append(v)
        Bn[i] = dot(v, v)

    def red(k, l):
        q = round(mu[k][l])
        if q:
            b[k] = [p - q * r for p, r in zip(b[k], b[l])]
            for j in range(l):
                mu[k][j] -= q * mu[l][j]
            mu[k][l] -= q

    k = 1
    while k < n:
        red(k, k - 1)
        if Bn[k] < (delta - mu[k][k - 1] ** 2) * Bn[k - 1]:
            m = mu[k][k - 1]
            Bk = Bn[k] + m * m * Bn[k - 1]
            mu[k][k - 1] = m * Bn[k - 1] / Bk
            Bn[k] = Bn[k - 1] * Bn[k] / Bk
            Bn[k - 1] = Bk
            b[k], b[k - 1] = b[k - 1], b[k]
            for j in range(k - 1):
                mu[k - 1][j], mu[k][j] = mu[k][j], mu[k - 1][j]
            for i in range(k + 1, n):
                t = mu[i][k]
                mu[i][k] = mu[i][k - 1] - m * t
                mu[i][k - 1] = t + mu[k][k - 1] * mu[i][k]
            k = max(1, k - 1)
        else:
            for l in range(k - 2, -1, -1):
                red(k, l)
            k += 1
    # final Gram-Schmidt vectors of the reduced basis (exact)
    bs = []
    for i in range(n):
        v = [Fraction(x) for x in b[i]]
        for j in range(i):
            v = [p - (dot(b[i], bs[j]) / dot(bs[j], bs[j])) * q for p, q in zip(v, bs[j])]
        bs.append(v)
    return b, bs


class TruncLattice:
    """Recover s mod 2^(w+8) from the bytes h_i = bits [w, w+8) of n states spaced `stride` LCG steps apart."""

    def __init__(self, w, stride, n=16):
        self.w, self.stride, self.n = w, stride, n
        self.mb = w + 8
        self.mod = 1 << self.mb
        self.coef = [jump_params(stride * i, self.mod) for i in range(n)]
        basis = [[self.coef[i][0] for i in range(n)]]
        for i in range(1, n):
            row = [0] * n
            row[i] = self.mod
            basis.append(row)
        self.B, Bs = lll(basis)
        self.Bs = Bs
        self.Bs_norm = [sum(x * x for x in v) for v in Bs]

    def solve(self, h):
        w, mod = self.w, self.mod
        d = [0] * self.n
        for i in range(1, self.n):
            ai, ci = self.coef[i]
            d[i] = (ai * (h[0] << w) + ci - (h[i] << w)) % mod
        half = 1 << (w - 1)
        t = [Fraction(half - d[i]) for i in range(self.n)]
        v = [0] * self.n
        for i in range(self.n - 1, -1, -1):
            c = round(sum(a * b for a, b in zip(t, self.Bs[i])) / self.Bs_norm[i])
            if c:
                t = [a - c * b for a, b in zip(t, self.B[i])]
                v = [a + c * b for a, b in zip(v, self.B[i])]
        l0 = v[0] % mod  # d[0] = 0
        return ((h[0] << w) + l0) % mod


def lattice_bytes(K, w, stride, lat):
    hits, best = {}, {}
    for row, key in enumerate(K):
        h = [int(x) for x in key]
        s0 = lat.solve(h)
        best[row] = s0
        if render_bytes(s0, w, stride, 16, w + 8) == h:
            hits[row] = s0
    return hits, best


# ------------------------------------------------------------------------------------------- the family
def class_names():
    return [f'{e}/r{r}' for e, r, _, _ in word_classes()] + [f'{n}/s{s}' for n in BYTE_WINDOWS for s in (1, 2, 3)]


def is_word(name):
    return name.split('/')[0] in WORD_EXT


def recover(K, name, lattices):
    if is_word(name):
        ext, rr = name.split('/r')
        cl = [c for c in word_classes() if c[0] == ext and c[1] == int(rr)][0]
        return recover_words(K, *cl)
    nm, sd = name.split('/s')
    w, sd = BYTE_WINDOWS[nm], int(sd)
    return brute_bytes(K, w, sd) if w <= 17 else lattice_bytes(K, w, sd, lattices[(w, sd)])


def tuples_for(name, nkeys):
    """(candidate states examined) per class: 2^16 / 2^17 per key for the word and low-byte brute forces, one lattice
    solution per key otherwise."""
    if is_word(name):
        return nkeys * (1 << WORD_EXT[name.split('/')[0]][0])
    w = BYTE_WINDOWS[name.split('/')[0]]
    return nkeys * (1 << w) if w <= 17 else nkeys


def units_per_group(name, B):
    if is_word(name):
        return [B // 4] if B % 4 == 0 else []
    sd = int(name.split('/s')[1])
    return sorted({B, B * sd})


def advance(s, steps, mod):
    if steps >= 0:
        ak, ck = jump_params(steps, mod)
        return (ak * s + ck) % mod
    a1, c1 = jump_params(-steps, mod)
    return ((s - c1) * pow(a1, -1, mod)) % mod


def render_key(name, s):
    if is_word(name):
        ext, rr = name.split('/r')
        return render_words(np.array([s % M48], np.uint64), ext, 6)[0, int(rr):int(rr) + 16]
    nm, sd = name.split('/s')
    w = BYTE_WINDOWS[nm]
    return np.array(render_bytes(s, w, int(sd), 16, w + 8), np.uint8)


def state_mod(name):
    return M48 if is_word(name) else 1 << (BYTE_WINDOWS[name.split('/')[0]] + 8)


def cross_group(best, counters, K, name, upg):
    """Predict key r from the best state of key r-1 (previous March row) advanced by (c_r - c_{r-1}) * upg steps."""
    mod = state_mod(name)
    pred = np.zeros((len(K) - 1, 16), np.uint8)
    for r in range(1, len(K)):
        s = advance(best[r - 1], int(counters[r] - counters[r - 1]) * upg, mod)
        pred[r - 1] = render_key(name, s)
    return pred


def plant_keys(counters, rng, name, B):
    """Keys of a continuous LCG with B bytes per group at the given (sorted) counters (positive control)."""
    s_start = int(rng.integers(0, M48))
    c0 = int(counters.min()) - 5
    upg = units_per_group(name, B)[0]
    keys = []
    for c in counters:
        s = advance(s_start, (int(c) - c0) * upg + 1, M48)  # key one step into its group
        keys.append(render_key(name, s % state_mod(name)) if not is_word(name) else render_key(name, s))
    return np.array(keys, np.uint8), upg


def run_family(counters, K, lattices, log=False):
    """Within-key recovery and cross-group prediction for every class and every B. Returns per-class results."""
    found, preds = {}, {}
    for name in class_names():
        hits, best = recover(K, name, lattices)
        found[name] = (hits, best)
        for upg in sorted({u for B in B_LIST for u in units_per_group(name, B)}):
            preds[(name, upg)] = cross_group(best, counters, K, name, upg)
        if log:
            print(name, 'within-key hits', len(hits), flush=True)
    fam = len(preds)
    scores = {f'{n}|upg{u}': match.score(p, K[1:], fam) for (n, u), p in preds.items()}
    return found, scores, fam


def main():
    rng = np.random.default_rng(202611302)
    counters, K, idx = march_rows()
    print('building lattices', flush=True)
    lattices = {}
    for nm, w in BYTE_WINDOWS.items():
        if w > 17:
            for stride in (1, 2, 3):
                lattices[(w, stride)] = TruncLattice(w, stride)
    classes = class_names()
    # ---- positive control: every class, keys planted by a continuous LCG at 40 real (sorted) March counters
    print('positive control', flush=True)
    sub = np.sort(rng.choice(len(counters), 40, replace=False))
    pc = {}
    for name in classes:
        B = int(rng.choice([b for b in B_LIST if b % 4 == 0]))
        P, upg = plant_keys(counters[sub], rng, name, B)
        hits, best = recover(P, name, lattices)
        pr = cross_group(best, counters[sub], P, name, upg)
        sc = match.score(pr, P[1:], 1)
        perm = derangement(len(sub), rng)
        prd = cross_group(best, counters[sub][perm], P, name, upg)
        scd = match.score(prd, P[1:], 1)
        pc[name] = dict(B=B, units_per_group=upg, planted=len(sub), within_key_recovered=len(hits),
                        cross_group_exact16=sc['exact16'], cross_group_flag=sc['flag'],
                        deranged_cross_group_exact16=scd['exact16'], deranged_flag=scd['flag'])
        print(name, pc[name], flush=True)
    pc_ok = all(v['within_key_recovered'] >= 2 and v['cross_group_exact16'] >= 2 for v in pc.values())
    # ---- real March keys
    print('real March keys', flush=True)
    found, scores, fam = run_family(counters, K, lattices, log=True)
    hits_total = {k: len(v[0]) for k, v in found.items()}
    tuples = sum(tuples_for(n, len(K)) for n in classes)
    # ---- counter-derangement negative: real keys, deranged counters (cross-group predictions)
    perm = derangement(len(counters), rng)
    neg = {}
    for name in classes:
        best = found[name][1]
        for upg in sorted({u for B in B_LIST for u in units_per_group(name, B)}):
            neg[f'{name}|upg{upg}'] = match.score(cross_group(best, counters[perm], K, name, upg), K[1:], fam)
    flagged = sorted(k for k, v in scores.items() if v['flag'])
    neg_flagged = sorted(k for k, v in neg.items() if v['flag'])
    neg_detail = {k: neg[k] for k in neg_flagged}
    neg_strongest = min(neg.items(), key=lambda kv: kv[1]['strongest']['p_bonferroni'])
    strongest = min(scores.items(), key=lambda kv: kv[1]['strongest']['p_bonferroni'])
    flag = any(v >= 2 for v in hits_total.values()) or bool(flagged)
    res = dict(model='48-bit LCG a=0x5DEECE66D c=0xB mod 2^48 (drand48 family, java.util.Random), continuous, B bytes per group',
               B_list=B_LIST, march_keys=len(K), classes=classes, n_classes=len(classes),
               candidate_states_examined=tuples, cross_group_hypotheses=fam,
               positive_control=pc, positive_control_passed=pc_ok, within_key_hits=hits_total,
               cross_group_flagged=flagged, cross_group_strongest=dict(hypothesis=strongest[0], **strongest[1]),
               negative_deranged_flagged=neg_flagged, negative_deranged_detail=neg_detail,
               negative_deranged_strongest=dict(hypothesis=neg_strongest[0], **neg_strongest[1]), negative_passed=not neg_flagged,
               flag=flag)
    dump('lcg.json', res)
    print(json.dumps(dict(flag=flag, tuples=tuples, fam=fam, pc_ok=pc_ok, neg_ok=not neg_flagged,
                          hits={k: v for k, v in hits_total.items() if v}, strongest=strongest), indent=1, default=str))


def negatives(n):
    """Calibration of the counter-derangement negative: n further independent derangements over every cross-group
    hypothesis (real keys, deranged counters). Reports the flags per derangement."""
    counters, K, _ = march_rows()
    lattices = {(w, s): TruncLattice(w, s) for nm, w in BYTE_WINDOWS.items() if w > 17 for s in (1, 2, 3)}
    bests = {name: recover(K, name, lattices)[1] for name in class_names()}
    hyps = [(name, upg) for name in class_names() for upg in sorted({u for B in B_LIST for u in units_per_group(name, B)})]
    fam = len(hyps)
    out = []
    for seed in range(1, n + 1):
        perm = derangement(len(counters), np.random.default_rng(seed))
        flags, best_p = [], (None, 1.0)
        for name, upg in hyps:
            sc = match.score(cross_group(bests[name], counters[perm], K, name, upg), K[1:], fam)
            if sc['flag']:
                flags.append(dict(hypothesis=f'{name}|upg{upg}', strongest=sc['strongest']))
            if sc['strongest']['p_bonferroni'] < best_p[1]:
                best_p = (f'{name}|upg{upg}', sc['strongest']['p_bonferroni'])
        out.append(dict(seed=seed, flags=flags, strongest=best_p))
        print(seed, len(flags), best_p, flush=True)
    dump('lcg_negatives.json', dict(derangements=n, hypotheses=fam, per_derangement=out,
                                    derangements_with_flag=sum(1 for o in out if o['flags'])))


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'negatives':
        negatives(int(sys.argv[2]))
    else:
        main()
