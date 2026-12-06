"""ANALYSIS-SPEC 3.2, 3.3, 4.2 (structural part), T4 and T5.

The random tests compare m1lib.merge with an oracle written in this file straight from the text of 3.2 and 3.3 (plain dicts and
loops, no code shared with m1lib) and with scripts/group_store.GroupStore.from_transports (the frozen merge rule that 3.3 says
the complete_any set must equal)."""
from collections import Counter

import numpy as np
import pytest

import helpers as H
from m1lib import _repo
from m1lib import arrival as ar
from m1lib import clock as clk
from m1lib import merge as mg
from m1lib.constants import D_MS, LAMBDA_MS, RX_ORDER

MS = 1_000_000
T0 = 1_796_421_700_000_000_000
JL, EDO, EDO2 = 'jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z', 'edo-6140-20261204T214752Z'
SITE = {JL: 'jl1edu', EDO: 'edo', EDO2: 'edo'}
C = 44_406_100


def src(stem, units):
    return H.Src(stem, SITE[stem], units)


def merge(sources, **kw):
    return mg.merge_frequency(sources, **kw)


# ================================================================================================================= T4

def test_T4_constants_are_the_literal_plan_text():
    assert D_MS == 4000 and LAMBDA_MS == 0


def test_T4_admission_boundary_equality_admits_and_one_ns_later_is_late():
    t_ref = T0 + 100 * MS                                      # the phase-2 copy
    cutoff = t_ref + 4000 * MS
    for delta, complete_in, status in ((0, True, 'IN'), (1, False, 'LATE'), (-1, True, 'IN')):
        a = src(JL, [(C, 2, t_ref, 2), (C, 1, T0 + 50 * MS, 1), (C, 0, cutoff + delta, 0)])
        g = merge([a]).groups[C]
        assert g.t_ref == t_ref and g.cutoff == cutoff and g.first_rx == 'jl1edu'
        assert g.complete_in is complete_in and g.complete_any is True
        assert mg.structural_status(g, True) == status
        if complete_in:
            assert g.t_complete == cutoff + delta                     # the last admitted phase sets t_complete
            assert g.admitted == 0b111 and g.in_time == 0b111
        else:
            assert g.t_complete is None and g.admitted == 0b110 and g.in_time == 0b110 and g.held == 0b111


def test_T4_phase_2_itself_is_always_in_time_and_a_phase_before_t_ref_is_admitted():
    a = src(JL, [(C, 2, T0 + 5000 * MS, 2), (C, 0, T0, 0), (C, 1, T0 + 2000 * MS, 1)])
    g = merge([a]).groups[C]
    assert g.complete_in and g.t_complete == T0 + 5000 * MS      # phases before t_ref are admitted (t_a <= cutoff)
    assert g.first_t == (T0, T0 + 2000 * MS, T0 + 5000 * MS)


def test_T4_phase_2_held_only_by_the_slower_receiver_sets_t_ref_to_its_arrival():
    # jl1edu holds phases 0 and 1 early, edo holds phase 2 only, much later: t_ref is edo's arrival (frozen definition)
    a = src(JL, [(C, 0, T0, 0), (C, 1, T0 + 400 * MS, 1)])
    b = src(EDO, [(C, 2, T0 + 5000 * MS, 2)])
    g = merge([a, b]).groups[C]
    assert g.t_ref == T0 + 5000 * MS and g.first_rx == 'edo' and g.cutoff == T0 + 9000 * MS
    assert g.complete_in and g.t_complete == T0 + 5000 * MS and g.mixed_rx is True
    assert g.site_complete == {'jl1edu': False, 'edo': False}
    # the same with edo's phase 2 later than the cutoff of jl1edu would have been: still complete (the clock starts at t_ref)
    b2 = src(EDO, [(C, 2, T0 + 60_000 * MS, 2)])
    g = merge([a, b2]).groups[C]
    assert g.complete_in and g.cutoff == T0 + 64_000 * MS and g.t_complete == T0 + 60_000 * MS
    # no phase 2 anywhere: no t_ref, never in time, held phases give S5
    g = merge([a]).groups[C]
    assert g.t_ref is None and g.cutoff is None and g.first_rx is None and not g.complete_in and g.in_time == 0
    assert g.held == 0b011 and mg.structural_status(g, True) == 'S5'


