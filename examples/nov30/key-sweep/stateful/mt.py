"""Stateful family, part 1: one MT19937 / MT19937-64 running continuously, B keystream bytes per 1.2 s group.

    python mt.py direct          exact twist-recurrence check on the layouts where it is observable
    python mt.py solve [--only K] symbolic GF(2) state solve (mtsolve.c) for every layout, real keys
    python mt.py controls        planted MT streams (positive) and deranged counters (negative) through the same path
    python mt.py summary         -> work/key-sweep/stateful/mt.json

Layout. Group with counter c consumes B bytes (B in {16,32,44,48,64,88,96,128,132,176}); ks[0..15] are the bytes at
in-group offset o. Stream byte position of key byte i: P = B (c - c_first) + o + i. Shifting o by a whole output word
only relabels the stream, so every word-aligned offset 0..B-16 is the same hypothesis (class r = 0); classes r = 1..3
(MT19937) / r = 1..7 (MT19937-64) are the byte-unaligned offsets. Extractions:
  MT19937     le32 / be32 byte stream (randbytes, numpy bytes, nextBytes-style), low8 / top8 (one output per byte:
              genrand & 0xff, getrandbits(8)), top8s2 (two outputs per byte: int(random()*256))
  MT19937-64  le64 / be64 byte stream, low8_64 / top8_64 (one output per byte: & 0xff, uniform_int_distribution)
The untempered words obey x[k+N] = x[k+M] ^ twist(x[k], x[k+1]) (N, M = 624, 397 or 312, 156). The direct check
needs x[k+1], x[k+M], x[k+N] (and x[k] for the full 32/64 bits) inside observed keys; the GF(2) solve uses every
observed bit and covers every layout.
"""
import json
import os
import subprocess
import sys
import time

import numpy as np
from scipy.stats import binom

from common import OUT, derangement, dump, march_rows, match

MTSOLVE = OUT / 'mtsolve'
D = OUT / 'mt'
B_LIST = [16, 32, 44, 48, 64, 88, 96, 128, 132, 176]
P32 = dict(N=624, M=397, WB=32, A=0x9908b0df, UM=0x80000000, LM=0x7fffffff)
P64 = dict(N=312, M=156, WB=64, A=0xB5026F5AA96619E9, UM=0xFFFFFFFF80000000, LM=0x7FFFFFFF)
DEP = 512   # at least this many dependent rows are checked
SAT = 4096  # and the solve continues until no new pivot for SAT rows (full rank: held-out groups are then predicted)


def layouts():
    out = []
    for B in B_LIST:
        for ext in ('le32', 'be32'):
            for r in range(4):
                out.append(('mt32', ext, B, r))
        for ext in ('low8', 'top8', 'top8s2'):
            out.append(('mt32', ext, B, 0))
        for ext in ('le64', 'be64'):
            for r in range(8):
                out.append(('mt64', ext, B, r))
        for ext in ('low8_64', 'top8_64'):
            out.append(('mt64', ext, B, 0))
    # priority: aligned byte streams and per-output bytes first, unaligned offsets last
    return sorted(out, key=lambda l: (l[3] != 0, l[3] not in (0, 4), l[0], l[1], l[2], l[3]))


def lname(l):
    return f'{l[0]}_{l[1]}_B{l[2]}_r{l[3]}'


def offsets_covered(l):
    """Number of in-group byte offsets o in 0..B-16 that layout class l stands for."""
    g, ext, B, r = l
    if ext in ('low8', 'top8', 'top8s2', 'low8_64', 'top8_64'):
        return B - 16 + 1
    wb = 4 if g == 'mt32' else 8
    return len([o for o in range(B - 16 + 1) if o % wb == r])


