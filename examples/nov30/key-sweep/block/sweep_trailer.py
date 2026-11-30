"""Trailer tests: is ks(c) (or ks(c+1), or the counter) hidden as ciphertext in the 96-byte trailer of a nearby group?

    python sweep_trailer.py run|controls [OUT.json]

For every dictionary cipher/key (same configurations and keys as the dict sweeps), decrypt every 16-byte window
(81 offsets; 64-bit ciphers: every 8-byte window, 89 offsets) of every March trailer in ECB, and form the CBC
(zero IV) plaintext blocks D(C_o) XOR C_{o-bs} for every window with o >= bs. Then search all plaintext blocks for
  (a) any 8 consecutive bytes of any March key; a match is 'related' when the key belongs to counter c or c+1 and the
      trailer to group c+d, d in -8..8 (i.e. trailer counter minus key counter in -9..8);
  (b) the 4 counter bytes of c (big- or little-endian) at any byte position, for the 17 counters c = t-d, d in -8..8.
Counts are reported against the expected false-positive rate, and against a counter-derangement baseline.
"""
import sys
import time

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

import common as C
import prims
from sweep_block import CIPHERS, DICT16, DICT8, keys_for


class Searcher:
    def __init__(self, counters, ks, trailer, der):
        self.t = counters
        self.ks = ks
        self.trailer = trailer
        self.der = der
        sub = sliding_window_view(ks, 8, axis=1)                 # (N, 9, 8)
        vals = np.ascontiguousarray(sub).view('<u8')[..., 0]     # (N, 9)
        self.trow = np.repeat(np.arange(len(ks)), 9)
        self.tpos = np.tile(np.arange(9), len(ks))
        v = vals.ravel()
        o = np.argsort(v)
        self.tv, self.trow, self.tpos = v[o], self.trow[o], self.tpos[o]
        self.bitmap = np.zeros(1 << 24, bool)
        self.bitmap[(self.tv & np.uint64(0xFFFFFF)).astype(np.int64)] = True
        self.tot = dict(sub8=0, sub4=0, any8=0, related8=0, related8_der=0, ctr=0, ctr_der=0)
        self.ctr_by_d = np.zeros(17, np.int64)
        self.hits8 = []

    def search(self, B, label, row_idx=None):
        """B: (R, W, bs) plaintext blocks for trailer rows row_idx (default all)."""
        R = B.shape[0]
        rows = np.arange(R) if row_idx is None else row_idx
        t = self.t[rows]
        tder = self.t[self.der][rows]
        # (a) 8-byte substrings
        S = np.ascontiguousarray(sliding_window_view(B, 8, axis=2)).view('<u8')[..., 0]   # (R, W, bs-7)
        self.tot['sub8'] += S.size
        cand = self.bitmap[(S & np.uint64(0xFFFFFF)).astype(np.int64)]
        if cand.any():
            ri, wi, pi = np.nonzero(cand)
            vals = S[ri, wi, pi]
            pos = np.searchsorted(self.tv, vals)
            pos = np.minimum(pos, len(self.tv) - 1)
            ok = self.tv[pos] == vals
            for r, w, p, q in zip(ri[ok], wi[ok], pi[ok], pos[ok]):
                # all key rows with this substring value
                lo = np.searchsorted(self.tv, self.tv[q], 'left')
                hi = np.searchsorted(self.tv, self.tv[q], 'right')
                for qq in range(lo, hi):
                    kc = self.t[self.trow[qq]]
                    self.tot['any8'] += 1
                    rel = -9 <= t[r] - kc <= 8
                    relder = -9 <= tder[r] - kc <= 8
                    self.tot['related8'] += int(rel)
                    self.tot['related8_der'] += int(relder)
                    if len(self.hits8) < 200:
                        self.hits8.append(dict(label=label, trailer_counter=int(t[r]), window=int(w), pos=int(p),
                                               key_counter=int(kc), key_pos=int(self.tpos[qq]), related=bool(rel)))
        # (b) counter bytes at every position, BE and LE
        F = np.ascontiguousarray(sliding_window_view(B, 4, axis=2))            # (R, W, bs-3, 4)
        be = F.view('>u4')[..., 0].astype(np.int64)
        le = F.view('<u4')[..., 0].astype(np.int64)
        self.tot['sub4'] += 2 * be.size
        for arr in (be, le):
            dlt = arr - t[:, None, None]                                       # value - t = -d
            m = np.abs(dlt) <= 8
            if m.any():
                self.tot['ctr'] += int(m.sum())
                np.add.at(self.ctr_by_d, (-dlt[m] + 8).astype(np.int64), 1)
            dd = arr - tder[:, None, None]
            self.tot['ctr_der'] += int((np.abs(dd) <= 8).sum())


def windows(trailer, bs):
    W = sliding_window_view(trailer, bs, axis=1)                                # (R, 96-bs+1, bs)
    return np.ascontiguousarray(W)


