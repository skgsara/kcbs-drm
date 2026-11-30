"""Aggregate test1_beam.json and test2_invariant.json -> results/summary.json (+ print) and
results/tables.md (per-group tables).

    python3 summarize.py
"""
import json
from pathlib import Path

import numpy as np
from math import comb

HERE = Path(__file__).resolve().parent
R = HERE/'results'


def cp_interval(k, n, alpha=0.05):
    """Clopper-Pearson interval by bisection on the binomial CDF (no scipy)."""
    def cdf(x, p):
        return sum(comb(n, i) * p**i * (1 - p)**(n - i) for i in range(0, x + 1))
    def solve(f, lo=0.0, hi=1.0):
        for _ in range(60):
            mid = (lo + hi)/2
            if f(mid):
                lo = mid
            else:
                hi = mid
        return (lo + hi)/2
    lower = 0.0 if k == 0 else solve(lambda p: 1 - cdf(k - 1, p) < alpha/2)
    upper = 1.0 if k == n else solve(lambda p: cdf(k, p) > alpha/2)
    return [round(lower, 4), round(upper, 4)]


def rate(k, n):
    return dict(k=int(k), n=int(n), rate=round(k/n, 4) if n else None, ci95=cp_interval(int(k), int(n)) if n else None)


def test1():
    d = json.loads((R/'test1_beam.json').read_text())
    G = d['groups']
    n = len(G)
    out = dict(n_groups=n, beams=d['beams'])
    out['truth_paired_frames_env_end_gt104'] = dict(
        groups_with_any=int(sum(g['truth_paired_env_end_gt104'] > 0 for g in G)),
        frames=int(sum(g['truth_paired_env_end_gt104'] for g in G)),
        paired_frames=int(sum(g['n_paired'] for g in G)))
    out['truth_mad_full'] = dict(median=float(np.median([g['truth_mad_full'] for g in G])),
                                 min=float(min(g['truth_mad_full'] for g in G)),
                                 max=float(max(g['truth_mad_full'] for g in G)),
                                 gt_1p5=int(sum(g['truth_mad_full'] > 1.5 for g in G)))
    for key in ('exhaustive_p6p9_given_true_p0p3', 'exhaustive_p0p3_given_true_p6p9'):
        e = [g[key] for g in G]
        ranks = [x['truth_rank'] for x in e]
        out[key] = dict(truth_valid=int(sum(x['truth_valid'] for x in e)),
                        rank1=rate(sum(r == 1 for r in ranks), n),
                        rank1_no_ties=int(sum(x['truth_rank'] == 1 and x['truth_ties'] == 0 for x in e)),
                        ranks=ranks,
                        distinct_envelopes_better=[x['distinct_envelopes_better'] for x in e],
                        same_envelope_as_truth=[x['same_envelope_as_truth'] for x in e],
                        margin_best_wrong_minus_truth=[None if x['best_wrong_score'] is None or x['truth_score'] is None
                                                       else round(x['best_wrong_score'] - x['truth_score'], 4) for x in e])
    for mode in ('exact', 'fill'):
        sib = {}
        for t in range(4):
            rows = [g['sibling'][mode][t] for g in G]
            sib['step%d' % t] = dict(truth_valid=int(sum(r['truth_valid'] for r in rows)),
                                     rank1=int(sum(r['truth_rank'] == 1 for r in rows)),
                                     rank1_no_ties=int(sum(r['truth_rank'] == 1 and r['truth_ties'] == 0 for r in rows)),
                                     median_valid=float(np.median([r['n_valid'] for r in rows])),
                                     median_scored=float(np.median([r['n_scored'] for r in rows])),
                                     ranks=[r['truth_rank'] for r in rows])
        out['sibling_' + mode] = sib
    for b in d['beams']:
        for mode in ('exact', 'fill'):
            bs = [next(x for x in g['beams'] if x['beam'] == b and x['mode'] == mode) for g in G]
            surv = [[s['survives'] for s in x['steps']] for x in bs]
            first_loss = []
            for g, x in zip(G, bs):
                for s in x['steps']:
                    if not s['survives']:
                        first_loss.append(dict(counter=g['counter'], step=s['step'],
                                               truth_valid=s.get('truth_valid'), truth_rank=s.get('truth_rank'),
                                               truth_ties=s.get('truth_ties'), n_valid=s['n_valid'],
                                               n_scored=s['n_scored']))
                        break
            final = [x['steps'][3] for x in bs]
            fin_rank = [s.get('truth_rank') if s.get('survives') else None for s in final]
            ok = [s for s in final if s.get('survives')]
            out['beam_%s_B%d' % (mode, b)] = dict(
                survives_all=rate(sum(all(v) for v in surv), n),
                survives_step=[int(sum(v[t] for v in surv)) for t in range(4)],
                final_rank1=rate(sum(r == 1 for r in fin_rank), n),
                final_ranks=fin_rank,
                final_rank1_same_envelope_ties=[s.get('candidates_same_envelope_as_truth') for s in final],
                mad_truth=[s.get('truth_score') for s in final],
                mad_best_wrong=[s.get('best_wrong_score') for s in final],
                truth_better_than_best_wrong=int(sum(1 for s in ok if s.get('best_wrong_score') is not None
                                                     and s['truth_score'] < s['best_wrong_score'])),
                first_loss=first_loss)
    return out