# ----------------------------------------------------------------------------------------------- bit mapping
def bit_map(l, counters):
    """For every key (sorted counters) and key bit (byte i, bit j LSB-first): (output word n, bit b)."""
    g, ext, B, r = l
    WB = 32 if g == 'mt32' else 64
    wb = WB // 8
    dc = (counters - counters[0]).astype(np.int64)
    i = np.arange(16)
    j = np.arange(8)
    if ext in ('le32', 'be32', 'le64', 'be64'):
        P = B * dc[:, None] + r + i[None, :]  # (K, 16)
        n = P // wb
        q = P % wb
        byte_in_word = q if ext.startswith('le') else wb - 1 - q
        nb = np.repeat(n[:, :, None], 8, 2)
        bb = 8 * byte_in_word[:, :, None] + j[None, None, :]
    else:
        per = 2 if ext == 'top8s2' else 1
        n = per * (B * dc[:, None] + i[None, :])
        nb = np.repeat(n[:, :, None], 8, 2)
        lo = 0 if ext.startswith('low8') else WB - 8
        bb = np.broadcast_to(lo + j[None, None, :], nb.shape)
    return nb.reshape(len(counters), 128), np.ascontiguousarray(bb).reshape(len(counters), 128)


def key_bits(K):
    return ((K[:, :, None] >> np.arange(8)[None, None, :]) & 1).reshape(len(K), 128).astype(np.int32)


# ----------------------------------------------------------------------------------------------- numeric MT
def temper32(y):
    y = y ^ (y >> 11)
    y = y ^ ((y << 7) & 0x9d2c5680)
    y = y ^ ((y << 15) & 0xefc60000)
    return (y ^ (y >> 18)) & 0xffffffff


def temper64(y):
    y = y ^ ((y >> np.uint64(29)) & np.uint64(0x5555555555555555))
    y = y ^ ((y << np.uint64(17)) & np.uint64(0x71D67FFFEDA60000))
    y = y ^ ((y << np.uint64(37)) & np.uint64(0xFFF7EEE000000000))
    return y ^ (y >> np.uint64(43))


def untemper32(y):
    y = np.asarray(y, np.uint64)
    y = y ^ (y >> np.uint64(18))
    y = y ^ ((y << np.uint64(15)) & np.uint64(0xefc60000))
    t = y
    for _ in range(5):
        t = y ^ ((t << np.uint64(7)) & np.uint64(0x9d2c5680))
    y = t & np.uint64(0xffffffff)
    t = y
    for _ in range(3):
        t = y ^ (t >> np.uint64(11))
    return t & np.uint64(0xffffffff)


def untemper64(y):
    y = np.asarray(y, np.uint64)
    y = y ^ (y >> np.uint64(43))
    y = y ^ ((y << np.uint64(37)) & np.uint64(0xFFF7EEE000000000))
    t = y
    for _ in range(4):
        t = y ^ ((t << np.uint64(17)) & np.uint64(0x71D67FFFEDA60000))
    y = t
    t = y
    for _ in range(3):
        t = y ^ ((t >> np.uint64(29)) & np.uint64(0x5555555555555555))
    return t


def mt_stream(g, state, n_out):
    """Untempered x[0..n_out) from the state x[0..N) by the twist recurrence (vectorized in chunks of N-M)."""
    p = P32 if g == 'mt32' else P64
    N, M = p['N'], p['M']
    x = np.zeros(max(n_out, N), np.uint64)
    x[:N] = np.asarray(state, np.uint64)
    k = N
    UM, LM, A = np.uint64(p['UM']), np.uint64(p['LM']), np.uint64(p['A'])
    while k < n_out:
        L = min(N - M, n_out - k)
        a = x[k - N:k - N + L]
        a1 = x[k - N + 1:k - N + 1 + L]
        am = x[k - N + M:k - N + M + L]
        y = (a & UM) | (a1 & LM)
        x[k:k + L] = am ^ (y >> np.uint64(1)) ^ np.where((y & np.uint64(1)) == 1, A, np.uint64(0))
        k += L
    return x[:n_out]


