"""Step 2 of the A3.H value study: whole-stream decodes under A1's steady-state harness.

    python3 work/a3h/a1-value/run.py [--workers 2] [--draws 10] [--cal-seeds 10]

Every condition starts from A1's receiver knowledge state (role 0 exact, role 1 j0..j4 exact, role 3 j10 clear) and
is decoded from reset by the stock decoder exactly as A1's steady.py does (EVS_dec -q 32, G.192 with erased frames),
then compared with the clean decode stored by prepare_streams.py.  A1's code is imported, not copied: strategy_frames
(baselines and erasure calibration, with A1's own seeds), decode, metrics.

Per frame of a hidden role (1, 2, 3) a condition chooses: exact bytes, donor fill (role 1 hidden bytes j5..j10 copied
from the preceding role-0 frame, A1's r1_donor), or erasure; an optional XOR on payload byte 30 (mask index j10) is
applied to exact frames of roles 1-2 only.  HQ frame = LR-MDCT decoded (probe kind 1; identical to mode byte F8..FB).

  conceal              roles 1-3 erased                                     today's receiver (A1 'conceal')
  r1_donor             role 1 donor, roles 2-3 erased                       A1 no-recovery policy (A1 'r1_donor')
  hq_exact             HQ hidden frames exact; others as r1_donor           ORACLE bytes on HQ frames
  hq_fg_wrong[d]       hq_exact, j10 free bits (after the role's TCQ block in every LR frame) wrong, gate-passing
  hq_j10_random[d]     hq_exact, whole j10 random (roles 1-2)               worst case
  hq_fg_low3[d]        hq_exact, low 3 bits of j10 random                   fallback without class computation
  all_exact            clean stream                                         upper bound and zero-change control
  hq_exact_conceal     HQ hidden frames exact; others erased                (secondary)
  hq_exact_k5          HQ frames exact only in roles with >= 5 F8 frames    (secondary: A3.H scope, frame level)
  hq_role_k5           all 15 frames exact in roles with >= 5 F8 frames     (secondary: whole-role output of A3.H)
  hq_role_k5_fg[d]     hq_role_k5 with the fine-gain free bits wrong in all 15 frames of the role
  clean_bg_fg_wrong[d] all hidden frames exact except the fine-gain free bits of HQ frames (sensitivity, run --extra)
  clean_bg_j10_random[d] all hidden frames exact except a random j10 on HQ frames of roles 1-2 (sensitivity, --extra)
  erasure_<p>[s]       A1 calibration, i.i.d. erasure p in {0,2,5,10,25,50,75} %, seeds s (0-2 = A1's own seeds)
Output: results/rows.json (A1 aggregate metrics per decode) and results/perframe.npz (per 20 ms frame: error energy,
LSD below / above 8 kHz; plus reference energy and A1's active-frame mask per source) for the block bootstrap.
"""
import argparse
import importlib.util
import json
import sys
import tempfile
import time
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
spec = importlib.util.spec_from_file_location('a1_steady', ROOT / 'examples/nov30/byte-sensitivity/steady.py')
steady = importlib.util.module_from_spec(spec)
spec.loader.exec_module(steady)

MUSIC = ['librosa-brahms', 'librosa-fishin', 'librosa-vibeace', 'nov27-programme', 'wangjaesan-02-seashore']
KEYED = steady.KEYED
B30 = 1 + KEYED[10]
L, RATE = steady.L, steady.RATE
R1_HIDDEN_BYTES = 1 + KEYED[5:11]
_CACHE = {}


def load(name):
    if name not in _CACHE:
        z = np.load(ROOT / 'work/phase1/streams/eval' / f'{name}.npz')
        p = np.load(HERE / 'plan.npz')
        plan = {k.split(':', 1)[1]: p[k] for k in p.files if k.startswith(name + ':')}
        _CACHE[name] = (z['frames'].astype(np.uint8), z['clean_pcm'].astype(np.float32), plan)
    return _CACHE[name]


def build(frames, plan, cond, draw):
    """frames, good for one of this study's conditions (A1's own strategies go through steady.strategy_frames)."""
    n = int(plan['n'])
    idx = np.arange(n)
    role, grp = idx % 4, idx // 60
    lr, elig = plan['lr'].astype(bool), plan['elig'].astype(bool)
    hq = lr & (role > 0)
    code = np.zeros(n, np.int8)                      # 0 exact, 1 donor, 2 erased
    base = 'conceal' if cond == 'hq_exact_conceal' else 'no_recovery'
    if base == 'no_recovery':
        code[role == 1] = 1
        code[role >= 2] = 2
    else:
        code[role >= 1] = 2
    if cond in ('hq_exact', 'hq_fg_wrong', 'hq_j10_random', 'hq_fg_low3', 'hq_exact_conceal'):
        code[hq] = 0
    elif cond == 'hq_exact_k5':
        code[hq & elig[grp, role]] = 0
    elif cond in ('hq_role_k5', 'hq_role_k5_fg'):
        code[(role > 0) & elig[grp, role]] = 0
    elif cond in ('all_exact', 'clean_bg_fg_wrong', 'clean_bg_j10_random'):
        code[:] = 0
    else:
        raise ValueError(cond)
    delta = np.zeros(n, np.uint8)
    src = {'hq_fg_wrong': 'fg', 'hq_j10_random': 'j10', 'hq_fg_low3': 'low3', 'hq_role_k5_fg': 'fg',
           'clean_bg_fg_wrong': 'fg', 'clean_bg_j10_random': 'j10'}.get(cond)
    if src:
        delta = plan[src][draw][grp, role].astype(np.uint8)
        delta[~np.isin(role, (1, 2)) | (code != 0)] = 0
        if cond.startswith('clean_bg_'):
            delta[~lr] = 0                           # only the HQ frames carry the wrong j10 bits
    f = frames.copy()
    good = np.ones(len(f), bool)
    rows = idx[code == 1]
    f[rows[:, None], R1_HIDDEN_BYTES[None, :]] = frames[rows - 1][:, R1_HIDDEN_BYTES]
    good[idx[code == 2]] = False
    f[:n, B30] ^= delta
    info = dict(exact_hidden=int(((code == 0) & (role > 0)).sum()), donor=int((code == 1).sum()),
                erased=int((code == 2).sum()), j10_modified=int((delta != 0).sum()))
    return f, good, info