def run(searcher, names, trailer, log=print):
    n_ck = 0
    R = len(trailer)
    for name in names:
        cipher = CIPHERS[name]
        bs = cipher.bs
        W = windows(trailer, bs)
        nw = W.shape[1]
        t = time.time()
        keys = keys_for(name)
        for kname, key in keys.items():
            P = np.frombuffer(cipher.ecb(key, W.tobytes(), dec=True), np.uint8).reshape(R, nw, bs)
            cbc = P[:, bs:, :] ^ W[:, :-bs, :]
            searcher.search(P, f'{name}|{kname}|ECB')
            searcher.search(cbc, f'{name}|{kname}|CBC0')
            n_ck += 1
        log(f'{name}: {len(keys)} keys {time.time() - t:.1f}s  totals {searcher.tot}')
    return n_ck


def summary(searcher, n_ck):
    tot = searcher.tot
    exp_ctr = tot['sub4'] * 17 / 2 ** 32
    exp_rel8 = tot['sub8'] * 18 * 9 / 2 ** 64
    exp_any8 = tot['sub8'] * len(searcher.tv) / 2 ** 64
    from scipy.stats import poisson
    return dict(cipher_keys=n_ck, totals=tot, ctr_matches_by_d=dict(zip(range(-8, 9), searcher.ctr_by_d.tolist())),
                expected_ctr_matches=exp_ctr, p_ctr_excess=float(poisson.sf(tot['ctr'] - 1, exp_ctr)) if tot['ctr'] else 1.0,
                expected_related8=exp_rel8, expected_any8=exp_any8, hits8=searcher.hits8)


def planted_trailers(counters, ks, trailer):
    """Synthetic trailers with planted ciphertexts (positive control)."""
    T = trailer.copy()
    cam = CIPHERS['Camellia-128']
    kc = keys_for('Camellia-128')['"KCBS2"/zpad']
    idea = CIPHERS['IDEA']
    ki = keys_for('IDEA')['"Juche"/rep']
    idx = {int(c): i for i, c in enumerate(counters)}
    plan = dict(ecb16=0, cbc16=0, ctr=0, ecb8=0)
    for r in range(0, len(counters), 7):
        t = int(counters[r])
        c = t - 3                                   # d = +3, ks(c) in ECB window 37
        if c in idx:
            T[r, 37:53] = np.frombuffer(cam.ecb(kc, ks[idx[c]].tobytes()), np.uint8)
            plan['ecb16'] += 1
        blk = bytes(12) + (t + 2).to_bytes(4, 'big')  # counter c = t+2 (d = -2) in window 61
        T[r, 61:77] = np.frombuffer(cam.ecb(kc, blk), np.uint8)
        plan['ctr'] += 1
        if t + 1 in idx:                             # IDEA: first half of ks(c+1), c = t (d = 0), window 5
            T[r, 5:13] = np.frombuffer(idea.ecb(ki, ks[idx[t + 1]][:8].tobytes()), np.uint8)
            plan['ecb8'] += 1
        c = t + 1                                    # CBC: block at 80 decrypts to ks(c) XOR C[64:80], d = -1
        if c in idx:
            prev = T[r, 64:80].copy()
            T[r, 80:96] = np.frombuffer(cam.ecb(kc, (ks[idx[c]] ^ prev).tobytes()), np.uint8)
            plan['cbc16'] += 1
    return T, plan


def main(mode, out=None):
    d = C.load()
    counters, ks, trailer = d['counter'], d['ks'], d['trailer']
    der = C.derangement(len(counters))
    t0 = time.time()
    if mode == 'controls':
        T, plan = planted_trailers(counters, ks, trailer)
        s = Searcher(counters, ks, T, der)
        n = run(s, ['Camellia-128', 'IDEA'], T)
        res = summary(s, n)
        res['planted'] = plan
        res['planted_found'] = dict(related8=res['totals']['related8'], ctr_d_minus2=res['ctr_matches_by_d'][-2])
        rel_hits = [h for h in s.hits8 if h['related']]
        res['planted_hit_kinds'] = sorted({(h['label'].split('|')[0], h['label'].split('|')[2], h['window'],
                                            h['trailer_counter'] - h['key_counter']) for h in rel_hits})
        C.dump(res, out or C.OUT / 'controls_trailer.json')
        print(plan, res['totals'], res['ctr_matches_by_d'], res['planted_hit_kinds'][:10])
        return
    s = Searcher(counters, ks, trailer, der)
    n = run(s, DICT16 + DICT8, trailer)
    res = summary(s, n)
    res['seconds'] = time.time() - t0
    C.dump(res, out or C.OUT / 'trailer.json')
    print({k: v for k, v in res.items() if k != 'hits8'})


if __name__ == '__main__':
    main(*sys.argv[1:])
