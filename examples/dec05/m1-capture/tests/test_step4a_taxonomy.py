"""Step 4a, group status taxonomy (ANALYSIS-SPEC 4.2; test T8): statuses S1..S7 partition the 250 counters of every window, S6 and S7
follow covered(c), late groups S3 and S4 only when complete_any and not complete_in, the sub-counts of 4.2, and the refusals of the
layer. Expected values are written from the spec text: a plain-loop reference of the merge (3.3) and of covered(c) in integer
ns, the threshold 5.0 on float32 values, and hand-built scenarios; nothing is the implementation's own output."""
import random
from collections import Counter

import numpy as np
import pytest

import step4a_support as S
from m1lib import clock as clk
from m1lib import coverage as cv
from m1lib import merge as mg
from m1lib import taxonomy as tx

W0 = 5988072


def facts_of(**kw):
    base = dict(counter=0, accepted=True, choice=0, alt_choice=-1, rescue=0, margin5=8.0, margin8=8.0, prov='text', prev_used=False)
    base.update(kw)
    return tx.make_facts(**base)


def cell_covering(lo_s, hi_s, kd_ns=3690939000):
    """clock.CoverageCell with one span [lo, hi] given in seconds relative to the window start."""
    t0 = W0 * S.W_MS * 1000000
    return clk.CoverageCell('jl1edu-6140-20261204T220059Z', [(t0 + int(lo_s * 1e9), t0 + int(hi_s * 1e9))], kd_ns)


# ------------------------------------------------------------------------------------------------ the table of 4.2, one group each

def scenario():
    """One window, ten hand-built groups on its first ten counters and a cell that records the whole window."""
    cs = S.window_counters_naive(W0)
    assert len(cs) == 250
    ev = {}
    for c in cs[:6]:
        ev[c] = S.in_time_events(c)
    ev[cs[6]] = S.in_time_events(cs[6], seed=6)                     # late: phase 0 only after t_ref + D
    ev[cs[7]] = S.in_time_events(cs[7], seed=7)
    for c in (cs[6], cs[7]):
        t, s, d = ev[c][0][0]
        ev[c][0] = [(t + 6000000000, s, d)]
    ev[cs[8]] = {0: S.in_time_events(cs[8])[0]}                     # phase 0 only
    e9 = S.in_time_events(cs[9])
    ev[cs[9]] = {0: e9[0], 2: e9[2]}                                # phases 0 and 2
    facts = {
        cs[0]: facts_of(counter=cs[0]),                                                            # S1 m8hi
        cs[1]: facts_of(counter=cs[1], margin8=3.0),                                               # S1 m8lo
        cs[2]: facts_of(counter=cs[2], prov='idle', margin5=None, margin8=None),                   # S1 idle
        cs[3]: facts_of(counter=cs[3], accepted=False, choice=-1, margin5=9.0, margin8=9.0),       # S2 audit fail
        cs[4]: facts_of(counter=cs[4], accepted=False, margin5=4.0, margin8=4.0),                  # S2 margin fail
        cs[5]: facts_of(counter=cs[5], accepted=False, choice=-1, alt_choice=3, rescue=1),         # S2 audit fail, rescue
    }
    late = {cs[6]: True, cs[7]: False}
    res = mg.merge_frequency(S.sources_from_events(ev))
    windows = S.one_window(W0)
    return cs, res, facts, late, windows


def test_T8_each_status_of_the_table_with_the_substrata():
    cs, res, facts, late, windows = scenario()
    cells = [cell_covering(-100, 400)]
    blk = tx.classify_block(windows, res.groups, facts, late, cells)
    by = {g.counter: g for g in blk.by_window[W0]}
    assert [by[c].status for c in cs[:10]] == ['S1', 'S1', 'S1', 'S2', 'S2', 'S2', 'S3', 'S4', 'S5', 'S5']
    assert [by[c].stratum for c in cs[:3]] == ['m8hi', 'm8lo', 'idle']
    assert [by[c].s2_kind for c in cs[3:6]] == ['audit_fail', 'margin_fail', 'audit_fail']
    assert [by[c].rescue for c in cs[3:6]] == [0, 0, 1]
    assert [by[c].late_accepted for c in cs[6:8]] == [True, False]
    assert all(by[c].status == 'S6' for c in cs[10:])                # nothing held and covered
    counts = tx.status_counts(blk.by_window[W0])
    assert counts == {'S1': 3, 'S2': 3, 'S3': 1, 'S4': 1, 'S5': 2, 'S6': 240, 'S7': 0}
    assert sum(counts.values()) == 250
    assert [by[c].held_units for c in cs[:10]] == [3, 3, 3, 3, 3, 3, 3, 3, 1, 2]
    assert blk.anomalies == {} and blk.outside == []


