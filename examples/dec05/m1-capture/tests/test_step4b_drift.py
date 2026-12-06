"""Step 4b, T10: the gate drift log of ANALYSIS-SPEC section 5 (bins, share20, idle provenance, F1/F2/F3 with pooling, insufficient
rows, the by-label-class and by-word-class tables, the JSON spelling).

Expected values come from the spec text (5.2 to 5.4), from the committed fixtures (drift_flag_check.json, dryrun_drift_reference.json)
or from an independent computation written in tests/step4b_support.py (a counting loop, exact rationals, a brute-force oracle), never
from m1lib's own output."""
import csv
import io
import json
import math
from copy import deepcopy
from fractions import Fraction

import numpy as np
import pytest

import step4b_support as T
from conftest import FIXTURES
from m1lib import clock as clk
from m1lib import contract
from m1lib import coverage as cv
from m1lib import drift as dr
from m1lib import keys as keymod
from m1lib import taxonomy as tx

N32 = np.float32


def fx(name):
    return json.loads((FIXTURES / name).read_text())


# ================================================================================================================ 5.2 bins

def test_T10_the_bin_edges_and_constants_of_5_2_to_5_4_are_the_spec_values():
    assert list(dr.BIN_EDGES) == T.EDGES and dr.N_BINS == 14
    assert list(dr.REF_HIST5) == T.REF_HIST5 == fx('drift_flag_check.json')['REF_HIST5']
    assert dr.Q_DENOM == 559 == sum(T.REF_HIST5) + 7 == fx('drift_flag_check.json')['q_denominator']
    assert (dr.N_MIN, dr.P_FLAG, dr.P_REF_ACCEPT, dr.P_REF_SHARE20) == (100, 0.001, 0.90, 0.25)
    assert math.isclose(sum(dr.q_reference()), 1.0, rel_tol=1e-15)
    assert dr.q_reference()[0] == (19 + 0.5) / 559 and dr.q_reference()[13] == (2 + 0.5) / 559


def test_T10_values_on_every_bin_edge_go_to_the_bin_above_float32_values():
    for i, e in enumerate(T.EDGES):
        on = N32(e)
        below, above = np.nextafter(on, N32(-np.inf)), np.nextafter(on, N32(np.inf))
        assert dr.bin_index(on) == i + 1 == T.naive_bin(float(on))      # exactly on the edge: the bin above
        assert dr.bin_index(below) == i == T.naive_bin(float(below))     # one float32 step below: the bin below
        assert dr.bin_index(above) == i + 1 == T.naive_bin(float(above))
    assert dr.bin_index(N32(0.0)) == 0 and dr.bin_index(N32(-0.0)) == 0 and dr.bin_index(N32(-123.5)) == 0   # bin 0: below 1 incl. negatives
    assert dr.bin_index(N32(0.99999994)) == 0 and dr.bin_index(N32(1.0)) == 1
    assert dr.bin_index(N32(59.999996)) == 12 and dr.bin_index(N32(60.0)) == 13 and dr.bin_index(N32(1e9)) == 13
    assert dr.bin_index(float('inf')) == 13                              # the +inf of an idle group
    assert dr.bin_index(N32(7.5)) == 6 and dr.bin_index(N32(7.4999995)) == 5


def test_T10_the_gate_threshold_5_0_is_an_edge_bins_0_to_4_rejected_5_to_13_accepted():
    grid = [0.0, 0.5, 0.99999994, 4.0, 4.999999, N32(4.9999995), 5.0, 5.0000005, 5.000001, 7.49, 60.0, 80.0]
    for v in grid:
        b = dr.bin_index(v)
        assert (b >= 5) == keymod.margin_passes(v) == (float(N32(v)) >= 5.0)
        assert (b >= dr.FIRST_ACCEPT_BIN) == (T.naive_bin(float(N32(v))) >= 5)
    assert dr.FIRST_ACCEPT_BIN == 5


def test_T10_a_python_float_is_first_rounded_to_float32_as_the_solver_stores_it():
    assert float(N32(4.9999999)) == 5.0
    assert dr.bin_index(4.9999999) == 5 and dr.bin_index(4.999999) == 4
    assert dr.bin_index(19.9999999) == 9 and dr.bin_index(19.999999) == 8        # float32(19.9999999) is 20.0
    assert dr.at_least_20(19.9999999) is True and dr.at_least_20(19.999999) is False


def test_T10_bin_indices_vectorised_equals_scalar_and_a_nan_margin_is_refused():
    vals = np.array([-3, 0, 0.9, 1, 2, 4.99, 5, 7.5, 10, 14.99, 15, 19.999998, 20, 59.9, 60, np.inf], dtype=np.float32)
    assert dr.bin_indices(vals).tolist() == [T.naive_bin(float(v)) for v in vals] == [dr.bin_index(v) for v in vals]
    for bad in (float('nan'), N32('nan')):
        with pytest.raises(ValueError):
            dr.bin_index(bad)
    with pytest.raises(ValueError):
        dr.bin_indices(np.array([1.0, np.nan], dtype=np.float32))


def test_T10_share20_is_at_or_above_20_on_the_float32_value():
    for v, want in ((20.0, True), (float(np.nextafter(N32(20), N32(0))), False), (float(np.nextafter(N32(20), N32(99))), True),
                    (19.999998, False), (0.0, False), (-5.0, False), (np.inf, True), (1e30, True)):
        assert dr.at_least_20(v) is want


# ================================================================================================================ 5.1 idle provenance

def test_T10_idle_group_gives_bin_13_share20_and_writes_null_plus_idle_flag():
    cells = dr.margin_cells(N32(np.inf), N32(np.inf), 'idle')
    assert cells == {'margin5': None, 'margin8': None, 'idle': 1}
    assert dr.bin_index(float('inf')) == 13 and dr.at_least_20(float('inf'))
    text = json.dumps(cells, allow_nan=False)
    assert text == '{"margin5": null, "margin8": null, "idle": 1}' and 'Infinity' not in text
    assert dr.margin_cells(None, None, 'idle') == cells                 # the empty field of groups.csv reads as the same idle group
    assert dr.margin_csv_fields(N32(np.inf), N32(np.inf), 'idle') == ('', '', '1')
    # the csv spelling through the csv module: empty fields, no 'inf'
    buf = io.StringIO()
    csv.writer(buf, lineterminator='\n').writerow(dr.margin_csv_fields(N32(np.inf), N32(np.inf), 'idle'))
    assert buf.getvalue() == ',,1\n'
    # a text group: repr of the exact float64 widening of the float32 value, never numpy's shorter repr
    m = N32(52.61753463745117)
    assert dr.margin_csv_fields(m, N32(20.08597183227539), 'text') == ('52.61753463745117', '20.08597183227539', '0')
    assert dr.margin_cells(m, N32(7.0), 'text') == {'margin5': 52.61753463745117, 'margin8': 7.0, 'idle': 0}
    assert dr.margin_csv_fields(m, N32(7.0), 'text')[0] != str(m)
    for prov in ('idle', 'text'):
        assert json.loads(json.dumps(dr.margin_cells(m, m, prov), allow_nan=False)) is not None


