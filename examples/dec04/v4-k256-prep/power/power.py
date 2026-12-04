#!/usr/bin/env python3
"""v4-k256-prep job P (PLAN.md section 7, prerequisite 4), with the inputs it needs from existing outputs.

DRAFT: not frozen, not registered; needs the owner's go-ahead. Development data only. Light: no decoder, no search,
a few seconds of CPU per subcommand. Nothing is downloaded.

    python3 power.py discord          discordance (fixed / lost) at K=32/64/256 from saved arrays  -> discord.json
    python3 power.py estoi            per-block SD of eSTOI differences, K=64 round's listen runs   -> estoi.json
    python3 power.py power [--calib REPORT]
                                      exact power of the pooled McNemar rule, non-inferiority power,
                                      eSTOI-prize sizing, framing rule of section 7               -> power.json
    python3 power.py results          assembles examples/dec04/v4-k256-prep/power/results.json
    python3 power.py all [--calib REPORT]

Inputs (read only): work/v4-k64/{vb05,am02}/joint{32,64}.npz (500 groups, v3 re-ranker in the search),
work/v4-k64/wider/ (first 250 groups at K=256, read through the frozen wider_analyse.records, which also applies the
K=64 refit offline with its fixups), work/v4-k64/critique/dev-per-role.npz (DEV A/B/C picks of the K=64 round),
work/v4-k256-prep/dev-k256/dev256/joint-*.npz (this round's DEV K=256 searches, D1/D2, checks passed: truth ranks
only), work/v4-k64/analyse/listen/*/segments.npz (per-segment eSTOI), examples/dec03/v4-k64/{results,wider}.json
(cross-checks and costs). --calib: line C's report (work/v4-k256-prep/role3-calib/calib/report.json), whose
power_inputs give f_C and l_C. Without it the design rates are those of PLAN.md before f_C and l_C, and the framing
decision is reported as pending, with the full (f_C, l_C) lookup table.

Power model (PLAN.md section 7, fixed before this was written): per role a fix with probability p_f and a loss with
probability p_l, fixes ~ Bin(n, p_f) and losses ~ Bin(n, p_l) independently; the test rejects iff the upper tail
P(Bin(f + l, 1/2) >= f) < 0.025. Power is the exact sum over (f, l) (no simulation); the binomial supports are cut at
pmf < 1e-13 on each side and the mass kept is reported. n = 487 role-3 roles per 500-group set.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402
from scipy.stats import binom, norm  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'work/v4-k256-prep/power'
RESULTS = HERE/'results.json'
K64 = ROOT/'examples/dec03/v4-k64'
W = ROOT/'work/v4-k64'
SETS = ('vb05', 'am02')

ALPHA = 0.025                 # one-sided
N_SET = 487                   # role-3 roles per 500-group set (vb05's live-group count; PLAN.md section 7)
GROUPS_SET = 500
BLOCKS_SET = 50               # 10-group blocks per 500-group set
CAL_ROLES = 491               # PLAN.md's calibration role count (vb05 241 + am02 250)
PF_CAP, PL_FLOOR = 0.00713, 0.00102
NI_MARGIN = -0.005
PRIZE = 0.003
SEED, B = 20261204, 10000
EPS = 1e-13


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def key16(J, a='k0', b='k1'):
    return (np.asarray(J[a]).astype(int) << 8) | np.asarray(J[b]).astype(int)


def fl(a, b):
    """fixed (a wrong, b right) and lost (a right, b wrong) of paired booleans; exact two-sided McNemar p."""
    from scipy.stats import binomtest
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    f, l = int((~a & b).sum()), int((a & ~b).sum())
    return dict(n=int(len(a)), fixed=f, lost=l, p_two_sided=float(binomtest(f, f + l, 0.5).pvalue) if f + l else 1.0,
                rate_fixed=f/len(a) if len(a) else None, rate_lost=l/len(a) if len(a) else None)


def add(*ds):
    n, f, l = (sum(d[k] for d in ds) for k in ('n', 'fixed', 'lost'))
    from scipy.stats import binomtest
    return dict(n=n, fixed=f, lost=l, p_two_sided=float(binomtest(f, f + l, 0.5).pvalue) if f + l else 1.0,
                rate_fixed=f/n, rate_lost=l/n)


def rank_buckets(tr):
    tr = np.asarray(tr)
    return {'lt32': int((tr < 32).sum()), '32-63': int(((tr >= 32) & (tr < 64)).sum()),
            '64-255': int(((tr >= 64) & (tr < 256)).sum()), 'ge256': int((tr >= 256).sum())}


# ================================================================================================ discordance
def discord():
    out = dict(note='exact-key scoring throughout (v3 frozen definition; PLAN.md section 5)')
    res = json.loads((K64/'results.json').read_text())
    wid = json.loads((K64/'wider.json').read_text())

    # (1) full synthetic sets, 500 groups: K=32 (frozen, emulated) against K=64 (v3 weights in the K=64 search)
    s64 = {}
    for s in SETS:
        J32, J64 = np.load(W/s/'joint32.npz'), np.load(W/s/'joint64.npz')
        assert (J32['gid'] == J64['gid']).all() and (J32['role'] == J64['role']).all()
        t = key16(J64, 't0', 't1')
        ok32, ok64 = key16(J32) == t, key16(J64) == t
        for r in (2, 3):
            m = J64['role'] == r
            d = fl(ok32[m], ok64[m])
            d['pick_changed'] = int((key16(J32)[m] != key16(J64)[m]).sum())
            d['truth_rank_k64_run'] = rank_buckets(J64['x_truth_rank'][m])
            d['top1_k32'] = float(ok32[m].mean())
            rp = res['paired'][s][f'role{r}']['top1_v3']['mcnemar']
            d['check_results_json'] = bool(rp['fixed'] == d['fixed'] and rp['lost'] == d['lost'] and
                                           res['paired'][s][f'role{r}']['n'] == d['n'])
            s64[f'{s}-role{r}'] = d
    for r in (2, 3):
        p = add(s64[f'vb05-role{r}'], s64[f'am02-role{r}'])
        p['pick_changed'] = s64[f'vb05-role{r}']['pick_changed'] + s64[f'am02-role{r}']['pick_changed']
        tb = {k: s64[f'vb05-role{r}']['truth_rank_k64_run'][k] + s64[f'am02-role{r}']['truth_rank_k64_run'][k]
              for k in s64['vb05-role2']['truth_rank_k64_run']}
        p['truth_rank_k64_run'] = tb
        s64[f'pooled-role{r}'] = p
    out['syn_500groups_k32_vs_k64_v3'] = s64

    # (2) first 250 groups: K=32 (frozen), K=64 (emulated), K=256 (v3 in the search); refit offline (with fixups)
    sys.path.insert(0, str(K64))
    import wider_analyse as WA  # noqa: E402  (frozen; read only)
    v3, rf = WA.models()
    w = {}
    chg = {}
    for s in SETS:
        R = WA.records(s, v3, rf)
        assert 32 in R['p_v3'], 'K=32 context missing'
        t = R['t']
        ok = {('v3', k): R['p_v3'][k] == t for k in (32, 64, 256)}
        ok[('rf', 256)] = R['p_rf'][256] == t
        tr = R['truth_rank']
        for r in (2, 3):
            m = R['role'] == r
            d = dict(n=int(m.sum()))
            d['v3_32_to_64'] = fl(ok[('v3', 32)][m], ok[('v3', 64)][m])
            d['v3_64_to_256'] = fl(ok[('v3', 64)][m], ok[('v3', 256)][m])
            d['v3_32_to_256'] = fl(ok[('v3', 32)][m], ok[('v3', 256)][m])
            d['refitK64_256_vs_v3_32'] = fl(ok[('v3', 32)][m], ok[('rf', 256)][m])
            ent = m & (tr >= 32) & (tr < 256)
            d['entering_32_256'] = int(ent.sum())
            d['entering_fixed_v3_256'] = int((ent & ~ok[('v3', 32)] & ok[('v3', 256)]).sum())
            d['listed32_lost_v3_256'] = int((m & (tr < 32) & ok[('v3', 32)] & ~ok[('v3', 256)]).sum())
            d['truth_rank_k256_run'] = rank_buckets(tr[m])
            d['pick_changed_v3_32_to_64'] = int((R['p_v3'][32][m] != R['p_v3'][64][m]).sum())
            d['pick_changed_v3_32_to_256'] = int((R['p_v3'][32][m] != R['p_v3'][256][m]).sum())
            d['pick_changed_refit256_vs_v3_32'] = int((R['p_v3'][32][m] != R['p_rf'][256][m]).sum())
            w[f'{s}-role{r}'] = d
        # cross-check against wider.json's k32 context
        for r in (2, 3):
            c = wid['paired'][f'{s}-role{r}']['k32_context']
            d = w[f'{s}-role{r}']
            d['check_wider_json'] = bool(c['mcnemar_k256_v3_vs_k32']['fixed'] == d['v3_32_to_256']['fixed'] and
                                         c['mcnemar_k256_v3_vs_k32']['lost'] == d['v3_32_to_256']['lost'] and
                                         c['mcnemar_k256_refit_vs_k32']['fixed'] == d['refitK64_256_vs_v3_32']['fixed'] and
                                         c['mcnemar_k256_refit_vs_k32']['lost'] == d['refitK64_256_vs_v3_32']['lost'])
        chg[s] = R
    for r in (2, 3):
        a, b = w[f'vb05-role{r}'], w[f'am02-role{r}']
        p = dict(n=a['n'] + b['n'])
        for k in ('v3_32_to_64', 'v3_64_to_256', 'v3_32_to_256', 'refitK64_256_vs_v3_32'):
            p[k] = add(a[k], b[k])
        for k in ('entering_32_256', 'entering_fixed_v3_256', 'listed32_lost_v3_256', 'pick_changed_v3_32_to_64',
                  'pick_changed_v3_32_to_256', 'pick_changed_refit256_vs_v3_32'):
            p[k] = a[k] + b[k]
        w[f'pooled-role{r}'] = p
    out['syn_250groups_k32_k64_k256'] = w

    # correct among accepted at 0.7, K=32 v3 against K=256 v3 / K=256 refit: point and group-bootstrap SD (role 3)
    keys, cols_v3, cols_rf = [], [], []
    for si, s in enumerate(SETS):
        R = chg[s]
        m = R['role'] == 3
        t = R['t'][m]
        o32, o256, orf = (R['p_v3'][32][m] == t), (R['p_v3'][256][m] == t), (R['p_rf'][256][m] == t)
        a32, a256, arf = R['c_v3'][32][m] >= 0.7, R['c_v3'][256][m] >= 0.7, R['c_rf'][256][m] >= 0.7
        keys += [(si, int(g)) for g in R['gid'][m]]
        cols_v3.append(np.stack([o32 & a32, a32, o256 & a256, a256], 1).astype(float))
        cols_rf.append(np.stack([o32 & a32, a32, orf & arf, arf], 1).astype(float))
    keys = np.array(keys)
    cab = {}
    for nm, cols in (('v3_256_vs_v3_32', np.concatenate(cols_v3)), ('refitK64_256_vs_v3_32', np.concatenate(cols_rf))):
        cab[nm] = boot_ratio_diff(keys, cols)
    out['syn_250groups_role3_correct_among_accepted_0p7'] = cab

    # (3) DEV proxy (role 1 pseudo-hidden, 490 roles): K=64 round's A / B / C picks; truth ranks at K=256 (this round)
    z = np.load(W/'critique/dev-per-role.npz')
    caps = z['A_cap']
    assert (z['B_cap'] == caps).all() and (z['C_cap'] == caps).all()
    assert (z['A_gid'] == z['C_gid']).all() and (z['A_gid'] == z['B_gid']).all()
    dev = {}
    for cap in ('dev1246', 'dev0448', None):
        m = np.ones(len(caps), bool) if cap is None else caps == cap
        lab = cap or 'pooled'
        ent = m & ~z['A_inlist'] & z['C_inlist']
        dev[lab] = dict(C64_minus_A=fl(z['A_hit'][m], z['C_hit'][m]), B64_minus_A=fl(z['A_hit'][m], z['B_hit'][m]),
                        entering_32_64=int(ent.sum()), entering_fixed_C64=int((ent & ~z['A_hit'] & z['C_hit']).sum()),
                        top1_A=float(z['A_hit'][m].mean()))
    dr = res['dev_reranker']['variants']
    dev['check_results_json'] = {v: {c: bool(dr[v]['top1'][c]['k'] == int(z[f'{v}_hit'][caps == c].sum()))
                                     for c in ('dev1246', 'dev0448')} for v in ('A', 'B', 'C')}
    tr = {}
    for cap in ('dev1246', 'dev0448'):
        J = np.load(ROOT/f'work/v4-k256-prep/dev-k256/dev256/joint-{cap}-r1.npz')
        x = J['x_truth_rank']
        tr[cap] = {f'top{K}': int((x < K).sum()) for K in (32, 64, 128, 256)} | dict(n=int(len(x)))
    tr['pooled'] = {k: tr['dev1246'][k] + tr['dev0448'][k] for k in tr['dev1246']}
    dev['truth_in_table_topK_k256_runs'] = tr
    out['dev'] = dev
    out['inputs'] = {str(p.relative_to(ROOT)): sha(p) for p in
                     [W/s/f'joint{k}.npz' for s in SETS for k in (32, 64)] +
                     [W/'critique/dev-per-role.npz', K64/'results.json', K64/'wider.json'] +
                     [ROOT/f'work/v4-k256-prep/dev-k256/dev256/joint-{c}-r1.npz' for c in ('dev1246', 'dev0448')] +
                     sorted((W/'wider').glob('*/joint*.npz'))}
    (OUT/'discord.json').write_text(json.dumps(out, indent=1))
    return out


def boot_ratio_diff(keys, cols):
    """sum(c2)/sum(c3) - sum(c0)/sum(c1) with a group bootstrap stratified by set (units (set, gid)): point, 95%
    percentile interval and replicate SD."""
    rng = np.random.default_rng(SEED)
    est = []
    sets = np.unique(keys[:, 0])
    G = [cols[keys[:, 0] == si] for si in sets]        # one role-3 record per group: units = records
    for b0 in range(0, B, 1000):
        nb = min(1000, B - b0)
        S = np.zeros((nb, cols.shape[1]))
        for g in G:
            Cn = rng.multinomial(len(g), np.full(len(g), 1/len(g)), size=nb)
            S += Cn @ g
        est.append(S[:, 2]/S[:, 3] - S[:, 0]/S[:, 1])
    est = np.concatenate(est)
    T = cols.sum(0)
    lo, hi = np.quantile(est, [0.025, 0.975])
    return dict(d=float(T[2]/T[3] - T[0]/T[1]), lo=float(lo), hi=float(hi), sd=float(est.std(ddof=1)),
                n_roles=int(len(cols)), acc_a=int(T[1]), acc_b=int(T[3]),
                caa_a=float(T[0]/T[1]), caa_b=float(T[2]/T[3]))


# ================================================================================================ eSTOI SD
def estoi():
    L = W/'analyse/listen'
    res = json.loads((K64/'results.json').read_text())['estoi']
    out = dict(note='per-block SD = SD (ddof 1) of the 10-group block means of the per-segment eSTOI difference, as '
                    'role3-calib/calib_analyse.py defines it for C5; the K=64 round stands in for C5 (not run)')
    seg = {}
    for s in SETS:
        z = {t: np.load(L/f'{s}-{t}/segments.npz') for t in ('k32-v3', 'k64-v3', 'k64-refit')}
        g = z['k32-v3']['group']
        for t in z:
            assert np.array_equal(z[t]['group'], g)
        seg[s] = (g, z)
    comps = {'k64-refit solver_p_g - k32-v3 solver_p_g': ('k64-refit', 'solver_p_g'),
             'k64-v3 solver_p_g - k32-v3 solver_p_g': ('k64-v3', 'solver_p_g'),
             'k64-refit solver_all_p_g - k32-v3 solver_p_g': ('k64-refit', 'solver_all_p_g')}
    for name, (tag, pol) in comps.items():
        o = {}
        allbd = []
        for s in SETS:
            g, z = seg[s]
            a, b = z['k32-v3']['solver_p_g'], z[tag][pol]
            blk = g // 10
            ub = np.unique(blk)
            bd = np.array([(b[blk == u] - a[blk == u]).mean() for u in ub])
            allbd.append(bd)
            o[s] = dict(n_blocks=int(len(ub)), n_segments=int(len(g)), mean_diff_segment_weighted=float((b - a).mean()),
                        mean_block=float(bd.mean()), per_block_sd=float(bd.std(ddof=1)),
                        blocks_nonzero=int((np.abs(bd) > 0).sum()))
            if pol == 'solver_p_g' and tag in res[s]['diff_vs_k32']:
                iv = res[s]['diff_vs_k32'][tag]['solver_p_g']
                o[s]['results_json_interval'] = [iv['lo'], iv['hi']]
                o[s]['implied_sd_from_interval'] = float((iv['hi'] - iv['lo'])/(2*1.959964)*math.sqrt(len(ub)))
        bd = np.concatenate(allbd)
        o['pooled'] = dict(n_blocks=int(len(bd)), mean_block=float(bd.mean()), per_block_sd=float(bd.std(ddof=1)))
        out[name] = o
    out['inputs'] = {str((L/f'{s}-{t}/segments.npz').relative_to(ROOT)): sha(L/f'{s}-{t}/segments.npz')
                     for s in SETS for t in ('k32-v3', 'k64-v3', 'k64-refit')}
    (OUT/'estoi.json').write_text(json.dumps(out, indent=1))
    return out


# ================================================================================================ power
def support(n, p):
    if p <= 0:
        return np.array([0]), np.array([1.0])
    lo, hi = int(binom.ppf(EPS, n, p)), int(binom.isf(EPS, n, p)) + 1
    x = np.arange(max(lo, 0), min(hi, n) + 1)
    return x, binom.pmf(x, n, p)


_CRIT = np.zeros(0, int)


def crit(mmax):
    """crit[m] = smallest f with P(Bin(m, 1/2) >= f) < ALPHA (m + 1 if none)."""
    global _CRIT
    if len(_CRIT) <= mmax:
        c = np.empty(mmax + 1, int)
        for m in range(mmax + 1):
            f = np.arange(m + 1)
            ok = np.flatnonzero(binom.sf(f - 1, m, 0.5) < ALPHA)
            c[m] = ok[0] if len(ok) else m + 1
        _CRIT = c
    return _CRIT


def power_mcnemar(n, pf, pl, multinomial=False):
    xf, wf = support(n, pf)
    if multinomial:          # sensitivity: (fixed, lost, other) multinomial instead of independent binomials
        tot, mass = 0.0, 0.0
        for f, w0 in zip(xf, wf):
            xl, wl = support(n - f, pl/(1 - pf))
            c = crit(f + xl.max())
            tot += w0*float(wl[(f >= c[f + xl]) & (f + xl > 0)].sum())
            mass += w0*wl.sum()
        return tot, mass
    xl, wl = support(n, pl)
    F, Lm = np.meshgrid(xf, xl, indexing='ij')
    M = F + Lm
    c = crit(int(M.max()))
    rej = (F >= c[M]) & (M > 0)
    W2 = wf[:, None]*wl[None, :]
    return float(W2[rej].sum()), float(W2.sum())


def boot_cdf_le(n, f, l, x0):
    """P(f* - l* <= x0) when (f*, l*, rest) ~ Multinomial(n; f/n, l/n, rest): the bootstrap distribution of the
    paired difference (one role per group, B -> infinity, unstratified)."""
    fs, wf = (np.array([0]), np.array([1.0])) if f == 0 else support(n, f/n)
    if l == 0:
        return float(wf[fs <= x0].sum())
    need = fs - x0
    q = l/(n - f)
    pl = np.where(need <= 0, 1.0, binom.sf(need - 1, n - fs, q))
    return float((wf*pl).sum())


def power_boot(n, pf, pl, margin):
    """P(bootstrap 95% lower bound of (f - l)/n > margin): the lower bound is above margin iff
    P(D* <= floor(margin n)) < 0.025."""
    x0 = math.floor(margin*n + 1e-9)
    xf, wf = support(n, pf)
    xl, wl = support(n, pl)
    tot = 0.0
    for j, l in enumerate(xl):
        # P(D* <= x0) falls as f rises (l fixed): binary search for the smallest passing f in the support
        lo, hi = 0, len(xf)                       # answer in [lo, hi]; hi = none passes
        while lo < hi:
            mid = (lo + hi)//2
            if boot_cdf_le(n, int(xf[mid]), int(l), x0) < ALPHA:
                hi = mid
            else:
                lo = mid + 1
        if lo < len(xf):
            tot += wl[j]*float(wf[lo:].sum())
    return tot


def n80_sets(fun, nmax=40):
    tab = {}
    for N in range(1, nmax + 1):
        tab[N] = fun(N)
        if tab[N] >= 0.8 and N >= 8:
            break
    n80 = next((N for N in sorted(tab) if tab[N] >= 0.8), None)
    return n80, tab


def scenario_sets(pf, pl, sets=(1, 2, 3, 4, 5, 6, 8, 10, 12), boot=True):
    o = dict(p_f=pf, p_l=pl, mcnemar={}, mass_kept_min=1.0)
    for N in sets:
        pw, mass = power_mcnemar(N*N_SET, pf, pl)
        o['mcnemar'][N] = round(pw, 4)
        o['mass_kept_min'] = min(o['mass_kept_min'], mass)
    o['N80_mcnemar'], _ = n80_sets(lambda N: power_mcnemar(N*N_SET, pf, pl)[0])
    if boot:
        o['boot_lb_gt0'] = {N: round(power_boot(N*N_SET, pf, pl, 0.0), 4) for N in sets}
        o['N80_boot_lb_gt0'], _ = n80_sets(lambda N: power_boot(N*N_SET, pf, pl, 0.0))
    o['expected_discordant_per_set'] = round(N_SET*(pf + pl), 2)
    o['true_delta'] = pf - pl
    return o


def n80_roles(pf, pl, lo=490, hi=12000, step=5):
    """Smallest n (in roles, step 5) with McNemar power >= 0.8, and the smallest n from which power stays >= 0.8 up
    to n + 500 (exact tests are saw-toothed)."""
    first = None
    n = lo
    while n <= hi:
        pw = power_mcnemar(n, pf, pl)[0]
        if pw >= 0.8:
            first = n
            break
        n += step * (4 if pw < 0.6 else 1)
    if first is None:
        return None, None
    # refine downward in steps of 1 (the coarse scan may have overshot)
    while first - 1 >= lo and power_mcnemar(first - 1, pf, pl)[0] >= 0.8:
        first -= 1
    lo2 = max(lo, first - 4*step)
    for n in range(lo2, first):
        if power_mcnemar(n, pf, pl)[0] >= 0.8:
            first = n
            break
    stay = first
    n = first
    while n <= first + 500:
        if power_mcnemar(n, pf, pl)[0] < 0.8:
            stay = n + 1
        n += 1
    return first, stay


def power(calib=None):
    D = json.loads((OUT/'discord.json').read_text())
    E = json.loads((OUT/'estoi.json').read_text())
    out = dict(model='fixes ~ Bin(n, p_f), losses ~ Bin(n, p_l) independently; one-sided exact McNemar, '
                     f'P(Bin(f+l, 1/2) >= f) < {ALPHA}; exact enumeration; n = {N_SET} role-3 roles per set',
               n_per_set=N_SET, groups_per_set=GROUPS_SET, alpha_one_sided=ALPHA)

    # --- regression against the plan's indicative table (section 7)
    plan_tab = {'design': ((0.00713, 0.00102), {1: 0.09, 2: 0.43, 3: 0.69, 4: 0.85, 6: 0.97, 8: 0.99}),
                'pilot': ((0.0143, 0.00102), {1: 0.55, 2: 0.94, 3: 0.99, 4: 1.00, 6: 1.00, 8: 1.00}),
                'pessimistic': ((0.004, 0.002), {1: 0.01, 2: 0.04, 3: 0.09, 4: 0.13, 6: 0.21, 8: 0.29})}
    chk = {}
    for nm, ((pf, pl), t) in plan_tab.items():
        got = {N: round(power_mcnemar(N*N_SET, pf, pl)[0], 4) for N in t}
        chk[nm] = dict(p_f=pf, p_l=pl, plan=t, recomputed=got,
                       max_abs_diff_2dp=max(abs(round(got[N], 2) - t[N]) for N in t))
    out['plan_indicative_check'] = chk

    # --- design rates (section 7)
    fC = lC = None
    cal = None
    if calib and Path(calib).exists():
        cal = json.loads(Path(calib).read_text())
        pi = cal.get('power_inputs')
        if pi:
            fC, lC = int(pi['f_C']), int(pi['l_C'])
    if fC is None:
        pf, pl = PF_CAP, PL_FLOOR
        src = 'PLAN.md design rates before f_C and l_C (line C report not available)'
    else:
        pf, pl = min(PF_CAP, fC/CAL_ROLES), max(PL_FLOOR, lC/CAL_ROLES)
        src = f'p_f = min({PF_CAP}, {fC}/{CAL_ROLES}), p_l = max({PL_FLOOR}, {lC}/{CAL_ROLES}) from {calib}'
    des = scenario_sets(pf, pl)
    des['source'] = src
    des['f_C'], des['l_C'] = fC, lC
    pwm, mass = power_mcnemar(4*N_SET, pf, pl, multinomial=True)
    des['multinomial_sensitivity_4sets'] = round(pwm, 4)
    out['design'] = des
    N80 = des['N80_mcnemar']
    framing = None if fC is None else ('superiority' if N80 is not None and N80 <= 4 else 'non-inferiority')
    out['framing'] = dict(rule='N80 <= 4: superiority on N80 pooled fresh sets; N80 > 4: non-inferiority with the '
                               '+0.003 eSTOI prize (PLAN.md section 7)',
                          N80=N80, decided=framing,
                          provisional=('superiority' if N80 is not None and N80 <= 4 else 'non-inferiority'),
                          status='decided' if fC is not None else 'pending f_C, l_C from line C (C6); provisional on '
                                                                   'the pre-f_C design rates')

    # --- lookup table: N80 for every (f_C, l_C) the calibration can return
    look = {}
    cache = {}
    for f in range(0, 9):
        for l in range(0, 6):
            p1, p2 = min(PF_CAP, f/CAL_ROLES), max(PL_FLOOR, l/CAL_ROLES)
            if (p1, p2) not in cache:
                n80, tab = n80_sets(lambda N: power_mcnemar(N*N_SET, p1, p2)[0], nmax=40) if p1 > 0 else (None, {})
                cache[(p1, p2)] = (n80, tab.get(4))
            n80, pw4 = cache[(p1, p2)]
            look[f'f{f}_l{l}'] = dict(p_f=round(p1, 6), p_l=round(p2, 6), N80=n80,
                                      power_4sets=None if pw4 is None else round(pw4, 4),
                                      framing='superiority' if n80 is not None and n80 <= 4 else 'non-inferiority')
    out['framing_lookup_fC_lC'] = look
    sup = sorted(k for k, v in look.items() if v['framing'] == 'superiority')
    out['framing_lookup_summary'] = dict(
        superiority_iff='f_C >= 4 and l_C = 0' if set(sup) == {f'f{f}_l0' for f in range(4, 9)} else sup,
        note='p_f is capped at 0.00713 (reached at f_C >= 4, since 4/491 = 0.00815) and p_l is floored at 0.00102 '
             '(any l_C >= 1 gives l_C/491 >= 0.00204)')

    # --- scenarios from the existing discordance
    w = D['syn_250groups_k32_k64_k256']
    s64 = D['syn_500groups_k32_vs_k64_v3']
    r3 = w['pooled-role3']
    sc = {}
    sc['pilot_v3_k32_to_k256_observed'] = scenario_sets(r3['v3_32_to_256']['fixed']/r3['n'],
                                                        max(PL_FLOOR, r3['v3_32_to_256']['lost']/r3['n']))
    sc['refitK64_k256_vs_v3_k32_observed'] = scenario_sets(r3['refitK64_256_vs_v3_32']['fixed']/r3['n'],
                                                           max(PL_FLOOR, r3['refitK64_256_vs_v3_32']['lost']/r3['n']))
    sc['k32_to_k64_500groups_observed'] = scenario_sets(s64['pooled-role3']['fixed']/s64['pooled-role3']['n'],
                                                        max(PL_FLOOR, s64['pooled-role3']['lost']/s64['pooled-role3']['n']))
    a, b = w['am02-role3'], w['vb05-role3']
    sc['am02_like_k32_to_k256'] = scenario_sets(a['v3_32_to_256']['fixed']/a['n'], PL_FLOOR)
    sc['vb05_like_k32_to_k256'] = scenario_sets(b['v3_32_to_256']['fixed']/b['n'], PL_FLOOR)
    # entering x conversion: entering rate on the full 987 roles (truth rank in [32, 256) in the K=64 run), conversion
    # from the 250-group K=256 runs
    tb = s64['pooled-role3']['truth_rank_k64_run']
    ent_rate = (tb['32-63'] + tb['64-255'])/s64['pooled-role3']['n']
    conv = r3['entering_fixed_v3_256']/r3['entering_32_256'] if r3['entering_32_256'] else 0.0
    sc['entering_x_conversion'] = scenario_sets(ent_rate*conv, PL_FLOOR)
    sc['entering_x_conversion'].update(entering_rate_987=ent_rate, conversion_491=conv,
                                       entering_987=tb['32-63'] + tb['64-255'], entering_491=r3['entering_32_256'],
                                       entering_fixed_491=r3['entering_fixed_v3_256'])
    sc['pessimistic'] = scenario_sets(0.004, 0.002)
    out['scenarios_superiority'] = sc

    # --- non-inferiority (i): bootstrap lower bound of role-3 top-1 difference above -0.005
    ni = {}
    for nm, (p1, p2) in {'design': (pf, pl), 'delta0_low_discordance': (PL_FLOOR, PL_FLOOR),
                         'delta0_design_total': ((PF_CAP + PL_FLOOR)/2, (PF_CAP + PL_FLOOR)/2),
                         'delta0_pilot_total': (0.0143/2 + PL_FLOOR/2, 0.0143/2 + PL_FLOOR/2),
                         'harm_minus0p002': (0.003, 0.005)}.items():
        tab = {N: round(power_boot(N*N_SET, p1, p2, NI_MARGIN), 4) for N in (1, 2, 3, 4, 6, 8, 10, 12)}
        n80, _ = n80_sets(lambda N: power_boot(N*N_SET, p1, p2, NI_MARGIN), nmax=40)
        ni[nm] = dict(p_f=p1, p_l=p2, true_delta=p1 - p2, power=tab, N80=n80)
    out['noninferiority_i_top1'] = dict(criterion='bootstrap 95% lower bound of pooled role-3 top-1 (C256 - v3_32) '
                                                  f'> {NI_MARGIN}', method='exact bootstrap distribution '
                                        '(multinomial, B -> infinity, unstratified) enumerated over Bin(n, p_f) x '
                                        'Bin(n, p_l)', scenarios=ni)

    # --- non-inferiority (ii): correct among accepted (normal approximation; SD from the 250-group data)
    z = norm.ppf(1 - ALPHA)
    ca = D['syn_250groups_role3_correct_among_accepted_0p7']
    nii = {}
    for nm, c in ca.items():
        sd491 = c['sd']
        for lab, dtrue in (('delta0', 0.0), ('observed', c['d'])):
            def pw(N, sd491=sd491, dtrue=dtrue, n0=c['n_roles']):
                se = sd491*math.sqrt(n0/(N*N_SET))
                return float(norm.cdf((dtrue - NI_MARGIN)/se - z))
            n80, tab = n80_sets(pw, nmax=60)
            nii[f'{nm}_{lab}'] = dict(sd_at_n=sd491, n=c['n_roles'], true_delta=dtrue,
                                      power={N: round(tab[N], 4) for N in tab if N in (1, 2, 3, 4, 6, 8, 10, 12)},
                                      N80=n80)
    out['noninferiority_ii_correct_among_accepted'] = dict(
        criterion=f'correct among accepted (C256 at its threshold) minus v3_32 at 0.7 not lower than {NI_MARGIN}; '
                  'power for the 95% lower bound above the margin', method='normal approximation, SE = bootstrap SD '
        'on the 491 roles x sqrt(491 / n); both arms at 0.7 (no K=256 threshold exists)', scenarios=nii)

    # --- (v) the eSTOI prize: lower bound of the pooled gain > 0 at a true gain of +0.003
    pr = {}
    for nm, o in E.items():
        if not isinstance(o, dict) or 'pooled' not in o:
            continue
        for lab, sd in (('pooled_sd', o['pooled']['per_block_sd']),
                        ('max_set_sd', max(o[s]['per_block_sd'] for s in SETS)),
                        ('pooled_sd_x_sqrt2', o['pooled']['per_block_sd']*math.sqrt(2)),
                        ('pooled_sd_x2', o['pooled']['per_block_sd']*2)):
            def pw(N, sd=sd, g=PRIZE):
                return float(norm.cdf(g*math.sqrt(N*BLOCKS_SET)/sd - z))
            n80, tab = n80_sets(pw, nmax=60)
            pr[f'{nm} | {lab}'] = dict(per_block_sd=sd, power={N: round(tab[N], 4) for N in tab if N <= 12}, N80=n80,
                                       blocks_needed=math.ceil(((z + norm.ppf(0.8))*sd/PRIZE)**2))
    # the K=64 round's observed gain, for scale
    base = E['k64-refit solver_p_g - k32-v3 solver_p_g']['pooled']
    obs = {}
    for g in (0.001, 0.002, PRIZE):
        def pw(N, g=g, sd=base['per_block_sd']):
            return float(norm.cdf(g*math.sqrt(N*BLOCKS_SET)/sd - z))
        n80, tab = n80_sets(pw, nmax=200)
        obs[f'gain_{g}'] = dict(N80=n80, power_4sets=round(pw(4), 4))
    out['estoi_prize'] = dict(prize=PRIZE, criterion='pooled eSTOI gain (adopted policy minus v3_32 solver_p_g at 0.7): '
                                                     '95% lower bound > 0, power 0.80 at a true gain of +0.003',
                              method='normal approximation, SE = per-block SD / sqrt(50 N) (10-group blocks)',
                              sd_source='K=64 round listen runs (C5 not run); see estoi.json', sizing=pr,
                              other_true_gains_same_sd=obs,
                              k64_round_pooled_gain=base['mean_block'])

    # --- non-inferiority framing: what each criterion needs, and the plan's sizing by (v) alone
    nv = pr['k64-refit solver_p_g - k32-v3 solver_p_g | pooled_sd']['N80']
    nv2 = pr['k64-refit solver_p_g - k32-v3 solver_p_g | pooled_sd_x2']['N80']
    nsz = dict(plan_rule='NI sets are sized by (v) alone: power >= 0.80 for the eSTOI lower bound > 0 at a true gain '
                         'of +0.003 (PLAN.md section 7)',
               N_v_k64_sd=nv, N_v_twice_k64_sd=nv2,
               N80_i_top1={k: v['N80'] for k, v in ni.items()},
               N80_ii_correct_among_accepted={k: v['N80'] for k, v in nii.items()})
    for Nq in sorted({nv, nv2, 4}):
        nsz[f'power_at_{Nq}_sets'] = dict(
            i={k: round(power_boot(Nq*N_SET, v['p_f'], v['p_l'], NI_MARGIN), 4) for k, v in ni.items()},
            ii={k: round(float(norm.cdf((v['true_delta'] - NI_MARGIN)/(v['sd_at_n']*math.sqrt(v['n']/(Nq*N_SET))) - z)), 4)
                for k, v in nii.items()})
    # joint pass probability of (i), (ii), (v) if K=256 helps as designed (independence approximation, descriptive)
    sd_v = base['per_block_sd']
    sdii, nii0 = ca['refitK64_256_vs_v3_32']['sd'], ca['refitK64_256_vs_v3_32']['n_roles']
    jt = {}
    for Nq in (1, 2, 3, 4):
        p_i = power_boot(Nq*N_SET, pf, pl, NI_MARGIN)
        p_ii = float(norm.cdf(((pf - pl) - NI_MARGIN)/(sdii*math.sqrt(nii0/(Nq*N_SET))) - z))
        p_v = {f'sd_x{m}': float(norm.cdf(PRIZE*math.sqrt(Nq*BLOCKS_SET)/(sd_v*m) - z)) for m in (1, 2)}
        jt[Nq] = dict(i=round(p_i, 4), ii=round(p_ii, 4), v={k: round(v, 4) for k, v in p_v.items()},
                      joint_if_independent={k: round(p_i*p_ii*v, 4) for k, v in p_v.items()})
    nsz['joint_helps_as_designed'] = dict(
        scenario='(i) at the design rates; (ii) true change in correct among accepted = the design top-1 change '
                 f'{pf - pl:+.5f}; (v) true gain = the prize, per-block SD = K=64 pooled SD (x1, x2)', by_sets=jt,
        note='if K=256 is neutral, (v) passes with probability 0.025 whatever N: the NI rule with a prize does not '
             'adopt a neutral change')
    out['noninferiority_sizing'] = nsz

    # --- guards of the superiority framing at N sets (normal approximations; for reading the joint power)
    nl = json.loads((K64/'wider.json').read_text())['nulls']['pooled-td3']
    dd, pA, n0 = nl['diff_k256_refit_vs_k32_v3'], nl['accept_v3_0p7_k32']['p'], nl['n']
    sdp0 = (dd['hi'] - dd['lo'])/(2*norm.ppf(0.975))
    cref = ca['refitK64_256_vs_v3_32']
    gd = {}
    for Ng in (1, 2, 3, 4, 6, 8):
        ng = Ng*N_SET
        sdc = cref['sd']*math.sqrt(cref['n_roles']/ng)
        sdp = sdp0*math.sqrt(n0/ng)
        seA = math.sqrt(pA*(1 - pA)/ng)
        gd[Ng] = dict(
            c_point_ge0={lab: round(float(norm.cdf(dc/sdc)), 4) for lab, dc in
                         (('delta_c_0', 0.0), ('delta_c_eq_design_top1_delta', pf - pl), ('delta_c_observed', cref['d']))},
            d_pass={lab: round(float(norm.cdf((1.96*min(seA, sdp) - dt)/sdp)), 4) for lab, dt in
                    (('delta_td_0', 0.0), ('delta_td_observed', dd['d']))})
    out['guards_superiority'] = dict(
        note='(c) passes iff the pooled point estimate of correct among accepted (C256 at its threshold minus v3_32 at '
             '0.7) is >= 0: P = Phi(delta_c / SD), SD = the 491-role bootstrap SD of the K=64 refit at K=256 (0.7) '
             'scaled by sqrt(491 / n). (d) fails iff C256\'s truth-deleted acceptance is above the upper Wilson bound '
             'of v3_32\'s or the paired lower bound is above 0; both are read as the paired difference exceeding '
             '1.96 min(SE_A, SD_paired); SD_paired from wider.json pooled-td3 diff_k256_refit_vs_k32_v3 interval, '
             'SE_A from v3_32\'s td3 acceptance. Normal approximations; thresholds at 0.7 (no K=256 threshold exists).',
        td3_inputs=dict(paired_sd_491=sdp0, accept_v3_32=pA, observed_paired=dd['d']), by_sets=gd)

    # --- DEV-proxy sizing (b) for a prospective capture, and power of (b256) on the existing 490 roles
    dv = D['dev']['pooled']['C64_minus_A']
    p1, p2 = dv['fixed']/dv['n'], dv['lost']/dv['n']
    devs = dict(p_f=p1, p_l=p2, source=f"DEV C64 - A, {dv['fixed']}/{dv['lost']} of {dv['n']} (recomputed)",
                power_mcnemar={n: round(power_mcnemar(n, p1, p2)[0], 4) for n in (490, 980, 1470, 1960, 2450, 2940)},
                power_boot_lb_gt0={n: round(power_boot(n, p1, p2, 0.0), 4) for n in (490, 980, 1470, 1960, 2450)})
    devs['N80_roles_mcnemar'], devs['N80_roles_mcnemar_stays_within_500'] = n80_roles(p1, p2)
    tr = D['dev']['truth_in_table_topK_k256_runs']['pooled']
    b256 = {}
    for f, l in ((17, 4), (13, 4), (dv['fixed'], dv['lost'])):
        q1, q2 = f/490, l/490
        b256[f'{f}/{l}'] = dict(mcnemar=round(power_mcnemar(490, q1, q2)[0], 4),
                                boot_lb_gt0=round(power_boot(490, q1, q2, 0.0), 4))
        n1, n2 = n80_roles(q1, q2, lo=200)
        b256[f'{f}/{l}']['N80_roles_mcnemar'] = n1
    devs['b256_power_on_490'] = b256
    devs['note'] = ('(b256) is a bootstrap-interval rule under two scoring conventions; the McNemar power is the plan\'s '
                    'stand-in and the exact-bootstrap power (lower bound > 0, unstratified) is reported beside it. '
                    f"Truth in the K=256 table: top-32 {tr['top32']}, top-64 {tr['top64']}, top-256 {tr['top256']} of "
                    f"{tr['n']}, so at most {tr['top256'] - tr['top32']} roles can gain a listed truth from K=32 to K=256 "
                    f"({tr['top256'] - tr['top64']} beyond K=64); 17/4 = the K=64 round's 9/4 plus all 8 converted.")
    out['dev_proxy_sizing'] = devs

    # --- cost of a fresh set (wider.json per-group wall seconds of single-threaded nice-19 jobs)
    wid = json.loads((K64/'wider.json').read_text())['cost']['jobs']
    per = {}
    for kind, pre in (('normal', ('vb05-k256', 'am02-k256')), ('td3', ('vb05-td3', 'am02-td3')),
                      ('td2', ('vb05-td2', 'am02-td2'))):
        v = [j['per_group_s'] for n_, j in wid.items() if n_.startswith(pre)]
        per[kind] = float(np.mean(v))
    per_set_h = {k: v*GROUPS_SET/3600 for k, v in per.items()}
    per_set_h['estoi'] = 0.1
    tot = sum(per_set_h.values())
    out['cost'] = dict(per_group_s=per, per_set_h={k: round(v, 2) for k, v in per_set_h.items()},
                       per_set_total_h=round(tot, 2),
                       at_N80_h=None if N80 is None else round(N80*tot, 1),
                       note='wall seconds per group of the wider K=256 jobs (one core each, nice 19, run 2-3 at a '
                            'time); eSTOI 0.1 h per set as PLAN.md; K=32 is emulated inside each run')
    out['calib_report'] = None if cal is None else str(calib)
    (OUT/'power.json').write_text(json.dumps(out, indent=1, default=int))
    return out


# ================================================================================================ results
def results():
    D = json.loads((OUT/'discord.json').read_text())
    E = json.loads((OUT/'estoi.json').read_text())
    P = json.loads((OUT/'power.json').read_text())
    r = dict(phase='v4-k256-prep job P (prerequisites 4 and 5); DRAFT: not frozen, not registered; needs the owner\'s '
                   'go-ahead. Development data only; no downloads; no heavy compute.',
             code=str(Path(__file__).relative_to(ROOT)), code_sha256=sha(Path(__file__)),
             outputs={p: sha(OUT/p) for p in ('discord.json', 'estoi.json', 'power.json')},
             discordance=D, estoi_sd=E, power=P)
    RESULTS.write_text(json.dumps(r, indent=1, default=int))
    return r


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'all'
    calib = sys.argv[sys.argv.index('--calib') + 1] if '--calib' in sys.argv else None
    if cmd in ('discord', 'all'):
        discord()
    if cmd in ('estoi', 'all'):
        estoi()
    if cmd in ('power', 'all'):
        power(calib)
    if cmd in ('results', 'all'):
        results()


if __name__ == '__main__':
    main()
