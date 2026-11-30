"""Step 2: whole-stream decodes under A1's steady-state harness (main conditions) and the Q4 role-0 arms.

    python3 work/a3h2/tcx20-value/scripts/run.py --split tuning|eval|bcast --part main|q4|all [--workers 2]

Main (syn-dev): every group in A1's receiver state; hidden-role frames exact, filled (XOR from plan) or erased;
decoded from reset by stock EVS_dec -q 32 through A1's steady.decode; metrics against the clean decode.
A1's own 'conceal' and 'erasure_p' rows use A1's strategy_frames and seeds (reproduces A1's steady.json rows).
Q4: role 0 is the target; roles 1-3 erased in every arm; metrics against the arm E decode (role 0 exact).
Outputs: results/rows_<part>_<split>.json (A1 aggregate metrics per decode) and cache/pf_<part>_<stream>.npz
(per 20 ms window: error energy, LSD below/above 8 kHz; reference energy and active mask) for the bootstrap.
"""
import argparse
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor

from common import CACHE, RESULTS, TMP, D, TUNING, EVAL, B27, B30, steady, load_stream, perframe, rng_for, jdump
import numpy as np

BCAST = ['nov25-0448+0457-3205-hik', 'nov25-1246-6140-merged']
SINGLE = ['conceal', 'all_exact', 'tcx_exact_conceal', 'tcx_k5_conceal', 'r1_tcx_exact_conceal', 'r1_tcx_k5_conceal',
          'hq_exact_conceal', 'tcx_hq_exact_conceal', 'tcx_role_k5', 'r1_tcx_role_k5', 'tcxhq_role_k5']
MULTI = ['tcx_j10gate', 'tcx_j10rand', 'tcx_j9j10gate', 'tcx_j9j10rand', 'r1_tcx_j10gate', 'r1_tcx_j9j10gate',
         'tcx_role_k5_j10gate', 'tcx_role_k5_j10rand', 'tcx_role_k5_j9j10gate', 'r1_tcx_role_k5_j10gate',
         'r1_tcx_role_k5_j9j10gate', 'clean_tcx_j10gate']
Q4_MULTI = {'J10g': D, 'J10r': D, 'J9g': D, 'J9r': D, 'J10g_all': 3}
Q4_Q = [2, 5, 10, 25, 50]
_C = {}


def stream(sid):
    if sid not in _C:
        if sid in BCAST:
            z = np.load(CACHE / f'bcast_{sid}.npz')
            plan = {k: z[k] for k in z.files}
            frames, clean = plan['frames'], None
        else:
            frames, clean = load_stream(sid)
            z = np.load(CACHE / f'plan_{sid}.npz')
            plan = {k: z[k] for k in z.files}
        _C[sid] = (frames, clean, plan)
    return _C[sid]


def build_main(frames, plan, cond, d):
    n = int(plan['n'])
    idx = np.arange(n)
    role, grp = idx % 4, idx // 60
    tcx, hq = plan['tcx'], plan['hq']
    hid = role > 0
    te = plan['tcx_elig'][grp, role]
    he = plan['hq_elig'][grp, role]
    tcx_h, hq_h = tcx & hid, hq & hid
    base, fill = cond, None
    for suf in ('_j9j10gate', '_j9j10rand', '_j10gate', '_j10rand'):
        if cond.endswith(suf):
            base, fill = cond[:-len(suf)], suf[1:]
    sets = {'all_exact': hid, 'tcx': tcx_h, 'tcx_exact_conceal': tcx_h, 'tcx_k5_conceal': tcx_h & te,
            'r1_tcx': tcx & (role == 1), 'r1_tcx_exact_conceal': tcx & (role == 1),
            'r1_tcx_k5_conceal': tcx & (role == 1) & te, 'hq_exact_conceal': hq_h, 'tcx_hq_exact_conceal': tcx_h | hq_h,
            'tcx_role_k5': hid & te, 'r1_tcx_role_k5': (role == 1) & te, 'tcxhq_role_k5': hid & (te | he),
            'clean_tcx': hid}
    exact = sets[base]
    f = frames.copy()
    good = np.ones(len(f), bool)
    good[idx[hid & ~exact]] = False
    d9 = np.zeros(n, np.uint8)
    d10 = np.zeros(n, np.uint8)
    if fill:
        a9 = {'j10gate': None, 'j10rand': None, 'j9j10gate': 'jj9', 'j9j10rand': 'j9rand'}[fill]
        a10 = {'j10gate': 'j10gate', 'j10rand': 'j10rand', 'j9j10gate': 'jj10', 'j9j10rand': 'j10rand'}[fill]
        where = exact & hid
        if base == 'clean_tcx':
            where = tcx_h                        # wrong j10 bits on TCX20 frames only (sensitivity)
        if a9:
            d9 = np.where(where, plan[a9][d][grp, role], 0).astype(np.uint8)
        d10 = np.where(where, plan[a10][d][grp, role], 0).astype(np.uint8)
        d10[role == 3] = 0                       # role 3 j10 is clear on air
        d9[role == 0] = 0
        d10[role == 0] = 0
    f[:n, B27] ^= d9
    f[:n, B30] ^= d10
    info = dict(exact_hidden=int((exact & hid).sum()), erased=int((~good).sum()), exact_hidden_tcx=int((exact & tcx_h).sum()),
                j9_modified=int((d9 != 0).sum()), j10_modified=int((d10 != 0).sum()),
                j10_modified_tcx=int(((d10 != 0) & tcx).sum()))
    return f, good, info


