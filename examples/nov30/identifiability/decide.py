"""Apply the registered A2 decision rules with the float16 bracket resolved.

    python decide.py ANALYSIS.json RESOLVE_DIAG.json OUT.json

analyze.py brackets every joint figure (lower: certainly strict in float32; upper: possibly strict). Where the two
ends agree the figure is exact. Where they differ, the exact float32 value comes from resolve_diag.py (diag is the
only score whose per-frame values can be inverted from float16; it is also the only score whose all-27 and
all-11 ends differ, which this script checks). Per-group counts are not used by the rules. The rules, controls
and best-score choice are those of analyze.py and protocol.md.
"""
import json
import sys
from pathlib import Path


def main(analysis, resolved, out):
    a = json.loads(Path(analysis).read_text())
    rd = json.loads(Path(resolved).read_text())
    scores = list(a['joint']['L0'])
    exact, source, unresolved = {}, {}, []
    for cond in ('L0', 'L1', 'L2'):
        for k in scores:
            for metric, key in (('all27', 'all27_on_common_groups'), ('all11', 'all11')):
                lo = a['joint'][cond][k]['lower'][key].get('census_unrounded')
                up = a['joint'][cond][k]['upper'][key].get('census_unrounded')
                if lo == up:
                    exact[(cond, k, metric)], source[(cond, k, metric)] = lo, 'bracket ends agree'
                elif k == 'diag':
                    exact[(cond, k, metric)] = rd['joint'][cond][metric]['census_unrounded']
                    source[(cond, k, metric)] = 'resolve_diag.py (exact float32)'
                else:
                    unresolved.append((cond, k, metric))
    if unresolved:
        raise SystemExit(f'unresolved brackets: {unresolved}')
    hid = a['hidden_27_top1']['L0']
    best = max(scores, key=lambda k: (exact[('L0', k, 'all27')], hid.get(k, {}).get('census_unrounded') or 0))
    a27, l2 = exact[('L0', best, 'all27')], exact[('L2', best, 'all11')]
    cover = a['decision']['census_share_of_families_with_invariant_directions_or_equivalents']
    retire = a27 < 0.05 and cover >= 25
    keep = a27 > 0.5 and l2 > 0.3
    ungated = 'retire' if retire else ('keep' if keep else 'in_between')
    c = a['controls']
    if not c['null']['pass']:
        outcome = 'withdrawn (null control failed)'
    elif not c['planted']['passed']:
        outcome = 'withdrawn (planted control failed)'
    elif not a['decision']['sanity_pass']:
        outcome = 'scores inadequate: no ceiling statement'
    else:
        outcome = ungated
    res = dict(outcome=outcome, ungated_outcome=ungated, best_score_L0=best, all27_L0_census=a27,
               L2_all11_census_of_best=l2, census_share_flagged_by_confusability=cover,
               controls=dict(null=c['null']['pass'], planted=c['planted']['passed'], sanity=a['decision']['sanity_pass']),
               exact={f'{cond}|{k}|{m}': dict(value=v, source=source[(cond, k, m)]) for (cond, k, m), v in exact.items()},
               registered_analysis_outcome=a['decision']['outcome'],
               diag_checks=dict(values_not_in_table=rd['values_not_in_table'],
                                cell_top1_mismatches=len(rd['cell_top1_mismatches']), cells=rd['cells'],
                                vs_resolve_l0=rd.get('check_vs_resolve_l0')))
    Path(out).write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != 'exact'}, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:4])
