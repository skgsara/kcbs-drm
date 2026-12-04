#!/usr/bin/env python3
"""Q1 analysis of the hq-beam study (PLAN.md 4.7, 5.3, 7.1, 7.2): commit / abstain, out-of-fold thresholds, and the
two Q1 decision rules, from the per-role records of run_arm.py.

    PY=work/venv311/bin/python
    nice -n 19 $PY examples/dec04/hq-beam/q1-exact/analyse.py [--runs DIR] [--suffix -pilot] [--out FILE]

Inputs: DIR/{syn,dev}-{main,n1,n2}<suffix>.jsonl (default DIR = work/hq-beam/q1-exact/runs, no suffix).
Output: work/hq-beam/q1-exact/results.json (or --out). Light: reads JSON lines, plus one parse of the truth words
(eb.parse with j0..j3 known) for the per-frame identifiable-bit count.

Decision procedure for one role record (PLAN 4.7; BUILD.md "Decision procedure"):
  best      = the first candidate (score order) with g264 true. None -> abstain ('no_g264').
              best S = -inf -> abstain ('best_neginf').
  runner-up = the first g264 candidate after best whose sig differs from best's. None among the final 64 ->
              the margin is not defined from the records -> abstain ('no_runnerup'). (Sensitivity: Delta = +inf.)
  n_a       = n_anchored under the arm's anchors. 0 -> abstain ('n_a0').
  Delta     = (S_best - S_ru) / n_a  (+inf when S_ru = -inf).
  F         = best's F. None -> abstain ('F_none').
  commit    iff n_a >= 1, best exists, Delta >= tau_D and F <= tau_F.
Thresholds, per test fold, from the other (calibration) fold:
  tau_F     = 95th percentile (numpy linear interpolation) of truth.F over the calibration fold's main-arm roles
              with F defined.
  tau_D     = smallest value on the grid 0, 0.25, ..., 20 whose calibration-fold false-commit share meets the gate:
              G6: N1 false commits / N1 roles <= 0.05; G-both: that and N2 commits / N2 roles <= 0.05.
              No grid value -> nothing committed (tau_D = inf).
  N1 commit is false when not env_exact; every N2 commit is false.
Intervals: Clopper-Pearson, two-sided 95% (each "95% upper/lower bound" below is the end of that interval).
"""
import argparse
import json
import math
import pickle
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import beta

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))

WORK = ROOT/'work/hq-beam'
FOLDS = dict(dev=('dev0448', 'dev1246'), syn=('A', 'B'))
GRID = [0.25*i for i in range(81)]
ALPHA = 0.05
NULL_MAX = 0.05
FRAME_BINS = [(1, 1, '1'), (2, 2, '2'), (3, 4, '3-4'), (5, 9, '5-9'), (10, 15, '10-15')]
NA_BINS = [(0, 0, '0'), (1, 1, '1'), (2, 2, '2'), (3, 4, '3-4'), (5, 9, '5-9'), (10, 15, '10-15')]


def cp(k, n):
    """Clopper-Pearson two-sided 95% interval for k of n."""
    if n == 0:
        return [None, None]
    lo = 0.0 if k == 0 else float(beta.ppf(ALPHA/2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - ALPHA/2, k + 1, n - k))
    return [lo, hi]


def rate(k, n):
    return dict(k=int(k), n=int(n), rate=(k/n if n else None), ci95=cp(k, n))


def load(runs, s, arm, suffix):
    p = runs/f'{s}-{arm}{suffix}.jsonl'
    if not p.exists():
        return None
    return [json.loads(line) for line in open(p) if line.strip()]