def test_T4_second_receiver_can_only_complete_a_group_earlier_never_later():
    a = src(JL, [(C, 0, T0 + 10 * MS, 0), (C, 1, T0 + 20 * MS, 1), (C, 2, T0 + 30 * MS, 2)])
    b = src(EDO, [(C, 0, T0 + 5 * MS, 0), (C, 1, T0 + 15 * MS, 1), (C, 2, T0 + 25 * MS, 2)])
    alone = merge([a]).groups[C]
    both = merge([a, b]).groups[C]
    assert alone.t_complete == T0 + 30 * MS and alone.t_ref == T0 + 30 * MS
    assert both.t_complete == T0 + 25 * MS and both.t_ref == T0 + 25 * MS and both.first_rx == 'edo'
    assert both.first_t == (T0 + 5 * MS, T0 + 15 * MS, T0 + 25 * MS)           # the minimum over receivers per phase
    assert both.t_complete <= alone.t_complete
    # the second receiver is slower for every phase: nothing changes for the first receiver's group
    c = src(EDO, [(C, 0, T0 + 110 * MS, 0), (C, 1, T0 + 120 * MS, 1), (C, 2, T0 + 130 * MS, 2)])
    slow = merge([a, c]).groups[C]
    assert slow.t_complete == alone.t_complete and slow.t_ref == alone.t_ref and slow.first_rx == 'jl1edu'
    # a mix: jl1edu has phase 0 and 2, edo has phase 1 earlier than jl1edu's phase 2: group completes at the max of the minima
    a2 = src(JL, [(C, 0, T0 + 10 * MS, 0), (C, 2, T0 + 300 * MS, 2)])
    b2 = src(EDO, [(C, 1, T0 + 50 * MS, 1)])
    g = merge([a2, b2]).groups[C]
    assert g.complete_in and g.t_complete == T0 + 300 * MS and g.mixed_rx


def test_T4_ties_jl1edu_before_edo_then_stem_lexicographic():
    a = src(JL, [(C, 2, T0, 2, 1), (C, 0, T0, 0), (C, 1, T0, 1)])
    b = src(EDO, [(C, 2, T0, 2, 3), (C, 0, T0, 0), (C, 1, T0, 1)])
    for order in ([a, b], [b, a]):                               # the order of the argument list does not matter
        g = merge(order).groups[C]
        assert g.first_rx == 'jl1edu' and g.t_ref == T0
        assert g.tier_first == ('A2', 'A2', 'A1')                  # phase 2: jl1edu's (tier code 1) comes first on the tie
    # two edo cells tied: the lexicographically smaller stem comes first (214752Z < 220757Z)
    x = src(EDO2, [(C, 2, T0, 2, 1), (C, 0, T0, 0), (C, 1, T0, 1)])
    y = src(EDO, [(C, 2, T0, 2, 3), (C, 0, T0, 0), (C, 1, T0, 1)])
    for order in ([x, y], [y, x]):
        assert merge(order).groups[C].tier_first[2] == 'A1'
    # an earlier arrival beats receiver order
    z = src(EDO, [(C, 2, T0 - 1, 2, 3), (C, 0, T0, 0), (C, 1, T0, 1)])
    g = merge([a, z]).groups[C]
    assert g.first_rx == 'edo' and g.t_ref == T0 - 1 and g.tier_first[2] == 'A3'


