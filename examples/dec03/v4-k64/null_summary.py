#!/usr/bin/env python3
"""Summaries of the v4 null runs (lsf_joint_k.py --truth-deleted / --random-mask-null; development data only).

    python3 examples/dec03/v4-k64/null_summary.py syn NULLDIR [--normal NORMALDIR] [--thr 0.7]
    python3 examples/dec03/v4-k64/null_summary.py dev NULL64DIR NULL32DIR [--normal NORMAL64DIR]

syn: NULLDIR holds joint64-{a,b}.npz and joint32-{a,b}.npz (two halves, a then b); they are concatenated into
     joint64.npz and joint32.npz (as measure_run.py does for the normal runs). Printed per K and role: n, roles
     under the null (x_null), pick == truth, truth in the top-K, accepted at conf >= thr (the v3 threshold, only
     provisional at K=64) with a Wilson 95% interval, the v1 accept rule (table score of the v1 pick above the
     100-replicate null max and both split halves equal to the v1 pick) on the v1 pick and on the final pick, conf
     quantiles; for truth-deleted roles the number of keys removed (x_td_n_equiv, last and first round), equivalents
     whose flags differ, and the full-decode checks x_td_full_eq_slots / x_td_full_eq_all (expected 0).
     With --normal, the roles solved normally in the null run (x_null == 0) are compared with the normal run's
     records of the same (gid, role) (all frozen-format fields; expected identical), and the natural misses of the
     normal run are printed (accepted share among roles whose truth is outside the top-K).
dev: role 1, no re-ranker: the v1 rule only.
"""
import sys

import numpy as np


def wilson(k, n, z=1.96):
    if n == 0:
        return (float('nan'), float('nan'))
    p = k/n
    d = 1 + z*z/n
    c = (p + z*z/(2*n))/d
    h = z*np.sqrt(p*(1 - p)/n + z*z/(4*n*n))/d
    return (max(0.0, c - h), min(1.0, c + h))


def frac(m, sel):
    k, n = int((m & sel).sum()), int(sel.sum())
    lo, hi = wilson(k, n)
    return f'{k}/{n} = {k/n if n else float("nan"):.3f} [{lo:.3f}, {hi:.3f}]'


def v1_rule(J, use_v1=True):
    """v1 accept rule per record, on the v1 pick (use_v1) or on the final pick (k0, k1; its table score is smax)."""
    n = len(J['gid'])
    out = np.zeros(n, bool)
    for i in range(n):
        if use_v1:
            k0, k1 = int(J['v1_k0'][i]), int(J['v1_k1'][i])
            hit = np.flatnonzero(J['top_keys'][i] == ((k0 << 8) | k1))
            s = J['top_S'][i][hit[0]] if len(hit) else J['smax'][i]
        else:
            k0, k1, s = int(J['k0'][i]), int(J['k1'][i]), J['smax'][i]
        out[i] = s > J['null_max'][i] and all(J['ev'][i] == [k0, k1]) and all(J['od'][i] == [k0, k1])
    return out


def load_merged(d, k, merge=True):
    a, b = np.load(f'{d}/joint{k}-a.npz'), np.load(f'{d}/joint{k}-b.npz')
    J = {f: np.concatenate([a[f], b[f]]) for f in a.files}
    if merge:
        np.savez_compressed(f'{d}/joint{k}.npz', **J)
    return J


def frozen_fields(J):
    return [f for f in J if not f.startswith('x_')]


def report(J, Jx, k, thr, rerank=True, label=''):
    """J: the K run's records (frozen or with x_), Jx: the K=64 run's records (x_ fields, same row order)."""
    ok = (J['k0'] == J['t0']) & (J['k1'] == J['t1'])
    acc = J['conf'] >= thr if rerank else np.zeros(len(ok), bool)
    v1a = v1_rule(J, True)
    v1f = v1_rule(J, False)
    for r in sorted(set(J['role'].tolist())):
        m = J['role'] == r
        nulls = sorted(set(Jx['x_null'][m].tolist())) if 'x_null' in Jx else [0]
        print(f'{label}K={k} role {r}: n {m.sum()}  x_null {nulls}  pick == truth {frac(ok, m)}'
              f'  truth in top-{k} {frac(J["truth_in_top"].astype(bool), m)}')
        if rerank:
            q = np.quantile(J['conf'][m], [0.5, 0.9, 0.99, 1.0])
            print(f'   accepted conf >= {thr}: {frac(acc, m)}   conf quantiles 50/90/99/max {q.round(3).tolist()}')
            print(f'   correct among accepted {frac(ok, m & acc)}')
        print(f'   v1 rule on the v1 pick: {frac(v1a, m)}   on the final pick: {frac(v1f, m)}')


