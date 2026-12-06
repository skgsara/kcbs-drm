"""Step 4b, T22 and T14 (synthetic parts) and the checks C1 to C13 of ANALYSIS-SPEC 7 and 7.1 on synthetic inputs.

Expected values come from the spec text, from the committed fixtures (c1_spread.json, a3_sensitivity.json, sensitivity_D_lambda.csv,
merged_pair_comparison_3_10.json) or from an independent computation written in the test (a sorting loop, exact rationals, a float
formula, a stub of Dream or of the batch solver that knows the truth), never from m1lib's own output. The development-data parts are
in test_step4b_devdata.py."""
import json
import random
from fractions import Fraction
from types import SimpleNamespace

import numpy as np
import pytest

import helpers as H
import step4a_support as S
import step4b_support as T
from conftest import FIXTURES
from m1lib import arrival as ar
from m1lib import checks as ck
from m1lib import clock as clk
from m1lib import contract
from m1lib import coverage as cv
from m1lib import drift as dr
from m1lib import interface
from m1lib import merge as mg
from m1lib import words as wd
from m1lib.constants import D_MS

KD = 3700000000


def fx(name):
    return json.loads((FIXTURES / name).read_text())


C1 = fx('c1_spread.json')
SPREAD_LIMIT = 0.10


# ================================================================================================================ T22: check C1

@pytest.mark.parametrize('n', [85, 226, 431, 920, 1313])
def test_T22_clean_trimodal_cells_sit_at_0_0395_s_2_5_times_below_the_limit(n):
    k = T.trimodal_k(n)
    r = ck.c1_cell('c', k)
    assert r['applicable'] and r['n_units'] == n and r['kd_ns'] == 3700000000
    assert r['spread_s'] == T.naive_spread_s(k)                          # 1.4826 x lower median of abs deviations, from the integers
    assert 0.0393 < r['spread_s'] < 0.0396 and r['spread_ok'] is True and r['dev_lower_median_ns'] == 26650000
    assert SPREAD_LIMIT / r['spread_s'] > 2.5                            # "2.5 times below it"


@pytest.mark.parametrize('n', [85, 431, 1313])
def test_T22_a_clock_step_of_any_size_on_any_share_of_the_units_never_fails(n):
    k = T.trimodal_k(n)
    shares = [float(s) for s in C1['inject']['step']['jl1edu-6140-20261204T220059Z']]
    assert shares == [0.1, 0.25, 0.4, 0.49, 0.5, 0.51, 0.6, 0.75]
    steps = [0.05, 0.1, 0.2, 0.3, 0.5, 1.0]
    worst = 0
    for share in shares:
        for step in steps:
            kk = T.inject_step(k, share, step)
            r = ck.c1_cell('c', kk)
            assert r['spread_ok'] is True, (share, step, r['spread_s'])
            assert r['spread_s'] == T.naive_spread_s(kk)
            worst = max(worst, r['spread_s'])
    assert worst < 0.0802                                                # the fixture's worst step case is 0.0801: the median re-centres


@pytest.mark.parametrize('n', [85, 431, 1313])
def test_T22_a_linear_drift_of_0_3_s_over_the_cell_fails_0_25_s_does_not(n):
    k = T.trimodal_k(n)
    for total, fails in ((0.1, False), (0.2, False), (0.25, False), (0.3, True), (0.5, True), (1.0, True)):
        r = ck.c1_cell('c', T.inject_ramp(k, total))
        assert r['spread_ok'] is (not fails), (total, r['spread_s'])
        assert (r['spread_s'] > 0.10) is fails and r['spread_s'] == T.naive_spread_s(T.inject_ramp(k, total))
    assert 0.085 < ck.c1_cell('c', T.inject_ramp(k, 0.25))['spread_s'] < 0.10      # "0.25 s gives 0.092 s"
    assert 0.105 < ck.c1_cell('c', T.inject_ramp(k, 0.3))['spread_s'] < 0.12


@pytest.mark.parametrize('n', [431, 1313])
def test_T22_random_scatter_fails_from_sigma_0_12_and_passes_below_0_08(n):
    for sigma, fails in ((0.05, False), (0.08, False), (0.12, True), (0.15, True), (0.2, True), (0.5, True)):
        k = T.normal_quantile_k(n, sigma)
        r = ck.c1_cell('c', k)
        assert r['spread_ok'] is (not fails), (sigma, r['spread_s'])
        assert r['spread_s'] == pytest.approx(sigma, rel=0.02) and r['spread_s'] == T.naive_spread_s(k)
    # sigma = 0.10 is the limit itself: the expected spread is 0.1000 x sigma/0.1, so the verdict at exactly 0.10 depends on the sample
    # (spec_issues: the text says "sigma 0.10 s does" fail)
    assert ck.c1_cell('c', T.normal_quantile_k(n, 0.10))['spread_s'] == pytest.approx(0.10, rel=0.01)


def _lower_median_cell(lm_ns, n=21, kd=KD):
    """n = 21 K values whose Kd is kd and whose lower median of the absolute deviations is exactly lm_ns."""
    k = [kd - lm_ns] * 10 + [kd] + [kd + lm_ns] * 10
    assert len(k) == n
    return np.array(k, dtype=np.int64)


def test_T22_the_spread_limit_is_decided_exactly_on_the_integers():
    lm = 10 ** 12 // 14826                                               # the largest integer with 1.4826 x lm <= 0.10 s
    assert 14826 * lm <= 10 ** 12 < 14826 * (lm + 1)
    ok, bad = ck.c1_cell('c', _lower_median_cell(lm)), ck.c1_cell('c', _lower_median_cell(lm + 1))
    assert ok['dev_lower_median_ns'] == lm and ok['spread_ok'] is True
    assert bad['dev_lower_median_ns'] == lm + 1 and bad['spread_ok'] is False
    assert Fraction(14826, 10000) * lm <= Fraction(1, 10) * 10 ** 9 < Fraction(14826, 10000) * (lm + 1)


def test_T22_fewer_than_20_units_is_not_applicable_and_20_is():
    assert ck.c1_cell('c', T.trimodal_k(19)) == {'stem': 'c', 'applicable': False, 'n_units': 19}
    assert ck.c1_cell('c', T.trimodal_k(20))['applicable'] is True
    assert ck.c1_cell('c', [])['applicable'] is False
    assert ck.c1_cell('c', T.inject_ramp(T.trimodal_k(19), 5.0))['applicable'] is False       # a wild 19-unit cell cannot fail


def test_T22_the_offset_band_is_information_only_never_a_failure():
    prior = 3720000000
    inside = ck.c1_cell('c', T.trimodal_k(100, kd_ns=prior + 400000000))
    outside = ck.c1_cell('c', T.trimodal_k(100, kd_ns=prior + 400000001))
    assert inside['kd_band_info'] is False and outside['kd_band_info'] is True       # abs(Kd - 3.72 s) > 0.40 s, strictly
    assert ck.c1_cell('c', T.trimodal_k(100, kd_ns=prior - 400000001))['kd_band_info'] is True
    res = ck.c1_frequency([('a', T.trimodal_k(100, kd_ns=prior + 2000000000)), ('b', T.trimodal_k(100))])
    assert res['status'] == 'PASS' and res['valid'] is True and res['kd_band_info'] == ['a'] and res['k'] == 0


def _cells(n_good, n_bad, n_small=0, bad_total=0.5):
    """n_good clean cells, n_bad cells with a 0.5 s ramp (spread about 0.185 s) and n_small cells too small to be evaluated."""
    cells = [('jl1edu-6140-20261204T2200%02dZ' % i, T.trimodal_k(120 + i)) for i in range(n_good)]
    cells += [('edo-6140-20261204T2300%02dZ' % i, T.inject_ramp(T.trimodal_k(120 + i), bad_total)) for i in range(n_bad)]
    cells += [('edo-6140-20261204T2400%02dZ' % i, T.inject_ramp(T.trimodal_k(19), 5.0)) for i in range(n_small)]
    return cells


@pytest.mark.parametrize('n_eval', [1, 2, 3, 4, 5, 9, 10, 36])
def test_T22_one_failing_cell_voids_the_frequency_iff_n_eval_is_below_5_fixture_examples(n_eval):
    want = C1['void_rule']['examples'][str(n_eval)]['single_cell_voids']
    res = ck.c1_frequency(_cells(n_eval - 1, 1))
    assert res['n_eval'] == n_eval and res['k'] == 1
    assert res['void'] is want is (5 * 1 > n_eval)
    assert res['valid'] is (not want)


def test_T22_k_1_of_4_voids_k_1_of_5_flags_and_excludes_the_cell_k_2_of_36_voids():
    four = ck.c1_frequency(_cells(3, 1))
    assert (four['n_eval'], four['k'], four['void'], four['valid']) == (4, 1, True, False)
    assert four['reasons'] == ['c1_spread:edo-6140-20261204T230000Z'] and four['flagged_cells'] == [] and four['excluded_cells'] == []
    assert four['status'] == 'FAIL'
    five = ck.c1_frequency(_cells(4, 1))
    assert (five['n_eval'], five['k'], five['void'], five['valid']) == (5, 1, False, True)
    assert five['flagged_cells'] == ['edo-6140-20261204T230000Z'] and five['excluded_cells'] == five['flagged_cells']
    assert five['reasons'] == [] and five['status'] == 'FAIL'                # the failure is reported, the frequency stays valid
    two36 = ck.c1_frequency(_cells(34, 2))
    assert (two36['n_eval'], two36['k'], two36['void'], two36['valid']) == (36, 2, True, False)
    assert two36['reasons'] == ['c1_spread:edo-6140-20261204T230000Z', 'c1_spread:edo-6140-20261204T230001Z']   # one reason per failing cell
    assert two36['excluded_cells'] == []                                     # a void frequency is not measured: no cell exclusion
    clean = ck.c1_frequency(_cells(5, 0))
    assert (clean['status'], clean['k'], clean['void'], clean['valid'], clean['reasons']) == ('PASS', 0, False, True, [])


def test_T22_the_voiding_rule_is_k_ge_2_or_5k_greater_than_n_eval_over_a_grid():
    for n_good in range(0, 12):
        for n_bad in range(0, 4):
            res = ck.c1_frequency(_cells(n_good, n_bad))
            n_eval, k = n_good + n_bad, n_bad
            assert (res['n_eval'], res['k']) == (n_eval, k)
            assert res['void'] is (k >= 2 or 5 * k > n_eval), (n_good, n_bad)


def test_T22_cells_that_are_not_applicable_do_not_count_in_n_eval():
    res = ck.c1_frequency(_cells(3, 1, n_small=10))
    assert res['n_eval'] == 4 and res['void'] is True                        # ten small cells do not dilute the failure
    assert sorted(res['not_applicable_cells']) == ['edo-6140-20261204T2400%02dZ' % i for i in range(10)]
    res = ck.c1_frequency(_cells(4, 1, n_small=10))
    assert res['n_eval'] == 5 and res['void'] is False
    none = ck.c1_frequency(_cells(0, 0, n_small=3))
    assert none['status'] == 'NOT_APPLICABLE' and none['n_eval'] == 0 and none['void'] is False and none['valid'] is True
    assert ck.c1_frequency([])['void'] is False


def test_T22_cells_are_reported_in_stem_order_and_a_stem_given_twice_is_refused():
    cells = _cells(3, 1)
    rng = random.Random(3)
    rng.shuffle(cells)
    res = ck.c1_frequency(cells)
    assert list(res['cells']) == sorted(c[0] for c in cells)
    with pytest.raises(ValueError):
        ck.c1_frequency([cells[0], cells[0]])


def test_T22_valid_false_with_reason_c1_spread_stem_reaches_report_json_and_the_top_level_of_the_coverage_and_drift_files():
    res = ck.c1_frequency(_cells(3, 1))
    checks = {cid: {'id': cid, 'status': 'INFO'} for cid in ck.CHECK_IDS}
    checks['C1'] = res
    checks['C5'] = {'id': 'C5', 'status': 'NOT_APPLICABLE'}
    checks['C9'] = ck.c9_not_applicable()
    checks['C11'] = {'id': 'C11', 'status': 'NOT_APPLICABLE'}
    valid, reasons = ck.validity(checks)
    assert valid is False and reasons == ['c1_spread:edo-6140-20261204T230000Z']
    entry = dict(valid=valid, reasons=reasons, partial=False, stage='drift', outputs={}, checks=ck.assemble(checks), totals={})
    report = {k: None for k in contract.REPORT_KEYS}
    report.update(constants=dict(contract.CONSTANTS), pins={}, canary={}, frequencies={'6140': entry})
    # the consumer of 4.9 item 0 refuses the frequency-block (valid_false) and lists it as not measured
    assert interface.not_measured_reasons(interface.frequency_entry(report, 6140)) == ['valid_false']
    d = T.random_block(5, clk.utc_to_ms('2026-12-04T22:00:00Z'), clk.utc_to_ms('2026-12-04T22:30:00Z'), label_of=lambda i, w: 'speech')
    drift = dr.drift_report(dr.window_drifts(d['block'], d['facts'], d['accounts'], d['label_rows']), valid=valid, reasons=reasons)
    cov = cv.coverage_report(d['windows'], d['accounts'], d['label_rows'], frequency_khz=6140, valid=valid, reasons=reasons, span={},
                             spec_sha256='0' * 64)
    for top in (drift, cov, entry):
        assert top['valid'] is False and top['reasons'] == ['c1_spread:edo-6140-20261204T230000Z']
    # the flagged-and-excluded case: the frequency stays valid, nothing is repeated as a reason
    ok = ck.c1_frequency(_cells(4, 1))
    checks['C1'] = ok
    assert ck.validity(checks) == (True, []) and ck.excluded_cells(checks) == ['edo-6140-20261204T230000Z']


# ================================================================================================================ scope (7.1)

def _ok_checks():
    checks = {cid: {'id': cid, 'status': 'INFO'} for cid in ck.CHECK_IDS}
    checks['C1'] = ck.c1_frequency(_cells(5, 0))
    checks['C5'] = {'id': 'C5', 'status': 'PASS', 'void_E_cells': [], 'void_E_block': False}
    checks['C9'] = ck.c9_not_applicable()
    checks['C11'] = {'id': 'C11', 'status': 'PASS'}
    return checks