def role_stat(r, ru_mode='abstain'):
    """best / runner-up statistics of one record; Delta None means abstain whatever tau_D."""
    c = r['cands']
    g = [i for i, x in enumerate(c) if x.get('g264')]
    out = dict(id=r['id'], fold=r['fold'], n_a=r['n_anchored'], n_frames=r['n_frames'], reason=None,
               delta=None, F=None, best=None, env_exact=False, key_exact=False, near_exact=False, err_db=None,
               top1_g264=bool(c and c[0].get('g264')))
    if out['n_a'] < 1:
        out['reason'] = 'n_a0'
        return out
    if not g:
        out['reason'] = 'no_g264'
        return out
    b = c[g[0]]
    out.update(best=g[0], env_exact=bool(b['env_exact']), key_exact=bool(b['key_exact']),
               j01_exact=(b['key'][:4] == r['truth']['key'][:4]),
               near_exact=bool(b['near_exact']), err_db=b['err_db'], F=b['F'])
    if not math.isfinite(b['S']):
        out['reason'] = 'best_neginf'
        return out
    ru = next((c[i] for i in g[1:] if c[i]['sig'] != b['sig']), None)
    if ru is None:
        if ru_mode == 'abstain':
            out['reason'] = 'no_runnerup'
            return out
        out['delta'] = math.inf
    else:
        out['delta'] = math.inf if not math.isfinite(ru['S']) else (b['S'] - ru['S'])/out['n_a']
    if b['F'] is None:
        out['reason'] = 'F_none'
        out['delta'] = None
        return out
    return out


def commits(stats, tau_d, tau_f):
    return [s for s in stats if s['delta'] is not None and s['delta'] >= tau_d and s['F'] <= tau_f]


def false_share(stats, arm, tau_d, tau_f):
    cm = commits(stats, tau_d, tau_f)
    k = len(cm) if arm == 'n2' else sum(not s['env_exact'] for s in cm)
    return k, len(stats)


def calibrate(main_cal, n1_cal, n2_cal):
    """main_cal: calibration-fold main records (truth F); n1_cal, n2_cal: role_stat dicts of the null arms."""
    tf = [r['truth']['F'] for r in main_cal if r['truth']['F'] is not None]
    tau_f = float(np.percentile(tf, 95)) if tf else -math.inf
    out = dict(tau_F=tau_f, n_truthF=len(tf))
    for gname in ('G6', 'Gboth'):
        tau_d, path = math.inf, []
        for t in GRID:
            k1, n1 = false_share(n1_cal, 'n1', t, tau_f)
            ok = n1 and k1/n1 <= NULL_MAX
            k2, n2 = (0, 0)
            if gname == 'Gboth':
                k2, n2 = false_share(n2_cal, 'n2', t, tau_f)
                ok = ok and n2 and k2/n2 <= NULL_MAX
            path.append((t, k1, n1, k2, n2))
            if ok:
                tau_d = t
                break
        out[gname] = dict(tau_D=tau_d, cal_n1=dict(k=path[-1][1], n=path[-1][2]),
                          cal_n2=(dict(k=path[-1][3], n=path[-1][4]) if gname == 'Gboth' else None),
                          cal_n1_at0=dict(k=path[0][1], n=path[0][2]),
                          cal_n2_at0=(dict(k=path[0][3], n=path[0][4]) if gname == 'Gboth' else None))
    return out


def group_of(rid):
    return rid.rsplit(':', 1)[0]


def summarize_commits(cm, by_frames=False):
    n = len(cm)
    e = sum(s['env_exact'] for s in cm)
    errs = [s['err_db'] for s in cm if s['err_db'] is not None]
    extra = {}
    if by_frames:
        grp = {}
        for s in cm:
            grp.setdefault(group_of(s['id']), []).append(s['env_exact'])
        extra['groups'] = dict(with_commit=len(grp), all_commits_exact=rate(sum(all(v) for v in grp.values()), len(grp)))
        extra['by_frames'] = {lab: rate(sum(s['env_exact'] for s in cm if lo <= s['n_frames'] <= hi),
                                        sum(lo <= s['n_frames'] <= hi for s in cm)) for lo, hi, lab in FRAME_BINS}
    return dict(committed=n, env_exact=rate(e, n), false_commit=rate(n - e, n), **extra,
                key_exact=rate(sum(s['key_exact'] for s in cm), n), near_exact=rate(sum(s['near_exact'] for s in cm), n),
                j01_exact=rate(sum(s.get('j01_exact', False) for s in cm), n),
                err_db_mean=(float(np.mean(errs)) if errs else None),
                err_db_mean_wrong=(float(np.mean([s['err_db'] for s in cm if not s['env_exact'] and
                                                  s['err_db'] is not None])) if n - e else None))


