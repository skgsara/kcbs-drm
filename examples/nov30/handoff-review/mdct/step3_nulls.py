"""Step 3: null distributions for the handoff's pure-MDCT continuity statistic.

For each target role r = 1, 2, 3 (other roles at the claimed key):
 (a) claimed j0..j3, uniform random j4..j10 (role 3: j4..j9; j10 is clear), N draws; one mask
     per draw shared by all 15 role-r frames.  Pulses of the 9 role-r HQ frames (cycles 6..14)
     are decoded with LIGHT + the claimed stream context.
     Extra null 'a_r1_j4known' for role 1: true j0..j4 (ks[11..15]), random j5..j10.
 (b) the subset of (a) whose full 60-frame decode (history 43752488 role 0; 48 kHz candidate
     decoder) has bfi_out == 0 and BER_detect == 0 on all 15 role-r frames (also reported:
     all 60 frames, and additionally clip_count == 0).
 (c) Stage-3-like: claimed j0..j3, random (j4, j5, j6), unknown j7..j10 (role 3 j7..j9) probed
     with the handoff's 4 suffixes; metrics avg4, inv4, inv_both, hit (handoff 3.4) and
     mdct_z_sum = sum of the 4 per-metric z-scores (z against the null draws).
Statistics (mean smooth3 cosine over pairs where both frames are stationary under the claim):
 prev: (r-1 -> r) same cycle   [the handoff's statistic]
 next: (r -> r+1) same cycle; role 3: R3[c] -> R0[c+1] (c 6..13) and R3[14] -> 43752490 R0[0]
 self: role r cycle c -> role r cycle c+1 (80 ms apart; not used by the handoff)
 x3:   role 3 only, R3[14] -> 43752490 R0[0]
   python3 work/handoff-check/mdct/step3_nulls.py [N_a] [N_c]
"""
import sys
import time

import numpy as np
from common import (Setup, ProbePool, PulseProbe, HQ_CYC, dump_json, role_candidates, decode_role, pair_stat,
                    rank_desc, smooth3, cosine, invariant_bins, RESULTS, KEYED)
from evs_candidates import CandidateDecoder

SEED = 20261130


def stats_for(S, r, P_by_frame):
    out = {}
    for kind in ('prev', 'next', 'self') + (('x3',) if r == 3 else ()):
        pr = S.pairs(kind, r)
        out[kind] = pair_stat(S, pr, P_by_frame)
    return out


def summarize(claimed, null):
    null = np.asarray(null, np.float64)
    if len(null) < 2:
        return dict(n=int(len(null)))
    rk, ties = rank_desc(claimed, null)
    return dict(n=int(len(null)), claimed=round(float(claimed), 5), null_mean=round(float(null.mean()), 5),
                null_sd=round(float(null.std(ddof=1)), 5), z=round(float((claimed - null.mean())/null.std(ddof=1)), 2),
                rank=rk, ties=ties, null_max=round(float(null.max()), 5),
                null_p999=round(float(np.quantile(null, 0.999)), 5))


def flags_for(dec, S, r, vals, js, batch=500):
    """Per-candidate flags from the full 60-frame decode: (role_bad, all_bad, clip_any) bool arrays."""
    idx = np.arange(r, 60, 4)
    role_bad, all_bad, clip = [], [], []
    for s in range(0, len(vals), batch):
        v = vals[s:s + batch]
        cand = np.repeat(S.plain[None], len(v), 0)
        cand[:, idx] = role_candidates(S, r, idx, v, js)
        d = dec.eval(cand, None, pcm=False).diag
        bad = (d['bfi_out'] != 0) | (d['ber_detect'] != 0)
        role_bad.append(bad[:, idx].any(1))
        all_bad.append(bad.any(1))
        clip.append((d['clip_count'] != 0).any(1))
    return np.concatenate(role_bad), np.concatenate(all_bad), np.concatenate(clip)