def test_T4_cutoff_is_t_ref_plus_D_minus_lambda_and_other_values_only_for_sensitivity():
    a = src(JL, [(C, 2, T0, 2), (C, 0, T0 + 3500 * MS, 0), (C, 1, T0 + 3500 * MS + 1, 1)])
    default = merge([a]).groups[C]
    assert default.cutoff == T0 + 4000 * MS and default.complete_in
    half = merge([a], lambda_ms=500).groups[C]                         # cutoff = t_ref + 4000 - 500 = t_ref + 3500
    assert half.cutoff == T0 + 3500 * MS and not half.complete_in and half.admitted == 0b101      # phase 1 is 1 ns late
    assert merge([a], d_ms=3500).groups[C].cutoff == half.cutoff
    assert merge([a], d_ms=4500, lambda_ms=500).groups[C].cutoff == default.cutoff
    assert merge([a], d_ms=3500, lambda_ms=0).groups[C].complete_in is False
    assert merge([a], d_ms=3501, lambda_ms=0).groups[C].complete_in is True                    # 1 ms more than the arrival


# ================================================================================================================= T5

def test_T5_first_copy_inside_a_source_wins_and_is_never_a_conflict():
    a = src(JL, [(C, 0, T0 + 10, 0), (C, 0, T0 + 1, 77), (C, 1, T0, 1), (C, 2, T0, 2)])      # the later ROW has the earlier t_a
    g = merge([a]).groups[C]
    assert g.copies == (1, 1, 1) and g.conflict_any == 0
    assert g.du_in[0] == H.du_bytes(0) and g.first_t[0] == T0 + 10         # the first row's bytes AND its arrival
    assert merge([a]).conflicts_any == []


def test_T5_cross_source_byte_identical_copies_merge_and_differing_copies_drop_the_unit():
    a = src(JL, [(C, 0, T0, 0), (C, 1, T0, 1), (C, 2, T0, 2)])
    b = src(EDO, [(C, 0, T0 + 5 * MS, 0), (C, 1, T0 + 5 * MS, 99), (C, 2, T0 + 5 * MS, 2)])      # phase 1 differs
    r = merge([a, b])
    g = r.groups[C]
    assert r.conflicts_in == [(C, 1)] and r.conflicts_any == [(C, 1)] and r.late_conflicts == []
    assert g.conflict_in == 0b010 and g.admitted == 0b101 and g.held == 0b101
    assert not g.complete_in and not g.complete_any and mg.structural_status(g, True) == 'S5'
    assert 1 not in g.du_in and 1 not in g.du_any                      # the unit is dropped from the group, both ways
    assert g.copies == (2, 2, 2)
    with pytest.raises(ValueError):
        g.du3_in()
    # three sources: x, y, x in any order is still a conflict (the key stays dropped for good)
    c3 = src(EDO2, [(C, 1, T0 + 9 * MS, 1)])
    assert (C, 1) in merge([a, b, c3]).conflicts_in and (C, 1) in merge([c3, b, a]).conflicts_in


def test_T5_conflict_is_evaluated_on_all_copies_admitted_by_the_cutoff_even_after_t_complete():
    a = src(JL, [(C, 0, T0, 0), (C, 1, T0 + 10 * MS, 1), (C, 2, T0 + 20 * MS, 2)])          # complete at t0 + 20 ms
    b = src(EDO, [(C, 1, T0 + 3000 * MS, 99)])                          # after t_complete, before the cutoff (t0 + 4020 ms)
    r = merge([a, b])
    g = r.groups[C]
    assert r.conflicts_in == [(C, 1)] and not g.complete_in and g.admitted == 0b101
    assert g.t_complete is None and g.late_conflict == 0               # an in-cutoff conflict is not a late conflict
    # the same copy exactly AT the cutoff conflicts, 1 ns after it does not (it is a late conflict: only merged_any drops)
    for delta, in_cut in ((0, True), (1, False)):
        b = src(EDO, [(C, 1, T0 + 20 * MS + 4000 * MS + delta, 99)])
        r = merge([a, b])
        g = r.groups[C]
        assert g.cutoff == T0 + 20 * MS + 4000 * MS
        if in_cut:
            assert r.conflicts_in == [(C, 1)] and not g.complete_in
        else:
            assert r.conflicts_in == [] and r.conflicts_any == [(C, 1)] and r.late_conflicts == [(C, 1)]
            assert g.complete_in and g.t_complete == T0 + 20 * MS and g.late_conflict == 0b010
            assert not g.complete_any and g.held == 0b101                # merged_any dropped it: the 3.3 rule literally
            assert mg.structural_status(g, True) == 'IN'


