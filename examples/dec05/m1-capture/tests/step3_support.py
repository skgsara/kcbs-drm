"""Shared helpers of the step-3 tests (receiver_m8.py: rules RF and LA, ANALYSIS-SPEC T21, LISTEN-SESSION-SPEC B13 and UT23).
Not a test module.

Real-data pieces use only development data: the group set work/devsets/dev0448.npz (counters 43679422 to 43680000, the span of
the FC18 runs of LISTEN-SESSION-SPEC), the pinned scheduler and keyed_timeline as black boxes, and the output of the pinned solver
chain (hidden_listen_v2.py run on that span, once per perturbation) stored as text in tests/data/step3_solver_records.json. The
stored records are INPUTS of the pinned scheduler (what the solver found); no expected value of a test is taken from the
wrapper under test.
"""
import ast
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
M1 = HERE.parent
REPO = HERE.parents[3]
for _p in (str(M1), str(REPO / 'scripts'), str(REPO / 'examples' / 'dec04' / 'scheduler')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

DATA = HERE / 'data' / 'step3_solver_records.json'
FIX_LISTEN = M1 / 'results' / 'spec-evidence' / 'listen'
FIX_ROLE1 = M1 / 'results' / 'spec-evidence' / 'role1'
DEV0448 = REPO / 'work' / 'devsets' / 'dev0448.npz'
DEV0448_SHA256 = '1ad50661478596c03d155dfbe2a4e739546c7e94d29d532569fd765e8e520253'      # LISTEN-SESSION-SPEC 3.2
SPAN_LO, SPAN_HI = 43679422, 43680000
SPAN_POSITIONS = list(range(10, 564, 25))        # the 23 groups of run_pert2.sh (FC18 b)
SOLVED_POSITIONS = [348, 356, 372, 384, 416, 430, 433, 454, 457, 537, 538, 539, 541, 551, 554, 563]   # FC18 c: the 16 groups
RANDOM_SEED = 20261206                            # rng of the 'rand' perturbation

_cache = {}


def dev_missing():
    """A reason string when the development inputs are not available, else None."""
    if not DEV0448.is_file():
        return 'work/devsets/dev0448.npz is not restored'
    if not DATA.is_file():
        return 'tests/data/step3_solver_records.json is missing'
    if hashlib.sha256(DEV0448.read_bytes()).hexdigest() != DEV0448_SHA256:
        return 'work/devsets/dev0448.npz differs from the pinned file'
    return None


def sched():
    import scheduler
    return scheduler


def span_arrays():
    """counters, du, ks (unmodified), accepted of the dev0448 span, as work/devsets stores them."""
    if 'span' not in _cache:
        z = np.load(DEV0448)
        c = z['counters'].astype(np.int64)
        m = (c >= SPAN_LO) & (c <= SPAN_HI)
        _cache['span'] = (c[m], z['du'][m], z['ks'][m].copy(), z['accepted'][m])
    c, du, ks, acc = _cache['span']
    return c, du, ks.copy(), acc


def perturbed_ks(mode, positions):
    """ks of the span with ks[p, 11:16] of the listed 0-based positions edited: 'xor' (XOR 0x55: key bytes made wrong),
    'random' (seeded bytes), 'zero'; 'none' leaves it unchanged."""
    c, du, ks, acc = span_arrays()
    if mode == 'random':
        rng = np.random.default_rng(RANDOM_SEED)
    for p in positions:
        if mode == 'xor':
            ks[p, 11:16] ^= np.uint8(0x55)
        elif mode == 'random':
            ks[p, 11:16] = rng.integers(0, 256, 5, dtype=np.uint8)
        elif mode == 'zero':
            ks[p, 11:16] = 0
        elif mode != 'none':
            raise ValueError(mode)
    return ks


def build_K(ks=None):
    """The K dict scheduler.load_keyed would return, built in memory from the span (keyed_timeline of the pinned
    scripts/keyed_listen.py with role-1 'fill', as mk_keyed.py of the stage-1 fixtures does)."""
    from keyed_listen import keyed_timeline
    c, du, ks0, acc = span_arrays()
    ks = ks0 if ks is None else ks
    present = np.ones((len(c), 3), bool)
    first, frames0, keep0, kind = keyed_timeline(c, du, present, ks, acc, 'fill')
    return dict(rep={}, counters=c, du=du, present=present, ks16=ks, accepted=acc, first=first, frames0=frames0,
                keep0=keep0, kind=kind)


def solver_records(tag):
    """(lsf, pitch, gain) of the stored solver run `tag` (base, span, solved, rand, zero) in the shape
    scheduler.load_solvers returns."""
    if 'records' not in _cache:
        _cache['records'] = json.loads(DATA.read_text())
    rec = _cache['records']['runs'][tag]
    lsf = {}
    for k, v in rec['lsf'].items():
        g, r = (int(x) for x in k.split(','))
        lsf[(g, r)] = dict(v3=(v[0], v[1]), v1=(v[2], v[3]), conf=v[4], v3_pass=v[5], v1_pass=v[6])
    pitch = {tuple(int(x) for x in k.split(',')): v for k, v in rec['pitch'].items()}
    gain = {tuple(int(x) for x in k.split(',')): v for k, v in rec['gain'].items()}
    return lsf, pitch, gain


def run_pinned(K, tag):
    """The pinned scheduler on K with the stored solver records of run `tag`: (frames, keep, rows), the receiver as built."""
    from frame_policy import Config
    lsf, pitch, gain = solver_records(tag)
    return sched().schedule(K, Config(gate='v3'), lsf, pitch, gain)


def facts_for(K, m8lo_counters=(), margin_hi=40.0, margin_lo=3.0, idle_counters=()):
    """A GroupFacts over every counter of K: accepted as K says; margin8 margin_hi except margin_lo for the declared M8LO
    counters (the development sets store no usable margin8, LISTEN-SESSION-SPEC 15) and +inf for idle counters."""
    import receiver_m8 as rm
    c = K['counters']
    m8 = np.full(len(c), margin_hi, np.float32)
    lo = set(int(x) for x in m8lo_counters)
    idle = set(int(x) for x in idle_counters)
    for i, x in enumerate(c.tolist()):
        if x in lo:
            m8[i] = margin_lo
        if x in idle:
            m8[i] = np.inf
    return rm.GroupFacts(c, K['accepted'], m8)


def counters_at(K, positions):
    return [int(K['counters'][p]) for p in positions]


def differing_slots(f1, k1, f2, k2):
    """Slot indices where the keep decisions differ, or both are kept and the frames differ (the comparison of the FC18
    runs: only kept frames are emitted)."""
    k1, k2 = np.asarray(k1, bool), np.asarray(k2, bool)
    both = k1 & k2
    diff = (k1 != k2) | (both & (np.asarray(f1) != np.asarray(f2)).any(axis=1))
    return np.flatnonzero(diff)


def slot_identity(first, n):
    """(counter, role) of slot n from slot arithmetic alone: 60 slots per group, role = slot mod 4."""
    return first + n // 60, n % 4


def g192_sha256(frames, keep, tmp_path):
    from group_key_audit import write_g192
    p = Path(tmp_path) / 's.192'
    write_g192(p, frames, keep)
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fc18(name):
    return json.loads((FIX_LISTEN / name).read_text())


def parse_fc18_key(text):
    """"('M8LO', 2, 'solved:hidden_v3_accept')" or "(2, 'solved', 'hidden_v3_accept')" -> the tuple."""
    return ast.literal_eval(text)


_real_margin = {}


def real_margin8():
    """{counter: (margin8 float32 as float, margin5 float32 as float, provenance)} of every accepted row of the span, by the
    pinned solver as a black box: solve_group(tails, model, present all, alternatives=6), no context, the check of
    LISTEN-SESSION-SPEC 15 (stage 1e). About 30 s once per process."""
    if not _real_margin:
        import group_text_keys as gtk
        model = gtk.TextModel.load(REPO / 'models' / 'kcbs-text-keys-v1.npz')
        c, du, ks, acc = span_arrays()
        for i in np.flatnonzero(acc):
            r = gtk.solve_group(du[i][:, 698:714], model, present=np.ones(3, bool), alternatives=6)
            _real_margin[int(c[i])] = (float(np.float32(r['margin'])), float(np.float32(min(r['column_margin'][:6]))),
                                       r['provenance'])
    return _real_margin
