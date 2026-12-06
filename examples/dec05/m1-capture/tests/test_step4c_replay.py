"""Step 4c, the replay glue on synthetic blocks (ANALYSIS-SPEC 3.4 forward pass, 3.5 context, 3.6 rule LA, 3.9 late layer, 4.2 statuses).

The replay is run with a deterministic stub solver and a stub role-0 audit (tests/step4c_support.py); each is a hash of its inputs, so
a wrong byte string, a wrong hint or a wrong candidate changes the answer. The expected values come from a plain loop written from
the spec text on the raw events (step4c_support.oracle_replay), never from the replay, merge, context, keys or taxonomy modules.
No development data and no network."""
import dataclasses
import time
from collections import Counter

import numpy as np
import pytest

import step4a_support as S
import step4c_support as T
from m1lib import clock as clk
from m1lib import context as ctxmod
from m1lib import merge as mg
from m1lib import replay as rp

MODEL = object()          # the stub solver ignores the model


def block_of(seed, n_windows=2, p=None):
    blk = S.random_block(seed, n_windows=n_windows, p=p)
    blk['b0'], blk['b1'] = blk['w0'] * S.W_MS, (blk['w0'] + n_windows) * S.W_MS
    blk['cov'] = [clk.CoverageCell('cell%d' % i, spans, kd) for i, (spans, kd) in enumerate(blk['cells'])]
    return blk


def run(blk, b0=None, b1=None):
    stub, audit = T.StubSolver(), T.StubAudit()
    res = rp.replay_frequency(blk['sources'], blk['b0'] if b0 is None else b0, blk['b1'] if b1 is None else b1, blk['cov'],
                              frequency_khz=6140, model=MODEL, solver=stub, role0_flags=audit)
    return res, stub, audit


def statuses(res):
    return {g.counter: g.status for w in res.windows for g in res.block.by_window[w.index]}


SEEDS = range(8)


@pytest.fixture(scope='module', params=SEEDS)
def case(request):
    blk = block_of(request.param, n_windows=2)
    res, stub, audit = run(blk)
    keyed = T.window_set(res.windows)
    orc = T.oracle_replay(blk['events'], blk['counters'], keyed, [(sp, kd) for sp, kd in blk['cells']])
    return dict(blk=blk, res=res, stub=stub, audit=audit, orc=orc, keyed=keyed)


# ------------------------------------------------------------------------------------------------ the forward pass

def test_the_forward_order_is_ascending_t_complete_then_counter(case):
    res, orc = case['res'], case['orc']
    assert res.order == orc['order'] and len(orc['order']) > 20
    ts = [(res.merge.groups[c].t_complete, c) for c in res.order]
    assert ts == sorted(ts)


def test_every_keyed_group_equals_the_independent_oracle_field_by_field(case):
    res, orc = case['res'], case['orc']
    assert set(res.keys) == set(orc['keys']) and len(orc['keys']) > 20
    for c, want in orc['keys'].items():
        got = res.keys[c]
        assert bytes(got.ks) == want['ks'], c
        assert (got.accepted, got.choice, got.alt_choice, got.rescue, got.prov) == \
               (want['accepted'], want['choice'], want['alt_choice'], want['rescue'], want['prov']), c
        assert got.margin5 == want['margin5'] and got.margin8 == want['margin8'] and type(got.margin5) is np.float32, c
        assert got.prev_used is want['prev_used'] and got.t_complete_ns == want['t_complete'], c
        assert got.counter == c
        ctx = res.contexts[c]
        assert (ctx.prev_unit, ctx.used) == (want['prev_unit'], want['prev_used']), c


def test_the_branches_of_rule_LA_all_occur_in_the_synthetic_blocks(case):
    ks = case['orc']['keys'].values()
    assert any(k['accepted'] for k in ks) and any(k['choice'] == -1 for k in ks)
    assert any(k['choice'] == 0 and not k['accepted'] for k in ks)             # margin failure (or idle bypass elsewhere)