def test_T8_the_same_groups_with_a_cell_that_ends_mid_window_split_S6_and_S7_by_covered():
    cs, res, facts, late, windows = scenario()
    cells = [cell_covering(-100, 150)]
    blk = tx.classify_block(windows, res.groups, facts, late, cells)
    nothing = [g for g in blk.by_window[W0] if g.counter not in cs[:10]]
    assert len(nothing) == 240
    for g in nothing:
        want = S.naive_covered(g.counter, [([(S.W_MS * 1000000 * W0 - 100 * 10 ** 9, S.W_MS * 1000000 * W0 + 150 * 10 ** 9)], 3690939000)])
        assert g.covered is want and g.status == ('S6' if want else 'S7')
    st = Counter(g.status for g in nothing)
    assert st['S6'] > 0 and st['S7'] > 0 and st['S6'] + st['S7'] == 240
    # the groups with data keep their statuses whatever covered says: a held unit makes it S1..S5, not S6/S7
    assert [g.status for g in blk.by_window[W0] if g.counter in cs[:10]] == ['S1', 'S1', 'S1', 'S2', 'S2', 'S2', 'S3', 'S4', 'S5', 'S5']


def test_T8_covered_is_exact_at_the_boundaries_and_needs_one_segment():
    """covered(c) iff a cell has ONE span with a <= T + kd - 0.8 s and T + 0.8 s + kd <= b (integer ns); one ns less fails, a gap between
    two segments is unrecorded time, and a cell with no span covers nothing."""
    c = S.window_counters_naive(W0)[100]
    t, kd = S.counter_time_ns(c), 3690939000
    lo, hi = t + kd - 800000000, t + kd + 800000000
    ev, windows = {}, S.one_window(W0)
    res = mg.merge_frequency(S.sources_from_events(ev))
    def status(cells):
        blk = tx.classify_block(windows, res.groups, {}, {}, cells)
        return {g.counter: g for g in blk.by_window[W0]}[c].status
    mk = lambda spans: clk.CoverageCell('jl1edu-6140-20261204T220059Z', spans, kd)
    assert status([mk([(lo, hi)])]) == 'S6'                                  # exactly on both boundaries
    assert status([mk([(lo + 1, hi)])]) == 'S7'                              # one ns late at the start
    assert status([mk([(lo, hi - 1)])]) == 'S7'                              # one ns short at the end
    assert status([mk([(lo - 10 ** 9, t + kd), (t + kd + 1, hi + 10 ** 9)])]) == 'S7'     # straddles two segments
    assert status([mk([])]) == 'S7' and status([]) == 'S7'
    # either cell may cover it; each uses its own Kd
    other = clk.CoverageCell('edo-6140-20261204T220757Z', [(lo - 5, hi + 5)], kd)
    assert status([mk([(lo + 1, hi)]), other]) == 'S6'
    shifted = clk.CoverageCell('edo-6140-20261204T220757Z', [(lo + 1000, hi + 1000)], kd + 1000)
    assert status([shifted]) == 'S6'


def test_T8_a_group_with_data_is_never_S6_or_S7_even_outside_every_cell():
    cs, res, facts, late, windows = scenario()
    blk = tx.classify_block(windows, res.groups, facts, late, [])
    by = {g.counter: g for g in blk.by_window[W0]}
    assert Counter(g.status for g in by.values()) == {'S1': 3, 'S2': 3, 'S3': 1, 'S4': 1, 'S5': 2, 'S7': 240}
    assert not any(by[c].covered for c in cs)


# ------------------------------------------------------------------------------------------------ sub-counts and margins

