"""Step 4b on development data (gate tests T10, T14 and T22 on the Dec-4 dry run and the Dec-5 scout cells, ANALYSIS-SPEC 5 and 7).

Pair: jl1edu 22:00:59 + edo 22:07:57, 6140 kHz, receipt-linear map, own Kd, literal cutoff, keys of fixture dryrun_keys.csv, rule LA
(the dry run of 4.8). The expected values are the committed fixtures (dryrun_drift_reference.json, drift_flag_check.json, c1_spread.json,
a3_sensitivity.json, sensitivity_D_lambda.csv, merged_pair_comparison_3_10.json, clock_scout.csv, timing_E.csv) and numbers the spec
text quotes; independent oracles (Fractions, scipy, a sorting loop) are written here. Needs the Dec-4 wavs, receipts and cold-pass
transports, strace and the Dream binary (skips with the reason when an input is missing); set M1_STEP1_CACHE to keep the strace logs.

Not reproduced here, and said so: the random jitter injection of c1_spread.json (its seed is not recorded), the real frozen batch solver
of check C9 (a stub that applies the key differences of merged_pair_comparison_3_10.json stands in; the driver wires solve_and_audit)."""
import csv
import dataclasses
import json
import os
from fractions import Fraction

import numpy as np
import pytest
from scipy.stats import beta

import step4b_support as T
from conftest import DEV_CELLS, FIXTURES, RECEIPT_DIR, REPO, RX_DIR, SCOUT_DIR, WAV_DIR
from m1lib import arrival as ar
from m1lib import checks as ck
from m1lib import cells as cl
from m1lib import clock as clk
from m1lib import contract
from m1lib import coverage as cv
from m1lib import drift as dr
from m1lib import keys as keymod
from m1lib import merge as mg
from m1lib import taxonomy as tx

pytestmark = pytest.mark.devdata

JL, EDO = 'jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z'
B0 = clk.utc_to_ms('2026-12-04T22:00:00Z')
KD_PRIOR = 3720000000


def fx(name):
    return json.loads((FIXTURES / name).read_text())


def read_csv(name):
    with open(FIXTURES / name, newline='') as fh:
        return list(csv.DictReader(fh))


def make_facts(keyrows):
    facts = {}
    for r in keyrows:
        facts[int(r['counter'])] = tx.make_facts(
            int(r['counter']), r['accepted'] == '1', int(r['choice']), int(r['alt_choice']), int(r['rescue']),
            contract.parse_margin_text(r['margin5']), contract.parse_margin_text(r['margin8']), r['prov'], r['prev_used'] == '1')
    return facts


def classify(res, facts, cells):
    windows = clk.block_windows(B0, B0 + 6 * 300000)
    return windows, tx.classify_block(windows, res.groups, facts, {}, cells)


@pytest.fixture(scope='module')
def dry(dev_pair, dev_cells):
    pair, res = dev_pair
    arrivals, preps = dev_cells
    cells = [clk.CoverageCell(c, preps[c].cell.clock.spans(), arrivals[c].kd_ns) for c in (JL, EDO)]
    keyrows = read_csv('dryrun_keys.csv')
    facts = make_facts(keyrows)
    windows, blk = classify(res, facts, cells)
    accs = cv.window_accounts(blk)
    units = {(c, p): np.frombuffer(du, dtype=np.uint8) for c, g in res.groups.items() for p, du in g.du_any.items()}
    label_rows, outside = clk.label_rows(units, windows)
    rep = cv.coverage_report(windows, accs, label_rows, frequency_khz=6140, valid=True, reasons=[],
                             span={'b0_ms': B0, 'b1_ms': B0 + 6 * 300000}, spec_sha256='0' * 64)
    wdr = dr.window_drifts(blk, facts, accs, label_rows)
    return dict(pair=pair, res=res, windows=windows, facts=facts, keyrows=keyrows, blk=blk, accs=accs, label_rows=label_rows, rep=rep,
                cells=cells, wdr=wdr, drift=dr.drift_report(wdr, valid=True, reasons=[]), arrivals=arrivals, preps=preps)


def restrict(src, lo, hi):
    m = (src.counters >= lo) & (src.counters <= hi)
    return dataclasses.replace(src, counters=src.counters[m], phases=src.phases[m], du=src.du[m], t_a=src.t_a[m], tier=src.tier[m])


# ================================================================================================================ T10, 5: drift

