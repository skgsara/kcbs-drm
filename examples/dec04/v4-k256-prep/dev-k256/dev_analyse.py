#!/usr/bin/env python3
"""D9 (PLAN.md section 4, with section 5's conventions): the DEV proxy at K=256. Development data only.

    python3 dev_analyse.py --out work/v4-k256-prep/dev-k256/dev/report.json [--cv DIR] [--ties NPZ] [--kmax 256]

Inputs: the D6/D7 fold features (DIR/cvfold-<test>.pkl from cvfold_k.py: 256 rows per role of both captures under each
fold's training densities and prior, plus the test capture's truth-deleted roles) and D5's tie table (ties/dev.npz).
`--kmax 64 --cv work/v4-k64/analyse --ties none` runs the same code on the K=64 round's fold features (a test of the
reproduction checks; K=256 variants are then skipped).

Variants (PLAN.md, fixed before measurement). Within each fold the weights are fitted on the training capture only
(analyse.fit_w: rerank_k's conditional logit, --signed --drop static) and applied to the test capture:
  A        weights fitted on K=32 lists, applied to K=32 lists (the v3 recipe; reference)
  C64      fitted on K=64 lists, applied to K=64 lists (the K=64 round's C; regression only)
  C256     fitted on K=256 lists, applied to K=256 lists, cross-capture: the PRIMARY variant
  B256     A's weights on K=256 lists (secondary)
  C64@256  C64's weights on K=256 lists (secondary)
  B64      A's weights on K=64 lists (the K=64 round's B; regression only)

Scoring conventions (PLAN.md section 5): exact (pick == truth); lsf (exact, or a listed key whose saved whole-group
decode equals the truth's LSF vectors on every ACELP frame of the role: D5's lsf_equal_slots); audio (lsf and D5's
pcm_equal: int16 PCM bit-identical over all 60 frames in the chain re-score's context).

Statistics: analyse.py's wilson/prop/band_table/band_threshold/accept_stats/mcnemar/gboot unchanged. PLAN.md asks for
the group bootstrap "stratified by capture"; analyse.gboot resamples all (capture, gid) units together, so the primary
interval here is sboot (gboot's statements with the multinomial draw made within each capture; B = 10,000, seed
20261204), and analyse.gboot's unstratified interval and a 10-group-block bootstrap (units (capture, gid // 10),
stratified) are reported beside it. Decisions use sboot (fixed before D9 ran; see NOTES.md).

Decision rules (PLAN.md section 4, fixed before measurement):
  (b256)  pooled top-1 C256 - A: lower 95% bound > 0 under exact AND under audio scoring.
  (c256)  C256 correct-among-accepted at its band-rule threshold (audio scoring) minus A's at 0.7 (audio scoring),
          pooled point estimate >= 0.
  (d256)  fails iff C256's pooled truth-deleted acceptance at that threshold > the upper Wilson bound of A's at 0.7
          (from the K=256 truth-deleted runs' first 32 rows), or the paired interval (same null roles) of C256 - A has
          its lower bound > 0.
Regression checks: A reproduces work/dec03-rerank/rerank-cv-v3.json field for field; C64 reproduces results.json
dev_reranker.variants.C (per-capture top-1, band table, threshold, truth-deleted acceptance) and B64 its B; A's
truth-deleted acceptance at 0.7 reproduces variants.A (286/490). The script stops (exit 2) if A does not reproduce.
"""
import json
from pathlib import Path
import pickle
import sys
import time

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT/'examples/dec03/lsf-pair'))
sys.path.insert(0, str(ROOT/'examples/dec03/v4-k64'))
import analyse as AN  # noqa: E402  (unchanged; imported for its statistics, band rule and fold helpers)

PD = ROOT/'work/v4-k256-prep/dev-k256'
CAPS = ('dev1246', 'dev0448')
CV_V3 = ROOT/'work/dec03-rerank/rerank-cv-v3.json'
RES64 = ROOT/'examples/dec03/v4-k64/results.json'
SEED, B = 20261204, 10000
CONV = ('exact', 'lsf', 'audio')
FEATS = ('table', 'chain', 'prior', 'static', 'pair', 'nber', 'ninv')


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


