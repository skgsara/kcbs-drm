"""Verifier: is the per-frame '|x| changed -> about twice the j10 damage' claim a within-frame effect or a
between-frame (content) difference?  Uses the study's per-window arrays (cache/pf_q4_*.npz) and its plan /
broadcast-derived npz (xchg_j10gate, lsb_reach); no decodes, no capture file.

For each role-0 TCX20 frame k: damage_d(k) = mean LSD lo over E-active windows k..k+3 in J10g draw d.
  between : mean damage over (frame, draw) pairs with |x| changed vs unchanged (the study's strata)
  within  : frames whose |x|-change status differs across the 5 draws: mean over frames of
            [mean damage in changed draws - mean damage in unchanged draws]  (paired, same frame)
  lsb-reaching frames only: changed vs unchanged draws (same frame type)
Writes verify/results/perframe_check.json.
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import numpy as np

V = Path(__file__).resolve().parent
S = V.parent
STREAMS = ['librosa-vibeace', 'librosa-fishin', 'wjs-07-wellside', 'nov27-programme', 'wangjaesan-02-seashore',
           'nov25-0448+0457-3205-hik', 'nov25-1246-6140-merged']


def main():
    out = {}
    rng = np.random.default_rng(99)
    for sid in STREAMS:
        Z = np.load(S / 'cache' / f'pf_q4_{sid}.npz')
        P = np.load(S / 'cache' / (f'bcast_{sid}.npz' if sid.startswith('nov25') else f'plan_{sid}.npz'))
        act = Z[f'{sid}|active']
        n = int(P['n'])
        role = np.arange(n) % 4
        t0 = P['tcx'] & (role == 0)
        k = np.flatnonzero(t0)
        k = k[k + 4 <= len(act)]
        W = np.stack([k + i for i in range(4)], 1)
        aw = act[W]
        dm = []
        for d in range(5):
            x = Z[f'{sid}|J10g|{d}|lsd_lo'][W].astype(float)
            c = aw.sum(1)
            dm.append(np.where(c > 0, np.where(aw, x, 0).sum(1) / np.maximum(c, 1), np.nan))
        dm = np.array(dm)                       # (5, nk)
        xc = np.array([P['xchg_j10gate'][d][k] for d in range(5)])
        ok = np.isfinite(dm).all(0)
        dm, xc, lr = dm[:, ok], xc[:, ok], P['lsb_reach'][k][ok]
        between = dict(changed=float(dm[xc].mean()) if xc.any() else None, unchanged=float(dm[~xc].mean()),
                       n_changed_pairs=int(xc.sum()), n_unchanged_pairs=int((~xc).sum()))
        nch = xc.sum(0)
        mixed = (nch > 0) & (nch < 5)
        if mixed.any():
            dc = np.array([dm[xc[:, i], i].mean() for i in np.flatnonzero(mixed)])
            du = np.array([dm[~xc[:, i], i].mean() for i in np.flatnonzero(mixed)])
            diff = dc - du
            bs = [rng.choice(diff, len(diff)).mean() for _ in range(2000)]
            within = dict(frames=int(mixed.sum()), mean_changed=float(dc.mean()), mean_unchanged=float(du.mean()),
                          mean_diff_db=float(diff.mean()), diff_ci95=[float(v) for v in np.percentile(bs, [2.5, 97.5])],
                          ratio=float(dc.mean() / du.mean()))
        else:
            within = dict(frames=0)
        # lsb-reaching frames whose |x| never changes vs always changes (frame type held roughly fixed)
        always = (nch == 5)
        never = (nch == 0)
        strata = dict(always_changed_frames=int(always.sum()), always_changed_damage=float(dm[:, always].mean()) if always.any() else None,
                      never_changed_frames=int(never.sum()), never_changed_damage=float(dm[:, never].mean()),
                      lsb_reaching_never_changed_frames=int((never & lr).sum()),
                      lsb_reaching_never_changed_damage=float(dm[:, never & lr].mean()) if (never & lr).any() else None,
                      lsb_not_reaching_damage=float(dm[:, ~lr].mean()))
        # damage on the frame's own window only (k) vs the three concealed windows after it
        x0 = np.array([Z[f'{sid}|J10g|{d}|lsd_lo'][k][ok] for d in range(5)], float)
        a0 = act[k][ok]
        own = dict(changed=float(x0[:, a0][xc[:, a0]].mean()) if (xc[:, a0]).any() else None,
                   unchanged=float(x0[:, a0][~xc[:, a0]].mean()))
        out[sid] = dict(between=between, within_frame=within, frame_type=strata, own_window_only=own)
        print(sid, json.dumps(out[sid]), flush=True)
    (V / 'results' / 'perframe_check.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