def evaluate(set_name, arms, cal_override=None, ru_mode='abstain'):
    """Out-of-fold evaluation of one set. cal_override: (main, n1, n2) records used to calibrate every fold."""
    st = {a: [role_stat(r, ru_mode) for r in arms[a]] for a in arms}
    res = dict(per_fold={}, pooled={})
    pooled = {g: dict(main=[], main_all=0, n1=[0, 0], n2=[0, 0], n3=[0, 0], n1a=0, n2a=0) for g in ('G6', 'Gboth')}
    for fold in FOLDS[set_name]:
        cal = [f for f in FOLDS[set_name] if f != fold][0]
        if cal_override is None:
            c = calibrate([r for r in arms['main'] if r['fold'] == cal],
                          [x for x in st['n1'] if x['fold'] == cal], [x for x in st['n2'] if x['fold'] == cal])
            c_stats = None
        else:
            c = calibrate(cal_override[0], [role_stat(r, ru_mode) for r in cal_override[1]],
                          [role_stat(r, ru_mode) for r in cal_override[2]])
            c_stats = 'override'
        fr = dict(calibration_fold=(cal if c_stats is None else 'DEV (both captures)'), thresholds=c)
        for g in ('G6', 'Gboth'):
            td, tf = c[g]['tau_D'], c['tau_F']
            tm = [s for s in st['main'] if s['fold'] == fold]
            cm = commits(tm, td, tf)
            k1, n1 = false_share([s for s in st['n1'] if s['fold'] == fold], 'n1', td, tf)
            k2, n2 = false_share([s for s in st['n2'] if s['fold'] == fold], 'n2', td, tf)
            fr[g] = dict(tau_D=td, tau_F=tf, roles=len(tm), commit=rate(len(cm), len(tm)), **summarize_commits(cm),
                         n1_false=rate(k1, n1), n2_false=rate(k2, n2))
            if 'n3' in st:
                k3, n3 = false_share([s for s in st['n3'] if s['fold'] == fold], 'n3', td, tf)
                fr[g]['n3_false'] = rate(k3, n3)
                pooled[g]['n3'][0] += k3
                pooled[g]['n3'][1] += n3
            pooled[g]['main'] += cm
            pooled[g]['main_all'] += len(tm)
            pooled[g]['n1'][0] += k1
            pooled[g]['n1'][1] += n1
            pooled[g]['n2'][0] += k2
            pooled[g]['n2'][1] += n2
            pooled[g]['n1a'] += sum(s['n_a'] >= 1 for s in st['n1'] if s['fold'] == fold)
            pooled[g]['n2a'] += sum(s['n_a'] >= 1 for s in st['n2'] if s['fold'] == fold)
        res['per_fold'][fold] = fr
    for g in ('G6', 'Gboth'):
        P = pooled[g]
        res['pooled'][g] = dict(roles=P['main_all'], commit=rate(len(P['main']), P['main_all']),
                                **summarize_commits(P['main'], by_frames=True), n1_false=rate(*P['n1']),
                                n2_false=rate(*P['n2']))
        # descriptive: the same false commits as a share of the null roles that have at least one anchor
        res['pooled'][g]['n1_false_among_anchored'] = rate(P['n1'][0], P['n1a'])
        res['pooled'][g]['n2_false_among_anchored'] = rate(P['n2'][0], P['n2a'])
        if 'n3' in st:
            res['pooled'][g]['n3_false'] = rate(*P['n3'])
        res['pooled'][g]['commit_by_frames'] = {
            lab: rate(sum(lo <= s['n_frames'] <= hi for s in P['main']),
                      sum(lo <= s['n_frames'] <= hi for s in st['main'])) for lo, hi, lab in FRAME_BINS}
    res['abstain_reasons_main'] = dict(Counter(s['reason'] for s in st['main'] if s['reason']))
    res['abstain_reasons_n1'] = dict(Counter(s['reason'] for s in st['n1'] if s['reason']))
    res['abstain_reasons_n2'] = dict(Counter(s['reason'] for s in st['n2'] if s['reason']))
    return res


