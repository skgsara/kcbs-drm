"""Events, admission boundary and the first-copy-wins data-unit merge (ANALYSIS-SPEC 3.2 and 3.3).

Per frequency the sources are the cells (one source per cell, both sites). Each source contributes at most one event per
key (c, p): its FIRST copy (the first row of that key in the file order of data_units.npz, the GroupStore rule). An event
is (t_a, receiver, source, 716 bytes). Events of one key are ordered by (t_a, receiver order, source) with the receiver
order jl1edu before edo.

Per group c (all comparisons are integer ns, equality admits):
  t_ref(c)    earliest t_a of the phase-2 copies (None: the group can never be in time);
  first_rx(c) the receiver of that copy; cutoff(c) = t_ref + D_MS - LAMBDA (LAMBDA is 0 for every verdict; the sensitivity
              tables of check C2 pass lambda_ms, which only they may do);
  admitted[p] the events of phase p with t_a <= cutoff;
  merged_in[p] the GroupStore rule on the admitted events: none -> absent; byte-identical -> that unit; they differ ->
              CONFLICT (the unit is dropped from the group, counted; evaluated on ALL copies admitted by the cutoff, a copy
              that arrives after t_complete included);
  complete_in iff merged_in[p] is present for p = 0, 1, 2; t_complete = max over p of the earliest admitted t_a of phase p;
  merged_any  the same rule on ALL events (admitted or later): complete_any and the held set.
Mixed-receiver semantics: the phases of one group may come from different receivers; the key is solved once from the merged
bytes. mixed_rx = complete_in and not complete in time at any single site alone (that site's copies only, its own t_ref
and cutoff, every phase present and byte-identical among the copies admitted by that cutoff).

Importing this module has no side effects."""
from dataclasses import dataclass, field

import numpy as np

from m1lib.constants import D_MS, DU_BYTES, LAMBDA_MS, RX_ORDER, TIER_NAMES

PHASES = (0, 1, 2)
_ABSENT, _UNIT, _CONFLICT = 0, 1, 2


def _merge_events(events, du_of):
    """The GroupStore rule on a list of events of one key: (state, bytes or None)."""
    first = None
    for ev in events:
        data = du_of(ev)
        if first is None:
            first = data
        elif data != first:
            return _CONFLICT, None
    if first is None:
        return _ABSENT, None
    return _UNIT, first


@dataclass
class GroupMerge:
    """The merge outcome of one counter."""
    counter: int
    copies: tuple                 # events per phase (a:b:c of groups.csv)
    t_ref: object                 # int ns or None (no phase-2 copy)
    first_rx: object              # 'jl1edu' | 'edo' | None
    cutoff: object                # int ns or None
    admitted: int                 # bitmask of merged_in phases (conflict-dropped phases excluded)
    held: int                     # bitmask of merged_any phases (conflict-dropped phases excluded)
    in_time: int                  # bitmask: at least one copy at or before the cutoff (conflict-dropped phases included)
    complete_in: bool
    complete_any: bool
    t_complete: object            # int ns or None (None unless complete_in)
    first_t: tuple                # earliest admitted t_a per phase (None where nothing was admitted)
    tier_first: tuple             # tier name 'A1'|'A2'|'A3' of the earliest copy of each phase, '-' when no copy
    conflict_in: int              # bitmask of phases dropped by a conflict among the admitted copies
    conflict_any: int             # bitmask of phases dropped by a conflict among all copies
    late_conflict: int            # conflict_any but not conflict_in: conflicts only with a copy beyond the cutoff
    site_complete: dict           # site -> complete in time at that site alone
    mixed_rx: bool
    du_in: dict = field(repr=False, default_factory=dict)    # phase -> merged_in bytes
    du_any: dict = field(repr=False, default_factory=dict)   # phase -> merged_any bytes

    def du3_in(self):
        """(3, 716) uint8 of the merged_in units of a complete_in group (the bytes the solver and the audit use)."""
        if not self.complete_in:
            raise ValueError('group is not complete_in')
        return np.frombuffer(b''.join(self.du_in[p] for p in PHASES), dtype=np.uint8).reshape(3, DU_BYTES)

    def du3_any(self):
        if not self.complete_any:
            raise ValueError('group is not complete_any')
        return np.frombuffer(b''.join(self.du_any[p] for p in PHASES), dtype=np.uint8).reshape(3, DU_BYTES)