def keys_from_stream(l, counters, x):
    g = l[0]
    out = temper32(x) if g == 'mt32' else temper64(x)
    nb, bb = bit_map(l, counters)
    bits = ((out[nb] >> bb.astype(np.uint64)) & np.uint64(1)).astype(np.uint8).reshape(len(counters), 16, 8)
    return (bits << np.arange(8, dtype=np.uint8)[None, None, :]).sum(2).astype(np.uint8)


def n_needed(l, counters):
    nb, _ = bit_map(l, counters)
    return int(nb.max()) + 1


# ----------------------------------------------------------------------------------------------- GF(2) solve
def solve(l, counters, K, tag):
    D.mkdir(parents=True, exist_ok=True)
    nb, bb = bit_map(l, counters)
    kb = key_bits(K)
    order = np.argsort(nb, axis=1, kind='stable')  # within a group sort by word index
    nb = np.take_along_axis(nb, order, 1)
    bb = np.take_along_axis(bb, order, 1)
    kb = np.take_along_axis(kb, order, 1)
    obs = np.stack([nb.ravel(), bb.ravel(), kb.ravel()], 1).astype(np.int32)
    f = D / f'obs_{tag}_{os.getpid()}.bin'
    obs.tofile(f)
    st = D / f'state_{tag}_{os.getpid()}.bin'
    t0 = time.time()
    out = subprocess.run(['nice', '-n', '5', str(MTSOLVE), l[0], str(f), str(DEP), str(st), str(SAT)], capture_output=True, text=True, check=True)
    used, rank, dep, contra, last = map(int, out.stdout.split())
    f.unlink()
    state = np.fromfile(st, np.uint64)
    st.unlink()
    groups_used = last // 128 + 1
    # predict every key from the solved state and score the held-out groups
    x = mt_stream(l[0], state, n_needed(l, counters))
    pred = keys_from_stream(l, counters, x)
    held = np.arange(groups_used, len(K))
    p_agree = float(binom.sf(dep - contra - 1, dep, 0.5)) if dep else 1.0
    return dict(layout=lname(l), rows_used=used, rank=rank, dependent=dep, contradictions=contra, groups_used=groups_used,
                p_agree_raw=p_agree, held_out=len(held), pred=pred, held=held, seconds=round(time.time() - t0, 1))


def score_solution(res, K, family):
    held = res.pop('held')
    pred = res.pop('pred')
    if len(held):
        sc = match.score(pred[held], K[held], family)
    else:
        sc = None
    res['score'] = sc
    res['p_agree_bonferroni'] = min(1.0, res['p_agree_raw'] * family)
    res['flag'] = bool((res['dependent'] >= 16 and res['contradictions'] == 0) or res['p_agree_bonferroni'] < 0.01
                       or (sc and sc['flag']))
    res['hit'] = bool(sc and sc['exact16'] >= 2)
    return res


def cmd_solve(only=None):
    counters, K, _ = march_rows()
    L = layouts()
    fam = len(L)
    for l in L:
        if only and only not in lname(l):
            continue
        js = D / f'real_{lname(l)}.json'
        if js.exists():
            continue
        res = score_solution(solve(l, counters, K, 'real_' + lname(l)), K, fam)
        js.write_text(json.dumps(res))
        print(lname(l), {k: res[k] for k in ('rank', 'dependent', 'contradictions', 'groups_used', 'seconds', 'flag')},
              'exact16', res['score']['exact16'] if res['score'] else None, flush=True)
        if res['hit']:
            print('HIT', lname(l), flush=True)


