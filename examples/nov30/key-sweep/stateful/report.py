"""Collect the stateful family's results into work/key-sweep/stateful/report.json.

    python report.py
"""
import json

from common import OUT, dump


def load(name):
    p = OUT / name
    return json.loads(p.read_text()) if p.exists() else None


def main():
    kat = load('kat.json')
    mt = load('mt.json')
    mtd = load('mt_direct.json')
    lcg = load('lcg.json')
    ts = load('tseed.json')
    lneg = load('lcg_negatives.json')
    rep = dict(family='stateful', kat_passed=kat and kat['passed'],
               kats=[dict(primitive=r['primitive'], source=r['source'], passed=r['passed']) for r in kat['results']] if kat else [])
    tuples = 0
    if mt:
        rep['mt'] = {k: v for k, v in mt.items() if k != 'per_layout'}
        tuples += mt['tuples_B_offset_extraction']
    if mtd:
        rep['mt_direct_observable'] = [d['layout'] for d in mtd if d['observable']]
        rep['mt_direct_real_passes'] = sum(d['real']['full_pass'] + d['real']['partial_pass'] for d in mtd)
        rep['mt_direct_real_checks'] = sum(d['real']['full_checks'] + d['real']['partial_checks'] for d in mtd)
        rep['mt_direct_planted_all_pass'] = all(d['planted']['full_pass'] == d['planted']['full_checks']
                                                and d['planted']['partial_pass'] == d['planted']['partial_checks'] for d in mtd)
        rep['mt_direct_deranged_passes'] = sum(d['deranged']['full_pass'] + d['deranged']['partial_pass'] for d in mtd)
        rep['mt_direct'] = [dict(layout=d['layout'], observable=d['observable'], flag=d['flag'],
                                 real=d['real'], planted=d['planted'], deranged=d['deranged']) for d in mtd]
    if lcg:
        rep['lcg'] = {k: v for k, v in lcg.items() if k not in ('positive_control',)}
        rep['lcg_positive_control'] = lcg['positive_control']
        tuples += lcg['cross_group_hypotheses'] + lcg['n_classes']
    if lneg:
        rep['lcg_extra_derangements'] = dict(derangements=lneg['derangements'], with_flag=lneg['derangements_with_flag'],
                                             strongest=[o['strongest'] for o in lneg['per_derangement']])
    if ts:
        rep['tseed'] = {k: v for k, v in ts.items() if k != 'per_run'}
        rep['tseed_runs'] = ts['per_run']
        tuples += ts['tuples_tested']
    hit = bool((mt and mt['hits']) or (lcg and any(v >= 2 for v in lcg['within_key_hits'].values())) or (ts and ts['hit']))
    rep['tuples_tested'] = tuples
    rep['hit'] = hit
    dump('report.json', rep)
    print(json.dumps(dict(hit=hit, tuples=tuples, kat=rep['kat_passed']), indent=1))


if __name__ == '__main__':
    main()
