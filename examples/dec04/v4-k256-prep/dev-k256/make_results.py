#!/usr/bin/env python3
"""Collect line D's results into examples/dec04/v4-k256-prep/dev-k256/results.json (light).

    python3 make_results.py

Reads work/v4-k256-prep/dev-k256/: dev/report.json (D9), dev/recompute.json (R), ties/dev.json (D5),
model/check.json (D8), cv/check-*.json (D6, D7), the D1-D4 check JSONs, pilot/check.json (D0) and dev/jobs.jsonl.
DRAFT: not frozen, not registered; needs the owner's go-ahead.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PD = ROOT/'work/v4-k256-prep/dev-k256'
OUT = Path(__file__).resolve().parent/'results.json'


def load(p):
    p = PD/p
    return json.loads(p.read_text()) if p.exists() else None


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def r4(x):
    return None if x is None else round(float(x), 4)


def iv(d):
    return None if d is None else [r4(d['d']), r4(d['lo']), r4(d['hi'])]


def main():
    rep, rc, ties = load('dev/report.json'), load('dev/recompute.json'), load('ties/dev.json')
    jobs = [json.loads(x) for x in (PD/'dev/jobs.jsonl').read_text().splitlines() if x.strip()]
    res = dict(status='DRAFT: not frozen, not registered; needs the owner\'s go-ahead',
               phase='v4-k256-prep line D: the DEV proxy at K=256 (PLAN.md prerequisite 1, with D5 of prerequisite 2)',
               plan='examples/dec04/v4-k256-prep/PLAN.md (commit 19e222b)', outputs='work/v4-k256-prep/dev-k256/ (not committed)')
    res['jobs'] = [dict(name=j['name'], rc=j['rc'], wall_s=j['wall_s'], cpu_s=j['cpu_s'], paused_s=j['paused_s'],
                        start=j['start'], end=j['end']) for j in jobs]
    ok = {}
    for j in jobs:
        ok[j['name']] = j['rc'] == 0
    res['line_cpu_s'] = round(sum(j['cpu_s'] for j in jobs), 1)
    res['line_cpu_h'] = round(res['line_cpu_s']/3600, 2)
    chk = dict(D0=load('pilot/check.json'))
    for cap in ('dev1246', 'dev0448'):
        for o in ('dev64e', 'devtd64e'):
            for k in ('cands', 'npz', 'prefix'):
                c = load(f'{o}/check-{cap}-{k}.json')
                chk[f'{o}/{cap}/{k}'] = None if c is None else c['pass']
    for t in ('dev1246', 'dev0448'):
        c = load(f'cv/check-{t}.json')
        chk[f'cvfold-{t}'] = None if c is None else c['pass']
    m = load('model/check.json')
    chk['D8_model'] = None if m is None else dict(pass_=m['pass'], densities_equal_v3=m['densities_equal_v3'])
    chk['D0'] = None if chk['D0'] is None else chk['D0']['pass']
    if rep:
        chk['A_reproduces_rerank_cv_v3'] = rep['check_A_reproduces_rerank_cv_v3']['ok']
        chk['k64_round'] = {k: v['ok'] for k, v in rep['check_k64_round'].items()}
        chk['A_td_0p7_reproduces_k64_round'] = rep['decisions']['A_reference_td_0p7_reproduces_k64_round']
    if rc:
        chk['R_recompute'] = rc['pass']
    res['regression_checks'] = chk
    if m:
        res['weights_both_capture_k256'] = m['weights_k256']
    if ties:
        res['ties_D5'] = {k: ties[k] for k in ('precheck', 'n_roles', 'n_decodes', 'self_check',
                                                'n_roles_with_lsf_equivalent_key_listed',
                                                'n_roles_with_lsf_equivalent_key_listed_per_cap', 'n_lsf_equivalent_keys',
                                                'n_pcm_identical_keys', 'n_lsf_equal_all_frames',
                                                'roles_all_ties_pcm_identical', 'roles_no_tie_pcm_identical',
                                                'tie_roles_inactive_only', 'tie_sizes', 'xor_values', 'non_identical')}
        res['ties_D5']['natural_misses'] = len(ties['natural_misses'])
    if rep:
        V = {}
        for nm, d in rep['variants'].items():
            v = dict(kfit=d['kfit'], kapp=d['kapp'], truth_in_list=[d['truth_in_list']['k'], d['truth_in_list']['n']],
                     td_v1_rule=[d['td_v1_rule']['k'], d['td_v1_rule']['n']], weights=d['weights'])
            for cv, e in d['conv'].items():
                v[cv] = dict(top1={c: [e['top1'][c]['k'], e['top1'][c]['n'], r4(e['top1'][c]['p'])] for c in e['top1']},
                             threshold=e['band_rule_threshold'], policy=e['policy'],
                             bands=[[b['lo'], b['n'], r4(b['correct']), r4(b['mean_conf'])] for b in e['bands']],
                             at_0p7=dict(accepted=r4(e['at_0p7']['accepted']['p']),
                                         correct_among_accepted=[e['at_0p7']['correct_among_accepted']['k'], e['at_0p7']['correct_among_accepted']['n'], r4(e['at_0p7']['correct_among_accepted']['p'])],
                                         correct_among_rejected=[e['at_0p7']['correct_among_rejected']['k'], e['at_0p7']['correct_among_rejected']['n']]),
                             at_thr=dict(accepted=r4(e['at_thr']['accepted']['p']),
                                         correct_among_accepted=[e['at_thr']['correct_among_accepted']['k'], e['at_thr']['correct_among_accepted']['n'], r4(e['at_thr']['correct_among_accepted']['p'])],
                                         correct_among_rejected=[e['at_thr']['correct_among_rejected']['k'], e['at_thr']['correct_among_rejected']['n']]),
                             natural_misses_accepted_0p7=[e['natural_misses_accepted_0p7']['k'], e['natural_misses_accepted_0p7']['n']],
                             natural_misses_accepted_thr=[e['natural_misses_accepted_thr']['k'], e['natural_misses_accepted_thr']['n']],
                             td_accepted_0p7=[e['td_accepted_0p7']['pooled']['k'], e['td_accepted_0p7']['pooled']['n'], r4(e['td_accepted_0p7']['pooled']['p'])],
                             td_accepted_thr=[e['td_accepted_thr']['pooled']['k'], e['td_accepted_thr']['pooled']['n'], r4(e['td_accepted_thr']['pooled']['p'])],
                             td_gate_and_v1_thr=[e['td_gate_and_v1_thr']['k'], e['td_gate_and_v1_thr']['n']],
                             ece=r4(e['ece']))
            V[nm] = v
        res['variants'] = V
        P = {}
        for k, pc in rep['paired'].items():
            P[k] = {cv: dict(diff_sboot=iv(x['pooled']['sboot']), diff_gboot_unstratified=iv(x['pooled']['gboot_unstratified']),
                             diff_block10=iv(x['pooled']['block10']), fixed=x['pooled']['mcnemar']['fixed'],
                             lost=x['pooled']['mcnemar']['lost'], mcnemar_p=r4(x['pooled']['mcnemar']['p']),
                             per_cap={c: iv(y['sboot']) for c, y in x['per_cap'].items()},
                             fixed_roles=x['fixed_roles'], lost_roles=x['lost_roles']) for cv, x in pc.items()}
        res['paired'] = P
        D = rep['decisions']
        res['decisions_report'] = dict(
            b256=dict(rule='pooled top-1 C256 - A: lower 95% bound > 0 under exact AND audio scoring (sboot)',
                      exact=iv(D['b256']['exact']), audio=iv(D['b256']['audio']),
                      fixed_lost_exact=[D['b256']['mcnemar_exact']['fixed'], D['b256']['mcnemar_exact']['lost']],
                      fixed_lost_audio=[D['b256']['mcnemar_audio']['fixed'], D['b256']['mcnemar_audio']['lost']],
                      pass_=D['b256']['pass_']),
            c256=dict(rule='C256 correct|accepted at its band-rule threshold (audio) - A correct|accepted at 0.7 (audio) >= 0',
                      thr=D['c256']['thr_C256_audio'],
                      A=[D['c256']['A_0p7']['k'], D['c256']['A_0p7']['n'], r4(D['c256']['A_0p7']['p'])],
                      C256=[D['c256']['C256_thr']['k'], D['c256']['C256_thr']['n'], r4(D['c256']['C256_thr']['p'])],
                      diff=r4(D['c256']['diff']), interval_sboot=iv(D['c256']['interval']['sboot']), pass_=D['c256']['pass_']),
            d256=dict(rule='fails iff C256 td acceptance at its threshold > upper Wilson bound of A at 0.7, or paired lower bound > 0',
                      thr=D['d256']['thr_C256_audio'],
                      A=[D['d256']['A_0p7']['k'], D['d256']['A_0p7']['n'], r4(D['d256']['A_0p7']['p']), r4(D['d256']['A_0p7']['hi'])],
                      C256=[D['d256']['C256_thr']['k'], D['d256']['C256_thr']['n'], r4(D['d256']['C256_thr']['p'])],
                      paired_sboot=iv(D['d256']['paired']['sboot']), pass_=D['d256']['pass_']),
            threshold_policy_C256=D['threshold_policy_C256'])
    diag = load('cv/diag-blas.json')
    if m and not m['pass']:
        res['regression_failure'] = dict(
            jobs=['D8 (check_model: densities_equal_v3 false)', 'D7 (cvfold_k check: F[:64] not bit-equal for every role)'],
            line_d_status='stopped per PLAN.md section 2 after D8 failed; D6, D9 and R not run; no K=256 outcome computed',
            diagnosed_cause='BLAS thread count: PLAN.md prefix sets OMP/OPENBLAS/MKL_NUM_THREADS=1; v3 and the K=64 round '
                            'were fitted with OpenBLAS default threading (4 on this machine). Only the 32-dim pair GMMs '
                            'differ (last bits); the static GMM, prior, keys, truths and v1 fields are bit-identical.',
            d8_density_diff=dict(static='bit-identical', pair_weights_max_abs=5.6e-14, pair_means_max_abs=4.0e-13,
                                 pair_covariances_max_abs=1.3e-13, same_em_iterations=True),
            d7_diagnosis=diag)
        res['decisions'] = dict(b256='not evaluated', c256='not evaluated', d256='not evaluated',
                                note='PLAN.md section 9: a failed regression check gives no outcome on the criteria; the failure '
                                     'is explained by a configuration cause (the BLAS thread setting), so the owner decides on a '
                                     'rerun in the reference BLAS environment or an amended check')
    res['inputs_sha256'] = {str(p.relative_to(ROOT)): sha(p) for p in
                            [PD/'dev/report.json', PD/'dev/per-role.npz', PD/'ties/dev.npz', PD/'cv/cvfold-dev1246.pkl',
                             PD/'cv/cvfold-dev0448.pkl', PD/'model/model-k256-signed-nostatic.pkl']
                            if p.exists()}
    OUT.write_text(json.dumps(res, indent=1))
    print('written', OUT)


if __name__ == '__main__':
    main()
