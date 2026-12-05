#!/usr/bin/env python3
"""v4-k64 wider phase analysis (development data only): K=64 against K=256 for the hidden-role LSF search.

    python3 examples/dec03/v4-k64/wider_analyse.py fixup-list   # groups whose refit role-2 pick differs from v3's
    python3 examples/dec03/v4-k64/wider_analyse.py report       # writes examples/dec03/v4-k64/wider.json

Inputs: the wider_run.py outputs in work/v4-k64/wider/ (lsf_joint_w.py --chain-k 256 --emulate-k 64, v3 re-ranker in
the search, first 250 groups of vb05 and am02 as two jobs of 125 groups; normal runs, <set>-td3 = role 3
truth-deleted with role 2 normal, <set>-td2 = role 2 alone truth-deleted; the timing job), the measure phase's K=64
runs of the same groups (work/v4-k64/<run>/joint64-a.npz: the K=64 emulation must reproduce them field for field),
the analyse phase's synthetic feature pickles (work/v4-k64/analyse/feat-<run>.pkl: x_e_F must match them), the v3
model and the analyse phase's K=64 refit (work/v4-k64/analyse/model-k64-signed-nostatic.pkl).

Re-rankers. "v3" is the in-run pick and confidence (v3 weights on K-candidate lists). "refit" is the analyse phase's
chosen variant C (refit on DEV K=64 lists, signed, static density dropped) applied offline as softmax(F @ w) to the
saved features (y_F for K=256, x_e_F for K=64): the refit has the same densities and prior as v3 (checked), so F is
the refit's feature matrix too. A role-3 refit record is exact only where the refit's role-2 pick equals the in-run
role-2 pick of the same group at the same K (role 3 is decoded on top of role 2); others are replaced by one-group
integrated refit runs (work/v4-k64/wider/fixup/<run>-g<gid>.npz, lsf_joint_k.py --rerank REFIT --chain-k 256
--emulate-k 64) when they exist, else counted as approximate. Accept: confidence >= 0.7 for every variant (the band
rule needs DEV lists at the same K; DEV was not run at K=256, so 0.7 is not re-derived for K=256).

Intervals: group bootstrap (10,000 replicates, whole groups resampled; analyse.gboot) for paired differences,
Wilson for single proportions; McNemar exact for paired top-1.
"""
import hashlib
import json
from pathlib import Path
import pickle
import sys

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyse as A  # noqa: E402  (helpers only: statistics, densities_equal, v1 rule, jsonable)

ROOT, W = A.ROOT, A.W
WD = W/'wider'
SETS = ('vb05', 'am02')
PARTS = ('a1', 'a2')
THR = 0.7
K, KE = 256, 64
prop, diff_prop, diff_ratio, mcnemar, key16 = A.prop, A.diff_prop, A.diff_ratio, A.mcnemar, A.key16
fmt_p, fmt_d = A.fmt_p, A.fmt_d


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def cat(run, tag):
    zs = [np.load(WD/run/f'joint{tag}-{p}.npz') for p in PARTS]
    return {f: np.concatenate([z[f] for z in zs]) for f in zs[0].files}


def models():
    with open(A.V3, 'rb') as fh:
        v3 = pickle.load(fh)
    with open(A.REFIT, 'rb') as fh:
        rf = pickle.load(fh)
    return v3, rf


def load(run):
    J, E = cat(run, str(K)), cat(run, f'{KE}e')
    assert (J['gid'] == E['gid']).all() and (J['role'] == E['role']).all()
    return J, E


# ----------------------------------------------------------------------------------------------- checks
def regress(run):
    """The K=64 emulation against the measure phase's K=64 run of the same groups (frozen-format fields)."""
    J, E = load(run)
    M = np.load(W/run/'joint64-a.npz')
    same = len(E['gid']) == len(M['gid']) and bool((E['gid'] == M['gid']).all() and (E['role'] == M['role']).all())
    fields = [f for f in M.files if not f.startswith('x_')]
    bad = []
    if same:
        for f in fields:
            a, b = M[f], E[f]
            eq = np.array_equal(a, b, equal_nan=True) if a.dtype.kind == 'f' else np.array_equal(a, b)
            if not eq:
                bad.append(f)
    # the K=256 run's own x_e_ fields against its --emulate-out file
    e_ok = bool((key16(J, 'x_e_k0', 'x_e_k1') == key16(E)).all() and
                np.array_equal(J['x_e_conf'], E['conf'], equal_nan=True) and
                (key16(J, 'x_e_v1_k0', 'x_e_v1_k1') == key16(E, 'v1_k0', 'v1_k1')).all() and
                (J['x_e_truth_in_top'] == E['truth_in_top']).all() and np.array_equal(J['x_e_F'], E['y_F']))
    # table order does not depend on K: truth rank equal wherever the role's decoding state is the same
    st_same = J['x_e_src'] == 0
    tr_eq = bool((J['x_truth_rank'][st_same] == M['x_truth_rank'][st_same]).all()) if same else None
    return dict(records=len(E['gid']), measure_records=len(M['gid']), same_records=same, fields_compared=len(fields),
                fields_differ=bad, x_e_consistent=e_ok, truth_rank_equal_where_state_same=tr_eq,
                k64_track_roles=int((J['x_e_src'] == 1).sum()), measure_file=str((W/run/'joint64-a.npz').relative_to(ROOT)))