def cmd_controls(only=None, reverse=False):
    counters, K, _ = march_rows()
    rng = np.random.default_rng(20261130_3 + (7 if reverse else 0))
    L = layouts()[::-1] if reverse else layouts()
    fam = len(L)
    for l in L:
        if only and only not in lname(l):
            continue
        # positive: a random MT state run continuously; keys at the real March counters through the same path
        js = D / f'planted_{lname(l)}.json'
        if not js.exists():
            p = P32 if l[0] == 'mt32' else P64
            state = rng.integers(0, 2**63, p['N'], dtype=np.uint64) * np.uint64(2) + rng.integers(0, 2, p['N'], dtype=np.uint64)
            if p['WB'] == 32:
                state &= np.uint64(0xffffffff)
            lead = int(rng.integers(0, 5000))  # the stream started well before the first group
            x = mt_stream(l[0], state, lead + n_needed(l, counters))[lead:]
            P = keys_from_stream(l, counters, x)
            res = score_solution(solve(l, counters, P, 'planted_' + lname(l)), P, fam)
            js.write_text(json.dumps(res))
            print('planted', lname(l), res['dependent'], res['contradictions'], 'exact16', res['score']['exact16'] if res['score'] else None,
                  'of', res['held_out'], flush=True)
        # negative: real keys with deranged counters
        js = D / f'deranged_{lname(l)}.json'
        if not js.exists():
            perm = derangement(len(counters), rng)
            c2 = counters[perm]
            o = np.argsort(c2)
            res = score_solution(solve(l, c2[o], K[o], 'deranged_' + lname(l)), K[o], fam)
            js.write_text(json.dumps(res))
            print('deranged', lname(l), res['dependent'], res['contradictions'], 'flag', res['flag'], flush=True)


