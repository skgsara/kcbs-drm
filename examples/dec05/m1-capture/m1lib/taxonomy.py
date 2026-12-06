"""Group status taxonomy of ANALYSIS-SPEC 4.2: statuses S1..S7, the sub-counts that are not statuses, covered(c) and the
late layer of 3.9, one status per counter on air.

Evaluated top to bottom, first match wins (held(c) = the phases with a merged_any unit; conflict-dropped units are not held):
  S1 keyed_in_time        complete_in and accepted
  S2 received_unkeyed     complete_in and not accepted
  S3 late_keyed           all three held, not complete_in, offline accepted      (reported only, never in N1, N2, N3)
  S4 late_unkeyed         all three held, not complete_in, offline not accepted
  S5 partial              1 or 2 phases held
  S6 missing_recorded     nothing held and covered(c)
  S7 missing_unrecorded   nothing held and not covered(c)
Sub-counts (not statuses): S1_m8hi (S1, margin_all8 >= ACCEPT_MARGIN, provenance not idle), S1_idle (S1, idle provenance:
accepted without a margin, never merged into M8HI or M8LO), S1_m8lo = S1 - S1_m8hi - S1_idle, S1_m8 = S1_m8hi + S1_idle
(M8-usable); in S2: audit_fail (choice = -1) and margin_fail (choice = 0 and margin5 < 5.0), rescue (S2, choice = -1, alt_choice
>= 1, margin5 >= 5.0; reported, never keyed); mixed_receiver = the complete_in groups that are not complete in time at any single
site alone (the merge's mixed_rx).

The key facts of a complete_in group come from the replay (m1lib/keys.py GroupKey records, or a keys file plus the prov column
of groups_<kHz>.csv); the offline acceptance of a late group (3.9) is an input too: this module never solves or audits anything.
The structural part (IN, LATE, S5, S6, S7) is m1lib.merge.structural_status, covered(c) is m1lib.clock.covered, both as built.
Input that contradicts the rules of 3.6 (an accepted flag that is not choice == 0 and margin5 >= 5.0 or idle, a choice outside {0,
-1}, a key fact for a group that is not complete_in, a late flag for a group that is not late) is a ValueError: it is a bug upstream,
not data. The stored rescue field is the count (step-2 spec issue 14); a stored rescue that differs from the rule of 3.6 item 4
is listed in the anomalies as rescue_field_mismatch and changes no status.

Importing this module has no side effects."""
from collections import namedtuple
from dataclasses import dataclass, field

import numpy as np

from m1lib import clock as clk
from m1lib import keys as keymod
from m1lib import merge as mg
from m1lib import words as wd
from m1lib.constants import RX_ORDER

STATUS_IDS = wd.STATUSES
STATUS_NAMES = {
    'S1': 'keyed_in_time', 'S2': 'received_unkeyed', 'S3': 'late_keyed', 'S4': 'late_unkeyed', 'S5': 'partial',
    'S6': 'missing_recorded', 'S7': 'missing_unrecorded'}
SITES = tuple(sorted(RX_ORDER, key=lambda s: RX_ORDER[s]))        # ('jl1edu', 'edo')
PROVENANCES = ('text', 'idle')


class PartitionError(AssertionError):
    """The statuses of a window do not partition its counters (a bug: the run stops, 6.6)."""


# ----------------------------------------------------------------------------------------------------------------
# key facts of a complete_in group
# ----------------------------------------------------------------------------------------------------------------
KeyFacts = namedtuple('KeyFacts', 'counter accepted choice alt_choice rescue margin5 margin8 prov prev_used')


def _f32(x, name, counter, idle):
    """A margin as the float32 the solver stores. None is the empty field of an idle group (+inf); NaN is refused; an
    infinite margin only belongs to an idle group."""
    if x is None:
        if not idle:
            raise ValueError('counter %s: %s is missing for a group of text provenance' % (counter, name))
        return np.float32(np.inf)
    v = np.float32(x)
    if np.isnan(v):
        raise ValueError('counter %s: %s is NaN' % (counter, name))
    if np.isinf(v) and not idle:
        raise ValueError('counter %s: %s is infinite for a group of text provenance' % (counter, name))
    return v