def test_T10_dev_the_drift_rows_of_the_dry_run_equal_the_fixture_block_windows_and_labels(dry):
    ref = fx('dryrun_drift_reference.json')
    rep = dry['drift']
    assert rep['bins'] == ref['bin_edges'] and rep['ref']['REF_HIST5'] == ref['block']['hist5'] == list(dr.REF_HIST5)
    for key, want in ref['block'].items():
        assert rep['block'][key] == want, key
    by_start = {w['start_utc']: w for w in rep['windows']}
    assert sorted(by_start) == sorted(ref['windows']) and len(by_start) == 6
    for start, want in ref['windows'].items():
        for key, value in want.items():
            assert by_start[start][key] == value, (start, key)
    got = rep['label_classes']['speech']
    for key, value in ref['labels']['speech'].items():
        assert got[key] == value, key
    assert all(rep['label_classes'][lab]['n'] == 0 and rep['label_classes'][lab]['insufficient'] is True
               for lab in ('music-TCX-heavy', 'music-HQ-heavy', 'music-mixed', 'too-few-words'))


def test_T10_dev_the_rows_are_sums_of_the_windows_the_hist_is_the_naive_bin_of_the_facts_and_nothing_is_flagged(dry):
    rep = dry['drift']
    assert rep['block']['n'] == sum(w['n'] for w in rep['windows']) == 552 and rep['block']['accepted'] == 506
    for key in ('hist5', 'hist8', 'choice_hist'):
        assert rep['block'][key] == [sum(col) for col in zip(*[w[key] for w in rep['windows']])], key
    # independent: bin every key row of the fixture with the naive edge loop and compare with the block histogram
    margins5 = [T.f32(contract.parse_margin_text(r['margin5'])) for r in dry['keyrows']]
    margins8 = [T.f32(contract.parse_margin_text(r['margin8'])) for r in dry['keyrows']]
    assert [sum(1 for m in margins5 if T.naive_bin(m) == b) for b in range(14)] == rep['block']['hist5']
    assert [sum(1 for m in margins8 if T.naive_bin(m) == b) for b in range(14)] == rep['block']['hist8']
    assert rep['block']['share20'] == sum(1 for m in margins8 if m >= 20) == 133
    assert rep['block']['accepted'] == sum(r['accepted'] == '1' for r in dry['keyrows']) == 506
    assert sum(rep['block']['hist5'][5:]) == sum(1 for m in margins5 if m >= 5) and sum(rep['block']['hist5'][:5]) == 46
    assert rep['flags'] == []                                           # drift_flag_check.json: nothing flagged on the dry run
    f = fx('drift_flag_check.json')
    # the six 5-minute windows against the fixture's evaluation of them (the spec's drift windows are whole UTC hours; this block
    # holds none, so its hour row is an edge row that is shown and never evaluated)
    for w, entry in zip(dry['wdr'], rep['windows']):
        want = f['dry_run_windows'][entry['start_utc']]
        ev = dr.evaluate_row(w.row)
        if 'insufficient' in want:
            assert ev == {'n': want['n'], 'insufficient': True} and want['n'] < 100
            continue
        assert ev['F1']['p'] == pytest.approx(want['F1']['p'], rel=1e-9) and ev['F2']['p'] == pytest.approx(want['F2']['p'], rel=1e-9)
        assert (ev['F3']['statistic'], ev['F3']['df']) == (pytest.approx(want['F3']['chi2'], rel=1e-12), want['F3']['df'])
        assert ev['F3']['p'] == pytest.approx(want['F3']['p'], rel=1e-9) and not any(ev[r]['flag'] for r in ('F1', 'F2', 'F3'))
    blk = rep['block']['tests']
    want = f['dry_run_block']
    assert blk['insufficient'] is False and (blk['F3']['statistic'], blk['F3']['df']) == (pytest.approx(want['F3']['chi2'], rel=1e-12), 11)
    assert blk['F1']['p'] == pytest.approx(want['F1']['p'], rel=1e-9) and blk['F2']['p'] == pytest.approx(want['F2']['p'], rel=1e-9)
    hours = rep['drift_windows']
    assert len(hours) == 1 and hours[0]['edge'] is True and hours[0]['n'] == 552 and hours[0]['flags'] == []
    assert [w['n'] < 100 for w in rep['windows']] == [True, True, True, False, False, True]
    json.dumps(rep, allow_nan=False)


def test_C7_dev_pooled_accept_rate_506_of_552_with_a_99_9_percent_interval_and_no_flags(dry):
    res = ck.c7(dry['drift'])
    p = res['pooled']
    assert (p['n'], p['accepted']) == (552, 506) and p['rate'] == 506 / 552 and res['flags'] == [] and res['n_flags'] == 0
    lo, hi = float(beta.ppf(0.0005, 506, 47)), float(beta.ppf(0.9995, 507, 46))
    assert p['ci999'] == pytest.approx([lo, hi], rel=1e-12) and p['ref_inside'] is (lo <= 0.9 <= hi)
    assert 0.86 < lo < 0.88 and 0.94 < hi < 0.96 and p['ref_inside'] is True and res['status'] == 'INFO'


