#!/usr/bin/env python3
"""C3 (PLAN.md section 6): the C256 weights applied offline to the saved re-ranker features, the role-3 fixups, and the
joint files for the eSTOI runs. Development data only (vb05 and am02, groups 0-249).

    python3 calib_apply.py apply  --model C256.pkl    # per-record picks of every variant; writes calib/fixup-list.json
    python3 calib_apply.py fixups --model C256.pkl    # one-group integrated C256 runs for the listed groups (sequential)
    python3 calib_apply.py finish --model C256.pkl    # fixups applied: calib/picks.npz, calib/apply.json, listen/*.npz

Variants, per record (all exact-key picks with their confidence):
  v3_32   v3 at K=32. Roles 2/3: work/v4-k64/<run>/joint32.npz (the K=64 round's exact K=32 runs), gid < 250.
          Role 1 (synr1): the K=32 emulation inside C1/C2 (joint32e.npz; exact, checked by C0).
  v3_64   v3 weights at K=64. Roles 2/3: the K=64 emulation inside the earlier K=256 runs (work/v4-k64/wider/<run>/
          joint64e-a{1,2}.npz; exact). Role 1: softmax(y_F[:64] @ w_v3), exact because synr1 has one hidden role, so
          the K=64 candidates are the first 64 of the K=256 list with the same features.
  B256    v3 weights at K=256: the in-run pick of the K=256 runs (roles 2/3: work/v4-k64/wider; role 1: C1/C2).
  C256    the D8 model (K=256 both-capture refit, signed, static density dropped) at K=256, applied offline as
          softmax(y_F @ w_C256) (analyse.softmax_pick). Exact because C256 has v3's densities and prior (asserted here
          with analyse.densities_equal, as D8's own check does), so y_F is C256's feature matrix too. Role 3 sits on
          role 2's pick: where C256's role-2 pick differs from the in-run (v3) role-2 pick of the same group, the
          offline role-3 record is not exact and is replaced by a one-group integrated run
          `lsf_joint_k.py syn ... --roles 2,3 --skip g --groups 1 --rerank C256 --chain-k 256` (+ `--truth-deleted
          --null-roles 3` in td3 runs), PLAN.md C3's command. Its role-2 pick must equal the offline one.
Runs: n (normal, roles 2 and 3), td3 (role 3 truth-deleted on top of a normal role 2), td2 (role 2 alone,
truth-deleted), r1 (synr1, role 1 pseudo-hidden, only role 0 exact).

Saved per record (picks.npz): set, run, gid, role, truth, x_null, truth table rank at K=256 (x_truth_rank of the run
that gives B256), truth in list at 32/64/256, every variant's pick and confidence, the v1 rule at K=32 (descriptive),
whether every ACELP frame of the role is INACTIVE-coded (0x70-0x77), and for the tie-audio job (C4) the role-2 pick
each variant decoded role 3 on top of (ctx2_<v>) and each variant's saved chain score of its pick and of the truth
(pchain_<v>, tchain_<v>; NaN when the truth is not listed).
"""
import hashlib
import json
from pathlib import Path
import pickle
import subprocess
import sys

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT/'examples/dec03/v4-k64'))
import analyse as AN  # noqa: E402  (unchanged; key16, softmax_pick, v1_rule_v1pick, densities_equal, FROZEN_FIELDS)

PC = ROOT/'work/v4-k256-prep/role3-calib'
W = ROOT/'work/v4-k64'
V3 = ROOT/'work/dec03-rerank/model-v3-signed-nostatic.pkl'
LSFK = 'examples/dec03/v4-k64/lsf_joint_k.py'
SETS = ('vb05', 'am02')
RUNS = ('n', 'td3', 'td2', 'r1')
VARS = ('v3_32', 'v3_64', 'B256', 'C256')
NG = 250
SYN = {s: ROOT/f'work/syn/{s}/syn.npz' for s in SETS}
NULLOPT = {'n': [], 'td3': ['--truth-deleted', '--null-roles', '3']}


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def rdir(s, run):
    return s + ('' if run == 'n' else '-' + run)


