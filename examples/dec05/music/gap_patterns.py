"""Experiment 3 foundation — real keyed / gap patterns from DEV and December 4 (PLAN.md Exp 3).

The coverage floor depends on the SHAPE of reception, not just its rate: concealed gap frames cost
~50 dB LSD each against ~9 dB for an i.i.d. erasure (MAP.md), and real HF fades are bursty. This
script records, per real capture, the received/keyed/missing group pattern over the counter span and
its run-length (burstiness) statistics, as the pattern E3 will impose on the syn-dev streams instead
of i.i.d. erasure. Read-only; DEV devsets + December 4 transports/keys only (sealed contrib untouched).

    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec05/music/gap_patterns.py OUT.json
"""
import argparse
import glob
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]


def run_lengths(mask):
    out, c = [], 0
    for b in mask:
        if b:
            c += 1
        elif c:
            out.append(c)
            c = 0
    if c:
        out.append(c)
    return out


def summ_runs(lengths):
    if not lengths:
        return dict(n=0, mean=0.0, max=0, ge3=0, ge10=0, hist={})
    a = np.array(lengths)
    return dict(n=len(a), mean=round(float(a.mean()), 2), max=int(a.max()),
                ge3=int((a >= 3).sum()), ge10=int((a >= 10).sum()),
                total_groups=int(a.sum()))


def pattern_from_counters(ctr, keyed_ctr=None):
    """Given received group counters (and optionally the keyed subset), build the per-slot coverage
    pattern over the full counter span: 2 = keyed, 1 = received-unkeyed, 0 = missing."""
    ctr = np.unique(np.asarray(ctr, np.int64))
    lo, hi = int(ctr[0]), int(ctr[-1])
    span = hi - lo + 1
    state = np.zeros(span, np.int8)
    state[ctr - lo] = 1
    if keyed_ctr is not None and len(keyed_ctr):
        kc = np.unique(np.asarray(keyed_ctr, np.int64))
        kc = kc[(kc >= lo) & (kc <= hi)]
        state[kc - lo] = 2
    missing = state == 0
    unkeyed = state == 1
    keyed = state == 2
    return dict(span=span, received=int((state >= 1).sum()), keyed=int(keyed.sum()),
                unkeyed=int(unkeyed.sum()), missing=int(missing.sum()),
                coverage=round(float((state >= 1).sum() / span), 4),
                keyed_frac_of_received=round(float(keyed.sum() / max(1, (state >= 1).sum())), 4),
                missing_runs=summ_runs(run_lengths(missing)),
                unkeyed_runs=summ_runs(run_lengths(unkeyed)),
                concealed_runs=summ_runs(run_lengths(missing | unkeyed)),
                lo=lo, hi=hi)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    a = ap.parse_args()
    out = dict(note='real keyed/gap patterns for Experiment 3; 2=keyed 1=received-unkeyed 0=missing',
               dev={}, dec4={})

    # DEV devsets: counters + accepted (keyed) flag
    for f in ['dev0448', 'dev1246']:
        d = np.load(ROOT / f'work/devsets/{f}.npz', allow_pickle=True)
        ctr = d['counters'].astype(np.int64)
        keyed = ctr[d['accepted'].astype(bool)]
        out['dev'][f] = pattern_from_counters(ctr, keyed)

    # December 4 per-receiver keyed transports + merged
    for tp in sorted(glob.glob(str(ROOT / 'work/reflabel/keyed/*/rx/transport/data_units.npz'))) + \
            [str(ROOT / 'work/reflabel/merged-2200/transport/data_units.npz')]:
        if not os.path.exists(tp):
            continue
        name = Path(tp).parents[2].name if 'keyed' in tp else 'merged-2200'
        d = np.load(tp, allow_pickle=True)
        ctr = d['counters'].astype(np.int64)
        kf = Path(tp).parents[2] / 'keys.npz' if 'keyed' in tp else ROOT / 'work/reflabel/merged-2200/keyed/keys.npz'
        keyed = None
        if kf.exists():
            k = np.load(kf, allow_pickle=True)
            if 'counters' in k.files:
                keyed = k['counters'].astype(np.int64)
        out['dec4'][name] = pattern_from_counters(ctr, keyed)

    # headline burstiness contrast
    out['headline'] = dict(
        dev_coverage={f: out['dev'][f]['coverage'] for f in out['dev']},
        dec4_coverage={n: out['dec4'][n]['coverage'] for n in out['dec4']},
        dec4_max_concealed_run={n: out['dec4'][n]['concealed_runs']['max'] for n in out['dec4']},
        message='DEV coverage 0.96-1.00 (short gaps); single-receiver Dec-4 coverage 0.24-0.69 with '
                'concealed-gap bursts up to ~187 groups (~3.7 min). E3 must impose these run-length '
                'distributions, not i.i.d. erasure.')
    Path(a.out).write_text(json.dumps(out, indent=2))
    print(json.dumps(out['headline'], indent=2))
    print('wrote', a.out)


if __name__ == '__main__':
    main()
