"""Aggregate the block family: KATs, controls, sweeps, numeric brute force and trailer tests -> report.json.

    python report.py

The Bonferroni family size is the total number of scored hypotheses over all match-scored sweeps (dict16, dict8,
keyfc, hash, hmac, rc4). The strongest true hypotheses of every sweep are re-scored here with match.score itself
using that family size.
"""
import json
from pathlib import Path

import numpy as np

import common as C

OUT = C.OUT
SWEEPS = ['dict16', 'dict8', 'keyfc', 'hash', 'hmac', 'rc4']


def load(name):
    p = OUT / name
    return json.loads(p.read_text()) if p.exists() else None


def main():
    d = C.load()
    ks = d['ks']
    der = C.derangement(len(ks))
    kat = load('kat.json')
    sweeps = {s: load(f'sweep_{s}.json') for s in SWEEPS}
    F = sum(v['hypotheses'] for v in sweeps.values() if v)
    rep = dict(family_size=F, n_stats_per_hypothesis=C.N_STATS, march_rows=len(ks))
    rep['kat_failed'] = [k for k, v in kat.items() if not v['passed']]
    rep['kat_primitives'] = len(kat)
    per, best_all, neg_all, exact_true, exact_neg = {}, [], [], [], []
    for s, v in sweeps.items():
        if not v:
            per[s] = 'not run'
            continue
        bt = v['best_true_raw']
        bn = v['best_neg_raw']
        per[s] = dict(hypotheses=v['hypotheses'], seconds=round(v.get('seconds', 0)),
                      true_min_p_raw=bt[0][0], true_min_p_bonf=min(1.0, bt[0][0] * C.N_STATS * F), true_best=bt[0][2],
                      neg_min_p_raw=bn[0][0], neg_min_p_bonf=min(1.0, bn[0][0] * C.N_STATS * F),
                      true_exact_rows=len(v['true_exact']), neg_exact_rows=len(v['neg_exact']),
                      classes=len(v['classes']))
        best_all += [(b[0], s, b[1], b[2], b[3], b[4], b[5]) for b in bt]
        neg_all += [(b[0], s, b[1], b[2], b[3]) for b in bn]
        exact_true += v['true_exact']
        exact_neg += v['neg_exact']
    best_all.sort(key=lambda t: t[0])
    neg_all.sort(key=lambda t: t[0])
    rep['per_sweep'] = per
    rep['true_flagged'] = [b for b in best_all if b[4] >= 2 or b[0] * C.N_STATS * F < 0.01]
    rep['neg_flagged'] = [b for b in neg_all if b[4] >= 2 or b[0] * C.N_STATS * F < 0.01]
    rep['true_exact'] = exact_true
    rep['neg_exact'] = exact_neg
    # re-score the 5 strongest true hypotheses with match.score
    rescored = []
    for p, s, cls, lab, *_ in best_all[:5]:
        z = np.load(OUT / f'best_{s}.npz')
        labels = list(z['labels'])
        key = f'{cls}||{lab}'
        if key in labels:
            P = z[str(labels.index(key))]
            r = C.match.score(P, ks, F)
            rn = C.match.score(P, ks[der], F)
            rescored.append(dict(sweep=s, label=lab, match_score=r, match_score_deranged=rn))
    rep['strongest_rescored'] = rescored
    rep['strongest_neg'] = [dict(p_raw=b[0], p_bonf=min(1.0, b[0] * C.N_STATS * F), sweep=b[1], label=b[3]) for b in neg_all[:3]]
    rep['controls'] = {k: load(f'controls_{k}.json') for k in ('block', 'hash', 'trailer')}
    rep['controls']['numeric_aes_9_planted'] = load('control_numeric_aes_9_planted.json')
    nums = sorted(OUT.glob('numeric_*.json'))
    rep['numeric'] = [json.loads(p.read_text()) for p in nums]
    for n in rep['numeric']:
        n.pop('stderr', None)
    rep['trailer'] = load('trailer.json')
    if rep['trailer']:
        rep['trailer'].pop('hits8', None)
    num_tuples = sum(n['real_tuples'] or 0 for n in rep['numeric'])
    trailer_tuples = 2 * rep['trailer']['cipher_keys'] if rep['trailer'] else 0
    rep['tuples'] = dict(scored=F, numeric=num_tuples, trailer_cipher_key_modes=trailer_tuples,
                         total=F + num_tuples + trailer_tuples)
    C.dump(rep, OUT / 'report.json')
    print(json.dumps(dict(family_size=F, per_sweep=per, true_flagged=rep['true_flagged'][:3],
                          neg_flagged=rep['neg_flagged'][:3], tuples=rep['tuples'],
                          kat_failed=rep['kat_failed']), indent=1))


if __name__ == '__main__':
    main()