def rule71(p):
    """PLAN 7.1 on pooled G6 numbers."""
    e = p['env_exact']
    n = e['n']
    if n < 93 or (e['ci95'][1] is not None and e['ci95'][1] < 0.85):
        lab = 'NOT REPRODUCED'
    elif e['rate'] >= 0.85 and e['ci95'][0] >= 0.80:
        lab = 'CONSISTENT'
    else:
        lab = 'INCONCLUSIVE'
    return dict(label=lab, committed=n, env_exact=e['rate'], ci95=e['ci95'],
                conditions=dict(committed_ge_93=n >= 93, rate_ge_085=(e['rate'] or 0) >= 0.85,
                                lower_ge_080=(e['ci95'][0] or 0) >= 0.80,
                                upper_lt_085=(e['ci95'][1] is not None and e['ci95'][1] < 0.85)))


def rule72_set(p):
    c = dict(n1_rate_le_005=(p['n1_false']['rate'] or 0) <= 0.05, n1_upper_le_010=p['n1_false']['ci95'][1] <= 0.10,
             n2_rate_le_005=(p['n2_false']['rate'] or 0) <= 0.05, n2_upper_le_010=p['n2_false']['ci95'][1] <= 0.10,
             exact_rate_ge_095=(p['env_exact']['rate'] or 0) >= 0.95,
             exact_lower_ge_090=(p['env_exact']['ci95'][0] or 0) >= 0.90,
             commit_rate_ge_025=(p['commit']['rate'] or 0) >= 0.25)
    return dict(conditions=c, all=all(c.values()), failing=[k for k, v in c.items() if not v])


def bins(v, B):
    return next(lab for lo, hi, lab in B if lo <= v <= hi)


def nogate(recs):
    """No-gate view of one arm: top-1, truth kept, ranks, by n_frames and n_a (PLAN 5.3)."""
    def block(rs):
        n = len(rs)
        top1 = sum(bool(r['cands'] and r['cands'][0]['env_exact']) for r in rs)
        anyx = sum(any(c['env_exact'] for c in r['cands']) for r in rs)
        kept = sum(r['truth']['kept'][2] == 1 for r in rs)
        out = dict(roles=n, top1_env_exact=rate(top1, n), env_exact_in_final=rate(anyx, n), truth_key_in_final=rate(kept, n),
                   top1_key_exact=rate(sum(bool(r['cands'] and r['cands'][0]['key_exact']) for r in rs), n),
                   top1_near_exact=rate(sum(bool(r['cands'] and r['cands'][0]['near_exact']) for r in rs), n),
                   top1_j01_exact=rate(sum(bool(r['cands'] and r['cands'][0]['key'][:4] == r['truth']['key'][:4])
                                           for r in rs), n))
        # top-1 failures split (main arm): the truth's own stage-3 score beats the top finalist (search error: the
        # beam pruned a winner) or does not (model error: a wrong envelope scores at least as high as the truth)
        wrong = [r for r in rs if r['cands'] and not r['cands'][0]['env_exact']]
        ts = [r['truth']['tS'][2] for r in wrong]
        out['top1_wrong'] = len(wrong)
        out['top1_wrong_search_error'] = sum(t is not None and t > r['cands'][0]['S'] for t, r in zip(ts, wrong))
        out['top1_wrong_model_error'] = sum(t is None or t <= r['cands'][0]['S'] for t, r in zip(ts, wrong))
        for st in range(3):
            rk = [r['truth']['rank'][st] for r in rs]
            surv = [x for x in rk if x > 0]
            out[f'stage{st + 1}_truth_rank'] = dict(rank1=sum(x == 1 for x in rk), cut_earlier=sum(x == -1 for x in rk),
                                                    deleted_n2=sum(x == -4 for x in rk),
                                                    median_of_scored=(float(np.median(surv)) if surv else None),
                                                    le_64=sum(0 < x <= 64 for x in rk), le_1024=sum(0 < x <= 1024 for x in rk))
        return out
    res = dict(all=block(recs), by_frames={}, by_na={})
    for lo, hi, lab in FRAME_BINS:
        rs = [r for r in recs if lo <= r['n_frames'] <= hi]
        res['by_frames'][lab] = block(rs) if rs else None
    for lo, hi, lab in NA_BINS:
        rs = [r for r in recs if lo <= r['n_anchored'] <= hi]
        res['by_na'][lab] = block(rs) if rs else None
    return res