def test_T10_non_finite_margin_of_a_text_group_and_unknown_provenance_are_refused():
    with pytest.raises(ValueError):
        dr.margin_cells(np.inf, 5.0, 'text')
    with pytest.raises(ValueError):
        dr.margin_cells(5.0, None, 'text')
    with pytest.raises(ValueError):
        dr.margin_cells(5.0, 5.0, 'Text')
    with pytest.raises(ValueError):
        dr.margin_csv_fields(float('nan'), 5.0, 'text')


def _facts(c, accepted=True, choice=0, alt=-1, rescue=0, m5=30.0, m8=25.0, prov='text', prev=True):
    return tx.make_facts(c, accepted, choice, alt, rescue, m5, m8, prov, prev)


def _cls(c, f, mixed=0, status=None):
    return tx.GroupClass(counter=c, window=0, status=status or ('S1' if f.accepted else 'S2'), stratum=None, s2_kind=None, rescue=0,
                         mixed_rx=mixed, covered=True, held_units=3, in_time_units=3, site_complete={'jl1edu': False, 'edo': False},
                         late_accepted=None, matrix=np.zeros((4, 4), np.int64), e8f7=0)


def test_T10_an_idle_group_in_a_row_counts_in_bin_13_share20_idle_and_S1_idle_never_in_a_margin_stratum():
    row = dr.DriftRow()
    f = tx.make_facts(7, True, 0, -1, 0, None, None, 'idle', True)
    row.add_group(_cls(7, f), f)
    assert row.hist5[13] == 1 and row.hist8[13] == 1 and int(row.hist5.sum()) == 1
    assert (row.n, row.accepted, row.share20, row.idle, row.S1_idle, row.S1_m8hi, row.S1_m8) == (1, 1, 1, 1, 1, 0, 1)
    # an idle group that failed the audit: still idle, bin 13, share20, an S2 audit failure
    g = tx.make_facts(8, False, -1, -1, 0, None, None, 'idle', False)
    row.add_group(_cls(8, g), g)
    assert (row.n, row.accepted, row.audit_fail, row.margin_fail, row.idle, row.S1_idle) == (2, 1, 1, 0, 2, 1)
    assert row.hist5[13] == 2 and row.share20 == 2
    d = dr.row_dict(row)
    assert json.dumps(d, allow_nan=False) and d['idle'] == 2 and d['hist5'][13] == 2
    row.check()


def test_T10_every_margin_kind_lands_in_its_bin_and_the_row_identities_hold():
    row = dr.DriftRow()
    cases = [(30.0, 25.0, True), (5.0, 5.0, True), (4.999999, 19.999998, False), (0.5, 0.5, False), (80.0, 80.0, True)]
    for i, (m5, m8, acc) in enumerate(cases):
        f = _facts(i, accepted=acc, choice=0, m5=m5, m8=m8)
        row.add_group(_cls(i, f), f)
    # hand count: margins 30, 5, 4.999999, 0.5, 80 fall in bins 10, 5, 4, 0, 13
    assert row.hist5.tolist() == [1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0, 1]
    assert row.hist5.tolist() == [sum(1 for m5, _m8, _a in cases if T.naive_bin(f32(m5)) == b) for b in range(14)]
    assert row.hist8.tolist() == [sum(1 for _m5, m8, _a in cases if T.naive_bin(f32(m8)) == b) for b in range(14)]
    # margin_all8 >= 20 holds for 25 and 80 only (19.999998 and 5.0 do not reach it)
    assert (row.n, row.accepted, row.margin_fail, row.share20) == (5, 3, 2, 2)
    row.check()


def f32(x):
    return T.f32(x)


# ================================================================================================================ 5.4 F1 and F2

POWER = fx('drift_flag_check.json')['F1_power_low_side']


@pytest.mark.parametrize('n', [100, 300, 600, 1500])
def test_T10_F1_power_points_of_5_4_largest_flagged_count_is_the_fixture_value(n):
    xmax = POWER[str(n)]['largest_flagged_accepted_count_below_ref']
    assert xmax / n == pytest.approx(POWER[str(n)]['rate'])
    for x in range(max(0, xmax - 4), xmax + 5):
        p_exact = float(T.exact_two_sided_p(x, n, 9, 10))
        t = dr.eval_f1(x, n)
        assert t['p'] == pytest.approx(p_exact, rel=1e-9, abs=1e-300)
        want = p_exact < 0.001 and 2 * abs(10 * x - 9 * n) >= n
        assert t['flag'] is want is (x <= xmax)
        assert t['direction'] == 'low' and t['statistic'] == x / n
    assert dr.eval_f1(0, n)['flag'] is True                              # x = 0 always flags F1 when n >= 100


def test_T10_F1_a_row_with_n_100_or_more_and_no_accept_always_flags_and_a_perfect_row_flags_high():
    for n in (100, 101, 250, 1000):
        t = dr.eval_f1(0, n)
        assert t['flag'] and t['direction'] == 'low' and t['p'] < 1e-90
    t = dr.eval_f1(100, 100)
    assert t['flag'] and t['direction'] == 'high' and t['p'] < 0.001      # 0.9^100 = 2.7e-5: 100 percent accepted is also a flag


@pytest.mark.parametrize('x,flag', [(1700, True), (1701, False), (1900, True), (1899, False)])
def test_T10_F1_exactly_on_the_0_05_boundary_uses_integers_x_equals_9n_over_10_plus_minus_n_over_20(x, flag):
    n = 2000                                                            # divisible by 20: |x/n - 0.90| = 0.05 at x = 1700 and 1900
    t = dr.eval_f1(x, n)
    assert t['p'] < 0.001                                                # the p-value alone would flag all four
    assert t['floor_met'] is flag and t['flag'] is flag
    assert t['direction'] == ('low' if x < 1800 else 'high')
    # a float comparison would get x = 1900 wrong: 0.95 - 0.90 = 0.04999999999999993
    assert (abs(1900 / 2000 - 0.90) >= 0.05) is False and dr.eval_f1(1900, 2000)['flag'] is True


@pytest.mark.parametrize('x,flag', [(400, True), (401, False), (600, True), (599, False)])
def test_T10_F2_exactly_on_the_0_05_boundary_uses_integers(x, flag):
    n = 2000
    t = dr.eval_f2(x, n)
    assert t['p'] == pytest.approx(float(T.exact_two_sided_p(x, n, 1, 4)), rel=1e-9, abs=1e-300)
    assert t['p'] < 0.001 and t['floor_met'] is flag and t['flag'] is flag
    assert t['direction'] == ('low' if x < 500 else 'high')


def test_T10_F2_p_value_without_the_floor_does_not_flag_and_the_reference_is_0_25():
    t = dr.eval_f2(250, 1000)
    assert t['p'] == pytest.approx(1.0) and t['flag'] is False and t['direction'] is None
    # n = 100: x = 15 is 0.10 below 0.25 and p = 0.008 > 0.001: floor met, p not small enough
    t = dr.eval_f2(15, 100)
    assert t['floor_met'] is True and t['p'] > 0.001 and t['flag'] is False
    assert dr.eval_f2(5, 100)['flag'] is True                            # p tiny and 0.20 away


