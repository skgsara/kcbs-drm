"""Verifier: recompute the study's key numbers from its receipts (rows_*.json, plan_*.json, counts) with
independent code, and an independent block bootstrap (new seed) for the central CIs.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-value/verify/recompute.py

Reads only work/a3h2/tcx20-value/{results,cache} (derived files; no capture file is opened).
Writes work/a3h2/tcx20-value/verify/results/recompute.json.
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import numpy as np

V = Path(__file__).resolve().parent
S = V.parent
R = S / 'results'
CA = S / 'cache'
OUT = V / 'results'
PS = [0, 2, 5, 10, 25, 50, 75]
QS = [0, 2, 5, 10, 25, 50, 100]
EV = ['librosa-brahms', 'librosa-fishin', 'librosa-vibeace', 'nov27-programme', 'wangjaesan-02-seashore',
      'wjs-04-merry-laughter', 'wjs-07-wellside', 'wjs-10-return-voyage', 'wjs-13-cuckoos']
BC = ['nov25-0448+0457-3205-hik', 'nov25-1246-6140-merged']


def eqmap(v, curve, ps):
    y = np.maximum.accumulate(np.asarray(curve, float))
    return float(np.interp(v, y, ps)) if v <= y[-1] else float('inf')


def main():
    out = {}
    rows = json.loads((R / 'rows_main_eval.json').read_text())['rows']
    by = {}
    for r in rows:
        by.setdefault((r['source'], r['strategy']), []).append(r)
    eq = {}
    for s in EV:
        eq[s] = {}
        for m in ('lsd_lo', 'esr_db'):
            curve = [np.mean([r[m] for r in by[(s, f'erasure_{p}')]]) for p in PS]
            for (src, cond), rs in by.items():
                if src != s or cond.startswith('erasure_'):
                    continue
                if all(r['bit_identical_to_ref'] for r in rs):
                    v = 0.0
                else:
                    v = eqmap(float(np.mean([r[m] for r in rs])), curve, PS)
                eq[s].setdefault(cond, {})[m] = v
    med = lambda xs: float(np.median(xs))
    L = lambda c: [eq[s][c]['lsd_lo'] for s in EV]
    gain = lambda c: [eq[s]['conceal']['lsd_lo'] - eq[s][c]['lsd_lo'] for s in EV]
    cost = lambda f, x: [eq[s][f]['lsd_lo'] - eq[s][x]['lsd_lo'] for s in EV]
    share = lambda f, x: [(eq[s][f]['lsd_lo'] - eq[s][x]['lsd_lo']) / (eq[s]['conceal']['lsd_lo'] - eq[s][x]['lsd_lo']) for s in EV]
    i27 = EV.index('nov27-programme')
    ivb = EV.index('librosa-vibeace')

    def rng8(xs):
        o = [x for i, x in enumerate(xs) if i != i27]
        return [round(min(o), 2), round(max(o), 2)]
    k = {}
    k['conceal_eq_lsd'] = dict(median=med(L('conceal')), range=[min(L('conceal')), max(L('conceal'))])
    g = gain('tcx_exact_conceal')
    k['gain_tcx_exact_conceal'] = dict(median=med(g), range_8=rng8(g), nov27=g[i27], per_source=dict(zip(EV, g)))
    x = L('tcx_exact_conceal')
    k['tcx_exact_conceal_eq'] = dict(median=med(x), range_8=rng8(x), nov27=x[i27])
    x = L('tcx_role_k5')
    k['tcx_role_k5_eq'] = dict(median=med(x), range_8=rng8(x), nov27=x[i27])
    x = L('tcxhq_role_k5')
    k['tcxhq_role_k5_eq'] = dict(median=med(x), range_8=rng8(x), nov27=x[i27])
    k['gain_tcx_role_k5_median'] = med(gain('tcx_role_k5'))
    g1 = gain('r1_tcx_exact_conceal')
    k['gain_r1_tcx_exact_conceal'] = dict(median=med(g1), range=[min(g1), max(g1)])
    k['gain_r1_tcx_role_k5_median'] = med(gain('r1_tcx_role_k5'))
    k['r1_tcx_exact_conceal_eq_range'] = [min(L('r1_tcx_exact_conceal')), max(L('r1_tcx_exact_conceal'))]
    k['r1_tcx_role_k5_eq_range'] = [min(L('r1_tcx_role_k5')), max(L('r1_tcx_role_k5'))]
    for f, x0 in (('tcx_j10gate', 'tcx_exact_conceal'), ('tcx_j10rand', 'tcx_exact_conceal'),
                  ('tcx_j9j10gate', 'tcx_exact_conceal'), ('tcx_j9j10rand', 'tcx_exact_conceal'),
                  ('r1_tcx_j10gate', 'r1_tcx_exact_conceal'), ('tcx_role_k5_j10gate', 'tcx_role_k5'),
                  ('tcx_role_k5_j9j10gate', 'tcx_role_k5'), ('r1_tcx_role_k5_j10gate', 'r1_tcx_role_k5')):
        sh, c = share(f, x0), cost(f, x0)
        k[f'cost_{f}'] = dict(median_share=med(sh), share_range=[min(sh), max(sh)], median_points=med(c),
                              vibeace_points=c[ivb], vibeace_share=sh[ivb], points_range=[min(c), max(c)])
    k['whole_role_bonus_median'] = med([eq[s]['tcx_k5_conceal']['lsd_lo'] - eq[s]['tcx_role_k5']['lsd_lo'] for s in EV])
    # D3: 25% line
    d3 = {}
    for c in ('tcx_exact_conceal', 'tcx_j10gate', 'tcx_role_k5', 'tcx_role_k5_j10gate', 'r1_tcx_exact_conceal',
              'r1_tcx_role_k5', 'tcx_hq_exact_conceal', 'tcxhq_role_k5'):
        lsd = [s for s in EV if eq[s][c]['lsd_lo'] < 25]
        esr = [s for s in EV if eq[s][c]['esr_db'] < 25]
        d3[c] = dict(lsd=len(lsd), either=len(set(lsd) | set(esr)), not_reaching=sorted(set(EV) - set(lsd) - set(esr)))
    k['D3_point'] = d3
    out['main'] = k
    out['main_eq'] = eq
    # counts
    P = json.loads((R / 'plan_eval.json').read_text())['sources']
    hid = sum(P[s]['hidden_frames'] for s in EV)
    htc = sum(P[s]['hidden_tcx'] for s in EV)
    c = dict(pooled_tcx_share=htc / hid, hidden=hid, hidden_tcx=htc,
             tcx_share_per_source={s: P[s]['hidden_tcx_share'] for s in EV})
    for b, roles in (('j10', (1, 2)), ('j9', (1, 2, 3))):
        kk = sum(P[s]['gate_class'][f'{b}_role{r}']['pinned'] for s in EV for r in roles)
        nn = sum(P[s]['gate_class'][f'{b}_role{r}']['role_groups'] for s in EV for r in roles)
        c[f'{b}_pinned'] = [kk, nn]
    from scipy.stats import beta
    c['j10_pinned_cp_upper'] = float(beta.ppf(0.975, 1, c['j10_pinned'][1]))
    out['counts'] = c
    # Q4 point recompute
    q = {}
    for split, sids in (('eval', EV), ('bcast', BC)):
        rq = json.loads((R / f'rows_q4_{split}.json').read_text())['rows']
        for s in sids:
            rs = [r for r in rq if r['source'] == s]
            q[s] = {}
            for m in ('lsd_lo', 'esr_db'):
                curve = [np.mean([r[m] for r in rs if r['strategy'] == ('E' if qq == 0 else f'C_{qq}')]) for qq in QS]
                q[s].setdefault('curve', {})[m] = [round(float(v), 4) for v in curve]
                for arm in ('J10g', 'J10r', 'J10g_all', 'J9g', 'J9r'):
                    v = np.mean([r[m] for r in rs if r['strategy'] == arm])
                    q[s].setdefault(arm, {})[m] = eqmap(float(v), curve, QS)
    out['q4'] = q
    ev_j10 = [q[s]['J10g']['lsd_lo'] for s in EV]
    out['q4_summary'] = dict(syn_dev_median=med(ev_j10), syn_dev_range=[min(ev_j10), max(ev_j10)],
                             bcast={s: q[s]['J10g'] for s in BC})
    # independent block bootstrap (new seed) for the central CIs from per-window arrays
    rng = np.random.default_rng(777)
    boot = 1000
    bs = {}
    for s in ('nov27-programme', 'librosa-vibeace', 'wjs-13-cuckoos'):
        Z = dict(np.load(CA / f'pf_main_{s}.npz'))
        act = Z[f'{s}|active']
        blk = np.arange(len(act)) // 60
        nb = blk.max() + 1
        A = np.bincount(blk, weights=act.astype(float), minlength=nb)
        Cm = rng.multinomial(nb, np.full(nb, 1 / nb), size=boot).astype(float)

        def lsd(key):
            x = Z[f'{s}|{key}|lsd_lo'].astype(np.float64)
            return (Cm @ np.bincount(blk, weights=np.where(act, x, 0.0), minlength=nb)) / (Cm @ A)

        cal = [np.mean([lsd(f'erasure_{p}|{d}') for d in range(3)], 0) for p in PS]

        def eqb(cond, draws):
            v = np.mean([lsd(f'{cond}|{d}') for d in draws], 0)
            return np.array([eqmap(v[i], [cal[j][i] for j in range(len(PS))], PS) for i in range(boot)])
        e_c = eqb('conceal', [0])
        e_x = eqb('tcx_exact_conceal', [0])
        e_f = eqb('tcx_j10gate', range(5))
        e_rx = eqb('tcx_role_k5', [0])
        e_rf = eqb('tcx_role_k5_j10gate', range(5))
        pct = lambda a: [round(float(v), 3) for v in np.percentile(a, [2.5, 97.5])]
        bs[s] = dict(gain_tcx_exact_conceal=pct(e_c - e_x), cost_tcx_j10gate=pct(e_f - e_x),
                     share_tcx_j10gate=pct((e_f - e_x) / (e_c - e_x)),
                     share_tcx_role_k5_j10gate=pct((e_rf - e_rx) / (e_c - e_rx)),
                     tcx_exact_conceal=pct(e_x), tcx_role_k5=pct(e_rx),
                     note='blocks only + fixed calibration seeds mean (draws not resampled): narrower than the study CI is expected')
    out['bootstrap_newseed_blocks_only'] = bs
    (OUT / 'recompute.json').write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps(out['main'], indent=1, default=float)[:6000])
    print(json.dumps(out['counts'], indent=1, default=float))
    print(json.dumps(out['q4_summary'], indent=1, default=float))
    print(json.dumps(bs, indent=1))


if __name__ == '__main__':
    main()