# ------------------------------------------------------------------------------------------------ statistics
def sboot(keys, cols, fn, strata, B=B, seed=SEED):
    """analyse.gboot with the resampling done within each stratum (capture): whole units drawn with replacement,
    as many as the stratum holds. Returns dict(d, lo, hi), 95% percentile interval."""
    keys = np.asarray(keys)
    cols = np.asarray(cols, float)
    strata = np.asarray(strata)
    ug, inv = np.unique(keys, return_inverse=True, axis=0)
    inv = inv.ravel()
    G = np.zeros((len(ug), cols.shape[1]))
    np.add.at(G, inv, cols)
    ust = np.array([strata[inv == u][0] for u in range(len(ug))])
    groups = [np.flatnonzero(ust == s) for s in np.unique(ust)]
    rng = np.random.default_rng(seed)
    est = []
    with np.errstate(invalid='ignore', divide='ignore'):
        for b0 in range(0, B, 1000):
            nb = min(1000, B - b0)
            S = np.zeros((nb, cols.shape[1]))
            for g in groups:
                Cn = rng.multinomial(len(g), np.full(len(g), 1/len(g)), size=nb)
                S += Cn @ G[g]
            est.append(fn(S))
        est = np.concatenate(est)
        point = float(fn(G.sum(0)[None])[0])
    lo, hi = np.nanquantile(est, [0.025, 0.975])
    return dict(d=point, lo=float(lo), hi=float(hi))


