"""Python API for hq_enum_probe (checkpointed late-byte enumeration; see src/hq_enum_probe.c HQ_ENUM).

EnumProbe(PulseProbe) adds
    enum(frame, js, tuples, mode, ctx=None, R=None, H=-1) -> (result, stats)
        frame  (33,) uint8: the frame with every NON-enumerated mask byte applied; the enumerated payload
               bytes are left as ciphertext (the probe XORs each tuple's mask values into them)
        js     mask byte indices enumerated (payload byte 3j, frame bits 8+24j..), increasing, <= 4
        tuples (N, len(js)) uint8 mask values (any order; sorted internally, results returned in input order)
        mode   'gate'   -> (N,) bool  canonical TCQ termination (synthetic/common.canonical_termination)
               'score'  -> (N,) f32   masked smooth3 cosine on bins determined by bits < H (a3hlib.det_cont)
                           against R (640,) f32 = smooth3(|P_ref|)
               'pulses' -> ((N,) bool canonical, (N, 640) int16 final pulses)
EnumPool: 2 processes; runs independent (frame, tuples) jobs in parallel threads.
"""
import struct
import sys
import threading
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
sys.path.insert(0, str(ROOT/'work/handoff-check/probe'))
from pulse import PulseProbe, ProbePool, RESET_CTX  # noqa: E402

BINARY = STUDY/'hq_enum_probe'
MODES = {'gate': 0, 'score': 1, 'pulses': 2}
STAT_NAMES = ("prepares", "pre_tcq_branches", "snapshots", "leaves", "tcq_start", "blk_end", "no_tcq_fails", "max_snapshot_bytes")


class EnumProbe(PulseProbe):
    def __init__(self, **kw):
        kw.setdefault('binary', BINARY)
        super().__init__(**kw)

    def enum(self, frame, js, tuples, mode='gate', ctx=None, R=None, H=-1):
        js = [int(j) for j in js]
        tuples = np.ascontiguousarray(np.asarray(tuples, np.uint8).reshape(-1, len(js)))
        N = len(tuples)
        order = np.lexsort(tuples.T[::-1]) if N else np.zeros(0, np.int64)
        st = np.ascontiguousarray(tuples[order])
        ctx = RESET_CTX if ctx is None else np.asarray(ctx, np.int16).reshape(5)
        R = np.zeros(640, np.float32) if R is None else np.asarray(R, np.float32).reshape(640)
        frame = np.asarray(frame, np.uint8).reshape(33)
        jsp = js + [0]*(4 - len(js))
        payload = (struct.pack('<6I', MODES[mode], len(js), *jsp) if False else
                   struct.pack('<II4IIi', MODES[mode], len(js), *jsp, N, int(H)))
        payload += ctx.astype('<i2').tobytes() + b'\0\0' + frame.tobytes() + b'\0\0\0'
        payload += R.astype('<f4').tobytes() + st.tobytes()
        body = self._call(6, payload)
        n = struct.unpack('<I', body[:4])[0]
        assert n == N
        stats = dict(zip(STAT_NAMES, struct.unpack('<8I', body[4:36])))
        inv = np.empty(N, np.int64)
        inv[order] = np.arange(N)
        if mode == 'gate':
            res = np.frombuffer(body, np.uint8, N, 36).astype(bool)[inv]
            return res, stats
        if mode == 'score':
            res = np.frombuffer(body, '<f4', N, 36)[inv]
            return res, stats
        ok = np.frombuffer(body, np.uint8, N, 36).astype(bool)[inv]
        P = np.frombuffer(body, '<i2', N*640, 36 + N).reshape(N, 640)[inv]
        return (ok, P), stats


class EnumPool:
    """`procs` EnumProbe processes; map(jobs) runs a list of enum() keyword dicts in parallel."""

    def __init__(self, procs=2, **kw):
        self.probes = [EnumProbe(**kw) for _ in range(procs)]

    def map(self, jobs):
        out = [None]*len(jobs)
        todo = list(range(len(jobs)))
        lock = threading.Lock()
        errors = []

        def worker(pp):
            while True:
                with lock:
                    if not todo:
                        return
                    i = todo.pop(0)
                try:
                    out[i] = pp.enum(**jobs[i])
                except Exception as e:  # pragma: no cover
                    errors.append(e)
                    return

        th = [threading.Thread(target=worker, args=(p,)) for p in self.probes]
        for t in th:
            t.start()
        for t in th:
            t.join()
        if errors:
            raise errors[0]
        return out

    def close(self):
        for p in self.probes:
            p.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
