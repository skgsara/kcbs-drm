"""Adversarial verifier: is the study's fine-gain 'free-bit' class the same as the gate-passing j10 class?

    python3 work/a3h/a1-value/verify/gate_class.py [--workers 2] [--draws 5]

The study prices a wrong value restricted to the 'free bits' of mask[r,10] (bits after the role's largest TCQ block
end), which keeps every pulse identical.  Its recommendation says A3.H should fill the unresolved bits 'with any
gate-passing value'.  This script measures, per (group, role r in 1,2) with LR frames, the set of nonzero j10 XORs
that pass canonical termination on EVERY LR frame of the role, with all other bytes exact and the TRUE decoder
context (ORACLE, the same conditions as the study's own fg verification), and how many of them lie inside the
study's free-bit class or keep pulses identical.  It then decodes `hq_gatefill` (VERIFIER condition): hq_exact with
a j10 XOR drawn uniformly from the nonzero gate-passing class of each role-group (0 if the class is empty), applied
to the role's HQ frames as in the study's hq_fg_wrong, and prices it against hq_exact with A1's 3-seed curve plus a
paired block bootstrap (1.2 s blocks, draws resampled, calibration curve fixed).
Writes verify/gate_class.json; temporary decode files in verify/tmp are removed.
"""
import argparse
import importlib.util
import json
import shutil
import sys
import tempfile
import time
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
spec = importlib.util.spec_from_file_location('a3h_run', STUDY / 'run.py')
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
steady = run.steady
MUSIC = run.MUSIC
TMP = HERE / 'tmp'
B30 = run.B30


def classes(draws):
    sys.path.insert(0, str(ROOT / 'work/handoff-check/synthetic'))
    from common import term_probe, canonical_termination, pulse_matrix  # noqa
    from pulse import ctx_from_stream  # noqa
    out, deltas = {}, {}
    vals = np.arange(1, 256, dtype=np.uint8)
    with term_probe() as tp:
        for name in MUSIC:
            frames, _, plan = run.load(name)
            n = int(plan['n'])
            G = n // 60
            idx = np.arange(n)
            role, grp = idx % 4, idx // 60
            rec = tp.light(frames[:n], chain=True)
            ctx = ctx_from_stream(rec)
            lr = plan['lr'].astype(bool)
            assert np.array_equal(lr, rec['kind'] == 1)
            P0, _ = pulse_matrix(rec)
            R0, _ = pulse_matrix(rec, raw=True)
            R = idx[lr & np.isin(role, (1, 2))]
            rows = np.tile(R, len(vals))
            vv = np.repeat(vals, len(R))
            cand = frames[rows].copy()
            cand[:, B30] ^= vv
            rr = tp.light(cand, ctx=ctx[rows])
            ok = canonical_termination(rr, cand)['ok'].reshape(len(vals), len(R))
            P, v = pulse_matrix(rr)
            Rw, _ = pulse_matrix(rr, raw=True)
            same = (v & (P == P0[rows]).all(-1) & (Rw == R0[rows]).all(-1)).reshape(len(vals), len(R))
            fmask = plan['fmask']
            stats = dict(role_groups=0, class_sizes=[], in_free=[], pulse_identical_all=[], gate_and_pulse_changed=[],
                         free_class_sizes=[], free_values_all_pass=0, free_values=0, nlr=[])
            delta = np.zeros((draws, G, 4), np.uint8)
            for g in range(G):
                for r in (1, 2):
                    sel = (grp[R] == g) & (role[R] == r)
                    if not sel.any():
                        continue
                    gate = ok[:, sel].all(1)
                    pid = same[:, sel].all(1)
                    free = (vals & ~fmask[g, r]) == 0
                    stats['role_groups'] += 1
                    stats['nlr'].append(int(sel.sum()))
                    stats['class_sizes'].append(int(gate.sum()))
                    stats['in_free'].append(int((gate & free).sum()))
                    stats['free_class_sizes'].append(int(free.sum()))
                    stats['free_values'] += int(free.sum())
                    stats['free_values_all_pass'] += int((free & gate).sum())
                    stats['pulse_identical_all'].append(int((gate & pid).sum()))
                    stats['gate_and_pulse_changed'].append(int((gate & ~pid).sum()))
                    members = vals[gate]
                    for d in range(draws):
                        rng = np.random.default_rng([7, d, zlib.crc32(name.encode()), g, r])
                        delta[d, g, r] = members[rng.integers(len(members))] if len(members) else 0
            cs, inf_, gpc = (np.array(stats[k]) for k in ('class_sizes', 'in_free', 'gate_and_pulse_changed'))
            stats['summary'] = dict(
                role_groups=stats['role_groups'], probe_candidates=int(len(rows)),
                gate_class_nonzero_total=int(cs.sum()), inside_free_bit_class=int(inf_.sum()),
                gate_passing_pulse_changing=int(gpc.sum()),
                role_groups_with_any_pulse_changing_gate_value=int((gpc > 0).sum()),
                role_groups_empty_class=int((cs == 0).sum()),
                median_class_size=float(np.median(cs)), max_class_size=int(cs.max()),
                free_values_all_pass=stats['free_values_all_pass'], free_values=stats['free_values'])
            out[name] = stats
            deltas[name] = delta
            print(name, json.dumps(stats['summary']), flush=True)
    return out, deltas