def intervals(keys, strata, cols, fn):
    """The three intervals of one statistic: primary sboot, analyse.gboot (unstratified), 10-group blocks (sboot)."""
    blk = np.stack([np.asarray(keys)[:, 0], np.asarray(keys)[:, 1]//10], 1)
    return dict(sboot=sboot(keys, cols, fn, strata), gboot_unstratified=AN.gboot(keys, cols, fn),
                block10=sboot(blk, cols, fn, strata))


def paired_prop(keys, strata, a, b, sel=None):
    """mean(b) - mean(a) over sel; McNemar fixed/lost (b right, a wrong / a right, b wrong) and p."""
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    sel = np.ones(len(a), bool) if sel is None else np.asarray(sel, bool)
    c = np.stack([a*sel, b*sel, sel], 1).astype(float)
    out = intervals(keys, strata, c, lambda S: (S[:, 1] - S[:, 0])/S[:, 2])
    out['mcnemar'] = AN.mcnemar(a[sel], b[sel])
    out['a'], out['b'], out['n'] = float(a[sel].mean()), float(b[sel].mean()), int(sel.sum())
    return out


def ratio_diff(keys, strata, na, da, nb, db):
    c = np.stack([np.asarray(x, float) for x in (na, da, nb, db)], 1)
    return intervals(keys, strata, c, lambda S: S[:, 2]/S[:, 3] - S[:, 0]/S[:, 1])


def ece(conf, hit, nb=10):                          # critique.py's ece, statement for statement
    conf, hit = np.asarray(conf), np.asarray(hit, float)
    e = 0.0
    edges = np.linspace(0, 1, nb + 1)
    for i in range(nb):
        m = (conf >= edges[i]) & ((conf < edges[i + 1]) if i < nb - 1 else (conf <= 1))
        if m.any():
            e += m.mean()*abs(conf[m].mean() - hit[m].mean())
    return float(e)


def bands_mc(conf, hit):
    rows = AN.band_table(conf, hit)
    conf = np.asarray(conf)
    for r in rows:
        m = (conf >= r['lo']) & ((conf < r['hi']) if r['hi'] is not None else True)
        r['mean_conf'] = float(conf[m].mean()) if m.any() else None
    return rows


def policy(hit, conf, thr):
    """v2's policy rule (analyse.dev_analysis): solver_all_p_g if correct among rejected >= 0.5, else solver_p_g."""
    rej = np.asarray(hit, bool)[np.asarray(conf) < thr]
    return 'solver_all_p_g' if (len(rej) and rej.mean() >= 0.5) else 'solver_p_g'


# ------------------------------------------------------------------------------------------------ ties
def load_ties(path):
    """{(cap index, gid): (set of LSF-equivalent keys, set of audio-identical keys)} from tie_audio.py dev."""
    if path in (None, 'none'):
        return {}, None
    z = np.load(path)
    caps = [str(c) for c in z['caps']]
    assert tuple(caps) == CAPS, caps
    T = {}
    for i in range(len(z['key'])):
        k = (int(z['cap'][i]), int(z['gid'][i]))
        lsf, aud = T.setdefault(k, (set(), set()))
        if z['lsf_equal_slots'][i]:
            lsf.add(int(z['key'][i]))
            if z['pcm_equal'][i]:
                aud.add(int(z['key'][i]))
    return T, z


# ------------------------------------------------------------------------------------------------ folds
def run_folds(cvdir, kmax):
    folds = {t: pickle.load(open(Path(cvdir)/f'cvfold-{t}.pkl', 'rb')) for t in CAPS}
    V, TD, W, jsonA = {}, {}, {}, {}
    for test in CAPS:
        f = folds[test]
        train = f['train']
        trn, tst, tdr = f['rows'][('dev', train)], f['rows'][('dev', test)], f['rows'][('devtd', test)]
        ks = [k for k in (32, 64, 256) if k <= kmax]
        tr = {k: AN.cv_rows(trn, k) for k in ks}
        te = {k: AN.cv_rows(tst, k) for k in ks}
        td = {k: AN.cv_rows(tdr, k) for k in ks}
        fits = {k: AN.fit_w(tr[k]) for k in ks}
        jsonA[test] = AN.cv_json_fold(te[32], *fits[32])
        variants = [('A', 32, 32), ('C64', 64, 64), ('B64', 32, 64)]
        if kmax >= 256:
            variants += [('C256', 256, 256), ('B256', 32, 256), ('C64@256', 64, 256)]
        for name, kfit, kapp in variants:
            w, sd = fits[kfit]
            conf, hit, pick = AN.apply_w(te[kapp], w, sd)
            rows = te[kapp]
            V.setdefault(name, {})[test] = dict(conf=conf, hit=hit, pick=pick, kfit=kfit, kapp=kapp,
                                                inlist=np.array([r['y'] >= 0 for r in rows]),
                                                v1=np.array([r['v1'] for r in rows]), v1acc=np.array([r['acc'] for r in rows], bool),
                                                truth=np.array([r['truth'] for r in rows]), gid=np.array([r['gid'] for r in rows]))
            c_td, h_td, p_td = AN.apply_w(td[kapp], w, sd)
            assert not h_td.any()
            TD.setdefault(name, {})[test] = dict(conf=c_td, pick=p_td, v1acc=np.array([r['acc'] for r in td[kapp]], bool),
                                                 gid=np.array([r['gid'] for r in td[kapp]]))
            W.setdefault(name, {})[test] = dict(zip(FEATS, (w/sd).tolist()))
        for k in ks:
            TD.setdefault(f'_v1_K{k}', {})[test] = np.array([r['acc'] for r in td[k]], bool)
    return folds, V, TD, W, jsonA


def check_A(jsonA):
    resA = {c: jsonA[c] for c in CAPS}
    resA['pooled'] = AN.cv_json_pooled(resA)
    mine = json.loads(json.dumps(resA))
    ref = json.loads(CV_V3.read_text())
    mism = [f'{k}.{kk}' for k in ref for kk in ref[k] if mine[k].get(kk) != ref[k][kk]]
    return dict(ok=not mism, mismatched_fields=mism)


# ------------------------------------------------------------------------------------------------ main analysis
def main():
    t0 = time.time()
    out_p = Path(arg('--out', str(PD/'dev/report.json')))
    kmax = int(arg('--kmax', 256))
    cvdir = arg('--cv', str(PD/'cv'))
    T, tz = load_ties(arg('--ties', str(PD/'ties/dev.npz')))
    folds, V, TD, W, jsonA = run_folds(cvdir, kmax)
    out = dict(phase='v4-k256-prep line D, D9 (development; DRAFT: not frozen, not registered)', kmax=kmax, cv=str(cvdir),
               ties=arg('--ties', str(PD/'ties/dev.npz')), seed=SEED, B=B)
    out['check_A_reproduces_rerank_cv_v3'] = check_A(jsonA)
    print('A reproduces rerank-cv-v3.json:', out['check_A_reproduces_rerank_cv_v3'], flush=True)
    if not out['check_A_reproduces_rerank_cv_v3']['ok']:
        out_p.write_text(json.dumps(AN.jsonable(out), indent=1))
        print('REGRESSION CHECK FAILED (A): stop')
        sys.exit(2)

    names = list(V)
    cap_ix = np.concatenate([np.full(len(V['A'][c]['gid']), i) for i, c in enumerate(CAPS)])
    gid = np.concatenate([V['A'][c]['gid'] for c in CAPS])
    keys = np.stack([cap_ix, gid], 1)
    for nm in names:                                   # every variant scores the same roles in the same order
        assert np.array_equal(np.concatenate([V[nm][c]['gid'] for c in CAPS]), gid), nm
    truth = np.concatenate([V['A'][c]['truth'] for c in CAPS])

    def pooled(nm, f):
        return np.concatenate([V[nm][c][f] for c in CAPS])

    def conv_hit(nm, cv):
        pick = pooled(nm, 'pick')
        ex = pick == truth
        if cv == 'exact':
            return ex
        j = 0 if cv == 'lsf' else 1
        return ex | np.array([int(p) in T.get((int(ci), int(g)), (set(), set()))[j] for p, ci, g in zip(pick, cap_ix, gid)])

    td_cap = np.concatenate([np.full(len(TD['A'][c]['gid']), i) for i, c in enumerate(CAPS)])
    td_gid = np.concatenate([TD['A'][c]['gid'] for c in CAPS])
    td_keys = np.stack([td_cap, td_gid], 1)

    def tdp(nm, f):
        return np.concatenate([TD[nm][c][f] for c in CAPS])
    for nm in names:                                   # the null roles are the same, in the same order, for every variant
        assert np.array_equal(tdp(nm, 'gid'), td_gid), nm

    # ---------------- per variant, per convention
    D = {}
    for nm in names:
        conf = pooled(nm, 'conf')
        inl = pooled(nm, 'inlist')
        v1acc = pooled(nm, 'v1acc')
        ctd = tdp(nm, 'conf')
        v1td = tdp(nm, 'v1acc')
        d = dict(kfit=V[nm]['dev1246']['kfit'], kapp=V[nm]['dev1246']['kapp'], weights=W[nm],
                 truth_in_list=AN.prop(inl), natural_misses=int((~inl).sum()),
                 td_conf_quantiles=[float(x) for x in np.quantile(ctd, [0.1, 0.5, 0.9])],
                 td_v1_rule=AN.prop(v1td), conv={})
        for cv in CONV:
            hit = conv_hit(nm, cv)
            bt = bands_mc(conf, hit)
            thr = AN.band_threshold(bt)
            e = dict(top1={c: AN.prop(hit[cap_ix == i]) for i, c in enumerate(CAPS)} | {'pooled': AN.prop(hit)},
                     bands=bt, band_rule_threshold=thr, policy=policy(hit, conf, thr),
                     at_0p7=AN.accept_stats(hit, conf, 0.7), at_thr=AN.accept_stats(hit, conf, thr),
                     natural_misses_accepted_0p7=AN.prop(conf >= 0.7, ~inl), natural_misses_accepted_thr=AN.prop(conf >= thr, ~inl),
                     td_accepted_0p7={c: AN.prop(ctd[td_cap == i] >= 0.7) for i, c in enumerate(CAPS)} | {'pooled': AN.prop(ctd >= 0.7)},
                     td_accepted_thr={c: AN.prop(ctd[td_cap == i] >= thr) for i, c in enumerate(CAPS)} | {'pooled': AN.prop(ctd >= thr)},
                     td_gate_and_v1_0p7=AN.prop((ctd >= 0.7) & v1td), td_gate_and_v1_thr=AN.prop((ctd >= thr) & v1td),
                     normal_gate_and_v1_thr=dict(accepted=AN.prop((conf >= thr) & v1acc),
                                                 correct_among_accepted=AN.prop(hit, (conf >= thr) & v1acc)),
                     ece=ece(conf, hit))
            d['conv'][cv] = e
        D[nm] = d
    out['variants'] = D

    # ---------------- regression: C64 / B64 / A against the K=64 round's results.json
    R64 = json.loads(RES64.read_text())['dev_reranker']['variants']
    reg = {}
    for mine, ref in (('C64', 'C'), ('B64', 'B'), ('A', 'A')):
        e, r = AN.jsonable(D[mine]['conv']['exact']), R64[ref]
        chk = dict(top1=all(e['top1'][c] == r['top1'][c] for c in ('dev1246', 'dev0448', 'pooled')),
                   bands=[(b['lo'], b['n'], b['correct']) for b in e['bands']] == [(b['lo'], b['n'], b['correct']) for b in r['bands']],
                   threshold=e['band_rule_threshold'] == r['band_rule_threshold'],
                   policy=e['policy'] == r['primary_policy'],
                   td_accepted_0p7=e['td_accepted_0p7'] == r['td_accepted_0p7'],
                   td_accepted_thr=e['td_accepted_thr'] == r['td_accepted_thr'],
                   at_0p7=e['at_0p7'] == r['at_0p7'],
                   weights=all(np.allclose(list(D[mine]['weights'][c].values()), list(r['weights'][c].values()), rtol=0, atol=0)
                               for c in CAPS))
        chk['ok'] = all(chk.values())
        reg[f'{mine}_vs_results_{ref}'] = chk
    out['check_k64_round'] = reg
    print('K=64 round regression:', {k: v['ok'] for k, v in reg.items()}, flush=True)

    # ---------------- paired comparisons
    comps = [('C64', 'A'), ('B64', 'A')]
    if kmax >= 256:
        comps = [('C256', 'A'), ('C256', 'C64'), ('B256', 'A'), ('C64@256', 'A')] + comps
    P = {}
    tr256 = None
    if kmax >= 256:
        tr = []
        for c in CAPS:
            Jz = np.load(PD/'dev256'/f'joint-{c}-r1.npz')
            ix = {int(g): i for i, g in enumerate(Jz['gid'])}
            tr.append(Jz['x_truth_rank'][[ix[int(g)] for g in V['A'][c]['gid']]])
        tr256 = np.concatenate(tr)
    for b_, a_ in comps:
        pc = {}
        for cv in CONV:
            ha, hb = conv_hit(a_, cv), conv_hit(b_, cv)
            x = dict(pooled=paired_prop(keys, cap_ix, ha, hb),
                     per_cap={c: paired_prop(keys[cap_ix == i], cap_ix[cap_ix == i], ha[cap_ix == i], hb[cap_ix == i])
                              for i, c in enumerate(CAPS)})
            fx, ls = np.flatnonzero(~ha & hb), np.flatnonzero(ha & ~hb)
            x['fixed_roles'] = [dict(cap=CAPS[cap_ix[i]], gid=int(gid[i]), truth_rank=int(tr256[i]) if tr256 is not None else None) for i in fx]
            x['lost_roles'] = [dict(cap=CAPS[cap_ix[i]], gid=int(gid[i]), truth_rank=int(tr256[i]) if tr256 is not None else None) for i in ls]
            pc[cv] = x
        P[f'{b_}-{a_}'] = pc
    out['paired'] = P

    # ---------------- decision rules
    if kmax >= 256:
        dec = {}
        pe, pa = P['C256-A']['exact']['pooled'], P['C256-A']['audio']['pooled']
        dec['b256'] = dict(exact=pe['sboot'], audio=pa['sboot'], mcnemar_exact=pe['mcnemar'], mcnemar_audio=pa['mcnemar'],
                           pass_=bool(pe['sboot']['lo'] > 0 and pa['sboot']['lo'] > 0),
                           also_unstratified=dict(exact=pe['gboot_unstratified'], audio=pa['gboot_unstratified']),
                           also_block10=dict(exact=pe['block10'], audio=pa['block10']))
        thrC = D['C256']['conv']['audio']['band_rule_threshold']
        confA, confC = pooled('A', 'conf'), pooled('C256', 'conf')
        hA, hC = conv_hit('A', 'audio'), conv_hit('C256', 'audio')
        aA, aC = confA >= 0.7, confC >= thrC
        cA, cC = AN.prop(hA, aA), AN.prop(hC, aC)
        dec['c256'] = dict(thr_C256_audio=thrC, A_0p7=cA, C256_thr=cC, diff=cC['p'] - cA['p'],
                           interval=ratio_diff(keys, cap_ix, hA & aA, aA, hC & aC, aC), pass_=bool(cC['p'] - cA['p'] >= 0))
        tA, tC = tdp('A', 'conf') >= 0.7, tdp('C256', 'conf') >= thrC
        pA, pC = AN.prop(tA), AN.prop(tC)
        pi = paired_prop(td_keys, td_cap, tA, tC)
        above = pC['p'] > pA['hi']
        dec['d256'] = dict(thr_C256_audio=thrC, A_0p7=pA, C256_thr=pC, C256_above_A_wilson_upper=bool(above),
                           paired=pi, paired_lo_above_0=bool(pi['sboot']['lo'] > 0),
                           pass_=bool(not above and not pi['sboot']['lo'] > 0))
        dec['threshold_policy_C256'] = {cv: dict(threshold=D['C256']['conv'][cv]['band_rule_threshold'],
                                                 policy=D['C256']['conv'][cv]['policy']) for cv in CONV}
        dec['A_reference_td_0p7_reproduces_k64_round'] = AN.jsonable(pA) == R64['A']['td_accepted_0p7']['pooled']
        out['decisions'] = dec
        print('decisions:', {k: v.get('pass_') for k, v in dec.items() if isinstance(v, dict) and 'pass_' in v}, flush=True)

    # ---------------- ties summary (prerequisite 2 reporting)
    if tz is not None:
        out['ties'] = dict(n_keys=int(len(tz['key'])), n_roles=len(T),
                           roles_all_pcm_identical=sum(1 for k, (l, a) in T.items() if l and l == a),
                           roles_none_pcm_identical=sum(1 for k, (l, a) in T.items() if l and not a),
                           keys_pcm_identical=int(tz['pcm_equal'].sum()))
        for nm in names:
            pick = pooled(nm, 'pick')
            wrong = pick != truth
            out['ties'][f'{nm}_wrong_picks'] = int(wrong.sum())
            out['ties'][f'{nm}_wrong_picks_lsf_equiv'] = int((conv_hit(nm, 'lsf') & wrong).sum())
            out['ties'][f'{nm}_wrong_picks_audio_identical'] = int((conv_hit(nm, 'audio') & wrong).sum())

    # ---------------- per-role arrays (for R, the independent recomputation)
    per = dict(cap=cap_ix, gid=gid, truth=truth, td_cap=td_cap, td_gid=td_gid)
    if tr256 is not None:
        per['truth_rank256'] = tr256
    for nm in names:
        s = nm.replace('@', 'at')
        per[f'{s}_pick'] = pooled(nm, 'pick')
        per[f'{s}_conf'] = pooled(nm, 'conf')
        per[f'{s}_inlist'] = pooled(nm, 'inlist')
        per[f'{s}_v1'] = pooled(nm, 'v1')
        per[f'{s}_v1acc'] = pooled(nm, 'v1acc')
        for cv in CONV:
            per[f'{s}_hit_{cv}'] = conv_hit(nm, cv)
        per[f'{s}_td_conf'] = tdp(nm, 'conf')
        per[f'{s}_td_pick'] = tdp(nm, 'pick')
        per[f'{s}_td_v1acc'] = tdp(nm, 'v1acc')
    np.savez_compressed(out_p.with_name(out_p.stem.replace('report', 'per-role') + '.npz'), **per)
    out['wall_s'] = round(time.time() - t0, 1)
    out_p.write_text(json.dumps(AN.jsonable(out), indent=1))
    print('written', out_p, f'{time.time() - t0:.0f}s')


if __name__ == '__main__':
    main()
