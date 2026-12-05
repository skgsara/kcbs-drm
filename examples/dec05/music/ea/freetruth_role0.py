"""Free-truth role-0-as-hidden pricing on real DEV captures (rank-1 of the music-strategy consult).

    work/venv311/bin/python examples/dec05/music/ea/freetruth_role0.py [--out freetruth_role0.json]

Role 0 of an accepted group is the one hidden class with free truth on a real capture: its full key comes from
the text tail, so its exact decode is the truth, and it carries the real on-air mix of TCX20, HQ and ACELP
(music and speech). Each role-0 accepted word is posed as hidden -- bytes k..10 unknown -- and the policies are
scored against the exact role-0 decode, per content class. Roles 1-3 stay concealed in truth and in every arm,
so the difference isolates role 0.

Because role-0 words sit 80 ms apart (every fourth slot), the metric is per-frame spectral: LSD 50-8000 Hz and
8-16 kHz and ESR over the role-0 active frames of each class. (eSTOI / segmental SNR need contiguous audio and
are not meaningful here; real-broadcast speech eSTOI is measured contiguously in examples/dec05/reflabel.) The
equivalent i.i.d. role-0-word erasure scale is reported where it stays on-scale.

Policies: exact (control), conceal, randomfill_k (bytes j>k random, k=0..9 -- the prefix curve), ea_k for TCX20
role-0 words (k=5,9,10). Development data only; sealed TEST untouched; v3 frozen.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'scripts'))
from ea import EADecoder, ea_byte                      # noqa: E402
from keyed_listen import keyed_timeline                # noqa: E402

RATE, L = 32000, 640
KEY = 1 + 3 * np.arange(11)
ERASURE = (0, 2, 5, 10, 25, 50, 75)
CAPS = ('dev0448', 'dev1246')


def classes(mode):
    return dict(tcx20=mode >= 0xFC, hq=(mode >= 0xF8) & (mode < 0xFC), acelp=mode < 0xF8)


def frame_spectral(x, ref):
    nF = min(len(x), len(ref)) // L
    X = x[:nF * L].astype(np.float32).reshape(nF, L)
    R = ref[:nF * L].astype(np.float32).reshape(nF, L)
    fr = (R ** 2).sum(1)
    active = fr > L * (32768 * 10 ** (-60 / 20)) ** 2
    fe = ((X - R) ** 2).sum(1)
    wnd = np.hanning(L).astype(np.float32)
    S = (20 * np.log10(np.abs(np.fft.rfft(X * wnd, axis=1)) + 1)
         - 20 * np.log10(np.abs(np.fft.rfft(R * wnd, axis=1)) + 1))
    fq = np.fft.rfftfreq(L, 1 / RATE)
    lo, hi = (fq >= 50) & (fq < 8000), (fq >= 8000) & (fq < 16000)
    return dict(active=active, fr=fr, fe=fe,
                lsd_lo=np.sqrt((S[:, lo] ** 2).mean(1)), lsd_hi=np.sqrt((S[:, hi] ** 2).mean(1)))


def region(fm, sel):
    a = fm['active'] & sel[:len(fm['active'])]
    if not a.any():
        return None
    return dict(n=int(a.sum()),
                esr_db=float(10 * np.log10(fm['fe'][a].sum() + 1e-3) - 10 * np.log10(fm['fr'][a].sum() + 1e-3)),
                lsd_lo=float(fm['lsd_lo'][a].mean()), lsd_hi=float(fm['lsd_hi'][a].mean()))


def eq(value, ps, vals):
    yy = np.maximum.accumulate(np.array(vals))
    return float(np.interp(value, yy, ps)) if value <= yy[-1] else float('inf')


def run_cap(name, d):
    z = np.load(ROOT / f'work/devsets/{name}.npz', allow_pickle=True)
    present = np.ones((len(z['counters']), 3), bool)
    _, frames, keep, kind = keyed_timeline(z['counters'], z['du'], present, z['ks'], z['accepted'], role1='conceal')
    frames = np.ascontiguousarray(frames)
    n = len(frames)
    role = np.arange(n) % 4
    r0 = (kind == 1) & (role == 0)                     # role-0 words with free truth (accepted groups)
    cls = classes(frames[:, 0])
    truth = d.decode(frames, keep)
    rows = []

    def score(strategy, f, ea, draw=0):
        pcm = d.decode(f, keep, ea)
        fm = frame_spectral(pcm, truth)
        for cname, cmask in cls.items():
            rm = region(fm, r0 & cmask)
            if rm:
                rows.append(dict(cap=name, strategy=strategy, draw=draw, cls=cname, **rm))

    score('exact', frames, None)
    # conceal role 0: erase the role-0 accepted words
    g = keep.copy(); g[r0] = False
    pcm = d.decode(frames, g)
    fm = frame_spectral(pcm, truth)
    for cname, cmask in cls.items():
        rm = region(fm, r0 & cmask)
        if rm:
            rows.append(dict(cap=name, strategy='conceal', draw=0, cls=cname, **rm))
    # random-fill prefix curve and the i.i.d. erasure calibration
    cal = {c: {m: {p: [] for p in ERASURE} for m in ('esr_db', 'lsd_lo', 'lsd_hi')} for c in cls}
    for draw in range(3):
        rng = np.random.default_rng([20261205, 1, draw, sum(map(ord, name))])
        for k in range(0, 10):
            f = frames.copy()
            cols = KEY[k + 1:]
            f[np.ix_(r0, cols)] ^= rng.integers(1, 256, (int(r0.sum()), len(cols))).astype(np.uint8)
            score(f'randomfill_{k}', f, None, draw)
        for p in ERASURE:
            g = keep.copy()
            g[r0 & (rng.random(n) < p / 100)] = False
            fm = frame_spectral(d.decode(frames, g), truth)
            for cname, cmask in cls.items():
                rm = region(fm, r0 & cmask)
                if rm:
                    for m in ('esr_db', 'lsd_lo', 'lsd_hi'):
                        cal[cname][m][p].append(rm[m])
    # EA on TCX20 role-0 words
    for k in (5, 9, 10):
        for pol in (0, 1):
            ea = np.where(r0 & cls['tcx20'], ea_byte(k, False, pol), 0)
            score(f'ea_{k}_p{pol}', frames, ea)
    # equivalent erasure per class from the calibration curves
    curves = {c: {m: [float(np.mean(cal[c][m][p])) for p in ERASURE] for m in cal[c]} for c in cls}
    for r in rows:
        for m in ('esr_db', 'lsd_lo', 'lsd_hi'):
            r[f'eq_{m}'] = eq(r[m], ERASURE, curves[r['cls']][m])
    return rows, curves


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(HERE / 'freetruth_role0.json'))
    a = ap.parse_args()
    allrows, curves = [], {}
    with EADecoder(RATE) as d:
        for name in CAPS:
            rows, cv = run_cap(name, d)
            allrows += rows
            curves[name] = cv
            print(name, 'done', flush=True)
    Path(a.out).write_text(json.dumps(dict(rows=allrows, calibration=curves), indent=1))
    # summary: eq-erasure (LSD lo) per class x strategy, mean over caps and draws
    import collections
    agg = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in allrows:
        agg[r['cls']][r['strategy']].append(r['eq_lsd_lo'])
    raw = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in allrows:
        raw[r['cls']][r['strategy']].append(r['lsd_lo'])
    order = ['exact', 'conceal'] + [f'randomfill_{k}' for k in range(0, 10)] + \
        [f'ea_{k}_p{p}' for k in (5, 9, 10) for p in (0, 1)]
    for cls in ('tcx20', 'hq', 'acelp'):
        print(f'\n[{cls}] role-0-as-hidden  (eq-erasure %% | raw LSD 50-8000 Hz)')
        for s in order:
            if s in agg[cls]:
                e = np.nanmean(agg[cls][s]); rl = np.nanmean(raw[cls][s])
                print(f'  {s:14s} {e:6.1f} | {rl:6.2f}')
    print('wrote', a.out)


if __name__ == '__main__':
    main()