@dataclass
class MergeResult:
    groups: dict                  # counter -> GroupMerge, ascending counter
    conflicts_in: list            # [(counter, phase)] units dropped by a conflict among admitted copies
    conflicts_any: list           # [(counter, phase)] units dropped by a conflict among all copies
    late_conflicts: list          # conflicts_any but not conflicts_in
    sources: list                 # [(stem, site)] in the order given
    n_events: int


def _event_lists(sources):
    """{counter: [events of phase 0, 1, 2]}; each source contributes the FIRST row of every key it holds (a source that is
    handed duplicate keys is deduplicated here by the same rule; the duplicates are counted by arrival.first_rows).
    An event is (t_a, receiver order, stem, source index, row, tier code, site)."""
    out = {}
    n = 0
    stems = set()
    for si, src in enumerate(sources):
        if src.stem in stems:
            raise ValueError(f'source {src.stem} given twice')
        stems.add(src.stem)
        if src.site not in RX_ORDER:
            raise ValueError(f'unknown receiver {src.site!r}')
        rx = RX_ORDER[src.site]
        seen = set()
        for row, (c, p, t, tier) in enumerate(zip(np.asarray(src.counters).tolist(), np.asarray(src.phases).tolist(),
                                                   np.asarray(src.t_a).tolist(), np.asarray(src.tier).tolist())):
            if p not in PHASES:
                raise ValueError(f'phase {p} outside 0..2')
            if (c, p) in seen:
                continue
            seen.add((c, p))
            out.setdefault(c, ([], [], []))[p].append((t, rx, src.stem, si, row, tier, src.site))
            n += 1
    for per_phase in out.values():
        for lst in per_phase:
            lst.sort(key=lambda e: (e[0], e[1], e[2]))
    return out, n


def _admit(per_phase, du_of, cutoff):
    """merged_in over the events at or before cutoff: (mask, in_time mask, conflict mask, units, first_t)."""
    mask = intime = conflict = 0
    units, first_t = {}, [None, None, None]
    for p in PHASES:
        adm = [e for e in per_phase[p] if cutoff is not None and e[0] <= cutoff]
        if adm:
            intime |= 1 << p
            first_t[p] = adm[0][0]
        state, data = _merge_events(adm, du_of)
        if state == _UNIT:
            mask |= 1 << p
            units[p] = data
        elif state == _CONFLICT:
            conflict |= 1 << p
    return mask, intime, conflict, units, first_t


def _site_complete(per_phase, du_of, site, d_ns):
    """Complete in time at one site alone: that site's copies only, its own t_ref and cutoff."""
    own = [[e for e in per_phase[p] if e[6] == site] for p in PHASES]
    if not own[2]:
        return False
    cutoff = own[2][0][0] + d_ns
    mask, _i, _c, _u, _f = _admit(own, du_of, cutoff)
    return mask == 0b111


