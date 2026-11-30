"""Verifier: recompute key numbers of the A3.H decoys study from its raw score receipts (npz), independently of
analyze.py.  Read-only on ../results; writes verify/recompute.json.

    python3 work/a3h/decoys/verify/recompute.py
"""
import json
from pathlib import Path

import numpy as np

V = Path(__file__).resolve().parent
R = V.parent/'results'

d = json.loads((R/'syn_decoys.json').read_text())
ne = json.loads((R/'near_ext_syn.json').read_text())
S0 = np.load(R/'syn_decoys_scores.npz')
S1 = np.load(R/'near_ext_syn_scores.npz')
G = np.load(V.parents[2]/'handoff-check'/'synthetic'/'results'/'groups.npz')
out = {}


def tag0(gid, e):
    return 'c%d_%s%s' % (gid, e['kind'], '' if e['k'] is None else e['k'])


rows = {x['id']: x for x in d['rows']}
ext = {x['id']: x for x in ne['rows']}

# ---------- per-enumeration stats from npz ----------
fam = {}
wp_surv_total = 0
wp_beat_both_surv = 0
wp_beat_both_enum = []
tp_surv_total = 0
for gid, x in rows.items():
    tp_, ts_ = x['truth_prev'], x['truth_self']
    mask = G['mask'][gid]
    tcidx = int(mask[x['role'], 8]) * 256 + int(mask[x['role'], 9])
    enums = [(e['kind'], S0[tag0(gid, e) + '_prev'], S0[tag0(gid, e) + '_self'], S0[tag0(gid, e) + '_idx'], e)
             for e in x['enums']]
    if gid in ext:
        for e in ext[gid]['enums']:
            t = 'c%d_%s_k%d' % (gid, e['kind'], e['k'])
            enums.append(('ext', S1[t + '_prev'], S1[t + '_self'], S1[t + '_idx'], e))
    for kind, p, s, idx, e in enums:
        if kind == 'truth':
            keep = idx != tcidx
            p, s = p[keep], s[keep]
            # also drop pulse-identical? the study excludes is_truth|pid; npz holds all survivors
        f = fam.setdefault(kind, dict(enum=0, with_surv=0, surv=0, beat_prev=0, beat_self=0, self_n=0, beat_both_enum=0,
                                      beat_both_surv=0, mprev=[], mself=[]))
        f['enum'] += 1
        f['surv'] += len(p)
        if kind == 'truth':
            tp_surv_total += len(p)
        else:
            wp_surv_total += len(p)
        if not len(p):
            continue
        f['with_surv'] += 1
        mp = tp_ - float(p.max())
        f['mprev'].append(mp)
        f['beat_prev'] += int(mp <= 0)
        if np.isfinite(s).any() and ts_ is not None:
            ms = ts_ - float(np.nanmax(s))
            f['mself'].append(ms)
            f['self_n'] += 1
            f['beat_self'] += int(ms <= 0)
        bb = int(((p >= tp_) & (s >= (ts_ if ts_ is not None else np.inf))).sum())
        f['beat_both_surv'] += bb
        f['beat_both_enum'] += int(bb > 0)
        if bb and kind != 'truth':
            wp_beat_both_enum.append(dict(id=gid, kind=kind, n_lr=x['n_lr'], k=e.get('k'), value=e.get('value'),
                                          n=bb))
for k, f in fam.items():
    f['mprev_min'] = round(min(f['mprev']), 4) if f['mprev'] else None
    f['mprev_median'] = round(float(np.median(f['mprev'])), 4) if f['mprev'] else None
    f['mself_min'] = round(min(f['mself']), 4) if f['mself'] else None
    del f['mprev'], f['mself']