# ================================================================================================================ T22: check C1 on the five Dec-4 cells

def e_units(prep):
    return prep.cell.counters[prep.rows][prep.e_mask], prep.cell.phases[prep.rows][prep.e_mask], prep.k_ns.astype(np.int64)


def time_rank(counters, phases):
    order = np.argsort(ar.air_ns(counters, phases), kind='stable')
    rank = np.empty(len(order), dtype=np.int64)
    rank[order] = np.arange(len(order))
    return rank


def test_T22_dev_the_spread_and_kd_of_the_five_cells_equal_the_fixture(dry):
    f = fx('c1_spread.json')
    results = {}
    for c in DEV_CELLS:
        _cn, _ph, k = e_units(dry['preps'][c])
        r = ck.c1_cell(c, k)
        want = f['cells'][c]
        assert r['n_units'] == want['n_units'] and round(r['spread_s'], 6) == want['spread_s'], c
        assert round(r['kd_ns'] / 1e9, 9) == want['Kd_s'] and r['spread_ok'] is True and r['kd_band_info'] is False
        assert r['spread_s'] == T.naive_spread_s(k)                      # 1.4826 x lower median of the deviations, from the integers
        assert round(float(np.std(k - r['kd_ns'])) / 1e9, 6) == want['std_s']
        assert r['kd_ns'] == dry['arrivals'][c].own_kd_ns
        results[c] = r
    assert 0.0393 <= min(r['spread_s'] for r in results.values()) and max(r['spread_s'] for r in results.values()) <= 0.0396
    freq = ck.c1_frequency([(c, e_units(dry['preps'][c])[2]) for c in DEV_CELLS])
    assert freq['status'] == 'PASS' and freq['n_eval'] == 5 and freq['k'] == 0 and freq['valid'] is True and freq['reasons'] == []


def test_T22_dev_all_240_step_injections_of_the_fixture_are_reproduced_and_none_fails(dry):
    f = fx('c1_spread.json')
    cases = 0
    for c in DEV_CELLS:
        counters, phases, k = e_units(dry['preps'][c])
        rank = time_rank(counters, phases)
        n = len(k)
        for share_key, rows in f['inject']['step'][c].items():
            m = int(round(float(share_key) * n))
            for want in rows:
                kk = k + np.where(rank >= n - m, int(round(want['step_s'] * 1e9)), 0).astype(np.int64)    # the last m units in air-time order
                r = ck.c1_cell(c, kk)
                assert round(r['spread_s'], 4) == want['spread_s'] and (not r['spread_ok']) is want['fails'] is False, (c, share_key, want)
                cases += 1
    assert cases == f['step_cases_total'] == 240


def test_T22_dev_the_linear_drift_injections_of_the_fixture_are_reproduced_0_25_s_passes_0_3_s_fails(dry):
    f = fx('c1_spread.json')
    cases = 0
    for c in DEV_CELLS:
        counters, phases, k = e_units(dry['preps'][c])
        pos = time_rank(counters, phases) / (len(k) - 1)
        for want in f['inject']['ramp'][c]:
            kk = k + np.round(pos * want['total_drift_s'] * 1e9).astype(np.int64)
            r = ck.c1_cell(c, kk)
            assert round(r['spread_s'], 4) == want['spread_s'] and (not r['spread_ok']) is want['fails'], (c, want)
            cases += 1
        smallest = [w['total_drift_s'] for w in f['inject']['ramp'][c] if w['fails']][0]
        assert smallest == f['ramp_smallest_failing_total_s'][c] == 0.3
    assert cases == 30


def test_T22_dev_random_scatter_passes_to_sigma_0_08_and_fails_from_0_15_jitter_of_the_fixture_is_NOT_reproduced(dry):
    """The fixture's jitter draws have no recorded seed: its spread values cannot be reproduced to the digit. What is tested is the
    stated behaviour on a fixed seed: sigma 0.05 and 0.08 s pass, 0.15 s and above fail, on all five cells (sigma 0.10 s is the limit
    itself and not asserted)."""
    f = fx('c1_spread.json')
    for c in DEV_CELLS:
        k = e_units(dry['preps'][c])[2]
        rng = np.random.default_rng(20261205)
        for want in f['inject']['jitter'][c]:
            sigma = want['sigma_s']
            kk = k + np.round(rng.normal(0.0, sigma, len(k)) * 1e9).astype(np.int64)
            r = ck.c1_cell(c, kk)
            if sigma <= 0.08:
                assert r['spread_ok'] is True, (c, sigma, r['spread_s'])
            if sigma >= 0.15:
                assert r['spread_ok'] is False, (c, sigma, r['spread_s'])
            assert abs(r['spread_s'] - want['spread_s']) < 0.35 * want['spread_s'] + 0.01       # the same scale as the fixture draw


