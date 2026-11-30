"""Verifier check: does masked byte j10 ever change the decoded |x| of a genuine TCX20 frame?

    python3 work/a3h/tcx20/verify/j10_absx.py [--music 2000] [--broadcast 1000]

The study's headline says "all 256 j10 values give identical |x|" (from 5 joint (j9, j10)
enumerations, results/stage4_tcx.json).  byte_regions says j10 is 11% escape-LSB bits.
Here: for a random sample of genuine TCX20 frames (syn-dev music, all roles; DEV broadcast
role-0 frames under CRC-supported text keys that pass the strict gate), decode all 256 values
of j10 with every other byte TRUE (oracle base, same as the study's negative control) and count
frames where some j10 value changes |x| on some line, and the share of j10 values that do.
Also reproduces the 5 mode-B cases of stage4_tcx.json with j9 true.
Uses the study's probe read-only (TcxPool(2)).  Writes verify/j10_absx.json.
"""
import argparse, json, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'scripts'))
sys.dont_write_bytecode = True
import numpy as np
from common import *  # noqa
HERE = Path(__file__).resolve().parent   # verify/ (re-set: common's star import overwrites HERE)


def j10_effect(tp, F, chunk=16):
    """F (n,33). Returns per frame: n_values_changing_absx (0..255), any_lsb_region_in_j10."""
    nchg = np.zeros(len(F), int)
    lsb_in_j10 = np.zeros(len(F), bool)
    nz_dep10 = np.zeros(len(F), int)
    for a in range(0, len(F), chunk):
        T = F[a:a + chunk]
        X = np.repeat(T[None], 256, 0).copy()
        X[:, :, 1 + 3*10] ^= np.arange(256, dtype=np.uint8)[:, None]
        r = tp.light(X.reshape(-1, 33), compact=640).reshape(256, len(T))
        ax = np.abs(r['x'].astype(np.int32))
        chg = (ax != ax[0:1]).any(-1)          # (256, n): value differs from truth (delta 0)
        nchg[a:a + len(T)] = chg.sum(0)
        t = r[0]
        lsb_in_j10[a:a + len(T)] = (t['lsb_next'].astype(int) + 1) <= 255
        nz_dep10[a:a + len(T)] = (((t['dep'].astype(int) >> 10) & 1).astype(bool) & (t['x'] != 0)).sum(-1)
    return nchg, lsb_in_j10, nz_dep10


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--music', type=int, default=2000)
    ap.add_argument('--broadcast', type=int, default=1000)
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(1010)
    out = dict(oracle='all bytes other than j10 are TRUE (oracle base); truth only defines the base frame')
    fr_m = []
    for pool, name in sources('music'):
        fr, _ = load_source(pool, name)
        fr_m.append(fr[is_tcx20(fr)])
    Fm = np.concatenate(fr_m)
    Fm = Fm[rng.choice(len(Fm), min(a.music, len(Fm)), replace=False)]
    G, _ = dev_groups()
    fb = []
    for cap, rows in G.items():
        f, _ = role0_frames(rows)
        fb.append(f[is_tcx20(f)])
    Fb = np.concatenate(fb)
    with TcxPool(2) as tp:
        rb = tp.light(Fb, compact=1)
        Fb = Fb[canonical(rb, Fb)['ok']]          # genuine (strict-gate) frames only, as the study
        Fb = Fb[rng.choice(len(Fb), min(a.broadcast, len(Fb)), replace=False)]
        for nm, F in (('syn_dev_music', Fm), ('broadcast_dev_role0', Fb)):
            nchg, lsb, dep10 = j10_effect(tp, F)
            out[nm] = dict(frames=int(len(F)),
                           frames_where_some_j10_value_changes_absx=int((nchg > 0).sum()),
                           share=round(float((nchg > 0).mean()), 4),
                           mean_share_of_255_wrong_values_changing_absx=round(float(nchg.mean()/255), 4),
                           median_wrong_values_changing_absx_when_any=float(np.median(nchg[nchg > 0])) if (nchg > 0).any() else None,
                           frames_lsb_region_reaches_j10=int(lsb.sum()),
                           frames_with_nonzero_line_dep_on_j10=int((dep10 > 0).sum()),
                           changes_without_dep10_flag=int(((nchg > 0) & (dep10 == 0)).sum()))
            print(nm, out[nm], round(time.time() - t0, 1), flush=True)
        # the 5 mode-B cases of stage4_tcx.json, j9 true, all 256 j10
        s4 = json.loads((RESULTS/'stage4_tcx.json').read_text())
        caseout = []
        for it in s4['items']:
            if it['mode'] != 'B':
                continue
            pool = 'eval' if it['src'] in MUSIC['eval'] else 'prior'
            fr, _ = load_source(pool, it['src'])
            grp = fr[60*it['g']:60*it['g'] + 60]
            T = grp[it['r']::4]
            T = T[is_tcx20(T)]
            nchg, lsb, dep10 = j10_effect(tp, T)
            caseout.append(dict(src=it['src'], g=it['g'], r=it['r'], tcx20_frames=int(len(T)),
                                frames_where_j10_changes_absx=int((nchg > 0).sum()),
                                study_truth_class_size=it['truth_class_size']))
        out['stage4_mode_B_cases'] = caseout
        print(caseout)
    out['seconds'] = round(time.time() - t0, 1)
    (HERE/'j10_absx.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