def cat(d, tag):
    zs = [np.load(d/f'joint{tag}-{p}.npz') for p in ('a1', 'a2')]
    return {f: np.concatenate([z[f] for z in zs]) for f in zs[0].files}


def chain_at(top, chain, key):
    h = np.flatnonzero(top == key)
    return float(chain[h[0]]) if len(h) else float('nan')


_PLAIN = {}


def inactive(s, gid, role):
    if s not in _PLAIN:
        _PLAIN[s] = np.load(SYN[s])['plain']
    plain = _PLAIN[s]
    out = np.zeros(len(gid), bool)
    for i, (g, r) in enumerate(zip(gid, role)):
        m = plain[int(g), int(r)::4, 0].astype(int)
        ac = m[(m >= 0x50) & (m < 0xa0)]
        out[i] = len(ac) > 0 and bool(np.all((ac >= 0x70) & (ac <= 0x77)))
    return out


def density_diff(a, b):
    """Largest absolute and relative difference between two models' densities and prior (analyse.densities_equal's
    fields), and whether they are bit-identical."""
    out = dict(exact_equal=bool(AN.densities_equal(a, b)), max_abs=0.0, max_rel=0.0, components={})
    gms = [('static', a['static'], b['static'])] + [(f'pair{L}', a['pair'][L], b['pair'][L]) for L in sorted(b['pair'])]
    for nm, x, y in gms:
        for f in ('weights_', 'means_', 'covariances_', 'precisions_cholesky_'):
            u, v = getattr(x, f), getattr(y, f)
            d = float(np.max(np.abs(u - v)))
            out['components'][f'{nm}.{f}'] = d
            out['max_abs'] = max(out['max_abs'], d)
            out['max_rel'] = max(out['max_rel'], d/float(np.max(np.abs(v))))
    out['prior_equal'] = bool(set(a['prior']) == set(b['prior']) and all(np.array_equal(a['prior'][f], b['prior'][f])
                                                                         for f in b['prior']))
    return out


DENS = {}


def model(path):
    """v3 and the C256 model. PLAN.md relies on D8's check (densities and prior bit-identical to v3's) for the offline
    application to be exact. D8's check failed (line D, 18:23: pair GMMs differ in the last bits, relative <= 3e-13,
    from the BLAS thread count; static GMM and prior identical), so this asserts only that the densities are the same
    fit up to rounding (relative difference < 1e-9, prior identical) and the `exact-check` step measures the offline
    application against integrated C256 runs."""
    v3 = pickle.load(open(V3, 'rb'))
    mc = pickle.load(open(path, 'rb'))
    DENS.update(density_diff(mc, v3))
    assert DENS['prior_equal'] and DENS['max_rel'] < 1e-9, ('C256 densities are not v3\'s up to rounding', DENS)
    return v3, mc


