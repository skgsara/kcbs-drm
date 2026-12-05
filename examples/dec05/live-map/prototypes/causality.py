#!/usr/bin/env python3
"""Causality test of the per-group key stage (scratch helper; reads the repo, writes only OUTDIR).

usage: causality.py TRANSPORT KEYS_NPZ OUTDIR

Variants, all with the frozen model and acceptance rule of group_text_keys.solve_and_audit:
  file      solve_and_audit on the whole file (as keyed_listen.py does), compared with KEYS_NPZ
  iso       each group alone: solve_and_audit(n=1)  -> pass 1 only, own EVS decoder call
  prev      causal: pass 2 with prev_unit only (previous group's pass-1 plaintext), no next_unit
  win3      window [c-1, c, c+1] through solve_and_audit, middle group kept (lookahead 1 group)
And for the EVS audit: flags of each group's candidates decoded in the file-level batch order
versus in an isolated decoder call per group.
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path('/home/user/kcbs-drm')
sys.path.insert(0, str(ROOT/'scripts'))
from keyed_listen import load_transport, MODEL  # noqa: E402
from group_text_keys import (TextModel, solve_and_audit, solve_group, units_of, NUNITS,  # noqa: E402
                             ACCEPT_MARGIN)
from group_key_audit import role0_flags, TRACED  # noqa: E402

transport, keys_path, outdir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
limit = int(sys.argv[4]) if len(sys.argv) > 4 else None
outdir.mkdir(parents=True, exist_ok=True)
counters, du, present = load_transport(transport)
if limit:
    counters, du, present = counters[:limit], du[:limit], present[:limit]
n = len(counters)
tails = du[:, :, 698:714]
model = TextModel.load(MODEL)
ref = dict(np.load(keys_path))
if limit:
    ref = {k: (v[:limit] if getattr(v, 'ndim', 0) and len(v) >= limit and k != 'model_sha256' else v)
           for k, v in ref.items()}
out = dict(n=n, complete=int(present.all(1).sum()), timings={})


def cands_of(r):
    return [r['ks']] + [np.frombuffer(bytes.fromhex(x['ks']), np.uint8) for x in r['alternatives']]


def accept(res, flags):
    ks = np.zeros((n, 16), np.uint8)
    acc = np.zeros(n, bool)
    choice = np.full(n, -1, int)
    m05 = np.array([min(r['column_margin'][:6]) for r in res])
    for i, r in enumerate(res):
        c = cands_of(r)
        ks[i] = c[0]
        for j, f in enumerate(flags[i]):
            if f == 0:
                ks[i] = c[j]
                choice[i] = j
                break
        acc[i] = choice[i] >= 0 and present[i].sum() >= 3 and (m05[i] >= ACCEPT_MARGIN or r['provenance'] == 'idle')
    return ks, acc, choice, m05


def flags_batched(res):
    items, own = [], []
    for i, r in enumerate(res):
        for j, k in enumerate(cands_of(r)):
            items.append((du[i], k, present[i]))
            own.append((i, j))
    fl = role0_flags(items, TRACED)
    flags = [[None]*len(cands_of(r)) for r in res]
    for (i, j), f in zip(own, fl):
        flags[i][j] = int(f)
    return flags


def flags_isolated(res):
    return [[int(f) for f in role0_flags([(du[i], k, present[i]) for k in cands_of(r)], TRACED)]
            for i, r in enumerate(res)]


def compare(name, ks, acc, choice):
    eq_ks = np.all(ks == ref['ks'], axis=1)
    d = dict(ks_equal=int(eq_ks.sum()), accepted=int(acc.sum()), accepted_ref=int(ref['accepted'].sum()),
             accepted_equal=int((acc == ref['accepted']).sum()),
             choice_equal=int((choice == ref['choice']).sum()),
             accepted_both_ks_equal=int((acc & ref['accepted'] & eq_ks).sum()),
             accepted_both_ks_differ=int((acc & ref['accepted'] & ~eq_ks).sum()),
             accepted_only_variant=[int(counters[i]) for i in np.flatnonzero(acc & ~ref['accepted'])],
             accepted_only_ref=[int(counters[i]) for i in np.flatnonzero(~acc & ref['accepted'])],
             ks_differ_counters=[int(counters[i]) for i in np.flatnonzero(~eq_ks)][:40])
    # differences restricted to key bytes 0..10 (role 0) and 11..15 (role 1)
    d['ks0_10_differ_among_accepted_both'] = int((acc & ref['accepted'] & ~np.all(ks[:, :11] == ref['ks'][:, :11], 1)).sum())
    out[name] = d
    print(name, json.dumps({k: v for k, v in d.items() if not isinstance(v, list)}), flush=True)


# --- file-level rerun (determinism) -----------------------------------------------------------
t = time.perf_counter()
summ = solve_and_audit(counters, du, model, outdir/'file_keys.npz', present=present)
out['timings']['file_solve_and_audit_s'] = time.perf_counter()-t
z = np.load(outdir/'file_keys.npz')
compare('file', z['ks'], z['accepted'], z['choice'])
out['file']['margin_equal'] = bool(np.allclose(z['margin_bytes0_11'], ref['margin_bytes0_11']))
out['file']['flags_best_equal'] = int((z['role0_flags_best'] == ref['role0_flags_best']).sum())

# --- pass 1 alone, per group ------------------------------------------------------------------
t = time.perf_counter()
p1 = [solve_group(tails[i], model, present=present[i], alternatives=6) for i in range(n)]
out['timings']['pass1_all_s'] = time.perf_counter()-t
# pass 2 as in solve_capture (both neighbours) and causal (prev only)
pos = {int(c): i for i, c in enumerate(counters)}
plain = [units_of(np.asarray(tails[i], np.uint8) ^ p1[i]['ks']) for i in range(n)]
p2, pprev = [], []
nb = dict(prev=0, next=0)
t = time.perf_counter()
for i in range(n):
    p = pos.get(int(counters[i])-1)
    q = pos.get(int(counters[i])+1)
    prev_unit = int(plain[p][2, NUNITS-1]) if p is not None and present[p][2] else None
    next_unit = int(plain[q][0, 0]) if q is not None and present[q][0] else None
    nb['prev'] += prev_unit is not None
    nb['next'] += next_unit is not None
    p2.append(solve_group(tails[i], model, present=present[i], alternatives=6, prev_unit=prev_unit, next_unit=next_unit))
    pprev.append(solve_group(tails[i], model, present=present[i], alternatives=6, prev_unit=prev_unit))
out['timings']['pass2_and_prev_all_s'] = time.perf_counter()-t
out['neighbour_context_available'] = nb

t = time.perf_counter()
fb2 = flags_batched(p2)
out['timings']['flags_batched_s'] = time.perf_counter()-t
t = time.perf_counter()
fi2 = flags_isolated(p2)
out['timings']['flags_isolated_s'] = time.perf_counter()-t
# EVS audit history test: identical candidates, batched vs isolated decoder calls
same = sum(a == b for a, b in zip(fb2, fi2))
diff_groups = [dict(counter=int(counters[i]), batched=fb2[i], isolated=fi2[i])
               for i in range(n) if fb2[i] != fi2[i]]
out['evs_flags_batched_vs_isolated'] = dict(groups_identical=same, groups_differ=len(diff_groups),
                                            examples=diff_groups[:10])
print('evs flags batched vs isolated: identical', same, 'differ', len(diff_groups), flush=True)
compare('p2_batched_flags', *accept(p2, fb2)[:3])
compare('p2_isolated_flags', *accept(p2, fi2)[:3])

# pass-1-only (= solve_and_audit with n=1), isolated flags
fi1 = flags_isolated(p1)
compare('iso_pass1', *accept(p1, fi1)[:3])
# causal prev-only, isolated flags
fip = flags_isolated(pprev)
compare('causal_prev_only', *accept(pprev, fip)[:3])

# literal isolation through the public API for a subset (first 40 groups): solve_and_audit(n=1)
lit = []
t = time.perf_counter()
for i in range(min(n, 40)):
    solve_and_audit(counters[i:i+1], du[i:i+1], model, outdir/'one.npz', present=present[i:i+1])
    zz = np.load(outdir/'one.npz')
    lit.append(dict(counter=int(counters[i]), ks_eq_iso_pass1=bool(np.all(zz['ks'][0] == accept(p1, fi1)[0][i])),
                    acc=bool(zz['accepted'][0]), acc_ref=bool(ref['accepted'][i]),
                    ks_eq_ref=bool(np.all(zz['ks'][0] == ref['ks'][i]))))
out['timings']['literal_n1_40groups_s'] = time.perf_counter()-t
out['literal_n1_first40'] = dict(ks_eq_iso_pass1=sum(x['ks_eq_iso_pass1'] for x in lit),
                                 ks_eq_ref=sum(x['ks_eq_ref'] for x in lit),
                                 acc=sum(x['acc'] for x in lit), acc_ref=sum(x['acc_ref'] for x in lit),
                                 rows=lit)

# window [c-1, c, c+1] (lookahead one group) through the public API for the first 40 groups
w = []
t = time.perf_counter()
for i in range(min(n, 40)):
    lo, hi = max(0, i-1), min(n, i+2)
    solve_and_audit(counters[lo:hi], du[lo:hi], model, outdir/'win.npz', present=present[lo:hi])
    zz = np.load(outdir/'win.npz')
    k = i-lo
    w.append(dict(counter=int(counters[i]), ks_eq_ref=bool(np.all(zz['ks'][k] == ref['ks'][i])),
                  acc_eq_ref=bool(zz['accepted'][k] == ref['accepted'][i])))
out['timings']['win3_40groups_s'] = time.perf_counter()-t
out['win3_first40'] = dict(ks_eq_ref=sum(x['ks_eq_ref'] for x in w), acc_eq_ref=sum(x['acc_eq_ref'] for x in w))

# margins: how often does pass 2 change the best key vs pass 1
chg = [int(counters[i]) for i in range(n) if not np.array_equal(p1[i]['ks'], p2[i]['ks'])]
out['pass2_changes_best_key'] = dict(count=len(chg), counters=chg[:40])
out['loadavg_end'] = os.getloadavg()
(outdir/'causality.json').write_text(json.dumps(out, indent=1, default=str)+'\n')
print(json.dumps({k: v for k, v in out.items() if k in ('timings', 'neighbour_context_available',
                                                          'literal_n1_first40', 'win3_first40',
                                                          'pass2_changes_best_key', 'loadavg_end')},
                 indent=1, default=lambda x: str(x))[:6000])