@pytest.mark.parametrize('m8,stratum', [
    (5.0, 'm8hi'), (4.999999, 'm8lo'), (5.000001, 'm8hi'), (4.9999999, 'm8hi'), (0.0, 'm8lo'), (60.0, 'm8hi'), (-1.5, 'm8lo')])
def test_T8_stratum_is_decided_on_the_float32_margin8_against_5(m8, stratum):
    """float32(4.9999999) is 5.0 (accepted as margin8 >= 5.0 on the float32 value), float32(4.999999) is below."""
    f = facts_of(margin8=m8)
    assert tx.margin8_stratum(f) == stratum == ('m8hi' if np.float32(m8) >= np.float32(5.0) else 'm8lo')


def test_T8_idle_is_its_own_stratum_whatever_its_margin():
    for m8 in (None, np.inf, 2.0, 50.0):
        f = facts_of(prov='idle', margin5=None, margin8=m8)
        assert tx.margin8_stratum(f) == 'idle'
    f = facts_of(prov='idle', margin5=np.inf, margin8=np.inf)
    assert f.margin5 == np.float32(np.inf) and f.accepted


def test_T8_margin5_gate_exactly_5_0_is_accepted_and_4_999999_is_a_margin_failure():
    assert facts_of(margin5=5.0).accepted is True
    assert facts_of(margin5=4.9999999).accepted is True                        # float32 rounds it to 5.0
    f = facts_of(margin5=4.999999, accepted=False)
    assert f.accepted is False
    with pytest.raises(ValueError):
        facts_of(margin5=4.999999, accepted=True)
    with pytest.raises(ValueError):
        facts_of(margin5=5.0, accepted=False)


def test_T8_s2_split_audit_fail_margin_fail_and_the_rescue_line():
    cs, res, facts, late, windows = scenario()
    blk = tx.classify_block(windows, res.groups, facts, late, [cell_covering(-100, 400)])
    acc = cv.account_classes(blk.by_window[W0], 250, index=W0)
    assert (acc.S1_m8hi, acc.S1_idle, acc.S1_m8lo, acc.S1_m8) == (1, 1, 1, 2)
    assert (acc.S2_audit_fail, acc.S2_margin_fail, acc.rescue) == (2, 1, 1)   # the rescue group is inside S2 audit_fail, in no S1
    assert acc.S['S1'] == 3 and acc.S['S2'] == 3
    assert acc.tally.Wresc.sum() == 60 and acc.tally.Waf.sum() == 120 and acc.tally.Wmf.sum() == 60
    assert acc.tally.Wkeyed.sum() == 180 and acc.tally.R1_8.sum() == 30


def test_T8_rescue_field_that_differs_from_the_rule_is_an_anomaly_and_changes_no_status():
    """The stored rescue is the count (step-2 issue 14); a stored value that differs from the rule of 3.6 item 4 is listed as
    rescue_field_mismatch and moves no group between statuses."""
    cs, res, facts, late, windows = scenario()
    facts = dict(facts)
    facts[cs[3]] = facts_of(counter=cs[3], accepted=False, choice=-1, alt_choice=2, rescue=0, margin5=9.0)   # the rule says rescue 1
    facts[cs[0]] = facts_of(counter=cs[0], rescue=1)                                                        # choice 0 cannot be a rescue
    blk = tx.classify_block(windows, res.groups, facts, late, [cell_covering(-100, 400)])
    assert blk.anomalies == {'rescue_field_mismatch': sorted([cs[0], cs[3]])}
    by = {g.counter: g for g in blk.by_window[W0]}
    assert by[cs[3]].status == 'S2' and by[cs[3]].rescue == 0 and by[cs[0]].status == 'S1' and by[cs[0]].rescue == 0
    facts[cs[4]] = facts_of(counter=cs[4], accepted=False, margin5=4.0, rescue=1)                           # margin failure with rescue
    with pytest.raises(ValueError):
        tx.classify_block(windows, res.groups, facts, late, [cell_covering(-100, 400)])


# ------------------------------------------------------------------------------------------------ refusals of the layer

def test_T8_refuses_a_complete_in_group_without_key_facts():
    cs, res, facts, late, windows = scenario()
    facts = dict(facts)
    del facts[cs[0]]
    with pytest.raises(ValueError, match='no key facts'):
        tx.classify_block(windows, res.groups, facts, late, [])