def td_stats(Jx):
    for r in sorted(set(Jx['role'].tolist())):
        m = (Jx['role'] == r) & (Jx['x_null'] == 1)
        if not m.any():
            continue
        for f in ('x_td_n_equiv', 'x_td_n_equiv_r1'):
            v = Jx[f][m]
            bins = [(1, 1), (2, 2), (3, 4), (5, 16), (17, 256), (257, 65536)]
            h = {f'{lo}-{hi}' if lo != hi else f'{lo}': int(((v >= lo) & (v <= hi)).sum()) for lo, hi in bins}
            print(f'   role {r} {f}: min {v.min()} median {np.median(v):.0f} mean {v.mean():.2f} max {v.max()}  counts {h}')
        print(f'   role {r} equivalents with a BER/inversion flag different from the truth\'s: {int(Jx["x_td_n_flagdiff"][m].sum())}'
              f' (roles with any: {int((Jx["x_td_n_flagdiff"][m] > 0).sum())})')
        print(f'   role {r} top-K candidates whose full-group decode equals the truth\'s: on the role\'s ACELP frames '
              f'{int(Jx["x_td_full_eq_slots"][m].sum())}, on every frame {int(Jx["x_td_full_eq_all"][m].sum())} (expected 0)')
        u = Jx['x_td_removed_not_full_eq_slots'][m]
        ua = Jx['x_td_removed_not_full_eq_all'][m]
        print(f'   role {r} removed keys (other than the truth) whose full-group decode differs from the truth\'s: on the '
              f'role\'s ACELP frames {int(u[u >= 0].sum())}, on every frame {int(ua[ua >= 0].sum())}'
              f'  (roles not checked, more than 256 removed: {int((u < 0).sum())})')


def compare_normal(Jn, Nn, label):
    """Roles solved normally in the null run vs the same (gid, role) of the normal run, frozen-format fields."""
    if 'x_null' not in Jn:
        return
    idx = {(int(g), int(r)): i for i, (g, r) in enumerate(zip(Nn['gid'], Nn['role']))}
    rows = np.flatnonzero(Jn['x_null'] == 0)
    if not len(rows):
        return
    bad = {}
    for i in rows:
        j = idx[(int(Jn['gid'][i]), int(Jn['role'][i]))]
        for f in frozen_fields(Jn):
            a, b = np.asarray(Jn[f][i]), np.asarray(Nn[f][j])
            same = a.shape == b.shape and (np.array_equal(a, b, equal_nan=True) if a.dtype.kind == 'f' else np.array_equal(a, b))
            if not same:
                bad.setdefault(f, 0)
                bad[f] += 1
    print(f'{label}roles solved normally in the null run: {len(rows)}; fields differing from the normal run: '
          f'{bad if bad else "none (identical)"}')


def natural_misses(N, k, thr, rerank=True):
    ok = (N['k0'] == N['t0']) & (N['k1'] == N['t1'])
    acc = N['conf'] >= thr if rerank else v1_rule(N, True)
    for r in sorted(set(N['role'].tolist())):
        m = (N['role'] == r) & ~N['truth_in_top'].astype(bool)
        print(f'   normal run K={k} role {r}: truth outside top-{k}: {int(m.sum())}; accepted among them '
              f'{frac(acc, m)} ({"conf >= %g" % thr if rerank else "v1 rule"}); correct among them {frac(ok, m)}')


def main():
    mode = sys.argv[1]
    thr = float(sys.argv[sys.argv.index('--thr') + 1]) if '--thr' in sys.argv else 0.7
    normal = sys.argv[sys.argv.index('--normal') + 1] if '--normal' in sys.argv else None
    if mode == 'syn':
        d = sys.argv[2]
        J64, J32 = load_merged(d, 64), load_merged(d, 32)
        assert (J64['gid'] == J32['gid']).all() and (J64['role'] == J32['role']).all()
        print(f'== {d}  roles solved by the K=32 track separately (x_e_src == 1): {int((J64["x_e_src"] == 1).sum())}')
        for k, J in ((32, J32), (64, J64)):
            report(J, J64, k, thr)
        td_stats(J64) if (J64['x_null'] == 1).any() else None
        if normal:
            for k, J in ((32, J32), (64, J64)):
                N = np.load(f'{normal}/joint{k}.npz')
                compare_normal(dict(J, x_null=J64['x_null']), N, f'K={k} ')
                natural_misses(N, k, thr)
    else:
        d64, d32 = sys.argv[2], sys.argv[3]
        for cap in ('dev1246', 'dev0448'):
            A, E = np.load(f'{d64}/joint-{cap}-r1.npz'), np.load(f'{d32}/joint-{cap}-r1.npz')
            print(f'== {cap}')
            for k, J in ((32, E), (64, A)):
                report(J, A, k, thr, rerank=False, label=f'{cap} ')
            td_stats(A)
            if normal:
                for k in (32, 64):
                    N = np.load(f'{normal if k == 64 else normal.replace("dev64", "dev32")}/joint-{cap}-r1.npz')
                    natural_misses(N, k, thr, rerank=False)


if __name__ == '__main__':
    main()