def test_pass2_calls_come_in_forward_order_with_the_right_hint_and_bytes_then_the_late_layer(case):
    stub, orc = case['stub'], case['orc']
    pass2 = [(c['tails'], c['prev_unit']) for c in stub.calls if c['kind'] == 'pass2']
    nm = orc['merges']
    want = []
    for c in orc['order']:
        if c in orc['keys']:
            tails = np.stack([np.frombuffer(nm[c]['adm'][p], np.uint8)[698:714] for p in range(3)]).tobytes()
            want.append((tails, orc['keys'][c]['prev_unit']))
    for c in sorted(orc['late']):
        tails = np.stack([np.frombuffer(nm[c]['anyu'][p], np.uint8)[698:714] for p in range(3)]).tobytes()
        want.append((tails, orc['late'][c]['prev_unit']))
    assert pass2 == want


def test_pass1_runs_only_for_a_group_that_gives_a_hint_and_never_with_a_hint_itself(case):
    stub, orc = case['stub'], case['orc']
    pass1 = [c for c in stub.calls if c['kind'] == 'pass1']
    assert all(c['prev_unit'] is None for c in pass1)
    nm = orc['merges']

    def tails(c, which):
        return np.stack([np.frombuffer(nm[c][which][p], np.uint8)[698:714] for p in range(3)]).tobytes()

    # in-time layer: one pass-1 per hint-giving group c - 1 (cached by counter); late layer: one per distinct hint-giving tails
    want = Counter(tails(c - 1, 'adm') for c, k in orc['keys'].items() if k['prev_used'])
    want.update({tails(c - 1, 'anyu') for c, k in orc['late'].items() if k['prev_used']})
    assert Counter(c['tails'] for c in pass1) == want
    assert sum(want.values()) > 0


def test_the_audit_discipline_one_item_per_call_top_candidate_first_alternatives_only_after_a_failure(case):
    audit, orc = case['audit'], case['orc']
    assert all(len(call) == 1 for call in audit.calls)                          # every call has exactly one item
    assert all(call[0][2] == (True, True, True) for call in audit.calls)
    want = []
    for c in orc['order']:
        if c in orc['keys']:
            want += [(orc['keys'][c]['du3'], k) for k in orc['keys'][c]['audited']]
    for c in sorted(orc['late']):
        want += [(orc['late'][c]['du3'], k) for k in orc['late'][c]['audited']]
    got = [(call[0][0], call[0][1]) for call in audit.calls]
    assert got == want
    for c, k in orc['keys'].items():
        assert (len(k['audited']) == 1) == (k['choice'] == 0)                    # an accepted-by-audit top key is the only one audited
        assert len(k['audited']) <= 6


def test_no_seventh_candidate_and_no_next_unit(case):
    for call in case['stub'].calls:
        assert call['kind'] in ('pass1', 'pass2')                                # the stub itself asserts the keyword set and alternatives == 6


def test_the_statuses_of_every_counter_equal_the_oracle(case):
    res, orc = case['res'], case['orc']
    assert statuses(res) == orc['status']
    assert set(orc['status'].values()) >= {'S1', 'S2', 'S5'}
    late = {c: v['accepted'] for c, v in orc['late'].items()}
    assert res.late_accepted == late


def test_the_late_layer_is_keyed_on_merged_any_with_the_rule_of_3_9(case):
    res, orc = case['res'], case['orc']
    assert set(res.late_keys) == set(orc['late'])
    for c, want in orc['late'].items():
        got = res.late_keys[c]
        assert bytes(got.ks) == want['ks'] and got.accepted == want['accepted'] and got.prev_used is want['prev_used']
        assert got.t_complete_ns is None and c not in res.keys
        g = res.merge.groups[c]
        assert g.complete_any and not g.complete_in
    assert res.summary()['late_keyed'] == len(orc['late'])