def job(args):
    name, draw, delta = args
    frames, clean, plan = run.load(name)
    f, g, info = run.build(frames, plan, 'hq_exact', 0)
    n = int(plan['n'])
    idx = np.arange(n)
    role, grp = idx % 4, idx // 60
    hq = plan['lr'].astype(bool) & np.isin(role, (1, 2))
    dd = delta[grp, role].astype(np.uint8)
    dd[~hq] = 0
    f[:n, B30] ^= dd
    with tempfile.TemporaryDirectory(dir=TMP) as tmp:
        x = steady.decode(f, g, tmp)
    m = steady.metrics(x, clean, False)
    pf = run.perframe(x, clean)
    return dict(source=name, strategy='hq_gatefill', draw=draw, j10_modified=int((dd != 0).sum()), **m), pf['lsd_lo']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--draws', type=int, default=5)
    a = ap.parse_args()
    t0 = time.time()
    stats, deltas = classes(a.draws)
    t1 = time.time()
    TMP.mkdir(exist_ok=True)
    jobs = [(s, d, deltas[s][d]) for s in MUSIC for d in range(a.draws)]
    with ProcessPoolExecutor(a.workers) as ex:
        res = list(ex.map(job, jobs))
    shutil.rmtree(TMP, ignore_errors=True)
    rows = json.loads((STUDY / 'results/rows.json').read_text())['rows']
    Z = np.load(STUDY / 'results/perframe.npz')
    ps = np.array(steady.ERASURE, float)
    price = {}
    rng = np.random.default_rng(11)
    for s in MUSIC:
        cal = np.array([np.mean([r['lsd_lo'] for r in rows if r['source'] == s and r['strategy'] == f'erasure_{int(p)}'
                                 and r['draw'] in (0, 1, 2)]) for p in ps])
        yy = np.maximum.accumulate(cal)

        def eq(v):
            v = np.asarray(v, float)
            return np.where(v <= yy[-1], np.interp(v, yy, ps), np.nan)
        mine = [(r, pf) for r, pf in res if r['source'] == s]
        v_gf = float(np.mean([r['lsd_lo'] for r, _ in mine]))
        v_x = [r for r in rows if r['source'] == s and r['strategy'] == 'hq_exact'][0]['lsd_lo']
        v_fg = float(np.mean([r['lsd_lo'] for r in rows if r['source'] == s and r['strategy'] == 'hq_fg_wrong']))
        v_j = float(np.mean([r['lsd_lo'] for r in rows if r['source'] == s and r['strategy'] == 'hq_j10_random']))
        v_rd = [r for r in rows if r['source'] == s and r['strategy'] == 'r1_donor'][0]['lsd_lo']
        # paired block bootstrap
        act = Z[f'{s}|active']
        nb = len(act) // 60
        nn = nb * 60
        act = act[:nn]
        A = act.reshape(nb, 60).sum(1).astype(float)

        def bs(x):
            return np.where(act, x[:nn].astype(float), 0).reshape(nb, 60).sum(1)
        M = np.stack([bs(pf) for _, pf in mine], 1)
        X = bs(Z[f'{s}|hq_exact|0|lsd_lo'])
        B = 2000
        dif = np.empty(B)
        for i in range(B):
            c = np.bincount(rng.integers(0, nb, nb), minlength=nb).astype(float)
            pk = rng.integers(0, M.shape[1], M.shape[1])
            vg = (c @ M[:, pk]).mean() / (c @ A)
            vx = (c @ X) / (c @ A)
            dif[i] = eq(vg) - eq(vx)
        dif = dif[np.isfinite(dif)]
        cost = float(eq(v_gf) - eq(v_x))
        gain = float(eq(v_rd) - eq(v_x))
        price[s] = dict(draws=len(mine), j10_modified_frames_per_draw=[r['j10_modified'] for r, _ in mine],
                        cost_gatefill=round(cost, 3),
                        cost_gatefill_ci95=[round(float(np.percentile(dif, 2.5)), 3), round(float(np.percentile(dif, 97.5)), 3)],
                        study_cost_fg=round(float(eq(v_fg) - eq(v_x)), 3), study_cost_j10_random=round(float(eq(v_j) - eq(v_x)), 3),
                        cost_gatefill_share_of_hq_gain_pct=round(100 * cost / gain, 2),
                        per_draw_eq=[round(float(eq(r['lsd_lo'])), 2) for r, _ in mine])
    summ = {k: sum(stats[s]['summary'][k] for s in MUSIC) for k in
            ('role_groups', 'gate_class_nonzero_total', 'inside_free_bit_class', 'gate_passing_pulse_changing',
             'role_groups_with_any_pulse_changing_gate_value', 'role_groups_empty_class', 'probe_candidates',
             'free_values_all_pass', 'free_values')}
    out = dict(note='verifier; ORACLE: true decoder context and all other bytes exact (as in the study fg verification); '
                    'hq_gatefill is a verifier condition', class_summary_pooled=summ,
               class_per_source={s: stats[s]['summary'] for s in MUSIC},
               class_size_hist={s: dict(zip(*[x.tolist() for x in np.unique(stats[s]['class_sizes'], return_counts=True)]))
                                for s in MUSIC},
               price=price, seconds_probe=round(t1 - t0, 1), seconds_total=round(time.time() - t0, 1), decodes=len(res))
    (HERE / 'gate_class.json').write_text(json.dumps(out, indent=1, default=int))
    print(json.dumps(dict(class_summary_pooled=summ, price=price, seconds=out['seconds_total']), indent=1))


if __name__ == '__main__':
    main()