def recs_23(s, run, v3, mc):
    d = W/'wider'/rdir(s, run)
    J, E = cat(d, '256'), cat(d, '64e')
    Z0 = np.load(W/rdir(s, run)/'joint32.npz')
    m = Z0['gid'] < NG
    Z = {f: Z0[f][m] for f in Z0.files}
    assert (J['gid'] == E['gid']).all() and (J['role'] == E['role']).all()
    assert (J['gid'] == Z['gid']).all() and (J['role'] == Z['role']).all() and (J['gid'] < NG).all()
    n = len(J['gid'])
    R = dict(gid=J['gid'].astype(int), role=J['role'].astype(int), truth=AN.key16(J, 't0', 't1'),
             x_null=J['x_null'].astype(int) if 'x_null' in J else np.zeros(n, int), truth_rank=J['x_truth_rank'].astype(int),
             src64=J['x_e_src'].astype(int))
    assert (AN.key16(Z, 't0', 't1') == R['truth']).all()
    R['inl32'], R['inl64'], R['inl256'] = (Z['truth_in_top'].astype(bool), E['truth_in_top'].astype(bool),
                                           J['truth_in_top'].astype(bool))
    R['v1acc32'] = AN.v1_rule_v1pick(Z)
    src = {'v3_32': Z, 'v3_64': E, 'B256': J}
    for v, A_ in src.items():
        R[f'pick_{v}'], R[f'conf_{v}'] = AN.key16(A_), A_['conf'].astype(float)
    pc, cc = np.zeros(n, int), np.zeros(n)
    chk = dict(v3_offline_picks_equal_in_run=0, v3_offline_conf_max_abs_diff=0.0)
    for i in range(n):
        top = J['top_keys'][i][:256]
        pc[i], cc[i] = AN.softmax_pick(J['y_F'][i], mc['w'], top)
        pv, cv = AN.softmax_pick(J['y_F'][i], v3['w'], top)
        chk['v3_offline_picks_equal_in_run'] += int(pv == R['pick_B256'][i])
        chk['v3_offline_conf_max_abs_diff'] = max(chk['v3_offline_conf_max_abs_diff'], abs(cv - R['conf_B256'][i]))
    R['pick_C256'], R['conf_C256'] = pc, cc
    for v in VARS:
        A_ = src.get(v, J)
        R[f'pchain_{v}'] = np.array([chain_at(A_['top_keys'][i], A_['top_chain'][i], R[f'pick_{v}'][i]) for i in range(n)])
        R[f'tchain_{v}'] = np.array([chain_at(A_['top_keys'][i], A_['top_chain'][i], R['truth'][i]) for i in range(n)])
        r2 = {g: p for g, r, p in zip(R['gid'], R['role'], R[f'pick_{v}']) if r == 2}
        R[f'ctx2_{v}'] = np.array([r2.get(g, -1) if r == 3 else -1 for g, r in zip(R['gid'], R['role'])])
    # role-3 C256 records not exact: C256's role-2 pick differs from the in-run (B256) role-2 pick of the group
    R['approx'] = np.array([r == 3 and c != b for r, c, b in zip(R['role'], R['ctx2_C256'], R['ctx2_B256'])])
    R['fixed_up'], R['exact_replaced'] = np.zeros(n, bool), np.zeros(n, bool)
    chk['records'] = n
    return R, chk


def recs_r1(s, v3, mc):
    d = PC/'synr1'/s
    J, E = np.load(d/'joint256.npz'), np.load(d/'joint32e.npz')
    assert (J['gid'] == E['gid']).all() and (J['role'] == 1).all() and (J['gid'] < NG).all()
    n = len(J['gid'])
    R = dict(gid=J['gid'].astype(int), role=J['role'].astype(int), truth=AN.key16(J, 't0', 't1'), x_null=np.zeros(n, int),
             truth_rank=J['x_truth_rank'].astype(int), src64=np.zeros(n, int))
    ks = np.load(SYN[s])['ks']
    assert (R['truth'] == (ks[R['gid'], 11].astype(int) << 8 | ks[R['gid'], 12].astype(int))).all()
    R['inl32'], R['inl256'] = E['truth_in_top'].astype(bool), J['truth_in_top'].astype(bool)
    R['inl64'] = R['truth_rank'] < 64
    chk = dict(inl32_equals_rank_lt_32=bool((R['inl32'] == (R['truth_rank'] < 32)).all()),
               inl256_equals_rank_lt_256=bool((R['inl256'] == (R['truth_rank'] < 256)).all()))
    R['v1acc32'] = AN.v1_rule_v1pick(E)
    R['pick_v3_32'], R['conf_v3_32'] = AN.key16(E), E['conf'].astype(float)
    R['pick_B256'], R['conf_B256'] = AN.key16(J), J['conf'].astype(float)
    p64, c64, pc, cc = (np.zeros(n, int), np.zeros(n), np.zeros(n, int), np.zeros(n))
    chk.update(v3_offline_picks_equal_in_run=0, v3_offline_conf_max_abs_diff=0.0, v3_offline_32_equal_emulated=0)
    for i in range(n):
        top, F = J['top_keys'][i][:256], J['y_F'][i]
        p64[i], c64[i] = AN.softmax_pick(F[:64], v3['w'], top[:64])
        pc[i], cc[i] = AN.softmax_pick(F, mc['w'], top)
        pv, cv = AN.softmax_pick(F, v3['w'], top)
        chk['v3_offline_picks_equal_in_run'] += int(pv == R['pick_B256'][i])
        chk['v3_offline_conf_max_abs_diff'] = max(chk['v3_offline_conf_max_abs_diff'], abs(cv - R['conf_B256'][i]))
        p32, c32 = AN.softmax_pick(F[:32], v3['w'], top[:32])
        chk['v3_offline_32_equal_emulated'] += int(p32 == R['pick_v3_32'][i] and c32 == R['conf_v3_32'][i])
    R['pick_v3_64'], R['conf_v3_64'], R['pick_C256'], R['conf_C256'] = p64, c64, pc, cc
    for v in VARS:
        A_ = E if v == 'v3_32' else J
        R[f'pchain_{v}'] = np.array([chain_at(A_['top_keys'][i], A_['top_chain'][i], R[f'pick_{v}'][i]) for i in range(n)])
        R[f'tchain_{v}'] = np.array([chain_at(A_['top_keys'][i], A_['top_chain'][i], R['truth'][i]) for i in range(n)])
        R[f'ctx2_{v}'] = np.full(n, -1)
    R['approx'], R['fixed_up'], R['exact_replaced'] = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
    chk['records'] = n
    return R, chk


