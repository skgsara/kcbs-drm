"""ANALYSIS-SPEC 3.4 and 3.5: the solver context rule R_complete and assert_causal (T6).

The solver is a recording stub here (its result is a function of the tails, so the expected prev_unit is computed in the test from
the spec formula and the bytes it put into the units); the frozen solver on real groups is exercised in test_step1_devdata.py."""
import dataclasses
import inspect

import numpy as np
import pytest

import helpers as H
from m1lib import context as cx
from m1lib import merge as mg
from m1lib.constants import S1_MS, S1_NS

MS = 1_000_000
T0 = 1_796_421_700_000_000_000
JL = 'jl1edu-6140-20261204T220059Z'
EDO = 'edo-6140-20261204T220757Z'
C = 44_406_100


class StubSolver:
    """Records every call; accepts exactly the keywords of the pass-1 call of 3.5 (no prev_unit, no next_unit)."""

    def __init__(self):
        self.calls = []

    def __call__(self, tails, model, *, present, alternatives):
        tails = np.asarray(tails)
        assert tails.shape == (3, 16) and tails.dtype == np.uint8
        assert present.dtype == bool and present.tolist() == [True, True, True] and alternatives == 6
        self.calls.append(tails.copy())
        ks = ((tails.astype(np.int64).sum(axis=0) * 7 + 3) & 0xFF).astype(np.uint8)
        return {'ks': ks, 'accepted': False, 'margin': 0.0}


def expected_prev_unit(seeds):
    """The spec formula for the stub: int(units_of(tails ^ ks)[2, 7]) = the UTF-16LE code unit made of bytes 14 and 15 of
    phase 2's tail after the XOR with pass-1's key, with tails = bytes 698..713 of the merged units."""
    tails = np.array([np.frombuffer(H.du_bytes(s)[698:714], np.uint8) for s in seeds], dtype=np.int64)
    ks = (tails.sum(axis=0) * 7 + 3) & 0xFF
    lo, hi = int(tails[2, 14] ^ ks[14]), int(tails[2, 15] ^ ks[15])
    return lo | hi << 8


def groups_from(spec, sources_extra=()):
    """spec: {counter: [(phase, t_a, seed), ...]} -> {counter: GroupMerge} from one jl1edu source (merge_frequency)."""
    units = [(c, p, t, seed) for c, lst in spec.items() for p, t, seed in lst]
    return mg.merge_frequency([H.Src(JL, 'jl1edu', units)] + list(sources_extra)).groups


def full(c, t2, *, early=0):
    """A complete_in group c whose phase 2 arrives at t2 (ns) and phases 0, 1 at t2 - 800 ms + early... : t_complete = t2."""
    return [(0, t2 - 800 * MS + early, c * 3), (1, t2 - 400 * MS + early, c * 3 + 1), (2, t2, c * 3 + 2)]


def seeds_of(c):
    return [c * 3, c * 3 + 1, c * 3 + 2]


# ------------------------------------------------------------------------------------------------ T6 the table of 3.5

def test_T6_c_minus_1_ready_gives_the_pass1_hint_of_c_minus_1():
    spec = {C - 1: full(C - 1, T0), C: full(C, T0 + 1200 * MS)}
    groups = groups_from(spec)
    solver = StubSolver()
    cp = cx.ContextProvider(groups, solver=solver)
    ctx = cp.context_for(C)
    assert ctx.used and ctx.reason == 'ready' and ctx.prev_counter == C - 1
    assert ctx.prev_unit == expected_prev_unit(seeds_of(C - 1))
    assert cp.pass1_calls == [C - 1] and len(solver.calls) == 1
    # the tails given to pass-1 are bytes 698..713 of the three merged units of c-1 (not of c)
    assert solver.calls[0].tobytes() == b''.join(H.du_bytes(s)[698:714] for s in seeds_of(C - 1))


def test_T6_readiness_boundary_S1_MS_equality_is_ready_one_ns_less_is_not():
    t_prev = T0
    assert S1_MS == 150 and S1_NS == 150 * MS
    for delta, ready in ((0, True), (1, True), (-1, False), (-150 * MS, False)):
        spec = {C - 1: full(C - 1, t_prev), C: full(C, t_prev + S1_NS + delta)}
        groups = groups_from(spec)
        assert groups[C - 1].t_complete + S1_NS + delta == groups[C].t_complete
        ctx = cx.ContextProvider(groups, solver=StubSolver()).context_for(C)
        assert ctx.used is ready, delta
        assert (ctx.prev_unit is not None) is ready
        assert ctx.reason == ('ready' if ready else 'not_ready')
        if ready:
            assert ctx.prev_unit == expected_prev_unit(seeds_of(C - 1))
        else:
            assert ctx.prev_unit is None


