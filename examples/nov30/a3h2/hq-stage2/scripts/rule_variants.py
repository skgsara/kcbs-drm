"""Accept-rule variants evaluated from the stored Stage-4 pools (results/e2e/<split>_case<id>[ _null].npz).

    python3 work/a3h2/hq-stage2/scripts/rule_variants.py <split>   -> results/rule_variants_<split>.json
Selection is always the class with the highest prev.  Accept conditions compared:
  all     self strictly highest among ALL classes of the pool (frozen primary rule, = beam.decide)
  prefix  self strictly highest among the classes of the selected class's own 8-byte prefix
  topT    self strictly highest among the T classes with the highest prev (T = 10, 100)
each also with the floor (results/floor.json) when present.  Pools: main (as run), truth-prefix-removed, null.
LABELS (true mask) only score the outcome.
"""
import json
import sys
from pathlib import Path

import numpy as np

STUDY = Path(__file__).resolve().parent.parent
R = STUDY/'results'
sys.path.insert(0, str(Path(__file__).resolve().parent))


def classes(z, drop_truth=False):
    M, P, S, K, PF = [], [], [], [], []
    ist = z['is_truth_prefix']
    for i in range(len(ist)):
        if drop_truth and ist[i]:
            continue
        if 'p%d_masks' % i in z:
            M.append(z['p%d_masks' % i].astype(np.int64)); P.append(z['p%d_prev' % i]); S.append(z['p%d_self' % i])
            K.append(z['p%d_keys' % i]); PF.append(np.full(len(z['p%d_masks' % i]), i))
    if not M:
        return None
    M, P, S, K, PF = map(np.concatenate, (M, P, S, K, PF))
    uk, first = np.unique(K, return_index=True)
    return dict(M=M[first], prev=P[first].astype(np.float64), self=S[first].astype(np.float64), pf=PF[first])


def decide(c, rule, floor, truth, cmp):
    if c is None:
        return 'abstain'
    sel = int(np.argmax(c['prev']))
    s = c['self']
    if np.isnan(s[sel]):
        return 'abstain'
    if rule == 'all':
        comp = np.ones(len(s), bool)
    elif rule == 'prefix':
        comp = c['pf'] == c['pf'][sel]
    else:
        T = int(rule[3:])
        comp = np.zeros(len(s), bool)
        comp[np.argsort(-c['prev'], kind='stable')[:T]] = True
    comp[sel] = False
    if comp.any() and not (s[sel] > np.nanmax(np.where(comp, s, -np.inf))):
        return 'abstain'
    if floor is not None and c['prev'][sel] < floor:
        return 'abstain'
    return 'exact' if ((c['M'][sel] & cmp) == (truth & cmp)).all() else 'wrong_accept'


def main():
    split = sys.argv[1]
    from common import Z, ROWS
    fl = R/'floor.json'
    floor = json.loads(fl.read_text())['floor'] if fl.exists() else None
    rows = {json.loads(l)['id']: json.loads(l) for l in open(R/('e2e_%s.jsonl' % split))}
    nrows = {}
    if (R/('e2e_%s_null.jsonl' % split)).exists():
        nrows = {json.loads(l)['id']: json.loads(l) for l in open(R/('e2e_%s_null.jsonl' % split))}
    rules = ['all', 'prefix', 'top10', 'top100']
    out = {}
    for fname, fv in (('nofloor', None), ('floor', floor)):
        if fname == 'floor' and floor is None:
            continue
        res = {}
        for rule in rules:
            tally = {'main': {}, 'removed': {}, 'null': {}}
            per = []
            for cid, d in rows.items():
                truth = Z['mask'][ROWS[cid]['gid']][1].astype(np.int64)
                cmp = np.full(11, 255, np.int64)
                cmp[10] = (0xff << d['j10_free_bits']) & 0xff
                z = np.load(R/'e2e'/('%s_case%d.npz' % (split, cid)))
                o = decide(classes(z), rule, fv, truth, cmp)
                tally['main'][o] = tally['main'].get(o, 0) + 1
                orem = None
                if z['is_truth_prefix'].any():
                    orem = decide(classes(z, True), rule, fv, truth, cmp)
                    tally['removed'][orem] = tally['removed'].get(orem, 0) + 1
                per.append(dict(id=cid, main=o, removed=orem))
            for cid, d in nrows.items():
                truth = Z['mask'][ROWS[cid]['gid']][1].astype(np.int64)
                cmp = np.full(11, 255, np.int64)
                cmp[10] = (0xff << d['j10_free_bits']) & 0xff
                z = np.load(R/'e2e'/('%s_case%d_null.npz' % (split, cid)))
                o = decide(classes(z), rule, fv, truth, cmp)
                tally['null'][o] = tally['null'].get(o, 0) + 1
                per.append(dict(id=cid, null=o))
            res[rule] = dict(tally=tally, per_role=per)
        out[fname] = res
    out['floor_value'] = floor
    (R/('rule_variants_%s.json' % split)).write_text(json.dumps(out, indent=1))
    for fname in ('nofloor', 'floor'):
        if fname in out:
            for rule in rules:
                print(fname, rule, out[fname][rule]['tally'])


if __name__ == '__main__':
    main()