def make_facts(counter, accepted, choice, alt_choice, rescue, margin5, margin8, prov, prev_used=None):
    """A validated KeyFacts. margin5 and margin8 may be None (empty field) or +inf for an idle group."""
    counter = int(counter)
    if prov not in PROVENANCES:
        raise ValueError('counter %d: provenance %r is not text or idle' % (counter, prov))
    idle = prov == 'idle'
    choice, alt_choice, rescue = int(choice), int(alt_choice), int(rescue)
    if choice not in (0, -1):
        raise ValueError('counter %d: choice %d (rule LA writes 0 or -1 only)' % (counter, choice))
    if alt_choice != -1 and not 1 <= alt_choice <= 5:
        raise ValueError('counter %d: alt_choice %d is not -1 or 1..5' % (counter, alt_choice))
    if choice == 0 and alt_choice != -1:
        raise ValueError('counter %d: alt_choice is only filled for a group with choice -1' % counter)
    if rescue not in (0, 1):
        raise ValueError('counter %d: rescue %d is not 0 or 1' % (counter, rescue))
    m5, m8 = _f32(margin5, 'margin5', counter, idle), _f32(margin8, 'margin8', counter, idle)
    ok = bool(choice == 0 and (keymod.margin_passes(m5) or idle))
    if bool(accepted) != ok:
        raise ValueError('counter %d: accepted=%r contradicts rule LA (choice %d, margin5 %r, prov %s)'
                         % (counter, bool(accepted), choice, float(m5), prov))
    return KeyFacts(counter, bool(accepted), choice, alt_choice, rescue, m5, m8, prov,
                    None if prev_used is None else bool(prev_used))


def facts_from_group_keys(records):
    """{counter: KeyFacts} from m1lib.keys.GroupKey records (the in-memory output of the replay)."""
    out = {}
    for r in records:
        if int(r.counter) in out:
            raise ValueError('counter %d has two key records' % int(r.counter))
        out[int(r.counter)] = make_facts(r.counter, r.accepted, r.choice, r.alt_choice, r.rescue, r.margin5, r.margin8,
                                         r.prov, r.prev_used)
    return out


def facts_from_keys_table(table, prov_by_counter):
    """{counter: KeyFacts} from a KeysTable (keys.read_keys_npz) and the prov of each counter (the prov column of
    groups_<kHz>.csv: the keys file does not carry it). The stored rescue field is kept."""
    out = {}
    for i, c in enumerate(table.counters.tolist()):
        if c not in prov_by_counter:
            raise ValueError('counter %d has no provenance' % c)
        out[c] = make_facts(c, table.accepted[i], table.choice[i], table.alt_choice[i], table.rescue[i],
                            table.margin5_f32[i], table.margin8_f32[i], prov_by_counter[c], table.prev_used[i])
    return out


def margin8_stratum(f):
    """'idle' for idle provenance (its own row, never merged into a margin stratum), else 'm8hi' iff margin8 >=
    ACCEPT_MARGIN on the float32 value, else 'm8lo'."""
    if f.prov == 'idle':
        return 'idle'
    return 'm8hi' if keymod.margin_passes(f.margin8) else 'm8lo'


# ----------------------------------------------------------------------------------------------------------------
# one group
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class GroupClass:
    """The status of one counter on air and what the scorer needs of it.

    stratum: S1 only, 'm8hi' | 'idle' | 'm8lo'. s2_kind: S2 only, 'audit_fail' | 'margin_fail'. rescue: 0/1 (S2 audit_fail).
    matrix: (4, 4) [role][class] of the words the group contributes (S1..S4: the three merged units, S5: the held units, S6
    and S7: none); e8f7: its other_e8_f7 words. held_units: popcount of merged_any (N1_unit). in_time_units: units with a copy at
    or before the cutoff. site_complete: complete in time at that site alone (3.3). late_accepted: S3 True, S4 False, else None."""
    counter: int
    window: int
    status: str
    stratum: object
    s2_kind: object
    rescue: int
    mixed_rx: int
    covered: bool
    held_units: int
    in_time_units: int
    site_complete: dict
    late_accepted: object
    matrix: np.ndarray = field(repr=False)
    e8f7: int = 0


def _popcount3(mask):
    return bin(int(mask) & 7).count('1')


def _units_of(status, group):
    """The units that carry the words of a group of the given status: the merged_in bytes of an S1/S2 group (the bytes the key
    was solved from), the merged_any bytes of S3, S4 and S5 (held units only), none for S6 and S7."""
    if group is None:
        return []
    if status in ('S1', 'S2'):
        return [group.du_in[p] for p in mg.PHASES]
    if status in ('S3', 'S4', 'S5'):
        return [group.du_any[p] for p in mg.PHASES if p in group.du_any]
    return []


def status_of(group, facts, late_accepted, is_covered, counter):
    """(status, KeyFacts or None, late flag or None) of one counter: mg.structural_status then the acceptance split."""
    base = mg.structural_status(group, is_covered)
    if base == 'IN':
        if facts is None:
            raise ValueError('counter %d is complete_in but has no key facts' % counter)
        return ('S1' if facts.accepted else 'S2'), facts, None
    if base == 'LATE':
        if late_accepted is None:
            raise ValueError('counter %d is a late group (complete_any, not complete_in) but has no offline acceptance' % counter)
        return ('S3' if late_accepted else 'S4'), None, bool(late_accepted)
    return base, None, None


