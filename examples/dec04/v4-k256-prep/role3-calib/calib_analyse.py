#!/usr/bin/env python3
"""C6 (PLAN.md section 6): the calibration of the DEV proxy against role 3, the usability rule U1-U2 and the synthetic
guards G1-G4; the design rates of section 7 (f_C, l_C) and the eSTOI figures C5 feeds it. Development data only.

    python3 calib_analyse.py --d9 work/v4-k256-prep/dev-k256/dev/report.json --out work/v4-k256-prep/role3-calib/calib/report.json
        [--no-listen]   (skip the eSTOI section)

Inputs: calib/picks.npz (C3: every record of the normal runs of roles 1 (synr1), 2 and 3 and of the td3/td2 nulls, with
the picks and confidences of v3_32, v3_64, B256 and C256), ties/syn.npz (C4: the exact, lsf and audio hit of every
record and variant), D9's report (C256's DEV threshold and policy under audio-identical scoring; DEV C256 - A), and
the C5 eSTOI outputs (listen/<set>-<tag>/scores.json, segments.npz).

Definitions (PLAN.md section 6, fixed before measurement; the readings marked "fixed here" were written into NOTES.md
before C3-C6 ran):
  Delta_X       top-1 of C256 at K=256 minus top-1 of v3 at K=32, exact-key, paired, over the role-X records of the
                matched groups (gid 0-249 of vb05 and am02; every record of the role in the joint files). X: r1 (synr1
                role 1, the proxy), 3, 2. Also v3_64 - v3_32 and B256 - v3_32 (and C256 - B256), and all three under
                lsf and audio scoring.
  Intervals     stratified group bootstrap: units (set, gid), the multinomial draw made within each set, B = 10,000,
                seed 20261204, percentile 95% (line D's sboot: analyse.gboot's statements, stratified). Roles of one
                group are resampled together, so Delta_r1 - Delta_3 gets a joint interval. Exact McNemar on discordant
                roles.
  Mechanism     entering roles E_X: truth table rank (x_truth_rank of the K=256 run) in [32, 256); conversion: fixes
                among E_X; disturbance: losses among roles with truth rank < 32. Other fixes and losses are listed.
  U1            Delta_r1 <= Delta_3 + 0.005 (point estimates).          U2  not (Delta_r1 > 0 and Delta_3 <= 0).
  G1            Delta_3 >= 0.
  G2            role 2: C256 fixed >= lost (over v3_32); losses whose truth is at table rank 0 are listed.
  G3            role-3 correct among accepted, C256 at the DEV threshold (audio) minus v3_32 at 0.7, audio scoring,
                pooled point estimate >= 0 (fixed here: the pooled reading, as PLAN.md's G3 text; per set reported).
  G4            per null run (vb05-td3, am02-td3 role 3; vb05-td2, am02-td2 role 2; fixed here: per run, as the K=64
                round's (d) evaluated its synthetic nulls): C256's acceptance at the DEV threshold is not above the upper
                Wilson bound of v3_32's at 0.7, and the paired interval (same null roles) of C256 - v3_32 has its lower
                bound not above 0. Pooled figures reported.
  f_C, l_C      C256's role-3 fixed and lost counts over v3_32 on the calibration roles; p_f = min(0.00713, f_C/491),
                p_l = max(0.00102, l_C/491) (section 7; 491 is PLAN.md's count; the actual role-3 count is reported).
"""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT/'examples/dec03/v4-k64'))
import analyse as AN  # noqa: E402  (unchanged: wilson, prop, mcnemar, gboot, band_table, band_threshold, jsonable)

PC = ROOT/'work/v4-k256-prep/role3-calib'
SETS = ('vb05', 'am02')
RUNS = ('n', 'td3', 'td2', 'r1')
VARS = ('v3_32', 'v3_64', 'B256', 'C256')
CONV = ('exact', 'lsf', 'audio')
PAIRS = (('v3_32', 'C256'), ('v3_32', 'v3_64'), ('v3_32', 'B256'), ('B256', 'C256'))
B, SEED = 10000, 20261204