def feat_check(run, J, E):
    """x_e_F against the analyse phase's feature pickle of the measure-phase K=64 candidates (same groups)."""
    p = A.AD/f'feat-{run}.pkl'
    if not p.exists():
        return None
    with open(p, 'rb') as fh:
        feat = pickle.load(fh)
    n, mx, topeq = 0, 0.0, 0
    for i in range(len(J['gid'])):
        e = feat.get((int(J['gid'][i]), int(J['role'][i])))
        if e is None:
            continue
        n += 1
        topeq += int(np.array_equal(e['top'], E['top_keys'][i][:KE]))
        mx = max(mx, float(np.max(np.abs(e['F'] - J['x_e_F'][i]))))
    return dict(records=n, top_equal=topeq, max_abs_feature_diff=mx)


# ----------------------------------------------------------------------------------------------- per-record arrays
def records(run, v3, rf, fix=True):
    J, E = load(run)
    n = len(J['gid'])
    t = key16(J, 't0', 't1')
    out = dict(gid=J['gid'].astype(int), role=J['role'].astype(int), t=t,
               x_null=J['x_null'] if 'x_null' in J else np.zeros(n, int))
    out['p_v3'] = {KE: key16(E), K: key16(J)}
    out['c_v3'] = {KE: E['conf'].astype(float), K: J['conf'].astype(float)}
    out['p_v1'] = {KE: key16(E, 'v1_k0', 'v1_k1'), K: key16(J, 'v1_k0', 'v1_k1')}
    out['inl'] = {KE: E['truth_in_top'].astype(bool), K: J['truth_in_top'].astype(bool)}
    out['v1rule'] = {KE: A.v1_rule_v1pick(E), K: A.v1_rule_v1pick(J)}
    out['truth_rank'] = J['x_truth_rank'].astype(int)
    out['src'] = J['x_e_src'].astype(int)
    tops = {KE: E['top_keys'][:, :KE], K: J['top_keys'][:, :K]}
    topS = {KE: E['top_S'][:, :KE], K: J['top_S'][:, :K]}
    Fs = {KE: J['x_e_F'], K: J['y_F']}
    out['p_rf'], out['c_rf'] = {}, {}
    chk = {}
    for k in (KE, K):
        pr, cr = np.full(n, -1), np.full(n, np.nan)
        mx, peq, cmx = 0.0, 0, 0.0
        for i in range(n):
            F, top = Fs[k][i], tops[k][i]
            if k == K:
                mx = max(mx, float(np.max(np.abs(F @ v3['w'] - J['x_top_util'][i][:K]))))
            pv, cv = A.softmax_pick(F, v3['w'], top)
            peq += int(pv == out['p_v3'][k][i])
            cmx = max(cmx, abs(cv - out['c_v3'][k][i]))
            pr[i], cr[i] = A.softmax_pick(F, rf['w'], top)
        out['p_rf'][k], out['c_rf'][k] = pr, cr
        chk[k] = dict(max_abs_util_diff_vs_in_run=mx if k == K else None, v3_picks_equal_in_run=peq, records=n,
                      max_abs_conf_diff_vs_in_run=cmx)
    out['v3_check'] = chk
    # table-score ties: a wrong pick whose table score equals the truth's (the LSF-identical 8-key classes)
    out['tie'] = {}
    for k in (KE, K):
        for nm in ('v3', 'rf'):
            p = out[f'p_{nm}'][k]
            tie = np.zeros(n, bool)
            for i in range(n):
                if p[i] != t[i]:
                    h = np.flatnonzero(tops[k][i] == p[i])
                    tie[i] = len(h) and topS[k][i][h[0]] == (E if k == KE else J)['truth_score'][i]
            out['tie'][(nm, k)] = tie
    # refit role-3 exactness (role 3 sits on role 2's pick)
    out['approx'] = {}
    for k in (KE, K):
        r2v3 = {g: p for g, r, p in zip(out['gid'], out['role'], out['p_v3'][k]) if r == 2}
        r2rf = {g: p for g, r, p in zip(out['gid'], out['role'], out['p_rf'][k]) if r == 2}
        out['approx'][k] = np.array([r == 3 and g in r2rf and r2rf[g] != r2v3[g] for g, r in zip(out['gid'], out['role'])])
    out['fixups'] = {}
    if fix:
        for k in (KE, K):
            applied = 0
            for i in np.flatnonzero(out['approx'][k]):
                f = WD/'fixup'/f'{run}-g{out["gid"][i]}.npz'
                if not f.exists():
                    continue
                z = np.load(f)
                if k == KE:
                    ze = np.load(WD/'fixup'/f'{run}-g{out["gid"][i]}-e64.npz')
                    z = {q: ze[q] for q in ze.files}
                j3 = np.flatnonzero(z['role'] == 3)
                j2 = np.flatnonzero(z['role'] == 2)
                assert len(j2) and int(key16(z)[j2[0]]) == int(out['p_rf'][k][(out['gid'] == out['gid'][i]) & (out['role'] == 2)][0])
                out['p_rf'][k][i] = int(key16(z)[j3[0]])
                out['c_rf'][k][i] = float(z['conf'][j3[0]])
                out['approx'][k][i] = False
                applied += 1
            out['fixups'][k] = dict(applied=applied, remaining_approx=int(out['approx'][k].sum()))
    # context: the frozen K=32 result of the same groups (measure phase, emulated inside its K=64 run)
    p32 = W/run/'joint32-a.npz'
    if p32.exists():
        Z = np.load(p32)
        if len(Z['gid']) == n and (Z['gid'] == J['gid']).all() and (Z['role'] == J['role']).all():
            out['p_v3'][32], out['c_v3'][32] = key16(Z), Z['conf'].astype(float)
            out['inl'][32], out['v1rule'][32] = Z['truth_in_top'].astype(bool), A.v1_rule_v1pick(Z)
    out['J'], out['E'] = J, E
    return out