def test_T8_refuses_key_facts_for_a_group_that_is_not_complete_in():
    cs, res, facts, late, windows = scenario()
    for c in (cs[6], cs[8], cs[30], 12345):
        f = dict(facts)
        f[c] = facts_of(counter=c)
        with pytest.raises(ValueError, match='not complete_in'):
            tx.classify_block(windows, res.groups, f, late, [])


def test_T8_refuses_a_late_group_without_its_offline_acceptance_and_a_stray_late_flag():
    cs, res, facts, late, windows = scenario()
    with pytest.raises(ValueError, match='offline acceptance'):
        tx.classify_block(windows, res.groups, facts, {cs[6]: True}, [])
    for c in (cs[0], cs[8], cs[40]):
        l2 = dict(late)
        l2[c] = True
        with pytest.raises(ValueError, match='not late groups'):
            tx.classify_block(windows, res.groups, facts, l2, [])


def test_T8_refuses_key_records_that_break_rule_LA_or_the_field_set():
    with pytest.raises(ValueError):
        facts_of(choice=1)                                          # a legacy batch-format choice
    with pytest.raises(ValueError):
        facts_of(choice=-2)
    with pytest.raises(ValueError):
        facts_of(choice=0, alt_choice=2)                            # alternatives are audited only for a choice -1
    with pytest.raises(ValueError):
        facts_of(accepted=False, choice=-1, alt_choice=6)
    with pytest.raises(ValueError):
        facts_of(accepted=False, choice=-1, alt_choice=0)
    with pytest.raises(ValueError):
        facts_of(rescue=2)
    with pytest.raises(ValueError):
        facts_of(accepted=True, choice=-1)                          # accepted with a failed top audit
    with pytest.raises(ValueError):
        facts_of(prov='prior')
    with pytest.raises(ValueError):
        facts_of(margin5=float('nan'))
    with pytest.raises(ValueError):
        facts_of(margin8=float('nan'))
    with pytest.raises(ValueError):
        facts_of(margin5=None)                                      # a text group has margins
    with pytest.raises(ValueError):
        facts_of(margin8=float('inf'))                              # +inf belongs to idle provenance only
    f = facts_of(prov='idle', margin5=None, margin8=None, accepted=True)
    assert f.accepted and f.prov == 'idle'
    f = facts_of(prov='idle', margin5=None, margin8=None, accepted=False, choice=-1)
    assert not f.accepted                                           # idle is accepted without a margin but not without the audit
    with pytest.raises(ValueError):
        facts_of(prov='idle', margin5=None, margin8=None, accepted=False)


def test_T8_facts_from_keys_records_and_tables_round_trip_and_refuse_duplicates():
    from m1lib import keys as keymod

    class Rec:
        def __init__(self, c, **kw):
            d = dict(counter=c, ks=bytes(16), accepted=True, choice=0, alt_choice=-1, rescue=0, margin5=np.float32(8.0),
                     margin8=np.float32(7.0), prov='text', prev_used=True)
            d.update(kw)
            self.__dict__.update(d)
    recs = [Rec(10), Rec(11, accepted=False, choice=-1, alt_choice=2, rescue=1, margin5=np.float32(6.0))]
    f = tx.facts_from_group_keys(recs)
    assert sorted(f) == [10, 11] and f[10].prev_used is True and f[11].rescue == 1
    with pytest.raises(ValueError):
        tx.facts_from_group_keys([Rec(10), Rec(10)])
    gk = [keymod.GroupKey(counter=r.counter, ks=bytes(16), accepted=r.accepted, choice=r.choice, alt_choice=r.alt_choice,
                          rescue=r.rescue, margin5=r.margin5, margin8=r.margin8, margin5_f64=float(r.margin5), prov=r.prov,
                          prev_used=r.prev_used, t_complete_ns=5, flags=(), ncands=6) for r in recs]
    f2 = tx.facts_from_group_keys(gk)
    assert f2 == f