FIXDIR = PC/'calib'/'fixup'


def fixup_path(s, run, g):
    return FIXDIR/f'{rdir(s, run)}-g{g}.npz'


def apply_fixups(R, s, run, mc_path):
    info = dict(applied=0, missing=[])
    for i in np.flatnonzero(R['approx']):
        g = int(R['gid'][i])
        f = fixup_path(s, run, g)
        if not f.exists():
            info['missing'].append(g)
            continue
        z = np.load(f)
        j2, j3 = np.flatnonzero(z['role'] == 2), np.flatnonzero(z['role'] == 3)
        i2 = np.flatnonzero((R['gid'] == g) & (R['role'] == 2))[0]
        assert len(j2) == 1 and len(j3) == 1 and int(z['gid'][j3[0]]) == g
        p2 = int(AN.key16(z)[j2[0]])
        assert p2 == int(R['pick_C256'][i2]), (s, run, g, 'fixup role-2 pick differs from the offline C256 pick')
        assert abs(float(z['conf'][j2[0]]) - R['conf_C256'][i2]) < 1e-9
        assert int(AN.key16(z, 't0', 't1')[j3[0]]) == int(R['truth'][i])
        j = j3[0]
        R['pick_C256'][i], R['conf_C256'][i] = int(AN.key16(z)[j]), float(z['conf'][j])
        R['pchain_C256'][i] = chain_at(z['top_keys'][j], z['top_chain'][j], R['pick_C256'][i])
        R['tchain_C256'][i] = chain_at(z['top_keys'][j], z['top_chain'][j], R['truth'][i])
        R.setdefault('fix_truth_rank', {})[g] = int(z['x_truth_rank'][j])
        R.setdefault('fix_inl256', {})[g] = bool(z['truth_in_top'][j])
        R['approx'][i], R['fixed_up'][i] = False, True
        info['applied'] += 1
    return info


def build(mc_path, fix, runs=RUNS):
    v3, mc = model(mc_path)
    allR, checks = [], {}
    for s in SETS:
        for run in runs:
            R, chk = recs_r1(s, v3, mc) if run == 'r1' else recs_23(s, run, v3, mc)
            if fix and run in NULLOPT:
                chk['fixups'] = apply_fixups(R, s, run, mc_path)
            R['inactive'] = inactive(s, R['gid'], R['role'])
            R['set'] = np.full(len(R['gid']), SETS.index(s))
            R['run'] = np.full(len(R['gid']), RUNS.index(run))
            checks[rdir(s, run)] = chk
            allR.append((s, run, R))
    return allR, checks, v3, mc