def k32_context(R, sel, keys):
    if 32 not in R['p_v3']:
        return None
    t = R['t']
    o32, o64, o256 = (R['p_v3'][k] == t for k in (32, KE, K))
    orf = R['p_rf'][K] == t
    a32 = R['c_v3'][32] >= THR
    arf = R['c_rf'][K] >= THR
    return dict(truth_in_list_k32=prop(R['inl'][32], sel), top1_v3_k32=prop(o32, sel), accepted_v3_k32=prop(a32, sel),
                correct_among_accepted_v3_k32=prop(o32, sel & a32),
                top1_diff_k256_v3_vs_k32_v3=diff_prop(keys, o32, o256, sel), mcnemar_k256_v3_vs_k32=mcnemar(o32[sel], o256[sel]),
                top1_diff_k256_refit_vs_k32_v3=diff_prop(keys, o32, orf, sel), mcnemar_k256_refit_vs_k32=mcnemar(o32[sel], orf[sel]),
                top1_diff_k64_v3_vs_k32_v3=diff_prop(keys, o32, o64, sel),
                correct_among_accepted_diff_k256_refit_vs_k32_v3=diff_ratio(keys[sel], (o32 & a32)[sel], a32[sel], (orf & arf)[sel], arf[sel]))


def approx_list(run, v3, rf):
    R = records(run, v3, rf, fix=False)
    return {k: sorted({int(g) for g in R['gid'][R['approx'][k]]}) for k in (KE, K)}


