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
        res[n] = dict(checks=c, keyed_report=r['keyed_report'], hidden_report=r['hidden_report'],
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
    out.write_text(json.dumps(res, indent=1) + '\n')
    md = out.with_suffix('.md')
    md.write_text('# Scheduled receiver: treatment counts and regression checks (development data)\n\n'
                  'Written by `collect.py` from `regress.py` outputs. Counts are 20 ms slots of the received '
                  'timeline.\n\n' + '\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
