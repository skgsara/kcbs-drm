#!/usr/bin/env python3
"""Score renders of one keyed timeline against the aligned stream reference (descriptive;
development data).

    python score_ref.py KEYED_DIR ALIGN.json REF.wav OUT.json name=RENDER.wav [name=RENDER.wav ...]
                        [--win 4.8] [--hop 2.4] [--groups-npz LABELS.npz] [--min-acelp 0.5]

Every render is a 32 kHz WAV on keyed_listen.py's timeline (keyed.wav, a hidden-listener policy WAV,
...), or, written ref:name=PATH, a 32 kHz WAV on the reference clock (codec_ceiling.py). Windows of WIN seconds qualify when every slot lies in an accepted complete group, the lag is
defined and constant over the window, and at least MIN_ACELP of the window's slots are ACELP (speech).
With --groups-npz, every group in the window must also carry an accepted label for roles 2 and 3.
eSTOI (pystoi, 10 kHz) of each render against the reference on the same windows; also the
time-shifted control (reference moved by 5 s) for the first render.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from pystoi import stoi

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import load_keyed, words, is_acelp, Lags  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('keyed')
    ap.add_argument('align')
    ap.add_argument('ref')
    ap.add_argument('out')
    ap.add_argument('renders', nargs='+')
    ap.add_argument('--win', type=float, default=4.8)
    ap.add_argument('--hop', type=float, default=2.4)
    ap.add_argument('--groups-npz', default=None)
    ap.add_argument('--min-acelp', type=float, default=0.5)
    a = ap.parse_args()
    K = load_keyed(a.keyed)
    lags = Lags(a.align)
    meta = json.loads(Path(a.ref + '.json').read_text())
    ref, rr = sf.read(a.ref, dtype='float32')
    renders, refclock = {}, set()
    for spec in a.renders:
        n, p = spec.split('=', 1)
        if n.startswith('ref:'):
            n = n[4:]
            refclock.add(n)
        x, sr = sf.read(p, dtype='float32')
        assert sr == 32000
        renders[n] = x
    nslots = (int(K['counters'][-1]) - K['first'] + 1)*60
    ok = np.zeros(nslots, bool)
    ac = np.zeros(nslots, bool)
    lab = None
    if a.groups_npz:
        sys.path.insert(0, str(HERE))
        from summarise import accept
        z = dict(np.load(a.groups_npz))
        acc = accept(z)
        have = {}
        for i in range(len(z['counter'])):
            if not z['val'][i] and acc[i]:
                have.setdefault(int(z['counter'][i]), set()).add(int(z['role'][i]))
        lab = {c for c, s in have.items() if {2, 3} <= s}
    for i, c in enumerate(K['counters']):
        if not (K['accepted'][i] and K['present'][i].all()):
            continue
        if lab is not None and int(c) not in lab:
            continue
        b = (int(c) - K['first'])*60
        ok[b:b+60] = True
        modes, _ = words(K['du'][i])
        ac[b:b+60] = is_acelp(modes)
    W, H = int(round(a.win*50)), int(round(a.hop*50))
    rows = []
    for s0 in range(0, nslots - W + 1, H):
        if not ok[s0:s0+W].all() or ac[s0:s0+W].mean() < a.min_acelp:
            continue
        Ls = [lags.at(s) for s in (s0, s0 + W//2, s0 + W - 1)]
        if np.isnan(Ls).any() or max(Ls) - min(Ls) > 0.003:
            continue
        L = Ls[1]
        q0 = int(round((K['t0'] + s0*0.02 + L - meta['t0'])*rr))
        n = W*640
        if q0 < 0 or q0 + n > len(ref):
            continue
        rs = resample_poly(ref[q0:q0+n], 5, 16)
        row = dict(slot0=s0, acelp=round(float(ac[s0:s0+W].mean()), 3), L=L)
        for name, x in renders.items():
            seg = x[q0:q0 + n] if name in refclock else x[s0*640:s0*640 + n]
            if len(seg) < n:
                break
            row[name] = float(stoi(rs, resample_poly(seg, 5, 16), 10000, extended=True))
        q1 = q0 + 5*rr
        if q1 + n <= len(ref):
            first = next(n for n in renders if n not in refclock)
            row['shift5_' + first] = float(stoi(resample_poly(ref[q1:q1+n], 5, 16),
                                                resample_poly(renders[first][s0*640:s0*640+n], 5, 16), 10000, extended=True))
        rows.append(row)
    summ = {k: dict(n=len([r for r in rows if k in r]), mean=float(np.mean([r[k] for r in rows if k in r])),
                    median=float(np.median([r[k] for r in rows if k in r])))
            for k in (list(renders) + ['shift5_' + next(n for n in renders if n not in refclock)]) if any(k in r for r in rows)}
    Path(a.out).write_text(json.dumps(dict(keyed=a.keyed, windows=len(rows), summary=summ, rows=rows), indent=1) + '\n')
    print(json.dumps(summ, indent=1))


if __name__ == '__main__':
    main()
