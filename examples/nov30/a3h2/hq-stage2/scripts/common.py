"""Shared code for the A3.H Stage-2 replacement study (work/a3h2/hq-stage2).

Condition B: target role 1; j0..j4 known (text side channel), role 0 plaintext as reference (decoded LIGHT
from reset), decoder context from role 0.  Hidden: j5..j10.  Cases: work/a3h/beam/results/cases.{npz,json}
(syn-dev, random masks seed 3301).  Labels (the true mask) are used only to score outcomes.
Split BY SOURCE: tuning = 'prior/*' sources (5 WJS albums), evaluation = 'eval/*' sources.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
RESULTS = STUDY/'results'
BEAM = ROOT/'work/a3h/beam'
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(BEAM))
from enumprobe import EnumPool, EnumProbe  # noqa: E402,F401
from a3hlib import (term_probe, term_pool, canonical_termination, KEYED, KIND_PULSES, smooth3f, tie_key,  # noqa: E402,F401
                    det_bins, mdct_cos, pulse_matrix, set_bytes, json_dump)
import pipeline as beam  # noqa: E402  (Case, decide, pick_null_ref; read-only import)

Z = np.load(BEAM/'results/cases.npz')
ROWS = json.loads((BEAM/'results/cases.json').read_text())['rows']


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def split_of(row):
    return 'tuning' if row['source'].startswith('prior/') else 'evaluation'


def role1_ids(split, seed=4242):
    """Role-1 case ids of a split, ordered round-robin over sources (seeded)."""
    rng = np.random.default_rng(seed)
    by = {}
    for r in ROWS:
        if r['role'] == 1 and split_of(r) == split:
            by.setdefault(r['source'], []).append(r['id'])
    for k in by:
        rng.shuffle(by[k])
    srcs = sorted(by)
    out = []
    while any(by.values()):
        for s in srcs:
            if by[s]:
                out.append(by[s].pop(0))
    return out


class Role1:
    """Condition-B role-1 case with blind per-frame inputs for the enum probe."""

    def __init__(self, cid, tp, null=False):
        row = ROWS[cid]
        assert row['role'] == 1
        ref = None
        if null:
            ref, _ = beam.pick_null_ref(Z, ROWS, row, 'B')
        self.case = beam.Case(Z, row, 'B', ref, tp)
        c = self.case
        self.id, self.row, self.null = cid, row, null
        self.known = c.truth[:5].copy()            # from the text side channel
        self.m = int(self.known[0] >> 7)            # class bit (known: j0 is text-known)
        self.cyc = c.scored(self.m)                 # scored cycles (blind: clear modes + role-0 frames)
        self.pairs = c.self_pairs(self.m)
        self.L = np.flatnonzero(c.lr)
        base = set_bytes(c.cipher, list(range(5)), self.known[None])[0]   # (15, 33) j0..j4 applied
        self.base5 = base

    def frame_jobs(self, js, tuples, H, mode='score', cycles=None, prefix=None, prefix_js=None):
        cyc = self.cyc if cycles is None else cycles
        jobs = []
        for c in cyc:
            fr = self.base5[c].copy()
            if prefix is not None:
                for v, j in zip(prefix, prefix_js):
                    fr[1 + KEYED[j]] ^= v
            jobs.append(dict(frame=fr, js=js, tuples=tuples, mode=mode, ctx=self.case.ctx[c], R=self.case.R[c], H=H))
        return jobs