def test_T6_c_minus_1_absent_partial_late_all_give_none():
    solver = StubSolver()
    # absent: no event of c-1 at all
    ctx = cx.ContextProvider(groups_from({C: full(C, T0)}), solver=solver).context_for(C)
    assert (ctx.prev_unit, ctx.used, ctx.reason) == (None, False, 'absent')
    # partial: one or two phases of c-1
    for held in ([(0, T0 - 5000 * MS, 1)], [(0, T0 - 5000 * MS, 1), (2, T0 - 4000 * MS, 2)]):
        ctx = cx.ContextProvider(groups_from({C - 1: held, C: full(C, T0)}), solver=solver).context_for(C)
        assert (ctx.prev_unit, ctx.used, ctx.reason) == (None, False, 'partial')
    # complete only late: all three held but one phase past the cutoff of c-1 (complete_any, not complete_in)
    late = [(2, T0 - 9000 * MS, 5), (1, T0 - 9000 * MS, 6), (0, T0 - 9000 * MS + 4000 * MS + 1, 7)]
    groups = groups_from({C - 1: late, C: full(C, T0)})
    assert groups[C - 1].complete_any and not groups[C - 1].complete_in
    ctx = cx.ContextProvider(groups, solver=solver).context_for(C)
    assert (ctx.prev_unit, ctx.used, ctx.reason) == (None, False, 'late')
    # a c-1 whose only copies were conflict-dropped holds nothing: also no context
    a = H.Src(JL, 'jl1edu', [(C - 1, 0, T0 - 5000 * MS, 1)] + [(C, p, t, s) for p, t, s in full(C, T0)])
    b = H.Src(EDO, 'edo', [(C - 1, 0, T0 - 5000 * MS, 2)])
    groups = mg.merge_frequency([a, b]).groups
    ctx = cx.ContextProvider(groups, solver=solver).context_for(C)
    assert (ctx.prev_unit, ctx.used) == (None, False)
    assert solver.calls == []                                              # none of these ran a pass-1


def test_T6_complete_but_unkeyed_c_minus_1_still_gives_the_hint_acceptance_is_not_an_input():
    spec = {C - 1: full(C - 1, T0), C: full(C, T0 + 1200 * MS)}
    groups = groups_from(spec)

    class RejectingSolver(StubSolver):
        def __call__(self, tails, model, *, present, alternatives):
            r = super().__call__(tails, model, present=present, alternatives=alternatives)
            r.update(accepted=False, margin=-1.0, choice=-1, provenance='rejected')
            return r

    ctx = cx.ContextProvider(groups, solver=RejectingSolver()).context_for(C)
    assert ctx.used and ctx.prev_unit == expected_prev_unit(seeds_of(C - 1))
    # acceptance is not an input of the rule at all: the only parameter of context_for is the counter
    assert list(inspect.signature(cx.ContextProvider.context_for).parameters) == ['self', 'c']
    assert list(inspect.signature(cx.ContextProvider.__init__).parameters) == ['self', 'groups', 'model', 'solver', 's1_ns']


def test_T6_next_unit_and_chaining_are_never_used():
    c2 = C + 1
    spec = {C - 2: full(C - 2, T0 - 2400 * MS), C - 1: full(C - 1, T0), C: full(C, T0 + 1200 * MS), c2: full(c2, T0 + 2400 * MS)}
    groups = groups_from(spec)
    solver = StubSolver()                                                  # a prev_unit or next_unit keyword would raise TypeError
    cp = cx.ContextProvider(groups, solver=solver)
    ctx = cp.context_for(C)
    assert cp.pass1_calls == [C - 1]                                       # not C - 2 (no chaining), not C + 1 (no next_unit)
    assert ctx.prev_unit == expected_prev_unit(seeds_of(C - 1))
    # the context of c does not change when the following group is added or removed
    without_next = groups_from({k: v for k, v in spec.items() if k != c2})
    assert cx.ContextProvider(without_next, solver=StubSolver()).context_for(C) == ctx
    # the context of c does not depend on what c-2 holds (pass-1 of c-1 sees its own tails only)
    without_prev2 = groups_from({k: v for k, v in spec.items() if k != C - 2})
    assert cx.ContextProvider(without_prev2, solver=StubSolver()).context_for(C) == ctx
    # pass-1 results are cached: asking again, or for another group, never recomputes
    cp.context_for(C)
    cp.context_for(C + 1)
    assert cp.pass1_calls == [C - 1, C]