def test_T5_a_complete_in_group_holds_no_admitted_conflict_and_t_complete_is_its_latest_first_copy():
    """3.3: conflict is evaluated on every copy admitted by the cutoff, so a group with an admitted conflict is not complete_in and a
    complete_in group has none; its t_complete is the latest of the three earliest admitted copies."""
    a = src(JL, [(C, 0, T0, 0), (C, 1, T0 + 10 * MS, 1), (C, 2, T0 + 20 * MS, 2)])
    same = src(EDO, [(C, 1, T0 + 3000 * MS, 1), (C, 0, T0 + 3500 * MS, 0)])              # identical bytes after t_complete: no conflict
    g = merge([a, same]).groups[C]
    assert g.complete_in and g.conflict_in == 0 and g.conflict_any == 0 and g.admitted == 0b111
    assert g.t_complete == T0 + 20 * MS == max(g.first_t)
    for late_phase, seed in ((0, 90), (1, 91), (2, 92)):                                     # a differing copy inside the cutoff
        clash = src(EDO, [(C, late_phase, T0 + 3900 * MS, seed)])
        r = merge([a, clash])
        g = r.groups[C]
        assert not g.complete_in and g.t_complete is None and g.conflict_in == 1 << late_phase
        assert r.conflicts_in == [(C, late_phase)] and g.admitted == 0b111 & ~(1 << late_phase)
    r = merge([a, src(EDO, [(C, p, T0 + 500 * MS, 50 + p) for p in (0, 1, 2)])])            # all three phases clash
    assert not r.groups[C].complete_in and r.groups[C].admitted == 0 and len(r.conflicts_in) == 3


def test_T5_mixed_receiver_is_in_time_complete_but_not_at_any_single_site():
    # jl1edu: phases 0, 1; edo: phases 1, 2 -> union complete, neither alone
    a = src(JL, [(C, 0, T0, 0), (C, 1, T0 + 10 * MS, 1)])
    b = src(EDO, [(C, 1, T0 + 10 * MS, 1), (C, 2, T0 + 20 * MS, 2)])
    g = merge([a, b]).groups[C]
    assert g.complete_in and g.mixed_rx and g.site_complete == {'jl1edu': False, 'edo': False}
    # complete at jl1edu alone: not mixed even though edo is incomplete
    a3 = src(JL, [(C, 0, T0, 0), (C, 1, T0 + 10 * MS, 1), (C, 2, T0 + 20 * MS, 2)])
    g = merge([a3, b]).groups[C]
    assert g.complete_in and not g.mixed_rx and g.site_complete == {'jl1edu': True, 'edo': False}
    # a site alone uses its OWN t_ref and cutoff: jl1edu holds all three phases but phase 0 is 1 ns past ITS cutoff, edo's
    # early phase 0 completes the union in time -> mixed
    late = src(JL, [(C, 2, T0, 2), (C, 1, T0 + MS, 1), (C, 0, T0 + 4000 * MS + 1, 0)])
    early0 = src(EDO, [(C, 0, T0 + 4000 * MS, 0)])                         # in time of the union cutoff (t_ref = t0 at jl1edu)
    g = merge([late, early0]).groups[C]
    assert g.complete_in and g.mixed_rx and g.site_complete['jl1edu'] is False
    # the same boundary with equality at the jl1edu cutoff: complete at jl1edu alone
    ok = src(JL, [(C, 2, T0, 2), (C, 1, T0 + MS, 1), (C, 0, T0 + 4000 * MS, 0)])
    g = merge([ok, early0]).groups[C]
    assert g.site_complete['jl1edu'] is True and not g.mixed_rx
    # two cells of one site holding differing bytes: that site is not complete alone (not byte-identical)
    a4 = src(EDO2, [(C, 0, T0, 5)])
    g = merge([src(EDO, [(C, 0, T0, 0), (C, 1, T0, 1), (C, 2, T0, 2)]), a4]).groups[C]
    assert g.site_complete['edo'] is False and not g.complete_in


