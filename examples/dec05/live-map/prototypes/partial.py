#!/usr/bin/env python3
"""What the key stage does with 1 or 2 of 3 data units (scratch helper).

Takes groups that are complete AND accepted in the file-level keys.npz, hides phases, re-solves with
the present mask, and audits role 0 on the remaining phases (isolated decoder call per group).
Reference = the file-level accepted key (evidence, not ground truth).
usage: partial.py TRANSPORT KEYS_NPZ OUTJSON [MAXGROUPS]
"""
import itertools
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path('/home/user/kcbs-drm')
sys.path.insert(0, str(ROOT/'scripts'))
from keyed_listen import load_transport, MODEL  # noqa: E402
from group_text_keys import TextModel, solve_group, units_of, NUNITS, ACCEPT_MARGIN  # noqa: E402
from group_key_audit import role0_flags, TRACED  # noqa: E402

transport, keys_path, outjson = sys.argv[1], sys.argv[2], Path(sys.argv[3])
maxg = int(sys.argv[4]) if len(sys.argv) > 4 else None
counters, du, present = load_transport(transport)
ref = np.load(keys_path)
assert np.array_equal(ref['counters'], counters.astype(np.uint32))
model = TextModel.load(MODEL)
tails = du[:, :, 698:714]
pos = {int(c): i for i, c in enumerate(counters)}
idx = [i for i in range(len(counters)) if present[i].all() and ref['accepted'][i]]
if maxg:
    idx = idx[:maxg]
patterns = [p for p in itertools.product([0, 1], repeat=3) if 0 < sum(p) < 3]
stats = {}
t0 = time.perf_counter()
for i in idx:
    c = int(counters[i])
    p, q = pos.get(c-1), pos.get(c+1)
    prev_unit = int(units_of(tails[p] ^ ref['ks'][p])[2, NUNITS-1]) if p is not None and present[p][2] and ref['accepted'][p] else None
    next_unit = int(units_of(tails[q] ^ ref['ks'][q])[0, 0]) if q is not None and present[q][0] and ref['accepted'][q] else None
    for pat in patterns:
        pres = np.array(pat, bool)
        for ctx in ('pass1', 'nbr'):
            kw = {} if ctx == 'pass1' else dict(prev_unit=prev_unit if pres[0] else None,
                                                  next_unit=next_unit if pres[2] else None)
            r = solve_group(tails[i], model, present=pres, alternatives=6, **kw)
            cands = [r['ks']] + [np.frombuffer(bytes.fromhex(x['ks']), np.uint8) for x in r['alternatives']]
            fl = role0_flags([(du[i], k, pres) for k in cands], TRACED)
            choice = next((j for j, f in enumerate(fl) if f == 0), -1)
            ks = cands[choice] if choice >= 0 else cands[0]
            m05 = min(r['column_margin'][:6])
            acc = choice >= 0 and m05 >= ACCEPT_MARGIN
            key = f'{sum(pat)}of3:{"".join(map(str, pat))}:{ctx}'
            s = stats.setdefault(key, dict(n=0, ks0_10_eq=0, ks_eq=0, would_accept=0, accept_ks0_10_wrong=0,
                                           accept_ks11_15_wrong=0, best_flags_zero=0))
            s['n'] += 1
            e010 = bool(np.all(ks[:11] == ref['ks'][i][:11]))
            e1115 = bool(np.all(ks[11:] == ref['ks'][i][11:]))
            s['ks0_10_eq'] += e010
            s['ks_eq'] += e010 and e1115
            s['would_accept'] += acc
            s['accept_ks0_10_wrong'] += acc and not e010
            s['accept_ks11_15_wrong'] += acc and not e1115
            s['best_flags_zero'] += int(fl[0] == 0)
el = time.perf_counter()-t0
# also: the 2-phase cases broken down by phase count only
agg = {}
for k, s in stats.items():
    a = agg.setdefault(k.split(':')[0] + ':' + k.split(':')[2], dict.fromkeys(s, 0))
    for kk, v in s.items():
        a[kk] += v
out = dict(groups=len(idx), elapsed_s=el, by_pattern=stats, by_count=agg, loadavg_end=os.getloadavg(),
           note='reference = file-level accepted key on the complete group; would_accept = role-0 clean '
                '(present phases only) and margin05 >= 5 with min_phases relaxed')
outjson.write_text(json.dumps(out, indent=1)+'\n')
print(json.dumps(dict(groups=len(idx), elapsed_s=el, by_count=agg, loadavg_end=out['loadavg_end']), indent=1))
