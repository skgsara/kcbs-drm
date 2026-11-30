"""Stage 4 with the checkpointed enum probe (role 1, condition B).

For an 8-byte prefix j0..j7: exhaustive (j8, j9, j10-bits-before-the-largest-TCQ-block-end) enumeration
(2^(16+nb10), nb10 usually 6), canonical TCQ termination on EVERY LR frame (0xF8..0xFB) as the only hard gate,
frame by frame with pruning (frames in ascending order of TCQ block end), survivors' final pulses, prev (cross-
role continuity to role 0) and self (same-role continuity), merged into pulse classes.  Same logic and statistics
as work/a3h/beam/pipeline.stage4_prefix / decide (reused), but the gate runs in the enum probe.
Deviation: if any LR frame's TCQ block starts after bit 200 (j8 read before the block), nb10 = 8.
"""
import threading
import time

import numpy as np

from common import beam, EnumProbe, KEYED, set_bytes


def prefix_frames(r, pref8):
    L = r.L
    base = r.base5[L].copy()
    for j in (5, 6, 7):
        base[:, 1 + KEYED[j]] ^= np.uint8(pref8[j])
    return L, base


def stage4_prefix(r, ep, tp, pref8):
    t0 = time.time()
    c = r.case
    L, base = prefix_frames(r, pref8)
    rec0 = tp.light(base, ctx=c.ctx[L], stop_at_pulses=True)
    blk = rec0['bit_tcq_block_end'].astype(int)
    late_start = int((rec0['bit_tcq_start'] > 200).sum())
    nb10 = 8 if late_start else int(np.clip(blk.max() - 248, 0, 8))
    xy = np.arange(65536)
    pairs = np.stack([xy >> 8, xy & 255], 1)
    v10 = (np.arange(2**nb10) << (8 - nb10))
    vals = np.concatenate([np.repeat(pairs, len(v10), 0), np.tile(v10, 65536)[:, None]], 1).astype(np.uint8)
    order = np.argsort(np.where(blk > 0, blk, 999), kind='stable')
    alive = vals
    counts = []
    for k in order:
        if not len(alive):
            counts.append(0)
            continue
        ok, _ = ep.enum(base[k], [8, 9, 10], alive, 'gate', ctx=c.ctx[L[k]])
        alive = alive[ok]
        counts.append(int(len(alive)))
    info = dict(prefix=''.join('%02x' % b for b in pref8[:8]), n_lr=int(len(L)), nb10=nb10, tcq_start_after_200=late_start,
                n_enumerated=int(len(vals)), gate_survivors_per_frame=counts, n_survivors=int(len(alive)))
    full = np.concatenate([np.repeat(np.asarray(pref8[:8], np.int64)[None], len(alive), 0), alive.astype(np.int64)], 1)
    out = dict(info=info, masks=full)
    if len(alive):
        Q = np.zeros((len(alive), len(L), 640), np.int16)
        for k in range(len(L)):
            (ok, P), _ = ep.enum(base[k], [8, 9, 10], alive, 'pulses', ctx=c.ctx[L[k]])
            assert ok.all()
            Q[:, k] = P
        prev, slf, nsc, nsp = beam.stats_prev_self(c, Q, L, r.m)
        keys = np.array([hash(q.tobytes()) for q in Q])
        out.update(prev=prev, self=slf, keys=keys)
        info['n_prev_frames'], info['n_self_pairs'] = nsc, nsp
    info['seconds'] = round(time.time() - t0, 1)
    return out


def run_prefixes(r, prefixes, probes, tps):
    """Stage 4 on a list of prefixes with len(probes) worker threads (one enum + one term probe each)."""
    parts = [None]*len(prefixes)
    todo = list(range(len(prefixes)))
    lock = threading.Lock()
    errs = []

    def worker(ep, tp):
        while True:
            with lock:
                if not todo:
                    return
                i = todo.pop(0)
            try:
                parts[i] = stage4_prefix(r, ep, tp, prefixes[i])
            except Exception as e:  # pragma: no cover
                errs.append(e)
                return

    th = [threading.Thread(target=worker, args=(ep, tp)) for ep, tp in zip(probes, tps)]
    for t in th:
        t.start()
    for t in th:
        t.join()
    if errs:
        raise errs[0]
    return parts


def j10_free_bits(r, tp):
    """LABEL-side: fine-gain bits of j10 at/after the truth's largest TCQ block end (as beam.run_case)."""
    c = r.case
    L = r.L
    base = set_bytes(c.cipher[L], list(range(11)), c.truth[None])[0]
    rec = tp.light(base, ctx=c.ctx[L], stop_at_pulses=True)
    return 8 - int(np.clip(rec['bit_tcq_block_end'].max() - 248, 0, 8))


def decide(parts, truth, j10_free, floor=None):
    """beam.decide (select on prev, accept only if self strictly first) + optional absolute prev floor."""
    d = beam.decide(parts, truth, 1, j10_free)
    if floor is not None and d['decision'] == 'accept' and d['selected_prev'] < floor:
        d['decision'] = 'abstain'
        d['reason'] = 'selected prev below the absolute floor %.4f' % floor
    return d


def outcome(d):
    if d['decision'] != 'accept':
        return 'abstain'
    return 'exact' if d['selected_is_truth'] else 'wrong_accept'