def test_groups_of_the_statuses_S3_and_S4_never_enter_the_keys_rows_but_the_groups_rows_say_late_accepted(case):
    res = case['res']
    rows = {r['counter']: r for r in rp.group_table_rows(res)}
    for c, acc in res.late_accepted.items():
        assert rows[c]['status'] == ('S3' if acc else 'S4') and rows[c]['late_accepted'] == int(acc)
        assert rows[c]['choice'] is None and rows[c]['t_complete_ns'] is None and rows[c]['accepted'] == 0
    assert {c for c, r in rows.items() if r['choice'] is not None} == set(res.keys)


def test_mixed_rx_and_the_single_site_counts_equal_the_oracle(case):
    res, orc = case['res'], case['orc']
    rows = {r['counter']: r for r in rp.group_table_rows(res)}
    for c, m in orc['merges'].items():
        assert rows[c]['mixed_rx'] == int(m['mixed_rx']), c
    assert sum(r['mixed_rx'] for r in rows.values()) == res.summary()['mixed_rx']


def test_the_synthetic_blocks_do_contain_mixed_receiver_groups():
    n = 0
    for seed in SEEDS:
        blk = S.random_block(seed, n_windows=2)
        n += sum(int(S.naive_merge(ev)['mixed_rx']) for ev in blk['events'].values())
    assert n > 10


def test_each_window_has_250_counters_and_the_statuses_partition_it(case):
    res = case['res']
    for w in res.windows:
        classes = res.block.by_window[w.index]
        assert len(classes) == 250 and sorted(g.counter for g in classes) == sorted(S.window_counters_naive(w.index))
        assert sum(res.accounts[w.index].S.values()) == 250


# ------------------------------------------------------------------------------------------------ causality: planted violations abort

def two_group_block(delta_ns, c0=44406200, swap=False):
    """Groups c0 - 1 and c0, both complete in time at jl1edu; c0 completes delta_ns after c0 - 1 (negative: before it)."""
    ev = {}
    ev[c0 - 1] = S.in_time_events(c0 - 1, S.JL, seed=1)
    base = S.in_time_events(c0, S.JL, seed=2)
    shift = delta_ns - 1200 * 1000000
    ev[c0] = {ph: [(t + shift, s, d) for t, s, d in lst] for ph, lst in base.items()}
    return ev, c0


def replay_events(ev, c0, b0=None, b1=None, stub=None, audit=None):
    w = clk.window_index(c0)
    stub = stub or T.StubSolver()
    audit = audit or T.StubAudit()
    res = rp.replay_frequency(S.sources_from_events(ev), w * S.W_MS if b0 is None else b0, (w + 1) * S.W_MS if b1 is None else b1,
                              [clk.CoverageCell('c', [(0, 4 * 10 ** 18)], 3690939000)], frequency_khz=6140, model=MODEL,
                              solver=stub, role0_flags=audit)
    return res, stub, audit


@pytest.mark.parametrize('delta_ms,hint', [(1200, True), (150, True), (149.999999, False), (100, False), (-2000, False)])
def test_the_readiness_boundary_of_3_5_through_the_whole_replay(delta_ms, hint):
    """c completes delta after c - 1: the hint exists iff delta >= S1_MS = 150 ms (equality admits); a group that completes BEFORE
    its predecessor is processed first and gets no hint."""
    ev, c0 = two_group_block(int(round(delta_ms * 1e6)))
    res, stub, audit = replay_events(ev, c0)
    assert res.keys[c0].prev_used is hint and res.contexts[c0].used is hint
    want_reason = 'ready' if hint else 'not_ready'
    assert res.contexts[c0].reason == want_reason
    if delta_ms < 0:
        assert res.order.index(c0) < res.order.index(c0 - 1)
        assert [c['kind'] for c in stub.calls].count('pass1') == 0
    # the hint is the one of the spec's formula on the stub's pass-1 of c - 1
    if hint:
        g = res.merge.groups[c0 - 1]
        tails = ctxmod.tails_of(g)
        r1 = T.stub_r2(tails.tobytes(), None)
        assert res.contexts[c0].prev_unit == T._units_of_plain(tails, r1['ks'])
        assert res.keys[c0 - 1].prev_used is False                                 # c0 - 1 has no predecessor in this block: never chained


