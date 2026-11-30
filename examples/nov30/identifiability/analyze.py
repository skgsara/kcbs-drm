"""Apply the A2 controls and decision rules registered in protocol.md to a finished scoring run.

    python analyze.py FULL_DIR OUT.json [--params A.npz B.npz ...] [--a1 ../byte-sensitivity/impulse-analysis.json]

FULL_DIR holds oracle.py's items.npz, summary.json, fit.json and confusability.json. The params shards are
params_bridge/score.py outputs for the same items (key: source, group, role, j, condition); params' log-probability
over mask values m maps to oracle candidate d as logp[mask_true ^ d], because candidate d XORs the true byte by d.

Scores compared: the four components, the registered combined logit, and params.

Precision. oracle.py ranked float32 scores in memory but stores per-frame components as float16. The registered
null control and the combined/prior joint figures are therefore taken from summary.json (float32); the per-item
recomputation here is checked against it cell by cell, and every joint figure is reported as a bracket: lower
(truth above every other candidate by more than the float16 rounding bound, so certainly strict in float32) and
upper (truth not below the best other candidate by more than that bound, so possibly strict). Exact ties never count
as rank 1. A decision is reported only if both ends of the bracket give the same outcome.

Census weighting. Each item (or group) is weighted by the mean, over its frames, of census share / eval share of the
frame's mode family, with the eval shares computed on exactly the rows being averaged.

"Best score" for the decision rules is the single score with the highest census-weighted all-27 rate at L0 on the
groups that every score covers (one score for every byte). Choosing it on the eval items is a small optimistic
selection over six options; the L2 clause then uses that same score.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oracle import HIDDEN, SCORES, combined, core_family, mode_family, tie_rank, tie_top1  # noqa: E402

CENSUS = {'TCX20/SWB': 34.7, 'HQ/SWB': 26.5, 'SWB GEN TBE': 16.1, 'SWB INA(GSC)': 9.9, 'SWB VOI TBE': 9.1,
          'SWB TRA': 3.1, 'SWB AUD(GSC)': 0.5}
UNIFORM_LOG2_RANK = float(np.log2(np.arange(1, 257)).mean())   # 6.578
ALL_SCORES = SCORES + ('combined', 'params')
HIDDEN_SET = set(HIDDEN)


def r3(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 3)


def ulp16(x):
    """float16 spacing at magnitude x (elementwise)."""
    x = np.maximum(np.abs(x), 2.0 ** -14)
    return 2.0 ** (np.floor(np.log2(x)) - 10)


def load_items(full):
    z = np.load(Path(full) / 'items.npz')
    meta = [json.loads(m) for m in z['meta']]
    pf = {k: z[f'pf_{k}'] for k in SCORES}   # load each array once: z[...] re-reads the whole array on every access
    esr = z['esr']
    items = []
    for i, m in enumerate(meta):
        m['per_frame'] = {k: pf[k][i].astype(np.float32) for k in SCORES}
        m['esr'] = esr[i].copy()               # a copy, so no item keeps the full array alive
        m['families'] = [mode_family(int(x)) for x in m['modes']]
        items.append(m)
    return items


def load_params(paths):
    rows = {}
    for p in paths or []:
        d = np.load(p)
        for k in range(len(d['logp'])):
            key = (str(d['source'][k]), int(d['group'][k]), int(d['role'][k]), int(d['j'][k]), str(d['condition'][k]))
            rows[key] = (d['logp'][k].astype(np.float64), int(d['mask_true'][k]))
    return rows


def item_scores(it, weights, params):
    """Totals per score and a rounding tolerance per score (0 where the score is stored exactly)."""
    t, eps = {}, {}
    for k in SCORES:
        pf = it['per_frame'][k].astype(np.float64)
        t[k] = pf.sum(axis=1)
        # bound on |float16 sum - float32 sum|; flags are small integers, exact in float16
        eps[k] = 0.0 if k == 'flags' else float(0.5 * ulp16(np.abs(pf).max(axis=0)).sum())
    t['combined'] = combined(it, weights)
    w = np.asarray(weights.get(core_family(it['family']), weights['ALL']))
    eps['combined'] = float(sum(abs(w[i]) * eps[k] / (t[k].std() if t[k].std() > 0 else np.inf)
                                for i, k in enumerate(SCORES)))
    key = (it['source'], it['group'], it['role'], it['j'], it['cond'])
    if key in params:
        logp, mt = params[key]
        t['params'] = logp[mt ^ np.arange(256)]
        eps['params'] = 0.0
    return t, eps


def strict_top(s):
    return bool((s[1:] < s[0]).all())


def bracket_top(s, eps):
    """(lower, upper): truth is certainly / possibly strictly above every other candidate in the float32 scores,
    given float16 rounding of at most eps per total. With eps = 0 both equal the strict test; exact ties never count."""
    gap = float(s[0] - s[1:].max())
    return gap > 2 * eps, gap > -2 * eps if eps > 0 else gap > 0


def importance(rows):
    """Census importance per family from the frames of exactly these rows, plus coverage diagnostics."""
    n = defaultdict(int)
    for r in rows:
        for f in r['families']:
            n[f] += 1
    tot = sum(n.values())
    present = {f for f in n if f in CENSUS}
    cen = sum(CENSUS[f] for f in present)
    imp = {f: (CENSUS[f] / cen) / (n[f] / tot) for f in present} if cen else {}
    diag = dict(census_share_represented=r3(cen / sum(CENSUS.values())),
                eval_frame_share_weight0=r3(sum(v for f, v in n.items() if f not in CENSUS) / tot) if tot else None)
    return imp, diag


def wmean(vals):
    v = np.array([x for x, _ in vals], float)
    w = np.array([w for _, w in vals], float)
    return float((v * w).sum() / w.sum()) if len(w) and w.sum() > 0 else float('nan')


def ess(vals):
    w = np.array([w for _, w in vals], float)
    return float(w.sum() ** 2 / (w ** 2).sum()) if len(w) and (w ** 2).sum() > 0 else 0.0


def bootstrap_ci(per_source, n=2000, seed=20261130):
    """per_source: source -> list of (value, weight). Resample sources with replacement; weighted mean per draw."""
    rng = np.random.default_rng(seed)
    srcs = sorted(per_source)
    out = []
    for _ in range(n):
        vals = [v for i in rng.choice(len(srcs), len(srcs)) for v in per_source[srcs[i]]]
        m = wmean(vals)
        if not np.isnan(m):
            out.append(m)
    return [r3(np.percentile(out, 2.5)), r3(np.percentile(out, 97.5))] if out else None


def weighted_block(rows, value):
    """Census-weighted mean of value(row) with per-subset importance, raw mean, ESS and a source-bootstrap CI."""
    if not rows:
        return dict(n=0)
    imp, diag = importance(rows)
    vals, per_src = [], defaultdict(list)
    for r in rows:
        w = float(np.mean([imp.get(f, 0.0) for f in r['families']]))
        vals.append((value(r), w))
        per_src[r['source']].append((value(r), w))
    m = wmean(vals)
    return dict(n=len(rows), raw=r3(np.mean([x for x, _ in vals])), census=r3(m), census_unrounded=None if np.isnan(m) else m,
                ess=r3(ess(vals)), ci95_source_bootstrap=bootstrap_ci(per_src), **diag)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('full')
    ap.add_argument('out')
    ap.add_argument('--params', nargs='*', default=[])
    ap.add_argument('--a1', default=str(Path(__file__).resolve().parents[1] / 'byte-sensitivity/impulse-analysis.json'))
    a = ap.parse_args()
    full = Path(a.full)
    summary = json.loads((full / 'summary.json').read_text())
    weights = summary['weights']
    items = load_items(full)
    params = load_params(a.params)
    rep = dict(items=len(items), params_shards=a.params, uniform_mean_log2_rank=round(UNIFORM_LOG2_RANK, 3))

    # ---------------------------------------------------------------- per-item scoring
    rows, null_rows, planted_bad = [], [], 0
    for it in items:
        s, eps = item_scores(it, weights, params)
        ta = -it['esr'].astype(np.float64)       # planted control: truth_audio = -ESR against the truth decode (float32)
        if abs(tie_top1(ta) - 1.0 / (1 + it['identical'])) > 1e-9:
            planted_bad += 1
        if it['null']:
            null_rows.append(dict(cond=it['cond'], top1=tie_top1(s['prior']), log2rank=np.log2(tie_rank(s['prior']))))
            continue
        fam = it['family'] if it['family_share'] >= 0.6 else 'mixed'
        rows.append(dict(source=it['source'], group=it['group'], role=it['role'], j=it['j'], cond=it['cond'], family=fam,
                         families=it['families'], equivalent=it['equivalent'], identical=it['identical'],
                         top1={k: tie_top1(v) for k, v in s.items()},
                         log2rank={k: float(np.log2(tie_rank(v))) for k, v in s.items()},
                         strict={k: strict_top(v) for k, v in s.items()},
                         lower={k: bracket_top(v, eps[k])[0] for k, v in s.items()},
                         upper={k: bracket_top(v, eps[k])[1] for k, v in s.items()},
                         wrong_better=float((it['esr'][1:] < it['esr_conceal']).mean())))
    rep['params_items_matched'] = sum('params' in r['top1'] for r in rows)

    # ---------------------------------------------------------------- controls (float32 values from summary.json)
    nl = summary['table'].get('NULL|L0')
    nl0_here = [r for r in null_rows if r['cond'] == 'L0']
    if nl:
        top1, lr = nl['prior']['top1'], nl['prior']['mean_log2_rank']
        null = dict(items=nl['items'], prior_top1=top1, prior_mean_log2_rank=lr,
                    top1_hits_float16_recount=int(sum(r['top1'] > 0 for r in nl0_here)),
                    float16_recount=dict(top1=r3(np.mean([r['top1'] for r in nl0_here])) if nl0_here else None,
                                         mean_log2_rank=r3(np.mean([r['log2rank'] for r in nl0_here])) if nl0_here else None),
                    chance_of_failing_by_one_hit=r3(1 - (255 / 256) ** nl['items']),
                    note='summary.json rounds top-1 to 3 d.p. and log2 rank to 2 d.p.; the gate uses those values')
        null['pass'] = bool(abs(lr - UNIFORM_LOG2_RANK) <= 0.5 and top1 <= 0.02)
    else:
        null = dict(items=0, reason='no null items', **{'pass': False})
    planted = dict(items=len(items), failures=planted_bad, passed=planted_bad == 0)
    rep['controls'] = dict(null=null, planted=planted)

    # ---------------------------------------------------------------- per-cell table (family, j, cond)
    cells = defaultdict(list)
    for r in rows:
        cells[(r['family'], r['j'], r['cond'])].append(r)
    table, mismatches = {}, []
    for (fam, j, cond), rs in sorted(cells.items(), key=lambda kv: str(kv[0])):
        srcs = {r['source'] for r in rs}
        key = f'{fam}|{j}|{cond}'
        row = dict(items=len(rs), sources=len(srcs), evaluable=bool(len(rs) >= 30 and len(srcs) >= 3))
        ref = summary['table'].get(key, {})
        for k in ALL_SCORES:
            v = [r for r in rs if k in r['top1']]
            if not v:
                continue
            row[k] = dict(n=len(v), top1=r3(np.mean([r['top1'][k] for r in v])),
                          mean_log2_rank=round(float(np.mean([r['log2rank'][k] for r in v])), 2))
            if k in ref and abs(ref[k]['top1'] - row[k]['top1']) > 0.0015:
                mismatches.append(dict(cell=key, score=k, summary_float32=ref[k]['top1'], here_float16=row[k]['top1']))
            if k in ref:
                row[k]['top1_float32'] = ref[k]['top1']
        row['equivalent_median'] = float(np.median([r['equivalent'] for r in rs]))
        row['wrong_better_than_conceal_median'] = r3(np.median([r['wrong_better'] for r in rs]))
        row['best_combined_wrong_minus_conceal_db_median'] = ref.get('best_scoring_wrong_minus_conceal_db_median')
        table[key] = row
    rep['cells'] = table
    rep['float16_vs_float32_cell_top1_mismatches'] = dict(count=len(mismatches), of=sum(
        1 for c in table.values() for k in SCORES + ('combined',) if k in c), list=mismatches)

    # ---------------------------------------------------------------- hidden-byte top-1
    hid = {}
    for cond in ('L0', 'L1', 'L2'):
        hid[cond] = {}
        for k in ALL_SCORES:
            v = [r for r in rows if r['cond'] == cond and (r['role'], r['j']) in HIDDEN_SET and k in r['top1']]
            if v:
                hid[cond][k] = weighted_block(v, lambda r, k=k: r['top1'][k])
    rep['hidden_27_top1'] = hid

    # ---------------------------------------------------------------- joint metrics
    by_group = defaultdict(dict)
    for r in rows:
        by_group[(r['source'], r['group'], r['cond'])][(r['role'], r['j'])] = r

    def complete(d, keys, k):
        return all(x in d and k in d[x]['strict'] for x in keys)

    common27 = {c: {g for g, d in by_group.items() if g[2] == c and all(complete(d, HIDDEN, k) for k in ALL_SCORES)}
                for c in ('L0', 'L1', 'L2')}
    joint = {}
    for cond in ('L0', 'L1', 'L2'):
        joint[cond] = {}
        for k in ALL_SCORES:
            res = {}
            for mode in ('lower', 'upper'):
                g27 = [dict(source=g[0], families=[f for h in HIDDEN for f in d[h]['families']],
                            v=float(all(d[h][mode][k] for h in HIDDEN)), n=sum(d[h][mode][k] for h in HIDDEN), key=g)
                       for g, d in by_group.items() if g[2] == cond and complete(d, HIDDEN, k)]
                r11 = [dict(source=g[0], families=[f for jj in range(11) for f in d[(role, jj)]['families']],
                            v=float(all(d[(role, jj)][mode][k] for jj in range(11))))
                       for g, d in by_group.items() if g[2] == cond
                       for role in range(4) if complete(d, [(role, jj) for jj in range(11)], k)]
                res[mode] = dict(
                    all27=weighted_block(g27, lambda r: r['v']),
                    all27_on_common_groups=weighted_block([x for x in g27 if x['key'] in common27[cond]], lambda r: r['v']),
                    hidden_bytes_at_rank1_median=float(np.median([x['n'] for x in g27])) if g27 else None,
                    hidden_bytes_at_rank1_max=int(max(x['n'] for x in g27)) if g27 else None,
                    all11=weighted_block(r11, lambda r: r['v']))
            joint[cond][k] = res
    rep['joint'] = joint
    rep['common_all27_groups'] = {c: len(v) for c, v in common27.items()}
    rep['joint_check_vs_summary_json'] = {c: dict(
        summary_combined=summary['joint'][c], here_combined_lower_raw=dict(
            all27=joint[c]['combined']['lower']['all27'].get('raw'), all11=joint[c]['combined']['lower']['all11'].get('raw')),
        summary_prior=summary['joint_prior'][c], here_prior_lower_raw=dict(
            all27=joint[c]['prior']['lower']['all27'].get('raw'), all11=joint[c]['prior']['lower']['all11'].get('raw')))
        for c in ('L0', 'L1', 'L2')}

    # ---------------------------------------------------------------- confusability and equivalence by family
    conf = json.loads((full / 'confusability.json').read_text()) if (full / 'confusability.json').exists() else {}
    fam_conf = {}
    for fam in CENSUS:
        js = [conf[f'{fam}|{j}'] for j in range(11) if f'{fam}|{j}' in conf]
        if not js:
            continue
        eq = [table[f'{fam}|{j}|L0']['equivalent_median'] for j in range(11)
              if f'{fam}|{j}|L0' in table and table[f'{fam}|{j}|L0']['evaluable']]
        fam_conf[fam] = dict(census=CENSUS[fam], roles=js[0]['roles'], enough_roles=js[0]['roles'] >= 30,
                             min_D_median_over_j=r3(np.median([x['min_D_median'] for x in js])),
                             bytes_with_min_D_below_1=int(sum(x['min_D_median'] < 1 for x in js)),
                             equivalent_median_over_evaluable_j=float(np.median(eq)) if eq else None)
    rep['confusability_by_family'] = dict(aggregation='median over the 11 byte positions j of the per-(family, j) '
                                                      'median min-D; equivalence from evaluable L0 cells only', families=fam_conf)

    # ---------------------------------------------------------------- decision rules
    def all27_of(cond, k, mode, common=True):
        b = joint[cond][k][mode]['all27_on_common_groups' if common else 'all27']
        return b.get('census_unrounded')

    def l2_all11(k, mode):
        return joint['L2'][k][mode]['all11'].get('census_unrounded')

    def flagged(f):
        return f['min_D_median_over_j'] < 1 or (f['equivalent_median_over_evaluable_j'] or 0) >= 1
    cover = sum(f['census'] for f in fam_conf.values() if f['enough_roles'] and flagged(f))
    cover_strict = sum(f['census'] for f in fam_conf.values() if f['enough_roles'] and f['bytes_with_min_D_below_1'] == 11)

    decisions = {}
    for mode in ('lower', 'upper'):
        cands = [k for k in ALL_SCORES if all27_of('L0', k, mode) is not None]
        best = max(cands, key=lambda k: (all27_of('L0', k, mode),
                                         hid['L0'].get(k, {}).get('census_unrounded') or 0)) if cands else None
        a27 = all27_of('L0', best, mode) if best else None
        l2 = l2_all11(best, mode) if best else None
        l2_note = None
        if best and l2 is None:
            l2, l2_note = l2_all11('combined', mode), f'{best} has no L2 all-11 figure; the combined score is used'
        retire = a27 is not None and a27 < 0.05 and cover >= 25
        keep = a27 is not None and l2 is not None and a27 > 0.5 and l2 > 0.3
        decisions[mode] = dict(best_score_L0=best, all27_L0_census_common_groups=r3(a27),
                               all27_L0_census_all_groups={k: r3(all27_of('L0', k, mode, False)) for k in ALL_SCORES},
                               L2_all11_census_of_best=r3(l2), L2_note=l2_note,
                               L2_all11_census_max_over_scores_sensitivity=r3(max(
                                   (l2_all11(k, mode) for k in ALL_SCORES if l2_all11(k, mode) is not None), default=None)),
                               outcome='retire' if retire else ('keep' if keep else 'in_between'))
    sanity_scores = {k: v.get('raw') for k, v in hid['L1'].items()}
    sanity_pass = bool(sanity_scores) and max(v for v in sanity_scores.values() if v is not None) >= 0.219
    p1 = hid['L1'].get('params', {})
    ungated = decisions['lower']['outcome'] if decisions['lower']['outcome'] == decisions['upper']['outcome'] \
        else 'undetermined (lower and upper brackets disagree)'
    if not null['pass']:
        outcome = 'withdrawn (null control failed)'
    elif not planted['passed']:
        outcome = 'withdrawn (planted control failed)'
    elif not sanity_pass:
        outcome = 'scores inadequate: no ceiling statement'
    else:
        outcome = ungated
    rep['decision'] = dict(
        outcome=outcome, ungated_outcome=ungated, by_bracket=decisions,
        census_share_of_families_with_invariant_directions_or_equivalents=round(cover, 1),
        census_share_with_min_D_below_1_at_all_11_bytes=round(cover_strict, 1),
        sanity_L1_hidden_top1_raw=sanity_scores, sanity_pass=sanity_pass,
        sanity_params_L1_hidden=dict(top1=p1.get('raw'), n=p1.get('n'),
                                     reaches_0_219=bool(p1.get('raw') is not None and p1['raw'] >= 0.219)),
        selection_note='best of six single scores chosen on these items, on the groups every score covers (optimistic); '
                       'the L2 clause uses the same score')

    # ---------------------------------------------------------------- A1 x A2 cross table
    a1 = json.loads(Path(a.a1).read_text())['families'] if Path(a.a1).exists() else {}
    cross = {}
    for fam in CENSUS:
        for j in range(11):
            c0, c1, c2 = (table.get(f'{fam}|{j}|{c}') for c in ('L0', 'L1', 'L2'))
            if not c0:
                continue

            def best_of(c):
                if not c:
                    return None, None
                ks = [k for k in ('acoustic', 'combined', 'params', 'prior', 'diag', 'flags') if k in c]
                k = max(ks, key=lambda k: c[k].get('top1_float32', c[k]['top1']))
                return k, c[k].get('top1_float32', c[k]['top1'])
            b0, b1, b2 = best_of(c0), best_of(c1), best_of(c2)
            cross[f'{fam}|{j}'] = dict(
                a1_tier=a1.get(fam, {}).get('bytes', {}).get(str(j), {}).get('tier'),
                a1_median_eerf=a1.get(fam, {}).get('bytes', {}).get(str(j), {}).get('median_eerf_wrong'),
                items_L0=c0['items'], sources=c0['sources'], evaluable=c0['evaluable'],
                L0_best=b0[0], L0_best_top1=b0[1], L1_best=b1[0], L1_best_top1=b1[1], L2_best=b2[0], L2_best_top1=b2[1],
                L1_combined_top1=c1.get('combined', {}).get('top1_float32') if c1 else None,
                L1_params_top1=c1.get('params', {}).get('top1') if c1 else None,
                equivalent_median=c0['equivalent_median'])
    rep['a1_x_a2'] = cross
    Path(a.out).write_text(json.dumps(rep, indent=1))
    print(json.dumps(dict(controls=rep['controls'], decision=rep['decision'], joint_check=rep['joint_check_vs_summary_json'],
                          params_items_matched=rep['params_items_matched'],
                          float16_mismatches=rep['float16_vs_float32_cell_top1_mismatches']['count'],
                          common_groups=rep['common_all27_groups']), indent=1))


if __name__ == '__main__':
    main()