def test_T22_only_check_C1_can_void_a_frequency_and_only_C1_and_C5_change_anything():
    assert ck.VOID_CHECKS == ('C1',) and ck.TIER_CHECKS == ('C5',)
    assert [c for c in ck.CHECK_IDS if ck.SCOPE[c]['void']] == ['C1']
    assert [c for c in ck.CHECK_IDS if ck.SCOPE[c]['exclude_cell']] == ['C1']
    assert [c for c in ck.CHECK_IDS if ck.SCOPE[c]['tiers']] == ['C5']
    for cid in ck.CHECK_IDS:
        if cid != 'C1':
            checks = _ok_checks()
            for bad in ({'valid': False}, {'void': True}, {'valid': True}):
                checks[cid] = dict(checks[cid], **bad)
                with pytest.raises(ck.CheckScopeError):
                    ck.validity(checks)
                checks[cid] = {k: v for k, v in checks[cid].items() if k not in bad}
    assert ck.validity(_ok_checks()) == (True, [])


def test_T22_a_missing_check_C1_is_never_read_as_valid_validity_refuses_it():
    """validity() decides valid=false for a frequency-block; no result of C1 is not 'no failure' (the structural check did not run)."""
    with pytest.raises(ValueError, match='C1'):
        ck.validity({})
    without = _ok_checks()
    del without['C1']
    assert len(without) == 12
    with pytest.raises(ValueError, match='C1'):
        ck.validity(without)
    with pytest.raises(ValueError):
        ck.assemble(without)
    with pytest.raises(ValueError):
        ck.validity({'C2': {'id': 'C2', 'status': 'INFO'}})
    assert ck.validity(_ok_checks()) == (True, [])


def test_T22_the_checks_that_are_info_can_only_say_info_and_a_fail_of_one_is_refused():
    infos = ['C2', 'C3', 'C4', 'C6', 'C7', 'C8', 'C10', 'C12', 'C13']
    for cid in infos:
        assert ck.SCOPE[cid]['statuses'] == ('INFO',), cid
        checks = _ok_checks()
        checks[cid] = {'id': cid, 'status': 'FAIL'}
        with pytest.raises(ValueError):
            ck.assemble(checks)
    assert ck.SCOPE['C9']['statuses'] == ('INFO', 'NOT_APPLICABLE') and ck.SCOPE['C9']['every_block'] is False
    for cid in ('C1', 'C5', 'C11'):
        assert 'FAIL' in ck.SCOPE[cid]['statuses']
    assert [c for c in ck.CHECK_IDS if ck.SCOPE[c]['every_block']] == [c for c in ck.CHECK_IDS if c != 'C9']


def test_T22_assemble_needs_exactly_the_thirteen_checks_each_with_its_own_id_and_no_infinity():
    checks = _ok_checks()
    assert list(ck.assemble(checks)) == list(ck.CHECK_IDS) == ['C%d' % i for i in range(1, 14)]
    json.dumps(ck.assemble(checks), allow_nan=False)
    missing = {k: v for k, v in checks.items() if k != 'C7'}
    with pytest.raises(ValueError):
        ck.assemble(missing)
    with pytest.raises(ValueError):
        ck.assemble(dict(checks, C14={'id': 'C14', 'status': 'INFO'}))
    with pytest.raises(ValueError):
        ck.assemble(dict(checks, C7={'id': 'C8', 'status': 'INFO'}))
    with pytest.raises(ValueError):
        ck.assemble(dict(checks, C7={'id': 'C7', 'status': 'MAYBE'}))
    with pytest.raises(ValueError):
        ck.assemble(dict(checks, C7={'id': 'C7', 'status': 'INFO', 'x': float('inf')}))
    with pytest.raises(ck.CheckScopeError):
        ck.assemble(dict(checks, C7={'id': 'C7', 'status': 'INFO', 'valid': False}))


def test_T22_changes_numbers_lists_C1_when_it_voids_or_excludes_and_C5_when_it_voids_E():
    checks = _ok_checks()
    assert ck.changes_numbers(checks) == []
    checks['C1'] = ck.c1_frequency(_cells(3, 1))
    assert ck.changes_numbers(checks) == ['C1']
    checks['C1'] = ck.c1_frequency(_cells(4, 1))
    assert ck.changes_numbers(checks) == ['C1']
    checks['C5'] = dict(checks['C5'], void_E_cells=['x'])
    assert ck.changes_numbers(checks) == ['C1', 'C5']
    checks['C1'] = ck.c1_frequency(_cells(5, 0))
    checks['C5'] = dict(checks['C5'], void_E_cells=[], void_E_block=True)
    assert ck.changes_numbers(checks) == ['C5']
    # a check that fails on its own numbers (C9 with large differences, C11 with a biased class) changes nothing
    checks['C5'] = {'id': 'C5', 'status': 'PASS', 'void_E_cells': [], 'void_E_block': False}
    checks['C9'] = {'id': 'C9', 'status': 'INFO', 'within': {'accept_set': False, 'ks0_10': False, 'float64': False}}
    checks['C11'] = {'id': 'C11', 'status': 'FAIL'}
    assert ck.changes_numbers(checks) == []


def test_T22_the_c1_spread_fixture_has_240_step_cases_none_failing_and_the_ramp_and_scatter_limits():
    steps = [r for cell in C1['inject']['step'].values() for rows in cell.values() for r in rows]
    assert len(steps) == C1['step_cases_total'] == 240 and not any(r['fails'] for r in steps)
    assert max(r['spread_s'] for r in steps) < 0.10
    for cell, rows in C1['inject']['ramp'].items():
        assert [r['total_drift_s'] for r in rows if r['fails']][0] == C1['ramp_smallest_failing_total_s'][cell] == 0.3
        assert all((r['spread_s'] > 0.10) is r['fails'] for r in rows)
    for cell, rows in C1['inject']['jitter'].items():
        assert [r['sigma_s'] for r in rows if r['fails']][0] == C1['jitter_smallest_failing_sigma_s'][cell] == 0.1
    # the fixture's own flags against its own spread values: ONE entry says fails=true with spread 0.094 (spec_issues)
    odd = [(cell, r['sigma_s'], r['spread_s']) for cell, rows in C1['inject']['jitter'].items() for r in rows
           if r['fails'] is not (r['spread_s'] > 0.10)]
    assert odd == [('jl1edu-6140-20261204T222105Z', 0.1, 0.094)]
    assert all(c['spread_s'] < 0.0396 for c in C1['cells'].values())


# ================================================================================================================ C2

def _group_events(c, *, t2_extra_ms=0, late_phase=None, late_ms=0, site='jl1edu'):
    """Rows of one group at one site: phase p at model + 5 ms, phase 2 at t_ref = model(2) + t2_extra; optionally one phase late."""
    rows = []
    for p in range(3):
        t = model_t(c, p) + 5000000 + (t2_extra_ms * 1000000 if p == 2 else 0)
        if p == late_phase:
            t = model_t(c, 2) + 5000000 + late_ms * 1000000
        rows.append((c, p, t, 100 * c + p))
    return rows


def model_t(c, p, kd=KD):
    return T.model_ns(c, p, kd)


def test_C2_the_D_lambda_table_of_nine_runs_with_a_late_group_and_the_equality_boundary():
    c0 = 44406000
    rows = []
    # group a: phase 0 arrives 3500 ms after t_ref; group b: phase 0 exactly 4000 ms after t_ref (equality admits at D = 4 s, LAMBDA 0)
    rows += _group_events(c0, late_phase=0, late_ms=3500)
    rows += _group_events(c0 + 1, late_phase=0, late_ms=4000)
    rows += _group_events(c0 + 2)                                          # an ordinary group
    src = T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', [r + (2,) for r in rows])
    out = ck.c2_table([src], s1_counters=[c0 + 2])
    table = {(r['D_s'], r['lambda_ms']): r for r in out['rows']}
    assert sorted(table) == [(d, l) for d in (3, 4, 5) for l in (0, 500, 1000)] and len(out['rows']) == 9
    # by hand: cutoff = t_ref + D - LAMBDA; a = in iff 3500 <= D*1000 - L; b = in iff 4000 <= D*1000 - L; c always in
    for (d, l), r in table.items():
        want_in = 1 + int(3500 <= d * 1000 - l) + int(4000 <= d * 1000 - l)
        assert r['complete_in'] == want_in and r['complete_any'] == 3 and r['late'] == 3 - want_in, (d, l)
        assert r['conflict'] == 0 and r['groups'] == 3
    assert table[(3, 0)]['complete_in'] == 1 and table[(4, 0)]['complete_in'] == 3 and table[(4, 500)]['complete_in'] == 2
    assert table[(4, 1000)]['complete_in'] == 1 and table[(5, 1000)]['complete_in'] == 3
    assert out['status'] == 'INFO'
    # the literal run (D = 4 s, LAMBDA 0): 3 complete_any, none late
    assert out['late_share'] == {'num': 0, 'den': 3, 'value': 0.0} and out['late_share_within_0p01'] is True


def test_C2_late_share_is_tested_at_one_percent_exactly_and_the_s1_within_lambda_counts_are_strict():
    c0 = 44406000
    rows = []
    for i in range(99):
        rows += _group_events(c0 + i)
    rows += _group_events(c0 + 99, late_phase=0, late_ms=4001)               # 1 late of 100 complete_any: 1 percent, allowed
    src = T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', [r + (2,) for r in rows])
    out = ck.c2_table([src])
    assert out['late_share'] == {'num': 1, 'den': 100, 'value': 0.01} and out['late_share_within_0p01'] is True
    assert out['s1_within_lambda'] is None
    rows += _group_events(c0 + 100, late_phase=1, late_ms=4001)               # 2 late of 101: above one percent
    src = T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', [r + (2,) for r in rows])
    out = ck.c2_table([src])
    assert out['late_share']['num'] == 2 and out['late_share']['den'] == 101 and out['late_share_within_0p01'] is False
    # S1 groups within LAMBDA of their cutoff: cutoff - t_complete = 0, 0.3 s, 0.5 s, 0.9 s, 1.0 s, 2 s (phase 0 sets t_complete)
    rows, s1 = [], []
    for i, lag_ms in enumerate((4000, 3700, 3500, 3100, 3000, 2000)):          # t_complete - t_ref
        c = c0 + 1000 + i
        rows += _group_events(c, late_phase=0, late_ms=lag_ms)
        s1.append(c)
    src = T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', [r + (2,) for r in rows])
    out = ck.c2_table([src], s1_counters=s1)
    assert out['s1_within_lambda'] == {'0': 0, '500': 2, '1000': 4}           # strictly below LAMBDA: 0 and 0.3 s; then 0.5 s and 0.9 s too
    assert ck.within_lambda_count(mg.merge_frequency([src]), set(s1), 1) == 1       # one ns of budget removes only the group at the cutoff
    with pytest.raises(ValueError):
        ck.c2_table([src], s1_counters=[c0 + 999999])                            # an S1 counter that is not a complete_in group


def test_C2_the_late_share_denominator_is_S1_S2_S3_S4_complete_in_plus_late_not_complete_any():
    """7: late share = (S3 + S4) / (S1 + S2 + S3 + S4). S1 + S2 = complete_in, S3 + S4 = complete_any and not complete_in. A late conflict
    drops a unit of an in-time group from merged_any: the group stays complete_in (S1/S2) but is not complete_any, so the two
    denominators differ. Here: 98 ordinary groups, 1 in-time group with a late conflict, 1 late group: 99 complete_in, 99 complete_any,
    1 late; the spec share is 1 / 100 (allowed, exactly 1 percent), 1 / 99 would be above it."""
    c0 = 44406000
    A, B = 'jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z'
    rows = []
    for i in range(98):
        rows += _group_events(c0 + i)
    rows += _group_events(c0 + 98)                                                     # complete in time at A ...
    rows += _group_events(c0 + 99, late_phase=0, late_ms=4001)                         # one late group
    a = T.cell_arrival(A, 'jl1edu', [r + (2,) for r in rows])
    other = bytearray(H.du_bytes(100 * (c0 + 98) + 1))
    other[0] ^= 0xFF
    b = T.cell_arrival(B, 'edo', [(c0 + 98, 1, model_t(c0 + 98, 2) + 5000000 + 5000000000, bytes(other), 2)])      # ... a late copy that differs
    res = mg.merge_frequency([a, b])
    g = res.groups[c0 + 98]
    assert g.complete_in and not g.complete_any and (c0 + 98, 1) in res.late_conflicts
    s = mg.summarize(res)
    assert (s['complete_in'], s['complete_any'], s['late']) == (99, 99, 1)             # equal counts, but not the same groups
    assert res.groups[c0 + 99].complete_any and not res.groups[c0 + 99].complete_in
    out = ck.c2_table([a, b])
    assert out['late_share'] == {'num': 1, 'den': 100, 'value': 0.01} and out['late_share_within_0p01'] is True
    assert 100 * 1 > 99                                                                # over complete_any (99) the same share would be above 1 percent
    # the table rows keep their own counts (complete_any: groups with all three units held in some copy)
    lit = {(r['D_s'], r['lambda_ms']): r for r in out['rows']}[(4, 0)]
    assert (lit['complete_in'], lit['late'], lit['complete_any']) == (99, 1, 99)


def test_C2_reproduces_the_fixture_csv_shape_columns_for_a_flat_pair():
    import csv
    with open(FIXTURES / 'sensitivity_D_lambda.csv', newline='') as fh:
        want = list(csv.DictReader(fh))
    assert [(float(r['D_s']), float(r['lambda_s'])) for r in want] == [(d, l) for d in (3.0, 4.0, 5.0) for l in (0.0, 0.5, 1.0)]
    c0 = 44406000
    rows = [r for i in range(6) for r in _group_events(c0 + i, site='jl1edu')]
    src = T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', [r + (2,) for r in rows])
    out = ck.c2_table([src])
    for r in out['rows']:
        assert (r['complete_any'], r['complete_in'], r['late']) == (6, 6, 0) and r['first_rx'] == {'jl1edu': 6} and r['conflict'] == 0