def test_T22_dev_the_void_rule_on_the_real_cells_one_of_five_is_flagged_two_void_one_of_two_voids(dry):
    ks = {c: e_units(dry['preps'][c])[2] for c in DEV_CELLS}
    ramp = {}
    for c in DEV_CELLS:
        counters, phases, k = e_units(dry['preps'][c])
        ramp[c] = k + np.round(time_rank(counters, phases) / (len(k) - 1) * 0.5e9).astype(np.int64)      # 0.5 s over the cell: fails
        assert ck.c1_cell(c, ramp[c])['spread_ok'] is False
    one = ck.c1_frequency([(c, ramp[c] if c == EDO else ks[c]) for c in DEV_CELLS])
    assert (one['n_eval'], one['k'], one['void'], one['valid']) == (5, 1, False, True)
    assert one['flagged_cells'] == [EDO] == one['excluded_cells'] and one['reasons'] == [] and one['status'] == 'FAIL'
    two = ck.c1_frequency([(c, ramp[c] if c in (EDO, JL) else ks[c]) for c in DEV_CELLS])
    assert (two['k'], two['void'], two['valid']) == (2, True, False)
    assert two['reasons'] == ['c1_spread:' + s for s in sorted((EDO, JL))] and two['excluded_cells'] == []
    pair = ck.c1_frequency([(JL, ramp[JL]), (EDO, ks[EDO])])                     # the dry-run pair alone: 1 of 2 is more than 20 percent
    assert (pair['n_eval'], pair['k'], pair['void'], pair['valid']) == (2, 1, True, False) and pair['reasons'] == ['c1_spread:' + JL]
    clean = ck.c1_frequency([(JL, ks[JL]), (EDO, ks[EDO])])
    assert clean['valid'] is True and ck.validity({'C1': clean}) == (True, [])


# ================================================================================================================ T14: A3 what-if on the Dec-4 pair

def test_T14_dev_the_whatif_runs_on_the_dec4_pair_have_no_flips_and_the_fixture_shifts(dry):
    f = fx('a3_sensitivity.json')
    pair = dry['pair']
    out = ck.c13(pair)
    assert out['tier_counts'] == {'A1': 0, 'A2': 920 + 1313, 'A3': 0} and out['a3_share'] == {'num': 0, 'den': 2233, 'value': 0.0}
    assert out['a3_flips'] == out['own_kd']['flips'] == out['prior_kd']['flips'] == 0 == f['modes']['A3_own_Kd']['status_flips_vs_E']
    assert out['own_kd']['max_t_complete_shift_ms'] == f['modes']['A3_own_Kd']['max_abs_t_complete_shift_ms'] == 27.143463
    assert out['prior_kd']['max_t_complete_shift_ms'] == f['modes']['A3_prior_Kd']['max_abs_t_complete_shift_ms'] == 56.20472
    assert out['own_kd']['max_t_complete_shift_ns'] == 27143463 and out['prior_kd']['max_t_complete_shift_ns'] == 56204720
    for mode in ('own_kd', 'prior_kd'):
        assert out[mode]['solver_inputs_identical'] is True and out[mode]['solver_input_differences'] == {'bytes': [], 'context': []}


def test_T14_dev_statuses_accepts_and_context_are_identical_across_E_own_Kd_and_prior_Kd(dry):
    f = fx('a3_sensitivity.json')
    pair, res = dry['pair'], dry['res']
    base_status = {cls.counter: cls.status for w in dry['windows'] for cls in dry['blk'].by_window[w.index]}
    counts = {'S%d' % i: 0 for i in range(1, 8)}
    for cls_status in base_status.values():
        counts[cls_status] += 1
    assert counts == f['modes']['E']['status_counts']
    for mode, kd_of in (('own', lambda c: dry['arrivals'][c].kd_ns), ('prior', lambda c: KD_PRIOR)):
        alt_res = mg.merge_frequency(ck.a3_whatif_sources(pair, mode))
        # the solver input of every group is the same: the same units (bytes), the same context flag, so the same keys and accepts
        assert ck.membership_flips(res, alt_res) == ([], [], [])
        assert ck.solver_input_differences(res, alt_res) == {'bytes': [], 'context': []}
        assert ck.prev_context_used(res) == ck.prev_context_used(alt_res)
        cells = [clk.CoverageCell(c, dry['preps'][c].cell.clock.spans(), kd_of(c)) for c in (JL, EDO)]
        _w, blk = classify(alt_res, dry['facts'], cells)
        status = {cls.counter: cls.status for w in dry['windows'] for cls in blk.by_window[w.index]}
        assert status == base_status                                      # 0 status flips
        want = f['modes']['A3_own_Kd' if mode == 'own' else 'A3_prior_Kd']
        accepted = sum(1 for c, st in status.items() if st == 'S1')
        assert accepted == want['accepted'] == 506 and want['accept_flips_vs_E'] == 0
        tally = {'S%d' % i: 0 for i in range(1, 8)}
        for st in status.values():
            tally[st] += 1
        assert tally == want['status_counts']