def test_T6_pass1_results_are_cached_per_group_and_never_served_to_another_group():
    """A pass-1 result depends on the group's own merged bytes only: the cache must be keyed by the group, so that interleaved
    requests for two groups return each its own result and run the solver once per group."""
    spec = {C - 1: full(C - 1, T0), C: full(C, T0 + 1200 * MS), C + 1: full(C + 1, T0 + 2400 * MS)}
    groups = groups_from(spec)
    solver = StubSolver()
    cp = cx.ContextProvider(groups, solver=solver)

    def want(c):
        tails = np.array([np.frombuffer(H.du_bytes(sd)[698:714], np.uint8) for sd in seeds_of(c)], dtype=np.int64)
        return (((tails.sum(axis=0) * 7 + 3) & 0xFF).astype(np.uint8)).tolist()

    first = {c: cp.pass1(c) for c in (C - 1, C, C + 1)}
    assert [first[c]['ks'].tolist() for c in (C - 1, C, C + 1)] == [want(C - 1), want(C), want(C + 1)]
    assert len({tuple(want(c)) for c in (C - 1, C, C + 1)}) == 3          # the three keys differ, so a mix-up would show
    for c in (C + 1, C - 1, C, C - 1):                                    # interleaved repeats: the same objects, no new solver call
        assert cp.pass1(c) is first[c]
    assert cp.pass1_calls == [C - 1, C, C + 1] and len(solver.calls) == 3


def test_T6_context_for_requires_a_complete_in_group_and_pass1_likewise():
    groups = groups_from({C - 1: [(0, T0, 1)], C: full(C, T0)})
    cp = cx.ContextProvider(groups, solver=StubSolver())
    with pytest.raises(ValueError):
        cp.context_for(C - 1)
    with pytest.raises(ValueError):
        cp.pass1(C - 1)


def test_T6_a_hint_is_a_function_of_the_pass1_key_of_c_minus_1_only():
    """Two different c-1 groups give different hints; the same c-1 bytes give the same hint whatever c holds."""
    s1 = groups_from({C - 1: full(C - 1, T0), C: full(C, T0 + 1200 * MS)})
    other = [(0, T0 - 800 * MS, 90_001), (1, T0 - 400 * MS, 90_002), (2, T0, 90_003)]
    s2 = groups_from({C - 1: other, C: full(C, T0 + 1200 * MS)})
    u1 = cx.ContextProvider(s1, solver=StubSolver()).context_for(C).prev_unit
    u2 = cx.ContextProvider(s2, solver=StubSolver()).context_for(C).prev_unit
    assert u1 == expected_prev_unit(seeds_of(C - 1)) and u2 == expected_prev_unit([90_001, 90_002, 90_003]) and u1 != u2
    # c's own bytes never matter
    s3 = groups_from({C - 1: full(C - 1, T0), C: [(0, T0 + 400 * MS, 5), (1, T0 + 800 * MS, 6), (2, T0 + 1200 * MS, 7)]})
    assert cx.ContextProvider(s3, solver=StubSolver()).context_for(C).prev_unit == u1


def test_T6_prev_unit_from_pass1_uses_the_frozen_units_of_with_the_xor_of_the_key():
    """prev_unit_from_pass1 with the real units_of (scripts/group_text_keys): the UTF-16LE unit of phase 2, index 7."""
    tails = np.arange(48, dtype=np.uint8).reshape(3, 16)
    ks = np.arange(100, 116, dtype=np.uint8)
    plain = tails ^ ks
    want = int(plain[2, 14]) | int(plain[2, 15]) << 8
    assert cx.prev_unit_from_pass1(tails, ks) == want
    # make the code unit non-trivial and check the byte order explicitly: lo byte 0x34, hi byte 0x12 -> 0x1234
    tails2 = np.zeros((3, 16), np.uint8)
    ks2 = np.zeros(16, np.uint8)
    ks2[14], ks2[15] = 0x34, 0x12
    assert cx.prev_unit_from_pass1(tails2, ks2) == 0x1234


# ------------------------------------------------------------------------------------------------ forward order and causality

def test_T6_forward_order_is_ascending_t_complete_then_counter_and_complete_in_only():
    spec = {
        C: full(C, T0 + 5000 * MS), C + 1: full(C + 1, T0 + 5000 * MS), C + 2: full(C + 2, T0 + 4000 * MS),   # C + 2 first
        C + 3: [(0, T0, 1)],                                                                                  # partial
        C + 4: [(2, T0, 5), (1, T0, 6), (0, T0 + 4000 * MS + 1, 7)],                                          # late
    }
    groups = groups_from(spec)
    assert cx.forward_order(groups) == [C + 2, C, C + 1]
    assert cx.forward_order({}) == []


