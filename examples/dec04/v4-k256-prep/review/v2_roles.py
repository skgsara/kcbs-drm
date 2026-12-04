"""Review check v2: C256 fixed/lost by role (exact key), G2 losses, pick margins (light, no decoder).
Own code: softmax/argmax over y_F @ w, compared with line C's picks.npz; v3 K=32 picks from joint32 / joint32e."""
import numpy as np, pickle, json
M = pickle.load(open('work/v4-k256-prep/dev-k256/model/model-k256-signed-nostatic.pkl', 'rb'))
V = pickle.load(open('work/dec03-rerank/model-v3-signed-nostatic.pkl', 'rb'))
wC = np.asarray(M['w'], float); wV = np.asarray(V['w'], float)
P = np.load('work/v4-k256-prep/role3-calib/calib/picks.npz')
def key(J, i, a='k0', b='k1'): return int(J[a][i]) * 256 + int(J[b][i])
def best(F, top, w):
    u = F @ w; u[~np.isfinite(u)] = -np.inf
    o = np.argsort(-u, kind='stable'); return int(top[o[0]]), float(u[o[0]] - u[o[1]])
out = {'wC': wC.round(5).tolist(), 'wV': wV.round(5).tolist(), 'maxabsF': 0.0}
rows = []
for s in ('vb05', 'am02'):
    J32 = np.load(f'work/v4-k64/{s}/joint32.npz')
    k32 = {(int(g), int(r)): key(J32, i) for i, (g, r) in enumerate(zip(J32['gid'], J32['role']))}
    for a in ('a1', 'a2'):
        J = np.load(f'work/v4-k64/wider/{s}/joint256-{a}.npz')
        for i in range(len(J['gid'])):
            g, r = int(J['gid'][i]), int(J['role'][i])
            if g >= 250: continue
            F = J['y_F'][i]; out['maxabsF'] = max(out['maxabsF'], float(np.nanmax(np.abs(F[np.isfinite(F)]))))
            pc, gap = best(F.copy(), J['top_keys'][i], wC)
            pv, _ = best(F.copy(), J['top_keys'][i], wV)
            rows.append(dict(set=s, gid=g, role=r, truth=key(J, i, 't0', 't1'), v32=k32[(g, r)], B256=pv, C256off=pc,
                             gap=gap, rank=int(J['x_truth_rank'][i])))
    E = np.load(f'work/v4-k256-prep/role3-calib/synr1/{s}/joint32e.npz')
    J = np.load(f'work/v4-k256-prep/role3-calib/synr1/{s}/joint256.npz')
    for i in range(len(J['gid'])):
        F = J['y_F'][i]; out['maxabsF'] = max(out['maxabsF'], float(np.nanmax(np.abs(F[np.isfinite(F)]))))
        pc, gap = best(F.copy(), J['top_keys'][i], wC); pv, _ = best(F.copy(), J['top_keys'][i], wV)
        rows.append(dict(set=s, gid=int(J['gid'][i]), role=1, truth=key(J, i, 't0', 't1'), v32=key(E, i), B256=pv,
                         C256off=pc, gap=gap, rank=int(J['x_truth_rank'][i])))
# role-2 fixups change role 3's context; take role-3 C256 from the fixup runs there
fix = sorted({(d['set'], d['gid']) for d in rows if d['role'] == 2 and d['C256off'] != d['B256']})
out['fixup_groups'] = fix
for d in rows:
    d['C256'] = d['C256off']
    if d['role'] == 3 and (d['set'], d['gid']) in fix:
        z = np.load(f"work/v4-k256-prep/role3-calib/calib/fixup/{d['set']}-g{d['gid']}.npz")
        j = int(np.flatnonzero(z['role'] == 3)[0]); d['C256'] = key(z, j)
# compare with line C's picks.npz (normal runs: run index of the normal run per set, role 1 from synr1)
setn = {0: 'vb05', 1: 'am02'}
lc = {}
for i in range(len(P['gid'])):
    if int(P['run'][i]) not in (0, 3): continue
    lc[(setn[int(P['set'][i])], int(P['gid'][i]), int(P['role'][i]))] = (int(P['pick_C256'][i]), int(P['pick_v3_32'][i]), int(P['truth'][i]))
agree = sum(1 for d in rows if lc.get((d['set'], d['gid'], d['role'])) == (d['C256'], d['v32'], d['truth']))
out['agree_with_picks_npz'] = [agree, len(rows), len(lc)]
for role in (1, 2, 3):
    R = [d for d in rows if d['role'] == role]
    for var in ('C256', 'B256'):
        fx = [(d['set'], d['gid'], d['rank']) for d in R if d[var] == d['truth'] and d['v32'] != d['truth']]
        ls = [(d['set'], d['gid'], d['rank']) for d in R if d[var] != d['truth'] and d['v32'] == d['truth']]
        out[f'r{role}_{var}'] = dict(n=len(R), fixed=len(fx), lost=len(ls), delta=round((len(fx) - len(ls)) / len(R), 4),
                                     lost_list=ls if var == 'C256' else None, fixed_list=fx if var == 'C256' else None)
g = sorted(rows, key=lambda d: d['gap'])[0]
out['min_gap_C256'] = dict(gap=g['gap'], set=g['set'], gid=g['gid'], role=g['role'], n=len(rows))
print(json.dumps(out, indent=1, default=str))
json.dump(out, open('work/v4-k256-prep/synth/v2_roles.json', 'w'), indent=1, default=str)
