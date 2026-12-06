"""The M8 gate wrapper of the shipped receiver (ANALYSIS-SPEC 3.12, LISTEN-SESSION-SPEC 3.5 and 4.2 item 3, contract C-3).

Protocol section 7 requires the full eight-column margin wherever role-1 bytes are used. The pinned receiver
(scripts/keyed_listen.py keyed_timeline, examples/dec04/scheduler/scheduler.py schedule) fills role-1 slots with ks[11..15] in
every accepted group and builds the role-2 and role-3 solved words on top of that fill word; it does not read margin8.
Conformance is this NEW module, a post-filter on the output of the pinned scheduler. No pinned file is edited, imported
names are used read-only, and listener v3 is untouched: v3 receives the same interface (a key and an accepted flag per
group); this module only withholds slots after the fact.

Rule RF (ANALYSIS-SPEC 3.12, pending decision X3): role-1 fill with ks[11..15] only in groups that are accepted AND have
margin8 >= ACCEPT_MARGIN (5.0, read from the frozen scripts/group_text_keys.py at run time and required to be 5.0), or idle
provenance (margin +inf by the module convention): the group is M8-usable (M8HI plus idle, contract C-4). In every other
accepted group (M8LO) every role-1 FILL slot AND every role-2 and role-3 SOLVED slot of the pinned scheduler's output becomes
CONCEAL (keep cleared). Role 0, exact on ks[0..10], is never touched; a group that is not accepted is never touched (the
pinned scheduler already conceals all its slots); an M8-usable group is passed through slot by slot, byte for byte.

Rule LA (ANALYSIS-SPEC 3.6, pending decision A14): acceptance is decided by the replay (top candidate only, isolated per-candidate
role-0 audit, margin5 >= 5.0, no alternative fallback). This module takes `accepted` from the replay and never recomputes
it; it never reads alt_choice or rescue (a rescue group is not accepted and stays concealed). Optional consistency inputs
(choice, margin5) are only compared with `accepted`: a keys row with choice > 0 (legacy batch format) is refused
(legacy_choice), as is an accepted group whose top candidate did not pass (choice -1) or whose margin5 is below 5.0 without
idle provenance.

Other refusals: a keyed group of the schedule with no row in the replay (keyed_group_not_in_replay), a keyed flag that differs
from the replay's accepted flag (accepted_mismatch), a NaN margin8 of an accepted group (margin8_not_a_number), a keys file
without margin8 (margin8_missing), a pinned module that is not the pinned file (pinned_module_shadowed), an ACCEPT_MARGIN that
is not 5.0 (constants_mismatch). Decision rows that are not exactly one per slot in slot order, and a kept role-1, 2 or 3
slot of an M8LO group of a kind rule RF does not name, raise ValueError rather than pass a frame unexamined.

Report counters (LISTEN-SESSION-SPEC 4.2 item 4): S1_m8hi, S1_idle, S1_m8lo and m8lo_counters (the strata of the keyed groups of
the schedule), m8lo_removed_fill and m8lo_removed_solved ({2: n, 3: n}) (what this call concealed) and fill_m8lo: the number of
role-1 slots of the M8LO groups of the schedule whose mode class is ACELP or INACTIVE (frame_policy.is_acelp_class; the count that
LISTEN-SESSION-SPEC 6.3 defines for fill_slots, taken over the M8LO groups). It is read from the mode_class column alone, so it is
what the ungated receiver would have filled whether or not this call removed anything (a re-wrap of an already gated schedule has
m8lo_removed_fill 0 and the same fill_m8lo); in a group the pinned receiver keys it equals the number of role-1 FILL slots of the
ungated schedule. The per-excerpt and per-programme figures of the reports are the generator's, counted over its windows.

What an M8LO group looks like in the output: its role-0 words (EXACT, ks[0..10] only) are untouched and every other slot,
role 1, 2 and 3, has keep False and a zero 33-byte frame (the frame the pinned keyed_timeline gives an unaccepted group), so no
byte derived from the withheld ks[11..15] stays anywhere in the group's slots, concealed by this module or already concealed
by the pinned policy (the pinned scheduler leaves the role-1 plaintext of an accepted group in the frame of a slot it
conceals). The stream writer (group_key_audit.write_g192) ignores the frame of a slot with keep False, so the zeroing changes no
emitted bit. A slot this module conceals gets treatment 'conceal' and the reason 'm8lo_role1_fill', 'm8lo_role2_solved' or
'm8lo_role3_solved' (a function of the role only); a slot the pinned policy had already concealed keeps its own reason, which
is part of the solver's log and may depend on what the solver found. The evidence columns of a row (lsf_solved, v1_pass,
v3_conf, gain_solved) are that log too and are not decisions; they are not edited. The decision of a slot is its keep flag,
its treatment and, if kept, its frame.

Interpreters: the module needs numpy only; the pinned frame_policy, scheduler and group_text_keys are imported on first use
(never at import time) from the repository the module lives in. Importing this module has no side effects.
"""
import hashlib
import importlib
import sys
from collections import namedtuple
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / 'scripts'
SCHEDULER_DIR = REPO_ROOT / 'examples' / 'dec04' / 'scheduler'