def sboot(set_ix, gid, cols, fn):
    """Stratified group bootstrap: units (set, gid); multinomial draw within each set; gboot's statements otherwise."""
    keys = np.asarray(set_ix, int)*100000 + np.asarray(gid, int)
    cols = np.asarray(cols, float)
    ug, inv = np.unique(keys, return_inverse=True)
    G = np.zeros((len(ug), cols.shape[1]))
    np.add.at(G, inv.ravel(), cols)
    ust = ug // 100000
    strata = [np.flatnonzero(ust == s) for s in np.unique(ust)]
    rng = np.random.default_rng(SEED)
    est = []
    with np.errstate(invalid='ignore', divide='ignore'):
        for b0 in range(0, B, 1000):
            nb = min(1000, B - b0)
            Cn = np.zeros((nb, len(ug)))
            for ix in strata:
                Cn[:, ix] = rng.multinomial(len(ix), np.full(len(ix), 1/len(ix)), size=nb)
            est.append(fn(Cn @ G))
        est = np.concatenate(est)
        point = float(fn(G.sum(0)[None])[0])
    lo, hi = np.nanquantile(est, [0.025, 0.975])
    return dict(d=point, lo=float(lo), hi=float(hi), units=int(len(ug)), strata=len(strata))


def paired(set_ix, gid, a, b):
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    c = np.stack([a, b, np.ones(len(a))], 1).astype(float)
    r = sboot(set_ix, gid, c, lambda S: (S[:, 1] - S[:, 0])/S[:, 2])
    r.update(AN.mcnemar(a, b))
    r['n'] = int(len(a))
    return r


def fmt(d):
    return f"{d['d']:+.4f} [{d['lo']:+.4f}, {d['hi']:+.4f}]"


