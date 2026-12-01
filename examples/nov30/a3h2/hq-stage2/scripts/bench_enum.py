"""Throughput receipt: one LR frame (case 147, role 1, true j0..j7), gate over all 2^22 (j8, j9, j10 top-6-bit)
tuples in the enum probe vs the full LIGHT decode of 2^16 of them (1 process each).

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/scripts/bench_enum.py   -> results/bench_enum.json
"""
import json
import time

import numpy as np

from common import Role1, EnumProbe, term_probe, RESULTS, KEYED, canonical_termination
import stage4


def main():
    with term_probe() as tp:
        r = Role1(147, tp)
        L, base = stage4.prefix_frames(r, r.case.truth[:8])
        k = 0
        fr, ctx = base[k], r.case.ctx[L[k]]
        xy = np.arange(65536)
        pairs = np.stack([xy >> 8, xy & 255], 1)
        v10 = np.arange(64) << 2
        t22 = np.concatenate([np.repeat(pairs, 64, 0), np.tile(v10, 65536)[:, None]], 1).astype(np.uint8)
        ep = EnumProbe()
        t0 = time.time()
        ok, st = ep.enum(fr, [8, 9, 10], t22, 'gate', ctx=ctx)
        te = time.time() - t0
        ep.close()
        sub = t22[::64]
        frames = np.broadcast_to(fr, (len(sub), 33)).copy()
        for i, j in enumerate((8, 9, 10)):
            frames[:, 1 + KEYED[j]] ^= sub[:, i]
        t0 = time.time()
        rec = tp.light(frames, ctx=np.broadcast_to(ctx, (len(sub), 5)), stop_at_pulses=True)
        okp = canonical_termination(rec, frames)['ok']
        tf = time.time() - t0
    out = dict(case=147, frame_cycle=int(L[k]), n_tuples=int(len(t22)), enum_seconds=round(te, 2),
               enum_us_per_tuple=round(1e6*te/len(t22), 3), enum_passes=int(ok.sum()), stats=st,
               full_decode_n=int(len(sub)), full_decode_seconds=round(tf, 2),
               full_decode_us_per_frame=round(1e6*tf/len(sub), 1),
               agree_on_subset=bool((ok[::64] == okp).all()),
               speedup_per_candidate=round((tf/len(sub))/(te/len(t22)), 1))
    (RESULTS/'bench_enum.json').write_text(json.dumps(out, indent=1))
    print(out)


if __name__ == '__main__':
    main()