# ----------------------------------------------------------------------------------------------- paired K=64 vs K=256
def paired(R, sel, keys):
    t = R['t']
    d = dict(n=int(sel.sum()))
    ok = {nm: {k: R[f'p_{nm}'][k] == t for k in (KE, K)} for nm in ('v1', 'v3', 'rf')}
    rows = dict(truth_in_list=(R['inl'][KE], R['inl'][K]), top1_v1_pick=(ok['v1'][KE], ok['v1'][K]),
                top1_v3=(ok['v3'][KE], ok['v3'][K]), top1_refit=(ok['rf'][KE], ok['rf'][K]))
    for nm, (a, b) in rows.items():
        d[nm] = dict(k64=prop(a, sel), k256=prop(b, sel), diff=diff_prop(keys, a, b, sel), mcnemar=mcnemar(a[sel], b[sel]))
    for nm in ('v3', 'rf'):
        a64, a256 = R[f'c_{nm}'][KE] >= THR, R[f'c_{nm}'][K] >= THR
        o64, o256 = ok[nm][KE], ok[nm][K]
        s = sel
        d[f'accept_{nm}'] = dict(
            accepted=dict(k64=prop(a64, s), k256=prop(a256, s), diff=diff_prop(keys, a64, a256, s)),
            correct_among_accepted=dict(k64=prop(o64, s & a64), k256=prop(o256, s & a256),
                                        diff=diff_ratio(keys[s], (o64 & a64)[s], a64[s], (o256 & a256)[s], a256[s])),
            correct_among_rejected=dict(k64=prop(o64, s & ~a64), k256=prop(o256, s & ~a256)),
            accepted_and_correct=dict(k64=prop(o64 & a64, s), k256=prop(o256 & a256, s),
                                      diff=diff_prop(keys, o64 & a64, o256 & a256, s)),
            natural_misses=dict(k64=prop(a64, s & ~R['inl'][KE]), k256=prop(a256, s & ~R['inl'][K])))
    d['refit_approx_roles'] = {str(k): int((R['approx'][k] & sel).sum()) for k in (KE, K)}
    d['wrong_pick_table_tie_with_truth'] = {f'{nm}_k{k}': int((R['tie'][(nm, k)] & sel).sum())
                                            for nm in ('v3', 'rf') for k in (KE, K)}
    # roles newly in the list, and what the pick does with them
    new = sel & ~R['inl'][KE] & R['inl'][K]
    d['newly_listed'] = dict(n=int(new.sum()), truth_rank=sorted(int(x) for x in R['truth_rank'][new]),
                             correct_v3_k256=int((ok['v3'][K] & new).sum()), correct_refit_k256=int((ok['rf'][K] & new).sum()))
    ch = []
    for nm in ('v3', 'rf'):
        for i in np.flatnonzero(sel & (ok[nm][KE] != ok[nm][K])):
            ch.append(dict(model=nm, gid=int(R['gid'][i]), role=int(R['role'][i]), change='fixed' if ok[nm][K][i] else 'lost',
                           truth_rank=int(R['truth_rank'][i]), conf64=float(R[f'c_{nm}'][KE][i]),
                           conf256=float(R[f'c_{nm}'][K][i]),
                           pick256_table_rank=int(next(iter(np.flatnonzero(R['J']['top_keys'][i][:K] == R[f'p_{nm}'][K][i])), -1))))
    d['changes'] = ch
    d['k32_context'] = k32_context(R, sel, keys)
    return d


def bands(conf, hit, sel):
    return A.band_table(conf[sel], hit[sel])


def diag(R, sel):
    tr = R['truth_rank'][sel]
    out = {f'truth_in_top_{k}': float(np.mean((tr >= 0) & (tr < k))) for k in (32, 64, 128, 256, 512, 1024)}
    out['k64_misses_by_rank'] = {'64-127': int(((tr >= 64) & (tr < 128)).sum()), '128-255': int(((tr >= 128) & (tr < 256)).sum()),
                                 '256-1023': int(((tr >= 256) & (tr < 1024)).sum()), '>=1024': int((tr >= 1024).sum())}
    out['n'] = int(sel.sum())
    return out


# ----------------------------------------------------------------------------------------------- nulls
def null_block(R, r):
    m = (R['role'] == r) & (R['x_null'] == 1)
    keys = R['gid']
    t = R['t']
    d = dict(role=r, n=int(m.sum()),
             sanity=dict(pick_equals_truth=int(sum(int((R[f'p_{nm}'][k] == t)[m].sum()) for nm in ('v3', 'rf', 'v1') for k in (KE, K))),
                         truth_in_list=int(sum(int(R['inl'][k][m].sum()) for k in (KE, K))),
                         full_eq_slots_nonzero=int((R['J']['x_td_full_eq_slots'][m] != 0).sum()),
                         removed_not_equal_slots_nonzero=int((R['J']['x_td_removed_not_full_eq_slots'][m] > 0).sum())))
    for nm in ('v3', 'rf'):
        a64, a256 = R[f'c_{nm}'][KE] >= THR, R[f'c_{nm}'][K] >= THR
        d[f'accept_{nm}_0p7'] = dict(k64=prop(a64, m), k256=prop(a256, m), diff=diff_prop(keys, a64, a256, m),
                                     conf_q10_50_90_k64=[float(x) for x in np.quantile(R[f'c_{nm}'][KE][m], [0.1, 0.5, 0.9])],
                                     conf_q10_50_90_k256=[float(x) for x in np.quantile(R[f'c_{nm}'][K][m], [0.1, 0.5, 0.9])])
    if 32 in R['c_v3']:
        d['accept_v3_0p7_k32'] = prop(R['c_v3'][32] >= THR, m)
        d['v1_rule_k32'] = prop(R['v1rule'][32], m)
        d['diff_k256_refit_vs_k32_v3'] = diff_prop(keys, R['c_v3'][32] >= THR, R['c_rf'][K] >= THR, m)
    d['v1_rule'] = dict(k64=prop(R['v1rule'][KE], m), k256=prop(R['v1rule'][K], m),
                        diff=diff_prop(keys, R['v1rule'][KE], R['v1rule'][K], m))
    d['refit_approx_roles'] = {str(k): int((R['approx'][k] & m).sum()) for k in (KE, K)}
    return d