def opt(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def load():
    P = dict(np.load(opt('--picks', PC/'calib/picks.npz')))      # --picks / --ties: test options (T4's stand-in files)
    T = np.load(opt('--ties', PC/'ties/syn.npz'))
    H = {(cv, v): T[f'hit_{cv}_{v}'] for cv in CONV for v in VARS}
    for v in VARS:                                  # exact hits from C4 must equal the picks file's
        assert np.array_equal(H[('exact', v)], P[f'pick_{v}'] == P['truth'])
        assert not (H[('audio', v)] & ~H[('lsf', v)]).any() and not (H[('exact', v)] & ~H[('audio', v)]).any()
    return P, H


def sel(P, run, role, s=None):
    m = (P['run'] == RUNS.index(run)) & (P['role'] == role)
    return m if s is None else m & (P['set'] == SETS.index(s))


ROLE_SEL = {'r1': ('r1', 1), '3': ('n', 3), '2': ('n', 2)}


def top1_section(P, H):
    out = {}
    for X, (run, role) in ROLE_SEL.items():
        m = sel(P, run, role)
        o = dict(n=int(m.sum()), n_per_set={s: int(sel(P, run, role, s).sum()) for s in SETS})
        o['truth_in_list'] = {k: AN.prop(P[f'inl{k}'][m]) for k in (32, 64, 256)}
        o['truth_in_list_per_set'] = {s: {k: AN.prop(P[f'inl{k}'][sel(P, run, role, s)]) for k in (32, 64, 256)} for s in SETS}
        o['top1'] = {cv: {v: AN.prop(H[(cv, v)][m]) for v in VARS} for cv in CONV}
        o['top1_per_set'] = {s: {cv: {v: AN.prop(H[(cv, v)][sel(P, run, role, s)]) for v in VARS} for cv in CONV} for s in SETS}
        o['paired'] = {}
        for a, b in PAIRS:
            o['paired'][f'{b}-{a}'] = {}
            for cv in CONV:
                x = dict(pooled=paired(P['set'][m], P['gid'][m], H[(cv, a)][m], H[(cv, b)][m]))
                for s in SETS:
                    ms = sel(P, run, role, s)
                    x[s] = paired(P['set'][ms], P['gid'][ms], H[(cv, a)][ms], H[(cv, b)][ms])
                o['paired'][f'{b}-{a}'][cv] = x
        # mechanism (exact scoring), C256 against v3_32
        tr = P['truth_rank'][m]
        hA, hC = H[('exact', 'v3_32')][m], H[('exact', 'C256')][m]
        hB = H[('exact', 'B256')][m]
        E = (tr >= 32) & (tr < 256)
        fx, ls = hC & ~hA, hA & ~hC
        o['mechanism'] = dict(
            entering_E=int(E.sum()), entering_E_rate=float(E.mean()), conversion_fixes_in_E=int((fx & E).sum()),
            conversion_rate=float((fx & E).sum()/E.sum()) if E.sum() else None,
            B256_fixes_in_E=int((hB & ~hA & E).sum()),
            rank_lt_32=int((tr < 32).sum()), disturbance_losses_rank_lt_32=int((ls & (tr < 32)).sum()),
            disturbance_rate=float((ls & (tr < 32)).sum()/(tr < 32).sum()),
            fixes_outside_E=int((fx & ~E).sum()), losses_rank_ge_32=int((ls & (tr >= 32)).sum()),
            rank_ge_256=int((tr >= 256).sum()),
            fixed_roles=[dict(set=SETS[int(P['set'][m][i])], gid=int(P['gid'][m][i]), truth_rank=int(tr[i]),
                              conf_v3_32=float(P['conf_v3_32'][m][i]), conf_C256=float(P['conf_C256'][m][i]))
                         for i in np.flatnonzero(fx)],
            lost_roles=[dict(set=SETS[int(P['set'][m][i])], gid=int(P['gid'][m][i]), truth_rank=int(tr[i]),
                             conf_v3_32=float(P['conf_v3_32'][m][i]), conf_C256=float(P['conf_C256'][m][i]),
                             C256_pick_is_lsf_equiv=bool(H[('lsf', 'C256')][m][i]),
                             C256_pick_is_audio_identical=bool(H[('audio', 'C256')][m][i]))
                        for i in np.flatnonzero(ls)])
        if X == '3':
            o['mechanism']['role3_records_where_C256_context_differs'] = int(P['fixed_up'][m].sum())
            o['mechanism']['truth_rank_differs_in_C256_context'] = int((P['truth_rank_C256ctx'][m] != tr).sum())
        out[X] = o
    return out


def joint_delta(P, H, cv='exact'):
    m1, m3 = sel(P, 'r1', 1), sel(P, 'n', 3)
    m = m1 | m3
    cols = np.zeros((m.sum(), 6))
    a, c = H[(cv, 'v3_32')][m], H[(cv, 'C256')][m]
    is1 = m1[m]
    cols[is1, 0], cols[is1, 1], cols[is1, 2] = a[is1], c[is1], 1
    cols[~is1, 3], cols[~is1, 4], cols[~is1, 5] = a[~is1], c[~is1], 1
    return sboot(P['set'][m], P['gid'][m], cols, lambda S: (S[:, 1] - S[:, 0])/S[:, 2] - (S[:, 4] - S[:, 3])/S[:, 5])


def acc_section(P, H, thrC):
    """correct among accepted / rejected (audio and the other conventions) for the normal runs."""
    out = {}
    for X, (run, role) in ROLE_SEL.items():
        m = sel(P, run, role)
        o = {}
        for cv in CONV:
            o[cv] = dict(v3_32_0p7=AN.accept_stats(H[(cv, 'v3_32')][m], P['conf_v3_32'][m], 0.7),
                         C256_thr=AN.accept_stats(H[(cv, 'C256')][m], P['conf_C256'][m], thrC) if thrC is not None else None,
                         C256_0p7=AN.accept_stats(H[(cv, 'C256')][m], P['conf_C256'][m], 0.7),
                         bands_v3_32=AN.band_table(P['conf_v3_32'][m], H[(cv, 'v3_32')][m]),
                         bands_C256=AN.band_table(P['conf_C256'][m], H[(cv, 'C256')][m]))
            o[cv]['band_rule_threshold_v3_32'] = AN.band_threshold(o[cv]['bands_v3_32'])
            o[cv]['band_rule_threshold_C256'] = AN.band_threshold(o[cv]['bands_C256'])
        # natural misses (truth not listed at K=256) accepted
        nm = ~P['inl256'][m]
        o['natural_misses_K256'] = int(nm.sum())
        o['natural_misses_accepted_C256_thr'] = int((nm & (P['conf_C256'][m] >= thrC)).sum()) if thrC is not None else None
        o['natural_misses_accepted_C256_0p7'] = int((nm & (P['conf_C256'][m] >= 0.7)).sum())
        o['natural_misses_K32'] = int((~P['inl32'][m]).sum())
        o['natural_misses_accepted_v3_32_0p7'] = int((~P['inl32'][m] & (P['conf_v3_32'][m] >= 0.7)).sum())
        out[X] = o
    return out


def caa(P, H, m, thrC, cv='audio'):
    """correct among accepted: C256 at thrC minus v3_32 at 0.7 (ratio difference, stratified bootstrap)."""
    aA, aC = P['conf_v3_32'][m] >= 0.7, P['conf_C256'][m] >= thrC
    hA, hC = H[(cv, 'v3_32')][m], H[(cv, 'C256')][m]
    cA, cC = AN.prop(hA, aA), AN.prop(hC, aC)
    cols = np.stack([hA & aA, aA, hC & aC, aC], 1).astype(float)
    iv = sboot(P['set'][m], P['gid'][m], cols, lambda S: S[:, 2]/S[:, 3] - S[:, 0]/S[:, 1])
    return dict(v3_32_0p7=cA, C256_thr=cC, diff=(cC['p'] - cA['p']) if cA['n'] and cC['n'] else None, interval=iv)


def guards(P, H, T1, thrC):
    G = {}
    d3 = T1['3']['paired']['C256-v3_32']['exact']['pooled']
    G['G1'] = dict(delta_3=d3, pass_=bool(d3['d'] >= 0))
    p2 = T1['2']['paired']['C256-v3_32']['exact']['pooled']
    lost0 = [r for r in T1['2']['mechanism']['lost_roles'] if r['truth_rank'] == 0]
    G['G2'] = dict(fixed=p2['fixed'], lost=p2['lost'], losses_truth_rank_0=lost0,
                   lost_roles=T1['2']['mechanism']['lost_roles'], pass_=bool(p2['fixed'] >= p2['lost']))
    if thrC is None:                   # D9 (C256's DEV threshold) does not exist: G3 and G4 cannot be evaluated
        G['G3'] = dict(pass_=None, reason='D9 missing: no DEV threshold for C256',
                       descriptive_at_0p7=caa(P, H, sel(P, 'n', 3), 0.7))
        rows = {}
        for run, role in (('td3', 3), ('td2', 2)):
            for s in list(SETS) + [None]:
                m = sel(P, run, role, s) & (P['x_null'] == 1)
                aA, aC = P['conf_v3_32'][m] >= 0.7, P['conf_C256'][m] >= 0.7
                rows[f'{s}-{run}' if s else f'pooled-{run}'] = dict(
                    n=int(m.sum()), v3_32_0p7=AN.prop(aA), C256_0p7=AN.prop(aC), B256_0p7=AN.prop(P['conf_B256'][m] >= 0.7),
                    v3_64_0p7=AN.prop(P['conf_v3_64'][m] >= 0.7), v1rule_v3_32=AN.prop(P['v1acc32'][m]),
                    paired_C256_0p7_minus_v3_32=paired(P['set'][m], P['gid'][m], aA, aC))
        G['G4'] = dict(pass_=None, reason='D9 missing: no DEV threshold for C256', descriptive_at_0p7=rows)
        return G
    m3 = sel(P, 'n', 3)
    g3 = dict(pooled=caa(P, H, m3, thrC), per_set={s: caa(P, H, sel(P, 'n', 3, s), thrC) for s in SETS},
              other_conventions={cv: caa(P, H, m3, thrC, cv)['diff'] for cv in ('exact', 'lsf')})
    g3['pass_'] = bool(g3['pooled']['diff'] is not None and g3['pooled']['diff'] >= 0)
    G['G3'] = g3
    rows, ok = {}, True
    for run, role in (('td3', 3), ('td2', 2)):
        for s in list(SETS) + [None]:
            m = sel(P, run, role, s) & (P['x_null'] == 1)
            aA, aC = P['conf_v3_32'][m] >= 0.7, P['conf_C256'][m] >= thrC
            pA, pC = AN.prop(aA), AN.prop(aC)
            pi = paired(P['set'][m], P['gid'][m], aA, aC)
            above = bool(pC['p'] > pA['hi'])
            r = dict(n=int(m.sum()), v3_32_0p7=pA, C256_thr=pC, C256_0p7=AN.prop(P['conf_C256'][m] >= 0.7),
                     B256_0p7=AN.prop(P['conf_B256'][m] >= 0.7), v3_64_0p7=AN.prop(P['conf_v3_64'][m] >= 0.7),
                     v1rule_v3_32=AN.prop(P['v1acc32'][m]), conj_C256_thr_and_v1rule_v3_32=AN.prop(aC & P['v1acc32'][m]),
                     C256_above_v3_wilson_upper=above, paired=pi, paired_lo_above_0=bool(pi['lo'] > 0),
                     picks_equal_truth=int((P['pick_C256'][m] == P['truth'][m]).sum()))
            key = f'{s}-{run}' if s else f'pooled-{run}'
            rows[key] = r
            if s is not None:
                ok &= not above and not r['paired_lo_above_0']
    G['G4'] = dict(rows=rows, pass_=bool(ok))
    return G


def listen_section(thrC, policy, tag_c='k256-c256'):
    L = PC/'listen'
    res = {}
    pols = ('base', 'base_g', 'solver_p_g', 'solver_all_p_g', 'shuffled_all_p_g', 'exact')
    blocks = {}
    for s in SETS:
        r = {}
        runs = {}
        for tag in ('k32-v3', tag_c):
            d = L/f'{s}-{tag}'
            z = np.load(d/'segments.npz')
            runs[tag] = (json.loads((d/'scores.json').read_text()), {k: z[k] for k in z.files})
            chk = json.loads((d/'segments-check.json').read_text())
            r[f'{tag}_segment_mean_minus_score_max_abs'] = max(abs(v['diff']) for v in chk.values())
        r['scores'] = {t: {p: runs[t][0].get(p) for p in pols} | {'accept_rate': runs[t][0].get('accept_rate')} for t in runs}
        g0 = runs['k32-v3'][1]['group']
        assert np.array_equal(runs[tag_c][1]['group'], g0)
        r['diff_same_policy'] = {}
        for p in pols:
            a_, b_ = runs['k32-v3'][1][p], runs[tag_c][1][p]
            c = np.stack([a_, b_, np.ones(len(a_))], 1)
            r['diff_same_policy'][p] = AN.gboot(g0 // 10, c, lambda S: (S[:, 1] - S[:, 0])/S[:, 2])
        a_, b_ = runs['k32-v3'][1]['solver_p_g'], runs[tag_c][1][policy]
        c = np.stack([a_, b_, np.ones(len(a_))], 1)
        r['adopted_minus_v3'] = AN.gboot(g0 // 10, c, lambda S: (S[:, 1] - S[:, 0])/S[:, 2])
        r['adopted_minus_v3']['policies'] = f'{tag_c} {policy} at {thrC} minus k32-v3 solver_p_g at 0.7'
        ub = np.unique(g0 // 10)
        bd = np.array([(b_[g0 // 10 == u] - a_[g0 // 10 == u]).mean() for u in ub])
        blocks[s] = (g0 // 10, a_, b_, bd)
        r['per_block_diff_sd'] = float(bd.std(ddof=1))
        r['n_blocks'] = int(len(ub))
        r['n_segments'] = int(len(g0))
        res[s] = r
    # pooled over sets: stratified block bootstrap (units (set, block))
    si = np.concatenate([np.full(len(blocks[s][0]), i) for i, s in enumerate(SETS)])
    bk = np.concatenate([blocks[s][0] for s in SETS])
    a_ = np.concatenate([blocks[s][1] for s in SETS])
    b_ = np.concatenate([blocks[s][2] for s in SETS])
    c = np.stack([a_, b_, np.ones(len(a_))], 1)
    pooled = sboot(si, bk, c, lambda S: (S[:, 1] - S[:, 0])/S[:, 2])
    bd = np.concatenate([blocks[s][3] for s in SETS])
    res['pooled'] = dict(adopted_minus_v3=pooled, per_block_diff_sd=float(bd.std(ddof=1)), n_blocks=int(len(bd)),
                         prize=0.003, note='segment-weighted mean difference; blocks of 10 groups (12 s)')
    return res


def main():
    d9p = ROOT/sys.argv[sys.argv.index('--d9') + 1]
    outp = ROOT/sys.argv[sys.argv.index('--out') + 1] if not Path(sys.argv[sys.argv.index('--out') + 1]).is_absolute() \
        else Path(sys.argv[sys.argv.index('--out') + 1])
    d9 = json.loads(d9p.read_text()) if d9p.exists() else None
    tp = d9['decisions']['threshold_policy_C256'] if d9 else None
    thrC, policy = (float(tp['audio']['threshold']), tp['audio']['policy']) if tp else (None, None)
    P, H = load()
    out = dict(phase='v4-k256-prep line C (prerequisite 3), development data only; DRAFT: not frozen, not registered',
               d9_report=str(d9p.relative_to(ROOT) if d9p.is_relative_to(ROOT) else d9p) if d9 else 'missing (line D stopped at D8)',
               thr_C256_audio_DEV=thrC, policy_C256_audio_DEV=policy,
               thr_policy_C256_DEV_all_conventions=tp, bootstrap=dict(B=B, seed=SEED, units='(set, gid)', strata='set'))
    T1 = top1_section(P, H)
    out['roles'] = T1
    dr1 = T1['r1']['paired']['C256-v3_32']['exact']['pooled']
    d3 = T1['3']['paired']['C256-v3_32']['exact']['pooled']
    out['delta_r1_minus_delta_3'] = {cv: joint_delta(P, H, cv) for cv in CONV}
    U1 = bool(dr1['d'] <= d3['d'] + 0.005)
    U2 = bool(not (dr1['d'] > 0 and d3['d'] <= 0))
    out['usability'] = dict(delta_r1=dr1, delta_3=d3, U1=U1, U2=U2, usable=bool(U1 and U2),
                            note='point estimates; with about 490 roles of each kind and about 1% changing, the rule can '
                                 'catch only a gross overstatement (PLAN.md section 6)',
                            other_conventions={cv: dict(
                                delta_r1=T1['r1']['paired']['C256-v3_32'][cv]['pooled']['d'],
                                delta_3=T1['3']['paired']['C256-v3_32'][cv]['pooled']['d']) for cv in ('lsf', 'audio')})
    b = d9['decisions']['b256'] if d9 else None
    out['proxy_real_vs_synthetic'] = None if b is None else dict(
        dev_C256_minus_A_exact=b['exact'], dev_C256_minus_A_audio=b['audio'], dev_mcnemar_exact=b['mcnemar_exact'],
        synthetic_delta_r1_exact=dr1, synthetic_delta_3_exact=d3,
        note='descriptive: DEV C256 is the cross-capture refit, the synthetic C256 the both-capture fit (D8)')
    out['acceptance'] = acc_section(P, H, thrC)
    G = guards(P, H, T1, thrC)
    out['guards'] = G
    m3 = sel(P, 'n', 3)
    fC, lC = int(T1['3']['paired']['C256-v3_32']['exact']['pooled']['fixed']), int(T1['3']['paired']['C256-v3_32']['exact']['pooled']['lost'])
    out['power_inputs'] = dict(f_C=fC, l_C=lC, role3_roles=int(m3.sum()), p_f=min(0.00713, fC/491), p_l=max(0.00102, lC/491),
                               note='PLAN.md section 7 design rates; the power computation itself is job P (prerequisite 4)')
    if '--no-listen' not in sys.argv and thrC is not None:
        out['estoi'] = listen_section(thrC, policy)
    elif '--no-listen' not in sys.argv and (PC/'listen/am02-k256-c256-t0p7/segments.npz').exists():
        out['estoi_descriptive_t0p7'] = listen_section(0.7, 'solver_p_g', 'k256-c256-t0p7')
        out['estoi_descriptive_t0p7']['note'] = ('D9 missing: C256 at v3\'s threshold 0.7 with v3\'s policy solver_p_g, not '
                                                 'PLAN.md\'s k256-c256 run (DEV threshold and policy); descriptive, for the '
                                                 'per-block SD of section 7')
    # descriptive: the usability rule applied to the secondary variants (not a decision)
    out['usability_secondary_descriptive'] = {}
    for b_ in ('v3_64', 'B256'):
        x1 = T1['r1']['paired'][f'{b_}-v3_32']['exact']['pooled']
        x3 = T1['3']['paired'][f'{b_}-v3_32']['exact']['pooled']
        out['usability_secondary_descriptive'][b_] = dict(
            delta_r1=x1['d'], delta_3=x3['d'], fixed_lost_r1=(x1['fixed'], x1['lost']), fixed_lost_3=(x3['fixed'], x3['lost']),
            U1=bool(x1['d'] <= x3['d'] + 0.005), U2=bool(not (x1['d'] > 0 and x3['d'] <= 0)))
    out['summary'] = dict(
        delta_r1=fmt(dr1), delta_3=fmt(d3), delta_2=fmt(T1['2']['paired']['C256-v3_32']['exact']['pooled']),
        delta_r1_minus_delta_3=fmt(out['delta_r1_minus_delta_3']['exact']),
        fixed_lost=dict(r1=(dr1['fixed'], dr1['lost']), role3=(d3['fixed'], d3['lost']),
                        role2=(G['G2']['fixed'], G['G2']['lost'])),
        U1=U1, U2=U2, usable=bool(U1 and U2), G1=G['G1']['pass_'], G2=G['G2']['pass_'], G3=G['G3']['pass_'],
        G4=G['G4']['pass_'],
        guards_pass=(None if any(G[k]['pass_'] is None for k in ('G1', 'G2', 'G3', 'G4')) and
                     all(G[k]['pass_'] is not False for k in ('G1', 'G2', 'G3', 'G4'))
                     else bool(all(G[k]['pass_'] for k in ('G1', 'G2', 'G3', 'G4')))),
        f_C=fC, l_C=lC)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(AN.jsonable(out), indent=1))
    print(json.dumps(AN.jsonable(out['summary']), indent=1))


if __name__ == '__main__':
    main()
