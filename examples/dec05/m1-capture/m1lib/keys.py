"""Keying layer of ANALYSIS-SPEC 3.6 (rule LA) and 6.2 (keys_<kHz>.npz).

Rule LA, applied to every complete_in group (and, for the late layer of 3.9, to every complete_any group):

1. cands = [R2['ks']] + [alternatives of R2, in rank order]; at most six candidates (solve_group(..., alternatives=6)).
2. The TOP candidate is audited alone: role0_flags is called with ONE item, so the decoder starts fresh and no state is
   shared with another candidate or another group. choice = 0 if the flag count is 0, else -1. Nothing else is
   audited on the live path.
3. accepted = (choice == 0) and (margin5 >= ACCEPT_MARGIN or provenance == 'idle'), margin5 the float32 value of
   min(column_margin[:6]); ks = cands[0] always. There is no fallback to an alternative candidate.
4. Offline, for a group with choice == -1 only: the alternatives are audited in isolated one-item calls, in rank order,
   up to and including the first one that passes; alt_choice = that index (1..5), else -1. rescue = 1 iff choice == -1
   and alt_choice >= 1 and margin5 >= ACCEPT_MARGIN (float32 value). A rescue is never accepted and never used.

The solver (scripts/group_text_keys.py, frozen, ACCEPT_MARGIN read from the module at run time and required to be 5.0)
and the role-0 EVS audit (scripts/group_key_audit.py role0_flags, decoder TRACED) are used as imported; the audit is
reached through the argument role0_flags so a test can stub it. Nothing is imported or read from the scripts directory
until a function that needs it is called: importing this module has no side effects.
"""
import importlib
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import contract, detnpz
from .contract import Refusal

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPTS_DIR = REPO_ROOT / 'scripts'
MODEL_PATH = REPO_ROOT / 'models' / 'kcbs-text-keys-v1.npz'
MODEL_SHA256 = 'a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321'
MAX_CANDIDATES = 6          # solve_group(..., alternatives=6) returns the best key and at most five alternatives
HIST_ENTRIES = 7            # the offline first passing candidate 0..5, then none (5.5)

_cache = {}


# ----------------------------------------------------------------------------------------------------------------
# the frozen modules, imported on first use
# ----------------------------------------------------------------------------------------------------------------
def frozen_module():
    """scripts/group_text_keys.py, imported read-only on first use. ACCEPT_MARGIN is read from it and must be 5.0 and
    NUNITS must be 8 (ANALYSIS-SPEC 0.1 and 6.5); otherwise the run is refused (constants_mismatch)."""
    gtk = _cache.get('gtk')
    if gtk is None:
        if str(SCRIPTS_DIR) not in sys.path:
            sys.path.append(str(SCRIPTS_DIR))
        gtk = importlib.import_module('group_text_keys')
        if float(gtk.ACCEPT_MARGIN) != contract.ACCEPT_MARGIN or int(gtk.NUNITS) != 8:
            raise Refusal(['constants_mismatch'],
                          {'ACCEPT_MARGIN': float(gtk.ACCEPT_MARGIN), 'NUNITS': int(gtk.NUNITS)}, run_level=True)
        _cache['gtk'] = gtk
    return gtk


def accept_margin():
    """ACCEPT_MARGIN as read from the frozen module at run time (asserted equal to 5.0 on first use)."""
    return float(frozen_module().ACCEPT_MARGIN)


def real_audit():
    """(role0_flags, TRACED) of scripts/group_key_audit.py, the role-0 EVS audit entry, used as a black box."""
    frozen_module()
    mod = importlib.import_module('group_key_audit')
    return mod.role0_flags, mod.TRACED


def load_model(verify=True):
    """TextModel.load(models/kcbs-text-keys-v1.npz); with verify the file must have the pinned sha256 (6.5)."""
    gtk = frozen_module()
    if verify:
        got = contract.sha256_file(MODEL_PATH)
        if got != MODEL_SHA256:
            raise Refusal(['pin_mismatch'], {'file': 'models/kcbs-text-keys-v1.npz', 'sha256': got}, run_level=True)
    return gtk.TextModel.load(MODEL_PATH)


