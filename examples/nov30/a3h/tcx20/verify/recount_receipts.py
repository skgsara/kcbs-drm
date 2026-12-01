"""Verifier: recount the study's L2 summary from per-item records (results/l2_items.npz), the stage-4
summary from results/stage4_tcx.json, and pool the negative-control rates by data source
(results/layout_termination.json).  Reads receipts only; writes verify/recount_receipts.json."""
import ast, collections, json
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[1]/'results'
out = {}
items = [ast.literal_eval(s) for s in np.load(R/'l2_items.npz')['items']]
l2 = json.loads((R/'l2_test.json').read_text())['summary']
rc, match = {}, True
for j in range(4, 9):
    for r in ('all', 1, 2, 3):
        its = [i for i in items if i['j'] == j and (r == 'all' or i['r'] == r)]
        d = dict(n=len(its), det_top1=round(float(np.mean([i['det']['top1'] for i in its])), 3),
                 det_top5=round(float(np.mean([i['det']['rank'] <= 5 for i in its])), 3),
                 det_shuf_top1=round(float(np.mean([i['det_shuf']['top1'] for i in its])), 3))
        s = l2['j%d' % j][str(r)]
        match &= (d['det_top1'] == s['det']['top1'] and d['det_top5'] == s['det']['top5']
                  and d['det_shuf_top1'] == s['det_shuf']['top1'])
        rc['j%d_role_%s' % (j, r)] = d
    bys = collections.defaultdict(list)
    for i in items:
        if i['j'] == j:
            bys[i['src']].append(i['det']['top1'])
    rc['j%d_by_source' % j] = {k: [len(v), round(float(np.mean(v)), 2)] for k, v in sorted(bys.items())}
out['l2_recount'] = rc
out['l2_recount_matches_summary'] = bool(match)
out['l2_items_with_oracle_reference_roles_2_3'] = '%d/%d per byte' % (
    sum(1 for i in items if i['j'] == 5 and i['r'] in (2, 3)), sum(1 for i in items if i['j'] == 5))
s4 = json.loads((R/'stage4_tcx.json').read_text())
A = [i for i in s4['items'] if i['mode'] == 'A']
withd = [i for i in A if i['distinct_false_survivors'] > 0]
out['stage4_A'] = dict(cases=len(A), zero_false_survivors=sum(i['survivors_strict'] == 0 for i in A),
                       cases_with_distinct_false_survivors=len(withd),
                       truth_first_among_those='%d/%d' % (sum(i['truth_rank_among_distinct'] == 1 for i in withd), len(withd)),
                       truth_first_trivially_no_competitor=sum(i['distinct_false_survivors'] == 0 for i in A))
lt = json.loads((R/'layout_termination.json').read_text())
pool = {}
for k, v in lt['negative'].items():
    s = v['strict']
    b = [s['broadcast:nov25-0448+0457-3205-hik'], s['broadcast:nov25-1246-6140-merged']]
    def p(rows, h):
        t = sum(x[h]['trials'] for x in rows)
        return round(sum(x[h]['pass_rate']*x[h]['trials'] for x in rows)/t, 4)
    pool[k] = dict(pooled_all_sources_no_hm=s['all']['no_hm']['pass_rate'], music_no_hm=s['music']['no_hm']['pass_rate'],
                   broadcast_dev_no_hm=p(b, 'no_hm'), broadcast_0448_no_hm=b[0]['no_hm']['pass_rate'],
                   broadcast_1246_no_hm=b[1]['no_hm']['pass_rate'], broadcast_dev_all=p(b, 'all'),
                   music_all=s['music']['all']['pass_rate'])
out['negative_strict_by_source'] = pool
out['no_hm_frames'] = dict(music=lt['negative']['B_single_j4']['strict']['music']['no_hm']['frames'],
                           all=lt['negative']['B_single_j4']['strict']['all']['no_hm']['frames'])
pos = lt['positive']['broadcast_failing_groups']
out['broadcast_failing_groups'] = {g: '%d/%d' % (v['failing'], v['tcx20_frames']) for g, v in pos.items()}
(Path(__file__).resolve().parent/'recount_receipts.json').write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != 'l2_recount'}, indent=1))