def test_T10_F1_F2_reproduce_the_fixture_p_values_of_drift_flag_check_json():
    f = fx('drift_flag_check.json')
    ref = fx('dryrun_drift_reference.json')
    blk = f['dry_run_block']
    t1, t2 = dr.eval_f1(blk['accepted'], blk['n']), dr.eval_f2(blk['share20'], blk['n'])
    assert (t1['p'], t2['p']) == (pytest.approx(blk['F1']['p'], rel=1e-9), pytest.approx(blk['F2']['p'], rel=1e-9))
    assert t1['flag'] is blk['F1']['flag'] is False and t2['flag'] is False
    for start, want in f['dry_run_windows'].items():
        w = ref['windows'][start]
        if 'insufficient' in want:
            assert dr.evaluate_counts(w['n'], w['accepted'], w['share20'], w['hist5']) == {'n': want['n'], 'insufficient': True}
            continue
        ev = dr.evaluate_counts(w['n'], w['accepted'], w['share20'], w['hist5'])
        assert ev['F1']['p'] == pytest.approx(want['F1']['p'], rel=1e-9) and ev['F2']['p'] == pytest.approx(want['F2']['p'], rel=1e-9)
        assert not (ev['F1']['flag'] or ev['F2']['flag'] or ev['F3']['flag'])
    # the batch cells of the fixture: edo 22:07 318/341 p = 0.047 and 93/341 p = 0.35
    assert dr.eval_f1(318, 341)['p'] == pytest.approx(f['batch_cells_as_stored']['edo-6140-20261204T220757Z']['F1']['p'], rel=1e-9)
    assert dr.eval_f2(93, 341)['p'] == pytest.approx(f['batch_cells_as_stored']['edo-6140-20261204T220757Z']['F2']['p'], rel=1e-9)
    assert dr.eval_f1(225, 249)['p'] == pytest.approx(1.0)


# ================================================================================================================ 5.4 F3

def _oracle_alive(hist, n):
    return [c[2] for c in T.naive_pool(hist, n)]


def test_T10_F3_reproduces_the_fixture_chi_square_df_and_p_on_the_dry_run():
    f = fx('drift_flag_check.json')
    ref = fx('dryrun_drift_reference.json')
    blk = f['dry_run_block']['F3']
    t = dr.eval_f3(ref['block']['hist5'])
    assert (t['statistic'], t['df'], t['p']) == (pytest.approx(blk['chi2'], rel=1e-12), blk['df'], pytest.approx(blk['p'], rel=1e-9))
    assert t['flag'] is False and t['tested'] is True and t['direction'] is None
    for start in ('2026-12-04T22:15:00Z', '2026-12-04T22:20:00Z'):
        want = f['dry_run_windows'][start]['F3']
        w = ref['windows'][start]
        t = dr.eval_f3(w['hist5'])
        assert t['df'] == want['df'] and t['statistic'] == pytest.approx(want['chi2'], rel=1e-12)
        assert t['p'] == pytest.approx(want['p'], rel=1e-9) and t['flag'] is False
        # an oracle that shares no code with the module: exact rationals, a list of cells
        stat, df = T.naive_chi2(w['hist5'], w['n'])
        assert (t['df'], t['statistic']) == (df, pytest.approx(stat, rel=1e-12))


def test_T10_F3_flags_exactly_when_the_chi_square_p_value_is_below_0_001_and_not_below_0_01():
    """n = 2000 histograms built from the reference shape by moving m counts from bin 7 to bin 8 (df = 13, no pooling): the p value
    of the independent oracle (exact-rational chi-square, scipy chi2.sf) decides, p = 0.0070 (m = 65) and 0.0011 (m = 71) do not flag,
    0.00075 (m = 72) does."""
    from scipy.stats import chi2
    n = 2000
    base = [round(n * (h + 0.5) / 559) for h in T.REF_HIST5]
    base[7] += n - sum(base)
    assert sum(base) == n
    seen = {}
    for m in (0, 65, 70, 71, 72, 73, 80):
        hist = list(base)
        hist[7] -= m
        hist[8] += m
        stat, df = T.naive_chi2(hist, n)
        p = float(chi2.sf(float(stat), df))
        t = dr.eval_f3(hist)
        assert t['df'] == df == 13 and t['statistic'] == pytest.approx(float(stat), rel=1e-12) and t['p'] == pytest.approx(p, rel=1e-9)
        assert t['flag'] is (p < 0.001), (m, p)
        seen[m] = (p, t['flag'])
    assert 0.001 < seen[65][0] < 0.01 and seen[65][1] is False                 # between 0.001 and 0.01: not flagged
    assert 0.001 < seen[71][0] < 0.0011 and seen[71][1] is False and 0.0007 < seen[72][0] < 0.001 and seen[72][1] is True
    ev = dr.evaluate_counts(n, 1800, 500, [h for h in base])
    assert ev['F3']['flag'] is False and ev['F1']['flag'] is False and ev['F2']['flag'] is False


def test_T10_F3_pooling_merges_downward_one_bin_at_a_time_and_updated_expected_counts_decide_the_next_merge():
    ref = fx('dryrun_drift_reference.json')['block']['hist5']
    for n in (100, 121, 141, 552, 3000):
        scaled = [round(h * n / 552) for h in ref]
        obs, exp, alive = dr.pool_hist(scaled, n)
        cells = T.naive_pool(scaled, n)
        assert alive == [c[2] for c in cells]
        assert obs == [c[0] for c in cells]
        assert exp == pytest.approx([float(c[1]) for c in cells], rel=1e-12)
        assert sum(obs) == sum(scaled) and sum(exp) == pytest.approx(n)
        assert all(e >= 5 for e, a in zip(exp, alive) if a)             # every surviving bin reaches 5, unless nothing could merge
    # n = 552: expected e_13 = 2.47 < 5 merges into bin 12 (e_12 = 60.5 q + 2.5 q); bins 3 and 0..2 do not merge
    obs, exp, alive = dr.pool_hist(ref, 552)
    assert alive[13] is False and alive[12] is True and obs[12] == 60 + 2
    assert sum(alive) - 1 == 11                                          # df = 11 as in the fixture