MODULE_NAME = 'receiver_m8'
RULES = ('RF', 'LA')
RECEIVER_DATE = '2026-12-05'
# The sentence a report prints while the wrapper is not in use (ANALYSIS-SPEC 3.12, ROLE1-TRUTH-SPEC 1.5).
AS_BUILT_SENTENCE = 'receiver as built: role-1 fill not gated on margin8'

# The decision-row columns of the pinned scheduler (scheduler.COLUMNS; a test compares the two).
ROW_COLUMNS = ('slot', 't_s', 'counter', 'role', 'mode', 'mode_class', 'received', 'keyed', 'live',
               'lsf_solved', 'v1_pass', 'v3_conf', 'gain_solved', 'treatment', 'reason')

# Reasons of a concealed slot.
REASON_FILL = 'm8lo_role1_fill'
REASON_SOLVED = {2: 'm8lo_role2_solved', 3: 'm8lo_role3_solved'}

HI, LO, IDLE = 'M8HI', 'M8LO', 'idle'

Wrapped = namedtuple('Wrapped', 'frames keep rows report')


class WrapperRefusal(Exception):
    """A named refusal of this module. reasons: the reason ids (strings); detail: a JSON-able dict."""

    def __init__(self, reasons, detail=None):
        if isinstance(reasons, str):
            reasons = [reasons]
        self.reasons = list(reasons)
        self.detail = dict(detail or {})
        text = ','.join(self.reasons)
        if self.detail:
            text += ' ' + repr(sorted(self.detail.items()))
        super().__init__(text)

    @property
    def reason(self):
        return self.reasons[0]


# ----------------------------------------------------------------------------------------------------------------
# the pinned modules, imported on first use and used read-only
# ----------------------------------------------------------------------------------------------------------------
_cache = {}


def _import_pinned(name, directory):
    """Import <directory>/<name>.py by its plain name (the pinned scheduler imports its siblings that way), putting the
    directory first on sys.path as the pinned scheduler does, and refuse a module of that name that is not that file."""
    mod = sys.modules.get(name)
    if mod is None:
        if str(directory) not in sys.path:
            sys.path.insert(0, str(directory))
        mod = importlib.import_module(name)
    where = getattr(mod, '__file__', None)
    if where is None or Path(where).resolve().parent != Path(directory).resolve():
        raise WrapperRefusal('pinned_module_shadowed', {'module': name, 'file': str(where)})
    return mod


def accept_margin():
    """ACCEPT_MARGIN as read from the frozen scripts/group_text_keys.py at run time; it must be 5.0 (ANALYSIS-SPEC 0.1)."""
    v = _cache.get('accept_margin')
    if v is None:
        gtk = _import_pinned('group_text_keys', SCRIPTS_DIR)
        v = float(gtk.ACCEPT_MARGIN)
        if v != 5.0:
            raise WrapperRefusal('constants_mismatch', {'ACCEPT_MARGIN': v})
        _cache['accept_margin'] = v
    return v


def treatments():
    """(FILL, SOLVED, CONCEAL) as the pinned examples/dec04/scheduler/frame_policy.py names them."""
    t = _cache.get('treatments')
    if t is None:
        fp = _import_pinned('frame_policy', SCHEDULER_DIR)
        t = (fp.FILL, fp.SOLVED, fp.CONCEAL)
        _cache['treatments'] = t
    return t