def test_T8_a_choice_outside_0_and_minus_1_is_refused_by_its_own_check_whatever_the_rest_of_the_record_says():
    """facts_of(choice=1) with the default accepted=True is also refused by the accepted-consistency check, so that test cannot tell the
    two checks apart. Here the rest of the record is consistent with every other rule (accepted False, no alternative, no rescue, a
    passing margin), so only the range check of choice can refuse it."""
    for choice in (1, 2, 3, 5, 6, 100, -2, -3, -100):
        with pytest.raises(ValueError, match='rule LA writes 0 or -1 only'):
            facts_of(accepted=False, choice=choice)
        with pytest.raises(ValueError, match='rule LA writes 0 or -1 only'):
            facts_of(accepted=False, choice=choice, margin5=3.0, margin8=3.0)
        with pytest.raises(ValueError, match='rule LA writes 0 or -1 only'):
            facts_of(accepted=False, choice=choice, prov='idle', margin5=None, margin8=None)
    assert facts_of(accepted=False, choice=-1).choice == -1 and facts_of().choice == 0
    assert facts_of(accepted=False, choice=np.int16(-1)).choice == -1                 # a keys-file value (int16) is accepted


def test_T8_facts_from_keys_table_takes_every_field_from_its_own_column(tmp_path):
    """No other test calls facts_from_keys_table. The table of a keys file has margin5 and margin8 and prev_used columns of its own; each
    fact comes from its own column, an idle group keeps its +inf margins, and a counter without a provenance is refused."""
    from m1lib import keys as keymod
    inf = float('inf')
    # (counter, accepted, choice, alt_choice, rescue, margin5, margin8, prov, prev_used): margin5 differs from margin8 and prev_used
    # from accepted, rescue and choice, in both directions
    spec = [(100, True, 0, -1, 0, 52.5, 7.25, 'text', True),
            (101, True, 0, -1, 0, 5.0, 61.0, 'text', False),
            (102, False, 0, -1, 0, 4.5, 30.0, 'text', True),
            (103, False, -1, 2, 1, 9.0, 3.25, 'text', False),
            (104, False, -1, -1, 0, 6.0, 1.5, 'text', True),
            (105, False, -1, 4, 0, 2.5, 8.0, 'text', False),
            (106, True, 0, -1, 0, inf, inf, 'idle', True),
            (107, True, 0, -1, 0, inf, inf, 'idle', False)]
    recs = [keymod.GroupKey(counter=c, ks=bytes(16), accepted=a, choice=ch, alt_choice=alt, rescue=r, margin5=np.float32(m5),
                            margin8=np.float32(m8), margin5_f64=float(np.float32(m5)), prov=pv, prev_used=pu, t_complete_ns=1000 + c,
                            flags=(), ncands=6) for c, a, ch, alt, r, m5, m8, pv, pu in spec]
    path = tmp_path / 'keys_6140.npz'
    keymod.write_keys_npz(path, recs)
    table = keymod.read_keys_npz(path)
    prov = {c: pv for c, _a, _ch, _alt, _r, _m5, _m8, pv, _pu in spec}
    got = tx.facts_from_keys_table(table, prov)
    assert sorted(got) == [s[0] for s in spec]
    for c, a, ch, alt, r, m5, m8, pv, pu in spec:
        f = got[c]
        assert (f.counter, f.accepted, f.choice, f.alt_choice, f.rescue, f.prov) == (c, a, ch, alt, r, pv), c
        assert f.margin5 == np.float32(m5) and f.margin8 == np.float32(m8) and f.margin5.dtype == np.float32, c
        assert f.prev_used is pu and f.accepted is a, c
    assert got[102].margin5 == np.float32(4.5) and got[102].margin8 == np.float32(30.0)          # not the other column
    assert got == tx.facts_from_group_keys(recs)                                                 # the in-memory records agree
    with pytest.raises(ValueError, match='no provenance'):
        tx.facts_from_keys_table(table, {c: v for c, v in prov.items() if c != 104})
    assert tx.facts_from_keys_table(table, {**prov, 999: 'text'}).keys() == got.keys()     # an extra provenance is ignored
    # the stored rescue field is the count, whatever the rule says (step-2 spec issue 14): a table whose stored field differs from the
    # rule of 3.6 item 4 keeps the stored value in the facts (the mismatch is an anomaly of classify_block, not a correction here)
    tampered = keymod.read_keys_npz(path)
    tampered.rescue = tampered.rescue.copy()
    row = {c: i for i, c in enumerate(tampered.counters.tolist())}
    tampered.rescue[row[103]], tampered.rescue[row[102]] = 0, 1                                  # the rule says 1 and 0
    kept = tx.facts_from_keys_table(tampered, prov)
    assert (kept[103].rescue, kept[102].rescue) == (0, 1) and kept[100].rescue == 0 and kept[104].rescue == 0