def test_an_unkeyed_predecessor_still_gives_the_hint():
    """The hint is used whether or not c - 1 was accepted (3.5): find a seed where c - 1 failed and c has a hint."""
    for seed in range(40):
        ev, c0 = two_group_block(1200 * 1000000)
        ev = {c0 - 1: S.in_time_events(c0 - 1, S.JL, seed=seed), c0: ev[c0]}
        res, _stub, _audit = replay_events(ev, c0)
        if not res.keys[c0 - 1].accepted:
            assert res.keys[c0].prev_used is True
            return
    pytest.fail('no unaccepted predecessor among 40 stub seeds')


def test_a_hint_for_a_group_that_is_not_ready_is_a_causality_error():
    ev, c0 = two_group_block(100 * 1000000)                                      # c0 completes 100 ms after c0 - 1: not ready

    class Eager(ctxmod.ContextProvider):
        def context_for(self, c):
            return ctxmod.PrevContext(48372, True, 'ready', c - 1)

    res = mg.merge_frequency(S.sources_from_events(ev))
    with pytest.raises(ctxmod.CausalityError):
        rp.forward_pass(res.groups, {c0}, model=MODEL, solver=T.StubSolver(), role0_flags=T.StubAudit(),
                        provider=Eager(res.groups, model=MODEL, solver=T.StubSolver()))


def test_a_hint_without_a_complete_predecessor_is_a_causality_error():
    ev, c0 = two_group_block(1200 * 1000000)
    del ev[c0 - 1]

    class Eager(ctxmod.ContextProvider):
        def context_for(self, c):
            return ctxmod.PrevContext(7, True, 'ready', c - 1)

    res = mg.merge_frequency(S.sources_from_events(ev))
    with pytest.raises(ctxmod.CausalityError):
        rp.forward_pass(res.groups, {c0}, model=MODEL, solver=T.StubSolver(), role0_flags=T.StubAudit(),
                        provider=Eager(res.groups, model=MODEL, solver=T.StubSolver()))


def test_a_copy_used_after_t_complete_is_a_causality_error():
    ev, c0 = two_group_block(1200 * 1000000)
    res = mg.merge_frequency(S.sources_from_events(ev))
    g = res.groups[c0]
    first_t = list(g.first_t)
    first_t[1] = g.t_complete + 1                                               # the copy fed to the solver arrived after t_complete
    groups = dict(res.groups)
    groups[c0] = dataclasses.replace(g, first_t=tuple(first_t))
    with pytest.raises(ctxmod.CausalityError):
        rp.forward_pass(groups, {c0}, model=MODEL, solver=T.StubSolver(), role0_flags=T.StubAudit())


def test_a_hint_from_a_group_later_in_the_forward_order_is_a_causality_error():
    """With a (planted) negative readiness budget assert_causal lets a hint through from a predecessor that completed after the group;
    the order assertion of the forward pass still stops it."""
    ev, c0 = two_group_block(-2000 * 1000000)
    res = mg.merge_frequency(S.sources_from_events(ev))
    provider = ctxmod.ContextProvider(res.groups, model=MODEL, solver=T.StubSolver(), s1_ns=-10 ** 10)
    with pytest.raises(ctxmod.CausalityError, match='later in the forward order'):
        rp.forward_pass(res.groups, {c0, c0 - 1}, model=MODEL, solver=T.StubSolver(), role0_flags=T.StubAudit(), provider=provider)


