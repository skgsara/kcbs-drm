#!/usr/bin/env python3
"""eSTOI of whole-timeline renders on a common DRM-time window grid (coverage view; descriptive,
development data).

    python score_coverage.py REF.wav OUT.json --align A.json [B.json ...] --start UTC --end UTC
                             name=KEYED_DIR:RENDER.wav [name=KEYED_DIR:RENDER.wav ...] [--win 4.8] [--hop 2.4]

Unlike score_ref.py, windows are NOT restricted to keyed groups: every window of the grid whose
programme lag L is defined (an align.py window with r >= 0.6 covers it, all covering windows of all
align files agree within 3 ms, constant over the window) is scored, so reception gaps and concealment
count, as a listener hears them. DRM time t of a render sample: T(first_counter) + sample/32000.
Per window, each render also records whether all its slots lie in accepted complete groups of its own
keyed timeline ('cov_<name>').
"""
import argparse
import datetime
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from pystoi import stoi

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import load_keyed, Lags  # noqa: E402


def utc(s, day='2026-12-04'):
    return datetime.datetime.fromisoformat(f'{day}T{s}+00:00').timestamp()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('ref')
    ap.add_argument('out')
    ap.add_argument('renders', nargs='+')
    ap.add_argument('--align', nargs='+', required=True)
    ap.add_argument('--start', required=True)
    ap.add_argument('--end', required=True)
    ap.add_argument('--win', type=float, default=4.8)
    ap.add_argument('--hop', type=float, default=2.4)
    a = ap.parse_args()
    meta = json.loads(Path(a.ref + '.json').read_text())
    ref, rr = sf.read(a.ref, dtype='float32')
    lags = [Lags(p) for p in a.align]
    R = {}
    for spec in a.renders:
        n, rest = spec.split('=', 1)
        kd, wav = rest.split(':', 1)
        K = load_keyed(kd)
        x, sr = sf.read(wav, dtype='float32')
        assert sr == 32000
        nslots = (int(K['counters'][-1]) - K['first'] + 1)*60
        ok = np.zeros(nslots, bool)
        for i, c in enumerate(K['counters']):
            if K['accepted'][i] and K['present'][i].all():
                b = (int(c) - K['first'])*60
                ok[b:b+60] = True
        R[n] = dict(x=x, t0=K['t0'], ok=ok)
    t_start, t_end = utc(a.start), utc(a.end)
    rows = []
    t = t_start
    n = int(round(a.win*32000))
    while t + a.win <= t_end:
        Ls = []
        for tt in (t, t + a.win/2, t + a.win - 0.02):
            vals = [lg.at(int(round((tt - lg.t0)/0.02))) for lg in lags]
            vals = [v for v in vals if not np.isnan(v)]
            Ls.append(np.nan if not vals or max(vals) - min(vals) > 0.003 else vals[0])
        if not np.isnan(Ls).any() and max(Ls) - min(Ls) <= 0.003:
            L = Ls[1]
            q0 = int(round((t + L - meta['t0'])*rr))
            if 0 <= q0 and q0 + n <= len(ref):
                rs = resample_poly(ref[q0:q0+n], 5, 16)
                row = dict(t=round(t - t_start, 2), L=L)
                for name, r in R.items():
                    p0 = int(round((t - r['t0'])*32000))
                    if p0 < 0 or p0 + n > len(r['x']):
                        continue
                    row[name] = float(stoi(rs, resample_poly(r['x'][p0:p0+n], 5, 16), 10000, extended=True))
                    s0 = int(round((t - r['t0'])/0.02))
                    row['cov_' + name] = bool(r['ok'][s0:s0 + int(a.win*50)].all()) if s0 + int(a.win*50) <= len(r['ok']) else False
                rows.append(row)
        t += a.hop
    names = list(R)
    common = [r for r in rows if all(k in r for k in names)]
    summ = dict(windows=len(rows), common_windows=len(common),
                common={k: dict(mean=float(np.mean([r[k] for r in common])), median=float(np.median([r[k] for r in common])),
                                covered_frac=float(np.mean([r['cov_' + k] for r in common])))
                        for k in names} if common else {})
    Path(a.out).write_text(json.dumps(dict(args=vars(a), summary=summ, rows=rows), indent=1) + '\n')
    print(json.dumps(summ, indent=1))


if __name__ == '__main__':
    main()
