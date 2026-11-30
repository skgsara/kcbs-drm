"""Throughput of hq_pulse_probe (at most 2 processes, the project's CPU budget).

    python3 work/handoff-check/probe/bench.py

Workload: the 27 HQ frames of roles 1-3 in cycles 6-14 of group 43752489 (claimed key),
with random bytes at the unknown mask positions j = 4..10 (the handoff's Stage-3/4 search
space), i.e. realistic LR-MDCT candidates (envelope intact, TCQ bytes random).
Writes results/bench.json.
"""
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from load import load_groups, claim_mask, TARGET  # noqa: E402
from evs_candidates import group_frames_from_du, unmask_group  # noqa: E402
from pulse import PulseProbe, ProbePool, invariant_bins, KEYED  # noqa: E402


def main(n=40000, seed=11):
    rng = np.random.default_rng(seed)
    G, KS = load_groups()
    fr = group_frames_from_du(G[TARGET])
    plain = unmask_group(fr, claim_mask(), np.ones((4, 11), bool))
    idx = [f for f in range(24, 60) if f % 4]
    base = plain[np.array(idx)[np.arange(n) % len(idx)]].copy()
    base[:, 1 + KEYED[4:]] = rng.integers(0, 256, (n, 7))
    res = dict(frames=n, cpu_count=os.cpu_count(), load_before=os.getloadavg())
    with PulseProbe() as pp:
        pp.light(base[:1000])                          # warm-up
        t = time.time()
        rec = pp.light(base)
        dt = time.time() - t
        res['light_1proc_fps'] = round(n/dt)
        res['kinds'] = np.bincount(rec['kind'], minlength=4).tolist()
        t = time.time()
        pp.light(base, stop_at_pulses=True)
        res['light_stop_at_pulses_1proc_fps'] = round(n/(time.time() - t))
        t = time.time()
        pp.light(base[:10000], ctx=np.zeros((10000, 5), np.int16))
        res['light_ctx_1proc_fps'] = round(10000/(time.time() - t))
        t = time.time()
        pp.stream(plain, pcm=True)
        for _ in range(9):
            pp.stream(plain, pcm=True)
        res['stream_48k_1proc_fps'] = round(600/(time.time() - t))
        # invariant bins: 4 decodes per frame
        mask = claim_mask()[2]
        frames2 = fr[2::4][6:]                         # role 2, cycles 6..14
        t = time.time()
        for _ in range(200):
            invariant_bins(pp, frames2, mask, [7, 8, 9, 10])
        res['invariant_bins_1proc_framesets_per_s(9 frames x 4 suffixes)'] = round(200/(time.time() - t), 1)
    with ProbePool(2) as pool:
        pool.light(base[:2000])
        t = time.time()
        rec2 = pool.light(base)
        dt = time.time() - t
        res['light_2proc_fps'] = round(n/dt)
        res['pool_equals_single'] = bool(np.array_equal(rec2, rec))
        t = time.time()
        rec3 = pool.light(base, stop_at_pulses=True)
        res['light_stop_at_pulses_2proc_fps'] = round(n/(time.time() - t))
        res['stop_at_pulses_same_pulses'] = bool(np.array_equal(rec3['pulses'], rec['pulses']) and
                                                 np.array_equal(rec3['pulses_raw'], rec['pulses_raw']))
    res['load_after'] = os.getloadavg()
    print(json.dumps(res, indent=1))
    (HERE/'results'/'bench.json').write_text(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
