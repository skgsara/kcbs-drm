"""Choose K and z* on the calibration split (protocol section 6).

    python3 work/a3h2/tcx20-pipeline/scripts/calibrate.py
Reads results/cal_records.jsonl; writes results/calibration.json.
"""
import numpy as np
from evalib import load, outcome, decision, cp, RESULTS, bin_of
import json

CAL_VARIANTS = ['main', 'noTP', 'ext', 'ext_noTP']


def nvar(r, var):
    return r['n_tcx'] if var == 'n_tcx' else r['n_tcx'] - r['n_hm']


def calibrate(R, var, Ks):
    table = []
    for K in Ks:
        C = [r for r in R if nvar(r, var) >= K]
        W = []
        for r in C:
            k5 = r['k']['5']
            for v in CAL_VARIANTS:
                s = k5.get(v)
                if s and s.get('status') == 'ok' and s['agree'] and not s['correct'] and np.isfinite(s['z']):
                    W.append(dict(z=s['z'], variant=v, src=r['src'], g=r['g'], n_tcx=r['n_tcx']))
        zmaxw = max([w['z'] for w in W], default=None)
        zstar = max(2.0, (zmaxw + 0.5) if zmaxw is not None else 2.0)
        CA = sum(outcome(r['k']['5']['main'], zstar)['correct'] for r in C)
        table.append(dict(K=K, cases=len(C), wrong_passing_a=W, max_wrong_z=zmaxw, zstar=round(zstar, 4), CA=CA))
    best = max(table, key=lambda t: (t['CA'], -t['K']))
    return best['K'], best['zstar'], table


def main():
    R = load(RESULTS/'cal_records.jsonl')
    out = dict(rule='protocol.md sections 6-7', variants={})
    for var, Ks in (('n_tcx', range(4, 16)), ('n_gate', range(0, 16))):
        K, zstar, table = calibrate(R, var, Ks)
        out['variants'][var] = dict(chosen=dict(var=var, K=K, zstar=zstar), table=table,
                                    calibration_in_sample=diag(R, var, K, zstar))
    out['chosen_primary'] = out['variants']['n_gate']['chosen']
    out['chosen_predeclared'] = out['variants']['n_tcx']['chosen']
    out['n_gate_hist'] = [sum(1 for r in R if nvar(r, 'n_gate') == v) for v in range(16)]
    out['note'] = ('calibration-split figures are in-sample (K and z* were chosen on these cases). n_gate = TCX20 frames '
                   'without ctx-HM (blind: the flag lies in text-known bytes); refinement made after the calibration run, '
                   'before any evaluation case was run; the pre-declared n_tcx version is kept as the secondary rule')
    (RESULTS/'calibration.json').write_text(json.dumps(out, indent=1))
    for var in ('n_tcx', 'n_gate'):
        v = out['variants'][var]
        print(var, v['chosen'], [(t['K'], t['cases'], t['zstar'], t['CA'], len(t['wrong_passing_a'])) for t in v['table']])
        print(json.dumps(v['calibration_in_sample']['variants']['main']), v['calibration_in_sample']['truth_in_beam'])


def diag(R, var, K, zstar):
    C = [r for r in R if nvar(r, var) >= K]
    # calibration-split performance at the chosen values (in-sample; optimistic by construction)
    def summ(recs, var, zs):
        o = [outcome(r['k']['5'].get(var), zs, r['truth']) for r in recs]
        n = len(o)
        return dict(cases=n, accept=sum(x['accept'] for x in o), correct=sum(x['correct'] for x in o),
                    exact58=sum(x['exact58'] for x in o), unique59=sum(x['unique59'] for x in o),
                    false_accept=sum(x['fa'] for x in o), abstain=n - sum(x['accept'] for x in o))
    sel = [r['k']['5']['main'] for r in C]
    zc = [s['z'] for s in sel if s.get('status') == 'ok' and s['correct']]
    zw = [s['z'] for s in sel if s.get('status') == 'ok' and not s['correct']]
    diag = dict(
        truth_in_beam=cp(sum(r['k']['5']['truth_in_beam'] for r in C), len(C)),
        truth_gate_pass=cp(sum(r['truth_gate_pass'] for r in C), len(C)),
        main_selected_correct=cp(sum(bool(s.get('correct')) for s in sel), len(C)),
        main_status={st: sum(s.get('status') == st for s in sel) for st in ('ok', 'tie', 'empty')},
        main_agree_given_ok=sum(bool(s.get('agree')) for s in sel if s.get('status') == 'ok'),
        z_correct_selected=dict(n=len(zc), min=min(zc, default=None), median=float(np.median(zc)) if zc else None),
        z_wrong_selected=dict(n=len(zw), values=sorted(zw)),
        variants={v: summ(C, v, zstar) for v in CAL_VARIANTS + ['noT']},
        variants_present={v: sum(v in r['k']['5'] for r in C) for v in CAL_VARIANTS + ['noT']},
        noT_wrong_accepts_at_zstar=sum(decision(r['k']['5'].get('noT'), zstar) == 'accept' for r in C),
        by_ntcx_bin={b: summ([r for r in C if bin_of(r['n_tcx']) == b], 'main', zstar)
                     for b in sorted(set(bin_of(r['n_tcx']) for r in C))},
        n_wrong_passing_a=None,
        wrong_beam_prefixes=dict(
            enumerated=sum(1 for r in C for b in r['k']['5']['beams'] if tuple(b) != tuple(r['truth'][:3])),
            survivors_total=int(sum(sv for r in C for b, sv in zip(r['k']['5']['beams'], r['k']['5']['survivors_per_prefix'])
                                    if tuple(b) != tuple(r['truth'][:3]))),
            cases_with_any=[dict(src=r['src'], g=r['g'], n_tcx=r['n_tcx'], n_gate=r['n_tcx'] - r['n_hm'],
                                 survivors=int(sum(sv for b, sv in zip(r['k']['5']['beams'], r['k']['5']['survivors_per_prefix'])
                                                   if tuple(b) != tuple(r['truth'][:3]))))
                            for r in C if any(sv > 0 for b, sv in zip(r['k']['5']['beams'], r['k']['5']['survivors_per_prefix'])
                                              if tuple(b) != tuple(r['truth'][:3]))],
            neighbour_prefixes=sum(len(r['k']['5'].get('neigh', [])) for r in C),
            neighbour_survivors_total=int(sum(n['survivors'] for r in C for n in r['k']['5'].get('neigh', [])))))
    return diag


if __name__ == '__main__':
    main()