# ================================================================================================================ C3

def _two_cells(lags_ns, extra_jl=(), khz=6140):
    """A jl1edu and an edo cell sharing units c0.. with t_a(jl) - t_a(edo) = the given lags (one shared unit per lag)."""
    base = model_t(44406000, 0)
    jl, edo = [], []
    for i, lag in enumerate(lags_ns):
        c = 44406000 + i // 3
        p = i % 3
        t = base + i * 1000000
        jl.append((c, p, t + lag, i, 2))
        edo.append((c, p, t, i, 2))
    jl += list(extra_jl)
    return (T.cell_arrival('jl1edu-%d-20261204T220059Z' % khz, 'jl1edu', jl, khz=khz),
            T.cell_arrival('edo-%d-20261204T220757Z' % khz, 'edo', edo, khz=khz))


def test_C3_lower_median_of_the_lag_over_the_shared_units_even_and_odd_counts():
    a, b = _two_cells([4000000, 1000000, 3000000, 2000000])                    # sorted 1, 2, 3, 4 ms: lower median index (4-1)//2 = 1
    out = ck.c3_pairs([a, b])
    p, = out['pairs']
    assert (p['n_shared'], p['median_ns'], p['median_s']) == (4, 2000000, 0.002)
    assert p['within_0p5s'] is True and p['flagged_over_1p5s'] is False and out['status'] == 'INFO' and out['flagged'] == []
    a, b = _two_cells([-30000000, -27500000, -25000000])                       # odd count: the middle one, the Dec-4 sign (jl before edo)
    assert ck.c3_pairs([a, b])['pairs'][0]['median_s'] == -0.0275


def test_C3_thresholds_0_5_s_and_1_5_s_are_decided_exactly_in_integer_ns():
    for lag, within, flagged in ((500000000, True, False), (500000001, False, False), (-500000000, True, False), (-500000001, False, False),
                                 (1500000000, False, False), (1500000001, False, True), (-1500000001, False, True)):
        a, b = _two_cells([lag] * 3)
        p = ck.c3_pairs([a, b])['pairs'][0]
        assert (p['within_0p5s'], p['flagged_over_1p5s']) == (within, flagged), lag
    a, b = _two_cells([1600000000] * 3)
    assert ck.c3_pairs([a, b])['flagged'] == [a.stem + '+' + b.stem]


def test_C3_disjoint_cells_have_no_median_the_first_copy_of_a_duplicate_key_is_used_and_two_bands_are_refused():
    a, b = _two_cells([1000000] * 3)
    other = T.cell_arrival('edo-6140-20261204T222802Z', 'edo', [(44499999, 0, 5, 1, 2)])
    out = ck.c3_pairs([a, b, other])
    pairs = {(p['jl1edu'], p['edo']): p for p in out['pairs']}
    assert pairs[(a.stem, other.stem)] == {'jl1edu': a.stem, 'edo': other.stem, 'n_shared': 0}
    assert len(out['pairs']) == 2
    # a duplicate key in a file: only the first row of the key counts (the GroupStore rule)
    dup = T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu',
                         [(44406000, 0, model_t(44406000, 0) + 7000000, 1, 2), (44406000, 0, model_t(44406000, 0) + 900000000, 2, 2)])
    e = T.cell_arrival('edo-6140-20261204T220757Z', 'edo', [(44406000, 0, model_t(44406000, 0), 1, 2)])
    assert ck.c3_pairs([dup, e])['pairs'][0]['median_ns'] == 7000000
    x, y = _two_cells([1], khz=6140)
    z = T.cell_arrival('edo-3205-20261204T220757Z', 'edo', [(44406000, 0, 5, 1, 2)], khz=3205)
    with pytest.raises(ValueError):
        ck.c3_pairs([x, y, z])
    # several cells per site: every jl1edu x edo pair is listed
    a2 = T.cell_arrival('jl1edu-6140-20261204T222105Z', 'jl1edu', [(44406000, 0, model_t(44406000, 0) + 1, 1, 2)])
    assert len(ck.c3_pairs([a, b, a2, other])['pairs']) == 4


# ================================================================================================================ C4

def test_C4_thresholds_are_integer_tests_and_unknown_quantities_are_none():
    r = ck.c4_cell('c', 0, {133218195: 920}, 4, 1000)
    assert (r['multi_record_ok'], r['one_offset_ok'], r['outliers_ok']) == (True, True, True)         # 4 of 1000 = 0.4 percent
    assert ck.c4_cell('c', 0, {1: 5}, 5, 1000)['outliers_ok'] is True and ck.c4_cell('c', 0, {1: 5}, 6, 1000)['outliers_ok'] is False
    assert ck.c4_cell('c', 1, {1: 5}, 0, 1000)['multi_record_ok'] is False
    two = ck.c4_cell('c', 0, {1: 5, 2: 3}, 0, 8)
    assert two['one_offset_ok'] is False and two['n_offsets'] == 2 and two['offsets'] == {'1': 5, '2': 3}
    nothing = ck.c4_cell('c', 0, {}, 0, 0)
    assert nothing['one_offset_ok'] is None and nothing['outliers_ok'] is None
    freq = ck.c4_frequency([ck.c4_cell('b', 0, {1: 1}, 0, 10), ck.c4_cell('a', 2, {1: 1}, 0, 10)])
    assert [c['stem'] for c in freq['cells']] == ['a', 'b'] and freq['multi_record_units'] == 2 and freq['status'] == 'INFO'
    assert freq['all_within_thresholds'] is False and freq['rec_min'] is None            # no rec_min result handed in


DUMP = '/x/rf/msc.bin'


def _rec_cell(stem, site, kd, units, E, prov, tmp_sample_pairs=10 ** 13):
    """A synthetic cell with a K2 map of 1 ns per sample (arrival = base + E) and the given provenance."""
    base = 1796421000000000000
    counters = np.array([u[0] for u in units], dtype=np.int64)
    phases = np.array([u[1] for u in units], dtype=np.uint8)
    du = np.array([np.frombuffer(H.du_bytes(u[2]), np.uint8) for u in units])
    cm = clk.MapK2(0, base, tmp_sample_pairs, base + tmp_sample_pairs, tmp_sample_pairs)
    return ar.CellInput(stem, site, 6140, counters, phases, du, prov, DUMP, tmp_sample_pairs, clock=cm, E=np.asarray(E, dtype=np.int64),
                        n_msc_records=len(E), msc_identity='pass'), base


def test_C4_rec_min_sensitivity_counts_the_units_and_groups_whose_in_time_status_would_change():
    c = 44406000
    air = [model_t(c, p, 0) for p in range(3)]
    kd_a, kd_b = 3700000000, 8500000000
    base = 1796421000000000000
    e2 = air[2] + kd_a + 10000000 - base                                   # phase 2 of site A: model + 10 ms by record 30
    E_a = np.zeros(40, dtype=np.int64)
    E_a[:21] = e2 - 400000000                                              # records 0..20 : phase 1 at its model + 10 ms (400 ms earlier)
    E_a[21:29] = np.round(np.linspace(e2 - 400000000, e2 - 20000000, 9)[1:]).astype(np.int64)
    E_a[28] = e2 - 20000000
    E_a[29], E_a[30] = e2 - 10000000, e2
    E_a[31:] = e2 + 10000000 * np.arange(1, 10)
    E_a = np.maximum.accumulate(E_a)
    # unit (c, 1): record 20; unit (c, 2): packets 0-2 at record 30, packet 3 at records 35 and 28 (rec = 30, rec_min = 28)
    prov_a = {}
    for q in range(4):
        prov_a['%d,1,%d' % (c, q)] = [[DUMP, 20]]
        prov_a['%d,2,%d' % (c, q)] = [[DUMP, 30]] if q < 3 else [[DUMP, 35], [DUMP, 28]]
    cell_a, _ = _rec_cell('jl1edu-6140-20261204T220059Z', 'jl1edu', kd_a, [(c, 1, 1), (c, 2, 2)], E_a, prov_a)
    # site B holds phase 0 only: its model time (Kd_B = 8.5 s) puts it 3.99 s after t_ref (rec) and 4.01 s after t_ref (rec_min)
    E_b = np.full(10, air[0] + kd_b - base, dtype=np.int64) + np.arange(10)
    prov_b = {'%d,0,%d' % (c, q): [[DUMP, 3]] for q in range(4)}
    cell_b, _ = _rec_cell('edo-6140-20261204T220757Z', 'edo', kd_b, [(c, 0, 0)], E_b, prov_b)
    preps = [ar.prepare_cell(cell_a), ar.prepare_cell(cell_b)]
    assert all(p.e_valid for p in preps) and preps[0].n_multi_record == 1 and preps[1].n_multi_record == 0
    assert preps[0].records.rec.tolist() == [20, 30] and preps[0].records.rec_min.tolist() == [20, 28]
    choices = {'jl1edu-6140-20261204T220059Z': ar.KdChoice(kd_a, 'own', []), 'edo-6140-20261204T220757Z': ar.KdChoice(kd_b, 'own', [])}
    arrivals = [ar.finish_cell(p, choices[p.cell.stem]) for p in preps]
    assert [a.n_outlier for a in arrivals] == [0, 0] and set(np.concatenate([a.tier for a in arrivals]).tolist()) == {2}
    base_res = mg.merge_frequency(arrivals)
    g = base_res.groups[c]
    assert g.complete_in and g.in_time == 0b111
    assert g.first_t[0] - g.t_ref == 3990000003                                  # phase 0 of B: 3.99 s after t_ref (+ record 3 at 1 ns/sample)
    out = ck.c4_rec_min_flips(preps, choices, base_res)
    assert out == {'unit_in_time_flips': 1, 'group_complete_in_flips': 1, 'units': [[c, 0]], 'groups': [c]}
    cells = [ck.c4_cell_from_cell(p, a) for p, a in zip(preps, arrivals)]
    assert cells[0]['multi_record_units'] == 1 and cells[1]['multi_record_units'] == 0
    assert cells[0]['offsets'] == {str(3 * c + 1 - 20): 1, str(3 * c + 2 - 30): 1}        # t - r per unit; two different offsets here
    assert cells[0]['one_offset_ok'] is False
    freq = ck.c4_frequency(cells, out)
    assert freq['rec_min'] == out and freq['multi_record_units'] == 1 and freq['all_within_thresholds'] is False
    # without a multi-record unit the rec_min result is not printed
    assert ck.c4_frequency([cells[1]], out)['rec_min'] is None


def test_C4_the_outlier_denominator_is_the_E_based_units_not_all_units_of_the_cell():
    """A cell with 300 units of which only 10 have an E-based arrival (the other 290 have no record: tier A3) and 1 outlier among the 10:
    1 of 10 is 10 percent (outliers_ok False); against all 300 units it would be 0.33 percent and pass."""
    c0 = 44406000
    kd = 3700000000
    units = [(c0 + g, p, 100 * g + p) for g in range(100) for p in range(3)]            # 300 units, three phases of 100 groups
    e_units = [(c0 + g, 0) for g in range(10)]                                          # the 10 units with a record: phase 0 of groups 0..9
    base = 1796421000000000000
    E = np.array([T.model_ns(c, p, kd) - base for c, p in e_units], dtype=np.int64)
    E[5] += 300000000                                                                   # unit 5 is 0.3 s from its model time: an outlier
    assert (np.diff(E) > 0).all()
    prov = {}
    for r, (c, p) in enumerate(e_units):
        for q in range(4):
            prov['%d,%d,%d' % (c, p, q)] = [[DUMP, r]]
    cell, _base = _rec_cell('jl1edu-6140-20261204T220059Z', 'jl1edu', kd, units, E, prov)
    prep = ar.prepare_cell(cell)
    assert prep.e_valid and len(prep.rows) == 300 and int(prep.e_mask.sum()) == 10
    arrival = ar.finish_cell(prep, ar.KdChoice(kd, 'own', []))
    assert (arrival.n_e_units, arrival.n_outlier, arrival.n_units_in_file) == (10, 1, 300) and len(arrival.t_a) == 300
    assert arrival.tier.tolist().count(3) == 290 + 1                                     # no record, plus the outlier (re-placed on the model)
    out = ck.c4_cell_from_cell(prep, arrival)
    assert (out['n_units'], out['n_outlier']) == (10, 1) and out['outliers_ok'] is False
    assert 1 * 1000 <= 300 * 5 and not (1 * 1000 <= 10 * 5)                              # the two denominators decide differently
    # the same cell without the outlier: 0 of 10, fine
    E2 = E.copy()
    E2[5] -= 300000000
    cell2, _ = _rec_cell('jl1edu-6140-20261204T220059Z', 'jl1edu', kd, units, E2, prov)
    prep2 = ar.prepare_cell(cell2)
    out2 = ck.c4_cell_from_cell(prep2, ar.finish_cell(prep2, ar.KdChoice(kd, 'own', [])))
    assert (out2['n_units'], out2['n_outlier'], out2['outliers_ok']) == (10, 0, True)


# ================================================================================================================ C5

def _E(n, step=19200, first=119040):
    return first + step * np.arange(n, dtype=np.int64)


def test_C5_a_sane_E_passes_and_each_sanity_condition_fails_alone():
    E, sp = _E(300), 57600000
    ok = ck.c5_cell('s', 'pass', E, sp, msc_bytes=300 * 732)
    assert ok['status'] == 'PASS' and ok['failed'] == [] and ok['void_E'] is False
    cases = {
        'len': ck.c5_cell('s', 'pass', E, sp, msc_bytes=299 * 732),
        'size': ck.c5_cell('s', 'pass', E, sp, msc_bytes=300 * 732 + 1),
        'one_value': ck.c5_cell('s', 'pass', np.full(300, 119040), sp),
        'first_not_below_10pc': ck.c5_cell('s', 'pass', E - E[0] + 5760000, sp),
        'outside': ck.c5_cell('s', 'pass', E, 119040 + 19200 * 100),
        'hash': ck.c5_cell('s', 'fail', E, sp),
    }
    assert cases['len']['failed'] == ['len_E_ne_msc_records'] and cases['size']['failed'] == ['msc_size_not_multiple_of_732']
    assert 'E_single_value' in cases['one_value']['failed'] and cases['hash']['failed'] == ['msc_identity_fail']
    assert cases['first_not_below_10pc']['failed'] == ['E0_not_below_10_percent'] and 'E_outside_wav' in cases['outside']['failed']
    for r in cases.values():
        assert r['status'] == 'FAIL' and r['void_E'] is True
    dec = E.copy()
    dec[100] = dec[99] - 1
    assert 'E_decreasing' in ck.c5_cell('s', 'pass', dec, sp)['failed']