out['syn_family_stats_from_npz'] = fam
wp = [f for k, f in fam.items() if k != 'truth']
out['syn_wrong_prefix_totals'] = dict(
    enumerations=sum(f['enum'] for f in wp), with_survivor=sum(f['with_surv'] for f in wp),
    survivors=wp_surv_total, best_beats_prev=sum(f['beat_prev'] for f in wp),
    best_beats_self=sum(f['beat_self'] for f in wp), self_denominator=sum(f['self_n'] for f in wp),
    enum_with_double_beat=sum(f['beat_both_enum'] for f in wp), survivors_double_beat=sum(f['beat_both_surv'] for f in wp),
    double_beat_cases=wp_beat_both_enum, stage3_decoy_enums_with_surv=fam['decoy']['with_surv'] + fam['decoy_j7']['with_surv'],
    one_byte_off_enums_with_surv=fam['near_j6']['with_surv'] + fam['near_j7']['with_surv'] + fam['ext']['with_surv'])
out['syn_truth_prefix_total_wrong_survivors_excl_true_idx'] = tp_surv_total


# ---------- decision rule (truth in pool / absent), recomputed from npz ----------
def rule(pv, sv, truth_first):
    """pv/sv arrays; index 0 is the truth if truth_first. Returns outcome."""
    if not len(pv):
        return 'empty'
    if not np.isfinite(sv).all():
        return 'no_self_pairs'
    sel = int(np.argmax(pv))
    acc = int(np.argmax(sv)) == sel
    if not acc:
        return 'abstain'
    if truth_first:
        return 'correct_accept' if sel == 0 else 'FALSE_ACCEPT'
    return 'FALSE_ACCEPT'


def pool_of(gid, kinds, with_ext):
    x = rows[gid]
    mask = G['mask'][gid]
    tcidx = int(mask[x['role'], 8]) * 256 + int(mask[x['role'], 9])
    P, Sl, lab = [], [], []
    for e in x['enums']:
        if e['kind'] not in kinds:
            continue
        p, s, idx = S0[tag0(gid, e) + '_prev'], S0[tag0(gid, e) + '_self'], S0[tag0(gid, e) + '_idx']
        if e['kind'] == 'truth':
            keep = idx != tcidx
            p, s = p[keep], s[keep]
        P.append(p)
        Sl.append(s)
        lab += [e['kind']] * len(p)
    if with_ext and gid in ext:
        for e in ext[gid]['enums']:
            t = 'c%d_%s_k%d' % (gid, e['kind'], e['k'])
            P.append(S1[t + '_prev'])
            Sl.append(S1[t + '_self'])
            lab += ['ext'] * len(S1[t + '_prev'])
    P = np.concatenate(P) if P else np.zeros(0)
    Sl = np.concatenate(Sl) if Sl else np.zeros(0)
    return P.astype(np.float64), Sl.astype(np.float64), lab


ALLW = ('decoy', 'decoy_j7', 'near_j6', 'near_j7')
rule_res = {}
for name, kinds, wext in (('truth_in_main', ('truth', 'decoy'), False),
                          ('truth_in_all', ('truth',) + ALLW, False),
                          ('truth_in_all_ext', ('truth',) + ALLW, True)):
    oc, prev_first = {}, {'truth': 0, 'other': 0}
    for gid, x in rows.items():
        if wext and gid not in ext:
            continue
        P, Sl, lab = pool_of(gid, kinds, wext)
        pv = np.concatenate([[x['truth_prev']], P])
        sv = np.concatenate([[x['truth_self'] if x['truth_self'] is not None else np.nan], Sl])
        o = rule(pv, sv, True)
        oc[o] = oc.get(o, 0) + 1
        prev_first['truth' if int(np.argmax(pv)) == 0 else 'other'] += 1
    rule_res[name] = dict(outcomes=oc, prev_argmax=prev_first)

absent = {}
for name, kinds, wext, subset in (('decoy', ('decoy',), False, None),
                                  ('all_main', ALLW, False, None),
                                  ('near_only', ('near_j6', 'near_j7'), False, None),
                                  ('all_ext_25', ALLW, True, 'ext'),
                                  ('all_ext_plus_main_for_nonext', ALLW, True, None)):
    oc, acc_rows, pools = {}, [], []
    for gid, x in rows.items():
        if subset == 'ext' and gid not in ext:
            continue
        P, Sl, lab = pool_of(gid, kinds, wext)
        o = rule(P, Sl, False)
        oc[o] = oc.get(o, 0) + 1
        if o == 'FALSE_ACCEPT':
            sel = int(np.argmax(P))
            acc_rows.append(dict(id=gid, n_lr=x['n_lr'], pool=int(len(P)), prev=round(float(P[sel]), 4),
                                 self=round(float(Sl[sel]), 4), truth_prev=x['truth_prev']))
        if o in ('FALSE_ACCEPT', 'abstain'):
            pools.append(len(P))
    absent[name] = dict(outcomes=oc, false_accepts=acc_rows,
                        pool_size_median=float(np.median(pools)) if pools else None,
                        pools_of_size_1=int(sum(1 for p in pools if p == 1)))