def acelp_classes():
    """The mode classes of the ACELP-coded slots, (ACELP, INACTIVE), as the pinned frame_policy.mode_class names them (the
    classes frame_policy.is_acelp_class accepts, 0x50-0x9F)."""
    t = _cache.get('acelp_classes')
    if t is None:
        fp = _import_pinned('frame_policy', SCHEDULER_DIR)
        t = (fp.ACELP, fp.INACTIVE)
        _cache['acelp_classes'] = t
    return t


def module_sha256():
    """sha256 of this file (what the freeze pin script pins; nothing here stores it)."""
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


# ----------------------------------------------------------------------------------------------------------------
# the strata
# ----------------------------------------------------------------------------------------------------------------
def margin_passes(margin8):
    """margin8 >= ACCEPT_MARGIN on the float32 value (the +inf of an idle group passes). A float64 is first rounded to
    float32, which is the value the solver stores: float32(4.999999523162842) < 5.0, float32(4.9999999) is 5.0."""
    return bool(np.float32(margin8) >= np.float32(accept_margin()))


def stratum(accepted, margin8, prov=None):
    """The margin stratum of one group (ANALYSIS-SPEC 4.2): None for a group that is not accepted; 'idle' for idle
    provenance (prov == 'idle', or, when prov is not given, margin8 == +inf, the module convention for the stored
    field); 'M8HI' for margin8 >= ACCEPT_MARGIN on the float32 value; 'M8LO' otherwise. A NaN margin8 of an accepted
    group is refused (margin8_not_a_number)."""
    if not accepted:
        return None
    m = np.float32(margin8)
    if np.isnan(m):
        raise WrapperRefusal('margin8_not_a_number')
    if prov is None:
        if np.isposinf(m):
            return IDLE
    elif prov == 'idle':
        return IDLE
    return HI if margin_passes(m) else LO


def m8_usable(accepted, margin8, prov=None):
    """M8-usable = M8HI plus idle (contract C-4): the groups whose role-1 bytes may be used."""
    return stratum(accepted, margin8, prov) in (HI, IDLE)


class GroupFacts:
    """The replay facts the wrapper reads, one row per counter of the replay's keys file (rows exist only for complete_in
    groups; a counter without a row is not accepted, the padding rule of LISTEN-SESSION-SPEC 4.1).

    counters  ascending distinct counters (cast to int64)
    accepted  the replay's accepted flag (rule LA); never recomputed
    margin8   the float32 margin over all eight columns (+inf for idle provenance); cast to float32, so the 5.0 test
              is made on the stored float32 value
    prov      optional text per row ('idle' marks idle provenance); without it idle means margin8 == +inf
    choice    optional, compared with accepted only (rule LA consistency)
    margin5   optional, compared with accepted only (rule LA consistency)
    alt_choice and rescue are not accepted by this class: the wrapper never reads them."""
    __slots__ = ('counters', 'accepted', 'margin8', 'prov', 'choice', 'margin5', '_index')

    def __init__(self, counters, accepted, margin8, prov=None, choice=None, margin5=None):
        c = np.asarray(counters).astype(np.int64).reshape(-1)
        n = c.shape[0]
        if n and (np.diff(c) <= 0).any():
            raise ValueError('counters must be strictly ascending')
        self.counters = c
        self.accepted = np.asarray(accepted, dtype=bool).reshape(-1)
        self.margin8 = np.asarray(margin8, dtype=np.float32).reshape(-1)
        self.prov = None if prov is None else tuple(str(p) for p in prov)
        self.choice = None if choice is None else np.asarray(choice).astype(np.int64).reshape(-1)
        self.margin5 = None if margin5 is None else np.asarray(margin5, dtype=np.float32).reshape(-1)
        for name in ('accepted', 'margin8', 'choice', 'margin5'):
            v = getattr(self, name)
            if v is not None and v.shape[0] != n:
                raise ValueError('%s has %d rows, counters has %d' % (name, v.shape[0], n))
        if self.prov is not None and len(self.prov) != n:
            raise ValueError('prov has %d rows, counters has %d' % (len(self.prov), n))
        self._index = {int(x): i for i, x in enumerate(c.tolist())}

    def lookup(self, counter):
        """Row index of a counter, or None (a counter without a keys row: not accepted)."""
        return self._index.get(int(counter))

    def stratum_of(self, counter):
        i = self.lookup(counter)
        if i is None:
            return None
        return stratum(bool(self.accepted[i]), self.margin8[i], None if self.prov is None else self.prov[i])

    def check_la(self):
        """Rule LA consistency of the optional inputs (the acceptance itself is never recomputed): a row with choice > 0
        is the legacy batch format (legacy_choice); an accepted row must have choice 0; an accepted non-idle row must have
        margin5 >= ACCEPT_MARGIN on the float32 value. Raises WrapperRefusal naming the counters."""
        if self.choice is not None:
            legacy = [int(c) for c, ch in zip(self.counters.tolist(), self.choice.tolist()) if ch > 0]
            if legacy:
                raise WrapperRefusal('legacy_choice', {'counters': legacy[:20], 'n': len(legacy)})
            bad = [int(c) for c, a, ch in zip(self.counters.tolist(), self.accepted.tolist(), self.choice.tolist())
                   if a and ch != 0]
            if bad:
                raise WrapperRefusal('accepted_without_top_audit', {'counters': bad[:20], 'n': len(bad)})
        if self.margin5 is not None:
            bad = []
            for i, c in enumerate(self.counters.tolist()):
                if not self.accepted[i]:
                    continue
                prov = None if self.prov is None else self.prov[i]
                if stratum(True, self.margin8[i], prov) == IDLE:
                    continue
                if not margin_passes(self.margin5[i]):
                    bad.append(int(c))
            if bad:
                raise WrapperRefusal('accepted_below_margin5', {'counters': bad[:20], 'n': len(bad)})


