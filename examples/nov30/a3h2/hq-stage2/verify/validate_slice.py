"""Verifier: new-seed bit-exactness slice for the enum probe, on CONDITION-B inputs of evaluation-source role-1
cases (ciphertext with j0..j4 applied, role-0 decoder context, role-0 reference), including the 4-byte score mode
(js = [5, 6, 7, 8], H = 224) that d2's final ranking uses and that the study's validate_enum.json does not cover,
and the Stage-4 gate/pulses on random WRONG (j5, j6, j7) prefixes.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/verify/validate_slice.py  -> verify/results/validate_slice.json

Reference: the term probe full LIGHT decode (work/handoff-check/synthetic/probe_term) + a3hlib.det_cont /
synthetic/common.canonical_termination.  Seed 4711.  Writes only under verify/results/.
"""
import json
import os
import sys
import time
from pathlib import Path

assert os.environ.get('PYTHONDONTWRITEBYTECODE') == '1'
HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(STUDY/'scripts'))
import numpy as np  # noqa: E402

from common import Role1, EnumProbe, term_probe, term_pool, canonical_termination, KEYED, KIND_PULSES, set_bytes, ROWS, split_of  # noqa: E402,F401
from a3hlib import det_cont  # noqa: E402

IDS = [83, 106, 80, 22, 63, 103, 109, 74, 15, 57, 97, 75, 12, 59, 94, 36, 56, 100, 28, 62]


def main():
    t0 = time.time()
    rng = np.random.default_rng(4711)
    cnt = dict(s224_n=0, s224_nonzero=0, s224_maxabs=0.0, s224_mismatch_1e6=0,
               s200_n=0, s200_maxabs=0.0, s176_n=0, s176_maxabs=0.0,
               gate_wrongpref_n=0, gate_wrongpref_mismatch=0, gate_wrongpref_pass=0,
               pulses_wrongpref_n=0, pulses_wrongpref_mismatch=0,
               gate_truthpref_n=0, gate_truthpref_mismatch=0, truth_tuple_pass=0, truth_tuple_n=0,
               frames_scored=0, frames_lr=0, late_tcq_start_frames=0)
    ep = EnumProbe()
    with term_probe() as tp, term_pool(1) as pool:
        for cid in IDS:
            r = Role1(cid, tp)
            truth = r.case.truth
            # ---------------- score modes on scored frames
            for c in r.cyc:
                cnt['frames_scored'] += 1
                fr = r.base5[c]
                ctx = r.case.ctx[c]
                R = r.case.R[c]
                for js, H, K, key in (([5, 6, 7, 8], 224, 150, 's224'), ([5, 6, 7], 200, 50, 's200'), ([5, 6], 176, 50, 's176')):
                    tup = rng.integers(0, 256, (K, len(js))).astype(np.uint8)
                    tup[0] = truth[js].astype(np.uint8)
                    if key == 's224':           # also near-truth tuples: true j5..j7, random j8 (what max_j8 sees)
                        tup[1:40, :3] = truth[5:8].astype(np.uint8)
                    sc_e, _ = ep.enum(fr, js, tup, 'score', ctx=ctx, R=R, H=H)
                    frames = set_bytes(fr, js, tup)
                    rec = pool.light(frames, ctx=np.broadcast_to(ctx, (len(tup), 5)), stop_at_pulses=True)
                    sc_p, _ = det_cont(rec.reshape(-1, 1), R[None], H)
                    d = np.abs(sc_e.astype(np.float64) - sc_p[:, 0].astype(np.float64))
                    cnt[key + '_n'] += len(tup)
                    cnt[key + '_maxabs'] = max(cnt[key + '_maxabs'], float(d.max()))
                    if key == 's224':
                        cnt['s224_nonzero'] += int((sc_p[:, 0] != 0).sum())
                        cnt['s224_mismatch_1e6'] += int((d > 1e-6).sum())
            # ---------------- Stage-4 gate / pulses on wrong and true prefixes, all LR frames
            for k in r.L:
                cnt['frames_lr'] += 1
                ctx = r.case.ctx[k]
                for kind in ('wrong', 'truth'):
                    pref = truth[5:8].copy() if kind == 'truth' else rng.integers(0, 256, 3)
                    fr = r.base5[k].copy()
                    for v, j in zip(pref, (5, 6, 7)):
                        fr[1 + KEYED[j]] ^= np.uint8(v)
                    tup = rng.integers(0, 256, (120, 3)).astype(np.uint8)
                    if kind == 'truth':
                        tup[0] = truth[8:11].astype(np.uint8)
                    ok_e, _ = ep.enum(fr, [8, 9, 10], tup, 'gate', ctx=ctx)
                    frames = set_bytes(fr, [8, 9, 10], tup)
                    rec = pool.light(frames, ctx=np.broadcast_to(ctx, (len(tup), 5)), stop_at_pulses=True)
                    ok_py = canonical_termination(rec, frames)['ok']
                    if kind == 'wrong':
                        cnt['late_tcq_start_frames'] += int(rec['bit_tcq_start'][0] > 200)
                        cnt['gate_wrongpref_n'] += len(tup)
                        cnt['gate_wrongpref_mismatch'] += int((ok_e != ok_py).sum())
                        cnt['gate_wrongpref_pass'] += int(ok_py.sum())
                        (ok_p, P_e), _ = ep.enum(fr, [8, 9, 10], tup, 'pulses', ctx=ctx)
                        kp = rec['kind'] == KIND_PULSES
                        cnt['pulses_wrongpref_n'] += int(kp.sum())
                        cnt['pulses_wrongpref_mismatch'] += int((P_e[kp] != rec['pulses'][kp]).any(1).sum()) + int((ok_p != ok_py).sum())
                    else:
                        cnt['gate_truthpref_n'] += len(tup)
                        cnt['gate_truthpref_mismatch'] += int((ok_e != ok_py).sum())
                        cnt['truth_tuple_n'] += 1
                        cnt['truth_tuple_pass'] += int(ok_py[0])
    ep.close()
    cnt['ids'] = IDS
    cnt['seed'] = 4711
    cnt['all_exact'] = bool(cnt['s224_maxabs'] == 0.0 and cnt['s200_maxabs'] == 0.0 and cnt['s176_maxabs'] == 0.0
                            and cnt['gate_wrongpref_mismatch'] == 0 and cnt['pulses_wrongpref_mismatch'] == 0
                            and cnt['gate_truthpref_mismatch'] == 0)
    cnt['seconds'] = round(time.time() - t0, 1)
    (HERE/'results'/'validate_slice.json').write_text(json.dumps(cnt, indent=1))
    print(json.dumps(cnt, indent=1))


if __name__ == '__main__':
    main()