def merge_frequency(sources, *, d_ms=D_MS, lambda_ms=LAMBDA_MS):
    """Admission and merge of one frequency (3.3). sources: objects with stem, site, counters, phases, du, t_a, tier (a
    CellArrival, one per cell). d_ms is D_MS = 4000 and lambda_ms is 0 for every verdict; other values only produce the
    sensitivity tables of check C2 (cutoff = t_ref + D - LAMBDA) and the what-if runs of check C13."""
    sources = list(sources)
    ev, n_events = _event_lists(sources)
    dus = [np.asarray(s.du) for s in sources]

    def du_of(e):
        return dus[e[3]][e[4]].tobytes()

    d_ns = int(d_ms) * 1000000 - int(lambda_ms) * 1000000
    sites = sorted({s.site for s in sources}, key=lambda s: RX_ORDER[s])
    groups, conflicts_in, conflicts_any, late = {}, [], [], []
    for c in sorted(ev):
        per_phase = ev[c]
        copies = tuple(len(per_phase[p]) for p in PHASES)
        t_ref = per_phase[2][0][0] if per_phase[2] else None
        first_rx = per_phase[2][0][6] if per_phase[2] else None
        cutoff = t_ref + d_ns if t_ref is not None else None
        a_mask, in_time, c_in, u_in, first_t = _admit(per_phase, du_of, cutoff)
        # merged_any: the same rule on ALL events (an infinite cutoff admits everything)
        any_mask = any_conf = 0
        u_any = {}
        for p in PHASES:
            state, data = _merge_events(per_phase[p], du_of)
            if state == _UNIT:
                any_mask |= 1 << p
                u_any[p] = data
            elif state == _CONFLICT:
                any_conf |= 1 << p
        complete_in = a_mask == 0b111
        t_complete = max(first_t) if complete_in else None
        site_complete = {site: _site_complete(per_phase, du_of, site, d_ns) for site in sites}
        tier_first = tuple(TIER_NAMES[per_phase[p][0][5]] if per_phase[p] else '-' for p in PHASES)
        g = GroupMerge(
            counter=c, copies=copies, t_ref=t_ref, first_rx=first_rx, cutoff=cutoff, admitted=a_mask, held=any_mask,
            in_time=in_time, complete_in=complete_in, complete_any=any_mask == 0b111, t_complete=t_complete,
            first_t=tuple(first_t), tier_first=tier_first, conflict_in=c_in, conflict_any=any_conf,
            late_conflict=any_conf & ~c_in, site_complete=site_complete,
            mixed_rx=complete_in and not any(site_complete.values()), du_in=u_in, du_any=u_any)
        groups[c] = g
        for p in PHASES:
            if c_in >> p & 1:
                conflicts_in.append((c, p))
            if any_conf >> p & 1:
                conflicts_any.append((c, p))
            if g.late_conflict >> p & 1:
                late.append((c, p))
    return MergeResult(groups, conflicts_in, conflicts_any, late, [(s.stem, s.site) for s in sources], n_events)


def summarize(result, counters=None):
    """Integer counts over the groups (or over the given counters): complete_in, complete_any, late (complete_any and not
    complete_in), mixed_rx, complete at each site alone, first-arriving receiver of phase 2, conflicts."""
    keys = sorted(result.groups) if counters is None else [c for c in counters if c in result.groups]
    key_set = set(keys)
    gs = [result.groups[c] for c in keys]
    sites = sorted({s for g in gs for s in g.site_complete}, key=lambda s: RX_ORDER[s])
    return {
        'groups_with_events': len(gs),
        'complete_in': sum(g.complete_in for g in gs),
        'complete_any': sum(g.complete_any for g in gs),
        'late': sum(g.complete_any and not g.complete_in for g in gs),
        'mixed_rx': sum(g.mixed_rx for g in gs),
        'site_alone': {s: sum(g.site_complete.get(s, False) for g in gs) for s in sites},
        'first_rx': {s: sum(g.first_rx == s for g in gs) for s in sites},
        'conflicts_in': sum(1 for c, _p in result.conflicts_in if c in key_set),
    }


def structural_status(group, is_covered):
    """The part of the group taxonomy of 4.2 that needs no key, first match wins, from top to bottom:
      'IN'   complete_in                                 (S1 keyed_in_time or S2 received_unkeyed, by acceptance)
      'LATE' all three held, not complete_in             (S3 late_keyed or S4 late_unkeyed, by the offline acceptance)
      'S5'   1 or 2 phases held                          (partial; held = merged_any, conflict-dropped units are not held)
      'S6'   nothing held and covered(c)                 (missing_recorded: reception loss)
      'S7'   nothing held and not covered(c)             (missing_unrecorded: recorder gap, guard time, block edge)
    group is None for a counter on air with no event at all (nothing held)."""
    if group is not None and group.complete_in:
        return 'IN'
    if group is not None and group.complete_any:
        return 'LATE'
    if group is not None and group.held:
        return 'S5'
    return 'S6' if is_covered else 'S7'
