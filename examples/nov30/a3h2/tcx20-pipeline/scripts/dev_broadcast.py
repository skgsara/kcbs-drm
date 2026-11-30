"""DEV broadcast: (1) how many role-1 instances meet the blind eligibility rule (clear mode bytes, text-known
role 0 and role-1 j0..j4); (2) optional transfer check of the beam's first step (j5) on role 0, where every
byte is known.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-pipeline/scripts/dev_broadcast.py --K <K>

DEV captures only (read once each to parse, once each to hash):
  contrib/kcbsdrm/reference/sf_2026-11-25_0448KST_3205_hik.bin, sf_2026-11-25_0457KST_3205_hik.bin,
  sf_2026-11-25_1246KST_6140_merged.bin; contrib/kcbsdrm/keys/keys_2026-11-25.npz, keys_2026-11-25_1246KST_merged.npz.
The 11 groups flagged in work/a3h/tcx20/results/wrong_key_check.json are excluded.
No labels exist for role-1 j5+ on broadcast: part (1) counts eligibility only, it claims no accuracy.

Part (2) reference: role 0 has no text-known cross-role neighbour (role 3 of the previous cycle is hidden; role 1
has only j0..j4).  The only fully known reference is role 0 itself one cycle (80 ms) earlier.  So part (2) scores
role-0 j5 (all 256 values; j6..j10 left as received = masked, i.e. wrong) by the det score against the role-0 frame
of the previous cycle, and compares with the same statistic on syn-dev role 0 (j6..j10 random wrong).  It tests
whether the det score's first step transfers from syn-dev to broadcast with the reference type held fixed; it is
NOT the pipeline's cross-role (20 ms) reference.  Top-1 is tie-aware (credit 1/(1+ties)).
Writes results/dev_broadcast.json.
"""
import argparse, json, sys, time
import numpy as np
from pipelib import (ROOT, RESULTS, TcxPool, is_tcx20, sha256, jdump, NC, det_score, load_source, POOLS)

sys.path.insert(0, str(ROOT/'contrib/kcbsdrm/scripts'))
sys.path.insert(0, str(ROOT/'scripts'))
from pair_analyze import records, trim_loop, integrity, groups, counter  # noqa: E402
from evs_candidates import group_frames_from_du  # noqa: E402

REF = ROOT/'contrib/kcbsdrm/reference'
KEYS = ROOT/'contrib/kcbsdrm/keys'
DEV = {'nov25-0448+0457-3205-hik': (['sf_2026-11-25_0448KST_3205_hik.bin', 'sf_2026-11-25_0457KST_3205_hik.bin'],
                                    'keys_2026-11-25.npz'),
       'nov25-1246-6140-merged': (['sf_2026-11-25_1246KST_6140_merged.bin'], 'keys_2026-11-25_1246KST_merged.npz')}
KEYED = np.arange(0, 32, 3)
READS = {}


def note(name, kind):
    READS.setdefault(name, []).append(kind)


def load_dev():
    out, hashes = {}, {}
    for cap, (dumps, keyf) in DEV.items():
        z = np.load(KEYS/keyf); note(keyf, 'np.load')
        hashes[keyf] = sha256(KEYS/keyf); note(keyf, 'sha256')
        ks = {int(c): (np.asarray(k, np.uint8), np.asarray(s, bool)) for c, k, s in zip(z['counters'], z['ks'], z['crc_supported'])}
        seen, rows = set(), []
        for d in dumps:
            hashes[d] = sha256(REF/d); note(d, 'sha256')
            r = trim_loop(records(REF/d)[0])[0]; note(d, 'records() parse')
            du, good = integrity(r)[:2]
            for i in groups(du, good):
                c = counter(du, i)
                if c in seen or c not in ks:
                    continue
                seen.add(c)
                rows.append((c, group_frames_from_du(du[i:i + 3]).copy(), ks[c][0], ks[c][1]))
        out[cap] = rows
    return out, hashes


def tie_rank(s, t):
    higher = int((s > s[t]).sum())
    ties = int((s == s[t]).sum()) - 1
    return higher + 1, (1.0/(1 + ties) if higher == 0 else 0.0)


