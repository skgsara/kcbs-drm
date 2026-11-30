"""Stratified case picks (round-robin over sources, seeded order within a source).

    python3 work/a3h/beam/pick.py   # -> results/picked.json
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def pick(rows, role, n, seed):
    rng = np.random.default_rng(seed)
    by = {}
    for r in rows:
        if r['role'] == role:
            by.setdefault(r['source'], []).append(r)
    for v in by.values():
        rng.shuffle(v)
    srcs = sorted(by)
    rng.shuffle(srcs)
    out, i = [], 0
    while len(out) < n and any(by.values()):
        s = srcs[i % len(srcs)]
        if by[s]:
            out.append(by[s].pop()['id'])
        i += 1
    return out


def main():
    rows = json.loads((HERE/'results/cases.json').read_text())['rows']
    res = {'role%d' % r: pick(rows, r, 40, 100 + r) for r in (1, 2, 3)}
    (HERE/'results/picked.json').write_text(json.dumps(res, indent=1))
    for k, v in res.items():
        print(k, v[:20], [rows[i]['source'].split('/')[1][:8] for i in v[:12]])


if __name__ == '__main__':
    main()