def test_a_group_that_is_not_complete_in_cannot_be_keyed_on_the_live_path():
    ev = {44406200: {0: S.in_time_events(44406200, S.JL)[0], 1: S.in_time_events(44406200, S.JL)[1], 2: []}}
    res = mg.merge_frequency(S.sources_from_events(ev))
    with pytest.raises(ctxmod.CausalityError):
        ctxmod.assert_causal(res.groups[44406200], None)


# ------------------------------------------------------------------------------------------------ the late layer, hand built

def late_events(c, seed, site=S.JL, late_phase=1):
    """Group c with phase 2 in time and one phase arriving 6 s after t_ref: complete_any and not complete_in."""
    ev = S.in_time_events(c, site, seed=seed)
    ev[late_phase] = [(t + 6 * 10 ** 9, s, d) for t, s, d in ev[late_phase]]
    return ev


def test_the_late_layer_takes_its_hint_from_any_complete_any_predecessor_with_no_ordering_test():
    c0 = 44406200
    ev = {c0 - 1: late_events(c0 - 1, 1), c0: late_events(c0, 2), c0 + 1: late_events(c0 + 1, 3)}
    # c0 + 2 follows a PARTIAL group (phase 2 only); c0 + 4 follows nothing
    ev[c0 + 2] = {0: [], 1: [], 2: S.in_time_events(c0 + 2, S.JL, seed=4)[2]}
    ev[c0 + 3] = late_events(c0 + 3, 5)
    ev[c0 + 5] = late_events(c0 + 5, 6)
    res, stub, audit = replay_events(ev, c0)
    assert res.keys == {} and set(res.late_keys) == {c0 - 1, c0, c0 + 1, c0 + 3, c0 + 5}
    used = {c: k.prev_used for c, k in res.late_keys.items()}
    assert used == {c0 - 1: False, c0: True, c0 + 1: True, c0 + 3: False, c0 + 5: False}
    for c in (c0, c0 + 1):
        prev = res.merge.groups[c - 1]
        tails = np.ascontiguousarray(prev.du3_any()[:, 698:714])
        assert res.late_contexts[c].prev_unit == T._units_of_plain(tails, T.stub_r2(tails.tobytes(), None)['ks'])
    # the statuses S3/S4 follow the offline acceptance, S5 the partial group
    st = statuses(res)
    assert st[c0 + 2] == 'S5'
    for c in res.late_keys:
        assert st[c] == ('S3' if res.late_keys[c].accepted else 'S4')


def test_a_late_group_inside_the_in_time_layer_is_not_a_hint_source_without_readiness():
    """In the in-time layer a predecessor that is complete only late supplies no hint (3.5 table, last row)."""
    c0 = 44406200
    ev = {c0 - 1: late_events(c0 - 1, 1), c0: S.in_time_events(c0, S.JL, seed=2)}
    res, _stub, _audit = replay_events(ev, c0)
    assert res.keys[c0].prev_used is False and res.contexts[c0].reason == 'late'


def test_groups_that_are_not_late_are_refused_by_the_late_layer():
    ev, c0 = two_group_block(1200 * 1000000)
    res = mg.merge_frequency(S.sources_from_events(ev))
    with pytest.raises(ValueError):
        rp.late_layer(res.groups, [c0], model=MODEL, solver=T.StubSolver(), role0_flags=T.StubAudit())


# ------------------------------------------------------------------------------------------------ outside the block, edge windows

def test_a_complete_group_outside_every_window_is_not_keyed_but_still_gives_the_hint():
    w = clk.window_index(44406200)
    first = clk.window_counters(w)[0]
    ev = {first - 1: S.in_time_events(first - 1, S.JL, seed=1), first: S.in_time_events(first, S.JL, seed=2)}
    res, stub, _audit = replay_events(ev, first)
    assert res.outside_complete_in == [first - 1] and set(res.keys) == {first}
    assert res.keys[first].prev_used is True and res.contexts[first].reason == 'ready'
    rows = {r['counter'] for r in rp.group_table_rows(res)}
    assert first - 1 not in rows and first in rows and len(rows) == 250
    urows = rp.unit_rows(res.merge.groups)
    assert {(c, p) for c, p, _d, _t in urows} == {(first - 1, p) for p in range(3)} | {(first, p) for p in range(3)}
    assert res.units_outside == 3 and res.label_outside == 1 and res.summary()['outside_complete_in'] == 1
    assert res.summary()['units_outside_block'] == 3


