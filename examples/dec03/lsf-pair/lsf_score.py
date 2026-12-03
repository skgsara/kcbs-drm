#!/usr/bin/env python3
"""Score the 256 values of a pseudo-hidden LSF key byte from lsf_scan.py output (development probe).

    python examples/dec03/lsf-pair/lsf_score.py work/dec03-lsf/scan-r1-j0.npz [--terms valid,left,right,gap]

Per target frame s and candidate key v the frame's plaintext byte is cipher[s] ^ v, whose decoded
end-frame LSF vector is cand_lsf[s, cipher[s] ^ v]. Terms (log-likelihood ratios, summed over frames):
  valid  candidate decoded with bfi or BER_detect raised: log 1e-3
  left   per-dimension Laplace-mixture density of LSF(target) - LSF(t), t the nearest exact frame
         (role 0 or 1) to the left within 3 frames, when it is ACELP; scale per lag (1 and 3 fitted,
         2 their geometric mean)
  right  the same for the nearest exact frame to the right
  gap    number of adjacent LSF gaps at the 70 Hz reorder clamp, Poisson rates fitted on exact frames
Densities are fitted on the other capture's exact role-0 -> role-1 pairs (devvals.npz). Reported per
capture: top-1, per-bit accuracy and coverage at flip margins.
"""
import argparse
import numpy as np

ROOT = __import__('pathlib').Path(__file__).resolve().parents[3]


def acelp(m):
    return (m >= 0x50) & (m < 0xa0)


def fit(devvals, dev_caps, cap):
    z = np.load(devvals)
    v, m, good = z['vals'], z['mode'], z['good']
    gid = z['gid']
    slot = np.arange(len(m)) % 60
    sel = np.isin(gid, np.flatnonzero(dev_caps != cap))
    r0 = np.flatnonzero(sel & good & (slot % 4 == 0) & acelp(m))
    r1 = r0 + 1
    ok = good[r1] & acelp(m[r1])
    d = v[r1[ok], 0:16] - v[r0[ok], 0:16]
    scale = np.median(np.abs(d), 0) / np.log(2)
    r3 = r1 + 3                                   # role 1 -> next role 0 (lag 3), same group
    ok3 = ok & (r3 < len(m))
    ok3[ok3] &= good[r3[ok3]] & acelp(m[r3[ok3]]) & (gid[r3[ok3]] == gid[r1[ok3]])
    d3 = v[r3[ok3], 0:16] - v[r1[ok3], 0:16]
    scale3 = np.median(np.abs(d3), 0) / np.log(2)
    scales = {1: scale, 3: scale3, 2: np.sqrt(scale*scale3)}
    gaps = np.diff(v[r0, 0:16], axis=1)
    nclamp = (np.abs(gaps - 70) < 0.05).sum(1)
    lam = max(nclamp.mean(), 1e-3)
    return dict(scale=scale, scales=scales, lam=lam)