# ----------------------------------------------------------------------------------------------------------------
# margins and the two derived fields
# ----------------------------------------------------------------------------------------------------------------
def margin_passes(margin5):
    """margin5 >= ACCEPT_MARGIN, tested on the float32 value (the +inf of an idle group passes). A Python float is
    first rounded to float32, which is what the solver stores: float32(4.9999999) is 5.0, float32(4.999999) is not."""
    return bool(np.float32(margin5) >= np.float32(accept_margin()))


def rescue_rule(choice, alt_choice, margin5):
    """rescue = 1 iff choice == -1 and alt_choice >= 1 and margin5 >= ACCEPT_MARGIN on the float32 value (3.6 item 4).
    Scalars give an int, arrays a uint8 array."""
    c = np.asarray(choice)
    a = np.asarray(alt_choice)
    m = np.asarray(margin5, dtype=np.float32)
    r = ((c == -1) & (a >= 1) & (m >= np.float32(accept_margin()))).astype(np.uint8)
    return r if r.ndim else int(r)


def choice_hist(choice, alt_choice):
    """The 7 entries of 5.5: the offline first passing candidate 0..5, then none (-1) last. A group with choice 0 has
    entry 0; a group with choice -1 has its alt_choice (1..5) or none."""
    hist = [0] * HIST_ENTRIES
    for c, a in zip(np.asarray(choice).tolist(), np.asarray(alt_choice).tolist()):
        if c == 0:
            hist[0] += 1
        elif c == -1 and 1 <= a <= 5:
            hist[a] += 1
        elif c == -1:
            hist[HIST_ENTRIES - 1] += 1
        else:
            raise ValueError('choice %r is not 0 or -1' % (c,))
    return hist


# ----------------------------------------------------------------------------------------------------------------
# the decision for one group
# ----------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class GroupKey:
    """The record of 3.4 item 4 for one group. margin5 and margin8 are the float32 values solve_and_audit stores;
    margin5_f64 is the solver's own float64 minimum (kept so check C9 can count float32/float64 differences); flags
    holds (candidate index, flag count) for every audited candidate in audit order; ncands is the candidate count."""
    counter: object
    ks: bytes
    accepted: bool
    choice: int
    alt_choice: int
    rescue: int
    margin5: np.float32
    margin8: np.float32
    margin5_f64: float
    prov: str
    prev_used: bool
    t_complete_ns: object
    flags: tuple
    ncands: int


def _ks16(x):
    if isinstance(x, str):
        b = bytes.fromhex(x)
    elif isinstance(x, (bytes, bytearray)):
        b = bytes(x)
    else:
        b = np.asarray(x, np.uint8).tobytes()
    if len(b) != 16:
        raise ValueError('a candidate key has 16 bytes, got %d' % len(b))
    return np.frombuffer(b, np.uint8).copy()


def candidates_of(R2):
    """cands = [R2['ks']] + the alternatives in rank order; never more than six."""
    cands = [_ks16(R2['ks'])] + [_ks16(a['ks']) for a in R2['alternatives']]
    if len(cands) > MAX_CANDIDATES:
        raise AssertionError('rule LA: %d candidates, at most %d exist' % (len(cands), MAX_CANDIDATES))
    return cands


def audit_candidate(du3, cand, role0_flags=None, decoder=None):
    """Flag count of ONE candidate in ONE isolated call of the role-0 audit: one item, so the decoder state is fresh.
    role0_flags None means the real audit with the TRACED decoder."""
    if role0_flags is None:
        role0_flags, default_decoder = real_audit()
        if decoder is None:
            decoder = default_decoder
    items = [(du3, cand, np.ones(3, bool))]
    out = role0_flags(items, decoder) if decoder is not None else role0_flags(items)
    if len(out) != 1:
        raise AssertionError('the role-0 audit returned %d flags for one item' % len(out))
    return int(out[0])