def role2_matches_normal(Rn, Rnull):
    """In a td3 run role 2 is solved normally: its picks and confidences must equal the normal run's."""
    a = {(int(g)): i for i, (g, r) in enumerate(zip(Rn['gid'], Rn['role'])) if r == 2}
    bad = 0
    n = 0
    for i, (g, r) in enumerate(zip(Rnull['gid'], Rnull['role'])):
        if r != 2:
            continue
        j = a[int(g)]
        n += 1
        for k in (KE, K):
            bad += int(Rn['p_v3'][k][j] != Rnull['p_v3'][k][i] or Rn['c_v3'][k][j] != Rnull['c_v3'][k][i])
    return dict(role2_records=n, mismatches=bad)


# ----------------------------------------------------------------------------------------------- cost
def cost():
    jobs = [json.loads(x) for x in (WD/'jobs.jsonl').read_text().splitlines() if x.strip()]
    lsf = [j for j in jobs if j['kind'].startswith('lsf_syn_wider') and j['rc'] == 0]
    per = {}
    for j in lsf:
        # overlap with other jobs of this driver
        t0, t1 = j['start'], j['end']
        ov = [o['name'] for o in lsf if o is not j and o['start'] < t1 and o['end'] > t0]
        per[j['name']] = dict(wall_s=j['wall_s'], paused_s=j['paused_s'], groups=125,
                              per_group_s=round((j['wall_s'] - j['paused_s'])/125, 2), overlapped_with=ov,
                              eval_busy_seen=j['eval_busy_seen'])
    res = dict(jobs=per)
    tm = WD/'timing'/'times.txt'
    if tm.exists():
        rows = [x.split() for x in tm.read_text().splitlines() if x.strip()]
        t = {}
        for part, k, s in rows:
            t.setdefault(int(k), []).append(float(s))
        res['timing_blocks_s'] = {str(k): v for k, v in t.items()}
        res['timing_per_group_s'] = {str(k): round(sum(v)/(15*len(v)), 2) for k, v in t.items()}
        if 64 in t and 256 in t:
            res['timing_increase_k256_over_k64'] = round(sum(t[256])/sum(t[64]) - 1, 3)
            res['timing_extra_s_per_candidate_per_role'] = round((sum(t[256]) - sum(t[64]))/(15*len(t[64]))/(2*(256 - 64)), 4)
        tj = [j for j in jobs if j['name'] == 'timing-am02-k64-k256']
        if tj:
            res['timing_job'] = dict(start=tj[-1]['start'], end=tj[-1]['end'], eval_busy_seen=tj[-1]['eval_busy_seen'])
            ov = [o['name'] for o in lsf if o['start'] < tj[-1]['end'] and o['end'] > tj[-1]['start']]
            res['timing_job']['overlapped_with'] = ov
    try:
        prev = json.loads((HERE/'results.json').read_text()).get('cost', {})
        res['analyse_phase_timing_per_group_s'] = {k: v for k, v in prev.items() if k.startswith('timing_am02_k') and k.endswith('per_group_s')}
    except Exception:
        pass
    return res


