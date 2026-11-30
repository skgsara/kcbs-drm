"""Aggregate the exhaustive family: KATs, controls, full runs and the reverse role -> work/key-sweep/exhaustive/summary.json

    python3 report.py
"""
import json
import sys

from scipy.stats import binom

import lib
import sweep

N32 = 1 << 32


def load(p):
    return json.loads(p.read_text())


def main():
    kat = load(lib.OUT / 'kat.json')
    exh_sha = lib.sha256(lib.EXH)
    S = dict(family='exhaustive', exh_sha256=exh_sha, kat=dict(all_passed=kat['all_passed'], exh_sha256_at_kat=kat['exh_sha256'],
             primitives={k: dict(n=v['n_vectors'], passed=v['n_passed'], ok=v['passed']) for k, v in kat['primitives'].items()},
             sources=kat['sources']))
    runs, controls = {}, {}
    for cipher in sweep.CIPHERS:
        for ks in lib.KEYSETS:
            p = sweep.RUNS / f'run_{cipher}_{ks}.json'
            if p.exists():
                runs[f'{cipher}/{ks}'] = load(p)
            q = sweep.RUNS / f'control_{cipher}_{ks}.json'
            if q.exists():
                controls[f'{cipher}/{ks}'] = load(q)
    S['controls'] = {k: dict(ok=v['ok'], window=[v['lo'], v['hi']], expectations=[(e['kind'], e['label'], e['found']) for e in v['expectations']],
                             spurious=len(v['spurious']), match_score=dict(
                                 planted_exact16=v['match_score']['planted_vs_planted']['exact16'],
                                 planted_flag=v['match_score']['planted_vs_planted']['flag'],
                                 deranged_flag=v['match_score']['planted_deranged_counters']['flag'],
                                 deranged_p_bonf=v['match_score']['planted_deranged_counters']['strongest']['p_bonferroni'],
                                 vs_real_flag=v['match_score']['planted_vs_real_keys']['flag']))
                     for k, v in controls.items()}
    completed, incomplete = [], []
    tot = dict(exact_form_tuples=0, registered_form_tuples=0, blocks_struct=0, blocks_consist=0, keys=0)
    best_struct, best_cons = None, None
    real_lines, negs, planted_ok = [], [], {}
    for k, r in runs.items():
        good = r['complete'] and r['exh_sha256'] == kat['exh_sha256']
        (completed if good else incomplete).append(k)
        if not good:
            continue
        t = r['tuples']
        tot['exact_form_tuples'] += t['exact_form_tuples']
        tot['registered_form_tuples'] += t['registered_form_tuples']
        tot['blocks_struct'] += t['blocks_struct_tested']
        tot['blocks_consist'] += t['blocks_consist_tested']
        tot['keys'] += t['keys']
        for m in r['maxstruct']:
            if m['target'].startswith('real') and (best_struct is None or m['max'] > best_struct['max']):
                best_struct = dict(m, run=k)
        for m in r['maxconsist']:
            if best_cons is None or m['max'] > best_cons['max']:
                best_cons = dict(m, run=k)
        real_lines += [dict(l, run=k) for kind in ('struct', 'hit', 'consist') for l in r['real_lines'][kind]]
        negs += r['negatives']
        planted_ok[k] = dict(planted=r['planted_found'], ppt=r['ppt_found'], ok=r['ok'])
    S['forward'] = dict(completed=completed, incomplete_or_missing=[f'{c}/{k}' for c in sweep.CIPHERS for k in lib.KEYSETS
                                                                     if f'{c}/{k}' not in completed],
                        totals=tot, real_lines=real_lines, negatives_on_real_targets=negs, positive_controls=planted_ok)
    # strongest near misses with Bonferroni over every block of that statistic
    if best_struct:
        m = best_struct['max']
        p1 = min(1.0, 2 * float(binom.sf(m - 1, 16, 1 / 256)))
        best_struct['p_one_block'] = p1
        best_struct['p_bonferroni'] = min(1.0, p1 * tot['blocks_struct'])
        cipher, ks = best_struct['run'].split('/')
        r = runs[best_struct['run']]
        ext = best_struct['target'].split('_')[1]
        d, perm = sweep.march()
        conf = sweep.confirm(cipher, ks, best_struct['idx'], ext, d, perm)
        fam = tot['registered_form_tuples'] // 1
        for dr in conf['dirs'].values():   # re-score the best form with the family-wide Bonferroni factor
            sc = dr['best_form']['score']
            sc['strongest']['p_bonferroni_family'] = min(1.0, sc['strongest']['p_raw'] * 288 * fam)
        best_struct['match_score_of_key'] = conf
    if best_cons:
        m = best_cons['max']
        p1 = float(binom.sf(m - 1, 16, 1 / 256))
        best_cons['p_one_block'] = p1
        best_cons['p_bonferroni'] = min(1.0, p1 * tot['blocks_consist'])
    S['forward']['strongest_struct'] = best_struct
    S['forward']['strongest_consist'] = best_cons
    rv = lib.OUT / 'reverse.json'
    if rv.exists():
        R = load(rv)
        S['reverse'] = dict(ok=R['ok'], hypotheses=R['hypotheses'], screen_flagged=R['screen_flagged'], negative_flagged=R['negative_flagged'],
                            planted=R['planted'], strongest=R['strongest'], max_struct=R['max_struct_overall'],
                            november={k: dict(rows=v['rows'], flagged=len(v['flagged'])) for k, v in R['confirm'].items()},
                            cross_check=R['cross_check_exh_vs_library'], tuples=R['tuples'])
    hit = bool(any(l.get('form') for l in real_lines if 'form' in l)) or bool(S.get('reverse', {}).get('screen_flagged'))
    S['verdict'] = 'HIT' if hit else ('null' if kat['all_passed'] and all(c['ok'] for c in S['controls'].values())
                                      and all(v['ok'] for v in planted_ok.values()) and S.get('reverse', {}).get('ok') else 'check')
    lib.dump(S, lib.OUT / 'summary.json')
    print(json.dumps(dict(verdict=S['verdict'], completed=completed, missing=S['forward']['incomplete_or_missing'],
                          totals=tot, real_lines=len(real_lines), strongest_struct={k: v for k, v in (best_struct or {}).items() if k != 'match_score_of_key'},
                          strongest_consist=best_cons), indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