def decide_group(R2, du3, *, role0_flags=None, decoder=None, prev_used=False, counter=None, t_complete_ns=None):
    """Rule LA for one group. R2 = the solver's result for the merged units du3 (3 x 716 uint8)."""
    du3 = np.ascontiguousarray(du3, dtype=np.uint8)
    if du3.shape != (3, contract.DU_BYTES):
        raise ValueError('du3 must be 3 x %d bytes, got %r' % (contract.DU_BYTES, du3.shape))
    cands = candidates_of(R2)
    f0 = audit_candidate(du3, cands[0], role0_flags, decoder)
    flags = [(0, f0)]
    choice = 0 if f0 == 0 else -1
    alt_choice = -1
    if choice == -1:
        for j in range(1, len(cands)):
            fj = audit_candidate(du3, cands[j], role0_flags, decoder)
            flags.append((j, fj))
            if fj == 0:
                alt_choice = j
                break
    cm = [float(x) for x in R2['column_margin']]
    if len(cm) < 6:
        raise ValueError('column_margin needs at least six entries')
    margin5_f64 = min(cm[:6])
    margin5 = np.float32(margin5_f64)
    margin8 = np.float32(R2['margin'])
    prov = str(R2['provenance'])
    accepted = bool(choice == 0 and (margin_passes(margin5) or prov == 'idle'))
    rescue = rescue_rule(choice, alt_choice, margin5)
    return GroupKey(counter=counter, ks=cands[0].tobytes(), accepted=accepted, choice=choice, alt_choice=alt_choice,
                    rescue=rescue, margin5=margin5, margin8=margin8, margin5_f64=margin5_f64, prov=prov,
                    prev_used=bool(prev_used), t_complete_ns=t_complete_ns, flags=tuple(flags), ncands=len(cands))


def solve_top(du3, model, prev_unit=None):
    """Pass-2 solve of 3.4 item 2: solve_group(tails, model, present=ones(3), alternatives=6, prev_unit=prev_unit)."""
    gtk = frozen_module()
    du3 = np.asarray(du3, np.uint8)
    return gtk.solve_group(du3[:, 698:714], model, present=np.ones(3, bool), alternatives=MAX_CANDIDATES,
                           prev_unit=prev_unit)


def pass1_prev_unit(du3, model):
    """prev_unit(g) of 3.5, the hint group g gives to g + 1: the last plaintext unit (index 7) of phase 2 under the
    best key of pass-1 (solve_group with NO context, never chained)."""
    gtk = frozen_module()
    tails = np.asarray(du3, np.uint8)[:, 698:714]
    r1 = gtk.solve_group(tails, model, present=np.ones(3, bool), alternatives=MAX_CANDIDATES)
    return int(gtk.units_of(tails ^ r1['ks'])[2, gtk.NUNITS - 1])


def key_group(du3, model, prev_unit=None, *, role0_flags=None, decoder=None, counter=None, t_complete_ns=None):
    """Pass-2 solve and rule LA for one group of merged units: the keyed group record of 3.4 items 2 to 4."""
    r2 = solve_top(du3, model, prev_unit)
    return decide_group(r2, du3, role0_flags=role0_flags, decoder=decoder, prev_used=prev_unit is not None,
                        counter=counter, t_complete_ns=t_complete_ns)


