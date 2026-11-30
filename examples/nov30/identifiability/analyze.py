"""Apply the A2 controls and decision rules registered in protocol.md to a finished scoring run.

    python analyze.py FULL_DIR OUT.json [--params A.npz B.npz ...] [--a1 ../byte-sensitivity/impulse-analysis.json]

FULL_DIR holds oracle.py's items.npz, summary.json, fit.json and confusability.json. The params shards are
params_bridge/score.py outputs for the same items (key: source, group, role, j, condition); params' log-probability
over mask values m maps to oracle candidate d as logp[mask_true ^ d], because candidate d XORs the true byte by d.

Scores compared: the four components, the registered combined logit, and params. "Best score" for the decision
rules is the single score with the highest census-weighted all-27 rate at L0 (one score for every byte; choosing it
on the eval items is a small optimistic selection over six options, disclosed in the output).
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oracle import HIDDEN, SCORES, combined, mode_family, tie_rank, tie_top1  # noqa: E402

CENSUS = {'TCX20/SWB': 34.7, 'HQ/SWB': 26.5, 'SWB GEN TBE': 16.1, 'SWB INA(GSC)': 9.9, 'SWB VOI TBE': 9.1,
          'SWB TRA': 3.1, 'SWB AUD(GSC)': 0.5}
UNIFORM_LOG2_RANK = float(np.log2(np.arange(1, 257)).mean())   # 6.578
ALL_SCORES = SCORES + ('combined', 'params')


def mode_family_of(m):
    return mode_family(int(m))


def load_items(full):
    z = np.load(Path(full) / 'items.npz')
    meta = [json.loads(m) for m in z['meta']]
    items = []
    for i, m in enumerate(meta):
        m['per_frame'] = {k: z[f'pf_{k}'][i].astype(np.float32) for k in SCORES}
        m['esr'] = z['esr'][i]
        m['modes'] = np.asarray(m['modes'])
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
    t = {k: it['per_frame'][k].sum(axis=1).astype(np.float64) for k in SCORES}
    t['combined'] = combined(it, weights)
    key = (it['source'], it['group'], it['role'], it['j'], it['cond'])
    if key in params:
        logp, mt = params[key]
        t['params'] = logp[mt ^ np.arange(256)]
    return t


def strict_top(s):
    return bool((s[1:] < s[0]).all())


def bootstrap_ci(per_source_vals, stat, n=2000, seed=20261130):
    """per_source_vals: dict source -> list of (value, weight). Resample sources with replacement."""
    rng = np.random.default_rng(seed)
    srcs = sorted(per_source_vals)
    out = []
    for _ in range(n):
        pick = rng.choice(len(srcs), len(srcs))
        vals = [v for i in pick for v in per_source_vals[srcs[i]]]
        if vals:
            out.append(stat(vals))
    return [round(float(np.percentile(out, 2.5)), 3), round(float(np.percentile(out, 97.5)), 3)] if out else None


def wmean(vals):
    v = np.array([x for x, _ in vals], float)
    w = np.array([w for _, w in vals], float)
    return float((v * w).sum() / w.sum()) if w.sum() else float('nan')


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
    rep = dict(items=len(items), params_items_matched=0, uniform_mean_log2_rank=round(UNIFORM_LOG2_RANK, 3))

    # ---------------------------------------------------------------- per-item scoring
    eval_frames = defaultdict(int)
    for it in items:
        if it['null']:
            continue
        for m in it['modes']:
            eval_frames[mode_family_of(m)] += 1
    tot = sum(eval_frames.values())
    census_tot = sum(CENSUS.values())
    imp = {f: (CENSUS[f] / census_tot) / (n / tot) for f, n in eval_frames.items() if f in CENSUS}
    rep['frame_family_share_eval'] = {f: round(n / tot, 3) for f, n in sorted(eval_frames.items())}
    rep['census_importance_weight'] = {f: round(w, 3) for f, w in sorted(imp.items())}

    rows = []   # one per non-null item
    planted_bad, null_rows = 0, []
    for it in items:
        s = item_scores(it, weights, params)
        # planted control: truth_audio = -ESR against the truth decode
        ta = -it['esr'].astype(np.float64)
        if abs(tie_top1(ta) - 1.0 / (1 + it['identical'])) > 1e-9:
            planted_bad += 1
        if it['null']:
            null_rows.append(dict(cond=it['cond'], top1=tie_top1(s['prior']), log2rank=np.log2(tie_rank(s['prior'])),
                                  source=it['source']))
            continue
        if 'params' in s:
            rep['params_items_matched'] += 1
        w = float(np.mean([imp.get(mode_family_of(m), 0.0) for m in it['modes']]))
        fam = it['family'] if it['family_share'] >= 0.6 else 'mixed'
        rows.append(dict(source=it['source'], group=it['group'], role=it['role'], j=it['j'], cond=it['cond'], family=fam,
                         weight=w, equivalent=it['equivalent'], identical=it['identical'],
                         top1={k: tie_top1(v) for k, v in s.items()},
                         log2rank={k: float(np.log2(tie_rank(v))) for k, v in s.items()},
                         strict={k: strict_top(v) for k, v in s.items()},
                         wrong_better=float((it['esr'][1:] < it['esr_conceal']).mean())))

    # ---------------------------------------------------------------- controls
    nl0 = [r for r in null_rows if r['cond'] == 'L0']
    null = dict(items=len(nl0), prior_top1=round(float(np.mean([r['top1'] for r in nl0])), 4) if nl0 else None,
                prior_mean_log2_rank=round(float(np.mean([r['log2rank'] for r in nl0])), 3) if nl0 else None)
    null['pass'] = bool(nl0 and abs(null['prior_mean_log2_rank'] - UNIFORM_LOG2_RANK) <= 0.5 and null['prior_top1'] <= 0.02)
    rep['controls'] = dict(null=null, planted=dict(items=len(items), failures=planted_bad, passed=planted_bad == 0))

    # ---------------------------------------------------------------- per-cell table (family, j, cond)
    cells = defaultdict(list)
    for r in rows:
        cells[(r['family'], r['j'], r['cond'])].append(r)
    table = {}
    for (fam, j, cond), rs in sorted(cells.items(), key=lambda kv: str(kv[0])):
        srcs = {r['source'] for r in rs}
        row = dict(items=len(rs), sources=len(srcs), evaluable=bool(len(rs) >= 30 and len(srcs) >= 3))
        for k in ALL_SCORES:
            v = [r for r in rs if k in r['top1']]
            if v:
                row[k] = dict(n=len(v), top1=round(float(np.mean([r['top1'][k] for r in v])), 3),
                              mean_log2_rank=round(float(np.mean([r['log2rank'][k] for r in v])), 2))
        row['equivalent_median'] = float(np.median([r['equivalent'] for r in rs]))
        row['wrong_better_than_conceal_median'] = round(float(np.median([r['wrong_better'] for r in rs])), 3)
        table[f'{fam}|{j}|{cond}'] = row
    rep['cells'] = table

    # ---------------------------------------------------------------- hidden-byte top-1, census weighted
    hidden_set = set(HIDDEN)
    hid = {}
    for cond in ('L0', 'L1', 'L2'):
        hid[cond] = {}
        for k in ALL_SCORES:
            v = [r for r in rows if r['cond'] == cond and (r['role'], r['j']) in hidden_set and k in r['top1']]
            if not v:
                continue
            per_src = defaultdict(list)
            for r in v:
                per_src[r['source']].append((r['top1'][k], r['weight']))
            hid[cond][k] = dict(n=len(v), top1_raw=round(float(np.mean([r['top1'][k] for r in v])), 3),
                                top1_census=round(wmean([(r['top1'][k], r['weight']) for r in v]), 3),
                                top1_census_ci95_source_bootstrap=bootstrap_ci(per_src, wmean))
    rep['hidden_27_top1'] = hid

    # ---------------------------------------------------------------- joint metrics
    by_group = defaultdict(dict)
    for r in rows:
        by_group[(r['source'], r['group'], r['cond'])][(r['role'], r['j'])] = r
    joint = {}
    for cond in ('L0', 'L1', 'L2'):
        joint[cond] = {}
        for k in ALL_SCORES:
            g27, r11 = defaultdict(list), defaultdict(list)
            for (src, g, c), d in by_group.items():
                if c != cond:
                    continue
                for role in range(4):
                    keys = [(role, j) for j in range(11)]
                    if all(x in d and k in d[x]['strict'] for x in keys):
                        w = float(np.mean([d[x]['weight'] for x in keys]))
                        r11[src].append((float(all(d[x]['strict'][k] for x in keys)), w))
                if all(h in d and k in d[h]['strict'] for h in HIDDEN):
                    w = float(np.mean([d[h]['weight'] for h in HIDDEN]))
                    g27[src].append((float(all(d[h]['strict'][k] for h in HIDDEN)), w))
                    # how many of the 27 are at strict rank 1
            allg = [v for vs in g27.values() for v in vs]
            allr = [v for vs in r11.values() for v in vs]
            n_correct = []
            for (src, g, c), d in by_group.items():
                if c == cond and all(h in d and k in d[h]['strict'] for h in HIDDEN):
                    n_correct.append(sum(d[h]['strict'][k] for h in HIDDEN))
            joint[cond][k] = dict(
                groups=len(allg), all27_raw=round(float(np.mean([x for x, _ in allg])), 3) if allg else None,
                all27_census=round(wmean(allg), 3) if allg else None,
                all27_ci95_source_bootstrap=bootstrap_ci(g27, wmean) if allg else None,
                hidden_bytes_strict_rank1_median=float(np.median(n_correct)) if n_correct else None,
                hidden_bytes_strict_rank1_max=int(max(n_correct)) if n_correct else None,
                role_cells=len(allr), all11_raw=round(float(np.mean([x for x, _ in allr])), 3) if allr else None,
                all11_census=round(wmean(allr), 3) if allr else None,
                all11_ci95_source_bootstrap=bootstrap_ci(r11, wmean) if allr else None)
    rep['joint'] = joint
    # consistency with oracle.py's own in-memory joint (float32) for the combined score
    rep['joint_check_vs_summary_json'] = {c: dict(summary=summary['joint'][c], here=dict(
        all27=joint[c]['combined']['all27_raw'], all11=joint[c]['combined']['all11_raw'])) for c in ('L0', 'L1', 'L2')}

    # ---------------------------------------------------------------- confusability and equivalence by family
    conf = json.loads((full / 'confusability.json').read_text()) if (full / 'confusability.json').exists() else {}
    fam_conf = {}
    for fam in CENSUS:
        js = [conf[f'{fam}|{j}'] for j in range(11) if f'{fam}|{j}' in conf]
        if not js:
            continue
        eq = [table[f'{fam}|{j}|L0']['equivalent_median'] for j in range(11) if f'{fam}|{j}|L0' in table]
        fam_conf[fam] = dict(census=CENSUS[fam],
                             min_D_median_over_j=round(float(np.median([x['min_D_median'] for x in js])), 3),
                             bytes_with_min_D_below_1=sum(x['min_D_median'] < 1 for x in js),
                             equivalent_median_over_j=float(np.median(eq)) if eq else None)
    rep['confusability_by_family'] = fam_conf

    # ---------------------------------------------------------------- decision rules
    best = max((k for k in ALL_SCORES if joint['L0'][k]['all27_census'] is not None),
               key=lambda k: (joint['L0'][k]['all27_census'], hid['L0'].get(k, {}).get('top1_census', 0)))
    all27 = joint['L0'][best]['all27_census']
    l2_all11 = max((joint['L2'][k]['all11_census'] or 0) for k in ALL_SCORES if joint['L2'][k]['all11_census'] is not None)
    invariant_cover = sum(v['census'] for v in fam_conf.values()
                          if v['min_D_median_over_j'] < 1 or (v['equivalent_median_over_j'] or 0) >= 1)
    retire = all27 < 0.05 and invariant_cover >= 25
    keep = all27 > 0.5 and l2_all11 > 0.3
    # sanity gate: an oracle score must reach the published non-oracle TH figure on the hidden bytes at L1
    sanity = {k: hid['L1'][k]['top1_raw'] for k in hid['L1']}
    rep['decision'] = dict(
        best_score_L0=best, selection_note='best of six single scores chosen on these items (optimistic)',
        all27_L0_census=all27, L2_all11_best_census=l2_all11,
        census_share_of_families_with_invariant_directions_or_equivalents=round(invariant_cover, 1),
        sanity_L1_hidden_top1=sanity, sanity_pass=bool(max(sanity.values()) >= 0.219),
        outcome='retire' if retire else ('keep' if keep else 'in_between'))

    # ---------------------------------------------------------------- A1 x A2 cross table
    a1 = json.loads(Path(a.a1).read_text())['families'] if Path(a.a1).exists() else {}
    cross = {}
    for fam in CENSUS:
        for j in range(11):
            c0, c1 = table.get(f'{fam}|{j}|L0'), table.get(f'{fam}|{j}|L1')
            if not c0:
                continue
            bestk0 = max((k for k in ALL_SCORES if k in c0), key=lambda k: c0[k]['top1'])
            bestk1 = max((k for k in ALL_SCORES if k in c1), key=lambda k: c1[k]['top1']) if c1 else None
            cross[f'{fam}|{j}'] = dict(
                a1_tier=a1.get(fam, {}).get('bytes', {}).get(str(j), {}).get('tier'),
                a1_median_eerf=a1.get(fam, {}).get('bytes', {}).get(str(j), {}).get('median_eerf_wrong'),
                items_L0=c0['items'], sources=c0['sources'], evaluable=c0['evaluable'],
                L0_best=bestk0, L0_best_top1=c0[bestk0]['top1'],
                L1_best=bestk1, L1_best_top1=c1[bestk1]['top1'] if c1 else None,
                L1_params_top1=c1.get('params', {}).get('top1') if c1 else None,
                equivalent_median=c0['equivalent_median'])
    rep['a1_x_a2'] = cross
    Path(a.out).write_text(json.dumps(rep, indent=1))
    print(json.dumps(dict(controls=rep['controls'], decision=rep['decision'], joint_check=rep['joint_check_vs_summary_json'],
                          params_items_matched=rep['params_items_matched']), indent=1))


if __name__ == '__main__':
    main()
