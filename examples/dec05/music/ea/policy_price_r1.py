"""Corrected end-to-end pricing of the TCX20 j5..j8 solver as music (role-1-only; 2026-12-05).

    work/venv311/bin/python examples/dec05/music/ea/policy_price_r1.py [--out policy_price_r1.json]

Supersedes the operating-point reading in policy_price.py, per the Mythos reply
(docs/consult/mythos-evening-reply-2026-12-05.md, correction 1). policy_price.py committed roles 1, 2 AND 3 and
left the HQ/ACELP words of a committed role EXACT, so its 40.6%/28.2% assumed a roles-2-3 solver (stopped by E2),
free exact HQ, and syn-dev's near-universal eligibility -- none of which exist. This harness prices only what
exists: a role-1 TCX20 j5..j8 committer. In a committed role-1 group the TCX20 words get j0..j8 exact + j9/j10
random-filled (the decided tail policy), and the role's NON-TCX (HQ/ACELP) words are CONCEALED (no solver). Roles
2 and 3 are always concealed; role 0 is exact. We sweep f1 = fraction of role-1 groups committed and read the
broadcast operating point from the census eligibility T6 (0.52 at 3205 / 0.34 at 6140 kHz -- the DEV mode-byte
eligibility pattern) times the solver recall ~0.78, i.e. f1 ~ 0.27-0.41. Both a saturating-aware LSD (50-8000 Hz)
and ESR are reported, each read against its own i.i.d. all-frame erasure calibration (Mythos correction 2: record
ESR beside LSD). Development data; syn-dev music; descriptive; decides nothing.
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
# f1 = fraction of ROLE-1 groups committed. Operating points: census eligibility T6 x recall 0.78.
ELIG = {'6140': 0.34, '3205': 0.52}
RECALL = 0.78
OP = {'6140': ELIG['6140'] * RECALL, '3205': ELIG['3205'] * RECALL}   # ~0.27 / ~0.41
FRACS = (0.0, round(OP['6140'], 3), round(OP['3205'], 3), 0.5, 0.78, 1.0)


def metrics(x, ref, sel):
    """Per-frame LSD (50-8000 Hz) mean and aggregate ESR (dB) over active frames in sel."""
    nF = min(len(x), len(ref)) // L
    X = x[:nF * L].astype(np.float32).reshape(nF, L)
    R = ref[:nF * L].astype(np.float32).reshape(nF, L)
    fr = (R ** 2).sum(1)
    a = sel[:nF] & (fr > L * (32768 * 10 ** (-60 / 20)) ** 2)
    if not a.any():
        return None, None
    w = np.hanning(L).astype(np.float32)
    S = (20 * np.log10(np.abs(np.fft.rfft(X * w, axis=1)) + 1) - 20 * np.log10(np.abs(np.fft.rfft(R * w, axis=1)) + 1))
    fq = np.fft.rfftfreq(L, 1 / RATE)
    lo = (fq >= 50) & (fq < 8000)
    lsd = float(np.sqrt((S[a][:, lo] ** 2).mean(1)).mean())
    fe = ((X[a] - R[a]) ** 2).sum()
    esr = float(10 * np.log10(fe + 1e-3) - 10 * np.log10((R[a] ** 2).sum() + 1e-3))
    return lsd, esr


def eq(v, curve):
    yy = np.maximum.accumulate(np.array(curve))
    return float(np.interp(v, yy, ERASURE)) if v <= yy[-1] else float('inf')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--streams', default=str(ROOT / 'work/phase1/streams'))
    ap.add_argument('--out', default=str(HERE / 'policy_price_r1.json'))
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
            truth = d.decode(fr0)[:n * L]
            allgood = np.ones(n, bool)
            # calibration: i.i.d. all-frame erasure, LSD and ESR curves
            cl, ce = [], []
            for p in ERASURE:
                lv, ev = [], []
                for draw in range(3):
                    rng = np.random.default_rng([20261205, 7, draw, sum(map(ord, name)), p])
                    g = allgood.copy(); g[rng.random(n) < p / 100] = False
                    lsd, esr = metrics(d.decode(fr0, g), truth, allgood)
                    lv.append(lsd); ev.append(esr)
                cl.append(float(np.mean(lv))); ce.append(float(np.mean(ev)))
            r1_groups = list(range(nG))
            for f1 in FRACS:
                for draw in range(3):
                    rng = np.random.default_rng([20261205, 8, draw, sum(map(ord, name)), int(f1 * 1000)])
                    committed = {gg for gg in r1_groups if rng.random() < f1}
                    f2 = fr0.copy()
                    good = allgood.copy()
                    # roles 2,3: always concealed
                    good[(role == 2) | (role == 3)] = False
                    for gg in r1_groups:
                        sel1 = (role == 1) & (grp == gg)
                        if gg in committed:
                            # TCX words of this role-1 group: j0..j8 exact, j9/j10 random
                            tsel = sel1 & tcx
                            cols = KEY[9:]
                            f2[np.ix_(tsel, cols)] ^= rng.integers(1, 256, (int(tsel.sum()), len(cols))).astype(np.uint8)
                            # non-TCX words of the committed role: CONCEALED (no solver)
                            good[sel1 & ~tcx] = False
                        else:
                            good[sel1] = False       # abstain -> conceal the whole role-1 group
                    pcm = d.decode(f2, good)[:n * L]
                    lsd, esr = metrics(pcm, truth, allgood)
                    rows.append(dict(source=name, f1=f1, draw=draw, lsd=lsd, esr=esr,
                                     eq_lsd=eq(lsd, cl), eq_esr=eq(esr, ce)))
            print(name, 'done', flush=True)
    Path(a.out).write_text(json.dumps(dict(rows=rows, elig=ELIG, recall=RECALL, op=OP), indent=1))
    import collections
    al = collections.defaultdict(list); ae = collections.defaultdict(list)
    for r in rows:
        if np.isfinite(r['eq_lsd']):
            al[r['f1']].append(r['eq_lsd'])
        ae[r['f1']].append(r['eq_esr'] if np.isfinite(r['eq_esr']) else np.nan)
    print('\nRole-1-only TCX20 committer, non-TCX of committed role concealed; e2e equivalent erasure %%, mean of 5 sources x 3 draws:')
    print('  f1 (role-1 groups committed):  ' + '  '.join(f'{f:.2f}' for f in FRACS))
    print('  eq-erasure %% (LSD 50-8kHz)  :  ' + '  '.join(f'{np.nanmean(al[f]):5.1f}' for f in FRACS))
    print('  eq-erasure %% (ESR)          :  ' + '  '.join(f'{np.nanmean(ae[f]):5.1f}' for f in FRACS))
    print(f"\n  broadcast operating point f1 = eligibility x recall = {OP['6140']:.2f} (6140 kHz) .. {OP['3205']:.2f} (3205 kHz)")
    lo = np.nanmean(al[round(OP['6140'], 3)]); hi = np.nanmean(al[round(OP['3205'], 3)])
    print(f"  => DEPLOYABLE e2e LSD eq-erasure ~ {hi:.1f}%% (3205) .. {lo:.1f}%% (6140)   [conceal-all baseline f1=0: {np.nanmean(al[0.0]):.1f}%%]")
    print('wrote', a.out)


if __name__ == '__main__':
    main()