def perframe(x, ref):
    """Per-20-ms-frame pieces of steady.metrics (same windows, bins and active-frame rule)."""
    n = min(len(x), len(ref)) // L * L
    x, ref = x[:n], ref[:n]
    e = x - ref
    X, R, E = x.reshape(-1, L), ref.reshape(-1, L), e.reshape(-1, L)
    fr, fe = (R ** 2).sum(1), (E ** 2).sum(1)
    active = fr > L * (32768 * 10 ** (-60 / 20)) ** 2
    w = np.hanning(L).astype(np.float32)
    S = 20 * np.log10(np.abs(np.fft.rfft(X * w, axis=1)) + 1) - 20 * np.log10(np.abs(np.fft.rfft(R * w, axis=1)) + 1)
    fq = np.fft.rfftfreq(L, 1 / RATE)
    lo, hi = (fq >= 50) & (fq < 8000), (fq >= 8000) & (fq < 16000)
    return dict(fe=fe.astype(np.float64), lsd_lo=np.sqrt((S[:, lo] ** 2).mean(1)), lsd_hi=np.sqrt((S[:, hi] ** 2).mean(1)),
                fr=fr.astype(np.float64), active=active)


def job(args):
    name, cond, draw = args
    frames, clean, plan = load(name)
    info = {}
    if cond in ('conceal', 'r1_donor') or cond.startswith('erasure_'):
        # A1's own strategies and seeds (steady.run_source)
        rng = np.random.default_rng([20261130, draw, sum(map(ord, name)), sum(map(ord, cond))])
        f, g = steady.strategy_frames(frames, cond, rng)
    else:
        f, g, info = build(frames, plan, cond, draw)
    (HERE / 'tmp').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HERE / 'tmp') as tmp:
        x = steady.decode(f, g, tmp)
    m = steady.metrics(x, clean, False)
    pf = perframe(x, clean)
    n = min(len(x), len(clean))
    bit_identical = bool(len(x) >= len(clean) and np.array_equal(x[:len(clean)], clean))
    row = dict(source=name, strategy=cond, draw=draw, bit_identical_to_clean=bit_identical, samples=int(n), **info, **m)
    return row, {k: pf[k].astype(np.float32) for k in ('fe', 'lsd_lo', 'lsd_hi')}, pf['fr'], pf['active']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--draws', type=int, default=10)
    ap.add_argument('--cal-seeds', type=int, default=10)
    ap.add_argument('--extra', action='store_true', help='only the clean-background sensitivity conditions')
    a = ap.parse_args()
    t0 = time.time()
    single = ['conceal', 'r1_donor', 'all_exact', 'hq_exact', 'hq_exact_conceal', 'hq_exact_k5', 'hq_role_k5']
    multi = ['hq_fg_wrong', 'hq_j10_random', 'hq_fg_low3', 'hq_role_k5_fg']
    jobs = []
    if a.extra:
        single, a.cal_seeds = [], 0
        multi = ['clean_bg_fg_wrong', 'clean_bg_j10_random']
    for name in MUSIC:
        jobs += [(name, c, 0) for c in single]
        jobs += [(name, c, d) for c in multi for d in range(a.draws)]
        jobs += [(name, f'erasure_{p}', s) for p in steady.ERASURE for s in range(a.cal_seeds)]
    rows, arrays, ref = [], {}, {}
    with ProcessPoolExecutor(a.workers) as ex:
        for i, (row, pf, fr, active) in enumerate(ex.map(job, jobs, chunksize=4)):
            rows.append(row)
            key = f"{row['source']}|{row['strategy']}|{row['draw']}"
            for k, v in pf.items():
                arrays[f'{key}|{k}'] = v
            if row['source'] not in ref:
                ref[row['source']] = (fr, active)
                arrays[f"{row['source']}|fr"] = fr
                arrays[f"{row['source']}|active"] = active
            if i % 50 == 0:
                print(f'{i}/{len(jobs)} {time.time() - t0:.0f}s {key} lsd_lo={row["lsd_lo"]:.3f}', flush=True)
    (HERE / 'results').mkdir(exist_ok=True)
    tag = '_extra' if a.extra else ''
    np.savez_compressed(HERE / f'results/perframe{tag}.npz', **arrays)
    (HERE / f'results/rows{tag}.json').write_text(json.dumps(dict(rows=rows, seconds=time.time() - t0, workers=a.workers,
                                                            draws=a.draws, cal_seeds=a.cal_seeds), indent=1))
    print(f'done {len(rows)} decodes in {time.time() - t0:.0f}s')


if __name__ == '__main__':
    main()