def test2():
    d = json.loads((R/'test2_invariant.json').read_text())
    G = d['groups']
    n = len(G)
    out = dict(n_groups=n, args=d['args'])
    out['truth_flag_free'] = int(sum(g['truth_flag_free'] for g in G))
    out['draw_flag_free_rate'] = dict(min=min(g['draw_flag_free_rate'] for g in G),
                                      median=float(np.median([g['draw_flag_free_rate'] for g in G])))
    out['ref_inv_nonzero_per_frame'] = dict(
        median=float(np.median([np.mean(g['ref']['ref_inv_nonzero']) for g in G])),
        min=float(min(np.mean(g['ref']['ref_inv_nonzero']) for g in G)),
        max=float(max(np.mean(g['ref']['ref_inv_nonzero']) for g in G)))
    out['truth_inv_nonzero_per_frame_median'] = float(np.median([g['truth_inv_nonzero_mean'] for g in G]))
    for p in ('pool_a', 'pool_b', 'pool_c', 'ctrl_pool_a', 'ctrl_pool_b', 'ctrl_pool_c'):
        if p not in G[0]:
            continue
        ranks = np.array([g[p]['truth_rank'] for g in G])
        sizes = np.array([g[p]['size'] for g in G])
        pct = (ranks - 1) / (sizes - 1)
        e = dict(sizes=dict(min=int(sizes.min()), median=float(np.median(sizes)), max=int(sizes.max())),
                 top1=rate((ranks == 1).sum(), n), top16=rate((ranks <= 16).sum(), n),
                 top32=rate((ranks <= 32).sum(), n), top100=rate((ranks <= 100).sum(), n),
                 median_rank=float(np.median(ranks)), mean_rank_percentile=round(float(pct.mean()), 4),
                 expected_top16_if_random=round(float(np.mean(16/sizes)), 4),
                 ranks=ranks.tolist(),
                 truth_zsum=dict(median=round(float(np.median([g[p]['truth_zsum'] for g in G])), 3),
                                 min=round(float(min(g[p]['truth_zsum'] for g in G)), 3),
                                 max=round(float(max(g[p]['truth_zsum'] for g in G)), 3)),
                 rank_hist={'1': int((ranks == 1).sum()), '2-16': int(((ranks >= 2) & (ranks <= 16)).sum()),
                            '17-32': int(((ranks >= 17) & (ranks <= 32)).sum()),
                            '33-100': int(((ranks >= 33) & (ranks <= 100)).sum()),
                            '101-500': int(((ranks >= 101) & (ranks <= 500)).sum()),
                            '>500': int((ranks > 500).sum())})
        for m in ('avg4', 'inv4', 'inv_both', 'hit'):
            r = np.array([g[p]['rank_' + m] for g in G])
            e['metric_' + m] = dict(top1=int((r == 1).sum()), top16=int((r <= 16).sum()), median_rank=float(np.median(r)),
                                    truth_z_median=round(float(np.median([g[p]['z_' + m] for g in G])), 3))
        out[p] = e
    # Spearman correlation of the pool-(a) rank with group features (no scipy)
    def rk(x):
        x = np.asarray(x, float)
        r = np.empty(len(x))
        r[np.argsort(x, kind='stable')] = np.arange(len(x))
        for v in np.unique(x):
            r[x == v] = r[x == v].mean()
        return r
    ra = [g['pool_a']['truth_rank'] for g in G]
    feats = dict(n_paired=[g['n_paired'] for g in G],
                 ref_inv_nonzero=[float(np.mean(g['ref']['ref_inv_nonzero'])) for g in G],
                 truth_inv_nonzero=[g['truth_inv_nonzero_mean'] for g in G])
    if (R/'test1_beam.json').exists():
        t1 = {g['counter']: g for g in json.loads((R/'test1_beam.json').read_text())['groups']}
        feats['envelope_mad_r0_r1'] = [t1[g['counter']]['truth_mad_full'] for g in G]
    out['spearman_rank_a_vs'] = {k: round(float(np.corrcoef(rk(ra), rk(v))[0, 1]), 3) for k, v in feats.items()}
    caps = {}
    for g in G:
        caps.setdefault(g['capture'], []).append(g['pool_a']['truth_rank'])
    out['rank_a_by_capture'] = {k: sorted(v) for k, v in caps.items()}
    return out