def test_C5_the_first_E_must_be_below_ten_percent_of_the_wav_at_the_exact_boundary():
    sp = 57600000
    for first, ok in ((5759999, True), (5760000, False)):
        E = first + 19200 * np.arange(10, dtype=np.int64)
        assert ck.c5_cell('s', 'pass', E, 10 * sp)['status'] == 'PASS'           # a 10x longer wav: the same E is fine
        r = ck.c5_cell('s', 'pass', E, sp)
        assert (r['status'] == 'PASS') is ok, first
    # the real Dec-4 value E[0] = 119040 of 57,600,000 is far below, and the rejected parse (the probe seek raised the position) is E = wav length
    assert ck.c5_cell('s', 'pass', _E(5), sp)['status'] == 'PASS'
    naive = ck.c5_cell('s', 'pass', np.full(300, sp), sp, msc_bytes=300 * 732)
    assert naive['status'] == 'FAIL' and set(naive['failed']) == {'E_single_value', 'E0_not_below_10_percent'}


def test_C5_a_missing_dump_makes_the_hash_equality_not_applicable_never_a_failure():
    E, sp = _E(50), 57600000
    r = ck.c5_cell('s', 'not_applicable', E, sp)
    assert r['status'] == 'PASS' and r['identity'] == 'not_applicable' and r['failed'] == []
    none = ck.c5_cell('s', 'not_applicable', None, sp)
    assert none['status'] == 'NOT_APPLICABLE' and none['void_E'] is False and none['failed'] == []
    with pytest.raises(ValueError):
        ck.c5_cell('s', 'maybe', E, sp)


class FakeDream:
    """A stub of Dream that knows the truth: on a prefix of n sample pairs it has written the records i with E_true[i] <= n; every call
    is logged."""

    def __init__(self, e_true):
        self.e = np.asarray(e_true, dtype=np.int64)
        self.calls = []

    def __call__(self, n_pairs):
        self.calls.append(int(n_pairs))
        return int((self.e <= n_pairs).sum())


@pytest.mark.parametrize('n,expect_r', [(2, [1]), (3, [1, 2]), (4, [2, 3]), (101, [50, 100]), (150, [75, 100]), (300, [100, 150]),
                                        (1000, [100, 500])])