def test_T5_summarize_counts_over_all_groups_or_over_given_counters():
    ca, cb, cc, cd = C, C + 1, C + 2, C + 3
    a = src(JL, [(ca, 0, T0, 0), (ca, 1, T0, 1), (ca, 2, T0, 2),
                 (cb, 0, T0, 3), (cb, 1, T0, 4), (cb, 2, T0 + 9000 * MS, 5),
                 (cc, 0, T0, 6), (cd, 0, T0, 9)])
    b = src(EDO, [(cb, 2, T0 + 100 * MS, 5), (cc, 2, T0, 8), (cd, 1, T0, 10), (cd, 2, T0, 11)])
    r = merge([a, b])
    # cb: jl1edu alone is complete at its OWN t_ref (its phase 2 at +9 s) and cutoff, so cb is not mixed; cd needs both sites
    assert r.groups[cb].site_complete == {'jl1edu': True, 'edo': False} and not r.groups[cb].mixed_rx
    assert r.groups[cd].mixed_rx and r.groups[cd].site_complete == {'jl1edu': False, 'edo': False}
    s = mg.summarize(r)
    assert s['groups_with_events'] == 4 and s['complete_in'] == 3 and s['complete_any'] == 3 and s['late'] == 0
    assert s['mixed_rx'] == 1 and s['site_alone'] == {'jl1edu': 2, 'edo': 0}
    assert s['first_rx'] == {'jl1edu': 1, 'edo': 3} and s['conflicts_in'] == 0
    s = mg.summarize(r, [ca, 999])
    assert s['groups_with_events'] == 1 and s['complete_in'] == 1 and s['mixed_rx'] == 0
    # a late-only group: complete_any but not complete_in
    late = src(JL, [(ca, 0, T0, 0), (ca, 1, T0, 1), (ca, 2, T0 + 5000 * MS, 2), (ca + 10, 2, T0, 2), (ca + 10, 1, T0 + 5000 * MS, 1),
                    (ca + 10, 0, T0 + 5000 * MS + 1, 0)])
    s = mg.summarize(merge([late]))
    assert s['complete_in'] == 1 and s['late'] == 1 and s['complete_any'] == 2


def test_T4_structural_status_taxonomy_first_match_wins():
    full = merge([src(JL, [(C, 0, T0, 0), (C, 1, T0, 1), (C, 2, T0, 2)])]).groups[C]
    assert mg.structural_status(full, True) == mg.structural_status(full, False) == 'IN'          # coverage is irrelevant
    late = merge([src(JL, [(C, 2, T0, 2), (C, 1, T0, 1), (C, 0, T0 + 5000 * MS, 0)])]).groups[C]
    assert mg.structural_status(late, False) == 'LATE'
    part = merge([src(JL, [(C, 0, T0, 0)])]).groups[C]
    assert mg.structural_status(part, False) == 'S5' and part.held == 1
    # a group whose only units are conflict-dropped holds nothing: S6 when covered, S7 when not
    only_conflict = merge([src(JL, [(C, 0, T0, 0)]), src(EDO, [(C, 0, T0, 1)])]).groups[C]
    assert only_conflict.held == 0 and only_conflict.copies == (2, 0, 0)
    assert mg.structural_status(only_conflict, True) == 'S6' and mg.structural_status(only_conflict, False) == 'S7'
    assert mg.structural_status(None, True) == 'S6' and mg.structural_status(None, False) == 'S7'


