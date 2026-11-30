"""A1 steady-state operational design: every group in the receiver's real knowledge state.

    python steady.py STREAMS_DIR OUT_DIR [--workers 3]

Knowledge state of every group (IQ-only receiver with the text tail): role 0 exact, role 1 bytes j=0..4 exact,
role 3 j=10 clear; the 27 hidden bytes (role 1 j=5..10, role 2 j=0..10, role 3 j=0..9) are handled by a strategy.
A wrong mask value is one uniform random nonzero XOR per (group, role, j), shared by the role's 15 frames, exactly
as a wrong mask byte would act. Whole streams are decoded from reset with the stock decoder (EVS_dec -q 32) and
compared with the clean decode of the same stream (stored by prepare_streams.py with the same command).

Strategies
  conceal          roles 1, 2, 3 erased                                  (receiver without substitutes)
  r1_donor         role 1 hidden bytes copied from the preceding role-0 frame; roles 2, 3 erased
  r1_random        role 1 hidden bytes random; roles 2, 3 erased
  r1_exact         role 1 exact; roles 2, 3 erased                       (oracle: value of role-1 late bytes)
  r12_exact        roles 1, 2 exact; role 3 erased                       (oracle)
  early_late_rand  role 1 j>=5 random; roles 2, 3 j<=4 exact, j>=5 random (oracle early bytes)
  early_late_donor role 1 j>=5 donor; roles 2, 3 j<=4 exact, j>=5 donor from the preceding frame
  all_random       every hidden byte random                               (pure guessing)
  prefix_k         hidden bytes with j<=k exact, j>k random, k=4..9      (oracle prefix curve)
  erasure_p        i.i.d. random frame erasures at p = 0, 2, 5, 10, 25, 50, 75 % (calibration scale), 3 seeds
Metrics: ESR, segmental SNR, LSD below/above 8 kHz, per-frame level overshoot (95th percentile and max), and for the
speech sources eSTOI (pystoi, extended) over the whole excerpt and the median over 6 s windows. Each strategy's
metric is also expressed as the equivalent i.i.d. erasure rate by interpolating that source's calibration curve.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from evs_candidates import write_g192  # noqa: E402

EVS_DEC = ROOT / 'work/evs_gcc_independent/EVS_dec'
RATE = 32000
L = RATE // 50
KEYED = np.arange(0, 32, 3)
SPEECH = ('librivox',)
HIDDEN = [(1, j) for j in range(5, 11)] + [(2, j) for j in range(11)] + [(3, j) for j in range(10)]
ERASURE = (0, 2, 5, 10, 25, 50, 75)


def strategy_frames(frames, name, rng):
    f = frames.copy()
    n = len(f) // 60 * 60
    good = np.ones(len(f), bool)
    idx = np.arange(n)
    role = idx % 4
    grp = idx // 60

    def xor_random(sel_hidden):
        vals = rng.integers(1, 256, (n // 60, 4, 11))
        for r, j in sel_hidden:
            rows = idx[role == r]
            f[rows, 1 + KEYED[j]] ^= vals[grp[rows], r, j].astype(np.uint8)

    def donor(sel_hidden):
        for r, j in sel_hidden:
            rows = idx[role == r]
            f[rows, 1 + KEYED[j]] = frames[rows - 1, 1 + KEYED[j]]  # preceding frame (role r-1)

    def erase(roles):
        for r in roles:
            good[idx[role == r]] = False
    if name == 'conceal':
        erase((1, 2, 3))
    elif name == 'r1_donor':
        donor([h for h in HIDDEN if h[0] == 1]); erase((2, 3))
    elif name == 'r1_random':
        xor_random([h for h in HIDDEN if h[0] == 1]); erase((2, 3))
    elif name == 'r1_exact':
        erase((2, 3))
    elif name == 'r12_exact':
        erase((3,))
    elif name == 'early_late_rand':
        xor_random([h for h in HIDDEN if h[1] >= 5])
    elif name == 'early_late_donor':
        donor([h for h in HIDDEN if h[1] >= 5])
    elif name == 'all_random':
        xor_random(HIDDEN)
    elif name.startswith('prefix_'):
        k = int(name.split('_')[1])
        xor_random([h for h in HIDDEN if h[1] > k])
    elif name.startswith('erasure_'):
        p = int(name.split('_')[1]) / 100
        good[:n] = rng.random(n) >= p
    else:
        raise ValueError(name)
    return f, good


def decode(frames, good, tmp):
    g192, raw = Path(tmp) / 'x.192', Path(tmp) / 'x.raw'
    write_g192(g192, frames, good)
    subprocess.run([str(EVS_DEC), '-q', '32', str(g192), str(raw)], check=True, capture_output=True)
    return np.fromfile(raw, '<i2').astype(np.float32)


def metrics(x, ref, speech):
    n = min(len(x), len(ref)) // L * L
    x, ref = x[:n], ref[:n]
    e = x - ref
    out = dict(esr_db=float(10 * np.log10(((e ** 2).sum() + 1e-3) / ((ref ** 2).sum() + 1e-3))))
    X, R, E = x.reshape(-1, L), ref.reshape(-1, L), e.reshape(-1, L)
    fr, fe, fx = (R ** 2).sum(1), (E ** 2).sum(1), (X ** 2).sum(1)
    active = fr > L * (32768 * 10 ** (-60 / 20)) ** 2
    seg = np.clip(10 * np.log10((fr + 1e-3) / (fe + 1e-3)), -10, 35)
    out['segsnr'] = float(seg[active].mean())
    lvl = 10 * np.log10((fx + 1) / (fr + 1))
    out['over_p95'] = float(np.percentile(lvl, 95))
    out['over_max'] = float(lvl.max())
    w = np.hanning(L).astype(np.float32)
    S = 20 * np.log10(np.abs(np.fft.rfft(X * w, axis=1)) + 1) - 20 * np.log10(np.abs(np.fft.rfft(R * w, axis=1)) + 1)
    fq = np.fft.rfftfreq(L, 1 / RATE)
    lo, hi = (fq >= 50) & (fq < 8000), (fq >= 8000) & (fq < 16000)
    out['lsd_lo'] = float(np.sqrt((S[active][:, lo] ** 2).mean(1)).mean())
    out['lsd_hi'] = float(np.sqrt((S[active][:, hi] ** 2).mean(1)).mean())
    if speech:
        from pystoi import stoi
        out['estoi'] = float(stoi(ref, x, RATE, extended=True))
        win = 6 * RATE
        vals = [stoi(ref[s:s + win], x[s:s + win], RATE, extended=True) for s in range(0, len(ref) - win + 1, win)]
        out['estoi_6s_median'] = float(np.median(vals)) if vals else None
    return out


def run_source(path, workers_unused=None):
    z = np.load(path)
    frames, clean = z['frames'], z['clean_pcm'].astype(np.float32)
    name = Path(path).stem
    speech = name.startswith(SPEECH)
    plan = [(s, d) for s in ('conceal', 'r1_donor', 'r1_exact', 'r12_exact', 'early_late_donor') for d in (0,)]
    plan += [(s, d) for s in ('r1_random', 'early_late_rand', 'all_random') + tuple(f'prefix_{k}' for k in range(4, 10))
             for d in (0, 1)]
    plan += [(f'erasure_{p}', d) for p in ERASURE for d in (0, 1, 2)]
    rows = []
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
        for s, d in plan:
            rng = np.random.default_rng([20261130, d, sum(map(ord, name)), sum(map(ord, s))])
            f, g = strategy_frames(frames, s, rng)
            m = metrics(decode(f, g, tmp), clean, speech)
            rows.append(dict(source=name, strategy=s, draw=d, **m))
    return rows


def equivalent_erasure(rows):
    """Add eq_erasure_<metric> per row by interpolating the source's mean calibration curve (monotone part)."""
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
        for metric, worse_is_higher in (('esr_db', True), ('lsd_lo', True), ('lsd_hi', True), ('segsnr', False),
                                        ('estoi', False)):
            if metric not in rs[0]:
                continue
            curve = np.array([np.mean([c[metric] for c in cal[p]]) for p in ps])
            y = curve if worse_is_higher else -curve
            monotone = bool(np.all(np.diff(y) > 0))
            checks[f'{src}:{metric}'] = monotone
            yy = np.maximum.accumulate(y)
            for r in rs:
                v = r[metric] if worse_is_higher else -r[metric]
                r[f'eq_erasure_{metric}'] = float(np.interp(v, yy, ps)) if v <= yy[-1] else float('inf')
    return checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('streams')
    ap.add_argument('out')
    ap.add_argument('--workers', type=int, default=3)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    paths = sorted(Path(a.streams, 'eval').glob('*.npz'))
    with ProcessPoolExecutor(a.workers) as ex:
        rows = [r for rs in ex.map(run_source, paths) for r in rs]
    checks = equivalent_erasure(rows)
    (out / 'steady.json').write_text(json.dumps(dict(rows=rows, calibration_monotone=checks), indent=1))
    print(json.dumps(dict(calibration_monotone_all=all(checks.values()), failures=[k for k, v in checks.items() if not v])))


if __name__ == '__main__':
    main()
