"""Bit-exact validation of hq_enum_probe against the full LIGHT decode (term probe) + Python gate/score.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/scripts/validate_enum.py [--frames 400]

Frames: LR frames (modes 0xF8..0xFB) of roles 1-3 in the syn-dev groups of work/a3h/beam/results/cases.npz
(clear plaintext, in-stream decoder context ctx_true).  For each frame:
  gate/pulses: K random (j8, j9, j10) mask tuples + the zero tuple (= the encoder's frame) -> enum 'gate' and
               'pulses' vs term-probe LIGHT(stop_at_pulses) + synthetic/common.canonical_termination and
               rec['pulses'];
  score:       K random (j5, j6, j7) tuples at H = 200 and (j5, j6) at H = 176 vs a3hlib.det_cont;
  pre-TCQ:     on frames whose TCQ block starts after bit 104, (j4, j8) tuples (j4 is read by the envelope or
               allocation, so the probe branches by full decodes) -> gate.
Plus EXHAUSTIVE (j8, j9) x truth-j10 gate on a few frames (65,536 each).
Writes results/validate_enum.json.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT/'work/a3h/beam'))
from enumprobe import EnumProbe  # noqa: E402
from a3hlib import term_pool, canonical_termination, det_cont, smooth3f, KEYED, KIND_PULSES  # noqa: E402


def apply(frames, js, tup):
    out = np.array(frames, np.uint8, copy=True)
    for i, j in enumerate(js):
        out[..., 1 + KEYED[j]] ^= tup[..., i]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--frames', type=int, default=400)
    ap.add_argument('--K', type=int, default=200)
    ap.add_argument('--exhaustive', type=int, default=4)
    a = ap.parse_args()
    t0 = time.time()
    Z = np.load(ROOT/'work/a3h/beam/results/cases.npz')
    rng = np.random.default_rng(20261130)
    cand = []
    for g in range(len(Z['clear'])):
        modes = Z['clear'][g][:, 0]
        for f in range(60):
            if f % 4 and modes[f] in (0xF8, 0xF9, 0xFA, 0xFB) and Z['kind_true'][g][f] == KIND_PULSES:
                cand.append((g, f))
    nonf8 = [c for c in cand if Z['clear'][c[0]][c[1], 0] != 0xF8]
    f8 = [c for c in cand if Z['clear'][c[0]][c[1], 0] == 0xF8]
    k2 = min(len(nonf8), a.frames // 5)          # stratified: up to 20% non-0xF8 LR frames
    sel = [nonf8[i] for i in rng.choice(len(nonf8), k2, replace=False)] + \
          [f8[i] for i in rng.choice(len(f8), a.frames - k2, replace=False)]
    sel = [sel[i] for i in rng.permutation(len(sel))]
    out = dict(n_candidate_frames=len(cand), n_frames=len(sel), K=a.K)
    cnt = dict(gate_n=0, gate_mismatch=0, gate_pass=0, pulses_n=0, pulses_mismatch=0, pulses_ok_mismatch=0,
               score_n=0, score_nonzero=0, score_maxabs=0.0, score_mismatch_1e5=0, pre_n=0, pre_mismatch=0, pre_frames=0,
               truth_gate_pass=0, mode_counts={})
    ep = EnumProbe()
    with term_pool(1) as pool:
        for (g, f) in sel:
            fr = Z['clear'][g][f]
            ctx = Z['ctx_true'][g][f]
            m = '%02x' % fr[0]
            cnt['mode_counts'][m] = cnt['mode_counts'].get(m, 0) + 1
            # ---- gate + pulses on (j8, j9, j10)
            tup = rng.integers(0, 256, (a.K + 1, 3)).astype(np.uint8)
            tup[0] = 0
            ok_e, _ = ep.enum(fr, [8, 9, 10], tup, 'gate', ctx=ctx)
            (ok_p, P_e), _ = ep.enum(fr, [8, 9, 10], tup, 'pulses', ctx=ctx)
            frames = apply(np.broadcast_to(fr, (len(tup), 33)), [8, 9, 10], tup)
            rec = pool.light(frames, ctx=np.broadcast_to(ctx, (len(tup), 5)), stop_at_pulses=True)
            ok_py = canonical_termination(rec, frames)['ok']
            cnt['gate_n'] += len(tup)
            cnt['gate_mismatch'] += int((ok_e != ok_py).sum())
            cnt['pulses_ok_mismatch'] += int((ok_p != ok_py).sum())
            cnt['gate_pass'] += int(ok_py.sum())
            cnt['truth_gate_pass'] += int(ok_py[0])
            kp = rec['kind'] == KIND_PULSES
            cnt['pulses_n'] += int(kp.sum())
            cnt['pulses_mismatch'] += int((P_e[kp] != rec['pulses'][kp]).any(1).sum())
            # ---- score on (j5, j6, j7) at H = 200 and (j5, j6) at H = 176
            r = f % 4
            Pref = Z['P_true'][g][f - 1]
            R = smooth3f(np.abs(Pref).astype(np.float32))
            for js, H in (([5, 6, 7], 200), ([5, 6], 176)):
                tup = rng.integers(0, 256, (a.K // 2, len(js))).astype(np.uint8)
                sc_e, _ = ep.enum(fr, js, tup, 'score', ctx=ctx, R=R, H=H)
                frames = apply(np.broadcast_to(fr, (len(tup), 33)), js, tup)
                rec = pool.light(frames, ctx=np.broadcast_to(ctx, (len(tup), 5)), stop_at_pulses=True)
                sc_p, _ = det_cont(rec.reshape(-1, 1), R[None], H)
                d = np.abs(sc_e - sc_p[:, 0])
                cnt['score_n'] += len(tup)
                cnt['score_nonzero'] += int((sc_p[:, 0] != 0).sum())
                cnt['score_maxabs'] = max(cnt['score_maxabs'], float(d.max()))
                cnt['score_mismatch_1e5'] += int((d > 1e-5).sum())
            # ---- pre-TCQ branching: j4 read before the TCQ block
            r0 = pool.light(fr[None], ctx=ctx[None], stop_at_pulses=True)[0]
            if r0['bit_tcq_start'] > 104:
                cnt['pre_frames'] += 1
                tup = rng.integers(0, 256, (a.K // 2, 2)).astype(np.uint8)
                tup[0] = 0
                ok_e, st = ep.enum(fr, [4, 8], tup, 'gate', ctx=ctx)
                frames = apply(np.broadcast_to(fr, (len(tup), 33)), [4, 8], tup)
                rec = pool.light(frames, ctx=np.broadcast_to(ctx, (len(tup), 5)), stop_at_pulses=True)
                ok_py = canonical_termination(rec, frames)['ok']
                cnt['pre_n'] += len(tup)
                cnt['pre_mismatch'] += int((ok_e != ok_py).sum())
        # ---- exhaustive (j8, j9) with true j10, a few frames
        ex = []
        xy = np.arange(65536)
        pairs = np.stack([xy >> 8, xy & 255], 1).astype(np.uint8)
        for (g, f) in sel[:a.exhaustive]:
            fr, ctx = Z['clear'][g][f], Z['ctx_true'][g][f]
            t1 = time.time()
            ok_e, st = ep.enum(fr, [8, 9], pairs, 'gate', ctx=ctx)
            te = time.time() - t1
            frames = apply(np.broadcast_to(fr, (65536, 33)), [8, 9], pairs)
            t1 = time.time()
            rec = pool.light(frames, ctx=np.broadcast_to(ctx, (65536, 5)), stop_at_pulses=True)
            ok_py = canonical_termination(rec, frames)['ok']
            tp = time.time() - t1
            ex.append(dict(gid=int(g), frame=int(f), n=65536, mismatches=int((ok_e != ok_py).sum()),
                           passes=int(ok_py.sum()), enum_seconds=round(te, 2), full_decode_seconds_1proc=round(tp, 2)))
    ep.close()
    out.update(cnt)
    out['exhaustive'] = ex
    out['all_exact'] = bool(cnt['gate_mismatch'] == 0 and cnt['pulses_mismatch'] == 0 and cnt['pulses_ok_mismatch'] == 0
                            and cnt['pre_mismatch'] == 0 and all(e['mismatches'] == 0 for e in ex))
    out['seconds'] = round(time.time() - t0, 1)
    (STUDY/'results/validate_enum.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