def classify_group(counter, group, facts, late_accepted, is_covered, with_words=True):
    """GroupClass of one counter. group: the merge.GroupMerge or None (no event at all); facts: KeyFacts of a complete_in group
    (else None); late_accepted: the offline acceptance of a late group (else None); is_covered: covered(c)."""
    counter = int(counter)
    status, f, late = status_of(group, facts, late_accepted, is_covered, counter)
    stratum = s2_kind = None
    rescue = 0
    if status == 'S1':
        stratum = margin8_stratum(f)
    elif status == 'S2':
        s2_kind = 'audit_fail' if f.choice == -1 else 'margin_fail'
        rescue = f.rescue
        if rescue and s2_kind != 'audit_fail':
            raise ValueError('counter %d: rescue on a group with choice 0' % counter)
    units = _units_of(status, group) if with_words else []
    matrix = wd.units_matrix(units) if units else np.zeros((wd.N_ROLES, wd.N_CLASSES), np.int64)
    e8f7 = sum(wd.unit_e8f7(u) for u in units) if status in ('S1', 'S2') else 0
    return GroupClass(
        counter=counter, window=clk.window_index(counter), status=status, stratum=stratum, s2_kind=s2_kind, rescue=int(rescue),
        mixed_rx=int(bool(group is not None and group.mixed_rx)), covered=bool(is_covered),
        held_units=0 if group is None else _popcount3(group.held),
        in_time_units=0 if group is None else _popcount3(group.in_time),
        site_complete={s: bool(group is not None and group.site_complete.get(s, False)) for s in SITES},
        late_accepted=late, matrix=matrix, e8f7=int(e8f7))


# ----------------------------------------------------------------------------------------------------------------
# a block
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class ClassifiedBlock:
    """windows: the clock.Window list; by_window: {window index: [GroupClass ascending counter]} for every window of the
    block (edge windows included), 250 each; anomalies: {name: [counters]}; outside: counters of the merge result that lie in
    no window of the block (counted, never scored)."""
    windows: list
    by_window: dict
    anomalies: dict
    outside: list


def classify_block(windows, merge_groups, facts, late_accepted, cells, with_words=True):
    """The status of every counter on air of every window of the block (all 250 per window, edge windows included).

    windows: clock.block_windows(B0, B1); merge_groups: MergeResult.groups ({counter: GroupMerge}); facts: {counter: KeyFacts}
    for exactly the complete_in groups; late_accepted: {counter: bool} for exactly the late groups (complete_any, not
    complete_in); cells: clock.CoverageCell list of the cells that count as recorded (an excluded cell is not passed). Raises
    ValueError for key facts or a late flag on a counter they do not belong to, or missing for one that needs them."""
    in_block = {}
    for w in windows:
        for c in clk.window_counters(w.index):
            in_block[c] = w.index
    complete_in = {c for c, g in merge_groups.items() if g.complete_in and c in in_block}
    late = {c for c, g in merge_groups.items() if g.complete_any and not g.complete_in and c in in_block}
    stray = sorted(set(facts) - complete_in)
    if stray:
        raise ValueError('key facts for counters that are not complete_in groups of the block: %s' % stray[:10])
    stray = sorted(set(late_accepted) - late)
    if stray:
        raise ValueError('offline acceptance for counters that are not late groups of the block: %s' % stray[:10])
    outside = sorted(c for c in merge_groups if c not in in_block)
    counters = sorted(in_block)
    cov = dict(zip(counters, clk.covered_mask(counters, cells).tolist())) if counters else {}
    by_window = {w.index: [] for w in windows}
    anomalies = {}
    for c in counters:
        f = facts.get(c)
        cls = classify_group(c, merge_groups.get(c), f, late_accepted.get(c), cov[c], with_words)
        by_window[in_block[c]].append(cls)
        if f is not None and f.rescue != keymod.rescue_rule(f.choice, f.alt_choice, f.margin5):
            anomalies.setdefault('rescue_field_mismatch', []).append(c)
    for w in windows:
        check_partition(by_window[w.index], len(clk.window_counters(w.index)))
    return ClassifiedBlock(list(windows), by_window, anomalies, outside)


def check_partition(classes, expected):
    """The statuses partition the counters of a window: every counter once and exactly one status each, `expected` counters
    (250 for a real window). Raises PartitionError."""
    if len(classes) != expected:
        raise PartitionError('%d groups classified, %d counters on air' % (len(classes), expected))
    seen = set()
    for g in classes:
        if g.counter in seen:
            raise PartitionError('counter %d classified twice' % g.counter)
        seen.add(g.counter)
        if g.status not in STATUS_IDS:
            raise PartitionError('counter %d has status %r' % (g.counter, g.status))
    return True


def status_counts(classes):
    """{S1..S7: n}."""
    out = {s: 0 for s in STATUS_IDS}
    for g in classes:
        out[g.status] += 1
    return out
