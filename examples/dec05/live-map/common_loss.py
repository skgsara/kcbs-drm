#!/usr/bin/env python3
"""How much of the reception loss do the two December-4 receivers share?  (Mythos evening reply, Q2.)

Merging helps only where the receivers' fades differ. For every group counter that BOTH recordings cover,
classify each receiver as complete (all 3 phases CRC-valid), partial (1-2 phases) or empty (0), then report:

  * the joint table (JL1EDU state x Edogawa state) and the union's state;
  * the independence check: P(other incomplete | this incomplete) against P(other incomplete);
  * the union's loss bursts (runs of consecutive counters whose union is not complete): how much of the
    both-covered airtime sits in bursts of >= 5, 10, 50 groups -- the part no data-unit merge can touch.

Inputs are receive_drm_iq.py transport directories (data_units.npz) and the recorder receipts; nothing is
read from sealed data.  Both-covered rule (examples/dec05/soft-combining/PLAN.md): counter c is both-covered
if both recordings' sample spans contain [T(c)+2.0, T(c)+5.0] s, T(c) = 1795934381.232 + (c-44e6)*1.2 s.

    work/venv311/bin/python examples/dec05/live-map/common_loss.py [--out results/common-loss.json]
"""
import argparse
import datetime as dt
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
T_REF, C_REF, GROUP_S = 1795934381.232, 44_000_000, 1.2
KEYED = ROOT/'work/reflabel/keyed'
RECEIPTS = ROOT/'work/dec04-pack/iq-receipts'
JL = ['jl1edu-6140-20261204T220059Z', 'jl1edu-6140-20261204T222105Z']
EDO = ['edo-6140-20261204T214752Z', 'edo-6140-20261204T220757Z', 'edo-6140-20261204T222802Z']


def span(name):
    r = json.loads((RECEIPTS/f'{name}.wav.json').read_text())
    t0 = dt.datetime.fromisoformat(r['started_utc']).timestamp()
    return t0, t0 + r['sample_pairs']/r['sample_rate_hz']


def units(names):
    """{counter: set(phases)} over several recordings of one site (a unit present in any counts)."""
    out = {}
    for n in names:
        z = np.load(KEYED/n/'rx/transport/data_units.npz')
        for c, p in zip(z['counters'].astype(np.int64), z['phases']):
            out.setdefault(int(c), set()).add(int(p))
    return out


def covered(c, spans):
    lo, hi = T_REF + (c - C_REF)*GROUP_S + 2.0, T_REF + (c - C_REF)*GROUP_S + 5.0
    return any(a <= lo and hi <= b for a, b in spans)


def state(phases):
    return 'complete' if phases == {0, 1, 2} else ('partial' if phases else 'empty')


def runs(flags):
    out, n = [], 0
    for f in flags:
        if f:
            n += 1
        elif n:
            out.append(n)
            n = 0
    if n:
        out.append(n)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default=str(Path(__file__).resolve().parent/'results/common-loss.json'))
    a = ap.parse_args()
    jl_spans, edo_spans = [span(n) for n in JL], [span(n) for n in EDO]
    ju, eu = units(JL), units(EDO)
    lo = min(ju.keys() | eu.keys())
    hi = max(ju.keys() | eu.keys())
    counters = [c for c in range(lo - 5, hi + 6) if covered(c, jl_spans) and covered(c, edo_spans)]
    table, union_complete, jl_c, eo_c = {}, [], [], []
    for c in counters:
        sj, se = ju.get(c, set()), eu.get(c, set())
        table[f'{state(sj)}/{state(se)}'] = table.get(f'{state(sj)}/{state(se)}', 0) + 1
        union_complete.append(state(sj | se) == 'complete')
        jl_c.append(state(sj) == 'complete')
        eo_c.append(state(se) == 'complete')
    n = len(counters)
    jl_c, eo_c, uc = np.array(jl_c), np.array(eo_c), np.array(union_complete)
    p_jl_inc, p_eo_inc = float((~jl_c).mean()), float((~eo_c).mean())
    p_eo_inc_given_jl_inc = float((~eo_c[~jl_c]).mean()) if (~jl_c).any() else None
    p_jl_inc_given_eo_inc = float((~jl_c[~eo_c]).mean()) if (~eo_c).any() else None
    bursts = runs(~uc)
    airtime = {f'ge{k}': float(sum(b for b in bursts if b >= k))/n for k in (1, 5, 10, 50)}
    res = dict(
        both_covered_counters=n, both_covered_seconds=round(n*GROUP_S, 1),
        complete_jl1edu=int(jl_c.sum()), complete_edogawa=int(eo_c.sum()), complete_union_of_units=int(uc.sum()),
        complete_either_alone=int((jl_c | eo_c).sum()),
        gain_over_best_single_pct=round(100*(uc.sum()/max(jl_c.sum(), eo_c.sum()) - 1), 1),
        joint_states=dict(sorted(table.items())),
        independence=dict(p_jl_incomplete=p_jl_inc, p_edo_incomplete=p_eo_inc,
                          p_edo_incomplete_given_jl_incomplete=p_eo_inc_given_jl_inc,
                          p_jl_incomplete_given_edo_incomplete=p_jl_inc_given_eo_inc,
                          if_independent_both_incomplete=p_jl_inc*p_eo_inc,
                          observed_both_incomplete=float((~jl_c & ~eo_c).mean())),
        union_not_complete_bursts=dict(count=len(bursts), longest=max(bursts) if bursts else 0,
                                       share_of_both_covered_airtime_in_bursts_ge=airtime),
        note='Development data; descriptive. Complete = all three phases CRC-valid at one site (units from several '
             'recordings of the same site are pooled).')
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