def test_a_late_group_outside_every_window_is_not_keyed_not_scored_but_still_gives_the_hint():
    """The late-layer twin of the test above (3.9, 4.2-4.4): a complete_any, not complete_in group whose counter lies in no window of
    the block is neither keyed offline nor given a groups row; it still supplies the hint of its successor (c - 1 is complete_any)."""
    w = clk.window_index(44406200)
    first = clk.window_counters(w)[0]
    ev = {first - 1: late_events(first - 1, 1), first: late_events(first, 2)}
    res, stub, audit = replay_events(ev, first)
    assert res.keys == {} and set(res.late_keys) == {first} and res.merge.groups[first - 1].complete_any
    assert not res.merge.groups[first - 1].complete_in and not res.merge.groups[first].complete_in
    assert res.late_keys[first].prev_used is True and res.late_contexts[first].reason == 'ready'
    assert set(res.late_accepted) == {first} and res.summary()['late_keyed'] == 1
    # the stub saw exactly the pass-1 of the outside group (its tails are the hint source) and the pass-2 of the one group in the window
    assert [c['kind'] for c in stub.calls] == ['pass1', 'pass2'] and len(audit.calls) >= 1
    nm = {c: S.naive_merge(ev[c]) for c in ev}                                  # the expected key, from the raw events
    tails = {c: np.stack([np.frombuffer(nm[c]['anyu'][p], np.uint8)[698:714] for p in range(3)]).tobytes() for c in ev}
    hint = T._units_of_plain(np.frombuffer(tails[first - 1], np.uint8).reshape(3, 16), T.stub_r2(tails[first - 1], None)['ks'])
    want = T.oracle_la(b''.join(nm[first]['anyu'][p] for p in range(3)), tails[first], hint)
    assert bytes(res.late_keys[first].ks) == want['ks'] and res.late_keys[first].accepted is want['accepted']
    assert res.late_contexts[first].prev_unit == hint
    rows = {r['counter']: r for r in rp.group_table_rows(res)}
    assert first - 1 not in rows and rows[first]['status'] == ('S3' if res.late_accepted[first] else 'S4') and len(rows) == 250
    assert res.units_outside == 3 and res.summary()['units_outside_block'] == 3 and res.outside_complete_in == []


@pytest.mark.parametrize('offset_ns,complete_in', [(3600000000, True), (3999999999, True), (4000000000, True), (4000000001, False)])
def test_the_literal_D_of_4000_ms_and_no_latency_margin_reach_the_replay_with_equality_admitting(offset_ns, complete_in):
    """3.3 and 3.7 through the glue: phase 0 arrives offset_ns after the first phase-2 copy (t_ref). Units up to and including
    t_ref + 4000 ms are admitted: no other D (3500, 3999) and no LAMBDA margin (500 ms would put the cutoff at 3500 ms) is in use."""
    c0 = 44406200
    ev = S.in_time_events(c0, S.JL, seed=3)
    t_ref = ev[2][0][0]
    ev[0] = [(t_ref + offset_ns, s, d) for _t, s, d in ev[0]]
    res, _stub, _audit = replay_events({c0: ev}, c0)
    g = res.merge.groups[c0]
    assert g.t_ref == t_ref and g.cutoff == t_ref + 4000 * 10 ** 6 and g.complete_in is complete_in and g.complete_any
    assert (c0 in res.keys) is complete_in and (c0 in res.late_keys) is (not complete_in)
    assert statuses(res)[c0] == ('S1' if complete_in and res.keys[c0].accepted else 'S2' if complete_in else
                                 ('S3' if res.late_accepted[c0] else 'S4'))
    if complete_in:
        assert res.keys[c0].t_complete_ns == t_ref + offset_ns                      # the last admitted unit is the one at the cutoff


