#!/usr/bin/env python3
"""Q2 analysis (PLAN.md 6.3, 6.4, 7.3): envelope evidence against the v3 LSF pick on the P2 roles. Light.

    work/venv311/bin/python examples/dec04/hq-beam/q2-evidence/analyse.py

Inputs: work/hq-beam/q2-evidence/{population,lsf-picks,envelope}.json.
Writes work/hq-beam/q2-evidence/results.json (copied to examples/dec04/hq-beam/q2-evidence/results.json) and prints
the tables used in NOTES.md.

Definitions (PLAN 6.3; readings of open points are listed in NOTES.md):
  E(k0, k1)    max over all 65,536 (j2, j3) of the role's envelope score S (envelope.py, eb.emax).
  S*_run       max(Q1 main-arm best S, E over the run's LSF top-32 list, E(run's pick)), run = normal or td.
  D(k0, k1)    (S*_run - E(k0, k1)) / n_a, n_a = anchored searched frames of the role.
  tau_D[X]     95th percentile (numpy linear) of D(truth) over the calibration roles of the other capture (Q1 DEV roles
               not in P2, n_a >= 1), where for a calibration role S* = max(Q1 main-arm best S, E(truth)).
  flag         D(pick) > tau_D of the role's capture.
  envelope-best (j0, j1) of a run: the (j0, j1) that attains S*_run (the Q1 best key's when its S is the maximum).
  C            normal-run roles with v3 confidence >= 0.7 and the pick exactly right (key16 = truth).
  n_td         truth-deleted roles with v3 confidence >= 0.7 (every td pick is wrong by construction).
Intervals: two-sided Clopper-Pearson 95%.
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.stats import beta

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'work/hq-beam/q2-evidence'
ALPHA = 0.05
THR = 0.7
CAPS = ('dev1246', 'dev0448')


def cp(k, n):
    if n == 0:
        return [None, None]
    lo = 0.0 if k == 0 else float(beta.ppf(ALPHA/2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - ALPHA/2, k + 1, n - k))
    return [lo, hi]


def rate(mask, sel=None):
    mask = np.asarray(mask, bool)
    sel = np.ones(len(mask), bool) if sel is None else np.asarray(sel, bool)
    k, n = int((mask & sel).sum()), int(sel.sum())
    return dict(k=k, n=n, rate=(k/n if n else None), ci95=cp(k, n))


def fmt(r):
    if r['n'] == 0:
        return '0/0'
    return f"{r['k']}/{r['n']} = {r['rate']:.3f} [{r['ci95'][0]:.3f}, {r['ci95'][1]:.3f}]"


def key(p):
    return f'{p[0]},{p[1]}'


def Ev(E, p):
    v = E[key(p)]['E']
    return -np.inf if v is None else float(v)


def s_star(ent, run_pick, run_list, use_list=True, use_q1=True, q1='q1_main'):
    """(S*, attaining (j0, j1)) of one run."""
    E = ent['E']
    cands = []
    if use_q1 and ent[q1]['S'] is not None and np.isfinite(ent[q1]['S']):
        kb = bytes.fromhex(ent[q1]['key'])
        cands.append((float(ent[q1]['S']), (kb[0], kb[1]), 1))
    pool = ([tuple(x) for x in run_list] if use_list else []) + [tuple(run_pick)]
    for p in pool:
        cands.append((Ev(E, p), p, 0))
    best = max(cands, key=lambda c: (c[0], c[2]))
    return best[0], best[1]


def main():
    P = json.loads((OUT/'population.json').read_text())
    L = json.loads((OUT/'lsf-picks.json').read_text())
    V = json.loads((OUT/'envelope.json').read_text())
    res = dict(population=P['checks'], coverage=P['coverage'], lsf_regression=L['regression'],
               envelope_checks=V['checks'], definitions=__doc__)
    # ---------------------------------------------------------------- tau_D from the calibration roles
    calD = {c: [] for c in CAPS}
    calD_frames = {c: [] for c in CAPS}
    for rid, ent in V['calib'].items():
        t = tuple(ent['truth01'])
        et = Ev(ent['E'], t)
        sq = ent['q1_main']['S']
        s = max(et, sq if sq is not None else -np.inf)
        d = (s - et)/ent['n_a'] if np.isfinite(et) else np.inf
        calD[ent['cap']].append(d)
        calD_frames[ent['cap']].append((ent['n_frames'], d))
    tauD, tauD_s2 = {}, {}
    cal_info = {}
    for cap in CAPS:
        oth = [c for c in CAPS if c != cap][0]
        d = np.array(calD[oth])
        tauD[cap] = float(np.percentile(d, 95))
        dm = np.array([x for f, x in calD_frames[oth] if 2 <= f <= 11])
        tauD_s2[cap] = float(np.percentile(dm, 95))
        cal_info[cap] = dict(calibration_capture=oth, n=int(len(d)), tau_D=tauD[cap],
                             share_D_zero=float(np.mean(d == 0)), quantiles_50_90_95_99=[
                                 float(np.percentile(d, q)) for q in (50, 90, 95, 99)],
                             n_frames_2_11=int(len(dm)), tau_D_frames_2_11=tauD_s2[cap])
    res['tau_D'] = cal_info
    # ---------------------------------------------------------------- per role
    rows = []
    for rp in P['p2']:
        rid = rp['id']
        ent, lp = V['p2'][rid], L['roles'][rid]
        cap, na = rp['cap'], rp['n_anchored']
        t01 = tuple(ent['truth01'])
        r = dict(id=rid, cap=cap, stratum=rp['stratum'], acelp_stratum=rp['acelp_stratum'], n_frames=rp['n_frames'],
                 n_a=na, n_acelp=rp['n_acelp'], tau_D=tauD[cap])
        for run in ('normal', 'td'):
            x = lp[run]
            pick = tuple(x['pick'])
            S, eb01 = s_star(ent, pick, x['top32'])
            e = Ev(ent['E'], pick)
            D = (S - e)/na if np.isfinite(e) else np.inf
            S1, _ = s_star(ent, pick, x['top32'], use_list=False)
            D1 = (S1 - e)/na if np.isfinite(e) else np.inf
            pe = ent['E'][key(pick)]
            r[run] = dict(pick=list(pick), conf=x['conf'], hit=x['hit'], v1_acc=x['v1_acc'], lsf_equiv=x['lsf_equiv'],
                          truth_listed=x['truth_listed'], E_pick=e, S_star=S, D=D, flag=bool(D > tauD[cap]),
                          D_nolist=D1, flag_nolist=bool(D1 > tauD[cap]), flag_tau_frames_2_11=bool(D > tauD_s2[cap]),
                          env_best01=list(eb01), env_best_is_pick=bool(tuple(eb01) == pick),
                          env_best_is_truth=bool(tuple(eb01) == t01), pick_argmax_env_exact=pe.get('env_exact'),
                          pick_F=pe.get('F'))
            # descriptive: envelope rank of the pick and of the truth within the run's top-32 list (by E)
            lst = sorted({tuple(p) for p in x['top32']})
            Es = np.array([Ev(ent['E'], p) for p in lst])
            r[run]['pick_rank_in_list'] = int(1 + (Es > e).sum()) if pick in lst else None
            if t01 in lst:
                r[run]['truth_rank_in_list'] = int(1 + (Es > Ev(ent['E'], t01)).sum())
            else:
                r[run]['truth_rank_in_list'] = None
        # descriptive: D of the truth in the normal run (S* extended by E(truth), so D >= 0)
        et = Ev(ent['E'], t01)
        r['D_truth'] = (max(r['normal']['S_star'], et) - et)/na if np.isfinite(et) else np.inf
        r['truth_E_is_global_best'] = bool(et >= r['normal']['S_star'])
        # secondary, descriptive: double-deleted (envelope search with the truth's envelope class removed)
        td = lp['td']
        pick = tuple(td['pick'])
        pool = [tuple(p) for p in td['top32']] + [pick]
        vals = []
        n_excl = 0
        for p in set(pool):
            q = ent['E'][key(p)]
            if q.get('env_exact'):
                n_excl += 1
                continue
            vals.append(Ev(ent['E'], p))
        sq = ent['q1_n2']['S']
        if sq is not None and np.isfinite(sq):
            vals.append(float(sq))
        pe = ent['E'][key(pick)]
        if pe.get('env_exact'):
            r['dd'] = dict(excluded=True)
        else:
            e = Ev(ent['E'], pick)
            Sdd = max(vals)
            Ddd = (Sdd - e)/na if np.isfinite(e) else np.inf
            Fp = pe.get('F')
            r['dd'] = dict(excluded=False, S_star=Sdd, D=Ddd, flag_D=bool(Ddd > tauD[cap]), F=Fp,
                           tau_F=V['tau_F_q1'][cap], flag_F=bool(Fp is None or Fp > V['tau_F_q1'][cap]),
                           n_list_entries_excluded=n_excl)
        rows.append(r)
    res['roles'] = rows

    def g(run, f):
        return np.array([r[run][f] for r in rows])

    strata = dict(all=np.ones(len(rows), bool),
                  saved=np.array([r['stratum'] == 'saved' for r in rows]),
                  new=np.array([r['stratum'] == 'new' for r in rows]),
                  acelp_ge8=np.array([r['acelp_stratum'] == 'ge8' for r in rows]),
                  acelp_4_7=np.array([r['acelp_stratum'] == '4-7' for r in rows]),
                  dev1246=np.array([r['cap'] == 'dev1246' for r in rows]),
                  dev0448=np.array([r['cap'] == 'dev0448' for r in rows]))
    cn, hn, fn, eqn = g('normal', 'conf'), g('normal', 'hit'), g('normal', 'flag'), g('normal', 'lsf_equiv')
    ct, ft, v1t = g('td', 'conf'), g('td', 'flag'), g('td', 'v1_acc')
    accn, acct = cn >= THR, ct >= THR
    C = accn & hn
    M = {}
    for sname, s in strata.items():
        agree = g('normal', 'env_best_is_pick')
        m = dict(
            n_roles=int(s.sum()),
            lsf_top1=rate(hn, s),
            agreement=rate(agree, s),
            lsf_correct_when_agree=rate(hn, s & agree),
            lsf_correct_when_disagree=rate(hn, s & ~agree),
            env_best_is_truth_when_lsf_wrong=rate(g('normal', 'env_best_is_truth'), s & ~hn),
            env_best_is_truth_all=rate(g('normal', 'env_best_is_truth'), s),
            normal_accepted=rate(accn, s),
            C_correct_accepted=int((C & s).sum()),
            false_flag_among_C=rate(fn, s & C),
            flag_among_accepted_wrong=rate(fn, s & accn & ~hn),
            flag_among_accepted_wrong_not_lsf_equiv=rate(fn, s & accn & ~hn & ~eqn),
            flag_among_accepted_wrong_lsf_equiv=rate(fn, s & accn & ~hn & eqn),
            flag_among_all_wrong=rate(fn, s & ~hn),
            flag_among_all_correct=rate(fn, s & hn),
            td_accepted=rate(acct, s),
            n_td=int((acct & s).sum()),
            flag_among_n_td=rate(ft, s & acct),
            flag_among_n_td_and_v1=rate(ft, s & acct & v1t),
            td_v1_accepted=rate(v1t, s),
            flag_among_all_td=rate(ft, s),
            combined=dict(td_accept_v3=rate(acct, s), td_accept_v3_and_not_flagged=rate(acct & ~ft, s),
                          normal_correct_accepted_v3=int((C & s).sum()),
                          normal_correct_accepted_v3_and_not_flagged=int((C & ~fn & s).sum()),
                          normal_accepted_v3=int((accn & s).sum()),
                          normal_accepted_v3_and_not_flagged=int((accn & ~fn & s).sum())),
            sens_nolist=dict(false_flag_among_C=rate(g('normal', 'flag_nolist'), s & C),
                             flag_among_n_td=rate(g('td', 'flag_nolist'), s & acct)),
            sens_tau_frames_2_11=dict(false_flag_among_C=rate(g('normal', 'flag_tau_frames_2_11'), s & C),
                                      flag_among_n_td=rate(g('td', 'flag_tau_frames_2_11'), s & acct)),
        )
        dd = [r['dd'] for r, a, si in zip(rows, acct, s) if a and si]
        m['double_deleted_among_n_td'] = dict(
            n=len(dd), excluded=sum(x['excluded'] for x in dd),
            flag_D=rate([x.get('flag_D', False) for x in dd if not x['excluded']]),
            flag_F=rate([x.get('flag_F', False) for x in dd if not x['excluded']]),
            flag_D_or_F=rate([x.get('flag_D', False) or x.get('flag_F', False) for x in dd if not x['excluded']]))
        pr = [r['normal']['pick_rank_in_list'] for r, si in zip(rows, s) if si and r['normal']['pick_rank_in_list']]
        tr_ = [r['normal']['truth_rank_in_list'] for r, si in zip(rows, s) if si and r['normal']['truth_rank_in_list']]
        m['descriptive_ranks_normal'] = dict(
            pick_rank1=int(sum(x == 1 for x in pr)), pick_n=len(pr), pick_median=float(np.median(pr)) if pr else None,
            truth_rank1=int(sum(x == 1 for x in tr_)), truth_listed=len(tr_),
            truth_median=float(np.median(tr_)) if tr_ else None)
        M[sname] = m
    res['metrics'] = M
    # ---------------------------------------------------------------- rule 7.3 (all 101 roles)
    a = M['all']
    ntd = a['n_td']
    fl, ff = a['flag_among_n_td'], a['false_flag_among_C']
    cond_flag = ntd >= 20 and fl['rate'] >= 0.5 and fl['ci95'][0] >= 0.30
    cond_ff = ff['n'] > 0 and ff['rate'] <= 0.10 and ff['ci95'][1] <= 0.25
    if ntd < 20:
        label = 'INSUFFICIENT DATA'
    elif cond_flag and cond_ff:
        label = 'WORTH ADDING'
    elif cond_flag:
        label = 'REAL BUT COSTLY'
    else:
        label = 'NOT WORTH ADDING'
    res['rule_7_3'] = dict(label=label, n_td=ntd, n_td_ge_20=ntd >= 20, flag_among_n_td=fl,
                           flag_condition=dict(rate_ge_0p5=bool(fl['rate'] is not None and fl['rate'] >= 0.5),
                                               lo_ge_0p30=bool(fl['ci95'][0] is not None and fl['ci95'][0] >= 0.30),
                                               met=bool(cond_flag)),
                           false_flag_among_C=ff,
                           false_flag_condition=dict(rate_le_0p10=bool(ff['rate'] is not None and ff['rate'] <= 0.10),
                                                     hi_le_0p25=bool(ff['ci95'][1] is not None and ff['ci95'][1] <= 0.25),
                                                     met=bool(cond_ff)))
    (OUT/'results.json').write_text(json.dumps(res, indent=1, default=float) + '\n')
    shutil.copyfile(OUT/'results.json', HERE/'results.json')
    # ---------------------------------------------------------------- print
    print('tau_D', json.dumps(cal_info, indent=1))
    for sname in ('all', 'saved', 'new'):
        m = M[sname]
        print(f'== {sname} ({m["n_roles"]} roles)')
        for k in ('lsf_top1', 'agreement', 'lsf_correct_when_agree', 'lsf_correct_when_disagree',
                  'env_best_is_truth_when_lsf_wrong', 'env_best_is_truth_all', 'normal_accepted', 'false_flag_among_C',
                  'flag_among_accepted_wrong', 'flag_among_accepted_wrong_not_lsf_equiv',
                  'flag_among_accepted_wrong_lsf_equiv', 'flag_among_all_wrong', 'flag_among_all_correct',
                  'td_accepted', 'flag_among_n_td', 'flag_among_n_td_and_v1', 'td_v1_accepted', 'flag_among_all_td'):
            print(f'  {k}: {fmt(m[k])}')
        c = m['combined']
        print(f"  combined: td accept {fmt(c['td_accept_v3'])} -> {fmt(c['td_accept_v3_and_not_flagged'])}; "
              f"normal correct accepted {c['normal_correct_accepted_v3']} -> "
              f"{c['normal_correct_accepted_v3_and_not_flagged']}; normal accepted {c['normal_accepted_v3']} -> "
              f"{c['normal_accepted_v3_and_not_flagged']}")
        print(f"  sens no-list: ff {fmt(m['sens_nolist']['false_flag_among_C'])}, td {fmt(m['sens_nolist']['flag_among_n_td'])}")
        print(f"  sens tau(2-11 frames): ff {fmt(m['sens_tau_frames_2_11']['false_flag_among_C'])}, "
              f"td {fmt(m['sens_tau_frames_2_11']['flag_among_n_td'])}")
        dd = m['double_deleted_among_n_td']
        print(f"  double-deleted (n_td {dd['n']}, excluded {dd['excluded']}): D {fmt(dd['flag_D'])}; F {fmt(dd['flag_F'])};"
              f" D or F {fmt(dd['flag_D_or_F'])}")
        print(f"  ranks: {m['descriptive_ranks_normal']}")
    print('rule 7.3:', json.dumps(res['rule_7_3'], indent=1))


if __name__ == '__main__':
    sys.exit(main())