def test_T5_merge_refusals():
    a = src(JL, [(C, 0, T0, 0)])
    with pytest.raises(ValueError, match='twice'):
        merge([a, a])
    odd = H.Src('x-6140-20261204T220000Z', 'someother', [(C, 0, T0, 0)])
    with pytest.raises(ValueError, match='unknown receiver'):
        merge([odd])
    bad = H.Src(JL, 'jl1edu', [(C, 0, T0, 0)])
    bad.phases = np.array([3], dtype=np.uint8)
    with pytest.raises(ValueError, match='phase'):
        merge([bad])
    assert merge([]).groups == {} and merge([]).n_events == 0


def test_T5_merge_is_deterministic_and_independent_of_the_order_of_the_sources():
    rng = np.random.default_rng(5)
    srcs = _random_sources(rng, n_counters=25)
    a = merge(srcs)
    b = merge(list(reversed(srcs)))
    assert sorted(a.groups) == sorted(b.groups)
    for c in a.groups:
        ga, gb = a.groups[c], b.groups[c]
        for f in ('t_ref', 'first_rx', 'cutoff', 'admitted', 'held', 'in_time', 'complete_in', 'complete_any', 't_complete',
                  'first_t', 'tier_first', 'conflict_in', 'conflict_any', 'late_conflict', 'mixed_rx', 'site_complete', 'du_in',
                  'du_any'):
            assert getattr(ga, f) == getattr(gb, f), (c, f)
    assert a.conflicts_in == b.conflicts_in and a.late_conflicts == b.late_conflicts


# ------------------------------------------------------------------------------------------------ the oracle (spec text)

def _random_sources(rng, n_counters=40, stems=(JL, EDO, EDO2), c0=44_406_000):
    """Random sources with many duplicate rows, rare byte conflicts, ties on a 10 ms grid and arrivals that spread over 0 to
    7 s around the counter clock, so every status of 3.3 occurs."""
    out = []
    kd = {s: int(rng.integers(3_600, 3_800)) * MS for s in stems}
    for stem in stems:
        units = []
        for c in range(c0, c0 + n_counters):
            for p in range(3):
                if rng.random() < 0.3:
                    continue
                for copy in range(1 + int(rng.random() < 0.15)):
                    seed = c * 3 + p if rng.random() < 0.93 else 100_000 + c * 3 + p + int(rng.integers(0, 2))
                    t = T0 + ((c - c0) * 1200 + 400 * p) * MS + kd[stem] + int(rng.integers(0, 700)) * 10 * MS
                    units.append((c, p, t, seed, int(rng.integers(1, 4))))
        rng.shuffle(units)
        out.append(src(stem, units))
    return out


def _oracle(sources, d_ns):
    """3.2 and 3.3 transcribed: events (first row per key per source), t_ref, cutoff, admitted, conflicts, complete sets and the
    site-alone completeness; returns {c: dict}."""
    ev = {}
    for s in sources:
        seen = set()
        for i in range(len(s.counters)):
            key = (int(s.counters[i]), int(s.phases[i]))
            if key in seen:
                continue
            seen.add(key)
            ev.setdefault(key, []).append((int(s.t_a[i]), RX_ORDER[s.site], s.stem, s.du[i].tobytes(), s.site, int(s.tier[i])))

    def rule(events):
        data = {e[3] for e in events}
        return ('absent', None) if not data else (('unit', next(iter(data))) if len(data) == 1 else ('conflict', None))

    out = {}
    for c in sorted({k[0] for k in ev}):
        per = [sorted(ev.get((c, p), []), key=lambda e: (e[0], e[1], e[2])) for p in range(3)]
        d = {'t_ref': per[2][0][0] if per[2] else None}
        d['cutoff'] = None if d['t_ref'] is None else d['t_ref'] + d_ns
        adm = [[e for e in per[p] if d['cutoff'] is not None and e[0] <= d['cutoff']] for p in range(3)]
        mi = [rule(adm[p]) for p in range(3)]
        ma = [rule(per[p]) for p in range(3)]
        d['complete_in'] = all(m[0] == 'unit' for m in mi)
        d['complete_any'] = all(m[0] == 'unit' for m in ma)
        d['t_complete'] = max(adm[p][0][0] for p in range(3)) if d['complete_in'] else None
        d['admitted'] = sum(1 << p for p in range(3) if mi[p][0] == 'unit')
        d['held'] = sum(1 << p for p in range(3) if ma[p][0] == 'unit')
        d['conflict_in'] = sum(1 << p for p in range(3) if mi[p][0] == 'conflict')
        d['conflict_any'] = sum(1 << p for p in range(3) if ma[p][0] == 'conflict')
        d['du_in'] = {p: mi[p][1] for p in range(3) if mi[p][0] == 'unit'}
        d['du_any'] = {p: ma[p][1] for p in range(3) if ma[p][0] == 'unit'}
        d['first_rx'] = per[2][0][4] if per[2] else None
        d['tier_first'] = tuple(('A%d' % per[p][0][5]) if per[p] else '-' for p in range(3))
        alone = {}
        for site in {s.site for s in sources}:
            own = [[e for e in per[p] if e[4] == site] for p in range(3)]
            if not own[2]:
                alone[site] = False
                continue
            cut = own[2][0][0] + d_ns
            alone[site] = all(rule([e for e in own[p] if e[0] <= cut])[0] == 'unit' for p in range(3))
        d['site_complete'] = alone
        d['mixed_rx'] = d['complete_in'] and not any(alone.values())
        out[c] = d
    return out