# ----------------------------------------------------------------------------------------------- direct recurrence
def cmd_direct():
    counters, K, _ = march_rows()
    rng = np.random.default_rng(5)
    out = []
    for g, ext, wb, p in (('mt32', 'le32', 4, P32), ('mt32', 'be32', 4, P32), ('mt64', 'le64', 8, P64), ('mt64', 'be64', 8, P64)):
        for B in B_LIST:
            if B % wb:
                continue
            l = (g, ext, B, 0)
            res = {}
            for kind in ('real', 'planted', 'deranged'):
                if kind == 'real':
                    c, KK = counters, K
                elif kind == 'planted':
                    state = rng.integers(0, 2**63, p['N'], dtype=np.uint64)
                    if wb == 4:
                        state &= np.uint64(0xffffffff)
                    x = mt_stream(g, state, 777 + n_needed(l, counters))[777:]
                    c, KK = counters, keys_from_stream(l, counters, x)
                else:
                    perm = derangement(len(counters), rng)
                    c, KK = counters[perm], K
                # observed tempered words: index n = (B/wb) (c - c0) + t
                W = B // wb
                words = {}
                dt = '<u4' if wb == 4 else '<u8'
                for cc, kk in zip(c, KK):
                    v = np.frombuffer(bytes(kk), dtype=dt if ext.startswith('le') else dt.replace('<', '>'))
                    for t in range(16 // wb):
                        words[int(W * (cc - counters.min()) + t)] = int(v[t])
                idx = np.array(sorted(words), np.int64)
                vals = np.array([words[i] for i in idx], np.uint64)
                ut = untemper32(vals) if wb == 4 else untemper64(vals)
                X = dict(zip(idx.tolist(), ut.tolist()))
                N, M, A = p['N'], p['M'], p['A']
                full = part = okf = okp = 0
                for k1 in idx.tolist():
                    k = k1 - 1
                    if (k + M) in X and (k + N) in X:
                        lhs = X[k + N] ^ X[k + M]
                        y1 = X[k1]
                        if k in X:
                            y = (X[k] & p['UM']) | (y1 & p['LM'])
                            full += 1
                            okf += lhs == ((y >> 1) ^ (A if y & 1 else 0))
                        else:  # bits not depending on x[k]: all but the top bit of (y >> 1)'s upper-mask part
                            mask = ((1 << p['WB']) - 1) & ~(p['UM'] >> 1)  # (y >> 1) bits fed by x[k] are unknown
                            y = y1 & p['LM']
                            pred = (y >> 1) ^ (A if y & 1 else 0)
                            part += 1
                            okp += (lhs & mask) == (pred & mask)
                res[kind] = dict(full_checks=full, full_pass=okf, partial_checks=part, partial_pass=okp)
            observable = res['real']['full_checks'] + res['real']['partial_checks'] > 0
            flag = observable and (res['real']['full_pass'] + res['real']['partial_pass']) >= 2
            out.append(dict(layout=lname(l), observable=observable, flag=flag, **res))
            print(lname(l), res, flush=True)
    dump('mt_direct.json', out)


def cmd_summary():
    L = layouts()
    rows = {}
    for kind in ('real', 'planted', 'deranged'):
        rows[kind] = {lname(l): json.loads((D / f'{kind}_{lname(l)}.json').read_text()) for l in L
                      if (D / f'{kind}_{lname(l)}.json').exists()}
    real = rows['real']
    done = [l for l in L if lname(l) in real]
    flagged = [k for k, v in real.items() if v['flag']]
    hits = [k for k, v in real.items() if v['hit']]
    pl = rows['planted']
    # planted pass: no contradiction among >= 1000 dependent rows (one MT state reproduces every observed bit of every
    # group used, i.e. all 16 bytes of each), and where groups remain after rank saturation, >= 2 held-out keys
    # predicted exactly
    planted_ok = {k: bool(v['contradictions'] == 0 and v['dependent'] >= 1000
                          and (v['held_out'] == 0 or (v['score'] and v['score']['exact16'] >= 2))) for k, v in pl.items()}
    planted_detail = {k: dict(dependent=v['dependent'], contradictions=v['contradictions'], groups_used=v['groups_used'],
                              held_out=v['held_out'], held_out_exact16=v['score']['exact16'] if v['score'] else None)
                      for k, v in pl.items()}
    neg_flag = [k for k, v in rows['deranged'].items() if v['flag']]
    strongest = min(real.values(), key=lambda v: min(v['p_agree_bonferroni'], v['score']['strongest']['p_bonferroni'] if v['score'] else 1))
    tuples = sum(offsets_covered(l) for l in done)
    out = dict(layouts_total=len(L), layouts_solved=len(done), tuples_B_offset_extraction=tuples,
               not_solved=[lname(l) for l in L if lname(l) not in real],
               flagged=flagged, hits=hits, planted=planted_ok, planted_detail=planted_detail,
               planted_all_ok=all(planted_ok.values()) and len(planted_ok) > 0,
               planted_full_heldout_exact=sum(1 for v in planted_detail.values() if v['held_out'] and v['held_out_exact16'] == v['held_out']),
               planted_partial_heldout=sorted(k for k, v in planted_detail.items() if v['held_out'] and v['held_out_exact16'] != v['held_out']),
               planted_no_heldout=sorted(k for k, v in planted_detail.items() if not v['held_out']),
               real_no_heldout=sorted(k for k, v in real.items() if not v['held_out']),
               real_contradiction_fraction_range=[min(v['contradictions'] / v['dependent'] for v in real.values()),
                                                  max(v['contradictions'] / v['dependent'] for v in real.values())],
               real_min_dependent=min(v['dependent'] for v in real.values()),
               planted_layouts=len(pl), deranged_layouts=len(rows['deranged']), deranged_flagged=neg_flag,
               strongest=dict(layout=strongest['layout'], dependent=strongest['dependent'], contradictions=strongest['contradictions'],
                              p_agree_bonferroni=strongest['p_agree_bonferroni'], score=strongest['score']),
               per_layout={k: {kk: v[kk] for kk in ('rank', 'dependent', 'contradictions', 'groups_used', 'held_out', 'flag')}
                           | dict(exact16=v['score']['exact16'] if v['score'] else None) for k, v in real.items()})
    dump('mt.json', out)
    print(json.dumps({k: v for k, v in out.items() if k not in ('per_layout', 'planted', 'planted_detail')}, indent=1, default=str))


if __name__ == '__main__':
    only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
    {'direct': cmd_direct, 'solve': lambda: cmd_solve(only), 'controls': lambda: cmd_controls(only, '--reverse' in sys.argv),
     'summary': cmd_summary}[sys.argv[1]]()