EXDIR = PC/'calib'/'exact'


def exact_list(allR):
    """Groups for the exactness check of the offline C256 application (fixed before any C256 pick was looked at):
    every group with a role-1 (synr1) or role-2/3 (normal run) record where the offline C256 pick differs from v3_32's
    or B256's pick, plus gids 0, 1, 2 of each set; normal-run groups already in the fixup list are covered by their
    fixup run (the same command)."""
    out = {}
    for s, run, R in allR:
        if run not in ('n', 'r1'):
            continue
        d = (R['pick_C256'] != R['pick_v3_32']) | (R['pick_C256'] != R['pick_B256'])
        gs = set(int(g) for g in R['gid'][d]) | {0, 1, 2}
        if run == 'n':
            gs -= set(int(g) for g in R['gid'][R['approx']])
        out[rdir(s, run)] = sorted(g for g in gs if g in set(int(x) for x in R['gid']))
    return out


def exact_cmd(s, run, g, mc_path, o):
    mode, roles = ('synr1', '1') if run == 'r1' else ('syn', '2,3')
    return ['python3', LSFK, mode, str(SYN[s].relative_to(ROOT)), str(o.relative_to(ROOT)), '--roles', roles, '--skip',
            str(g), '--groups', '1', '--rerank', str(mc_path.relative_to(ROOT)), '--chain-k', '256']


def exact_compare(allR, mc):
    """Integrated C256 runs (C256's own densities in the search) against the offline application (y_F, computed under
    v3's densities, times w_C256). Compared: role 1 (synr1) and role 2 (normal run), whose search context does not
    depend on another pick; role 3 where the integrated role-2 pick equals the in-run (B256) role-2 pick (the wider
    run's role-3 context). If an integrated pick differs from the offline one, the integrated record replaces it (for a
    role-2 difference, the group's role-3 record too, solved there on top of C256's own role-2 pick)."""
    rows, mx_u, mx_c, n_pick_diff, n_cmp = [], 0.0, 0.0, 0, 0
    for s, run, R in allR:
        if run not in ('n', 'r1'):
            continue
        J = cat(W/'wider'/s, '256') if run == 'n' else dict(np.load(PC/'synr1'/s/'joint256.npz'))
        for g in sorted(set(int(x) for x in R['gid'])):
            f = EXDIR/f'{rdir(s, run)}-g{g}.npz'
            if not f.exists() and run == 'n' and fixup_path(s, run, g).exists():
                f = fixup_path(s, run, g)
            if not f.exists():
                continue
            z = np.load(f)
            zk = AN.key16(z)
            j2 = np.flatnonzero(z['role'] == 2)
            i2 = np.flatnonzero((R['gid'] == g) & (R['role'] == 2))
            r2_differs = bool(len(j2) and len(i2) and int(zk[j2[0]]) != int(R['pick_C256'][i2[0]]))
            for j in range(len(z['gid'])):
                r = int(z['role'][j])
                ir = np.flatnonzero((R['gid'] == g) & (R['role'] == r))[0]
                if r == 3 and len(j2) and len(i2) and int(zk[j2[0]]) != int(R['pick_B256'][i2[0]]) and not r2_differs:
                    continue                      # a fixup record (role 3 on top of a role-2 pick v3 did not make)
                i = np.flatnonzero((J['gid'] == g) & (J['role'] == r))[0]
                row = dict(set=s, run=run, gid=g, role=r, file=str(f.relative_to(ROOT)))
                if not (r == 3 and r2_differs):
                    row['top_keys_equal'] = bool(np.array_equal(z['top_keys'][j][:256], J['top_keys'][i][:256]))
                    row['max_abs_util_diff'] = float(np.max(np.abs(J['y_F'][i] @ mc['w'] - z['x_top_util'][j][:256])))
                    mx_u = max(mx_u, row['max_abs_util_diff'])
                row['pick_equal'] = int(zk[j]) == int(R['pick_C256'][ir])
                row['conf_abs_diff'] = abs(float(z['conf'][j]) - float(R['conf_C256'][ir]))
                mx_c = max(mx_c, row['conf_abs_diff']) if row['pick_equal'] else mx_c
                rows.append(row)
                n_cmp += 1
                if not row['pick_equal'] or (r == 3 and r2_differs):
                    n_pick_diff += int(not row['pick_equal'])
                    R['pick_C256'][ir], R['conf_C256'][ir] = int(zk[j]), float(z['conf'][j])
                    R['pchain_C256'][ir] = chain_at(z['top_keys'][j], z['top_chain'][j], int(zk[j]))
                    R['tchain_C256'][ir] = chain_at(z['top_keys'][j], z['top_chain'][j], int(R['truth'][ir]))
                    R['exact_replaced'][ir] = True
            if r2_differs:
                i3 = np.flatnonzero((R['gid'] == g) & (R['role'] == 3))
                if len(i3):
                    R['ctx2_C256'][i3[0]] = int(zk[j2[0]])
    return dict(records_compared=n_cmp, max_abs_util_diff=mx_u, max_conf_abs_diff_same_pick=mx_c,
                picks_differ=n_pick_diff, all_top_keys_equal=all(r.get('top_keys_equal', True) for r in rows), rows=rows)


