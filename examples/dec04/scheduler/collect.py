#!/usr/bin/env python3
"""Collect regress.py outputs into results.json and a Markdown table (development data only).

    python3 examples/dec04/scheduler/collect.py work/sched/regress examples/dec04/scheduler/results.json
"""
import json
from pathlib import Path
import sys

ORDER = ('dev1246', 'dev0448', 'cap-s2-edo-220040Z', 'cap-s2-edo-222046Z', 'cap-s2-jl1edu-220232Z',
         'cap-s4-edo-102501Z', 'cap-s4-jl1edu-102501Z', 'nov28')


def main():
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    runs = {p.parent.name: json.loads(p.read_text()) for p in root.glob('*/regress.json')}
    names = [n for n in ORDER if n in runs] + sorted(set(runs) - set(ORDER))
    res = {}
    lines = ['| recording | gate | slots received | exact | fill (with gain bits) | solved | conceal | kept | '
             'bit-exact check |', '|---|---|---:|---:|---:|---:|---:|---:|---|']
    for n in names:
        r = runs[n]
        c = r['checks']
        res[n] = dict(checks=c, hidden_model_sha256=r['hidden_model_sha256'],
                      keyed_report=r['keyed_report'], hidden_report=r['hidden_report'],
                      gates={g: dict(treatments=v['treatments'], kept_slots=v['kept_slots'],
                                     role1_fill_gain=v['reasons'].get('role1_fill_gain', 0),
                                     hidden_accept=sum(x for k, x in v['reasons'].items() if k.endswith('_accept')),
                                     hidden_reject=sum(x for k, x in v['reasons'].items() if k.endswith('_reject')),
                                     stream_sha256=v['stream_sha256'], pcm_sha256=v['pcm_sha256'],
                                     by_role_class=v['by_role_class'])
                             for g, v in r['gates'].items()})
        if 'estoi_descriptive' in r:
            res[n]['estoi_descriptive'] = r['estoi_descriptive']
            res[n]['estoi_note'] = r['estoi_note']
        slots = sum(r['gates']['none']['treatments'].values())
        received = slots - r['gates']['none']['reasons'].get('missing', 0)
        for g, v in r['gates'].items():
            t = v['treatments']
            chk = {'none': 'none_vs_keyed_listen', 'v3': 'v3_vs_hidden_listen_v2_solver_p_g',
                   'all': 'all_vs_hidden_listen_v2_solver_all_p_g'}.get(g)
            ok = '' if chk is None else ('stream + PCM identical' if all(c[chk].values()) else 'DIFFERS')
            lines.append(f"| {n if g == 'none' else ''} | {g} | {received} of {slots} | {t['exact']} | {t['fill']} "
                         f"({v['reasons'].get('role1_fill_gain', 0)}) | {t['solved']} | {t['conceal']} | "
                         f"{v['kept_slots']} | {ok} |")
    lines2 = ['| recording | keyed ACELP/inactive role-2/3 slots | live | solved (v1 / v3 / all) | v3 rejected | '
              'unsolved |', '|---|---:|---:|---|---:|---:|']
    lines3 = ['| recording | received slots | TCX20, roles 1-3 | HQ, roles 1-3 | other, roles 1-3 | '
              'all three (share of received) |', '|---|---:|---:|---:|---:|---:|']
    for n in names:
        R = {g: runs[n]['gates'][g]['reasons'] for g in runs[n]['gates']}
        v3 = R['v3']
        hidden = sum(x for k, x in v3.items() if k.startswith('hidden_') and k.split('_')[1] not in ('tcx20', 'hq', 'other'))
        notlive = v3.get('hidden_group_incomplete', 0)
        solved = ' / '.join(str(sum(x for k, x in R[g].items() if k.endswith('_accept'))) for g in ('v1', 'v3', 'all'))
        lines2.append(f"| {n} | {hidden} | {hidden - notlive} | {solved} | {v3.get('hidden_v3_reject', 0)} | "
                      f"{v3.get('hidden_unsolved', 0)} |")
        brc = runs[n]['gates']['v3']['by_role_class']        # received slots only, keyed or not
        cnt = {cls: sum(sum(brc.get(f'role{r}', {}).get(cls, {}).values()) for r in (1, 2, 3))
               for cls in ('tcx20', 'hq', 'other')}
        rec = sum(sum(sum(v.values()) for v in brc[f'role{r}'].values()) for r in range(4) if f'role{r}' in brc)
        tot = sum(cnt.values())
        res[n]['roles123_received_by_class'] = dict(cnt, received_slots=rec)
        lines3.append(f"| {n} | {rec} | {cnt['tcx20']} ({100*cnt['tcx20']/rec:.1f}%) | {cnt['hq']} "
                      f"({100*cnt['hq']/rec:.1f}%) | {cnt['other']} ({100*cnt['other']/rec:.1f}%) | "
                      f"{tot} ({100*tot/rec:.1f}%) |")
    lines += ['', 'Hidden roles (2-3) under each gate, from the decision logs (keyed groups):', ''] + lines2
    lines += ['', 'Words that every gate conceals by mode class: TCX20, HQ and other words in roles 1-3, counted over '
              'all received slots (keyed or not), with their share of all received slots. Role 0 of a keyed group '
              'is exact whatever its class.', ''] + lines3
    lines += ['', 'Model: every row\'s hidden_listen_v2.py run names re-ranker model SHA-256 '
              + ', '.join(sorted({res[n]['hidden_model_sha256'][:12] + '...' for n in names}))
              + ' (regress.py fails on any other).',
              'Note: hidden_report.lsf_roles_v1_rule in results.json is hidden_listen_v2.py\'s count (v1 rule on the '
              'final v3 pick); gate v1 applies the rule to the v1 pick, so the two counts differ slightly.']
    out.write_text(json.dumps(res, indent=1) + '\n')
    md = out.with_suffix('.md')
    md.write_text('# Scheduled receiver: treatment counts and regression checks (development data)\n\n'
                  'Written by `collect.py` from `regress.py` outputs. Counts are 20 ms slots of the received '
                  'timeline.\n\n' + '\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