out['syn_rule_truth_in_pool'] = rule_res
out['syn_rule_truth_prefix_absent'] = absent

# ---------- real group ----------
rd = json.loads((R/'real_decoys.json').read_text())
nr = json.loads((R/'near_ext_real.json').read_text())
T0 = np.load(R/'real_decoys_scores.npz')
T1 = np.load(R/'near_ext_real_scores.npz')
CLAIM = {1: 'd2cc70cb100a0177d22ae3', 2: 'dd7fc41616eebf879a6143', 3: '9a096b98e7a30dba0dc000'}
real = {}
for r in (1, 2, 3):
    v = rd['roles'][str(r)]
    cp, cs = v['claim_prev'], v['claim_self']
    m = bytes.fromhex(CLAIM[r])
    ccidx = m[8] * 256 + m[9]
    W_p, W_s, n_enum, n_with = [], [], 0, 0
    min_mp, min_ms = [], []
    tp_p, tp_s = None, None
    for e in v['enums']:
        t = 'r%d_%s%s' % (r, e['kind'], '' if e['k'] is None else e['k'])
        p, s, idx = T0[t + '_prev'].astype(float), T0[t + '_self'].astype(float), T0[t + '_idx']
        if e['kind'] == 'claim':
            keep = idx != ccidx
            tp_p, tp_s = p[keep], s[keep]
            continue
        n_enum += 1
        if len(p):
            n_with += 1
            min_mp.append(cp - p.max())
            min_ms.append(cs - s.max())
        W_p.append(p)
        W_s.append(s)
    for e in nr['roles'][str(r)]['enums']:
        t = 'r%d_%s_k%d' % (r, e['kind'], e['k'])
        p, s = T1[t + '_prev'].astype(float), T1[t + '_self'].astype(float)
        n_enum += 1
        if len(p):
            n_with += 1
            min_mp.append(cp - p.max())
            min_ms.append(cs - s.max())
        W_p.append(p)
        W_s.append(s)
    Wp, Ws = np.concatenate(W_p), np.concatenate(W_s)
    # rule with claim, all pools incl ext
    pv = np.concatenate([[cp], tp_p, Wp])
    sv = np.concatenate([[cs], tp_s, Ws])
    real[r] = dict(wrong_prefix_enums=n_enum, with_survivor=n_with, wrong_prefix_survivors=int(len(Wp)),
                   beat_prev=int((Wp >= cp).sum()), beat_self=int((Ws >= cs).sum()),
                   beat_both=int(((Wp >= cp) & (Ws >= cs)).sum()),
                   min_margin_prev=round(min(min_mp), 4), min_margin_self=round(min(min_ms), 4),
                   claim_prefix_wrong_survivors=int(len(tp_p)),
                   rule_full_pool=dict(pool=int(len(pv)), outcome=rule(pv, sv, True)),
                   rule_claim_prefix_absent=dict(pool=int(len(Wp)), outcome=rule(Wp, Ws, False),
                                                 sel_prev=round(float(Wp[np.argmax(Wp)]), 4),
                                                 sel_self=round(float(Ws[np.argmax(Wp)]), 4)),
                   rule_claim_prefix_absent_main_only=None)
out['real'] = real
out['real_totals'] = dict(enums=sum(v['wrong_prefix_enums'] for v in real.values()),
                          with_survivor=sum(v['with_survivor'] for v in real.values()),
                          survivors=sum(v['wrong_prefix_survivors'] for v in real.values()))
(V/'recompute.json').write_text(json.dumps(out, indent=1, default=float))
print(json.dumps(out, indent=1, default=float))