@pytest.mark.parametrize('seed,d_ms,lambda_ms', [(s, 4000, 0) for s in range(40)] +
                         [(s, d, lam) for s in range(10) for d, lam in ((3500, 0), (4000, 500), (4000, 1000))])
def test_T4_random_sources_equal_the_oracle_of_3_3(seed, d_ms, lambda_ms):
    rng = np.random.default_rng(seed)
    srcs = _random_sources(rng, n_counters=30)
    got = merge(srcs, d_ms=d_ms, lambda_ms=lambda_ms)
    want = _oracle(srcs, (d_ms - lambda_ms) * MS)
    assert sorted(got.groups) == sorted(want)
    for c, w in want.items():
        g = got.groups[c]
        for f in ('t_ref', 'cutoff', 'complete_in', 'complete_any', 't_complete', 'admitted', 'held', 'conflict_in',
                  'conflict_any', 'du_in', 'du_any', 'first_rx', 'tier_first', 'site_complete', 'mixed_rx'):
            assert getattr(g, f) == w[f], (seed, c, f)
        assert g.late_conflict == (w['conflict_any'] & ~w['conflict_in'])
    assert got.conflicts_in == [(c, p) for c in sorted(want) for p in range(3) if want[c]['conflict_in'] >> p & 1]
    assert got.conflicts_any == [(c, p) for c in sorted(want) for p in range(3) if want[c]['conflict_any'] >> p & 1]


def test_T4_random_sources_exercise_every_branch_of_3_3():
    seen = set()
    late_conf = mixed = ties = 0
    for seed in range(40):
        srcs = _random_sources(np.random.default_rng(seed), n_counters=30)
        r = merge(srcs)
        for g in r.groups.values():
            seen.add(mg.structural_status(g, True))
            mixed += g.mixed_rx
        late_conf += len(r.late_conflicts)
        ties += any(g.copies[2] > 1 for g in r.groups.values())
    assert seen >= {'IN', 'LATE', 'S5'}
    assert mixed > 0 and late_conf > 0 and ties > 0


# ------------------------------------------------------------------------------------------------ T5 against GroupStore

def _write_transport(root, name, s):
    """A transport directory of a duck-typed source: data_units.npz with the rows in file order."""
    d = root / name
    d.mkdir(parents=True)
    np.savez(d / 'data_units.npz', counters=s.counters.astype(np.int64), phases=s.phases.astype(np.uint8), du=s.du)
    return str(d)