def test_T14_dev_the_arrival_models_agree_within_a_few_tenths_of_a_second_unit_by_unit(dry):
    pair = dry['pair']
    own = ck.a3_whatif_sources(pair, 'own')
    prior = ck.a3_whatif_sources(pair, 'prior')
    for orig, o, p in zip(pair, own, prior):
        assert set(orig.tier.tolist()) == {2} and set(o.tier.tolist()) == {3} == set(p.tier.tolist())
        assert np.abs(o.t_a - orig.t_a).max() <= 100000000 and np.abs(p.t_a - orig.t_a).max() <= 100000000
        # the what-if arrival is the counter-clock model value: air time of (counter, phase) plus Kd, whatever the clock map
        air = ar.air_ns(orig.counters, orig.phases)
        assert np.array_equal(o.t_a, air + orig.kd_ns) and np.array_equal(p.t_a, air + KD_PRIOR)


# ================================================================================================================ C2, C3, C4, C8, C10, C12 on the dry run

def test_C2_dev_the_D_lambda_table_of_the_overlap_equals_sensitivity_D_lambda_csv(dry):
    want = read_csv('sensitivity_D_lambda.csv')
    rs = [restrict(s, 44406436, 44407058) for s in dry['pair']]               # the 623 counters of the overlap (2.8)
    out = ck.c2_table(rs)
    assert len(out['rows']) == len(want) == 9
    for got, w in zip(out['rows'], want):
        assert (got['D_s'], got['lambda_ms'] / 1000) == (float(w['D_s']), float(w['lambda_s']))
        assert (got['complete_any'], got['complete_in'], got['late'], got['conflict']) == (
            int(w['complete_any']), int(w['complete_in']), int(w['late']), int(w['conflict']))
        assert (got['first_rx']['jl1edu'], got['first_rx']['edo']) == (int(w['first_jl']), int(w['first_edo']))
    assert out['late_share'] == {'num': 0, 'den': 279, 'value': 0.0} and out['late_share_within_0p01'] is True
    full = ck.c2_table(dry['pair'])
    assert {(r['complete_any'], r['complete_in'], r['late']) for r in full['rows']} == {(552, 552, 0)}


def test_C2_dev_s1_groups_within_lambda_of_the_cutoff_are_none_because_every_lag_is_zero(dry):
    s1 = [c for c, g in dry['res'].groups.items() if g.complete_in and dry['facts'][c].accepted]
    out = ck.c2_table(dry['pair'], s1_counters=s1)
    assert len(s1) == 506 and out['s1_within_lambda'] == {'0': 0, '500': 0, '1000': 0}