def test_the_keys_records_are_ascending_by_counter_when_the_forward_order_is_not(tmp_path):
    """The forward order is (t_complete, c); a group that completes BEFORE its predecessor is keyed first. The records of the keys file
    are nevertheless ascending by counter (the writer refuses anything else)."""
    ev, c0 = two_group_block(-2000 * 1000000)
    res, _stub, _audit = replay_events(ev, c0)
    assert res.order == [c0, c0 - 1] and list(res.keys) == [c0, c0 - 1]               # the dict follows the forward order
    assert [k.counter for k in res.key_records()] == [c0 - 1, c0]
    cells = [{'stem': st.stem, 'wav_sha256': '0' * 64, 'receipt_sha256': '1' * 64, 'timing_csv_sha256': None,
              'data_units_npz_sha256': '2' * 64, 'msc_bin_sha256': '3' * 64} for st in S.sources_from_events(ev)]
    rp.write_outputs(res, tmp_path, sidecar_cells=cells, manifest_commit=None, spec_sha256='4' * 64)
    with np.load(tmp_path / 'keys_6140.npz', allow_pickle=False) as z:
        assert z['counters'].tolist() == [c0 - 1, c0]
        assert bytes(z['ks'][0]) == bytes(res.keys[c0 - 1].ks) and bytes(z['ks'][1]) == bytes(res.keys[c0].ks)


def test_edge_windows_are_keyed_listed_and_labelled_but_left_out_of_the_rows(tmp_path):
    blk = block_of(3, n_windows=3)
    b0, b1 = blk['b0'] + 60000, blk['b1'] - 90000                              # window 0 and window 2 are edge windows
    res, _stub, _audit = run(blk, b0, b1)
    assert [w.edge for w in res.windows] == [True, False, True]
    assert all(r['edge'] is e for r, e in zip(res.label_rows, [True, False, True]))
    rows = rp.group_table_rows(res)
    assert len(rows) == 750 and [r['edge'] for r in rows[:250]] == [1] * 250 and [r['edge'] for r in rows[250:500]] == [0] * 250
    keyed = T.window_set(res.windows)
    orc = T.oracle_replay(blk['events'], blk['counters'], keyed, [(sp, kd) for sp, kd in blk['cells']])
    assert set(res.keys) == set(orc['keys'])                                    # edge-window groups are keyed too
    doc = rp.coverage_document(res, valid=True, reasons=[], spec_sha256='0' * 64)
    assert doc['total']['windows'] == 1 and doc['total']['airtime_groups'] == 250 and len(doc['windows']) == 3
    middle = [c for c in blk['counters'] if clk.window_index(c) == res.windows[1].index]
    want = {s: sum(1 for c in middle if orc['status'][c] == s) for s in ('S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7')}
    assert doc['total']['S'] == want and sum(want.values()) == 250


# ------------------------------------------------------------------------------------------------ the pieces compose without a side effect

def test_the_replay_is_deterministic_and_does_not_modify_its_inputs():
    blk = block_of(5)
    before = [(s.counters.copy(), s.t_a.copy(), s.du.copy()) for s in blk['sources']]
    r1, _s1, _a1 = run(blk)
    r2, _s2, _a2 = run(blk)
    assert [bytes(k.ks) for k in r1.key_records()] == [bytes(k.ks) for k in r2.key_records()]
    assert statuses(r1) == statuses(r2) and r1.order == r2.order
    for s, (c, t, d) in zip(blk['sources'], before):
        assert np.array_equal(s.counters, c) and np.array_equal(s.t_a, t) and np.array_equal(s.du, d)