def test_T10_F3_pooling_is_strictly_below_5_at_the_exact_boundary_e_i_equal_5_n_1118_does_not_pool_n_1117_does():
    """q_3 = q_13 = (2 + 0.5) / 559, so e_3 = e_13 = 1118 q = 5 exactly at n = 1118 (an hour-row size): 'if e_i < 5' does not merge
    them there, and at n = 1117 (e = 4.9955) it does. The expected statistic and df come from the exact-rational oracle."""
    q = [Fraction(2 * h + 1, 2 * 559) for h in T.REF_HIST5]
    assert 1118 * q[3] == 1118 * q[13] == 5 and 1117 * q[3] < 5 and 1119 * q[3] > 5               # the boundary lies at n = 1118 only
    assert [i for i in range(14) for n in (1118,) if n * q[i] == 5] == [3, 13]
    # 1118 groups: the reference shape (observed = 2h + 1 = n q) with three counts moved from bin 13 to bin 3, so that the pooled and the
    # unpooled statistics differ
    at = [2 * h + 1 for h in T.REF_HIST5]
    at[13] -= 3
    at[3] += 3
    assert sum(at) == 1118
    obs, exp, alive = dr.pool_hist(at, 1118)
    assert alive == [True] * 14 and obs == at and exp[3] == pytest.approx(5.0, abs=1e-12) and exp[13] == pytest.approx(5.0, abs=1e-12)
    assert exp[3] >= 5 and exp[13] >= 5                                       # not merged: the float expected counts stay at or above 5
    cells = T.naive_pool(at, 1118)
    assert [c[2] for c in cells] == [True] * 14 and cells[3][1] == 5 and cells[13][1] == 5
    stat, df = T.naive_chi2(at, 1118)
    t = dr.eval_f3(at)
    assert df == 13 and t['df'] == 13 and t['statistic'] == pytest.approx(stat, rel=1e-12) and t['tested'] is True
    assert stat == pytest.approx(float(sum(Fraction((o - 1118 * qi) ** 2) / (1118 * qi) for o, qi in zip(at, q))), rel=1e-12)   # nothing pooled
    # one group fewer (n = 1117, e_3 = e_13 = 4.9955): both bins merge downward into bins 2 and 12 and df = 11
    below = list(at)
    below[7] -= 1
    obs2, exp2, alive2 = dr.pool_hist(below, 1117)
    assert alive2[3] is False and alive2[13] is False and sum(alive2) == 12 and obs2[2] == below[2] + below[3] and obs2[12] == below[12] + below[13]
    cells2 = T.naive_pool(below, 1117)
    assert alive2 == [c[2] for c in cells2] and obs2 == [c[0] for c in cells2]
    stat2, df2 = T.naive_chi2(below, 1117)
    t2 = dr.eval_f3(below)
    assert df2 == 11 and t2['df'] == 11 and t2['statistic'] == pytest.approx(stat2, rel=1e-12)
    # one group more (n = 1119, e = 5.0045): not merged either
    above = list(at)
    above[7] += 1
    assert sum(dr.pool_hist(above, 1119)[2]) == 14 and dr.eval_f3(above)['df'] == 13 == T.naive_chi2(above, 1119)[1]


def test_T10_F3_a_low_first_bin_merges_upward_into_the_lowest_non_empty_bin_above_it():
    hist = [3, 2, 1, 0, 2, 7, 3, 12, 17, 20, 10, 15, 8, 0]               # n = 100, e_0 = 100 q_0 = 3.49 < 5
    n = sum(hist)
    assert n == 100
    q = [(h + 0.5) / 559 for h in T.REF_HIST5]
    assert q[0] * 100 < 5
    obs, exp, alive = dr.pool_hist(hist, n)
    # hand trace of 5.4: 13 -> 12 (e_13 = 0.45); 6 -> 5 (e_6 = 3.5, e_5 becomes 7.9); 4 -> 3 -> 2 -> 1 (the merged expected counts
    # 1.70, 2.15, 3.67 stay below 5 until bin 1 reaches 5.19); then bin 0 (3.49 < 5, more than one bin left) merges UP into bin 1
    assert alive == [False, True, False, False, False, True, False, True, True, True, True, True, True, False]
    assert obs[1] == 3 + 2 + 1 + 0 + 2 and obs[5] == 7 + 3 and obs[12] == 8 + 0 and sum(obs) == 100
    assert exp[1] == pytest.approx(100 * (19 + 8 + 8 + 2 + 9 + 2.5) / 559) and sum(exp) == pytest.approx(100)
    cells = T.naive_pool(hist, n)
    assert obs == [c[0] for c in cells] and alive == [c[2] for c in cells]
    assert exp == pytest.approx([float(c[1]) for c in cells], rel=1e-12)
    stat, df = T.naive_chi2(hist, n)
    t = dr.eval_f3(hist)
    assert df == sum(alive) - 1 == 7 and (t['df'], t['statistic']) == (df, pytest.approx(stat, rel=1e-12))
    # everything merges into bin 0 when the expected counts sum to less than 5: the upward merge needs more than one non-empty bin
    obs2, exp2, alive2 = dr.pool_hist([2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0], 4)
    assert alive2 == [True] + [False] * 13 and obs2[0] == 4 and exp2[0] == pytest.approx(4.0)
    # a flat histogram of 14: the downward pass stops where the merged expected count reaches 5 (the oracle decides, not a hand count)
    obs3, exp3, alive3 = dr.pool_hist([1] * 14, 14)
    cells3 = T.naive_pool([1] * 14, 14)
    assert (obs3, alive3) == ([c[0] for c in cells3], [c[2] for c in cells3]) and sum(alive3) > 1


def test_T10_F3_df_zero_gives_no_test_and_never_flags():
    t = dr.eval_f3([1, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0])           # n = 3: every expected count is below 5: one bin remains
    assert t['df'] == 0 and t['tested'] is False and t['flag'] is False and t['p'] is None and t['statistic'] is None
    obs, exp, alive = dr.pool_hist([1, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0], 3)
    assert alive == [True] + [False] * 13 and obs[0] == 3
    # a single bin left after the downward pass: the upward merge needs more than one non-empty bin and does nothing
    assert dr.eval_f3([0] * 14)['tested'] is False
    # the histogram must have 14 bins
    with pytest.raises(ValueError):
        dr.eval_f3([1, 2, 3])


def test_T10_F3_flags_a_distribution_that_moved_and_not_one_that_matches_the_reference():
    ref = dr.REF_HIST5
    n = 552
    same = dr.eval_f3(list(ref))
    assert same['flag'] is False and same['statistic'] == pytest.approx(0.13158978237230673, rel=1e-12)
    shifted = [0] * 14
    shifted[2] = n                                                       # everything at margin 3: the shape moved, whatever the rate
    t = dr.eval_f3(shifted)
    assert t['flag'] is True and t['p'] < 1e-300 + 0.001 and t['direction'] is None
    # F3 flags a shape change that leaves the accept rate alone: same accepted count, margins moved inside the accepted bins
    moved = list(ref)
    moved[5], moved[11] = moved[5] + 80, moved[11] - 80                   # 80 groups from bin 11 to bin 5, bins 5-13 stay accepted
    assert sum(moved[5:]) == sum(ref[5:])
    ev = dr.evaluate_counts(552, 506, 133, moved)
    assert ev['F3']['flag'] is True and ev['F1']['flag'] is False and ev['F2']['flag'] is False


# ================================================================================================================ insufficient rows

def test_T10_a_row_with_fewer_than_100_groups_is_insufficient_and_nothing_is_evaluated():
    for n in (0, 1, 52, 99):
        ev = dr.evaluate_counts(n, 0, 0, [n] + [0] * 13)
        assert ev == {'n': n, 'insufficient': True}
        assert dr.flag_lines('w', ev) == []
    ev = dr.evaluate_counts(100, 90, 25, [5] * 13 + [35])
    assert ev['insufficient'] is False and set(ev) == {'n', 'insufficient', 'F1', 'F2', 'F3'}
    # n = 99 with x = 0 would flag F1 if it were tested: it is printed, never flagged
    assert dr.evaluate_counts(99, 0, 0, [99] + [0] * 13)['insufficient'] is True
    assert dr.evaluate_counts(100, 0, 0, [100] + [0] * 13)['F1']['flag'] is True