def stage3_metrics(S, ref_pairs, inv, Q, valid):
    """Handoff 3.4 metrics per candidate, averaged over ref_pairs.
    inv (K, n, 640), Q (4, K, n, 640), valid (4, K, n) for the role's HQ frames (order = hq_frames(r)).
    ref_pairs: list of (ref_frame, cand_frame)."""
    hq = None
    out = {k: [] for k in ('avg4', 'inv4', 'inv_both', 'hit')}
    for a, b in ref_pairs:
        ref = smooth3(np.abs(S.ref_pulses(a)).astype(np.float64))           # (640,)
        i = (b // 4) - 6 if b != 60 else None
        assert i is not None
        q0 = np.abs(Q[0][:, i]).astype(np.float64)                          # (K, 640)
        iv = inv[:, i]                                                      # (K, 640)
        avg4 = np.mean([cosine(smooth3(np.abs(Q[k][:, i])), ref[None]) for k in range(4)], axis=0)
        sinv = smooth3(q0*iv)
        inv4 = cosine(ref[None], sinv)
        m = smooth3(iv.astype(np.float64)) > 0
        inv_both = cosine(ref[None]*m, smooth3(q0)*m)
        refn = ref/ref.max()
        hit = (refn[None]*sinv).sum(1)/(sinv.sum(1) + 1e-12)
        for k, v in (('avg4', avg4), ('inv4', inv4), ('inv_both', inv_both), ('hit', hit)):
            out[k].append(v)
    return {k: np.mean(v, 0) for k, v in out.items()}


def stage3_pairs(S, r, kind):
    """(ref_frame, role-r frame) pairs for the stage-3 metrics."""
    if kind == 'prev':
        return S.pairs('prev', r)
    # 'next' reference = role r+1 same cycle, or role 0 of the next cycle for r = 3: (ref, cand)
    return [(b, a) for a, b in S.pairs('next', r)]


def main(N_a=10000, N_c=5000):
    rng = np.random.default_rng(SEED)
    res = dict(seed=SEED, N_a=N_a, N_c=N_c)
    save = {}
    t0 = time.time()
    with ProbePool(procs=2) as pool, PulseProbe() as pp:
        S = Setup(pp)
        with CandidateDecoder(rate=48000, jobs=2) as dec:
            dec.feed(S.hist, S.hgood)
            nulls = [(1, list(range(4, 11)), 'a'), (2, list(range(4, 11)), 'a'), (3, list(range(4, 10)), 'a'),
                     (1, list(range(5, 11)), 'a_r1_j4known')]
            for r, js, tag in nulls:
                idx = S.hq_frames(r)
                vals = rng.integers(0, 256, (N_a, len(js))).astype(np.uint8)
                cands = role_candidates(S, r, idx, vals, js)
                P, ok, _ = decode_role(pool, S, idx, cands)
                Pbf = {int(f): P[:, i] for i, f in enumerate(idx)}
                st = stats_for(S, r, Pbf)
                Pc = {int(f): S.P[f][None] for f in idx}
                cst = stats_for(S, r, Pc)
                role_bad, all_bad, clip = flags_for(dec, S, r, vals, js)
                ff = ~role_bad
                key = 'role%d_%s' % (r, tag)
                entry = dict(js=js, pulses_valid_frac=round(float(ok.mean()), 5),
                             flag_free_role_frames=int(ff.sum()), flag_free_all60=int((~all_bad).sum()),
                             flag_and_clip_free=int((ff & ~clip).sum()))
                for kind in st:
                    entry[kind] = dict(pairs=S.pairs(kind, r), a=summarize(cst[kind][0], st[kind]),
                                       b=summarize(cst[kind][0], st[kind][ff]),
                                       b_clipfree=summarize(cst[kind][0], st[kind][ff & ~clip]))
                res[key] = entry
                save[key + '_vals'] = vals
                save[key + '_flagfree'] = ff
                save[key + '_clip'] = clip
                for kind in st:
                    save[key + '_' + kind] = st[kind]
                print(key, 'flag-free', ff.sum(), '/', N_a, {k: (entry[k]['a']['claimed'], entry[k]['a']['z'], entry[k]['a']['rank'],
                                                                   entry[k]['b']['z'], entry[k]['b']['rank']) for k in st},
                      '%.0fs' % (time.time() - t0), flush=True)
        # (c) Stage-3-like
        for r in (1, 2, 3):
            idx = S.hq_frames(r)
            n = len(idx)
            unknown = [7, 8, 9, 10] if r != 3 else [7, 8, 9]
            vals = rng.integers(0, 256, (N_c, 3)).astype(np.uint8)
            vals = np.concatenate([S.M[r][[4, 5, 6]][None], vals])        # row 0 = claimed
            K = len(vals)
            masks = np.repeat(S.M[r][None], K, 0)
            masks[:, [4, 5, 6]] = vals
            frames = np.repeat(S.fr[idx][None], K, 0).reshape(-1, 33)
            mk = np.repeat(masks[:, None], n, 1).reshape(-1, 11)
            ctx = np.repeat(S.ctx[idx][None], K, 0).reshape(-1, 5)
            I = invariant_bins(pool, frames, mk, unknown, ctx=ctx)
            inv = I.inv.reshape(K, n, 640)
            Q = I.Q.reshape(4, K, n, 640)
            valid = I.valid.reshape(4, K, n)
            ent = dict(unknown=unknown, n_candidates=K - 1, all_probes_valid_frac=round(float(valid.all(0).mean()), 4),
                       claimed_inv_nonzero_per_frame=[int(x) for x in (inv[0] & (Q[0][0] != 0)).sum(1)])
            for refkind in ('prev', 'next'):
                prs = stage3_pairs(S, r, refkind)
                prs = [p for p in prs if p[1] != 60]
                met = stage3_metrics(S, prs, inv, Q, valid)
                z = {}
                for k, v in met.items():
                    nul = v[1:]
                    z[k] = (v - nul.mean())/nul.std(ddof=1)
                zsum = sum(z.values())
                e = {k: summarize(met[k][0], met[k][1:]) for k in met}
                e['mdct_z_sum'] = summarize(zsum[0], zsum[1:])
                e['pairs'] = prs
                ent['ref_' + refkind] = e
                save['c_role%d_%s_zsum' % (r, refkind)] = zsum
            save['c_role%d_vals' % r] = vals
            res['role%d_c' % r] = ent
            print('stage3 role', r, {k: (ent['ref_prev'][k]['claimed'], ent['ref_prev'][k]['z'], ent['ref_prev'][k]['rank'])
                                     for k in ('avg4', 'inv4', 'inv_both', 'hit', 'mdct_z_sum')},
                  'ref_next zsum', (ent['ref_next']['mdct_z_sum']['claimed'], ent['ref_next']['mdct_z_sum']['rank']),
                  '%.0fs' % (time.time() - t0), flush=True)
    res['elapsed_s'] = round(time.time() - t0, 1)
    dump_json('step3.json', res)
    np.savez_compressed(RESULTS/'step3_nulls.npz', **save)


if __name__ == '__main__':
    a = [int(x) for x in sys.argv[1:]]
    main(*a)