def test_T6_assert_causal_accepts_a_real_forward_pass_and_fires_on_planted_violations():
    spec = {C - 1: full(C - 1, T0), C: full(C, T0 + 1200 * MS), C + 1: full(C + 1, T0 + 1200 * MS + 100 * MS)}
    groups = groups_from(spec)
    cp = cx.ContextProvider(groups, solver=StubSolver())
    for c in cx.forward_order(groups):
        ctx = cp.context_for(c)
        cx.assert_causal(groups[c], ctx, groups.get(c - 1))                  # no violation on the real rule
    # c + 1 is 100 ms after c: c is not ready for c + 1 (150 ms), so no hint and no violation
    assert cp.context_for(C + 1).used is False and cp.context_for(C + 1).reason == 'not_ready'

    g = groups[C]
    ok_ctx = cp.context_for(C)
    # planted violation 1: a phase used later than t_complete (a copy that arrived after the group completed)
    bad = dataclasses.replace(g, first_t=(g.first_t[0], g.first_t[1], g.t_complete + 1))
    with pytest.raises(cx.CausalityError, match='after t_complete'):
        cx.assert_causal(bad, ok_ctx, groups[C - 1])
    bad = dataclasses.replace(g, first_t=(None, g.first_t[1], g.first_t[2]))
    with pytest.raises(cx.CausalityError):
        cx.assert_causal(bad, ok_ctx, groups[C - 1])
    # planted violation 2: the hint of c + 1 forced although c finished only 100 ms before (S1_MS = 150 ms not met)
    forced = cx.PrevContext(1234, True, 'ready', C)
    with pytest.raises(cx.CausalityError, match='before c-1 was ready'):
        cx.assert_causal(groups[C + 1], forced, groups[C])
    # exactly S1_MS before is fine, one ns less is not
    edge_ok = groups_from({C: full(C, T0), C + 1: full(C + 1, T0 + S1_NS)})
    cx.assert_causal(edge_ok[C + 1], cx.PrevContext(1, True, 'ready', C), edge_ok[C])
    edge_bad = groups_from({C: full(C, T0), C + 1: full(C + 1, T0 + S1_NS - 1)})
    with pytest.raises(cx.CausalityError):
        cx.assert_causal(edge_bad[C + 1], cx.PrevContext(1, True, 'ready', C), edge_bad[C])
    # planted violation 3: a hint taken from a group that is not complete_in (partial or late), or from no group at all
    part = groups_from({C: [(0, T0, 1)], C + 1: full(C + 1, T0 + 5000 * MS)})
    with pytest.raises(cx.CausalityError, match='not a complete_in'):
        cx.assert_causal(part[C + 1], cx.PrevContext(5, True, 'ready', C), part[C])
    with pytest.raises(cx.CausalityError):
        cx.assert_causal(part[C + 1], cx.PrevContext(5, True, 'ready', C), None)
    # planted violation 4: a group that is not complete_in is being keyed at all
    with pytest.raises(cx.CausalityError, match='not complete_in'):
        cx.assert_causal(part[C], None, None)
    # an unused context (None hint) needs no previous group; a missing context object is fine too
    cx.assert_causal(part[C + 1], cx.PrevContext(None, False, 'partial', C), part[C])
    cx.assert_causal(part[C + 1], None, None)
    assert issubclass(cx.CausalityError, AssertionError)


def test_T6_random_forward_passes_never_use_a_future_or_unready_group():
    """Over random carousels the hint is only ever taken from a group that completed at least S1_MS before: the rule, checked by
    an independent restatement, and assert_causal never fires on what the provider produces."""
    rng = np.random.default_rng(11)
    for trial in range(30):
        spec = {}
        for c in range(C, C + 40):
            t2 = T0 + (c - C) * 1200 * MS + int(rng.integers(0, 3000)) * MS // 4
            kind = rng.random()
            if kind < 0.7:
                spec[c] = full(c, t2)
            elif kind < 0.85:
                spec[c] = [(0, t2, c * 3)]
            elif kind < 0.93:
                spec[c] = [(2, t2, c * 3 + 2), (1, t2, c * 3 + 1), (0, t2 + 4000 * MS + 1, c * 3)]
        groups = groups_from(spec)
        cp = cx.ContextProvider(groups, solver=StubSolver())
        for c in cx.forward_order(groups):
            ctx = cp.context_for(c)
            cx.assert_causal(groups[c], ctx, groups.get(c - 1))
            prev = groups.get(c - 1)
            want = (prev is not None and prev.complete_in and prev.t_complete + 150 * MS <= groups[c].t_complete)
            assert ctx.used is want and (ctx.prev_unit is not None) is want, (trial, c)
            if want:
                assert ctx.prev_unit == expected_prev_unit(seeds_of(c - 1))
                assert prev.t_complete < groups[c].t_complete
        assert set(cp.pass1_calls) <= {c - 1 for c in cx.forward_order(groups)}          # only ever the predecessor of a keyed group