def test_T10_flag_lines_carry_window_rule_statistic_p_and_direction_in_rule_order():
    ev = dr.evaluate_counts(100, 0, 0, [100] + [0] * 13)
    lines = dr.flag_lines('2026-12-05T00:00:00Z', ev)
    assert [l['rule'] for l in lines] == ['F1', 'F2', 'F3']
    for l in lines:
        assert l['window'] == '2026-12-05T00:00:00Z' and set(l) >= {'window', 'rule', 'statistic', 'p', 'direction'}
    assert (lines[0]['statistic'], lines[0]['direction']) == (0.0, 'low')
    assert (lines[1]['statistic'], lines[1]['direction']) == (0.0, 'low')
    assert lines[2]['direction'] is None and lines[2]['statistic'] > 100
    assert all(l['n'] == 100 for l in lines)
    quiet = dr.evaluate_counts(552, 506, 133, list(dr.REF_HIST5))
    assert dr.flag_lines('block', quiet) == []
    # 5.4 names the frequency of a flag line: given, it is written into every line; not given, the key does not exist
    assert all('frequency' not in l and 'x' not in l for l in lines)
    with_f = dr.flag_lines('block', ev, 3205)
    assert [l['frequency'] for l in with_f] == [3205, 3205, 3205] and [{k: v for k, v in l.items() if k != 'frequency'} for l in with_f] == \
        dr.flag_lines('block', ev)
    assert [l['df'] for l in with_f if l['rule'] == 'F3'] == [dr.eval_f3([100] + [0] * 13)['df']] and 'df' not in with_f[0]
    assert dr.flag_lines('block', quiet, 6140) == [] and dr.flag_lines('w', {'n': 9, 'insufficient': True}, 6140) == []


# ================================================================================================================ the tables

B0 = clk.utc_to_ms('2026-12-04T21:55:00Z')
B1 = clk.utc_to_ms('2026-12-05T00:03:00Z')       # 26 windows: 21:55 (hour 21, one window), hours 22 and 23 whole, 00:00 an edge window


@pytest.fixture(scope='module')
def blockdata():
    d = T.random_block(20261205, B0, B1)
    d['wd'] = dr.window_drifts(d['block'], d['facts'], d['accounts'], d['label_rows'])
    d['rep'] = dr.drift_report(d['wd'], valid=True, reasons=[])
    return d


def _truth(d, pred):
    return [t for t in d['truth'] if pred(t)]


def test_T10_window_rows_equal_a_plain_loop_over_the_groups(blockdata):
    d = blockdata
    assert len(d['rep']['windows']) == 26 and sum(w['edge'] for w in d['rep']['windows']) == 1
    assert d['rep']['windows'][-1]['edge'] is True and d['rep']['windows'][0]['edge'] is False
    for row, w in zip(d['rep']['windows'], d['windows']):
        want = T.naive_counts(_truth(d, lambda t: t['window'] == w.index))
        want.update(T.naive_words(_truth(d, lambda t: t['window'] == w.index)))
        assert row['start_utc'] == T.utc_text_ms(w.start_ms) and row['label'] in T.LABELS
        for k, v in want.items():
            assert row[k] == v, (row['start_utc'], k)
        assert row['S1_m8'] == want['S1_m8hi'] + want['S1_idle'] and row['windows'] == 1
        assert row['rate'] == (None if want['n'] == 0 else want['accepted'] / want['n'])
    assert sum(w['n'] for w in d['rep']['windows']) == sum(1 for t in d['truth'] if t['status'] in ('S1', 'S2'))


def test_T10_the_block_row_is_the_sum_of_the_non_edge_windows_and_the_label_class_rows_sum_to_it(blockdata):
    d = blockdata
    rep = d['rep']
    live = _truth(d, lambda t: not t['edge'])
    want = T.naive_counts(live)
    want.update(T.naive_words(live))
    blk = rep['block']
    for k, v in want.items():
        assert blk[k] == v, k
    assert blk['windows'] == 25
    # the label classes: every class of 4.4 incl. too-few-words (an empty row for an absent label), a window's groups take its label
    assert list(rep['label_classes']) == T.LABELS
    for lab, row in rep['label_classes'].items():
        sub = _truth(d, lambda t, lab=lab: (not t['edge']) and t['label'] == lab)
        w = T.naive_counts(sub)
        w.update(T.naive_words(sub))
        for k, v in w.items():
            assert row[k] == v, (lab, k)
        assert row['windows'] == len({t['window'] for t in sub})
        assert row['insufficient'] is (w['n'] < 100)
    # the tables sum to the totals, integer for integer
    for k in ('n', 'accepted', 'share20', 'audit_fail', 'alt_pass', 'rescue', 'margin_fail', 'idle', 'prev_used', 'mixed_receiver',
              'S1_m8hi', 'S1_idle', 'S1_m8', 'windows'):
        assert sum(r[k] for r in rep['label_classes'].values()) == blk[k], k
    for k in ('hist5', 'hist8', 'choice_hist', 'Wrx', 'Wkeyed', 'Waf', 'Wmf'):
        assert [sum(r[k][i] for r in rep['label_classes'].values()) for i in range(len(blk[k]))] == blk[k], k
    assert sum(w['n'] for w in rep['windows'] if not w['edge']) == blk['n']
    assert [sum(w['hist5'][i] for w in rep['windows'] if not w['edge']) for i in range(14)] == blk['hist5']


def test_T10_the_by_word_class_table_has_the_four_classes_and_its_shares_are_integer_ratios(blockdata):
    d = blockdata
    live = _truth(d, lambda t: not t['edge'])
    wv = T.naive_words(live)
    tab = blockdata['rep']['block']['word_classes']
    assert [e['class'] for e in tab] == T.CLASS_NAMES
    for k, e in enumerate(tab):
        assert (e['Wrx'], e['Wkeyed'], e['Waf'], e['Wmf']) == (wv['Wrx'][k], wv['Wkeyed'][k], wv['Waf'][k], wv['Wmf'][k])
        assert e['Wrx'] == e['Wkeyed'] + e['Waf'] + e['Wmf']              # the identity of 4.3 per class
        for name, num in (('accept', e['Wkeyed']), ('audit_fail_share', e['Waf']), ('margin_fail_share', e['Wmf'])):
            r = e[name]
            assert (r['num'], r['den']) == (num, e['Wrx'])
            assert r['value'] == (None if e['Wrx'] == 0 else num / e['Wrx'])
    # a class with no received words has null shares (never 0)
    empty = dr.DriftRow()
    assert all(e['accept']['value'] is None for e in dr.word_class_table(empty))
    # the word tables of the label classes are the word totals of 4.3: equal to the coverage module's rows for the same windows
    rep_cov = cv.coverage_report(d['windows'], d['accounts'], d['label_rows'], frequency_khz=6140, valid=True, reasons=[], span={},
                                 spec_sha256='0' * 64)
    for lab in T.LABELS:
        w = rep_cov['label_classes'][lab]['words']
        row = d['rep']['label_classes'][lab]
        assert (row['Wrx'], row['Wkeyed'], row['Waf'], row['Wmf']) == (w['Wrx'], w['Wkeyed'], w['Waf'], w['Wmf'])
    assert blockdata['rep']['block']['Wrx'] == rep_cov['total']['words']['Wrx']