def fixup_list(allR):
    out = {}
    for s, run, R in allR:
        if run in NULLOPT:
            out[rdir(s, run)] = sorted({int(g) for g in R['gid'][R['approx']]})
    return out


def listen_joints(allR):
    """joint files for syn_listen.py (frozen fields only): k32-v3 = the K=32 run (gid < 250); k256-c256 = the K=256
    run's frozen fields with k0, k1, conf replaced by C256's picks (fixups applied)."""
    L = PC/'listen'
    L.mkdir(parents=True, exist_ok=True)
    info = {}
    for s, run, R in allR:
        if run != 'n':
            continue
        Z0 = np.load(W/s/'joint32.npz')
        m = Z0['gid'] < NG
        Z = {f: Z0[f][m] for f in AN.FROZEN_FIELDS}
        np.savez_compressed(L/f'{s}-k32-v3.npz', **Z)
        J = cat(W/'wider'/s, '256')
        Jc = {f: J[f].copy() for f in AN.FROZEN_FIELDS}
        assert (Jc['gid'] == R['gid']).all() and (Jc['role'] == R['role']).all()
        Jc['k0'] = (R['pick_C256'] >> 8).astype(J['k0'].dtype)
        Jc['k1'] = (R['pick_C256'] & 255).astype(J['k1'].dtype)
        Jc['conf'] = R['conf_C256'].astype(J['conf'].dtype)
        np.savez_compressed(L/f'{s}-k256-c256.npz', **Jc)
        # the in-run v3 K=256 joint (B256), for reference only
        info[s] = {'k32-v3': sha(L/f'{s}-k32-v3.npz'), 'k256-c256': sha(L/f'{s}-k256-c256.npz'),
                   'k32_records': int(m.sum()), 'k256_records': int(len(Jc['gid']))}
    return info


def save(allR, path):
    keys = [k for k in allR[0][2] if isinstance(allR[0][2][k], np.ndarray)]
    flat = {k: np.concatenate([R[k] for _, _, R in allR]) for k in keys}
    tr_c = flat['truth_rank'].copy()
    inl_c = flat['inl256'].copy()
    off = 0
    for s, run, R in allR:          # the C256 context's truth rank and listing for fixed-up role-3 records
        for g, v in R.get('fix_truth_rank', {}).items():
            i = off + np.flatnonzero((R['gid'] == g) & (R['role'] == 3))[0]
            tr_c[i], inl_c[i] = v, R['fix_inl256'][g]
        off += len(R['gid'])
    flat['truth_rank_C256ctx'], flat['inl256_C256ctx'] = tr_c, inl_c
    np.savez_compressed(path, **flat)
    return {k: list(v.shape) for k, v in flat.items()}