def lap(d, scale, w=0.85, broad=1500.0):
    p = w*np.exp(-np.abs(d)/scale)/(2*scale) + (1-w)*np.exp(-np.abs(d)/broad)/(2*broad)
    return np.log(p) - np.log(1/6400)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scan')
    ap.add_argument('--devvals', default=str(ROOT/'work/devsets/devvals.npz'))
    ap.add_argument('--devsets', nargs='+', default=[str(ROOT/'work/devsets/dev1246.npz'), str(ROOT/'work/devsets/dev0448.npz')])
    ap.add_argument('--terms', default='valid,left,right,gap')
    ap.add_argument('--min-frames', type=int, default=2)
    ap.add_argument('--dims', default='0-15', help='LSF dimensions in the trajectory terms, e.g. 0-7')
    ap.add_argument('--fit-all', action='store_true', help='fit densities on all DEV groups (for synthetic scans)')
    ap.add_argument('--null-reps', type=int, default=100)
    a = ap.parse_args()
    terms = set(a.terms.split(','))
    lo, hi = (int(x) for x in a.dims.split('-'))
    D = slice(lo, hi + 1)
    dev_caps = []
    for c, p in enumerate(a.devsets):
        dev_caps += [c]*int(np.load(p)['accepted'].sum())
    dev_caps = np.array(dev_caps)
    S = np.load(a.scan)
    role = int(S['role'])
    v = np.arange(256)
    for cap in sorted(set(S['cap'].tolist())):
        F = fit(a.devvals, dev_caps, -1 if a.fit_all else cap)
        res, bitres = [], []
        for i in np.flatnonzero(S['cap'] == cap):
            modes, lsf = S['modes'][i], S['lsf'][i].astype(float)
            cl, bad = S['cand_lsf'][i].astype(float), S['diag_bad'][i]
            cipher, truth_plain = S['cipher'][i].astype(int), S['truth'][i].astype(int)
            tabs = []          # per informative frame: score table over the 256 plaintext values
            for k in range(15):
                s = role + 4*k
                if not acelp(modes[s]):
                    continue
                p = v                      # table indexed by plaintext value
                L = cl[k][p]
                score = np.zeros(256)
                if 'valid' in terms:
                    score += np.where(bad[k][p], np.log(1e-3), 0.0)
                if 'left' in terms:
                    for lag in (1, 2, 3):
                        t = s - lag
                        if t >= 0 and t % 4 in (0, 1):
                            if acelp(modes[t]):
                                score += lap(L[:, D] - lsf[t][D], F['scales'][lag][D]).sum(1)
                            break
                if 'right' in terms:
                    for lag in (1, 2, 3):
                        t = s + lag
                        if t < 60 and t % 4 in (0, 1):
                            if acelp(modes[t]):
                                score += lap(lsf[t][D] - L[:, D], F['scales'][lag][D]).sum(1)
                            break
                if 'gap' in terms:
                    nc = (np.abs(np.diff(L, axis=1) - 70) < 0.05).sum(1)
                    lam_r = 4.0
                    score += nc*np.log(F['lam']/lam_r) - (F['lam'] - lam_r)
                tabs.append((k, score))
            n = len(tabs)
            if n < a.min_frames:
                continue
            ks_ = np.array([t[0] for t in tabs])
            T = np.array([t[1] for t in tabs])                       # (n, 256) over plaintext
            def key_tab(rows, cph):           # score of every key v over frames `rows`; cph (n,) ciphertext
                return T[rows[:, None], cph[rows][:, None] ^ v[None, :]].sum(0)
            score = key_tab(np.arange(n), cipher[ks_])
            # randomisation null: an independent random mask per frame, best score each time
            rng = np.random.default_rng(int(S['gidx'][i]) * 7 + cap)
            null = np.array([key_tab(np.arange(n), cipher[ks_] ^ rng.integers(0, 256, n)).max() for _ in range(a.null_reps)])
            ev, od = np.arange(0, n, 2), np.arange(1, n, 2)
            b_ev, b_od = int(np.argmax(key_tab(ev, cipher[ks_]))), int(np.argmax(key_tab(od, cipher[ks_])))
            truth = int(cipher[0] ^ truth_plain[0])
            order = np.argsort(-score)
            best = int(order[0])
            for b in range(8):
                mb = (v >> b) & 1
                bitres.append((b, ((best ^ truth) >> b) & 1 == 0,
                               score[mb == ((best >> b) & 1)].max() - score[mb != ((best >> b) & 1)].max()))
            res.append((best == truth, int(np.flatnonzero(order == truth)[0]), n,
                        score[best] > null.max(), score[order[0]] - score[order[1]], b_ev == best and b_od == best))
        if not res:
            print(f'capture {cap}: no groups with >= {a.min_frames} informative frames')
            continue
        R = np.array(res, float)
        BR = np.array(bitres, float)
        for nm, sel in (('beats null', R[:, 3] > 0), ('null + split-half agree', (R[:, 3] > 0) & (R[:, 5] > 0)),
                        ('null + split + margin>=4', (R[:, 3] > 0) & (R[:, 5] > 0) & (R[:, 4] >= 4))):
            print(f'   accept: {nm:26s} coverage {sel.mean():.3f}  byte acc {R[sel,0].mean() if sel.any() else np.nan:.3f}  wrong {int((sel & (R[:,0]==0)).sum())}/{int(sel.sum())}')
        print(f'capture {cap} role {role} j{int(S["j"])}: groups {len(R)}  top-1 {R[:,0].mean():.3f}  top-4 {np.mean(R[:,1]<4):.3f}  median frames {np.median(R[:,2])}')
        for b in range(7, -1, -1):
            x = BR[BR[:, 0] == b]
            line = ' '.join(f'm>={t}: {np.mean(x[x[:,2]>=t,1]) if (x[:,2]>=t).any() else np.nan:.3f}/{np.mean(x[:,2]>=t):.2f}' for t in (0, 2, 4, 8))
            print(f'   key bit {b}: acc/cov  {line}')


if __name__ == '__main__':
    main()