def _start_of(d):
    return {w.index: w.start_ms for w in d['windows']}


def test_T10_drift_windows_are_the_whole_utc_hours_inside_the_block_and_partial_hours_are_edge_rows(blockdata):
    d = blockdata
    start_of = _start_of(d)
    hours = d['rep']['drift_windows']
    assert [h['start_utc'] for h in hours] == ['2026-12-04T21:00:00Z', '2026-12-04T22:00:00Z', '2026-12-04T23:00:00Z', '2026-12-05T00:00:00Z']
    assert [h['edge'] for h in hours] == [True, False, False, True]
    assert [h['windows'] for h in hours] == [1, 12, 12, 1]
    for h in hours:
        lo = clk.utc_to_ms(h['start_utc'])
        sub = _truth(d, lambda t, lo=lo: lo <= start_of[t['window']] < lo + 3600000)
        want = T.naive_counts(sub)
        assert all(h[k] == v for k, v in want.items())
        assert sum(h['labels'].values()) == h['windows']
        if h['edge']:
            assert h['tests'] is None and h['flags'] == []              # shown, never flagged
        else:
            assert h['tests']['insufficient'] is (want['n'] < 100)
    # the hour rows together hold every window of the block (the edge hours include their edge windows)
    assert sum(h['n'] for h in hours) == sum(w['n'] for w in d['rep']['windows'])
    assert sum(h['n'] for h in hours if not h['edge']) == sum(w['n'] for w in d['rep']['windows'] if '2026-12-04T22' <= w['start_utc'] < '2026-12-05T00')


def _oracle_flags(c):
    """The rules that would flag a row of counts c (naive_counts) if it were evaluated: the exact-rational binomial p values, the integer
    floors and the exact-rational pooled chi-square, all written in tests/step4b_support.py without the module under test."""
    from scipy.stats import chi2
    n = c['n']
    if n < 100:
        return []
    stat, df = T.naive_chi2(c['hist5'], n)
    return [r for r, fl in (
        ('F1', T.exact_two_sided_p(c['accepted'], n, 9, 10) < Fraction(1, 1000) and 2 * abs(10 * c['accepted'] - 9 * n) >= n),
        ('F2', T.exact_two_sided_p(c['share20'], n, 1, 4) < Fraction(1, 1000) and 5 * abs(4 * c['share20'] - n) >= n),
        ('F3', df > 0 and float(chi2.sf(stat, df)) < 0.001)) if fl]


def _hour_of(d, start_utc):
    lo = clk.utc_to_ms(start_utc)
    start_of = _start_of(d)
    return _truth(d, lambda t: lo <= start_of[t['window']] < lo + 3600000)


def test_T10_an_hour_is_whole_only_with_all_12_windows_and_none_of_them_an_edge_window_never_flagged_otherwise():
    """A block of 22:02 to 00:55 (a start that is not a multiple of 5 minutes): the 22 h hour has all 12 windows but its first window
    22:00-22:05 is partly outside the block (an edge window), the 23 h hour is whole (control), the 00 h hour has 11 windows (23:55 is
    not reached, the last window 00:50-00:55 is inside). Every hour holds 1500 or more complete_in groups with an accept rate far from
    0.90, so an evaluation WOULD flag all three; only the whole hour may carry flag lines."""
    b0, b1 = clk.utc_to_ms('2026-12-04T22:02:00Z'), clk.utc_to_ms('2026-12-05T00:55:00Z')
    d = T.random_block(20261206, b0, b1, label_of=lambda i, w: 'speech', p={'S1': 0.5, 'S2': 0.3, 'S5': 0.1, 'S6': 0.1})
    wins = d['windows']
    assert len(wins) == 35 and [w.edge for w in wins] == [True] + [False] * 34            # 22:00 (edge) .. 00:50
    rep = dr.drift_report(dr.window_drifts(d['block'], d['facts'], d['accounts'], d['label_rows']), valid=True, reasons=[])
    hours = {h['start_utc']: h for h in rep['drift_windows']}
    assert list(hours) == ['2026-12-04T22:00:00Z', '2026-12-04T23:00:00Z', '2026-12-05T00:00:00Z']
    h22, h23, h00 = (hours[k] for k in hours)
    assert (h22['windows'], h23['windows'], h00['windows']) == (12, 12, 11)
    assert sum(h22['labels'].values()) == 12 and sum(h00['labels'].values()) == 11
    # (c) the control: 12 windows, none an edge window: whole, evaluated, flagged
    want23 = T.naive_counts(_hour_of(d, '2026-12-04T23:00:00Z'))
    assert want23['n'] >= 1000 and _oracle_flags(want23), 'the 23 h hour of the synthetic block must flag'
    assert h23['edge'] is False and h23['tests']['insufficient'] is False and h23['n'] == want23['n']
    assert [l['rule'] for l in h23['flags']] == _oracle_flags(want23) and all(l['window'] == h23['start_utc'] for l in h23['flags'])
    # (a) 12 windows but the first is an edge window: an edge row, its sum includes the edge window, never evaluated, no flag line
    want22 = T.naive_counts(_hour_of(d, '2026-12-04T22:00:00Z'))
    assert want22['n'] >= 1000 and _oracle_flags(want22), 'an evaluation of the 22 h hour would flag'
    assert h22['edge'] is True and h22['tests'] is None and h22['flags'] == []
    assert h22['n'] == want22['n'] == sum(w['n'] for w in rep['windows'] if w['start_utc'] < '2026-12-04T23')
    # (b) 11 windows (the block ends at :55): an edge row, never evaluated, no flag line
    want00 = T.naive_counts(_hour_of(d, '2026-12-05T00:00:00Z'))
    assert want00['n'] >= 1000 and _oracle_flags(want00), 'an evaluation of the 00 h hour would flag'
    assert h00['edge'] is True and h00['tests'] is None and h00['flags'] == []
    assert h00['n'] == want00['n']
    # no flag line of the report names an edge hour; the lines are those of the whole hour and the block only
    assert {l['window'] for l in rep['flags']} <= {h23['start_utc'], 'block'}
    assert [l for l in rep['flags'] if l['window'] == h23['start_utc']] == h23['flags']
    assert rep['block']['n'] == sum(w['n'] for w in rep['windows'] if not w['edge'])           # the edge window is not in the block row