def test_C5_prefix_spot_check_chooses_r_min_100_n_minus_1_and_n_over_2_and_calls_Dream_on_E_r_minus_640_and_E_r(n, expect_r):
    E = _E(n)
    dream = FakeDream(E)
    res = ck.c5_spot_check(E, dream)
    assert expect_r == sorted({min(100, n - 1), n // 2})                         # r = min(100, n - 1) and r = floor(n / 2), once each
    assert sorted(c['r'] for c in res['checks']) == expect_r
    want_pairs = sorted((int(E[r]) - 640, int(E[r])) for r in expect_r)
    assert len(dream.calls) == 2 * len(expect_r)
    assert sorted(zip(dream.calls[0::2], dream.calls[1::2])) == want_pairs        # each r: Dream on E[r] - 640 pairs, then on E[r] pairs
    assert res['ok'] is True
    for c in res['checks']:
        assert (c['records_short'], c['records_at_E']) == (c['r'], c['r'] + 1)


def test_C5_a_wrong_E_fails_the_spot_check_and_a_single_record_is_not_checkable():
    truth = _E(300)
    for shift in (640, -1, -640, 19200, -19200):
        wrong = truth + shift
        res = ck.c5_spot_check(wrong, FakeDream(truth))
        assert res['ok'] is False and not any(c['ok'] for c in res['checks']), shift
    # the resolution of the check is the 640-pair read quantum: an E that is 0 to 639 pairs too late still gives r records on E[r] - 640
    # pairs and r + 1 on E[r] pairs (the spec's two conditions), one pair earlier or 640 later does not
    for shift in (0, 1, 639):
        assert ck.c5_spot_check(truth + shift, FakeDream(truth))['ok'] is True, shift
    # a wrong E at only one of the two records still fails the pair
    mixed = truth.copy()
    mixed[150:] += 640
    res = ck.c5_spot_check(mixed, FakeDream(truth))
    assert [c['ok'] for c in res['checks']] == [True, False] and res['ok'] is False
    with pytest.raises(ValueError):
        ck.c5_spot_check(_E(1), FakeDream(_E(1)))
    short = ck.c5_spot_check(np.array([100, 600]), FakeDream([100, 600]))
    assert short['checks'][0]['reason'] == 'prefix_not_positive' and short['ok'] is False       # E[r] - 640 must be positive


def _cellobj(stem, E, e_valid=True):
    from m1lib.cells import parse_stem
    ident = parse_stem(stem)
    return SimpleNamespace(stem=stem, site=ident.site, khz=ident.khz, E=None if E is None else np.asarray(E, dtype=np.int64), e_valid=e_valid)


def test_C5_the_spot_check_cell_of_a_pair_is_the_first_in_stem_order_with_a_valid_E_of_two_or_more_records():
    jl_a, jl_b = 'jl1edu-6140-20261204T220059Z', 'jl1edu-6140-20261204T222105Z'
    edo_a, edo_b = 'edo-6140-20261204T220757Z', 'edo-6140-20261204T222802Z'
    cells = [_cellobj(jl_b, _E(300)), _cellobj(jl_a, _E(300), e_valid=False),             # the earlier jl cell has a void E: skipped
             _cellobj(edo_b, _E(300)), _cellobj(edo_a, _E(1)),                              # the earlier edo cell has a single record: skipped
             _cellobj('edo-3205-20261204T220757Z', None)]                                   # no timing pass at all: not applicable
    made = []

    def factory(stem):
        made.append(stem)
        return FakeDream(_E(300))

    out = ck.c5_pairs(cells, factory)
    got = {(p['site'], p['khz']): (p['stem'], p['status']) for p in out}
    assert got == {('jl1edu', 6140): (jl_b, 'PASS'), ('edo', 3205): (None, 'NOT_APPLICABLE'), ('edo', 6140): (edo_b, 'PASS')} and len(out) == 3
    assert sorted(made) == sorted([jl_b, edo_b])                                         # Dream is built for the two picked cells only
    assert all('checks' in p for p in out if p['status'] != 'NOT_APPLICABLE')
    # the first cell of a pair in stem order whose E is void is skipped, but a failing spot check of the picked cell is reported
    bad = ck.c5_pairs([_cellobj(jl_a, _E(300))], lambda stem: FakeDream(_E(300) + 640))
    assert [(p['stem'], p['status']) for p in bad] == [(jl_a, 'FAIL')] and not any(c['ok'] for c in bad[0]['checks'])


def test_C5_block_status_void_lists_and_the_tier_consequence_through_prepare_cell():
    cells = [ck.c5_cell('b', 'pass', _E(50), 57600000), ck.c5_cell('a', 'fail', _E(50), 57600000), ck.c5_cell('c', 'pass', None, 57600000)]
    pairs_ok = [{'site': 'jl1edu', 'khz': 6140, 'stem': 'a', 'status': 'PASS'}]
    blk = ck.c5_block(cells, pairs_ok)
    assert blk['status'] == 'FAIL' and blk['void_E_cells'] == ['a'] and blk['void_E_block'] is False and [c['stem'] for c in blk['cells']] == ['a', 'b', 'c']
    spot_bad = [{'site': 'jl1edu', 'khz': 6140, 'stem': 'a', 'status': 'FAIL'}]
    blk2 = ck.c5_block([cells[0]], spot_bad)
    assert blk2['status'] == 'FAIL' and blk2['void_E_block'] is True and blk2['failed_pairs'] == ['jl1edu-6140']
    assert ck.c5_block([cells[0]], pairs_ok)['status'] == 'PASS'
    assert ck.c5_block([cells[2]], [{'site': 'edo', 'khz': 3205, 'stem': None, 'status': 'NOT_APPLICABLE'}])['status'] == 'NOT_APPLICABLE'
    assert ck.c5_block([], [])['status'] == 'NOT_APPLICABLE'
    # the consequence: tier A3 for the void cell only (hash mismatch) or for every cell of the block (failed spot check)
    c = 44406000
    units = [(c + i // 3, i % 3, i) for i in range(12)]
    E = np.array([model_t(c + i // 3, i % 3, KD) - 1796421000000000000 for i in range(12)], dtype=np.int64)
    prov = {'%d,%d,%d' % (c + i // 3, i % 3, q): [[DUMP, i]] for i in range(12) for q in range(4)}
    cell1, _ = _rec_cell('jl1edu-6140-20261204T220059Z', 'jl1edu', KD, units, E, prov)
    cell2, _ = _rec_cell('edo-6140-20261204T220757Z', 'edo', KD, units, E, prov)
    for ci in (cell1, cell2):
        ci.sample_pairs = 10 ** 13
    base_tiers = [set(ar.finish_cell(ar.prepare_cell(x), ar.KdChoice(KD, 'own', [])).tier.tolist()) for x in (cell1, cell2)]
    assert base_tiers == [{2}, {2}]
    only_one = {'cells': [{'stem': cell1.stem, 'failed': ['msc_identity_fail']}, {'stem': cell2.stem, 'failed': []}],
                'void_E_cells': [cell1.stem], 'void_E_block': False}
    voided = ck.c5_void_inputs([cell1, cell2], only_one)
    assert voided[0] is not cell1 and voided[1] is cell2 and cell1.void_reasons == []             # the input is not modified
    tiers = [set(ar.finish_cell(ar.prepare_cell(x), ar.KdChoice(KD, 'own', [])).tier.tolist()) for x in voided]
    assert tiers == [{3}, {2}]
    block = dict(only_one, void_E_cells=[], void_E_block=True)
    tiers = [set(ar.finish_cell(ar.prepare_cell(x), ar.KdChoice(KD, 'own', [])).tier.tolist()) for x in ck.c5_void_inputs([cell1, cell2], block)]
    assert tiers == [{3}, {3}]
    assert ar.prepare_cell(ck.c5_void_inputs([cell1], block)[0]).e_reasons == ['c5_spot_check_failed']


# ================================================================================================================ C6

def _clock_pair(n_pairs, **kw):
    rows, truth, step_sample, base = H.synth_rows(n_pairs, **kw)
    stamped = [r for r in rows if r[2] is not None]
    k1 = clk.MapK1.from_rows(rows, n_pairs)
    k2 = clk.MapK2(stamped[0][0], stamped[0][2], stamped[-1][0], stamped[-1][2], n_pairs)
    return rows, truth, k1, k2, base, step_sample


def test_C6_max_difference_of_the_two_maps_over_the_units_equals_a_scalar_loop_and_a_float_formula():
    n = 57600000
    rows, truth, k1, k2, base, _ = _clock_pair(n)
    rng = np.random.default_rng(6)
    samples = np.sort(rng.integers(0, n, 400))
    r = ck.c6_cell('c', k1, k2, samples, {'A1': 0, 'A2': 400, 'A3': 0})
    loop = max(abs(k1.map(int(s)) - k2.map(int(s))) for s in samples)
    assert r['max_abs_diff_ns'] == loop and r['n_units'] == 400 and r['k2'] == 'available'      # vectorised == scalar, exact
    fs, fns = [(x[0], x[2]) for x in rows if x[2] is not None][0]
    ls, lns = [(x[0], x[2]) for x in rows if x[2] is not None][-1]
    float_diff = max(abs(truth(int(s)) + base - (fns + (int(s) - fs) * (lns - fns) / (ls - fs))) for s in samples)
    assert abs(r['max_abs_diff_ns'] - float_diff) < 60000                                        # the K1 error bound of T1 (50 us) + noise
    assert r['within_limit'] is True and r['breaks'] == 0 and r['tiers'] == {'A1': 0, 'A2': 400, 'A3': 0}
    assert r['max_abs_diff_ns'] < 1000000                                                        # <= 1 ms on a clean clock


def test_C6_a_receiver_clock_step_is_a_break_the_cell_is_listed_and_the_maps_disagree_by_more_than_1_ms():
    n = 57600000
    rows, truth, k1, k2, base, step_sample = _clock_pair(n, step_ns=5000000)
    samples = np.arange(0, n, 9973)
    r = ck.c6_cell('c', k1, k2, samples)
    assert r['breaks'] == 1 and r['listed_breaks'] is True
    assert r['max_abs_diff_ns'] > 1000000 and r['within_limit'] is False                        # a 5 ms step is half a step from the line
    assert r['max_abs_diff_ns'] == max(abs(k1.map(int(s)) - k2.map(int(s))) for s in samples)
    freq = ck.c6_frequency([r, ck.c6_cell('a', *_clock_pair(n)[2:4], samples)])
    assert freq['status'] == 'INFO' and freq['cells_with_breaks'] == ['c'] and [c['stem'] for c in freq['cells']] == ['a', 'c']


def test_C6_without_a_k2_map_the_cell_is_reported_and_the_limit_is_inclusive():
    n = 57600000
    _rows, _truth, k1, k2, _base, _s = _clock_pair(n)
    r = ck.c6_cell('c', k1, None, np.array([0, 100]))
    assert r['k2'] == 'unavailable' and r['max_abs_diff_ns'] is None and r['within_limit'] is None
    samples = np.arange(0, n, 50000)
    m = ck.c6_cell('c', k1, k2, samples)['max_abs_diff_ns']
    assert ck.c6_cell('c', k1, k2, samples, limit_ns=m)['within_limit'] is True
    assert ck.c6_cell('c', k1, k2, samples, limit_ns=m - 1)['within_limit'] is False
    assert ck.c6_cell('c', k1, k2, np.array([], dtype=np.int64))['max_abs_diff_ns'] == 0


# ================================================================================================================ C7

def test_C7_pooled_accept_rate_with_a_99_9_percent_clopper_pearson_interval_against_0_90():
    from scipy.stats import beta
    for x, n in ((506, 552), (0, 100), (100, 100), (1, 7), (3000, 4000)):
        res = ck.c7({'block': {'n': n, 'accepted': x}, 'flags': []})
        lo = 0.0 if x == 0 else float(beta.ppf(0.0005, x, n - x + 1))
        hi = 1.0 if x == n else float(beta.ppf(0.9995, x + 1, n - x))
        got = res['pooled']
        assert got['ci999'] == pytest.approx([lo, hi], rel=1e-12, abs=1e-15) and got['rate'] == x / n and got['ref'] == 0.90
        assert got['ref_inside'] is (lo <= 0.90 <= hi) and res['status'] == 'INFO'
    # 99.9 percent is wider than the 95 percent interval of coverage.ci95
    assert ck.c7({'block': {'n': 552, 'accepted': 506}, 'flags': []})['pooled']['ref_inside'] is True       # 506/552, DEV: contains 0.90
    wide = ck.c7({'block': {'n': 552, 'accepted': 506}, 'flags': []})['pooled']['ci999']
    narrow = cv.clopper_pearson(506, 552, 0.95)
    assert wide[0] < narrow[0] < narrow[1] < wide[1]
    empty = ck.c7({'block': {'n': 0, 'accepted': 0}, 'flags': []})['pooled']
    assert empty['ci999'] is None and empty['rate'] is None and empty['ref_inside'] is None


def test_C7_lists_the_flags_of_the_drift_report_and_excludes_nothing():
    d = T.random_block(20261205, clk.utc_to_ms('2026-12-04T21:55:00Z'), clk.utc_to_ms('2026-12-05T00:03:00Z'))
    rep = dr.drift_report(dr.window_drifts(d['block'], d['facts'], d['accounts'], d['label_rows']), valid=True, reasons=[])
    res = ck.c7(rep)
    assert res['flags'] == rep['flags'] and res['n_flags'] == len(rep['flags']) > 0 and res['status'] == 'INFO'
    assert res['pooled']['n'] == rep['block']['n'] and res['pooled']['accepted'] == rep['block']['accepted']
    assert 'valid' not in res and 'void' not in res and 'excluded' not in str(sorted(res))


# ================================================================================================================ C8

def test_C8_lists_conflicts_late_conflicts_implausible_and_multi_row_keys_by_counter():
    c = 44406000
    good = bytes(H.du_bytes(1))
    bad = bytearray(good)
    bad[3] ^= 1
    a_rows = [(c, 0, model_t(c, 0) + 5, good, 2), (c, 1, model_t(c, 1) + 5, good, 2), (c, 2, model_t(c, 2) + 5, good, 2),
              (c + 1, 0, model_t(c + 1, 0) + 5, good, 2), (c + 1, 1, model_t(c + 1, 1) + 5, good, 2), (c + 1, 2, model_t(c + 1, 2) + 5, good, 2)]
    b_rows = [(c, 0, model_t(c, 0) + 9, bytes(bad), 2),                              # in time and different: a conflict, the unit is dropped
              (c + 1, 0, model_t(c + 1, 2) + 5000000000 + 7, bytes(bad), 2)]         # after the cutoff and different: a late conflict
    a = T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', a_rows, implausible=[(44499999, 2), (44400001, 0)],
                       multi_row_keys=[(c, 1, 2)])
    b = T.cell_arrival('edo-6140-20261204T220757Z', 'edo', b_rows)
    res = mg.merge_frequency([a, b])
    out = ck.c8(res, [b, a])
    assert out['conflicts'] == [[c, 0]] and out['late_conflicts'] == [[c + 1, 0]]
    assert out['implausible'] == {a.stem: [[44400001, 0], [44499999, 2]], b.stem: []} and out['multi_row_keys'] == {a.stem: [[c, 1, 2]], b.stem: []}
    assert out['counts'] == {'conflicts': 1, 'late_conflicts': 1, 'implausible': 2, 'multi_row_keys': 1} and out['all_zero'] is False
    assert out['status'] == 'INFO'
    clean = ck.c8(mg.merge_frequency([T.cell_arrival(a.stem, 'jl1edu', a_rows)]), [T.cell_arrival(a.stem, 'jl1edu', a_rows)])
    assert clean['all_zero'] is True and clean['conflicts'] == [] and clean['counts'] == {'conflicts': 0, 'late_conflicts': 0, 'implausible': 0, 'multi_row_keys': 0}
    json.dumps(out, allow_nan=False)


def test_C8_all_zero_is_false_when_any_one_of_the_four_counts_is_not_zero_and_each_one_alone_is_counted():
    c = 44406000
    good = bytes(H.du_bytes(1))
    bad = bytearray(good)
    bad[3] ^= 1
    A, B = 'jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z'
    a_rows = [(c, p, model_t(c, p) + 5, good, 2) for p in range(3)] + [(c + 1, p, model_t(c + 1, p) + 5, good, 2) for p in range(3)]
    zero = {'conflicts': 0, 'late_conflicts': 0, 'implausible': 0, 'multi_row_keys': 0}

    def run(*, b_rows=(), implausible=(), multi=()):
        a = T.cell_arrival(A, 'jl1edu', a_rows, implausible=list(implausible), multi_row_keys=list(multi))
        cells = [a] + ([T.cell_arrival(B, 'edo', list(b_rows))] if b_rows else [])
        return ck.c8(mg.merge_frequency(cells), cells)
    clean = run()
    assert clean['all_zero'] is True and clean['counts'] == zero
    cases = {
        'conflicts': run(b_rows=[(c, 0, model_t(c, 0) + 9, bytes(bad), 2)]),
        'late_conflicts': run(b_rows=[(c + 1, 0, model_t(c + 1, 2) + 5000000000 + 7, bytes(bad), 2)]),
        'implausible': run(implausible=[(44499999, 2)]),
        'multi_row_keys': run(multi=[(c, 1, 2)]),
    }
    for name, out in cases.items():
        assert out['counts'] == dict(zero, **{name: 1}), name                    # exactly this one count, nothing else
        assert out['all_zero'] is False, name                                    # whichever of the four it is, the all-zero expectation fails
        assert out['status'] == 'INFO'
    assert cases['multi_row_keys']['multi_row_keys'] == {A: [[c, 1, 2]]} and cases['multi_row_keys']['conflicts'] == []
    assert cases['implausible']['implausible'] == {A: [[44499999, 2]]} and cases['implausible']['late_conflicts'] == []


# ================================================================================================================ C9

def _merge_with_events(seed=3, n=40):
    """A merged pair with complete, partial and conflicting groups; returns (MergeResult, truth dict of held units)."""
    rng = random.Random(seed)
    c0 = 44406000
    rows_a, rows_b, held = [], [], {}
    for i in range(n):
        c = c0 + i
        kind = rng.choice(['full', 'full', 'full', 'partial', 'conflict'])
        phases = [0, 1, 2] if kind != 'partial' else rng.sample([0, 1, 2], 2)
        for p in phases:
            d = H.du_bytes(c * 3 + p)
            site_rows = rows_a if rng.random() < 0.5 else rows_b
            site_rows.append((c, p, model_t(c, p) + 5000000, d, 2))
            held[(c, p)] = d
            if kind == 'conflict' and p == 1:
                other = bytearray(d)
                other[0] ^= 0xFF
                (rows_b if site_rows is rows_a else rows_a).append((c, p, model_t(c, p) + 6000000, bytes(other), 2))
                del held[(c, p)]
    a = T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', rows_a)
    b = T.cell_arrival('edo-6140-20261204T220757Z', 'edo', rows_b)
    return mg.merge_frequency([a, b]), held


def test_C9_the_merged_transport_has_the_load_transport_shape_and_only_held_units():
    res, held = _merge_with_events()
    counters, du, present = ck.merged_transport(res)
    assert du.shape == (len(counters), 3, 716) and present.shape == (len(counters), 3) and du.dtype == np.uint8
    assert counters.tolist() == sorted({c for c, _p in held}) and counters.dtype == np.int64
    for i, c in enumerate(counters.tolist()):
        for p in range(3):
            assert present[i, p] == ((c, p) in held)
            assert du[i, p].tobytes() == (held[(c, p)] if (c, p) in held else bytes(716))     # a conflict-dropped unit is absent, zero bytes


class StubSolver:
    """The batch solver as a stub that knows the truth: it keys every complete row with key bytes derived from the counter and accepts
    every complete row; it records its input. perturb: {counter: (accepted?, key byte indices to flip)}."""

    def __init__(self, perturb=None, bad_counters=False):
        self.perturb, self.calls, self.bad_counters = perturb or {}, [], bad_counters

    def __call__(self, counters, du, present):
        self.calls.append((counters.copy(), du.copy(), present.copy()))
        n = len(counters)
        ks = np.array([list(bytes([c % 251] * 16)) for c in counters.tolist()], dtype=np.uint8).reshape(n, 16)
        acc = present.all(axis=1).copy()
        for c, (a, flips) in self.perturb.items():
            i = int(np.flatnonzero(counters == c)[0])
            acc[i] = a
            for j in flips:
                ks[i, j] ^= 0x55
        out = {'counters': counters + (1 if self.bad_counters else 0), 'ks': ks, 'accepted': acc}
        return out


def _replay_for(res, accepted_skip=(), flips=None):
    """GroupKey records of the complete_in groups of res: every group accepted with the key bytes of the stub, except the skipped ones."""
    out = []
    for c in sorted(res.groups):
        g = res.groups[c]
        if g.complete_in:
            ks = bytearray([c % 251] * 16)
            for j in (flips or {}).get(c, []):
                ks[j] ^= 0x33
            out.append(T.group_key(c, ks=bytes(ks), accepted=c not in accepted_skip))
    return out


def test_C9_identical_keys_and_accept_sets_give_zero_differences_and_pass_all_thresholds():
    res, _held = _merge_with_events()
    solver = StubSolver()
    replay = _replay_for(res)
    out = ck.c9(res, replay, solver)
    n_complete = sum(1 for g in res.groups.values() if g.complete_any)
    assert out['batch_complete'] == n_complete and out['replay_complete_in'] == len(replay) == n_complete
    assert out['batch_accepted'] == out['replay_accepted'] == out['both_accepted'] == n_complete
    assert (out['accept_set_only_batch'], out['accept_set_only_replay'], out['key_differences']) == ([], [], [])
    assert out['ks0_10_identical'] == out['ks16_identical'] == n_complete
    assert out['within'] == {'accept_set': True, 'ks0_10': True, 'float64': True} and out['status'] == 'INFO' and out['applies'] is True
    # the solver was called once, on exactly the merged transport
    assert len(solver.calls) == 1
    c_arr, du_arr, pr_arr = ck.merged_transport(res)
    assert all(np.array_equal(a, b) for a, b in zip(solver.calls[0], (c_arr, du_arr, pr_arr)))
    json.dumps(out, allow_nan=False)


def test_C9_counts_accept_set_differences_key_differences_and_applies_the_two_thresholds_in_integers():
    res, _held = _merge_with_events(seed=4, n=60)
    comp = sorted(c for c, g in res.groups.items() if g.complete_in)
    only_batch, only_replay, k_low, k_high = comp[0], comp[1], comp[2], comp[3]
    solver = StubSolver({only_replay: (False, []), k_low: (True, [3]), k_high: (True, [14, 15])})
    replay = _replay_for(res, accepted_skip={only_batch})
    out = ck.c9(res, replay, solver)
    assert out['accept_set_only_batch'] == [only_batch] and out['accept_set_only_replay'] == [only_replay]
    assert out['both_accepted'] == len(comp) - 2 and out['accept_set_differences'] == 2
    assert out['key_differences'] == [[k_low, [3]], [k_high, [14, 15]]]
    assert out['ks0_10_identical'] == out['both_accepted'] - 1 and out['ks16_identical'] == out['both_accepted'] - 2   # byte 14, 15 are role 1
    assert out['ks0_10_differences'] == 1
    n = out['batch_complete']
    assert out['within']['accept_set'] is (2 * 100 <= n * 1) and out['within']['ks0_10'] is (1 * 1000 <= out['both_accepted'] * 5)
    assert out['accept_diff'] == {'num': 2, 'den': n, 'value': 2 / n} and out['ks_diff']['num'] == 1


def test_C9_thresholds_at_the_exact_boundaries_by_building_cases_of_100_groups():
    c0 = 44406000
    rows = []
    for i in range(100):
        rows += [(c0 + i, p, model_t(c0 + i, p) + 5000000, H.du_bytes((c0 + i) * 3 + p), 2) for p in range(3)]
    res = mg.merge_frequency([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', rows)])
    comp = sorted(res.groups)
    assert len(comp) == 100
    one = ck.c9(res, _replay_for(res, accepted_skip={comp[0]}), StubSolver())
    assert one['accept_set_differences'] == 1 and one['within']['accept_set'] is True            # 1 of 100 = 1.0 percent: allowed
    two = ck.c9(res, _replay_for(res, accepted_skip={comp[0], comp[1]}), StubSolver())
    assert two['accept_set_differences'] == 2 and two['within']['accept_set'] is False           # 2.0 percent
    # ks[0..10]: 0.5 percent of 200 both-accepted is 1; here 100 both-accepted: 0 allowed beyond 0.5
    one_key = ck.c9(res, _replay_for(res, flips={comp[5]: [10]}), StubSolver())
    assert one_key['ks0_10_differences'] == 1 and one_key['within']['ks0_10'] is False           # 1 of 100 = 1.0 percent > 0.5
    role1 = ck.c9(res, _replay_for(res, flips={comp[5]: [11]}), StubSolver())
    assert role1['ks0_10_differences'] == 0 and role1['ks16_identical'] == 99 and role1['within']['ks0_10'] is True   # byte 11 is role 1


def test_C9_ks_threshold_is_0_5_percent_of_both_accepted_on_the_exact_boundary_200_groups():
    c0 = 44406000
    rows = []
    for i in range(200):
        rows += [(c0 + i, p, model_t(c0 + i, p) + 5000000, H.du_bytes((c0 + i) * 3 + p), 2) for p in range(3)]
    res = mg.merge_frequency([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', rows)])
    comp = sorted(res.groups)
    assert len(comp) == 200
    one = ck.c9(res, _replay_for(res, flips={comp[7]: [4]}), StubSolver())
    assert (one['both_accepted'], one['ks0_10_differences']) == (200, 1) and one['within']['ks0_10'] is True       # 1 of 200 = 0.5 percent
    two = ck.c9(res, _replay_for(res, flips={comp[7]: [4], comp[8]: [0]}), StubSolver())
    assert two['ks0_10_differences'] == 2 and two['within']['ks0_10'] is False                                       # 1.0 percent
    # one accept-set difference leaves 199 both-accepted groups: 1 of 199 is above 0.5 percent
    fewer = ck.c9(res, _replay_for(res, accepted_skip={comp[0]}, flips={comp[7]: [4]}), StubSolver())
    assert (fewer['both_accepted'], fewer['ks0_10_differences']) == (199, 1) and fewer['within']['ks0_10'] is False
    assert fewer['within']['accept_set'] is True                                                                     # 1 of 200 = 0.5 percent <= 1.0


def test_C9_a_group_the_batch_accepts_that_the_replay_never_keyed_counts_as_an_accept_set_difference():
    c0 = 44406000
    rows = []
    for i in range(10):
        rows += [(c0 + i, p, model_t(c0 + i, p) + 5000000, H.du_bytes((c0 + i) * 3 + p), 2) for p in range(3)]
    rows[0] = (rows[0][0], rows[0][1], model_t(c0, 2) + 5000000 + 4000000001, rows[0][3], 2)      # phase 0 of group 0 late: complete_any only
    res = mg.merge_frequency([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', rows)])
    assert res.groups[c0].complete_any and not res.groups[c0].complete_in
    out = ck.c9(res, _replay_for(res), StubSolver())
    assert out['batch_complete'] == 10 and out['replay_complete_in'] == 9
    assert out['accept_set_only_batch'] == [c0] and out['accept_set_differences'] == 1           # time admission: the batch has no cutoff


def test_C9_float64_comparison_counts_the_accepts_that_would_change():
    keys = [T.group_key(1, margin5=5.0, margin5_f64=4.9999999999),                  # float32 5.0 accepted, float64 4.99999 would reject
            T.group_key(2, margin5=30.0), T.group_key(3, accepted=False, choice=-1, alt_choice=-1, margin5=60.0, margin5_f64=60.0),
            T.group_key(4, margin5=4.999999, accepted=False, margin5_f64=5.0000001),    # float32 4.999999 rejected, float64 5.0000001 would accept
            T.group_key(5, margin5=np.inf, margin5_f64=np.inf, prov='idle', accepted=True)]
    assert ck.float64_accept_changes(keys) == 2
    assert ck.float64_accept_changes([keys[1], keys[2], keys[4]]) == 0
    assert ck.float64_accept_changes([]) == 0
    res, _held = _merge_with_events()
    out = ck.c9(res, _replay_for(res)[:3] + [keys[0]], StubSolver())
    assert out['float64_vs_float32_accept_differences'] == 1 and out['within']['float64'] is False


def test_C9_float64_margin_of_exactly_5_0_accepts_in_float64_too_the_comparison_is_at_or_above():
    """The gate accepts margin5 >= 5.0. A solver float64 minimum of exactly 5.0 (float32 5.0, accepted) would be accepted in float64 as well:
    no change. The strictly-above reading would reject it and count a change that does not exist."""
    exact = T.group_key(1, margin5=5.0, margin5_f64=5.0, accepted=True)
    assert exact.margin5_f64 == 5.0 and float(exact.margin5) == 5.0 and exact.accepted
    assert ck.float64_accept_changes([exact]) == 0
    just_above = T.group_key(2, margin5=5.0, margin5_f64=float(np.nextafter(5.0, 6.0)), accepted=True)
    just_below = T.group_key(3, margin5=5.0, margin5_f64=float(np.nextafter(5.0, 4.0)), accepted=True)     # float32 rounds it up to 5.0
    assert ck.float64_accept_changes([just_above]) == 0 and ck.float64_accept_changes([just_below]) == 1
    # a rejected group with a float64 margin of exactly 5.0 is the other side of the same boundary: the float32 value 4.999999 would be
    # rejected and the float64 5.0 accepted (cannot occur with float32 = float64 widening, but the comparison is what is tested)
    rejected = T.group_key(4, margin5=4.999999, margin5_f64=5.0, accepted=False)
    assert ck.float64_accept_changes([rejected]) == 1
    assert ck.float64_accept_changes([exact, just_above, just_below, rejected]) == 2
    res, _held = _merge_with_events()
    out = ck.c9(res, _replay_for(res)[:3] + [exact], StubSolver())
    assert out['float64_vs_float32_accept_differences'] == 0 and out['within']['float64'] is True


def test_C9_a_group_the_batch_accepts_without_all_three_phases_is_never_an_accept_the_complete_rows_decide():
    """merged_transport holds every counter with a held unit, partial groups included; the accept sets are taken over the complete rows
    only (7, 3.10), so a stub batch that 'accepts' an incomplete row changes neither the accept sets nor the counts."""
    res, _held = _merge_with_events(seed=5, n=60)
    partial = sorted(c for c, g in res.groups.items() if g.held and not g.complete_any)
    full = sorted(c for c, g in res.groups.items() if g.complete_in)
    assert len(partial) >= 3 and len(full) >= 10
    base = ck.c9(res, _replay_for(res), StubSolver())
    solver = StubSolver({partial[0]: (True, []), partial[1]: (True, [])})
    out = ck.c9(res, _replay_for(res), solver)
    assert (out['batch_accepted'], out['accept_set_only_batch'], out['accept_set_only_replay'], out['accept_set_differences']) == \
        (base['batch_accepted'], [], [], 0) and out['batch_accepted'] == len(full)
    assert out['batch_complete'] == base['batch_complete'] == len(full) and out['both_accepted'] == len(full)
    assert out['accept_diff']['num'] == 0 and out['within']['accept_set'] is True
    # the solver did mark the incomplete rows accepted (the stub keeps its own flags for them): the rule, not the stub, excludes them
    counters, _du, present = ck.merged_transport(res)
    answer = solver(counters, _du, present)
    for c in partial[:2]:
        i = int(np.flatnonzero(counters == c)[0])
        assert bool(answer['accepted'][i]) and not present[i].all()
    # a complete row that the replay accepted and the batch rejects is still a difference (the filter does not hide real ones)
    one = ck.c9(res, _replay_for(res), StubSolver({full[0]: (False, []), partial[0]: (True, [])}))
    assert one['accept_set_only_replay'] == [full[0]] and one['accept_set_only_batch'] == [] and one['accept_set_differences'] == 1


def test_C9_refuses_a_solver_that_answers_for_other_counters_and_only_runs_on_the_first_block_of_a_frequency():
    res, _ = _merge_with_events()
    with pytest.raises(ValueError):
        ck.c9(res, _replay_for(res), StubSolver(bad_counters=True))
    na = ck.c9_not_applicable()
    assert na == {'id': 'C9', 'status': 'NOT_APPLICABLE', 'applies': False, 'reason': 'not_first_block_of_frequency'}
    blocks = [{'block_id': 'b-2026-12-05T1800', 'b0_ms': clk.utc_to_ms('2026-12-05T18:00:00Z'), 'frequencies_khz': [6140, 3205]},
              {'block_id': 'b-2026-12-04T2200', 'b0_ms': clk.utc_to_ms('2026-12-04T22:00:00Z'), 'frequencies_khz': [6140]},
              {'block_id': 'b-2026-12-04T1500', 'b0_ms': clk.utc_to_ms('2026-12-04T15:00:00Z'), 'frequencies_khz': [3205]},
              {'block_id': 'b-2026-12-06T0100', 'b0_ms': clk.utc_to_ms('2026-12-06T01:00:00Z'), 'frequencies_khz': [6140, 3205]}]
    assert ck.c9_block_for_frequency(blocks, 6140) == 'b-2026-12-04T2200'
    assert ck.c9_block_for_frequency(blocks, 3205) == 'b-2026-12-04T1500'
    assert ck.c9_block_for_frequency(blocks, 9999) is None and ck.c9_block_for_frequency([], 6140) is None
    # the order is (UTC date of B0, B0): a block that starts on the later date never wins over an earlier one, whatever its position
    assert ck.c9_block_for_frequency(list(reversed(blocks)), 6140) == 'b-2026-12-04T2200'
    # a block just after midnight UTC is on the next date even though it follows the night of the 4th
    late = [{'block_id': 'x', 'b0_ms': clk.utc_to_ms('2026-12-05T00:30:00Z'), 'frequencies_khz': [6140]},
            {'block_id': 'y', 'b0_ms': clk.utc_to_ms('2026-12-04T23:30:00Z'), 'frequencies_khz': [6140]}]
    assert ck.c9_block_for_frequency(late, 6140) == 'y'


# ================================================================================================================ C10

def _lag_result(lags_ms, c0=44406000):
    rows = []
    for i, lag in enumerate(lags_ms):
        rows += _group_events(c0 + i, late_phase=0, late_ms=lag) if lag > 0 else _group_events(c0 + i)
    return mg.merge_frequency([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', [r + (2,) for r in rows])]), c0


def test_C10_completion_lag_percentiles_are_nearest_rank_over_the_complete_in_groups():
    res, c0 = _lag_result([100 * i for i in range(10)])                        # lags 0, 100, ..., 900 ms after t_ref (phase 0 at t_ref + lag)
    # t_complete = max of the phase arrivals: phase 2 sets t_ref; phase 0 at t_ref + lag; so t_complete - t_ref = lag (and 0 for lag 0)
    out = ck.c10_deterministic(res, [c0])
    lags = sorted(g.t_complete - g.t_ref for g in res.groups.values())
    assert lags == [100000000 * i for i in range(10)]
    assert (out['lag_p50_ns'], out['lag_p99_ns'], out['lag_max_ns']) == (400000000, 900000000, 900000000)    # ranks 5 and 10 of 10
    assert (out['lag_p50_ms'], out['lag_p99_ms'], out['lag_max_ms']) == (400.0, 900.0, 900.0) and out['complete_in'] == 10
    assert ck.percentile_nearest_rank([1], 50) == ck.percentile_nearest_rank([1], 99) == 1
    assert ck.percentile_nearest_rank([], 50) is None
    assert ck.percentile_nearest_rank([3, 1, 2], 50) == 2 and ck.percentile_nearest_rank(list(range(1, 101)), 99) == 99
    assert ck.percentile_nearest_rank(list(range(1, 101)), 50) == 50 and ck.percentile_nearest_rank(list(range(1, 102)), 99) == 100
    assert ck.percentile_nearest_rank([1, 2, 3, 4], 50) == 2                      # the lower median of an even count
    assert out['wall'] == 'runtime.json' and not any('wall_s' in k or 'latency' in k for k in out)


def test_C10_S1_groups_in_the_last_half_second_and_second_of_their_cutoff_window_are_counted_strictly():
    lags = (4000, 3700, 3500, 3100, 3000, 2000)                                # cutoff - t_complete = 0, 0.3, 0.5, 0.9, 1.0, 2.0 s
    res, c0 = _lag_result(list(lags))
    s1 = [c0 + i for i in range(len(lags))]
    out = ck.c10_deterministic(res, s1)
    assert (out['s1_last_0p5s'], out['s1_last_1p0s']) == (2, 4)               # strictly inside: 0 and 0.3 s; then 0.5 and 0.9 s too
    out = ck.c10_deterministic(res, s1[1:4])                                  # only S1 groups count: S2 groups are not in the list
    assert (out['s1_last_0p5s'], out['s1_last_1p0s']) == (1, 3)
    assert ck.c10_deterministic(res, [])['s1_last_1p0s'] == 0
    with pytest.raises(ValueError):
        ck.c10_deterministic(res, [c0 + 500])


def test_C10_the_wall_clock_part_is_computed_for_runtime_json_with_the_stated_thresholds():
    lat = [0.1] * 98 + [0.5, 0.2]                                              # nearest rank of 100 values: p99 is the 99th, 0.2; max 0.5
    w = ck.c10_wall(lat, 5400.0)
    assert w['solver_p50_s'] == 0.1 and w['solver_p99_s'] == 0.2 and w['solver_max_s'] == 0.5 and w['n_groups'] == 100
    assert w['solver_p99_ok'] is True and w['total_ok'] is True
    assert ck.c10_wall([0.1] * 98 + [0.5, 0.6], 5400.0)['solver_p99_ok'] is True            # p99 = 0.5 exactly: allowed (<= 0.5 s)
    assert ck.c10_wall([0.1] * 98 + [0.5000001, 0.6], 5400.0)['solver_p99_ok'] is False
    assert ck.c10_wall([0.1], 5400.000001)['total_ok'] is False and ck.c10_wall([0.1], 5400.0)['total_ok'] is True
    empty = ck.c10_wall([], 10.0)
    assert empty['solver_p99_s'] is None and empty['solver_p99_ok'] is None
    json.dumps(w, allow_nan=False)


# ================================================================================================================ C11

def _tally(wrx, wpart):
    t = wd.WordTally()
    t.Wrx = np.array(wrx, dtype=np.int64)
    t.Wkeyed = np.array(wrx, dtype=np.int64)
    t.Wpart = np.array(wpart, dtype=np.int64)
    return t


def _row(wrx, wpart):
    t = _tally(wrx, wpart)
    return {'words': t.as_lists(), 'N1_hat': wd.n1_hat([t], 250)}


def test_C11_bias_is_recomputed_from_the_word_vectors_with_fractions_and_the_limit_is_inclusive():
    wrx, wpart = [8000, 1000, 600, 0], [7000, 1400, 400, 0]
    res = ck.c11({'total': _row(wrx, wpart)})
    entries = res['rows']['total']
    # by hand: shares 8000/9600, 1000/9600, 600/9600 against 7000/8800, 1400/8800, 400/8800
    by_hand = [Fraction(5, 132), Fraction(-29, 528), Fraction(3, 176), Fraction(0)]
    a, b = sum(wrx), sum(wpart)
    assert (a, b) == (9600, 8800)
    for k, e in enumerate(entries):
        want = Fraction(wrx[k], a) - Fraction(wpart[k], b)
        assert want == by_hand[k]
        assert e['bias'] == float(want) and e['Wrx'] == wrx[k]
        assert e['tested'] is (wrx[k] >= 500)
    assert [e['status'] for e in entries] == ['PASS', 'FAIL', 'PASS', 'FEW_WORDS']        # HQ: -0.0549 fails; ACELP +0.0379, TCX20 +0.0170 pass
    assert [e['class'] for e in entries] == ['ACELP', 'HQ', 'TCX20', 'other'] and [e['reliable'] for e in entries] == [True, False, True, False]
    assert res['status'] == 'FAIL' and res['failing'] == ['total:HQ'] and res['few_words'] == ['total:other']
    # exactly 0.05 passes (abs(b_k) <= 0.05, decided on exact fractions: 0.55 - 0.5 is 0.05000000000000004 as floats), 0.0501 fails
    ok = ck.c11({'r': _row([5500, 4500, 0, 0], [5000, 5000, 0, 0])})
    assert [e['status'] for e in ok['rows']['r'][:2]] == ['PASS', 'PASS'] and ok['status'] == 'PASS'
    assert ok['rows']['r'][0]['bias'] == 0.05 and ok['rows']['r'][1]['bias'] == -0.05
    assert 0.55 - 0.5 > 0.05                                                              # the float trap the exact comparison avoids
    near = ck.c11({'r': _row([5500, 4500, 0, 0], [4999, 5001, 0, 0])})
    assert [e['status'] for e in near['rows']['r'][:2]] == ['FAIL', 'FAIL'] and near['status'] == 'FAIL' and near['failing'] == ['r:ACELP', 'r:HQ']


def test_C11_few_words_classes_are_flagged_not_failed_and_no_tested_class_means_not_applicable():
    res = ck.c11({'r': _row([499, 400, 300, 0], [100, 100, 100, 0])})
    assert res['status'] == 'NOT_APPLICABLE' and res['failing'] == [] and len(res['few_words']) == 4
    assert all(e['status'] == 'FEW_WORDS' and e['reason'] == 'few_words' and e['reliable'] is False for e in res['rows']['r'])
    res = ck.c11({'r': _row([500, 400, 300, 0], [500, 400, 300, 0])})                # 500 words: tested
    assert res['rows']['r'][0]['tested'] is True and res['rows']['r'][0]['status'] == 'PASS' and res['status'] == 'PASS'
    # no held word in an S5 group: the bias cannot be computed for a class with enough words
    res = ck.c11({'r': _row([800, 0, 0, 0], [0, 0, 0, 0])})
    assert res['rows']['r'][0]['status'] == 'UNTESTABLE' and res['status'] == 'PASS' and res['rows']['r'][0]['reliable'] is False


def test_C11_a_row_whose_N1_hat_disagrees_with_the_word_vectors_is_refused():
    row = _row([8000, 1000, 600, 0], [7000, 1400, 400, 0])
    row['N1_hat'][0] = dict(row['N1_hat'][0], bias=0.0)
    with pytest.raises(ValueError):
        ck.c11({'r': row})
    row = _row([8000, 1000, 600, 0], [7000, 1400, 400, 0])
    row['N1_hat'][0] = dict(row['N1_hat'][0], reason='bias')                               # ACELP passes: no reason may be printed
    with pytest.raises(ValueError):
        ck.c11({'r': row})
    row = _row([8000, 1000, 600, 0], [7000, 1400, 400, 0])
    row['N1_hat'][1] = dict(row['N1_hat'][1], reliable=True)                               # HQ fails the bias test: it cannot be reliable
    with pytest.raises(ValueError):
        ck.c11({'r': row})
    row = _row([8000, 1000, 600, 0], [7000, 1400, 400, 0])
    ck.c11({'r': row})                                                                     # the untampered row is accepted


def test_C11_runs_on_every_row_of_a_coverage_report_and_names_the_failing_rows():
    d = T.random_block(31, clk.utc_to_ms('2026-12-04T22:00:00Z'), clk.utc_to_ms('2026-12-04T23:00:00Z'))
    rep = cv.coverage_report(d['windows'], d['accounts'], d['label_rows'], frequency_khz=6140, valid=True, reasons=[], span={},
                             spec_sha256='0' * 64)
    rows = {'total': rep['total']}
    rows.update({'label:' + k: v for k, v in rep['label_classes'].items()})
    res = ck.c11(rows)
    assert list(res['rows']) == list(rows) and res['status'] in ('PASS', 'FAIL', 'NOT_APPLICABLE')
    for name, entries in res['rows'].items():
        t = rows[name]['words']
        for k, e in enumerate(entries):
            assert e['Wrx'] == t['Wrx'][k] and e['tested'] is (t['Wrx'][k] >= 500)
            wrx, wpart = t['Wrx'], t['Wpart']
            want = None if not sum(wrx) or not sum(wpart) else Fraction(wrx[k], sum(wrx)) - Fraction(wpart[k], sum(wpart))
            assert e['bias'] == (None if want is None else float(want))
            assert (e['status'] == 'FAIL') is (e['tested'] and want is not None and abs(want) > Fraction(1, 20))
    assert all(f.rsplit(':', 1)[0] in rows and f.rsplit(':', 1)[1] in ('ACELP', 'HQ', 'TCX20', 'other') for f in res['failing'])
    json.dumps(res, allow_nan=False)


# ================================================================================================================ C12

def test_C12_counts_labels_programmes_recorded_minutes_and_the_plan_section_3_requirements():
    pattern = ['speech', 'music-TCX-heavy', 'music-TCX-heavy', 'speech', 'music-HQ-heavy', 'music-HQ-heavy', 'music-HQ-heavy', 'speech',
               'music-mixed', 'music-mixed', 'too-few-words', 'music-TCX-heavy']
    b0 = clk.utc_to_ms('2026-12-04T22:00:00Z')
    d = T.random_block(12, b0, b0 + 12 * 300000, label_of=lambda i, w: pattern[i])
    cov = cv.coverage_report(d['windows'], d['accounts'], d['label_rows'], frequency_khz=6140, valid=True, reasons=[], span={},
                             spec_sha256='0' * 64)
    out = ck.c12(cov, d['label_rows'], d['windows'], d['block'])
    assert out['status'] == 'INFO' and out['edge_windows'] == 0
    assert out['windows_by_label'] == {'speech': 3, 'music-TCX-heavy': 3, 'music-HQ-heavy': 3, 'music-mixed': 2, 'too-few-words': 1}
    # programmes: a maximal run of >= 2 consecutive windows with the same music label: TCX (2), HQ (3), mixed (2); the lone TCX window is none
    assert out['programmes_by_label'] == {'music-HQ-heavy': 1, 'music-TCX-heavy': 1, 'music-mixed': 1}
    assert out['programme_minutes_by_label'] == {'music-HQ-heavy': 15, 'music-TCX-heavy': 10, 'music-mixed': 10}
    plan = out['plan_section_3']
    assert plan['programmes'] == 3 and plan['meets_min_programmes'] is True and plan['has_tcx_heavy'] and plan['has_hq_heavy']
    assert (plan['tcx_heavy_programmes'], plan['hq_heavy_programmes']) == (1, 1)
    assert plan['sessions_and_nights'] == 'aggregate_blocks only'
    hq = sum(r['hq'] for r in d['label_rows'])
    tcx = sum(r['tcx20'] for r in d['label_rows'])
    assert plan['hq_share_frequency'] == {'num': hq, 'den': hq + tcx, 'value': hq / (hq + tcx)}
    assert [p['label'] for p in plan['hq_share_per_programme']] == ['music-TCX-heavy', 'music-HQ-heavy', 'music-mixed']
    assert plan['hq_share_per_programme'][1]['hq_share_of_transform'] == round(15000 / 16500, 3)      # 3 windows of 5000 HQ + 500 TCX20
    covered = sum(1 for t in d['truth'] if t['cls'].covered)
    assert out['recorded'] == {'covered_groups': covered, 'airtime_groups': 3000, 'minutes': covered * 1.2 / 60}
    for lab in T.LABELS:
        row = cov['label_classes'][lab]
        assert out['label_classes'][lab]['windows'] == out['windows_by_label'][lab] == row['windows']
        assert out['label_classes'][lab]['N1'] == {k: row['N1'][k] for k in ('num', 'den', 'value')}
    assert out['label_classes']['too-few-words']['N1']['den'] == 250 and 'music_qualified' not in out['label_classes']['speech']
    assert set(out['label_classes']['music-TCX-heavy']['music_qualified']) == {'n', 'm'} and out['music']['music_qualified'] == cov['music']['music_qualified']
    json.dumps(out, allow_nan=False)


def test_C12_fewer_than_three_programmes_or_a_missing_family_is_reported_not_failed_and_edge_windows_are_not_counted():
    b0 = clk.utc_to_ms('2026-12-04T22:00:00Z')
    d = T.random_block(13, b0 + 150000, b0 + 5 * 300000 + 100000, label_of=lambda i, w: 'music-TCX-heavy')
    assert [w.edge for w in d['windows']] == [True, False, False, False, False, True]
    cov = cv.coverage_report(d['windows'], d['accounts'], d['label_rows'], frequency_khz=6140, valid=True, reasons=[], span={},
                             spec_sha256='0' * 64)
    out = ck.c12(cov, d['label_rows'], d['windows'], d['block'])
    assert out['edge_windows'] == 2 and out['windows_by_label']['music-TCX-heavy'] == 4 and sum(out['windows_by_label'].values()) == 4
    plan = out['plan_section_3']
    assert plan['programmes'] == 1 and plan['meets_min_programmes'] is False and plan['has_tcx_heavy'] is True and plan['has_hq_heavy'] is False
    assert out['recorded']['airtime_groups'] == 4 * 250 and out['status'] == 'INFO'                   # edge windows are not in the recorded minutes
    nothing = T.random_block(14, b0, b0 + 3 * 300000, label_of=lambda i, w: 'speech')
    cov = cv.coverage_report(nothing['windows'], nothing['accounts'], nothing['label_rows'], frequency_khz=6140, valid=True, reasons=[],
                             span={}, spec_sha256='0' * 64)
    out = ck.c12(cov, nothing['label_rows'], nothing['windows'], nothing['block'])
    assert out['plan_section_3']['programmes'] == 0 and out['plan_section_3']['hq_share_frequency']['value'] == 500 * 3 / (500 * 3 + 200 * 3) \
        and out['programmes_by_label'] == {}


# ================================================================================================================ C13 and T14 (synthetic)

def _two_site_events(n=30, seed=1, kd_a=3690938743, kd_b=3718185576, noise_ms=20):
    rng = random.Random(seed)
    c0 = 44406000
    rows_a, rows_b = [], []
    for i in range(n):
        c = c0 + i
        for p in range(3):
            if rng.random() < 0.8:
                rows_a.append((c, p, model_t(c, p, kd_a) + rng.randint(-noise_ms, noise_ms) * 1000000, 1000 * c + p, 2))
            if rng.random() < 0.8:
                rows_b.append((c, p, model_t(c, p, kd_b) + rng.randint(-noise_ms, noise_ms) * 1000000, 1000 * c + p, 2))
    return (T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', rows_a, kd_ns=kd_a),
            T.cell_arrival('edo-6140-20261204T220757Z', 'edo', rows_b, kd_ns=kd_b))


def test_T14_the_whatif_sources_replace_every_arrival_by_the_counter_clock_model_tier_A3():
    a, b = _two_site_events()
    snapshot = (a.t_a.copy(), a.tier.copy())
    own = ck.a3_whatif_sources([a, b], 'own')
    prior = ck.a3_whatif_sources([a, b], 'prior')
    for src, orig, kd in ((own[0], a, a.kd_ns), (own[1], b, b.kd_ns)):
        want = [model_t(int(c), int(p), kd) for c, p in zip(orig.counters.tolist(), orig.phases.tolist())]
        assert src.t_a.tolist() == want and set(src.tier.tolist()) == {3} and src.tier.dtype == np.uint8
        assert src.stem == orig.stem and np.array_equal(src.du, orig.du) and np.array_equal(src.counters, orig.counters)
    for src, orig in ((prior[0], a), (prior[1], b)):
        want = [model_t(int(c), int(p), 3720000000) for c, p in zip(orig.counters.tolist(), orig.phases.tolist())]
        assert src.t_a.tolist() == want and set(src.tier.tolist()) == {3}
    assert np.array_equal(a.t_a, snapshot[0]) and np.array_equal(a.tier, snapshot[1])        # the inputs are untouched
    with pytest.raises(ValueError):
        ck.a3_whatif_sources([a], 'median')
    # arrival differences within 0.1 s: the E-based arrival is within the noise of the model value, whichever Kd
    for src, orig in zip(own, (a, b)):
        assert np.abs(src.t_a - orig.t_a).max() <= 20000000
    for src, orig in zip(prior, (a, b)):
        assert np.abs(src.t_a - orig.t_a).max() <= 100000000


def test_T14_flat_arrival_model_gives_no_flips_the_same_groups_the_same_context_and_shifts_below_0_1_s():
    a, b = _two_site_events()
    out = ck.c13([a, b])
    assert out['a3_flips'] == out['own_kd']['flips'] == out['prior_kd']['flips'] == 0
    assert out['own_kd']['flips_complete_in'] == out['own_kd']['flips_complete_any'] == 0
    assert out['own_kd']['prev_context_equal'] is True and out['prior_kd']['prev_context_equal'] is True
    assert 0 < out['own_kd']['max_t_complete_shift_ns'] <= 40000000 and out['prior_kd']['max_t_complete_shift_ns'] < 100000000
    assert out['status'] == 'INFO' and out['units'] == len(a.t_a) + len(b.t_a)
    base = mg.merge_frequency([a, b])
    # complete_in groups equal in the three runs, group by group (an independent comparison of the merge results)
    for src in (ck.a3_whatif_sources([a, b], 'own'), ck.a3_whatif_sources([a, b], 'prior')):
        alt = mg.merge_frequency(src)
        assert {c: (g.complete_in, g.complete_any) for c, g in alt.groups.items()} == {c: (g.complete_in, g.complete_any) for c, g in base.groups.items()}
    assert out['own_kd']['max_t_complete_shift_ns'] == max(
        abs(mg.merge_frequency(ck.a3_whatif_sources([a, b], 'own')).groups[c].t_complete - g.t_complete)
        for c, g in base.groups.items() if g.complete_in)


def test_C13_counts_groups_whose_membership_flips_and_the_A3_share_of_the_units():
    c = 44406000
    kd_a, kd_b = 3700000000, 8600000000
    # group c: site A holds phases 1 and 2 at model + 10 ms (A2), site B holds phase 0 (A1) at t_ref + 4 s - 1 ns: in time by 1 ns with
    # the E-based arrivals. In the what-if every arrival is its model value with the cell's own Kd: t_ref falls by 10 ms, and phase 0 of
    # B lands at model(c, 2, Kd_A) + 4.1 s (the Kd of B is 4.9 s above the Kd of A and the phases are 0.8 s apart), after the cutoff.
    t2 = model_t(c, 2, kd_a) + 10000000
    t0_e = t2 + 4000000000 - 1
    t0_model = model_t(c, 0, kd_b)
    assert t0_model == model_t(c, 2, kd_a) + 4100000000
    c2 = c + 10                                                            # an ordinary group held by A alone: it cannot flip
    a = T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', [(c, 1, model_t(c, 1, kd_a) + 10000000, 1, 2), (c, 2, t2, 2, 2)]
                       + [(c2, p, model_t(c2, p, kd_a) + 3000000, 100 + p, 2) for p in range(3)], kd_ns=kd_a)
    b = T.cell_arrival('edo-6140-20261204T220757Z', 'edo', [(c, 0, t0_e, 3, 1)], kd_ns=kd_b)
    base = mg.merge_frequency([a, b])
    assert base.groups[c].complete_in is True and base.groups[c].complete_any is True
    own = mg.merge_frequency(ck.a3_whatif_sources([a, b], 'own'))
    assert own.groups[c].complete_in is False and own.groups[c].complete_any is True            # late in the what-if run
    assert own.groups[c2].complete_in is True
    out = ck.c13([a, b])
    assert out['own_kd']['flips'] == 1 and out['own_kd']['counters'] == [c] and out['own_kd']['flips_complete_in'] == 1
    assert out['own_kd']['flips_complete_any'] == 0 and out['a3_flips'] == 1
    assert out['own_kd']['prev_context_equal'] is True and out['own_kd']['held_bytes_equal'] is True    # c2 is the only common group
    assert out['own_kd']['solver_inputs_identical'] is False and out['prior_kd']['solver_inputs_identical'] is True   # a flip needs the solver
    # with the prior Kd both sites sit on 3.72 s: phase 0 of B is 0.8 s before phase 2 of A, in time, no flip
    assert out['prior_kd']['flips'] == 0 and out['prior_kd']['counters'] == []
    assert out['tier_counts'] == {'A1': 1, 'A2': 5, 'A3': 0} and out['units'] == 6
    assert out['a3_share'] == {'num': 0, 'den': 6, 'value': 0.0}


def test_C13_the_A3_share_is_the_count_of_tier_3_units_over_all_units_of_the_frequency():
    rows_a = [(44406000 + i, 0, model_t(44406000 + i, 0, KD), i, 3 if i % 4 == 0 else 2) for i in range(40)]
    rows_b = [(44406000 + i, 1, model_t(44406000 + i, 1, KD), i, 3 if i % 5 == 0 else 1) for i in range(30)]
    out = ck.c13([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', rows_a), T.cell_arrival('edo-6140-20261204T220757Z', 'edo', rows_b)])
    n3 = sum(1 for i in range(40) if i % 4 == 0) + sum(1 for i in range(30) if i % 5 == 0)
    assert out['tier_counts'] == {'A1': 30 - 6, 'A2': 40 - 10, 'A3': n3} and out['units'] == 70
    assert out['a3_share'] == {'num': n3, 'den': 70, 'value': n3 / 70}


def test_C13_a_context_only_difference_is_reported_prev_context_not_equal_and_solver_inputs_not_identical():
    """Two consecutive groups c - 1 and c held by one site with E-based arrivals: group c - 1 completes 1.1 s after its model time, so in
    the base run t_complete(c) - t_complete(c - 1) = 0.1 s < S1_MS (no R_complete hint for c); in the what-if run every arrival is its model
    value, the gap is 1.2 s and the hint exists. The held bytes and the complete_in membership are the same in both runs, so the context
    flag of group c is the ONLY difference of the solver input: the claim 'identical solver inputs' must be false for it."""
    c = 44406010
    slow_ms = 1100

    def grp(cc, shift_ns=0):
        return [(cc, p, model_t(cc, p, KD) + 1000000 + (shift_ns if p == 2 else 0), 10 * cc + p, 2) for p in range(3)]
    src = T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', grp(c - 1, slow_ms * 1000000) + grp(c), kd_ns=KD)
    base = mg.merge_frequency([src])
    assert base.groups[c - 1].complete_in and base.groups[c].complete_in
    assert base.groups[c].t_complete - base.groups[c - 1].t_complete == 1200000000 - slow_ms * 1000000 == 100000000 < 150000000
    assert ck.prev_context_used(base)[c] is False
    out = ck.c13([src])
    for name in ('own_kd', 'prior_kd'):
        r = out[name]
        # membership and bytes are the same, the context differs for group c alone
        assert (r['flips'], r['flips_complete_in'], r['flips_complete_any'], r['counters']) == (0, 0, 0, []), name
        assert r['held_bytes_equal'] is True, name
        assert r['solver_input_differences'] == {'bytes': [], 'context': [c]}, name
        assert r['prev_context_equal'] is False, name
        assert r['solver_inputs_identical'] is False, name
    assert out['a3_flips'] == 0 and out['own_kd']['max_t_complete_shift_ns'] >= slow_ms * 1000000 - 2000000
    # control: with no shift the context is the same in both runs and the inputs are identical
    calm = ck.c13([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', grp(c - 1) + grp(c), kd_ns=KD)])
    for name in ('own_kd', 'prior_kd'):
        assert calm[name]['prev_context_equal'] is True and calm[name]['solver_inputs_identical'] is True, name
        assert calm[name]['solver_input_differences'] == {'bytes': [], 'context': []}
    json.dumps(out, allow_nan=False)


def test_T14_prev_context_availability_follows_rule_R_complete_from_the_merge_alone():
    c = 44406010
    s1 = 150000000

    def grp(cc, extra_ms):
        return [(cc, p, model_t(cc, p, KD) + 1000000 + (extra_ms * 1000000 if p == 2 else 0), 10 * cc + p, 2) for p in range(3)]
    # group c-1 completes at t(c-1, 2) + x; group c at its own phase-2 arrival: ready iff t_complete(c-1) + 150 ms <= t_complete(c)
    rows = grp(c - 1, 0) + grp(c, 0)
    src = T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', rows)
    res = mg.merge_frequency([src])
    gap = res.groups[c].t_complete - res.groups[c - 1].t_complete                  # 1.2 s: ready
    assert gap == 1200000000 and ck.prev_context_used(res)[c] is True and ck.prev_context_used(res)[c - 1] is False   # c-2 absent
    # boundary: exactly S1_MS later is ready, one ns less is not
    for d_ns, want in ((s1, True), (s1 - 1, False)):
        rows2 = [r for r in grp(c - 1, 0)]
        late_prev = [(c - 1, p, t + (gap - d_ns) if p == 2 else t, s, tier) for (_c, p, t, s, tier) in rows2]
        r2 = mg.merge_frequency([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', late_prev + grp(c, 0))])
        assert ck.prev_context_used(r2)[c] is want and r2.groups[c].t_complete - r2.groups[c - 1].t_complete == d_ns
    # c-1 late (complete_any only), partial or absent: no hint
    partial = [r for r in grp(c - 1, 0) if r[1] != 0]
    assert ck.prev_context_used(mg.merge_frequency([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', partial + grp(c, 0))]))[c] is False
    late_rows = [(c - 1, p, t + (5000000000 if p == 0 else 0), s, tier) for (_c, p, t, s, tier) in grp(c - 1, 0)]
    r3 = mg.merge_frequency([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', late_rows + grp(c, 0))])
    assert r3.groups[c - 1].complete_any and not r3.groups[c - 1].complete_in and ck.prev_context_used(r3)[c] is False


def test_T14_solver_input_differences_lists_changed_held_bytes_and_changed_context_flags_of_common_groups_only():
    c = 44406010
    A, B = 'jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z'

    def t(cc, p):
        return model_t(cc, p, KD)
    late = t(c, 2) + 4500000000                                                  # 0.5 s after the cutoff of group c
    # run 1: the copy of phase 0 from A (bytes of seed 10) is in time, the one from B (seed 99) is late; run 2: the other way round
    run1 = [T.cell_arrival(A, 'jl1edu', [(c, 0, t(c, 0), 10, 2), (c, 1, t(c, 1), 11, 2), (c, 2, t(c, 2), 12, 2)]),
            T.cell_arrival(B, 'edo', [(c, 0, late, 99, 2)])]
    run2 = [T.cell_arrival(A, 'jl1edu', [(c, 0, late, 10, 2), (c, 1, t(c, 1), 11, 2), (c, 2, t(c, 2), 12, 2)]),
            T.cell_arrival(B, 'edo', [(c, 0, t(c, 0), 99, 2)])]
    r1, r2 = mg.merge_frequency(run1), mg.merge_frequency(run2)
    assert r1.groups[c].complete_in and r2.groups[c].complete_in and ck.membership_flips(r1, r2) == ([], [], [])
    assert r1.groups[c].du_in[0] == H.du_bytes(10) and r2.groups[c].du_in[0] == H.du_bytes(99) and H.du_bytes(10) != H.du_bytes(99)
    assert ck.solver_input_differences(r1, r2) == {'bytes': [c], 'context': []}
    assert ck.solver_input_differences(r1, r1) == {'bytes': [], 'context': []}

    def grp(cc, shift_ns=0):
        return [(cc, p, t(cc, p) + 1000000 + (shift_ns if p == 2 else 0), 10 * cc + p, 2) for p in range(3)]
    base = mg.merge_frequency([T.cell_arrival(A, 'jl1edu', grp(c - 1) + grp(c))])
    assert ck.prev_context_used(base)[c] is True
    # c-1 completes 1.1 s later: t_complete(c) - t_complete(c-1) = 0.1 s < S1: the hint is gone, the bytes are the same
    slow = mg.merge_frequency([T.cell_arrival(A, 'jl1edu', grp(c - 1, 1100000000) + grp(c))])
    assert ck.solver_input_differences(base, slow) == {'bytes': [], 'context': [c]}
    # c-1 incomplete in the second run: c-1 itself is a membership flip (not listed here) and c loses its hint
    partial = mg.merge_frequency([T.cell_arrival(A, 'jl1edu', grp(c - 1)[:2] + grp(c))])
    assert ck.membership_flips(base, partial)[0] == [c - 1] and ck.solver_input_differences(base, partial) == {'bytes': [], 'context': [c]}


def test_T14_membership_flips_and_shift_helpers_on_two_runs():
    a, b = _two_site_events(n=10)
    base = mg.merge_frequency([a, b])
    assert ck.membership_flips(base, base) == ([], [], []) and ck.max_t_complete_shift_ns(base, base) == 0
    cut = mg.merge_frequency([a])                                               # one site only: groups change membership
    flips, f_in, f_any = ck.membership_flips(base, cut)
    assert flips == sorted(set(f_in) | set(f_any)) and len(flips) > 0
    expect = [c for c in sorted(base.groups) if (base.groups[c].complete_in, base.groups[c].complete_any) !=
              ((cut.groups[c].complete_in, cut.groups[c].complete_any) if c in cut.groups else (False, False))]
    assert flips == expect
    empty = mg.merge_frequency([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', [(1, 0, 5, 1, 2)])])
    assert ck.max_t_complete_shift_ns(base, empty) is None


def test_T14_a_group_complete_any_in_one_run_only_is_a_flip_even_when_complete_in_agrees():
    c = 44406010
    t = lambda p: model_t(c, p, KD)
    late = t(2) + 4500000000
    full = mg.merge_frequency([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', [(c, 0, late, 1, 2), (c, 1, t(1), 2, 2), (c, 2, t(2), 3, 2)])])
    gone = mg.merge_frequency([T.cell_arrival('jl1edu-6140-20261204T220059Z', 'jl1edu', [(c, 1, t(1), 2, 2), (c, 2, t(2), 3, 2)])])
    assert full.groups[c].complete_any and not full.groups[c].complete_in and not gone.groups[c].complete_any
    assert ck.membership_flips(full, gone) == ([c], [], [c]) and ck.membership_flips(gone, full) == ([c], [], [c])
    # the what-if of the same units cannot flip complete_any (the held units do not depend on the arrival times): only complete_in can
    a, b = _two_site_events(n=12)
    out = ck.c13([a, b])
    assert out['own_kd']['flips_complete_any'] == 0 and out['prior_kd']['flips_complete_any'] == 0


def test_T14_the_whatif_default_is_the_cell_own_kd():
    a, b = _two_site_events(n=6)
    default = ck.a3_whatif_sources([a, b])
    own = ck.a3_whatif_sources([a, b], 'own')
    assert all(np.array_equal(x.t_a, y.t_a) for x, y in zip(default, own))
    prior = ck.a3_whatif_sources([a, b], 'prior')
    assert not np.array_equal(default[0].t_a, prior[0].t_a)             # the Kd of the fixture cells differs from 3.72 s
