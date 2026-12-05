#!/usr/bin/env python3
"""Calibrate the frame offset between DRM slots and the encoder's reference track, on exact
role-0 ACELP words (development).

    python calib.py KEYED_DIR ALIGN.json TRACK.npz OUT.json [--dmin -60 --dmax 60]

Decodes keyed.192's timeline with the LSF-dump decoder (roles 2-3 concealed, as in keyed.wav), so
role-0 LSFs after a concealed role-3 frame carry predictor error in AR/MA frames; the statistic is
the median over frames of the mean absolute LSF difference (Hz), per offset delta in ms
(reference frame start = aligned DRM frame start + delta).
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import load_keyed, keyed_timeline, is_acelp, Lags, RefTrack  # noqa: E402
from common import safe_sweep as sweep  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('keyed')
    ap.add_argument('align')
    ap.add_argument('track')
    ap.add_argument('out')
    ap.add_argument('--dmin', type=float, default=-60)
    ap.add_argument('--dmax', type=float, default=60)
    a = ap.parse_args()
    K = load_keyed(a.keyed)
    first, frames, keep, kind = keyed_timeline(K['counters'], K['du'], K['present'], K['ks'], K['accepted'])
    real, _ = sweep(frames, keep, [])
    lags = Lags(a.align)
    T = RefTrack(a.track)
    rows = []
    for s in range(len(kind)):
        if kind[s] != 1 or s not in real or not is_acelp(frames[s, 0]):
            continue
        L = lags.at(s)
        if np.isnan(L):
            continue
        p = (K['t0'] + s*0.02 + L - T.t0) * T.rate
        rows.append((s, p, real[s]))
    print('role-0 ACELP frames with lag:', len(rows))
    res = []
    for d in np.arange(a.dmin, a.dmax + 0.5, 1.0):
        err = []
        for s, p, lsf in rows:
            r = T.get(p + d*32)
            if r is not None:
                err.append(np.abs(r - lsf).mean())
        res.append(dict(delta_ms=float(d), n=len(err), median=float(np.median(err)), mean=float(np.mean(err))))
    best = min(res, key=lambda x: x['median'])
    print('best', best)
    for x in res[::5]:
        print(x)
    Path(a.out).write_text(json.dumps(dict(keyed=a.keyed, n_frames=len(rows), best=best, scan=res), indent=1) + '\n')


if __name__ == '__main__':
    main()