def test_T10_hour_rows_of_hand_made_window_rows_every_member_count_and_edge_combination():
    """hour_rows on window rows built by hand: (members, edge flags) -> whole iff 12 members and no edge window."""
    class W:
        def __init__(self, start_ms, edge):
            self.start_ms, self.edge = start_ms, edge

    def wd_(start_ms, edge):
        return dr.WindowDrift(W(start_ms, edge), 'speech', T.utc_text_ms(start_ms), dr.DriftRow(windows=1))
    hour = 3600000
    base = clk.utc_to_ms('2026-12-04T22:00:00Z')
    for n_members in (1, 2, 6, 10, 11, 12):
        for edge_at in (None, 0, n_members - 1):
            members = [wd_(base + i * 300000, edge_at is not None and i == edge_at) for i in range(n_members)]
            (row,) = dr.hour_rows(members)
            assert row.start_ms == base and row.start_utc == '2026-12-04T22:00:00Z' and sum(row.labels.values()) == n_members
            assert row.edge is not (n_members == 12 and edge_at is None), (n_members, edge_at)
    # 12 windows spread over two hours are two edge rows (the clock hour is what counts, not the number of windows)
    spread = [wd_(base + 1800000 + i * 300000, False) for i in range(12)]
    rows = dr.hour_rows(spread)
    assert [(r.start_utc, r.edge, sum(r.labels.values())) for r in rows] == [('2026-12-04T22:00:00Z', True, 6), ('2026-12-04T23:00:00Z', True, 6)]
    assert base // hour * hour == base


def test_T10_flags_of_the_block_and_whole_hours_equal_an_independent_evaluation(blockdata):
    from scipy.stats import chi2
    d = blockdata
    rep = d['rep']
    start_of = _start_of(d)
    live = _truth(d, lambda t: not t['edge'])
    rows = [('block', T.naive_counts(live), rep['block']['tests'])]
    for h in rep['drift_windows']:
        if not h['edge']:
            lo = clk.utc_to_ms(h['start_utc'])
            rows.append((h['start_utc'], T.naive_counts(_truth(d, lambda t, lo=lo: lo <= start_of[t['window']] < lo + 3600000)), h['tests']))
    want_lines = []
    for name, c, tests in rows:
        n = c['n']
        assert n >= 100                                                  # the synthetic block is large enough to be evaluated
        p1 = float(T.exact_two_sided_p(c['accepted'], n, 9, 10))
        p2 = float(T.exact_two_sided_p(c['share20'], n, 1, 4))
        stat, df = T.naive_chi2(c['hist5'], n)
        p3 = float(chi2.sf(stat, df))
        flags = (p1 < 0.001 and 2 * abs(10 * c['accepted'] - 9 * n) >= n, p2 < 0.001 and 5 * abs(4 * c['share20'] - n) >= n, p3 < 0.001)
        assert (tests['F1']['flag'], tests['F2']['flag'], tests['F3']['flag']) == flags
        assert tests['F1']['p'] == pytest.approx(p1, rel=1e-9, abs=1e-300) and tests['F3']['df'] == df
        assert tests['F3']['statistic'] == pytest.approx(stat, rel=1e-12)
        want_lines.extend((name, r) for r, fl in zip(('F1', 'F2', 'F3'), flags) if fl)
    assert sorted((l['window'], l['rule']) for l in rep['flags']) == sorted(want_lines)
    assert want_lines, 'the random facts of the synthetic block (accept rate far from 0.90) must raise flags'


def test_T10_the_flag_list_is_the_flags_of_the_whole_hours_then_the_block_and_the_report_is_reproducible():
    d = T.random_block(7, B0, B1, label_of=lambda i, w: 'speech')
    rep = dr.drift_report(dr.window_drifts(d['block'], d['facts'], d['accounts'], d['label_rows']), valid=True, reasons=[])
    assert rep['flags'] == [l for h in rep['drift_windows'] for l in h['flags']] + rep['block']['flags']
    again = dr.drift_report(dr.window_drifts(d['block'], d['facts'], d['accounts'], d['label_rows']), valid=True, reasons=[])
    assert again == rep                                                  # no random source, no clock: the same inputs give the same report
    assert set(rep) == {'valid', 'reasons', 'bins', 'ref', 'windows', 'drift_windows', 'block', 'label_classes', 'flags'}
    assert rep['bins'] == T.EDGES and rep['ref']['REF_HIST5'] == T.REF_HIST5 and rep['ref']['N_MIN'] == 100
    assert all(set(l) >= {'window', 'rule', 'statistic', 'p', 'direction'} for l in rep['flags'])
    # with the frequency handed in, every flag line (in the list, in the hours and in the block) carries it and nothing else changes
    f6140 = dr.drift_report(dr.window_drifts(d['block'], d['facts'], d['accounts'], d['label_rows']), valid=True, reasons=[], frequency_khz=6140)
    assert rep['flags'] and [l['frequency'] for l in f6140['flags']] == [6140] * len(rep['flags']) and set(f6140) == set(rep)
    assert all('frequency' in l for h in f6140['drift_windows'] for l in h['flags']) and all('frequency' in l for l in f6140['block']['flags'])
    assert [{k: v for k, v in l.items() if k != 'frequency'} for l in f6140['flags']] == rep['flags']
    assert f6140['flags'] == [l for h in f6140['drift_windows'] for l in h['flags']] + f6140['block']['flags']
    # a flag changes no status, no number and no window set: the counts of the windows are the groups' counts whatever the flags say
    assert sum(w['n'] for w in rep['windows']) == sum(1 for t in d['truth'] if t['status'] in ('S1', 'S2'))


def test_T10_valid_and_reasons_are_repeated_at_the_top_level_and_edge_hours_are_never_evaluated(blockdata):
    d = blockdata
    void = dr.drift_report(d['wd'], valid=False, reasons=['c1_spread:edo-6140-20261204T220757Z'])
    assert void['valid'] is False and void['reasons'] == ['c1_spread:edo-6140-20261204T220757Z']
    assert d['rep']['valid'] is True and d['rep']['reasons'] == []
    # the rows are the same, valid and reasons are copied and nothing else changes
    assert {k: v for k, v in void.items() if k not in ('valid', 'reasons')} == {k: v for k, v in d['rep'].items() if k not in ('valid', 'reasons')}


# ================================================================================================================ the JSON spelling

def test_T10_the_json_text_is_sorted_ascii_lf_deterministic_and_has_no_infinity_or_nan(blockdata):
    text = dr.drift_json_text(blockdata['rep'])
    assert text == dr.drift_json_text(deepcopy(blockdata['rep'])) == contract.dumps_json(blockdata['rep'])
    assert text.endswith('}\n') and '\r' not in text and '\t' not in text
    text.encode('ascii')
    assert 'Infinity' not in text and 'NaN' not in text
    back = json.loads(text)
    assert back == json.loads(json.dumps(blockdata['rep'], sort_keys=True))
    keys = list(json.loads(text, object_pairs_hook=lambda p: [k for k, _v in p]))
    assert keys == sorted(keys)
    # a floating value is written with repr (the shortest round-trip form), never re-derived from a rounded value
    blk = back['block']
    assert blk['rate'] == blockdata['rep']['block']['rate'] and repr(blk['rate']) in text


@pytest.mark.parametrize('bad', [float('inf'), float('-inf'), float('nan')])
def test_T10_a_non_finite_number_anywhere_in_the_report_is_refused(blockdata, bad):
    rep = deepcopy(blockdata['rep'])
    rep['block']['rate'] = bad
    with pytest.raises(ValueError):
        dr.drift_json_text(rep)
    rep = deepcopy(blockdata['rep'])
    rep['windows'][3]['hist5'] = [0, [1, bad]]
    with pytest.raises(ValueError):
        dr.assert_finite(rep)


