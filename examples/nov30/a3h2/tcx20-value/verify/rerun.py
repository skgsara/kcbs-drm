"""Verifier rerun with NEW seeds (independent construction; imports only A1's steady.py read-only).

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-value/verify/rerun.py --part main|mech|q4syn|q4bc [--workers 2]

main  : 9 evaluation sources. Deterministic conditions rebuilt independently (tcx_exact_conceal, tcx_role_k5,
        r1_tcx_exact_conceal, conceal) and compared with the study's rows; NEW-seed fills (3 draws each):
        tcx_j10rand, tcx_j10gate (from the study's gate class bits), tcx_role_k5_j10rand, r1_tcx_j10rand;
        NEW-seed, DENSER erasure calibration p in {2,5,10,15,20,25,35,50,60,65,70,75} (seeds 100-102).
mech  : vibeace and wjs-13: the study's 5 tcx_j10gate draws split by whether the drawn j10 changes |x|
        (xchg from the study's plan): 'tcx_j10gate_noabsx' (wrong j10 only where |x| unchanged, other TCX20
        frames exact) and 'tcx_j10gate_absxonly' (wrong j10 only where |x| changes).
q4syn : 9 syn-dev eval streams, Q4 construction: E plus C_15 and C_20 (2 new seeds) for a denser EQ-T curve.
q4bc  : DEV broadcast streams (from the study's derived cache/bcast_*.npz; no capture file is opened):
        E, J10r with a NEW seed (3 draws), extra calibration C_q (new seeds), and the study's C_25 seed 0
        rebuilt bit-for-bit as a reproduction check.
Writes verify/results/rerun_<part>.json (A1 aggregate metrics per decode).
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

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

V = Path(__file__).resolve().parent
S = V.parent
ROOT = S.parents[2]
TMP = V / 'tmp'
spec = importlib.util.spec_from_file_location('a1_steady_v', ROOT / 'examples/nov30/byte-sensitivity/steady.py')
steady = importlib.util.module_from_spec(spec)
spec.loader.exec_module(steady)

EV = {'librosa-brahms': 'eval', 'librosa-fishin': 'eval', 'librosa-vibeace': 'eval', 'nov27-programme': 'eval',
      'wangjaesan-02-seashore': 'eval', 'wjs-04-merry-laughter': 'prior', 'wjs-07-wellside': 'prior',
      'wjs-10-return-voyage': 'prior', 'wjs-13-cuckoos': 'prior'}
BC = ['nov25-0448+0457-3205-hik', 'nov25-1246-6140-merged']
B27, B30 = 28, 31
NEWSEED = 4242
CAL_P = [2, 5, 10, 15, 20, 25, 35, 50, 60, 65, 70, 75]
_C = {}


def rng_new(*parts):
    return np.random.default_rng([NEWSEED] + [p if isinstance(p, int) else zlib.crc32(str(p).encode()) for p in parts])


def load(sid):
    if sid not in _C:
        if sid in BC:
            z = np.load(S / 'cache' / f'bcast_{sid}.npz')
            P = {k: z[k] for k in ('frames', 'n', 'j10gate', 'xchg_j10gate')}
            _C[sid] = (P['frames'], None, P)
        else:
            z = np.load(ROOT / 'work/phase1/streams' / EV[sid] / f'{sid}.npz')
            pz = np.load(S / 'cache' / f'plan_{sid}.npz')
            P = {k: pz[k] for k in ('cls_j10', 'has_j10', 'j10gate', 'xchg_j10gate', 'tcx_elig', 'tcx')}
            _C[sid] = (z['frames'].astype(np.uint8), z['clean_pcm'].astype(np.float32), P)
    return _C[sid]


def k5(tcx, G):
    t = tcx[:G * 60].reshape(G, 15, 4)
    te = np.zeros((G, 4), bool)
    for r in (1, 2, 3):
        te[:, r] = (t[:, :, r] & t[:, :, r - 1]).sum(1) >= 5
    return te


def build(sid, cond, d):
    frames, clean, P = load(sid)
    f = frames.copy()
    n = len(f) // 60 * 60
    G = n // 60
    idx = np.arange(n)
    role, grp = idx % 4, idx // 60
    tcx = (f[:n, 0] & 0xFC) == 0xFC          # blind: clear mode byte
    good = np.ones(len(f), bool)
    info = {}
    if sid in BC:      # Q4 construction
        t0 = tcx & (role == 0)
        good[idx[role > 0]] = False
        if cond.startswith('C_'):
            q = int(cond.split('_')[1])
            if cond.endswith('_study'):
                rng = np.random.default_rng([20261201, zlib.crc32(sid.encode()), zlib.crc32(b'C'), q, d])
            else:
                rng = rng_new(sid, 'C', q, d)
            sel = idx[t0]
            k = int(round(len(sel) * q / 100))
            good[rng.choice(sel, k, replace=False)] = False
        elif cond == 'J10r':
            rng = rng_new(sid, 'J10r', d)
            v = rng.integers(1, 256, G).astype(np.uint8)
            f[idx[t0], B30] ^= v[grp[t0]]
        elif cond == 'J10g_study':
            f[idx[t0], B30] ^= P['j10gate'][d][grp[t0], 0]
        return f, good, info, None
    te = k5(tcx, G)
    info['k5_equals_study'] = bool(np.array_equal(te, P['tcx_elig'])) and bool(np.array_equal(tcx, P['tcx'][:n]))
    hid = role > 0
    if cond.startswith('qsyn_'):          # Q4 construction on syn-dev
        t0 = tcx & (role == 0)
        good[idx[hid]] = False
        if cond.startswith('qsyn_C_'):
            q = int(cond.split('_')[2])
            rng = rng_new(sid, 'Csyn', q, d)
            sel = idx[t0]
            good[rng.choice(sel, int(round(len(sel) * q / 100)), replace=False)] = False
        return f, good, info, None
    if cond == 'conceal':
        good[idx[hid]] = False
        return f, good, info, clean
    if cond.startswith('erasure_'):
        p = int(cond.split('_')[1]) / 100
        rng = np.random.default_rng([20261130, 100 + d, sum(map(ord, sid)), sum(map(ord, cond))])
        good[:n] = rng.random(n) >= p
        return f, good, info, clean
    tcxh = tcx & hid
    elig = te[grp, role]
    base = {'tcx_exact_conceal': tcxh, 'tcx_j10rand': tcxh, 'tcx_j10gate': tcxh, 'tcx_role_k5': hid & elig,
            'tcx_role_k5_j10rand': hid & elig, 'r1_tcx_exact_conceal': tcx & (role == 1),
            'r1_tcx_j10rand': tcx & (role == 1), 'tcx_j10gate_noabsx': tcxh, 'tcx_j10gate_absxonly': tcxh}[cond]
    good[idx[hid & ~base]] = False
    if cond.endswith('j10rand'):
        rng = rng_new(sid, cond, d)
        v = rng.integers(1, 256, (G, 4)).astype(np.uint8)
        w = base & (role >= 1) & (role <= 2)
        f[idx[w], B30] ^= v[grp[w], role[w]]
        info['j10_modified'] = int(w.sum())
    elif cond == 'tcx_j10gate':
        rng = rng_new(sid, cond, d)
        cls = np.unpackbits(P['cls_j10'], axis=-1).astype(bool)
        v = np.zeros((G, 4), np.uint8)
        for g, r in zip(*np.nonzero(P['has_j10'])):
            if r in (1, 2):
                c = np.flatnonzero(cls[g, r, 1:]) + 1
                v[g, r] = c[rng.integers(len(c))]
        w = base & (role >= 1) & (role <= 2)
        f[idx[w], B30] ^= v[grp[w], role[w]]
        info['j10_modified'] = int(w.sum())
    elif cond.startswith('tcx_j10gate_'):   # study's draws d, split by |x| change
        xc = P['xchg_j10gate'][d][:n]
        w = base & (role >= 1) & (role <= 2) & (~xc if cond.endswith('noabsx') else xc)
        f[idx[w], B30] ^= P['j10gate'][d][grp[w], role[w]]
        info['j10_modified'] = int(w.sum())
        info['j10_modified_nonzero'] = int((P['j10gate'][d][grp[w], role[w]] != 0).sum())
    return f, good, info, clean


def job(a):
    part, sid, cond, d = a
    f, g, info, ref = build(sid, cond, d)
    TMP.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TMP) as tmp:
        x = steady.decode(f, g, tmp)
    epath = TMP / f'E_{sid}.npy'
    if part in ('q4syn', 'q4bc'):
        if cond in ('E', 'qsyn_E'):
            np.save(epath, x)
            ref = x
        else:
            ref = np.load(epath)
    m = steady.metrics(x, ref, False)
    bi = bool(len(x) >= len(ref) and np.array_equal(x[:len(ref)], ref))
    return dict(part=part, source=sid, strategy=cond, draw=d, bit_identical_to_ref=bi, **info, **m)


def jobs(part):
    J = []
    if part == 'main':
        for s in EV:
            J += [('main', s, c, 0) for c in ('conceal', 'tcx_exact_conceal', 'tcx_role_k5', 'r1_tcx_exact_conceal')]
            J += [('main', s, c, d) for c in ('tcx_j10rand', 'tcx_j10gate', 'tcx_role_k5_j10rand', 'r1_tcx_j10rand')
                  for d in range(3)]
            J += [('main', s, f'erasure_{p}', d) for p in CAL_P for d in range(3)]
    elif part == 'mech':
        for s in ('librosa-vibeace', 'wjs-13-cuckoos'):
            J += [('mech', s, c, d) for c in ('tcx_j10gate_noabsx', 'tcx_j10gate_absxonly') for d in range(5)]
    elif part == 'q4syn':
        for s in EV:
            J += [('q4syn', s, f'qsyn_C_{q}', d) for q in (15, 20) for d in range(2)]
    elif part == 'q4bc':
        J += [('q4bc', BC[0], 'J10r', d) for d in range(3)] + [('q4bc', BC[0], 'J10g_study', 0)]
        J += [('q4bc', BC[0], f'C_{q}', d) for q in (10, 15, 20, 25) for d in range(2)] + [('q4bc', BC[0], 'C_25_study', 0)]
        J += [('q4bc', BC[1], 'J10r', d) for d in range(3)] + [('q4bc', BC[1], 'J10g_study', 0)]
        J += [('q4bc', BC[1], f'C_{q}', d) for q in (2, 5, 7, 10) for d in range(2)] + [('q4bc', BC[1], 'C_5_study', 0)]
    return J


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--part', required=True, choices=['main', 'mech', 'q4syn', 'q4bc'])
    ap.add_argument('--workers', type=int, default=2)
    a = ap.parse_args()
    t0 = time.time()
    rows = []
    if a.part in ('q4syn', 'q4bc'):
        sids = list(EV) if a.part == 'q4syn' else BC
        ecnd = 'qsyn_E' if a.part == 'q4syn' else 'E'
        with ProcessPoolExecutor(a.workers) as ex:
            rows += list(ex.map(job, [(a.part, s, ecnd, 0) for s in sids]))
    J = jobs(a.part)
    with ProcessPoolExecutor(a.workers) as ex:
        for i, r in enumerate(ex.map(job, J, chunksize=1)):
            rows.append(r)
            if i % 40 == 0:
                print(a.part, i, len(J), round(time.time() - t0), r['source'], r['strategy'], r['draw'],
                      round(r['lsd_lo'], 3), flush=True)
    for p in TMP.glob('E_*.npy'):
        p.unlink()
    (V / 'results' / f'rerun_{a.part}.json').write_text(json.dumps(dict(rows=rows, seconds=round(time.time() - t0, 1),
                                                                         newseed=NEWSEED), indent=1))
    print(a.part, len(rows), 'decodes', round(time.time() - t0), 's', flush=True)


if __name__ == '__main__':
    main()