def gate_power(recs):
    nf = sum(len(r['cands']) for r in recs)
    passed = sum(c.get('g264', False) for r in recs for c in r['cands'])
    wrong = [c for r in recs for c in r['cands'] if not c['env_exact']]
    fin = [c for r in recs for c in r['cands'] if math.isfinite(c['S'])]
    reasons = Counter(x for r in recs for c in r['cands'] for x in c.get('g264_fail', []))
    return dict(finalists=nf, pass_share=(passed/nf if nf else None),
                wrong_finalists=len(wrong), wrong_pass_share=(sum(c['g264'] for c in wrong)/len(wrong) if wrong else None),
                finite_finalists=len(fin), finite_pass_share=(sum(c['g264'] for c in fin)/len(fin) if fin else None),
                roles_top1_fails=sum(bool(r['cands']) and not r['cands'][0].get('g264', False) for r in recs),
                roles_top1_finite_fails=sum(bool(r['cands']) and math.isfinite(r['cands'][0]['S']) and
                                            not r['cands'][0].get('g264', False) for r in recs),
                roles_no_pass=sum(not any(c.get('g264') for c in r['cands']) for r in recs),
                truth_pass=sum(r['truth'].get('g264', False) for r in recs), roles=len(recs),
                fail_reasons=dict(reasons))


def gate_power_n3(recs):
    nf = sum(len(r['cands']) for r in recs)
    return dict(finalists=nf, pass_share=(sum(c.get('g264', False) for r in recs for c in r['cands'])/nf if nf else None),
                roles_no_pass=sum(not any(c.get('g264') for c in r['cands']) for r in recs), roles=len(recs))


def margin_curve(recs):
    """Descriptive, in-sample, not a decision: main-arm roles ranked by Delta (no tau_F, no calibration). Envelope-exact
    count among the top M, and the largest M whose exact share is >= 0.85 (the best any Delta threshold could do)."""
    st = sorted([s for s in (role_stat(r) for r in recs) if s['delta'] is not None], key=lambda s: -s['delta'])
    ex = np.cumsum([s['env_exact'] for s in st])
    top = {}
    for M in (25, 50, 93, 150, 186, 300):
        if M <= len(st):
            top[str(M)] = dict(exact=int(ex[M - 1]), share=float(ex[M - 1]/M), delta_at_M=float(st[M - 1]['delta']))
    ok = [m + 1 for m in range(len(st)) if ex[m]/(m + 1) >= 0.85]
    return dict(roles_with_delta=len(st), top=top, max_M_share_ge_085=(max(ok) if ok else 0))