def test_T10_a_report_with_idle_groups_has_no_infinity_and_counts_them_in_bin_13():
    d = T.random_block(11, B0, B0 + 12 * 300000)
    n_idle = sum(1 for t in d['truth'] if t['facts'] is not None and t['facts'].prov == 'idle')
    assert n_idle > 0
    rep = dr.drift_report(dr.window_drifts(d['block'], d['facts'], d['accounts'], d['label_rows']), valid=True, reasons=[])
    text = dr.drift_json_text(rep)
    assert 'Infinity' not in text and rep['block']['idle'] == n_idle
    idle_in_13 = sum(1 for t in d['truth'] if t['facts'] is not None and t['facts'].prov == 'idle')
    non_idle_13 = sum(1 for t in d['truth'] if t['facts'] is not None and t['facts'].prov != 'idle'
                      and T.naive_bin(T.f32(t['facts'].margin5)) == 13)
    assert rep['block']['hist5'][13] == idle_in_13 + non_idle_13
    assert rep['block']['share20'] >= n_idle


# ================================================================================================================ refusals

def test_T10_refusals_a_non_complete_in_group_a_status_mismatch_and_unknown_prev_context():
    row = dr.DriftRow()
    f = _facts(1)
    with pytest.raises(dr.DriftError):
        row.add_group(_cls(1, f, status='S5'), f)                         # only complete_in groups (S1, S2) enter the log
    with pytest.raises(dr.DriftError):
        row.add_group(_cls(1, f, status='S2'), f)                         # accepted but classified S2
    with pytest.raises(dr.DriftError):
        row.add_group(_cls(2, f), f)                                      # key facts of another counter
    with pytest.raises(dr.DriftError):
        row.add_group(_cls(1, f), None)
    unknown = tx.make_facts(3, True, 0, -1, 0, 30.0, 25.0, 'text', None)
    with pytest.raises(dr.DriftError):
        row.add_group(_cls(3, unknown), unknown)                          # prev_used unknown: the log does not guess it
    assert row.n == 0


def test_T10_row_identities_are_checked_and_a_corrupt_row_is_a_bug_not_data():
    row = dr.DriftRow()
    f = _facts(1)
    row.add_group(_cls(1, f), f)
    row.check()
    row.hist5[0] += 1
    with pytest.raises(dr.DriftError):
        row.check()
    row.hist5[0] -= 1
    row.alt_pass = 3
    with pytest.raises(dr.DriftError):
        row.check()


def test_T10_the_margin_split_identity_every_margin_failure_below_5_0_every_accepted_group_at_or_above_is_checked_alone():
    """A margin failure (choice 0, not accepted) has margin5 < 5.0, an accepted group has margin5 >= 5.0 or is idle: a count moved across
    the 5.0 edge inside hist5 leaves every other identity intact (the histogram sums stay n) and only the split identity sees it."""
    def row_with(m5_fail=None, m5_acc=None):
        row = dr.DriftRow()
        if m5_fail is not None:
            f = _facts(1, accepted=False, choice=0, m5=m5_fail, m8=3.0)
            row.add_group(_cls(1, f), f)
        if m5_acc is not None:
            g = _facts(2, accepted=True, choice=0, m5=m5_acc, m8=30.0)
            row.add_group(_cls(2, g), g)
        return row
    ok = row_with(2.5, 30.0)
    assert ok.check() is True and ok.hist5.tolist()[2] == 1 and ok.hist5.tolist()[10] == 1
    # a margin failure whose count sits in an accepted bin (bins 5-13): hist5 still sums to n
    bad = row_with(2.5)
    bad.hist5[2] -= 1
    bad.hist5[6] += 1
    assert int(bad.hist5.sum()) == bad.n == 1 and bad.margin_fail == 1
    with pytest.raises(dr.DriftError, match='hist5_split'):
        bad.check()
    # an accepted group whose count sits in a rejected bin (bins 0-4)
    bad = row_with(m5_acc=30.0)
    bad.hist5[10] -= 1
    bad.hist5[1] += 1
    assert int(bad.hist5.sum()) == bad.n == 1 and bad.accepted == 1
    with pytest.raises(dr.DriftError, match='hist5_split'):
        bad.check()
    # the identity is an inequality on the two sides: one failure in a rejected bin and one accepted group in an accepted bin pass,
    # and so does a row whose rejected bins also hold audit failures
    mixed = row_with(2.5, 30.0)
    h = _facts(3, accepted=False, choice=-1, alt=-1, m5=1.5, m8=3.0)
    mixed.add_group(_cls(3, h), h)
    assert mixed.check() is True and int(mixed.hist5[:5].sum()) == 2 and int(mixed.hist5[5:].sum()) == 1
    # a sum of rows keeps the identity (it is exact integer addition)
    assert (ok + mixed).check() is True


def test_T10_label_rows_must_belong_to_the_windows_and_every_label_must_be_a_known_class(blockdata):
    d = blockdata
    rows = deepcopy(d['label_rows'])
    with pytest.raises(ValueError):
        dr.window_drifts(d['block'], d['facts'], d['accounts'], rows[:-1])
    rows[2]['start_epoch'] += 300
    with pytest.raises(ValueError):
        dr.window_drifts(d['block'], d['facts'], d['accounts'], rows)
    rows = deepcopy(d['label_rows'])
    rows[2]['edge'] = True
    with pytest.raises(ValueError):
        dr.window_drifts(d['block'], d['facts'], d['accounts'], rows)
    bad = deepcopy(d['wd'])
    bad[1].label = 'jazz'
    with pytest.raises(ValueError):
        dr.label_class_rows(bad)


def test_T10_drift_counts_that_contradict_the_window_account_are_refused(blockdata):
    d = blockdata
    w = d['windows'][3]
    f = {c: x for c, x in d['facts'].items()}
    # drop the key facts of one S1 group of the window: the log cannot count it
    victim = next(t['counter'] for t in d['truth'] if t['window'] == w.index and t['status'] == 'S1')
    f.pop(victim)
    with pytest.raises(dr.DriftError):
        dr.row_from_window(d['block'].by_window[w.index], f, d['accounts'][w.index])
    # an account of another window: the statuses disagree with the counts
    with pytest.raises(dr.DriftError):
        dr.row_from_window(d['block'].by_window[w.index], d['facts'], d['accounts'][d['windows'][4].index])


def test_T10_importing_the_module_has_no_side_effects_and_no_wall_clock_or_random_source_is_used():
    import importlib
    import subprocess
    import sys
    from conftest import M1
    src = (M1 / 'm1lib' / 'drift.py').read_text()
    for forbidden in ('import random', 'time.time', 'datetime.now', 'datetime.utcnow', 'os.getpid', 'socket', 'open('):
        assert forbidden not in src, forbidden
    out = subprocess.run([sys.executable, '-c', 'import sys; sys.path.insert(0, %r); import m1lib.drift, m1lib.checks; print("ok")' % str(M1)],
                         capture_output=True, text=True, check=True)
    assert out.stdout.strip() == 'ok' and out.stderr == ''
    assert importlib.import_module('m1lib.drift').N_MIN == 100
