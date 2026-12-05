"""Free-truth pricing of the erasure-aware (EA) TCX20 decode, driven entirely through tcx_ea.

    python pricetcx.py [--streams DIR] [--out FILE] [--draws 3]

Every TCX20 word (mode 0xFC..0xFF) in a hidden role is posed as hidden: role = frame index % 4, roles 1-3
are the hidden roles (role 0's keys come from the text tail), so one TCX20 word in four stays exact and
anchors the PLC, exactly the receiver's real state. Its exact bytes are known, so the stock decode of the
whole stream is the truth, and "bytes k..10 unknown" is simulated three ways and scored against that truth.

  conceal          every TCX20 word erased (PLC)                         -- the receiver's floor
  randomfill_k     masked bytes j>k set to a uniform nonzero XOR, decoded normally (k=4..9) -- A1's prefix curve
  ea_k_p{0,1}      erasure-aware: bytes k..10 unknown, lines whose magnitude depends on them zeroed; signs of
                   surviving lines zeroed where unknown (p0) or kept at random (p1); pre-spectrum-field frames
                   concealed (k=5..10)
Metrics vs the truth decode: ESR (dB), segmental SNR, LSD 50-8000 Hz and 8-16 kHz. An i.i.d. TCX20-word erasure
sweep (ERASURE %, DRAWS seeds) calibrates an equivalent-erasure scale per source, so each strategy's cost is read
off the same curve the receiver's concealment lives on. HQ and ACELP words are left exact throughout, so the
figure isolates the TCX20 hidden-word policy.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ea import EADecoder, ea_byte  # noqa: E402

ROOT = HERE.parents[3]
RATE, L = 32000, 640
KEY = 1 + 3 * np.arange(11)
ERASURE = (0, 2, 5, 10, 25, 50, 75)
MUSIC = ('nov27-programme', 'wangjaesan-02-seashore', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin')


def metrics(x, ref):
    n = min(len(x), len(ref)) // L * L
    x, ref = x[:n].astype(np.float32), ref[:n].astype(np.float32)
    e = x - ref
    X, R, E = x.reshape(-1, L), ref.reshape(-1, L), e.reshape(-1, L)
    fr, fe, fx = (R ** 2).sum(1), (E ** 2).sum(1), (X ** 2).sum(1)
    active = fr > L * (32768 * 10 ** (-60 / 20)) ** 2
    out = dict(esr_db=float(10 * np.log10((e ** 2).sum() + 1e-3) - 10 * np.log10((ref ** 2).sum() + 1e-3)))
    seg = np.clip(10 * np.log10((fr + 1e-3) / (fe + 1e-3)), -10, 35)
    out['segsnr'] = float(seg[active].mean()) if active.any() else 0.0
    w = np.hanning(L).astype(np.float32)
    S = 20 * np.log10(np.abs(np.fft.rfft(X * w, axis=1)) + 1) - 20 * np.log10(np.abs(np.fft.rfft(R * w, axis=1)) + 1)
    fq = np.fft.rfftfreq(L, 1 / RATE)
    lo, hi = (fq >= 50) & (fq < 8000), (fq >= 8000) & (fq < 16000)
    out['lsd_lo'] = float(np.sqrt((S[active][:, lo] ** 2).mean(1)).mean()) if active.any() else 0.0
    out['lsd_hi'] = float(np.sqrt((S[active][:, hi] ** 2).mean(1)).mean()) if active.any() else 0.0
    return out


def run_source(name, streams, draws):
    fr = np.load(Path(streams, 'eval', f'{name}.npz'))['frames']
    n = len(fr)
    role = np.arange(n) % 4
    hidden = (fr[:, 0] >= 0xFC) & (role >= 1)          # TCX20 words of hidden roles 1-3; role-0 words stay exact
    rows = []
    with EADecoder(RATE) as d:
        truth = d.decode(fr)
        allgood = np.ones(n, bool)

        def score(strategy, draw, frames, good, ea):
            rows.append(dict(source=name, strategy=strategy, draw=draw,
                             **metrics(d.decode(frames, good, ea), truth)))

        score('exact', 0, fr, allgood, None)                                    # control: must be ~0 dB
        g = allgood.copy(); g[hidden] = False
        score('conceal', 0, fr, g, None)
        for draw in range(draws):
            rng = np.random.default_rng([20261205, draw, sum(map(ord, name))])
            for k in range(4, 10):                                              # A1 prefix / random-fill curve
                f = fr.copy()
                cols = KEY[k + 1:]
                f[np.ix_(hidden, cols)] ^= rng.integers(1, 256, (int(hidden.sum()), len(cols))).astype(np.uint8)
                score(f'randomfill_{k}', draw, f, allgood, None)
            for p in ERASURE:                                                   # i.i.d. all-frame erasure scale (A1)
                g = allgood.copy()
                g[rng.random(n) < p / 100] = False
                score(f'erasure_{p}', draw, fr, g, None)
        for k in range(5, 11):                                                  # the EA decode, both sign policies
            for pol in (0, 1):
                ea = np.where(hidden, ea_byte(k, False, pol), 0)
                score(f'ea_{k}_p{pol}', 0, fr, allgood, ea)
    return rows


def equivalent_erasure(rows):
    by_src = {}
    for r in rows:
        by_src.setdefault(r['source'], []).append(r)
    checks = {}
    for src, rs in by_src.items():
        cal = {}
        for r in rs:
            if r['strategy'].startswith('erasure_'):
                cal.setdefault(int(r['strategy'].split('_')[1]), []).append(r)
        ps = sorted(cal)
        for metric in ('esr_db', 'lsd_lo', 'lsd_hi', 'segsnr'):
            worse_is_higher = metric != 'segsnr'
            curve = np.array([np.mean([c[metric] for c in cal[p]]) for p in ps])
            y = curve if worse_is_higher else -curve
            checks[f'{src}:{metric}'] = bool(np.all(np.diff(y) > 0))
            yy = np.maximum.accumulate(y)
            for r in rs:
                v = r[metric] if worse_is_higher else -r[metric]
                r[f'eq_{metric}'] = float(np.interp(v, yy, ps)) if v <= yy[-1] else float('inf')
    return checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--streams', default=str(ROOT / 'work/phase1/streams'))
    ap.add_argument('--out', default=str(HERE / 'pricetcx.json'))
    ap.add_argument('--draws', type=int, default=3)
    a = ap.parse_args()
    rows = []
    for name in MUSIC:
        rows += run_source(name, a.streams, a.draws)
        print(name, 'done', flush=True)
    checks = equivalent_erasure(rows)
    Path(a.out).write_text(json.dumps(dict(rows=rows, calibration_monotone=checks), indent=1))
    # summary table on the low-band LSD equivalent-erasure scale
    agg = {}
    for r in rows:
        agg.setdefault(r['strategy'], []).append(r.get('eq_lsd_lo', float('nan')))
    print('\nstrategy        eq-erasure %% (mean over sources, LSD 50-8000 Hz)')
    for s in ['exact', 'conceal'] + [f'randomfill_{k}' for k in range(4, 10)] \
            + [f'ea_{k}_p{p}' for k in range(5, 11) for p in (0, 1)]:
        if s in agg:
            print(f'  {s:14s} {np.nanmean(agg[s]):6.1f}')
    print('calibration monotone:', all(checks.values()))


if __name__ == '__main__':
    main()