# ----------------------------------------------------------------------------------------------------------------
# keys_<kHz>.npz: writer
# ----------------------------------------------------------------------------------------------------------------
def build_keys_arrays(records):
    """The arrays of keys_<kHz>.npz (6.2) from GroupKey records of the complete_in groups, ascending counter.

    The writer refuses what rule LA cannot produce: a counter order that is not strictly ascending, a choice outside
    {0, -1}, an alt_choice outside {-1, 1..5} or set on a choice-0 group (its alternatives are never audited), an
    accepted flag that is not (choice == 0 and margin5 >= ACCEPT_MARGIN), a rescue that is not the rule."""
    recs = list(records)
    n = len(recs)
    counters = np.array([r.counter for r in recs], dtype=np.int64).reshape(n)
    if n and (counters[0] < 0 or counters[-1] >= 1 << 32 or np.any(np.diff(counters) <= 0)):
        raise ValueError('keys rows must have strictly ascending counters within uint32')
    ks = np.zeros((n, 16), np.uint8)
    for i, r in enumerate(recs):
        ks[i] = _ks16(r.ks)
    accepted = np.array([bool(r.accepted) for r in recs], dtype=bool).reshape(n)
    margin5 = np.array([r.margin5 for r in recs], dtype=np.float32).reshape(n)
    margin8 = np.array([r.margin8 for r in recs], dtype=np.float32).reshape(n)
    choice = np.array([r.choice for r in recs], dtype=np.int16).reshape(n)
    alt_choice = np.array([r.alt_choice for r in recs], dtype=np.int16).reshape(n)
    rescue = np.array([r.rescue for r in recs], dtype=np.uint8).reshape(n)
    t_complete = np.array([r.t_complete_ns for r in recs], dtype=np.int64).reshape(n)
    prev_used = np.array([bool(r.prev_used) for r in recs], dtype=bool).reshape(n)
    if np.any((choice != 0) & (choice != -1)):
        raise ValueError('choice is 0 or -1 only (rule LA)')
    if np.any((alt_choice != -1) & ((alt_choice < 1) | (alt_choice > 5))):
        raise ValueError('alt_choice is -1 or 1..5')
    if np.any((choice == 0) & (alt_choice != -1)):
        raise ValueError('alt_choice is only filled for a group with choice -1')
    thr = np.float32(accept_margin())
    if np.any(accepted != ((choice == 0) & (margin5 >= thr))):
        raise ValueError('accepted must equal (choice == 0 and margin5 >= ACCEPT_MARGIN)')
    if np.any(rescue != rescue_rule(choice, alt_choice, margin5)):
        raise ValueError('rescue must equal the rule of 3.6 item 4')
    arrays = dict(counters=counters.astype(np.uint32), ks=ks, accepted=accepted, margin5=margin5, margin8=margin8,
                  choice=choice, alt_choice=alt_choice, rescue=rescue, t_complete_ns=t_complete, prev_used=prev_used)
    return {name: arrays[name] for name, _ in contract.KEYS_FIELDS}


def write_keys_npz(path, records):
    """Write keys_<kHz>.npz deterministically; returns its sha256."""
    arrays = build_keys_arrays(records)
    detnpz.write_npz(path, arrays)
    return contract.sha256_file(path)


# ----------------------------------------------------------------------------------------------------------------
# keys_<kHz>.npz: reader (what a consumer does)
# ----------------------------------------------------------------------------------------------------------------
class KeysTable:
    """keys_<kHz>.npz after the casts of 6.2: counters int64, margins float64 (an exact widening of the float32 value;
    margin5_f32 and margin8_f32 keep the stored float32 arrays and margin >= 5.0 is tested on them), choice and
    alt_choice int16, rescue the STORED uint8 field (it is the count), rescue_rule the recomputed rule, anomalies a dict
    {name: [counters]} (rescue_field_mismatch: stored differs from the rule; the stored field stays the count)."""
    __slots__ = ('n', 'counters', 'ks', 'accepted', 'margin5', 'margin8', 'margin5_f32', 'margin8_f32', 'choice',
                 'alt_choice', 'rescue', 'rescue_rule', 't_complete_ns', 'prev_used', 'anomalies')

    def accepted_counters(self):
        return self.counters[self.accepted].tolist()

    def rescue_counters(self):
        return self.counters[self.rescue.astype(bool)].tolist()


