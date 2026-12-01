"""Adversarial verifier: re-decode a slice of the study's conditions and add one condition it did not run.

    python3 work/a3h/a1-value/verify/rerun.py [--workers 2] [--draws 5]

(a) Reproduction: re-decodes 10 of the study's (source, condition, draw) rows with its own build() (imported from
    run.py, unmodified) or A1's strategy_frames, and compares the A1 metrics with results/rows.json.
(b) Extra condition `hq_role_k5_j10` (VERIFIER, not in the study): hq_role_k5 (all 15 frames of roles with >= 5 F8
    frames exact, ORACLE bytes) with the study's own uniform nonzero j10 XOR (plan.npz 'j10', one value per
    draw/group/role, roles 1-2) applied to ALL 15 frames of the role, as a wrong mask[r,10] would act under the
    whole-role output the study recommends.  Priced against hq_role_k5 with A1's 3-seed curve.
Writes only verify/rerun.json; temporary decode files live in verify/tmp and are removed.
"""
import argparse
import importlib.util
import json
import shutil
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
spec = importlib.util.spec_from_file_location('a3h_run', STUDY / 'run.py')
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
steady = run.steady
MUSIC = run.MUSIC
TMP = HERE / 'tmp'


def build_extra(frames, plan, draw):
    """hq_role_k5 with the whole j10 random on every frame of eligible roles 1-2 (verifier condition)."""
    f, good, info = run.build(frames, plan, 'hq_role_k5', 0)
    n = int(plan['n'])
    idx = np.arange(n)
    role, grp = idx % 4, idx // 60
    elig = plan['elig'].astype(bool)
    sel = np.isin(role, (1, 2)) & elig[grp, role]
    delta = plan['j10'][draw][grp, role].astype(np.uint8)
    delta[~sel] = 0
    f[:n, run.B30] ^= delta
    info = dict(info, j10_modified=int((delta != 0).sum()))
    return f, good, info


def job(args):
    name, cond, draw = args
    frames, clean, plan = run.load(name)
    if cond in ('conceal', 'r1_donor'):
        rng = np.random.default_rng([20261130, draw, sum(map(ord, name)), sum(map(ord, cond))])
        f, g = steady.strategy_frames(frames, cond, rng)
        info = {}
    elif cond == 'hq_role_k5_j10':
        f, g, info = build_extra(frames, plan, draw)
    else:
        f, g, info = run.build(frames, plan, cond, draw)
    with tempfile.TemporaryDirectory(dir=TMP) as tmp:
        x = steady.decode(f, g, tmp)
    m = steady.metrics(x, clean, False)
    return dict(source=name, strategy=cond, draw=draw, **info, **m)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--draws', type=int, default=5)
    a = ap.parse_args()
    t0 = time.time()
    TMP.mkdir(exist_ok=True)
    repro = [('nov27-programme', c, d) for c, d in (('r1_donor', 0), ('conceal', 0), ('hq_exact', 0),
                                                     ('hq_exact_conceal', 0), ('hq_fg_wrong', 0), ('hq_fg_wrong', 7),
                                                     ('hq_j10_random', 4), ('hq_role_k5', 0), ('hq_role_k5_fg', 2))]
    repro += [('librosa-fishin', 'hq_fg_wrong', 5)]
    extra = [(s, 'hq_role_k5_j10', d) for s in MUSIC for d in range(a.draws)]
    with ProcessPoolExecutor(a.workers) as ex:
        out = list(ex.map(job, repro + extra))
    shutil.rmtree(TMP, ignore_errors=True)
    rows = json.loads((STUDY / 'results/rows.json').read_text())['rows']
    idx = {(r['source'], r['strategy'], r['draw']): r for r in rows}
    rep = []
    for r in out[:len(repro)]:
        s = idx[(r['source'], r['strategy'], r['draw'])]
        rep.append(dict(key=[r['source'], r['strategy'], r['draw']],
                        max_abs_diff=max(abs(r[m] - s[m]) for m in ('esr_db', 'lsd_lo', 'lsd_hi', 'segsnr'))))
    # price the extra condition against hq_role_k5 (A1 3-seed curve, eq of the mean over draws as the study does)
    ps = np.array(steady.ERASURE, float)
    price = {}
    for s in MUSIC:
        cal = np.array([np.mean([r['lsd_lo'] for r in rows if r['source'] == s and r['strategy'] == f'erasure_{int(p)}'
                                 and r['draw'] in (0, 1, 2)]) for p in ps])
        yy = np.maximum.accumulate(cal)

        def eq(v):
            return float(np.interp(v, yy, ps)) if v <= yy[-1] else float('inf')
        ex_rows = [r for r in out[len(repro):] if r['source'] == s]
        v_ex = float(np.mean([r['lsd_lo'] for r in ex_rows]))
        v_rk = idx[(s, 'hq_role_k5', 0)]['lsd_lo']
        v_rd = idx[(s, 'r1_donor', 0)]['lsd_lo']
        v_hqx = idx[(s, 'hq_exact', 0)]['lsd_lo']
        v_hqj = float(np.mean([r['lsd_lo'] for r in rows if r['source'] == s and r['strategy'] == 'hq_j10_random']))
        price[s] = dict(draws=len(ex_rows), j10_modified_frames=ex_rows[0]['j10_modified'],
                        eq_hq_role_k5=round(eq(v_rk), 2), eq_hq_role_k5_j10=round(eq(v_ex), 2),
                        cost_j10_whole_role=round(eq(v_ex) - eq(v_rk), 2),
                        gain_hq_role_k5_vs_r1_donor=round(eq(v_rd) - eq(v_rk), 2),
                        cost_share_of_whole_role_gain_pct=round(100 * (eq(v_ex) - eq(v_rk)) / (eq(v_rd) - eq(v_rk)), 1),
                        study_cost_j10_hq_frames_only=round(eq(v_hqj) - eq(v_hqx), 2),
                        per_draw_eq=[round(eq(r['lsd_lo']), 2) for r in ex_rows])
    res = dict(note='verifier rerun; hq_role_k5_j10 is a verifier condition, not part of the study',
               reproduction=dict(rows=rep, max_abs_diff=max(x['max_abs_diff'] for x in rep), n=len(rep)),
               hq_role_k5_j10=price, seconds=round(time.time() - t0, 1), workers=a.workers, decodes=len(out))
    (HERE / 'rerun.json').write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