def j5_items(tp, F, Rf, rng, wrong_later):
    """F: (n, 33) role-0 target frames (plaintext j0..j4 known; j6..j10 as given), Rf: (n, NC) |x| references.
    Candidates: XOR delta on j5 (truth = delta 0); tie-aware scoring so delta order cannot favour truth."""
    S = len(F)
    X = np.repeat(F[None], 256, 0).copy()
    X[:, :, 1 + 15] ^= np.arange(256, dtype=np.uint8)[:, None]
    rc = tp.light(X.reshape(-1, 33), compact=NC).reshape(256, S)
    return det_score(rc, Rf, 5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--K', type=int, required=True, help='pre-declared rule: n_tcx >= K')
    ap.add_argument('--Kg', type=int, required=True, help='primary rule: n_gate (TCX20 frames without ctx-HM) >= Kg')
    ap.add_argument('--syn-cases', type=int, default=300)
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(55)
    wk = json.loads((ROOT/'work/a3h/tcx20/results/wrong_key_check.json').read_text())
    bad = set(int(g) for g in wk['groups'])
    G, hashes = load_dev()
    elig = {}
    transfer = {}
    with TcxPool(2) as tp:
        for cap, rows in G.items():
            st = dict(groups=len(rows), wrong_key_excluded=0, ks0_10_crc=0, ks0_15_crc=0, base=0, eligible_K=0,
                      eligible_K_mixed=0, eligible_primary=0, eligible_primary_mixed=0, n_tcx_hist=[0]*16,
                      n_tcx_hist_base=[0]*16, n_gate_hist_base=[0]*16, tcx20_frames_base=0, hm_frames_base=0)
            r0items = []
            for c, g, ks, crc in rows:
                if c in bad:
                    st['wrong_key_excluded'] += 1
                    continue
                if not np.all(crc[:11]):
                    continue
                st['ks0_10_crc'] += 1
                f = g.copy()
                f[0::4, 1 + KEYED] ^= ks[:11]
                r0 = f[0::4]
                R0 = tp.light(r0, compact=NC)
                r0_ok = is_tcx20(r0) & ((r0[:, 1] >> 7) == 1) & (R0['kind'] == 1)
                # part (2) items: role-0 cycles c with c-1 also OK (same-role reference, all bytes known)
                cyc = np.where(r0_ok[1:] & r0_ok[:-1])[0] + 1
                if len(cyc) >= 5:
                    T = g[0::4][cyc].copy()
                    T[:, 1 + KEYED[:5]] ^= ks[:5]               # j0..j4 known; j5..j10 left masked (wrong)
                    T[:, 1 + 15] ^= ks[5]                          # j5 plaintext: the candidate delta 0 = truth
                    r0items.append((c, T, np.abs(R0['x'][cyc - 1].astype(np.float64))))
                if not np.all(crc[:16]):
                    continue
                st['ks0_15_crc'] += 1
                f[1::4, 1 + KEYED[:5]] ^= ks[11:16]
                r1 = f[1::4]
                r1_tcx = is_tcx20(r1)
                r1_nt = r1_tcx & ((r1[:, 1] >> 7) == 1)
                n_tcx = int(r1_tcx.sum())
                hm1 = tp.light(r1, compact=1)['vals'][:, 9] != 0      # ctx-HM flag: known bytes only
                n_gate = int((r1_tcx & ~hm1).sum())
                n_sc = int((r1_nt & r0_ok).sum())
                n_self = int((r1_nt[:-1] & r1_nt[1:]).sum())
                st['n_tcx_hist'][n_tcx] += 1
                if n_tcx >= 4 and n_sc >= 2 and n_self >= 1:
                    st['base'] += 1
                    st['n_tcx_hist_base'][n_tcx] += 1
                    st['n_gate_hist_base'][n_gate] += 1
                    st['tcx20_frames_base'] += n_tcx
                    st['hm_frames_base'] += n_tcx - n_gate
                    if n_tcx >= a.K:
                        st['eligible_K'] += 1
                        st['eligible_K_mixed'] += int(n_tcx < 15)
                    if n_gate >= a.Kg:
                        st['eligible_primary'] += 1
                        st['eligible_primary_mixed'] += int(n_tcx < 15)
            elig[cap] = st
            # part (2) on DEV
            res = []
            for i, (c, T, Rf) in enumerate(r0items):
                s = j5_items(tp, T, Rf, rng, None)
                far = [k for k, it in enumerate(r0items) if abs(it[0] - c) >= 50]
                o = r0items[far[int(rng.integers(len(far)))]]
                shuf = o[2][rng.integers(0, len(o[2]), len(T))]
                ss = j5_items(tp, T, shuf, rng, None)
                rk, t1 = tie_rank(s, 0)
                rks, t1s = tie_rank(ss, 0)
                res.append(dict(counter=int(c), S=len(T), rank=rk, top1=t1, rank_shuf=rks, top1_shuf=t1s))
            transfer[cap] = res
            print(cap, st, 'r0 items', len(res), round(time.time() - t0), flush=True)
        # part (2) on syn-dev role 0, same statistic
        syn = []
        cand = []
        for name in POOLS:
            Gs, _ = load_source(name)
            Rs = tp.light(Gs, compact=NC)
            for gi in range(len(Gs)):
                r0 = Gs[gi][0::4]
                ok = is_tcx20(r0) & ((r0[:, 1] >> 7) == 1) & (Rs[gi][0::4]['kind'] == 1)
                cyc = np.where(ok[1:] & ok[:-1])[0] + 1
                if len(cyc) >= 5:
                    cand.append((name, gi, r0[cyc].copy(), np.abs(Rs[gi][0::4]['x'][cyc - 1].astype(np.float64))))
        pick = rng.choice(len(cand), min(a.syn_cases, len(cand)), replace=False)
        for i in pick:
            name, gi, T, Rf = cand[i]
            T = T.copy()
            for jj in range(6, 11):
                T[:, 1 + 3*jj] ^= np.uint8(rng.integers(1, 256))
            s = j5_items(tp, T, Rf, rng, None)
            others = [k for k, x in enumerate(cand) if x[0] != name]
            o = cand[others[int(rng.integers(len(others)))]]
            ss = j5_items(tp, T, o[3][rng.integers(0, len(o[3]), len(T))], rng, None)
            rk, t1 = tie_rank(s, 0)
            rks, t1s = tie_rank(ss, 0)
            syn.append(dict(src=name, g=int(gi), S=len(T), rank=rk, top1=t1, rank_shuf=rks, top1_shuf=t1s))

    def summ(items):
        if not items:
            return None
        rk = np.array([i['rank'] for i in items]); t1 = np.array([i['top1'] for i in items])
        rks = np.array([i['rank_shuf'] for i in items]); t1s = np.array([i['top1_shuf'] for i in items])
        by = {}
        for lo, hi in [(5, 7), (8, 10), (11, 15)]:
            sub = [i for i in items if lo <= i['S'] <= hi]
            if sub:
                by['%d-%d' % (lo, hi)] = dict(items=len(sub), top1=round(float(np.mean([i['top1'] for i in sub])), 3),
                                              top5=round(float(np.mean([i['rank'] <= 5 for i in sub])), 3))
        return dict(items=len(items), top1=round(float(t1.mean()), 3), top5=round(float((rk <= 5).mean()), 3),
                    top10=round(float((rk <= 10).mean()), 3), median_rank=float(np.median(rk)),
                    shuffled_top1=round(float(t1s.mean()), 3), shuffled_top5=round(float((rks <= 5).mean()), 3),
                    by_frames=by)
    allT = [i for v in transfer.values() for i in v]
    tot = {k: sum(e[k] for e in elig.values()) for k in ('groups', 'wrong_key_excluded', 'ks0_10_crc', 'ks0_15_crc',
                                                         'base', 'eligible_K', 'eligible_K_mixed', 'eligible_primary',
                                                         'eligible_primary_mixed', 'tcx20_frames_base', 'hm_frames_base')}
    for h in ('n_tcx_hist', 'n_tcx_hist_base', 'n_gate_hist_base'):
        tot[h] = np.sum([e[h] for e in elig.values()], 0).tolist()
    out = dict(K=a.K, Kg=a.Kg, eligibility=dict(per_capture=elig, total=tot,
                                       rule='role 1: ks[0..15] all CRC-supported; base pool n_tcx >= 4, n_sc >= 2, '
                                            'n_self >= 1; primary rule n_gate >= Kg; pre-declared rule n_tcx >= K; '
                                            'wrong-key groups excluded; no accuracy claimed (no labels for j5+)'),
               transfer_role0_j5=dict(reference='role-0 frame of the previous cycle (same role, 80 ms; all bytes known)',
                                      oracle='none: role 0 is text-known; truth ks[5] only labels',
                                      dev_all=summ(allT), dev_by_capture={k: summ(v) for k, v in transfer.items()},
                                      syn_dev_role0=summ(syn), syn_dev_sources=sorted(set(i['src'] for i in syn)),
                                      items_dev=allT, items_syn=syn),
               inputs_sha256=hashes, capture_reads=READS, excluded_wrong_key_groups=sorted(bad),
               seconds=round(time.time() - t0, 1))
    jdump(out, RESULTS/'dev_broadcast.json')
    print(json.dumps({k: v for k, v in out.items() if k not in ('transfer_role0_j5',)}, indent=1, default=str))
    print(json.dumps({k: v for k, v in out['transfer_role0_j5'].items() if not k.startswith('items')}, indent=1))


if __name__ == '__main__':
    main()
