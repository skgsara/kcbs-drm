"""Review check v4 (descriptive, spent/development data only, decides nothing): three gates on v3's K=32 pick.
  conf  : v3 confidence >= 0.7 (the frozen gate)
  v1    : the v1 rule accepts (analyse.v1_rule_v1pick: v1 pick's table score above null_max, even/odd splits agree)
  and   : both
For each: acceptance and correct among accepted on normal roles, the share of correct picks kept, and the acceptance on
truth-deleted roles. Synthetic: line C's picks.npz (gid < 250). DEV: the K=64 round's dev32/devtd32 joints with A's
cross-capture confidences (critique dev-per-role.npz). Light: no decoder."""
import numpy as np, json, sys
sys.path.insert(0, 'examples/dec03/v4-k64')
import analyse as AN
out = {}
def gates(conf, v1, ok, conf_td, v1_td):
    r = {}
    for nm, a, atd in (('conf', conf >= 0.7, conf_td >= 0.7), ('v1', v1, v1_td), ('and', (conf >= 0.7) & v1, (conf_td >= 0.7) & v1_td)):
        r[nm] = dict(accepted=AN.prop(a), correct_among_accepted=AN.prop(ok[a]) if a.any() else None,
                     correct_kept=AN.prop(a[ok]), td_accepted=AN.prop(atd))
    return {k: {kk: (None if vv is None else dict(k=vv['k'], n=vv['n'], p=round(vv['p'], 4), lo=round(vv['lo'], 4), hi=round(vv['hi'], 4)))
                for kk, vv in v.items()} for k, v in r.items()}
P = np.load('work/v4-k256-prep/role3-calib/calib/picks.npz')
for role, tdrun in ((3, 1), (2, 2)):
    n = (P['run'] == 0) & (P['role'] == role)
    t = (P['run'] == tdrun) & (P['role'] == role) & (P['x_null'] == 1)
    ok = P['pick_v3_32'][n] == P['truth'][n]
    out[f'syn_role{role}_v3_32'] = gates(P['conf_v3_32'][n], P['v1acc32'][n], ok, P['conf_v3_32'][t], P['v1acc32'][t])
    okC = P['pick_C256'][n] == P['truth'][n]
    out[f'syn_role{role}_C256_conf_v1_32'] = gates(P['conf_C256'][n], P['v1acc32'][n], okC, P['conf_C256'][t], P['v1acc32'][t])
R = np.load('work/v4-k64/critique/dev-per-role.npz')
conf, ok, ctd, v1, v1td = [], [], [], [], []
for cap in ('dev1246', 'dev0448'):
    J = np.load(f'work/v4-k64/dev32/joint-{cap}-r1.npz'); T = np.load(f'work/v4-k64/devtd32/joint-{cap}-r1.npz')
    a = AN.v1_rule_v1pick(J); b = AN.v1_rule_v1pick(T)
    va = {int(g): bool(x) for g, x in zip(J['gid'], a)}; vb = {int(g): bool(x) for g, x in zip(T['gid'], b)}
    m = R['A_cap'] == cap; mt = R['tdA_cap'] == cap
    conf += list(R['A_conf'][m]); ok += list(R['A_hit'][m]); v1 += [va[int(g)] for g in R['A_gid'][m]]
    ctd += list(R['tdA_conf'][mt]); v1td += [vb[int(g)] for g in R['tdA_gid'][mt]]
    out[f'dev_td_v1_{cap}'] = [int(b.sum()), int(len(b))]
out['dev_A'] = gates(np.array(conf), np.array(v1), np.array(ok, bool), np.array(ctd), np.array(v1td))
print(json.dumps(out, indent=1))
json.dump(out, open('work/v4-k256-prep/synth/v4_gate.json', 'w'), indent=1)