def per_frame_ident(set_name, ids):
    """Per frame: envelope final by bit 104 (truth parse) and identifiable j0..j3 bits (truth parse readmap)."""
    import eb
    d = pickle.load(open(WORK/f'data-{set_name}.pkl', 'rb'))
    km3 = eb.known_mask({0, 1, 2, 3})[0]
    words = []
    for ro in d['roles']:
        rid = f"{ro['set']}:{ro['unit']}:{ro['group']}:r{ro['role']}"
        if rid not in ids:
            continue
        cw = np.array([fr['cw'] for fr in ro['frames']], np.uint8)
        tk = np.repeat(ro['truth'][None, :], len(cw), 0)
        words.append(eb.apply_key(cw, tk))
    W = np.concatenate(words)
    p = eb.parse(W, km3, readmap=True)
    bits = np.zeros(len(W), int)
    for o in eb.KEY_OCT[:4]:
        bits += np.unpackbits(p['readmap'][:, int(o):int(o) + 1], axis=1).sum(1).astype(int)
    fin = (p['n_fin'] == p['bands'])
    return dict(frames=int(len(W)), final_by_104=rate(int(fin.sum()), len(W)), ident_bits_mean=float(bits.mean()),
                ident_share_mean=float(bits.mean()/32), ident_bits_hist=dict(Counter(int(x) for x in bits)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--runs', default=str(WORK/'q1-exact/runs'))
    ap.add_argument('--suffix', default='')
    ap.add_argument('--out', default=str(WORK/'q1-exact/results.json'))
    ap.add_argument('--no-frames', action='store_true', help='skip the per-frame truth parse')
    a = ap.parse_args()
    runs = Path(a.runs)
    data = {s: {arm: load(runs, s, arm, a.suffix) for arm in ('main', 'n1', 'n2')} for s in ('syn', 'dev')}
    n3 = {s: load(runs, s, 'n3', a.suffix) for s in ('syn', 'dev')}
    out = dict(inputs=dict({f'{s}-{arm}': (len(v) if v is not None else None) for s in data for arm, v in data[s].items()},
                           **{f'{s}-n3': (len(v) if v is not None else None) for s, v in n3.items()}),
               runs_dir=str(runs.relative_to(ROOT)) if runs.is_relative_to(ROOT) else str(runs), suffix=a.suffix,
               grid=[GRID[0], GRID[1] - GRID[0], GRID[-1]], null_max=NULL_MAX, sets={})
    for s in ('syn', 'dev'):
        arms = data[s]
        if any(v is None for v in arms.values()):
            out['sets'][s] = 'NOT EVALUATED: missing arm(s) ' + ','.join(k for k, v in arms.items() if v is None)
            continue
        ids_main = [r['id'] for r in arms['main']]
        for arm in ('n1', 'n2'):
            assert sorted(r['id'] for r in arms[arm]) == sorted(ids_main), f'{s}: {arm} roles differ from main'
        ev_arms = dict(arms, **({'n3': n3[s]} if n3[s] is not None else {}))
        if n3[s] is not None:
            assert set(r['id'] for r in n3[s]) <= set(ids_main), f'{s}: n3 roles not in main'
        S = dict(evaluation=evaluate(s, ev_arms), nogate_main=nogate(arms['main']), nogate_n2=nogate(arms['n2']),
                 nogate_n1=nogate(arms['n1']),
                 gate_power={arm: gate_power(arms[arm]) for arm in ('main', 'n1', 'n2')},
                 sensitivity_runnerup_inf=evaluate(s, arms, ru_mode='inf'), margin_curve_main=margin_curve(arms['main']))
        S['rule71'] = rule71(S['evaluation']['pooled']['G6'])
        S['rule72'] = rule72_set(S['evaluation']['pooled']['Gboth'])
        S['rule71_sens_runnerup_inf'] = rule71(S['sensitivity_runnerup_inf']['pooled']['G6'])
        S['rule72_sens_runnerup_inf'] = rule72_set(S['sensitivity_runnerup_inf']['pooled']['Gboth'])
        mf = S['evaluation']['pooled']['G6']
        S['g6_n2_false_gt_010'] = (mf['n2_false']['rate'] or 0) > 0.10
        S['truth_F'] = dict(n=sum(r['truth']['F'] is not None for r in arms['main']),
                            q=[float(x) for x in np.percentile([r['truth']['F'] for r in arms['main']
                                                                if r['truth']['F'] is not None], [5, 50, 95])])
        S['frames'] = sum(r['n_frames'] for r in arms['main'])
        S['groups_with_role'] = len({(r['unit'], r['group']) for r in arms['main']})
        if not a.no_frames:
            S['per_frame'] = per_frame_ident(s, set(ids_main))
        S['role_ident_bits_mean'] = float(np.mean([r['truth']['ident_bits'] for r in arms['main']]))
        S['cpu_beam_s'] = {arm: float(sum(r['cpu_s'] for r in ev_arms[arm])) for arm in ev_arms}
        if n3[s] is not None:
            S['n3_roles'] = len(n3[s])
            S['gate_power']['n3'] = gate_power_n3(n3[s])
        out['sets'][s] = S
    # sensitivity, not a decision (PLAN 4.7): DEV-calibrated thresholds applied to SYN
    if all(isinstance(out['sets'].get(s), dict) for s in ('syn', 'dev')):
        cal = tuple(data['dev'][arm] for arm in ('main', 'n1', 'n2'))
        out['sens_dev_thresholds_on_syn'] = evaluate('syn', data['syn'], cal_override=cal)['pooled']
        sy, dv = out['sets']['syn'], out['sets']['dev']
        out['rule72_overall'] = dict(label=('USABLE' if sy['rule72']['all'] and dv['rule72']['all'] else 'NOT USABLE'),
                                     failing=dict(syn=sy['rule72']['failing'], dev=dv['rule72']['failing']))
        out['rule71_headline'] = sy['rule71']['label']
        out['rule71_dev_check'] = dv['rule71']['label']
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1, default=lambda x: None) + '\n')
    print(json.dumps({k: out[k] for k in out if k in ('inputs', 'rule71_headline', 'rule71_dev_check', 'rule72_overall')},
                     indent=1))


if __name__ == '__main__':
    main()