@pytest.mark.parametrize('seed', range(25))
def test_T5_complete_any_set_equals_GroupStore_from_transports_modulo_implausible_units(tmp_path, seed):
    """3.3 / T5: on random transports the complete_any set, the conflicts and the merged bytes of the replay equal the frozen
    GroupStore merge after removing the units the replay marks implausible (2.5) from BOTH sides. The implausible set is
    computed here from its definition (model time more than 120 s outside the hull of the clock span), not from m1lib."""
    gs = _repo.import_script('group_store')
    rng = np.random.default_rng(1000 + seed)
    c0 = 44_406_000
    base = clk.counter_time_ns(c0) - 5_000_000_000
    span_samples = 48000 * 60                                              # a 60 s recording
    k2 = clk.MapK2(0, base, span_samples, base + 60 * 10 ** 9, span_samples)
    lo, hi = base, base + 60 * 10 ** 9
    srcs = _random_sources(rng, n_counters=30, c0=c0)
    far = [c0 + 500, c0 + 700, c0 - 400, c0 + 20_000]                       # 600 s .. 24 000 s away from the span
    chosen = []
    for s in srcs:
        extra = [(c, int(rng.integers(0, 3)), T0, 4000 + c, 2) for c in far if rng.random() < 0.7]
        ref = src(s.stem, [(int(s.counters[i]), int(s.phases[i]), int(s.t_a[i]), s.du[i].tobytes(), int(s.tier[i]))
                           for i in range(len(s.counters))] + extra)
        order = rng.permutation(len(ref.counters))                          # the extra rows land anywhere in the file
        ref = H.Src(s.stem, s.site, [(int(ref.counters[i]), int(ref.phases[i]), int(ref.t_a[i]), ref.du[i].tobytes(),
                                      int(ref.tier[i])) for i in order])
        chosen.append(ref)
    kd = 3_700_000_000
    arrivals, kept_transports, dropped_expected = [], [], []
    total_dups = 0
    for s in chosen:
        prov = {}
        cell = ar.CellInput(s.stem, s.site, 6140, s.counters, s.phases, s.du, prov, '/x/msc.bin', span_samples, clock=k2, E=None,
                            n_msc_records=0, msc_identity='not_applicable')
        prep = ar.prepare_cell(cell)
        fin = ar.finish_cell(prep, ar.KdChoice(kd, 'prior', ['kd_prior']))
        air = ar.air_ns(s.counters, s.phases)
        bad = (air + kd < lo - 120 * 10 ** 9) | (air + kd > hi + 120 * 10 ** 9)          # the definition of 2.5
        assert {(int(c), int(p)) for c, p in zip(s.counters[bad], s.phases[bad])} == set(fin.implausible)
        # the planted duplicate keys of the file are counted and listed (3.2, check C8), over ALL rows of the file
        rows_per_key = Counter(zip(s.counters.tolist(), s.phases.tolist()))
        assert fin.multi_row_keys == sorted((c, p, n) for (c, p), n in rows_per_key.items() if n > 1)
        assert fin.n_units_in_file == len(s.counters)
        total_dups += len(fin.multi_row_keys)
        assert bad.any() or not any(c in far for c in s.counters.tolist())
        dropped_expected.append(bad)
        arrivals.append(fin)
        keep = ~bad
        sub = H.Src(s.stem, s.site, [(int(c), int(p), 0, bytes(d), 2) for c, p, d in zip(s.counters[keep], s.phases[keep], s.du[keep])])
        kept_transports.append(_write_transport(tmp_path, s.stem, sub))
    store = gs.GroupStore.from_transports(kept_transports)
    res = merge(arrivals)
    got_any = sorted(c for c, g in res.groups.items() if g.complete_any)
    assert got_any == store.complete_groups() and len(got_any) > 0
    assert sorted(res.conflicts_any) == store.conflicts()
    for c in got_any:
        for p in range(3):
            assert res.groups[c].du_any[p] == store.get_unit(c, p).tobytes()
    # every merged unit of the store is held by the replay and vice versa
    for c, g in res.groups.items():
        for p in range(3):
            assert (p in g.du_any) == store.has_unit(c, p), (c, p)
    assert not any(c in far for c in res.groups)                                   # implausible counters never enter the merge
    assert sum(len(a.implausible) for a in arrivals) > 0 and total_dups > 0
