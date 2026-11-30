"""A1 impulse design: audible damage from one wrong mask byte in one group, against concealment.

    python impulse.py STREAMS_DIR OUT_DIR [--jobs 3] [--sources a,b] [--stride 2]

For every target group of every eval stream (examples/nov30/common/prepare_streams.py, pool 'eval' = syn-dev):
the decoder state is the clean history up to the group (fork snapshot), one role r (cycled over groups) is modified
in the target group only, and the 120-frame window (target group + the following clean group) is decoded at 32 kHz.
The reference is the unmodified window decoded from the same state, so every comparison is sample-aligned and no
corrupted group ever precedes the measured one.

Candidates per target group (role r frames = frames r, r+4, ..., r+56 of the group):
  clean, zero-change copy (must be bit-identical)
  erase-k      erase k of the 15 role-r frames, k in 1,2,3,5,8,11,15 (fixed random subsets); erase all 60 frames
               -> per-group damage scale "equivalent erased role frames"
  byte j       XOR one uniform random nonzero value into payload byte 3j of all 15 role-r frames, 16 values, j=0..10
  bit (j, b)   XOR 1<<b into payload byte 3j of all 15 role-r frames
  prefix k     bytes j<=k exact, j>k random (k=-1..10), 4 draws
  suffix k     bytes j<k random, j>=k exact (k=1..10), 2 draws
  pair         two bytes wrong together, values reused from the single-byte draws (additivity check), 12 pairs
  clear j      XOR a random nonzero value into the CLEAR payload byte 3j+1 (scale control), j=0..10
  donor        masked bytes of each role-r frame copied from the preceding frame (all j; and j>=5 only)
Metrics vs the clean window (per candidate): error-to-signal ratio (dB), segmental SNR, low-band (<8 kHz) and
high-band (8-16 kHz) log-spectral distance, per-frame level overshoot (max and 95th percentile, dB), peak ratio,
and decoder flags (bfi_out, ber_detect) on the modified frames. PCM is not stored.
"""
import argparse
import json
import sys
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from evs_candidates import CandidateDecoder  # noqa: E402
from build_mask_benchmark import mode_family  # noqa: E402

RATE = 32000
L = RATE // 50
KEYED = np.arange(0, 32, 3)
ERASE_K = (1, 2, 3, 5, 8, 11, 15)


def candidates(win, r, rng):
    """win: (120, 33) clean frames (target group = first 60). Returns list of (descriptor, frames, good)."""
    roles = np.arange(r, 60, 4)
    good = np.ones(120, bool)
    out = [(dict(kind='clean'), win, good), (dict(kind='zero_change'), win.copy(), good.copy())]
    for k in ERASE_K:
        g = good.copy()
        g[rng.choice(roles, k, replace=False)] = False
        out.append((dict(kind='erase', k=k), win, g))
    g = good.copy()
    g[:60] = False
    out.append((dict(kind='erase_group'), win, g))

    def wrong(values):  # values: dict j -> xor value
        f = win.copy()
        for j, v in values.items():
            f[roles, 1 + KEYED[j]] ^= np.uint8(v)
        return f
    single = {}
    for j in range(11):
        vals = rng.choice(np.arange(1, 256), 16, replace=False)
        single[j] = vals
        for v in vals:
            out.append((dict(kind='byte', j=j, v=int(v)), wrong({j: v}), good))
    for j in range(11):
        for b in range(8):
            out.append((dict(kind='bit', j=j, b=b), wrong({j: 1 << b}), good))
    for k in range(-1, 11):
        for d in range(4):
            vals = {j: int(rng.integers(1, 256)) for j in range(k + 1, 11)}
            out.append((dict(kind='prefix', k=k, draw=d), wrong(vals), good))
    for k in range(1, 11):
        for d in range(2):
            vals = {j: int(rng.integers(1, 256)) for j in range(0, k)}
            out.append((dict(kind='suffix', k=k, draw=d), wrong(vals), good))
    pairs = set()
    while len(pairs) < 12:
        a, b = sorted(rng.choice(11, 2, replace=False))
        pairs.add((int(a), int(b)))
    for a, b in sorted(pairs):
        out.append((dict(kind='pair', j1=a, j2=b), wrong({a: single[a][0], b: single[b][0]}), good))
    for j in range(11):
        f = win.copy()
        f[roles, 1 + KEYED[j] + 1] ^= np.uint8(rng.integers(1, 256))
        out.append((dict(kind='clear', j=j), f, good))
    for name, js in (('donor_all', range(11)), ('donor_late', range(5, 11))):
        f = win.copy()
        for j in js:
            f[roles, 1 + KEYED[j]] = win[roles - 1 if r else roles + 1, 1 + KEYED[j]]  # neighbouring frame
        out.append((dict(kind=name), f, good))
    return out