def facts_from_keys_npz(path, prov=None):
    """GroupFacts from a keys_<kHz>.npz of ANALYSIS-SPEC 6.2 (fields counters, accepted, margin8; choice and margin5 are
    read when present). A file without margin8 is refused (margin8_missing). The file is opened read-only."""
    with np.load(path) as z:
        names = set(z.files)
        for need in ('counters', 'accepted'):
            if need not in names:
                raise WrapperRefusal('missing_field_' + need, {'file': Path(path).name})
        if 'margin8' not in names:
            raise WrapperRefusal('margin8_missing', {'file': Path(path).name})
        return GroupFacts(z['counters'], z['accepted'], z['margin8'], prov=prov,
                          choice=z['choice'] if 'choice' in names else None,
                          margin5=z['margin5'] if 'margin5' in names else None)


# ----------------------------------------------------------------------------------------------------------------
# the post-filter
# ----------------------------------------------------------------------------------------------------------------
def _columns_index(columns):
    ix = {name: i for i, name in enumerate(columns)}
    for need in ('slot', 'counter', 'role', 'mode_class', 'keyed', 'treatment', 'reason'):
        if need not in ix:
            raise ValueError('row columns lack %r' % need)
    return ix


def group_strata(rows, facts, columns=ROW_COLUMNS):
    """{counter: stratum} of every counter of the decision rows whose `keyed` flag is set, after checking it against the
    replay: a counter whose keyed flag differs from the replay's accepted flag, a keyed counter without a replay row
    (keyed_group_not_in_replay) and rows of one counter that disagree on keyed are refused. A counter that is not keyed
    maps to None and must not be accepted in the replay. Returns (strata of keyed counters, set of all counters seen)."""
    ix = _columns_index(columns)
    ci, ki = ix['counter'], ix['keyed']
    keyed = {}
    for r in rows:
        c, k = int(r[ci]), bool(r[ki])
        if keyed.setdefault(c, k) != k:
            raise ValueError('the rows of counter %d disagree on the keyed flag' % c)
    strata = {}
    mismatch, missing = [], []
    for c, k in keyed.items():
        i = facts.lookup(c)
        if k and i is None:
            missing.append(c)
            continue
        replay_accepted = False if i is None else bool(facts.accepted[i])
        if replay_accepted != k:
            mismatch.append(c)
            continue
        if k:
            strata[c] = facts.stratum_of(c)
    if missing:
        raise WrapperRefusal('keyed_group_not_in_replay', {'counters': sorted(missing)[:20], 'n': len(missing)})
    if mismatch:
        raise WrapperRefusal('accepted_mismatch', {'counters': sorted(mismatch)[:20], 'n': len(mismatch)})
    return strata, set(keyed)