def main():
    s = {}
    if (R/'test1_beam.json').exists():
        s['test1'] = test1()
    if (R/'test2_invariant.json').exists():
        s['test2'] = test2()
    (R/'summary.json').write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))


def tables():
    """Markdown per-group tables -> results/tables.md"""
    lines = []
    if (R/'test1_beam.json').exists():
        d = json.loads((R/'test1_beam.json').read_text())
        lines += ['## Test 1 per group', '',
                  '| counter | capture | paired | env_end>104 | true MAD | fill B64 survive (p0,p3,p6,p9) | fill B64 final rank | best wrong MAD | exact B256 survive | exh (p6,p9) rank | exh (p0,p3) rank |',
                  '|---|---|---|---|---|---|---|---|---|---|---|']
        for g in d['groups']:
            fb = next(x for x in g['beams'] if x['mode'] == 'fill' and x['beam'] == 64)
            eb = next(x for x in g['beams'] if x['mode'] == 'exact' and x['beam'] == 256)
            s3 = fb['steps'][3]
            lines.append('| %d | %s | %d | %d | %.3f | %s | %s | %s | %s | %s | %s |' % (
                g['counter'], g['capture'], g['n_paired'], g['truth_paired_env_end_gt104'], g['truth_mad_full'],
                ''.join('1' if s['survives'] else '0' for s in fb['steps']),
                s3.get('truth_rank') if s3.get('survives') else '-',
                '%.3f' % s3['best_wrong_score'] if s3.get('survives') and s3.get('best_wrong_score') is not None else '-',
                ''.join('1' if s['survives'] else '0' for s in eb['steps']),
                g['exhaustive_p6p9_given_true_p0p3']['truth_rank'], g['exhaustive_p0p3_given_true_p6p9']['truth_rank']))
        lines.append('')
    if (R/'test2_invariant.json').exists():
        d = json.loads((R/'test2_invariant.json').read_text())
        lines += ['## Test 2 per group', '',
                  '| counter | capture | paired | ref inv nz/frame | rank (a) of 2001 | rank (b) of pool | rank (c) of 2001 | zsum (a) | ctrl rank (a) | ctrl rank (b) | ctrl rank (c) |',
                  '|---|---|---|---|---|---|---|---|---|---|---|']
        for g in d['groups']:
            lines.append('| %d | %s | %d | %.1f | %d | %d/%d | %s | %.2f | %d | %d | %s |' % (
                g['counter'], g['capture'], g['n_paired'], float(np.mean(g['ref']['ref_inv_nonzero'])),
                g['pool_a']['truth_rank'], g['pool_b']['truth_rank'], g['pool_b']['size'],
                g['pool_c']['truth_rank'] if 'pool_c' in g else '-', g['pool_a']['truth_zsum'],
                g['ctrl_pool_a']['truth_rank'], g['ctrl_pool_b']['truth_rank'],
                g['ctrl_pool_c']['truth_rank'] if 'ctrl_pool_c' in g else '-'))
        lines.append('')
    (R/'tables.md').write_text('\n'.join(lines))


if __name__ == '__main__':
    main()
    tables()