def _legacy_rows(data):
    """Counters of the rows that make a keys file a legacy batch-format file: choice > 0 (the batch meaning, the rank
    of the accepted candidate) or accepted true with choice -1 (rule LA cannot write that; ROLE1-TRUTH-SPEC 1.2)."""
    if 'choice' not in data:
        return []
    choice = np.asarray(data['choice']).astype(np.int64)
    bad = choice > 0
    if 'accepted' in data and np.asarray(data['accepted']).shape == choice.shape:
        bad = bad | (np.asarray(data['accepted']).astype(bool) & (choice == -1))
    if 'counters' in data and np.asarray(data['counters']).shape == choice.shape:
        return np.asarray(data['counters']).astype(np.int64)[bad].tolist()
    return np.flatnonzero(bad).tolist()


def read_keys_npz(path):
    """Read keys_<kHz>.npz as a consumer must (6.2): casts, the refusals, the anomaly.

    Refusal (reasons, block-level NOT MEASURED): legacy_choice (a row with choice > 0, a batch-format file, counted
    nowhere; or accepted true with choice -1) and margin8_missing. Anything else wrong with the file (a missing
    field, a dtype or shape other than 6.2 writes, counters not strictly ascending, choice below -1, an alt_choice
    outside {-1, 1..5}, a NaN margin) is a ValueError: the spec names no refusal for it."""
    with np.load(path, allow_pickle=False) as z:
        data = {name: z[name] for name in z.files}
    reasons = []
    detail = {}
    legacy = _legacy_rows(data)
    if legacy:
        reasons.append('legacy_choice')
        detail['legacy_choice_rows'] = len(legacy)
        detail['legacy_choice_counters'] = [int(c) for c in legacy[:20]]
    if 'margin8' not in data:
        reasons.append('margin8_missing')
    if reasons:
        raise Refusal(reasons, detail)
    for name, dtype in contract.KEYS_FIELDS:
        if name not in data:
            raise ValueError('keys file lacks the field %s' % name)
        if data[name].dtype != np.dtype(dtype):
            raise ValueError('keys field %s has dtype %s, 6.2 writes %s' % (name, data[name].dtype, dtype))
    n = data['counters'].shape[0]
    for name, _ in contract.KEYS_FIELDS:
        want = (n, 16) if name == 'ks' else (n,)
        if data[name].shape != want:
            raise ValueError('keys field %s has shape %r, expected %r' % (name, data[name].shape, want))
    t = KeysTable()
    t.n = n
    t.counters = data['counters'].astype(np.int64)
    if n and np.any(np.diff(t.counters) <= 0):
        raise ValueError('keys counters are not strictly ascending')
    t.ks = data['ks']
    t.accepted = data['accepted']
    t.margin5_f32 = data['margin5']
    t.margin8_f32 = data['margin8']
    if np.any(np.isnan(t.margin5_f32)) or np.any(np.isnan(t.margin8_f32)):
        raise ValueError('a margin is NaN')
    t.margin5 = t.margin5_f32.astype(np.float64)
    t.margin8 = t.margin8_f32.astype(np.float64)
    t.choice = data['choice']
    t.alt_choice = data['alt_choice']
    if np.any(t.choice < -1):
        raise ValueError('choice below -1')
    if np.any((t.alt_choice != -1) & ((t.alt_choice < 1) | (t.alt_choice > 5))):
        raise ValueError('alt_choice outside {-1, 1..5}')
    t.rescue = data['rescue']
    t.t_complete_ns = data['t_complete_ns']
    t.prev_used = data['prev_used']
    t.rescue_rule = rescue_rule(t.choice, t.alt_choice, t.margin5_f32)
    differs = t.rescue != t.rescue_rule
    t.anomalies = {}
    if differs.any():
        t.anomalies['rescue_field_mismatch'] = t.counters[differs].tolist()
    return t