def wrap_schedule(frames, keep, rows, facts, columns=ROW_COLUMNS):
    """Apply rule RF to the output (frames, keep, rows) of examples/dec04/scheduler/scheduler.py schedule().

    frames (n, 33) uint8, keep (n,) bool, rows: one tuple per slot with the columns `columns` (the pinned
    scheduler.COLUMNS); facts: a GroupFacts of the replay. Returns Wrapped(frames, keep, rows, report) with new arrays and
    new row tuples; the inputs are not modified. See the module docstring for what is changed and what never is."""
    FILL, SOLVED, CONCEAL = treatments()
    acelp = acelp_classes()
    ix = _columns_index(columns)
    facts.check_la()
    keep_in = np.asarray(keep, dtype=bool)
    frames_in = np.asarray(frames)
    if frames_in.ndim != 2 or frames_in.shape[0] != keep_in.shape[0]:
        raise ValueError('frames %r and keep %r do not match' % (frames_in.shape, keep_in.shape))
    strata, _ = group_strata(rows, facts, columns)
    slots = [int(r[ix['slot']]) for r in rows]
    if slots != list(range(keep_in.shape[0])):
        # rule RF is applied through the rows; a slot without its row (or a repeated one) could keep a frame unexamined
        raise ValueError('the rows are not one per slot in slot order (%d rows, %d slots)' % (len(slots), keep_in.shape[0]))
    out_keep = keep_in.copy()
    out_frames = frames_in.copy()
    n_slot, ci, ri, ti, wi, mi = ix['slot'], ix['counter'], ix['role'], ix['treatment'], ix['reason'], ix['mode_class']
    out_rows = []
    fill_m8lo = 0
    removed_fill = 0
    removed_solved = {2: 0, 3: 0}
    cut_by = {}
    for r in rows:
        c = int(r[ci])
        role = int(r[ri])
        t = r[ti]
        if strata.get(c) == LO and role != 0:
            n = int(r[n_slot])
            if role == 1 and r[mi] in acelp:
                fill_m8lo += 1
            if (role == 1 and t == FILL) or (role in (2, 3) and t == SOLVED):
                if not out_keep[n]:
                    raise ValueError('slot %d of counter %d is %s but not kept' % (n, c, t))
                key = 'role%d:%s:%s' % (role, t, r[wi])
                cut_by[key] = cut_by.get(key, 0) + 1
                if role == 1:
                    removed_fill += 1
                    new_reason = REASON_FILL
                else:
                    removed_solved[role] += 1
                    new_reason = REASON_SOLVED[role]
                new = list(r)
                new[ti] = CONCEAL
                new[wi] = new_reason
                out_rows.append(tuple(new))
            else:
                if out_keep[n]:
                    raise ValueError('slot %d of counter %d (role %d) is kept with treatment %r, which rule RF does not know'
                                     % (n, c, role, t))
                out_rows.append(r if isinstance(r, tuple) else tuple(r))
            out_keep[n] = False
            out_frames[n] = 0
        else:
            out_rows.append(r if isinstance(r, tuple) else tuple(r))
    report = dict(
        module=MODULE_NAME, rules=list(RULES), receiver_date=RECEIVER_DATE, accept_margin=accept_margin(),
        S1_m8hi=sum(1 for s in strata.values() if s == HI),
        S1_idle=sum(1 for s in strata.values() if s == IDLE),
        S1_m8lo=sum(1 for s in strata.values() if s == LO),
        m8lo_counters=sorted(c for c, s in strata.items() if s == LO), fill_m8lo=fill_m8lo,
        m8lo_removed_fill=removed_fill, m8lo_removed_solved=removed_solved,
        slots_cut=sum(cut_by.values()), slots_cut_by=dict(sorted(cut_by.items())))
    return Wrapped(out_frames, out_keep, out_rows, report)


def schedule_wrapped(K, cfg, facts, lsf=None, pitch=None, gain=None):
    """The shipped arm in one call: the pinned scheduler.schedule(K, cfg, lsf, pitch, gain) followed by wrap_schedule."""
    sc = _import_pinned('scheduler', SCHEDULER_DIR)
    frames, keep, rows = sc.schedule(K, cfg, lsf, pitch, gain)
    return wrap_schedule(frames, keep, rows, facts, columns=tuple(sc.COLUMNS))
