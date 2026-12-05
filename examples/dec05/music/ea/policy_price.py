"""End-to-end music quality of the A3.1-T TCX20 policy as a function of its commit rate (2026-12-05).

    work/venv311/bin/python examples/dec05/music/ea/policy_price.py [--out policy_price.json]

The A3.1-T solver (examples/nov30/a3h2/tcx20-pipeline) commits exact j5..j8 for a verified fraction of eligible
hidden role-1 TCX20 roles at a bounded wrong rate (0/170 at n_gate>=4, upper bound 1.75%), and abstains on the
rest. Real captures carry no role-1 j5+ truth, so its accuracy is only measurable on syn-dev; this harness takes
the measured commit behaviour as given and prices the MUSIC it yields, which no earlier study did.

Policy per hidden-role (roles 1-3) TCX20 word: a committed role gets j0..j8 exact and j9/j10 random-filled (the
decided TCX20 tail policy -- erasure-aware decode was killed); an abstained role is concealed. Role 0 is exact.
We sweep the fraction f of hidden roles committed (f=0 is conceal-all, the 64% baseline; f=1 is every hidden role
at the j0..j8 state), decode through tcx_ea against the exact decode as truth, and read equivalent i.i.d.
erasure off the per-source calibration. f = 0.72 marks the syn-dev role-1 commit rate from the verified study.
Development data; syn-dev music; descriptive.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
from ea import EADecoder                                   # noqa: E402

RATE, L = 32000, 640
KEY = 1 + 3 * np.arange(11)
WPG = 60
ERASURE = (0, 2, 5, 10, 25, 50, 75)
MUSIC = ('nov27-programme', 'wangjaesan-02-seashore', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin')
FRACS = (0.0, 0.25, 0.5, 0.72, 1.0)


def lsd_lo(x, ref, sel):
    nF = min(len(x), len(ref)) // L
    X = x[:nF * L].astype(np.float32).reshape(nF, L)
    R = ref[:nF * L].astype(np.float32).reshape(nF, L)
    fr = (R ** 2).sum(1)
    a = sel[:nF] & (fr > L * (32768 * 10 ** (-60 / 20)) ** 2)
    if not a.any():
        return None
    w = np.hanning(L).astype(np.float32)
    S = (20 * np.log10(np.abs(np.fft.rfft(X * w, axis=1)) + 1) - 20 * np.log10(np.abs(np.fft.rfft(R * w, axis=1)) + 1))
    fq = np.fft.rfftfreq(L, 1 / RATE)
    lo = (fq >= 50) & (fq < 8000)
    return float(np.sqrt((S[a][:, lo] ** 2).mean(1)).mean())


def eq(v, curve):
    yy = np.maximum.accumulate(np.array(curve))
    return float(np.interp(v, ERASURE, yy) if False else (np.interp(v, yy, ERASURE) if v <= yy[-1] else float('inf')))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--streams', default=str(ROOT / 'work/phase1/streams'))
    ap.add_argument('--out', default=str(HERE / 'policy_price.json'))
    a = ap.parse_args()
    rows = []
    with EADecoder(RATE) as d:
        for name in MUSIC:
            fr0 = np.load(Path(a.streams, 'eval', f'{name}.npz'))['frames']
            nG = len(fr0) // WPG
            n = nG * WPG
            fr0 = fr0[:n]
            idx = np.arange(n)
            role = idx % 4
            grp = idx // WPG
            tcx = fr0[:, 0] >= 0xFC
            hidden_role = role >= 1
            truth = d.decode(fr0)[:n * L]
            allgood = np.ones(n, bool)
            # calibration curve (i.i.d. all-frame erasure)
            curve = []
            for p in ERASURE:
                vals = []
                for draw in range(3):
                    rng = np.random.default_rng([20261205, 4, draw, sum(map(ord, name)), p])
                    g = allgood.copy(); g[rng.random(n) < p / 100] = False
                    vals.append(lsd_lo(d.decode(fr0, g), truth, allgood))
                curve.append(float(np.mean(vals)))
            # per (role, group) hidden units; commit a fraction f, rest concealed
            units = [(r, gg) for gg in range(nG) for r in (1, 2, 3)]
            for f in FRACS:
                for draw in range(3):
                    rng = np.random.default_rng([20261205, 5, draw, sum(map(ord, name)), int(f * 100)])
                    commit = {u for u in units if rng.random() < f}
                    f2 = fr0.copy()
                    good = allgood.copy()
                    # committed roles: j0..j8 exact (already exact in syn frames), j9/j10 random-filled on TCX20
                    rmask = np.zeros(n, bool)
                    for (r, gg) in units:
                        sel = (role == r) & (grp == gg)
                        if (r, gg) in commit:
                            tsel = sel & tcx
                            cols = KEY[9:]                     # j9, j10
                            f2[np.ix_(tsel, cols)] ^= rng.integers(1, 256, (int(tsel.sum()), len(cols))).astype(np.uint8)
                            # non-TCX hidden words of a committed role: leave exact (ACELP/HQ handled elsewhere)
                        else:
                            good[sel] = False                  # abstain -> conceal the whole hidden role
                    pcm = d.decode(f2, good)[:n * L]
                    for region, s in (('e2e', allgood), ('hidden_tcx', hidden_role & tcx)):
                        v = lsd_lo(pcm, truth, s)
                        if v is not None:
                            rows.append(dict(source=name, f=f, draw=draw, region=region, lsd_lo=v,
                                             eq=eq(v, curve)))
            print(name, 'done', flush=True)
    Path(a.out).write_text(json.dumps(dict(rows=rows), indent=1))
    import collections
    agg = collections.defaultdict(list)
    for r in rows:
        if r['region'] == 'e2e':
            agg[r['f']].append(r['eq'])
    print('\nA3.1-T policy, end-to-end music equivalent erasure %% (LSD lo), mean over sources:')
    print('  commit fraction f :  ' + '  '.join(f'{f:.2f}' for f in FRACS))
    print('  eq-erasure %%      :  ' + '  '.join(f'{np.nanmean(agg[f]):5.1f}' for f in FRACS))
    print('  (f=0 conceal-all baseline; f=0.72 the verified syn-dev role-1 commit rate)')
    print('wrote', a.out)


if __name__ == '__main__':
    main()