def build_q4(frames, plan, sid, arm, d):
    n = int(plan['n'])
    idx = np.arange(n)
    role, grp = idx % 4, idx // 60
    t0 = plan['tcx'] & (role == 0)
    f = frames.copy()
    good = np.ones(len(f), bool)
    good[idx[role > 0]] = False
    good[n:] = False
    info = {}
    if arm.startswith('C_'):
        q = int(arm[2:])
        rng = rng_for(sid, 'C', q, d)
        sel = idx[t0]
        k = int(round(len(sel) * q / 100))
        er = sel if q == 100 else rng.choice(sel, k, replace=False)
        good[er] = False
        info['role0_tcx_erased'] = int(len(er))
    elif arm != 'E':
        key = {'J10g': 'j10gate', 'J10r': 'j10rand', 'J9g': 'j9gate', 'J9r': 'j9rand', 'J10g_all': 'j10gate'}[arm]
        byte = B27 if arm.startswith('J9') else B30
        where = t0 if arm != 'J10g_all' else (role == 0)
        dv = np.where(where, plan[key][d][grp, role], 0).astype(np.uint8)
        f[:n, byte] ^= dv
        info.update(role0_modified=int((dv != 0).sum()), role0_tcx_modified=int(((dv != 0) & t0).sum()))
    return f, good, info


def job(args):
    part, sid, cond, d = args
    frames, clean, plan = stream(sid)
    info = {}
    if part == 'main':
        if cond == 'conceal' or cond.startswith('erasure_'):
            rng = np.random.default_rng([20261130, d, sum(map(ord, sid)), sum(map(ord, cond))])   # A1's seeds
            f, g = steady.strategy_frames(frames, cond, rng)
        else:
            f, g, info = build_main(frames, plan, cond, d)
        ref = clean
    else:
        f, g, info = build_q4(frames, plan, sid, cond, d)
        ref = None if cond == 'E' else np.load(CACHE / f'E_{sid}.npy')
    TMP.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TMP) as tmp:
        x = steady.decode(f, g, tmp)
    if part == 'q4' and cond == 'E':
        np.save(CACHE / f'E_{sid}.npy', x)
        ref = x
    m = steady.metrics(x, ref, False)
    pf = perframe(x, ref)
    bit_identical = bool(len(x) >= len(ref) and np.array_equal(x[:len(ref)], ref))
    row = dict(part=part, source=sid, strategy=cond, draw=d, bit_identical_to_ref=bit_identical,
               samples=int(min(len(x), len(ref))), **info, **m)
    return row, {k: pf[k].astype(np.float32) for k in ('fe', 'lsd_lo', 'lsd_hi')}, pf['fr'], pf['active']


def jobs_for(part, sids):
    J = []
    for sid in sids:
        if part == 'main':
            J += [('main', sid, c, 0) for c in SINGLE]
            J += [('main', sid, c, d) for c in MULTI for d in range(D)]
            J += [('main', sid, f'erasure_{p}', s) for p in steady.ERASURE for s in range(3)]
        else:
            J += [('q4', sid, a, d) for a, nd in Q4_MULTI.items() for d in range(nd)]
            J += [('q4', sid, f'C_{q}', s) for q in Q4_Q for s in range(3)] + [('q4', sid, 'C_100', 0)]
    return J


def execute(J, workers, t0, tag):
    rows, arrays, ref = [], {}, {}
    with ProcessPoolExecutor(workers) as ex:
        for i, (row, pf, fr, active) in enumerate(ex.map(job, J, chunksize=1)):
            rows.append(row)
            key = f"{row['source']}|{row['strategy']}|{row['draw']}"
            arrays.setdefault(row['source'], {})
            for k, v in pf.items():
                arrays[row['source']][f'{key}|{k}'] = v
            if row['source'] not in ref:
                ref[row['source']] = 1
                arrays[row['source']][f"{row['source']}|fr"] = fr
                arrays[row['source']][f"{row['source']}|active"] = active
            if i % 25 == 0:
                print(f'{tag} {i}/{len(J)} {time.time() - t0:.0f}s {key} lsd_lo={row["lsd_lo"]:.3f}', flush=True)
    return rows, arrays


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', choices=['tuning', 'eval', 'bcast'], required=True)
    ap.add_argument('--part', choices=['main', 'q4', 'all'], default='all')
    ap.add_argument('--workers', type=int, default=2)
    a = ap.parse_args()
    t0 = time.time()
    sids = BCAST if a.split == 'bcast' else [n for _, n in (TUNING if a.split == 'tuning' else EVAL)]
    parts = (['main', 'q4'] if a.part == 'all' else [a.part])
    if a.split == 'bcast':
        parts = ['q4']
    for part in parts:
        allrows, allarr = [], {}
        if part == 'q4':   # reference decodes first
            r, arr = execute([('q4', s, 'E', 0) for s in sids], a.workers, t0, 'q4-E')
            allrows += r
            for s, v in arr.items():
                allarr.setdefault(s, {}).update(v)
        J = jobs_for(part, sids)
        sizes = {s: len(stream(s)[0]) for s in sids}
        J.sort(key=lambda j: -sizes[j[1]])
        r, arr = execute(J, a.workers, t0, part)
        allrows += r
        for s, v in arr.items():
            allarr.setdefault(s, {}).update(v)
        for s, v in allarr.items():
            np.savez_compressed(CACHE / f'pf_{part}_{s}.npz', **v)
        jdump(dict(rows=allrows, seconds=round(time.time() - t0, 1), workers=a.workers, draws=D),
              RESULTS / f'rows_{part}_{a.split}.json')
        print(f'{part}: {len(allrows)} decodes, {time.time() - t0:.0f}s', flush=True)


if __name__ == '__main__':
    main()