def test_latencies_cover_every_keyed_group_and_are_not_part_of_any_record():
    blk = block_of(2)
    res, _stub, _audit = run(blk)
    assert len(res.latencies_s) == len(res.keys) and all(x >= 0 for x in res.latencies_s)


class SleepySolver(T.StubSolver):
    """The stub solver with a wall-clock cost: pass_2_s for a call that carries a hint argument (pass-2), pass_1_s for the others."""

    def __init__(self, pass_2_s, pass_1_s):
        super().__init__()
        self.pass_2_s, self.pass_1_s = pass_2_s, pass_1_s

    def __call__(self, tails, model, present=None, alternatives=6, **kw):
        time.sleep(self.pass_2_s if 'prev_unit' in kw else self.pass_1_s)
        return super().__call__(tails, model, present=present, alternatives=alternatives, **kw)


class SleepyAudit(T.StubAudit):
    """The stub audit with a wall-clock cost per call: the first call on a group's unit bytes (the top candidate) takes
    first_base_s + first_step_s * (number of groups seen before it), every later call on the same bytes (an alternative) later_s."""

    def __init__(self, first_base_s, first_step_s, later_s):
        super().__init__()
        self.base, self.step, self.later = first_base_s, first_step_s, later_s
        self.seen = []

    def __call__(self, items, *rest):
        du = np.ascontiguousarray(items[0][0], np.uint8).tobytes()
        if du in self.seen:
            time.sleep(self.later)
        else:
            time.sleep(self.base + self.step * len(self.seen))
            self.seen.append(du)
        return super().__call__(items, *rest)


def test_C10_the_latency_of_a_group_is_pass2_plus_the_audit_of_the_top_candidate_and_nothing_else():
    """3.4 and 7 (C10): wall seconds of pass-2 PLUS the isolated audit of the top candidate. Pass-1 of the predecessor (a different
    call, 1.2 s earlier on the live path) and the offline audits of the alternatives are not part of it. Four consecutive groups,
    one of which fails its top candidate (the oracle says which) so that one alternative is audited offline."""
    c0 = 44406200
    ev = {c0 + i: S.in_time_events(c0 + i, S.JL, seed=7 + i) for i in range(4)}
    w = clk.window_index(c0)
    orc = T.oracle_replay(ev, list(ev), T.window_set(clk.block_windows(w * S.W_MS, (w + 1) * S.W_MS)),
                          [([(0, 4 * 10 ** 18)], 3690939000)])
    assert [len(orc['keys'][c0 + i]['audited']) for i in range(4)] == [1, 2, 1, 1]            # one alternative audit, in group 1
    assert [orc['keys'][c0 + i]['prev_used'] for i in range(4)] == [False, True, True, True]  # three pass-1 calls
    pass_2_s, first_base_s, first_step_s, extra_s = 0.010, 0.020, 0.030, 0.400
    stub = SleepySolver(pass_2_s, pass_1_s=extra_s)
    audit = SleepyAudit(first_base_s, first_step_s, later_s=extra_s)
    res, _stub, _audit = replay_events(ev, c0, stub=stub, audit=audit)
    assert res.order == [c0 + i for i in range(4)] and len(res.latencies_s) == 4
    assert len(audit.seen) == 4 and [c['kind'] for c in stub.calls].count('pass1') == 3
    for i, got in enumerate(res.latencies_s):
        floor = pass_2_s + first_base_s + first_step_s * i                                    # pass-2 plus the top-candidate audit
        assert floor <= got < floor + 0.5 * extra_s, (i, got, floor)                          # no pass-1 and no alternative audit in it


def test_importing_the_replay_module_imports_no_frozen_script():
    import subprocess
    import sys
    code = ('import sys; sys.path.insert(0, %r); import m1lib.replay; '
            'print([m for m in ("group_text_keys", "group_key_audit", "group_store", "keyed_listen") if m in sys.modules])' % str(S.M1))
    out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, check=True).stdout.strip()
    assert out == '[]'