def test_C3_dev_the_inter_site_lag_of_the_pair_is_minus_0_0275_s(dry):
    out = ck.c3_pairs(dry['pair'])
    p, = out['pairs']
    assert (p['jl1edu'], p['edo']) == (JL, EDO) and p['n_shared'] == 204
    assert round(p['median_s'], 4) == -0.0275 and p['within_0p5s'] is True and p['flagged_over_1p5s'] is False and out['flagged'] == []
    # independent: the first copy of every key in each cell, the shared keys, the lower median of the differences
    jl, edo = dry['pair']
    first_jl, first_edo = {}, {}
    for src, first in ((jl, first_jl), (edo, first_edo)):
        for c, ph, t in zip(src.counters.tolist(), src.phases.tolist(), src.t_a.tolist()):
            first.setdefault((c, ph), t)
    diffs = sorted(first_jl[k] - first_edo[k] for k in first_jl.keys() & first_edo.keys())
    assert len(diffs) == 204 and p['median_ns'] == diffs[(len(diffs) - 1) // 2]


def test_C4_dev_the_five_cells_have_no_multi_record_unit_one_offset_and_no_outlier(dry):
    cells = []
    for c in DEV_CELLS:
        r = ck.c4_cell_from_cell(dry['preps'][c], dry['arrivals'][c])
        assert r['multi_record_units'] == 0 and r['n_offsets'] == 1 and r['n_outlier'] == 0 and r['n_units'] == len(dry['preps'][c].k_ns)
        assert (r['multi_record_ok'], r['one_offset_ok'], r['outliers_ok']) == (True, True, True)
        cells.append(r)
    freq = ck.c4_frequency(cells)
    assert freq['all_within_thresholds'] is True and freq['multi_record_units'] == 0 and freq['rec_min'] is None
    # the offset is tick minus record: one value per cell, independent of the module
    p = dry['preps'][JL]
    t_idx = 3 * p.cell.counters[p.rows][p.e_mask] + p.cell.phases[p.rows][p.e_mask]
    assert set(ck.c4_cell_from_cell(p, dry['arrivals'][JL])['offsets']) == {str(int(v)) for v in np.unique(t_idx - p.records.rec)}


def test_C8_dev_the_dry_run_has_no_conflict_no_implausible_counter_and_no_multi_row_key(dry):
    out = ck.c8(dry['res'], dry['pair'])
    assert out['all_zero'] is True and out['counts'] == {'conflicts': 0, 'late_conflicts': 0, 'implausible': 0, 'multi_row_keys': 0}


def test_C10_dev_every_completion_lag_is_zero_and_no_S1_group_is_near_its_cutoff(dry):
    s1 = [c for c, g in dry['res'].groups.items() if g.complete_in and dry['facts'][c].accepted]
    out = ck.c10_deterministic(dry['res'], s1)
    assert (out['lag_p50_ns'], out['lag_p99_ns'], out['lag_max_ns']) == (0, 0, 0) and out['complete_in'] == 552
    assert (out['s1_last_0p5s'], out['s1_last_1p0s']) == (0, 0)
    lags = {g.t_complete - g.t_ref for g in dry['res'].groups.values() if g.complete_in}
    assert lags == {0}


def test_C12_dev_six_speech_windows_no_programme_and_the_recorded_minutes_of_the_dry_run(dry):
    out = ck.c12(dry['rep'], dry['label_rows'], dry['windows'], dry['blk'])
    assert out['windows_by_label']['speech'] == 6 and sum(out['windows_by_label'].values()) == 6 and out['edge_windows'] == 0
    assert out['programmes_by_label'] == {} and out['plan_section_3']['programmes'] == 0 and out['plan_section_3']['meets_min_programmes'] is False
    table = read_csv('dryrun_table_4_8.csv')[-1]
    assert (table['window_utc'], table['S7'], table['N1_den']) == ('total', '152', '1500')
    assert out['recorded']['airtime_groups'] == 1500 and out['recorded']['covered_groups'] == 1500 - 152
    assert out['recorded']['minutes'] == pytest.approx(26.96, abs=1e-12)      # 1348 groups of 1.2 s = 1617.6 s
    sp = out['label_classes']['speech']
    assert sp['windows'] == 6 and (sp['N1']['num'], sp['N1']['den']) == (552, 1500) and out['music']['music_qualified'] == {'n': 0, 'm': 0}


def test_C11_dev_class_bias_of_the_dry_run_from_the_published_word_vectors(dry):
    wrx, wpart = [32376, 622, 122, 0], [7335, 61, 64, 0]                       # 4.8 of the spec, fixture dryrun_words.json
    a, b = sum(wrx), sum(wpart)
    bias = [Fraction(wrx[k], a) - Fraction(wpart[k], b) for k in range(4)]
    assert [round(float(x), 4) for x in bias] == [-0.0057, 0.0106, -0.0049, 0.0]
    res = ck.c11({'total': dry['rep']['total'], 'speech': dry['rep']['label_classes']['speech']})
    for name in ('total', 'speech'):
        entries = res['rows'][name]
        assert [e['bias'] for e in entries] == [float(x) for x in bias]
        assert [e['status'] for e in entries] == ['PASS', 'PASS', 'FEW_WORDS', 'FEW_WORDS']        # HQ has 622 words (tested), TCX20 only 122
        assert [e['reliable'] for e in entries] == [True, True, False, False]
    assert res['status'] == 'PASS' and res['failing'] == [] and len(res['few_words']) == 4


# ================================================================================================================ C9 with a stub batch

def replay_keys(keyrows):
    out = []
    for r in keyrows:
        m5 = contract.parse_margin_text(r['margin5'])
        out.append(keymod.GroupKey(
            counter=int(r['counter']), ks=bytes.fromhex(r['ks_hex']), accepted=r['accepted'] == '1', choice=int(r['choice']),
            alt_choice=int(r['alt_choice']), rescue=int(r['rescue']), margin5=m5, margin8=contract.parse_margin_text(r['margin8']),
            margin5_f64=float(m5), prov=r['prov'], prev_used=r['prev_used'] == '1', t_complete_ns=0, flags=(), ncands=1))
    return out


def test_C9_dev_comparison_logic_reproduces_the_numbers_of_merged_pair_comparison_3_10(dry):
    ref = fx('merged_pair_comparison_3_10.json')
    want = ref['merged_pair']
    replay = replay_keys(dry['keyrows'])
    by_counter = {int(g.counter): g for g in replay}
    perturb = {int(c): idx for _stem, c, idx in ref['key_diffs']}                    # the three key differences the fixture found
    assert perturb == {44406372: [14], 44406886: [0, 1], 44407189: [14, 15]}
    assert sorted(perturb) == sorted(int(d[0]) for d in want['key_differences'])

    def stub_batch(counters, du, present):
        n = len(counters)
        ks = np.zeros((n, 16), np.uint8)
        acc = np.zeros(n, bool)
        for i, c in enumerate(counters.tolist()):
            g = by_counter.get(c)
            if g is None:
                continue
            ks[i] = np.frombuffer(g.ks, np.uint8)
            acc[i] = g.accepted
            for j in perturb.get(c, []):
                ks[i, j] ^= 0xA5
        return {'counters': counters, 'ks': ks, 'accepted': acc}

    out = ck.c9(dry['res'], replay, stub_batch)
    for key in ('accept_set_only_batch', 'accept_set_only_replay', 'batch_complete', 'batch_groups', 'both_accepted', 'ks0_10_identical',
                'ks16_identical', 'replay_complete_in', 'replay_accepted', 'float64_vs_float32_accept_differences', 'key_differences'):
        assert out[key] == want[key], key
    assert (out['batch_complete'], out['batch_groups'], out['ks0_10_identical'], out['ks16_identical']) == (552, 818, 505, 503)
    assert out['accept_set_differences'] == 0 and out['within'] == {'accept_set': True, 'ks0_10': True, 'float64': True}
    # the spec's percentages: ks[0..10] 1 of 506 = 0.2 percent, all 16 bytes 3 of 506 = 0.6 percent
    assert out['ks_diff'] == {'num': 1, 'den': 506, 'value': 1 / 506}
    # the float32 accept rule of the fixture rows: accepted <=> top candidate passes and margin5 >= 5.0 (the idle case aside)
    for r in dry['keyrows']:
        m5 = float(T.f32(contract.parse_margin_text(r['margin5'])))
        assert (r['accepted'] == '1') is (r['choice'] == '0' and (r['prov'] == 'idle' or m5 >= 5.0)), r['counter']
    # a missing group in the batch is an accept-set difference, not a key comparison
    dropped = by_counter[next(c for c, g in sorted(by_counter.items()) if g.accepted)]

    def stub_missing(counters, du, present):
        o = stub_batch(counters, du, present)
        o['accepted'][int(np.flatnonzero(counters == dropped.counter)[0])] = False
        return o
    out = ck.c9(dry['res'], replay, stub_missing)
    assert out['accept_set_only_replay'] == [dropped.counter] and out['accept_set_differences'] == 1 and out['within']['accept_set'] is True


# ================================================================================================================ C5 with real data and real Dream

def test_C5_dev_the_five_timing_passes_pass_the_integrity_conditions_and_the_fixture_E0(dry, dev_timing):
    rows = {r['cell']: r for r in read_csv('timing_E.csv')}
    for c in DEV_CELLS:
        receipt = cl.load_receipt(RECEIPT_DIR / f'{c}.wav.json')
        msc = RX_DIR / c / 'rx' / 'rf' / 'msc.bin'
        ident = ar.msc_identity(str(msc), str(dev_timing[c]['msc']))
        r = ck.c5_cell(c, ident, dev_timing[c]['E'], receipt['sample_pairs'], msc_bytes=msc.stat().st_size)
        assert ident == 'pass' and r['status'] == 'PASS' and r['failed'] == [] and r['void_E'] is False, c
        assert r['n_records'] == int(rows[c]['records']) == int(rows[c]['msc_records']) and rows[c]['msc_identical_to_cold_pass'] == '1'
        assert int(dev_timing[c]['E'][0]) == int(rows[c]['E_first']) and int(dev_timing[c]['E'][-1]) == int(rows[c]['E_last'])
    assert int(dev_timing[JL]['E'][0]) == 119040 and len(dev_timing[JL]['E']) == 2994
    # the rejected parse of the real probe: every record placed at the end of the wav
    sp = 57600000
    naive = ck.c5_cell(JL, 'pass', np.full(2994, sp), sp, msc_bytes=2994 * 732)
    assert naive['status'] == 'FAIL' and set(naive['failed']) == {'E_single_value', 'E0_not_below_10_percent'}


def _prefix_runner(stem, tmp_path):
    return T.dream_prefix_runner(str(REPO), os.path.realpath(WAV_DIR / f'{stem}.wav'), str(RX_DIR / stem / 'rx'), str(tmp_path / stem))


def test_C5_dev_the_spec_numbers_of_the_prefix_check_on_record_100_of_the_jl1edu_cell(dev_timing, tmp_path):
    """2.2: record 100 of jl1edu 22:00:59 has E = 2039040; 100 records at 2038400 and at 2037760, 101 at 2039040."""
    E = dev_timing[JL]['E']
    run = _prefix_runner(JL, tmp_path)
    assert int(E[100]) == 2039040
    assert [run(n) for n in (2037760, 2038400, 2039040)] == [100, 100, 101]


def test_C5_dev_a_shifted_E_fails_the_real_spot_check_on_the_smallest_cell(dev_timing, tmp_path):
    stem = 'edo-6140-20261204T222802Z'
    E = dev_timing[stem]['E']
    run = _prefix_runner(stem, tmp_path)
    good = ck.c5_spot_check(E, run)
    assert good['ok'] is True and [c['r'] for c in good['checks']] == [100, 140]
    assert [(c['records_short'], c['records_at_E']) for c in good['checks']] == [(100, 101), (140, 141)]
    for shift in (640, -640, 19200):
        bad = ck.c5_spot_check(E + shift, run)
        assert bad['ok'] is False and not any(c['ok'] for c in bad['checks']), shift


def test_C5_dev_the_real_spot_check_per_site_and_frequency_pair_passes_on_all_five_cells(dry, dev_timing, tmp_path):
    objs = []
    for c in DEV_CELLS:
        ident = cl.parse_stem(c)
        objs.append(type('C', (), dict(stem=c, site=ident.site, khz=ident.khz, E=dev_timing[c]['E'], e_valid=dry['preps'][c].e_valid))())
    out = ck.c5_pairs(objs, lambda stem: _prefix_runner(stem, tmp_path))
    assert [(p['site'], p['khz'], p['stem'], p['status']) for p in out] == [
        ('jl1edu', 6140, JL, 'PASS'), ('edo', 6140, 'edo-6140-20261204T214752Z', 'PASS')]          # the first cell in stem order of each pair
    for p in out:
        assert [c['r'] for c in p['checks']] == [100, len(dev_timing[p['stem']]['E']) // 2]
        assert all(c['records_short'] == c['r'] and c['records_at_E'] == c['r'] + 1 for c in p['checks'])
    blk = ck.c5_block([ck.c5_cell(c, 'pass', dev_timing[c]['E'], 57600000 if c != 'edo-6140-20261204T222802Z' else 5664000,
                                  msc_bytes=len(dev_timing[c]['E']) * 732) for c in DEV_CELLS], out)
    assert blk['status'] == 'PASS' and blk['void_E_cells'] == [] and blk['void_E_block'] is False


# ================================================================================================================ C6 on the Dec-5 scout cells

def test_C6_dev_K1_against_K2_on_the_scout_cells_equals_clock_scout_csv_and_stays_below_30_us():
    if not SCOUT_DIR.is_dir():
        pytest.skip('scout raw directory missing')
    checked = 0
    for row in read_csv('clock_scout.csv'):
        if row['receipt_readable'] != '1' or row['K1_minus_K2_min_us'] == '':
            continue
        stem = row['cell']
        receipt = cl.load_receipt(SCOUT_DIR / f'{stem}.wav.json')
        rows = clk.read_timing_csv(str(SCOUT_DIR / f'{stem}.wav.timing.csv'))
        k1 = clk.MapK1.from_rows(rows, receipt['sample_pairs'])
        k2 = clk.MapK2.from_receipt(receipt)
        samples = np.array([r[0] for r in rows if r[2] is not None], dtype=np.int64)
        res = ck.c6_cell(stem, k1, k2, samples)
        lo, hi = float(row['K1_minus_K2_min_us']), float(row['K1_minus_K2_max_us'])
        assert res['max_abs_diff_ns'] / 1e3 == pytest.approx(max(abs(lo), abs(hi)), abs=0.11), stem
        assert res['breaks'] == int(row['breaks_found']) == 0 and res['within_limit'] is True and res['max_abs_diff_ns'] < 30000
        assert res['listed_breaks'] is False
        checked += 1
    assert checked == 20
