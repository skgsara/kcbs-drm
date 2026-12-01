"""Absolute-floor check for part (a): per-case random-key nulls of prev / self.

    python3 work/a3h/decoys/nullz.py [--draws 2000]

For every synthetic case of results/syn_decoys.json: 2000 draws with TRUE j0..j3 (ORACLE, as everywhere in part a) and
uniform random j4..j10 (role 3: j4..j9; one draw = one mask for all the role's frames), decoded on the role's LR frames
with the true context (no gate), scored with the same prev / self pairs.  Reports, per case, the null mean/sd and
the z of (i) the truth, (ii) the best-prev wrong-prefix gate survivor, (iii) the candidate the two-statistic rule
accepts when the truth's prefix is absent from the pool (results/summary.json 'truth_prefix_absent_rule').
Writes results/nullz.json.
"""
import argparse
import json
import time

import numpy as np

from decoylib import HC, RESULTS, term_pool, term_probe, pulse_matrix, KEYED, KIND_PULSES, pair_scores, json_dump

SYN = HC/'synthetic'/'results'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--draws', type=int, default=2000)
    a = ap.parse_args()
    Z = np.load(SYN/'groups.npz')
    d = json.loads((RESULTS/'syn_decoys.json').read_text())
    S = np.load(RESULTS/'syn_decoys_scores.npz')
    out = []
    t0 = time.time()
    with term_pool(2) as pool, term_probe() as tp:
        for x in d['rows']:
            gid, role = x['id'], x['role']
            clear, masked, mask, ctx = Z['clear'][gid], Z['masked'][gid], Z['mask'][gid], Z['ctx'][gid]
            rf = np.arange(role, 60, 4)
            tr = tp.light(clear[rf], ctx=ctx[rf])
            L = rf[tr['kind'] == KIND_PULSES]
            tL = tr[tr['kind'] == KIND_PULSES]
            nL = len(L)
            stat = (clear[L, 0] == 0xF8) & (tL['is_transient'] == 0)
            rp = tp.light(clear[L - 1], ctx=ctx[L - 1])
            P_prev, okp = pulse_matrix(rp)
            stat_prev = okp & (clear[L - 1, 0] == 0xF8) & (rp['is_transient'] == 0)
            prev_pairs = [(i, P_prev[i]) for i in range(nL) if stat[i] and stat_prev[i]]
            self_pairs = [(i, i2) for i in range(nL) for i2 in range(nL) if L[i2] == L[i] + 4 and stat[i] and stat[i2]]
            rng = np.random.default_rng(5000 + gid)
            rnd = [j for j in range(4, 11) if not (role == 3 and j == 10)]
            vals = rng.integers(0, 256, (a.draws, len(rnd))).astype(np.uint8)
            base = masked[L].copy()
            for j in range(11):
                if j not in rnd:
                    base[:, 1 + KEYED[j]] ^= mask[role, j]
            cand = np.broadcast_to(base, (a.draws, nL, 33)).copy()
            for t, j in enumerate(rnd):
                cand[:, :, 1 + KEYED[j]] ^= vals[:, t][:, None]
            rec = pool.light(cand.reshape(-1, 33), ctx=np.broadcast_to(ctx[L], (a.draws, nL, 5)).reshape(-1, 5),
                             stop_at_pulses=True).reshape(a.draws, nL)
            Q, _ = pulse_matrix(rec)
            pv, sv = pair_scores(Q, prev_pairs, self_pairs)
            mp, sp = float(pv.mean()), float(pv.std(ddof=1))
            ms, ss = (float(np.nanmean(sv)), float(np.nanstd(sv, ddof=1))) if self_pairs else (np.nan, np.nan)

            def zp(v):
                return round((v - mp)/sp, 2)

            def zs(v):
                return round((v - ms)/ss, 2) if self_pairs and v is not None else None
            r = dict(id=gid, role=role, n_lr=x['n_lr'], n_prev_pairs=len(prev_pairs), n_self_pairs=len(self_pairs),
                     null_prev=(round(mp, 4), round(sp, 4)), null_self=(round(ms, 4), round(ss, 4)) if self_pairs else None,
                     truth_z_prev=zp(x['truth_prev']), truth_z_self=zs(x['truth_self']))
            # wrong-prefix survivors (all decoy kinds) and truth-prefix wrong survivors
            for grp, kinds in (('wrong_prefix', ('decoy', 'decoy_j7', 'near_j6', 'near_j7')), ('truth_prefix', ('truth',))):
                P_, S_ = [], []
                for e in x['enums']:
                    if e['kind'] not in kinds:
                        continue
                    tag = 'c%d_%s%s' % (gid, e['kind'], '' if e['k'] is None else e['k'])
                    p, s = S[tag + '_prev'], S[tag + '_self']
                    if e['kind'] == 'truth':
                        keep = S[tag + '_idx'] != int(mask[role, 8])*256 + int(mask[role, 9])
                        p, s = p[keep], s[keep]
                    P_.append(p)
                    S_.append(s)
                p = np.concatenate(P_) if P_ else np.zeros(0)
                s = np.concatenate(S_) if S_ else np.zeros(0)
                if len(p):
                    b = int(np.argmax(p))
                    r[grp + '_best_prev_z'] = zp(float(p[b]))
                    r[grp + '_best_prev_self_z'] = zs(float(s[b])) if np.isfinite(s[b]) else None
                    r[grp + '_max_self_z'] = zs(float(np.nanmax(s))) if np.isfinite(s).any() else None
                    r[grp + '_n'] = int(len(p))
                    if grp == 'wrong_prefix' and np.isfinite(s).all():
                        r['truth_absent_rule_accepts'] = bool(int(np.argmax(s)) == b)
            out.append(r)
            print(gid, role, x['n_lr'], 'null prev %.3f+-%.3f' % (mp, sp), 'truth z', r['truth_z_prev'], r['truth_z_self'],
                  'best wrong-prefix z', r.get('wrong_prefix_best_prev_z'), r.get('wrong_prefix_best_prev_self_z'),
                  'accept(abs)', r.get('truth_absent_rule_accepts'), flush=True)
    tz = np.array([r['truth_z_prev'] for r in out])
    wz = np.array([r['wrong_prefix_best_prev_z'] for r in out if 'wrong_prefix_best_prev_z' in r])
    summ = dict(cases=len(out), truth_z_prev=dict(min=float(tz.min()), median=float(np.median(tz)), max=float(tz.max())),
                best_wrong_prefix_z_prev=dict(n=int(len(wz)), min=float(wz.min()), median=float(np.median(wz)), max=float(wz.max())),
                cases_truth_z_below_max_wrong_z=int((tz < wz.max()).sum()))
    for thr in (3.0, 4.0, 5.0, 6.0):
        summ['floor_z%.0f' % thr] = dict(truth_pass=int((tz >= thr).sum()), wrong_prefix_best_pass=int((wz >= thr).sum()),
                                         truth_absent_accepts_pass=int(sum(1 for r in out if r.get('truth_absent_rule_accepts')
                                                                           and r['wrong_prefix_best_prev_z'] >= thr)))
    json_dump(dict(args=vars(a), seconds=round(time.time() - t0, 1), summary=summ, rows=out), RESULTS/'nullz.json')
    print(json.dumps(summ, indent=1))


if __name__ == '__main__':
    main()