# ----------------------------------------------------------------------------------------------- report
def report():
    v3, rf = models()
    out = dict(phase='v4-k64 wider (development data only): K=64 against K=256',
               groups='first 250 groups of each set (--skip 0 --groups 250; jobs a1 = groups 0-124, a2 = 125-249)',
               accept_threshold=THR, threshold_note='0.7 for v3 and the refit at both K; the band rule was not re-derived '
               'for K=256 (it needs DEV proxy lists at K=256, not run)',
               refit_model=str(A.REFIT.relative_to(ROOT)), densities_equal_v3_refit=A.densities_equal(v3, rf),
               k64_definition='exact K=64 result emulated inside the K=256 run (lsf_joint_k.py --emulate-k 64)')
    assert out['densities_equal_v3_refit']
    out['notes'] = [
        'Search: lsf_joint_w.py = lsf_joint_k.py imported unchanged plus the re-ranker features saved (y_F, x_e_F); '
        '--chain-k 256 --emulate-k 64 --rerank v3, roles 2,3 (td2: role 2 alone), no candidate pickles.',
        'K=64 is the exact --chain-k 64 result emulated inside the K=256 run (first 64 candidates by table rank; role 3 '
        're-solved on the K=64 track where role 2\'s K=64 and K=256 picks differ, x_e_src = 1). It reproduces the measure '
        'phase\'s K=64 runs of the same groups field for field (regression section).',
        'Groups: the first 250 of each set (vb05: 241 with hidden ACELP roles, am02: 250), fixed before any K=256 output '
        'existed. vb05 is the set the 93% diagnosis was made on (post hoc) and am02 informed v3\'s design.',
        'refit = the analyse phase\'s chosen variant C, applied offline to the saved features; role-3 records whose '
        'group has a refit role-2 pick different from v3\'s are replaced by one-group integrated refit runs (fixups).',
        'Accept threshold 0.7 everywhere. The frozen band rule needs DEV proxy lists at the same K; the DEV proxy was not '
        'run at K=256, so neither the threshold nor the DEV cross-capture top-1 (memo criterion b) is measured at K=256.',
        'Truth-deleted null: <set>-td3 = role 3 with the true key and every LSF-equivalent key removed before the top-K '
        'cut, role 2 solved normally (checked equal to the normal run); <set>-td2 = role 2 alone deleted. Every accepted '
        'null role is a false accept.',
        'K=32 numbers are context only: the frozen v3 result of the same groups from the measure phase (joint32-a.npz).',
        'No eSTOI was computed in this phase.']
    lines = []
    P = lines.append
    P(f"v4-k64 wider phase: K=64 (emulated, exact) against K=256, roles 2 and 3, {out['groups']}")
    out['regression'] = {run: regress(run) for run in ('vb05', 'am02', 'vb05-td3', 'am02-td3', 'vb05-td2', 'am02-td2')
                         if (WD/run/'joint256-a2.npz').exists()}
    P('== checks')
    for run, d in out['regression'].items():
        P(f"   {run}: emulated K=64 vs measure-phase {d['measure_file']}: same records {d['same_records']} ({d['records']}), "
          f"{d['fields_compared']} fields, differ {d['fields_differ']}; x_e_ consistent {d['x_e_consistent']}; truth rank equal "
          f"{d['truth_rank_equal_where_state_same']}; K=64 track roles {d['k64_track_roles']}")
    Rs = {}
    for run in out['regression']:
        Rs[run] = records(run, v3, rf)
        fc = feat_check(run, Rs[run]['J'], Rs[run]['E'])
        out['regression'][run]['feature_check_vs_analyse_feat_pkl'] = fc
        out['regression'][run]['v3_offline_check'] = {str(k): v for k, v in Rs[run]['v3_check'].items()}
        out['regression'][run]['refit_fixups'] = {str(k): v for k, v in Rs[run]['fixups'].items()}
        P(f"   {run}: x_e_F vs analyse feat pickle {fc}; v3 offline {Rs[run]['v3_check']}; refit fixups {Rs[run]['fixups']}")
    # ---- normal runs
    out['paired'] = {}
    out['diagnosis'] = {}
    out['bands_synthetic'] = {}
    P('== paired K=64 -> K=256 (normal runs); acc = conf >= 0.7')
    pool = {}
    for s in SETS:
        if s not in Rs:
            continue
        R = Rs[s]
        for r in (2, 3):
            sel = R['role'] == r
            d = paired(R, sel, R['gid'])
            out['paired'][f'{s}-role{r}'] = d
            show(P, f'{s} role {r}', d)
            r2ok = {g: p == t for g, rr, p, t in zip(R['gid'], R['role'], R['p_v3'][K], R['t']) if rr == 2}
            if r == 3:
                right = sel & np.array([r2ok.get(g, False) for g in R['gid']])
                out['diagnosis'][f'{s}-role3'] = dict(all=diag(R, sel), role2_right=diag(R, right), role2_wrong=diag(R, sel & ~right))
            else:
                out['diagnosis'][f'{s}-role2'] = dict(all=diag(R, sel))
            for nm in ('v3', 'rf'):
                for k in (KE, K):
                    out['bands_synthetic'][f'{s}-role{r}-{nm}-k{k}'] = bands(R[f'c_{nm}'][k], R[f'p_{nm}'][k] == R['t'], sel)
        pool[s] = R
    for r in (2, 3):
        if len(pool) == 2:
            C = concat([pool[s] for s in SETS], [i for i, s in enumerate(SETS)])
            sel = C['role'] == r
            d = paired(C, sel, C['gid'])
            out['paired'][f'pooled-role{r}'] = d
            show(P, f'synthetic pooled role {r}', d)
    P('== diagnosis: truth table rank in the K=256 run (role 3 split by role 2 right / wrong at K=256)')
    for k, d in out['diagnosis'].items():
        for part, x in d.items():
            P(f"   {k} {part}: n {x['n']} " + ' '.join(f"top-{q} {x[f'truth_in_top_{q}']:.3f}" for q in (64, 128, 256, 512, 1024))
              + f"  K=64 misses by rank {x['k64_misses_by_rank']}")
    # ---- nulls
    out['nulls'] = {}
    P('== truth-deleted nulls (acceptance = false-accept rate; every accepted null role is wrong)')
    for run, r in (('vb05-td3', 3), ('am02-td3', 3), ('vb05-td2', 2), ('am02-td2', 2)):
        if run not in Rs:
            continue
        d = null_block(Rs[run], r)
        if run.endswith('td3') and run.split('-')[0] in Rs:
            d['role2_equals_normal_run'] = role2_matches_normal(Rs[run.split('-')[0]], Rs[run])
        out['nulls'][run] = d
        P(f"-- {run} role {r} n {d['n']}  sanity {d['sanity']}" + (f"  role 2 = normal run: {d.get('role2_equals_normal_run')}" if 'role2_equals_normal_run' in d else ''))
        for nm in ('v3', 'rf'):
            x = d[f'accept_{nm}_0p7']
            P(f"   {nm} at 0.7: K=64 {fmt_p(x['k64'])}  K=256 {fmt_p(x['k256'])}  paired {fmt_d(x['diff'])}  conf q10/50/90 "
              f"{np.round(x['conf_q10_50_90_k64'], 3).tolist()} -> {np.round(x['conf_q10_50_90_k256'], 3).tolist()}")
        P(f"   v1 rule (v1 pick): K=64 {fmt_p(d['v1_rule']['k64'])}  K=256 {fmt_p(d['v1_rule']['k256'])}  paired {fmt_d(d['v1_rule']['diff'])};  refit approx roles {d['refit_approx_roles']}")
        if 'accept_v3_0p7_k32' in d:
            P(f"   K=32 v3 at 0.7 (frozen, same groups): {fmt_p(d['accept_v3_0p7_k32'])}; K=256 refit - K=32 v3 {fmt_d(d['diff_k256_refit_vs_k32_v3'])}; v1 rule K=32 {fmt_p(d['v1_rule_k32'])}")
    for r in (2, 3):
        runs = [x for x in (f'vb05-td{r}', f'am02-td{r}') if x in out['nulls']]
        if len(runs) == 2:
            C = concat([Rs[x] for x in runs], [0, 1])
            d = null_block(C, r)
            out['nulls'][f'pooled-td{r}'] = d
            for nm in ('v3', 'rf'):
                x = d[f'accept_{nm}_0p7']
                P(f"-- pooled td{r} {nm} at 0.7: K=64 {fmt_p(x['k64'])}  K=256 {fmt_p(x['k256'])}  paired {fmt_d(x['diff'])}")
    out['cost'] = cost()
    P('== cost')
    P('   ' + json.dumps(out['cost']))
    out['headline'] = headline(out)
    P('== headline')
    for k, v in out['headline'].items():
        P(f'   {k}: {v}')
    ins = [A.V3, A.REFIT, HERE/'lsf_joint_k.py', HERE/'lsf_joint_w.py', HERE/'rerank_k.py', HERE/'wider_run.py',
           HERE/'wider_timing.sh', HERE/'analyse.py', WD/'jobs.jsonl']
    for run in out['regression']:
        ins += [WD/run/f'joint{t}-{p}.npz' for t in (str(K), f'{KE}e') for p in PARTS] + [W/run/'joint64-a.npz']
        if (A.AD/f'feat-{run}.pkl').exists():
            ins.append(A.AD/f'feat-{run}.pkl')
    ins += sorted((WD/'fixup').glob('*.npz')) if (WD/'fixup').exists() else []
    out['inputs_sha256'] = {str(Path(p).relative_to(ROOT)): sha(p) for p in ins if Path(p).exists()}
    out['report_lines'] = lines
    (HERE/'wider.json').write_text(json.dumps(A.jsonable(out), indent=1) + '\n')
    (WD/'report.log').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))