def test_T8_check_partition_names_a_broken_window():
    cs, res, facts, late, windows = scenario()
    blk = tx.classify_block(windows, res.groups, facts, late, [cell_covering(-100, 400)])
    cl = blk.by_window[W0]
    assert tx.check_partition(cl, 250) is True
    with pytest.raises(tx.PartitionError):
        tx.check_partition(cl[:-1], 250)
    with pytest.raises(tx.PartitionError):
        tx.check_partition(cl + cl[:1], 251)
    with pytest.raises(tx.PartitionError):
        tx.check_partition([cl[0]] * 250, 250)
    import copy
    bad = copy.copy(cl[3])
    bad.status = 'S9'
    with pytest.raises(tx.PartitionError):
        tx.check_partition(cl[:3] + [bad] + cl[4:], 250)
    with pytest.raises(tx.PartitionError):
        cv.account_classes(cl[:249], 250)


def test_T8_counters_of_the_merge_outside_the_block_are_listed_and_not_scored():
    cs, res, facts, late, windows = scenario()
    stray = S.window_counters_naive(W0 + 3)[5]
    ev = {stray: S.in_time_events(stray)}
    res2 = mg.merge_frequency(S.sources_from_events(ev))
    merged = dict(res.groups)
    merged.update(res2.groups)
    blk = tx.classify_block(windows, merged, facts, late, [cell_covering(-100, 400)])
    assert blk.outside == [stray]
    assert sum(len(v) for v in blk.by_window.values()) == 250
    with pytest.raises(ValueError):
        f2 = dict(facts)
        f2[stray] = facts_of(counter=stray)
        tx.classify_block(windows, merged, f2, late, [])


# ------------------------------------------------------------------------------------------------ random blocks against a plain loop

def naive_expectations(block, seed):
    """Per counter: the status and everything the scorer reads, from the raw events by the rules of 3.3 and 4.2 written as plain
    loops, plus the random key facts and late flags the test hands to the layer."""
    rng = random.Random(seed ^ 0x5EED)
    out, facts, late = {}, {}, {}
    for c in block['counters']:
        nm = S.naive_merge(block['events'][c])
        cov = S.naive_covered(c, block['cells'])
        if nm['complete_in']:
            f = S.random_facts(rng, c)
            facts[c] = tx.make_facts(**f)
            status = 'S1' if f['accepted'] else 'S2'
            units = [nm['adm'][p] for p in range(3)]
        elif nm['complete_any']:
            late[c] = bool(rng.random() < 0.4)
            status = 'S3' if late[c] else 'S4'
            units = [nm['anyu'][p] for p in range(3)]
        elif nm['held_bits']:
            status = 'S5'
            units = [nm['anyu'][p] for p in range(3) if nm['anyu'][p] is not None]
        else:
            status, units = ('S6' if cov else 'S7'), []
        out[c] = dict(nm=nm, status=status, units=units, covered=cov)
    return out, facts, late