def main():
    cmd = sys.argv[1]
    mc_path = Path(sys.argv[sys.argv.index('--model') + 1])
    if not mc_path.is_absolute():
        mc_path = ROOT/mc_path
    C = PC/'calib'
    if '--test-out' in sys.argv:        # light test of `apply` on the existing role-2/3 data only (no synr1, no writes to C)
        C = Path(sys.argv[sys.argv.index('--test-out') + 1])
    C.mkdir(parents=True, exist_ok=True)
    if cmd == 'apply':
        allR, checks, v3, mc = build(mc_path, fix=False, runs=('n', 'td3', 'td2') if '--test-out' in sys.argv else RUNS)
        fl = fixup_list(allR)
        (C/'fixup-list.json').write_text(json.dumps(fl, indent=1))
        print('fixup list', json.dumps(fl))
        if '--test-out' not in sys.argv:
            el = exact_list(allR)
            (C/'exact-list.json').write_text(json.dumps(el, indent=1))
            print('exact-check list', json.dumps(el))
        print('densities against v3', json.dumps(DENS))
        print(json.dumps(checks, indent=1, default=float))
    elif cmd == 'exact':
        el = json.loads((C/'exact-list.json').read_text())
        EXDIR.mkdir(parents=True, exist_ok=True)
        for rd, gs in el.items():
            s, run = (rd.split('-') + ['n'])[:2]
            for g in gs:
                o = EXDIR/f'{rd}-g{g}.npz'
                if o.exists():
                    continue
                cmd_ = exact_cmd(s, run, g, mc_path, o)
                print('exact-check:', ' '.join(cmd_), flush=True)
                with open(o.with_suffix('.log'), 'w') as fh:
                    subprocess.run(cmd_, cwd=ROOT, check=True, stdout=fh, stderr=subprocess.STDOUT)
    elif cmd == 'fixups':
        fl = json.loads((C/'fixup-list.json').read_text())
        (C/'fixup').mkdir(exist_ok=True)
        for rd, gs in fl.items():
            s, run = (rd.split('-') + ['n'])[:2]
            for g in gs:
                o = fixup_path(s, run, g)
                if o.exists():
                    continue
                cmd_ = ['python3', LSFK, 'syn', str(SYN[s].relative_to(ROOT)), str(o.relative_to(ROOT)), '--roles', '2,3',
                        '--skip', str(g), '--groups', '1', '--rerank', str(mc_path.relative_to(ROOT)), '--chain-k', '256'] \
                    + NULLOPT[run]
                print('fixup:', ' '.join(cmd_), flush=True)
                with open(o.with_suffix('.log'), 'w') as fh:
                    subprocess.run(cmd_, cwd=ROOT, check=True, stdout=fh, stderr=subprocess.STDOUT)
    elif cmd == 'finish':
        allR, checks, v3, mc = build(mc_path, fix=True)
        remaining = {rdir(s, run): int(R['approx'].sum()) for s, run, R in allR}
        assert sum(remaining.values()) == 0, remaining
        ex = exact_compare(allR, mc)
        shapes = save(allR, C/'picks.npz')
        info = dict(model=str(mc_path.relative_to(ROOT)), model_sha256=sha(mc_path),
                    model_w=dict(zip(mc['feats'], np.asarray(mc['w']).tolist())),
                    v3_w=dict(zip(v3['feats'], np.asarray(v3['w']).tolist())),
                    densities_vs_v3=dict(DENS), exact_check=ex, exact_list=json.loads((C/'exact-list.json').read_text()),
                    checks=checks, approx_remaining=remaining,
                    fixup_list=json.loads((C/'fixup-list.json').read_text()), picks_arrays=shapes,
                    picks_sha256=sha(C/'picks.npz'), listen=listen_joints(allR))
        (C/'apply.json').write_text(json.dumps(info, indent=1, default=float))
        print(json.dumps(info, indent=1, default=float))


if __name__ == '__main__':
    main()