def headline(out):
    """Compact numbers for the report (all taken from the sections above)."""
    h = {}

    def pd(x):
        return f"{x['k64']['p']:.3f} -> {x['k256']['p']:.3f} ({fmt_d(x['diff'])}, fixed/lost {x['mcnemar']['fixed']}/{x['mcnemar']['lost']}, McNemar p {x['mcnemar']['p']:.3g})"

    for key, d in out['paired'].items():
        h[f'{key} truth in list'] = f"{d['truth_in_list']['k64']['p']:.3f} -> {d['truth_in_list']['k256']['p']:.3f} ({fmt_d(d['truth_in_list']['diff'])})"
        h[f'{key} top-1 v3'] = pd(d['top1_v3'])
        h[f'{key} top-1 refit'] = pd(d['top1_refit'])
        for nm, lab in (('v3', 'v3'), ('rf', 'refit')):
            x = d[f'accept_{nm}']
            h[f'{key} {lab} accepted / correct|acc'] = (
                f"{x['accepted']['k64']['p']:.3f} -> {x['accepted']['k256']['p']:.3f} ({fmt_d(x['accepted']['diff'])}) / "
                f"{x['correct_among_accepted']['k64']['p']:.3f} -> {x['correct_among_accepted']['k256']['p']:.3f} ({fmt_d(x['correct_among_accepted']['diff'])})")
    for key, d in out['nulls'].items():
        for nm, lab in (('v3', 'v3'), ('rf', 'refit')):
            x = d[f'accept_{nm}_0p7']
            h[f'{key} truth-deleted acceptance {lab}'] = f"{fmt_p(x['k64'])} -> {fmt_p(x['k256'])} (paired {fmt_d(x['diff'])})"
    c = out.get('cost', {})
    if 'timing_per_group_s' in c:
        h['cost per group (timing job, K=64 / K=256)'] = f"{c['timing_per_group_s'].get('64')} s / {c['timing_per_group_s'].get('256')} s (+{100*c.get('timing_increase_k256_over_k64', float('nan')):.0f}%)"
    return h