def frame_metrics(x, ref, floor_db=-60.0):
    """x, ref: (K, N, L) float32 PCM. Returns dict of (K,) arrays."""
    e = x - ref[None]
    pe = (e ** 2).sum(axis=(1, 2))
    pr = (ref ** 2).sum()
    esr = 10 * np.log10((pe + 1e-3) / (pr + 1e-3))
    fe = (e ** 2).sum(axis=2)  # (K, N)
    fr = (ref ** 2).sum(axis=1)  # (N,)
    fx = (x ** 2).sum(axis=2)
    active = fr > (L * (32768 * 10 ** (floor_db / 20)) ** 2)
    seg = 10 * np.log10((fr[None] + 1e-3) / (fe + 1e-3))
    seg = np.clip(seg, -10, 35)
    segsnr = seg[:, active].mean(axis=1) if active.any() else np.full(len(x), 35.0)
    lvl = 10 * np.log10((fx + 1.0) / (fr[None] + 1.0))
    over_max = lvl.max(axis=1)
    over_p95 = np.percentile(lvl, 95, axis=1)
    peak = np.abs(x).max(axis=(1, 2)) / max(1.0, float(np.abs(ref).max()))
    win = np.hanning(L).astype(np.float32)
    X = np.abs(np.fft.rfft(x * win, axis=2)) + 1.0
    R = np.abs(np.fft.rfft(ref * win, axis=1)) + 1.0
    freqs = np.fft.rfftfreq(L, 1 / RATE)
    lo, hi = (freqs >= 50) & (freqs < 8000), (freqs >= 8000) & (freqs < 16000)
    d = 20 * np.log10(X) - 20 * np.log10(R)[None]
    lsd_lo = np.sqrt((d[:, :, lo] ** 2).mean(axis=2))
    lsd_hi = np.sqrt((d[:, :, hi] ** 2).mean(axis=2))
    a = active if active.any() else np.ones_like(active)
    return dict(esr_db=esr, segsnr=segsnr, lsd_lo=lsd_lo[:, a].mean(axis=1), lsd_hi=lsd_hi[:, a].mean(axis=1),
                over_max=over_max, over_p95=over_p95, peak_ratio=peak)


def run_source(path, out, jobs, stride, seed):
    z = np.load(path)
    frames = z['frames']
    name = Path(path).stem
    groups = len(frames) // 60
    targets = list(range(2, groups - 1, stride))
    rng = np.random.default_rng([seed, zlib.crc32(name.encode())])
    rows, descs = [], None
    t0 = time.time()
    with CandidateDecoder(rate=RATE, jobs=jobs) as dec:
        fed = 0
        for g in targets:
            start = g * 60
            if start > fed:
                dec.feed(frames[fed:start])
                fed = start
            win = frames[start:start + 120]
            r = g % 4
            cand = candidates(win, r, rng)
            C = np.stack([c[1] for c in cand])
            G = np.stack([c[2] for c in cand])
            res = dec.eval(C, G)
            if (res.status != 0).any():
                raise RuntimeError(f'{name} group {g}: decoder status {res.status[res.status != 0][:5]}')
            pcm = res.pcm.astype(np.float32)
            m = frame_metrics(pcm, pcm[0])
            roles = np.arange(r, 60, 4)
            fam = [mode_family(x) for x in win[roles, 0]]
            bfi = res.diag['bfi_out'][:, roles].sum(axis=1)
            ber = res.diag['ber_detect'][:, roles].sum(axis=1)
            zero_identical = bool(np.array_equal(res.pcm[0], res.pcm[1]))
            if descs is None:
                descs = [c[0] for c in cand]
            rows.append(dict(source=name, group=g, role=r, families=fam, zero_change_identical=zero_identical,
                             metrics={k: v.astype(np.float32) for k, v in m.items()},
                             bfi=bfi.astype(np.int16), ber=ber.astype(np.int16)))
    print(f'{name}: {len(targets)} groups, {len(descs)} candidates each, {time.time() - t0:.0f} s', flush=True)
    return rows, descs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('streams')
    ap.add_argument('out')
    ap.add_argument('--jobs', type=int, default=3)
    ap.add_argument('--stride', type=int, default=1)
    ap.add_argument('--sources')
    ap.add_argument('--seed', type=int, default=20261130)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    paths = sorted(Path(a.streams, 'eval').glob('*.npz'))
    if a.sources:
        keep = set(a.sources.split(','))
        paths = [p for p in paths if p.stem in keep]
    allrows, descs = [], None
    for p in paths:
        target = out / (p.stem + '.npz')
        if target.exists():
            continue
        rows, descs = run_source(p, out, a.jobs, a.stride, a.seed)
        metric_names = list(rows[0]['metrics'])
        np.savez_compressed(target,
                            group=np.array([r['group'] for r in rows]), role=np.array([r['role'] for r in rows]),
                            families=np.array([r['families'] for r in rows]),
                            zero_change_identical=np.array([r['zero_change_identical'] for r in rows]),
                            bfi=np.stack([r['bfi'] for r in rows]), ber=np.stack([r['ber'] for r in rows]),
                            **{k: np.stack([r['metrics'][k] for r in rows]) for k in metric_names})
        (out / 'candidates.json').write_text(json.dumps(descs))


if __name__ == '__main__':
    main()