@pytest.mark.parametrize('seed', range(30))
def test_T8_random_blocks_statuses_partition_the_250_counters_and_follow_the_rules(seed):
    block = S.random_block(seed, n_windows=2)
    exp, facts, late = naive_expectations(block, seed)
    res = mg.merge_frequency(block['sources'])
    cells = [clk.CoverageCell('jl1edu-6140-20261204T220059Z' if i == 0 else 'edo-6140-20261204T220757Z', spans, kd)
             for i, (spans, kd) in enumerate(block['cells'])]
    b0 = block['w0'] * S.W_MS + 61000                                     # the first window is an edge window
    windows = clk.block_windows(b0, (block['w0'] + 2) * S.W_MS)
    assert [w.edge for w in windows] == [True, False]
    blk = tx.classify_block(windows, res.groups, facts, late, cells)
    seen = set()
    for w in windows:
        cl = blk.by_window[w.index]
        assert len(cl) == 250
        assert [g.counter for g in cl] == sorted(S.window_counters_naive(w.index)) == sorted({g.counter for g in cl})
        assert sum(tx.status_counts(cl).values()) == 250                  # the statuses partition the 250 counters
        for g in cl:
            e = exp[g.counter]
            seen.add(g.counter)
            assert g.window == w.index
            assert g.status == e['status'], (seed, g.counter)
            assert g.covered is e['covered']
            assert g.mixed_rx == int(e['nm']['mixed_rx'])
            assert g.site_complete == e['nm']['site_alone']
            assert g.held_units == bin(e['nm']['held_bits']).count('1')
            assert g.matrix.tolist() == (S.naive_matrix(e['units']) if e['units'] else [[0] * 4] * 4)
            assert g.e8f7 == (S.naive_e8f7(e['units']) if g.status in ('S1', 'S2') else 0)
            if g.status in ('S6', 'S7'):
                assert e['nm']['held_bits'] == 0 and (g.status == 'S6') == e['covered']      # follow covered(c)
            if g.status in ('S3', 'S4'):
                assert e['nm']['complete_any'] and not e['nm']['complete_in']                 # late groups only so
            if g.status in ('S1', 'S2'):
                assert e['nm']['complete_in']
            if g.status == 'S1':
                f = facts[g.counter]
                want = 'idle' if f.prov == 'idle' else ('m8hi' if np.float32(f.margin8) >= np.float32(5.0) else 'm8lo')
                assert g.stratum == want and g.s2_kind is None
            if g.status == 'S2':
                f = facts[g.counter]
                assert g.s2_kind == ('audit_fail' if f.choice == -1 else 'margin_fail')
    assert seen == set(block['counters']) and blk.outside == []
    # late groups: complete_any but not complete_in; with 10 percent late draws the sample has some (not a vacuous test)
    kinds = Counter(e['status'] for e in exp.values())
    assert sum(kinds.values()) == 500


def test_T8_the_random_blocks_exercise_every_status_and_the_conflict_paths():
    """The generator is not vacuous: over the 30 seeds every status, a late conflict (complete_in with a held bit missing), a
    conflict inside the cutoff (S5 with two units) and a mixed-receiver group occur."""
    seen, late_conflict, mixed = Counter(), 0, 0
    for seed in range(30):
        block = S.random_block(seed, n_windows=2)
        exp, _f, _l = naive_expectations(block, seed)
        for e in exp.values():
            seen[e['status']] += 1
            late_conflict += int(e['nm']['complete_in'] and e['nm']['held_bits'] != 7)
            mixed += int(e['nm']['mixed_rx'])
    assert all(seen[s] > 0 for s in ('S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7')), seen
    assert late_conflict > 0 and mixed > 0


def test_T8_a_late_conflict_group_is_complete_in_and_scored_on_its_merged_in_bytes():
    """complete_in with a later conflicting copy: the unit is dropped from merged_any (not held) but the group stays in time; its 60
    words come from the merged_in bytes, so the identities of 4.3 (60 words per S1/S2 group) hold, and N1_unit counts the held
    units (2 of 3), as the spec defines held."""
    c = S.window_counters_naive(W0)[10]
    ev = S.in_time_events(c)
    t, s, d = ev[1][0]
    other = bytearray(d)
    other[9] ^= 1
    ev[1].append((t + 5000000000, S.EDO, bytes(other)))
    res = mg.merge_frequency(S.sources_from_events({c: ev}))
    g = res.groups[c]
    assert g.complete_in and not g.complete_any and g.held == 0b101 and g.late_conflict == 0b010
    blk = tx.classify_block(S.one_window(W0), res.groups, {c: facts_of(counter=c)}, {}, [cell_covering(-100, 400)])
    cls = {x.counter: x for x in blk.by_window[W0]}[c]
    assert cls.status == 'S1' and cls.held_units == 2
    assert cls.matrix.sum() == 60
    assert cls.matrix.tolist() == S.naive_matrix([ev[0][0][2], d, ev[2][0][2]])
    acc = cv.account_classes(blk.by_window[W0], 250)
    assert acc.units_held == 2 and acc.tally.Wrx.sum() == 60