def concat(Rl, idx):
    C = {}
    off = [int(i)*100000 for i in idx]
    C['gid'] = np.concatenate([R['gid'] + o for R, o in zip(Rl, off)])
    for f in ('role', 't', 'x_null', 'truth_rank', 'src'):
        C[f] = np.concatenate([R[f] for R in Rl])
    for f in ('p_v3', 'c_v3', 'p_v1', 'inl', 'v1rule', 'p_rf', 'c_rf', 'approx'):
        ks = [k for k in Rl[0][f] if all(k in R[f] for R in Rl)]
        C[f] = {k: np.concatenate([R[f][k] for R in Rl]) for k in ks}
    C['tie'] = {q: np.concatenate([R['tie'][q] for R in Rl]) for q in Rl[0]['tie']}
    C['J'] = {f: np.concatenate([R['J'][f] for R in Rl]) for f in ('top_keys', 'x_td_full_eq_slots', 'x_td_removed_not_full_eq_slots')
              if f in Rl[0]['J']}
    return C


def show(P, name, d):
    P(f"-- {name} (n {d['n']})")
    for nm in ('truth_in_list', 'top1_v1_pick', 'top1_v3', 'top1_refit'):
        x = d[nm]
        P(f"   {nm}: K=64 {fmt_p(x['k64'])}  K=256 {fmt_p(x['k256'])}  paired {fmt_d(x['diff'])}  fixed/lost {x['mcnemar']['fixed']}/{x['mcnemar']['lost']} p {x['mcnemar']['p']:.3g}")
    for nm in ('v3', 'rf'):
        x = d[f'accept_{nm}']
        P(f"   {nm}: accepted K=64 {fmt_p(x['accepted']['k64'])} K=256 {fmt_p(x['accepted']['k256'])} paired {fmt_d(x['accepted']['diff'])}")
        P(f"       correct|acc K=64 {fmt_p(x['correct_among_accepted']['k64'])} K=256 {fmt_p(x['correct_among_accepted']['k256'])} paired {fmt_d(x['correct_among_accepted']['diff'])}")
        P(f"       correct|rej K=64 {fmt_p(x['correct_among_rejected']['k64'])} K=256 {fmt_p(x['correct_among_rejected']['k256'])};  natural misses accepted K=64 {fmt_p(x['natural_misses']['k64'])} K=256 {fmt_p(x['natural_misses']['k256'])}")
    c = d.get('k32_context')
    if c:
        P(f"   K=32 v3 (frozen, same groups): truth in list {fmt_p(c['truth_in_list_k32'])} top-1 {fmt_p(c['top1_v3_k32'])} acc {fmt_p(c['accepted_v3_k32'])} c|acc {fmt_p(c['correct_among_accepted_v3_k32'])}")
        P(f"       top-1 K=256 v3 - K=32 v3 {fmt_d(c['top1_diff_k256_v3_vs_k32_v3'])} ({c['mcnemar_k256_v3_vs_k32']['fixed']}/{c['mcnemar_k256_v3_vs_k32']['lost']});"
          f" K=256 refit - K=32 v3 {fmt_d(c['top1_diff_k256_refit_vs_k32_v3'])} ({c['mcnemar_k256_refit_vs_k32']['fixed']}/{c['mcnemar_k256_refit_vs_k32']['lost']});"
          f" c|acc K=256 refit - K=32 v3 {fmt_d(c['correct_among_accepted_diff_k256_refit_vs_k32_v3'])}")
    P(f"   newly listed {d['newly_listed']};  refit approx {d['refit_approx_roles']};  wrong picks tied with truth {d['wrong_pick_table_tie_with_truth']}")
    for c in d['changes']:
        P(f"     {c}")


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'fixup-list':
        v3, rf = models()
        res = {}
        for run in ('vb05', 'am02', 'vb05-td3', 'am02-td3'):
            if (WD/run/'joint256-a2.npz').exists():
                res[run] = approx_list(run, v3, rf)
        print(json.dumps(res))
        (WD/'fixup-list.json').write_text(json.dumps(res, indent=1) + '\n')
    elif cmd == 'report':
        report()
