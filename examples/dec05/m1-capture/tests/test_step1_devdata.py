"""Development-data reproductions of the numbers the spec quotes (2.4 to 2.9, 3.5, 3.10, 4.8), Dec-4 cells, pair jl1edu 22:00:59 +
edo 22:07:57, receipt-linear map (no csv survives for Dec-4). Every expected value is read from a fixture in
results/spec-evidence/analysis or from the spec text; nothing is a recorded output of m1lib.

These tests need the Dec-4 wavs, receipts and cold-pass transports, strace and the Dream binary (they skip with the reason when an
input is missing). The real timing pass of the five cells takes about 70 s; set M1_STEP1_CACHE to keep the strace logs."""
import csv
import dataclasses
import datetime as dt
from collections import Counter

import numpy as np
import pytest

import helpers as H
from conftest import DEV_CELLS, SCOUT_DIR
from m1lib import cells as cl
from m1lib import _repo
from m1lib import arrival as ar
from m1lib import clock as clk
from m1lib import context as cx
from m1lib import merge as mg
from m1lib.constants import S1_NS

pytestmark = pytest.mark.devdata

JL, EDO = 'jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z'
OVERLAP = range(44406436, 44407059)                    # the 623 counters of the overlap of the two cells (2.8)


def read_csv(name):
    with open(H.FIXTURES / name, newline='') as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope='module')
def pair(dev_pair):
    return dev_pair


@pytest.fixture(scope='module')
def coverage(dev_cells):
    arrivals, preps = dev_cells
    return [clk.CoverageCell(c, preps[c].cell.clock.spans(), arrivals[c].kd_ns) for c in (JL, EDO)]


# ------------------------------------------------------------------------------------------------ 4.8, 2.8: merge numbers

def test_T5_pair_merge_totals_of_4_8(pair):
    """552 groups complete in the union, 249 at jl1edu alone, 341 at edo alone, 1 mixed-receiver, 39 at both (3.3 / 4.8)."""
    _p, r = pair
    s = mg.summarize(r)
    assert s['complete_in'] == 552 and s['complete_any'] == 552 and s['late'] == 0 and s['mixed_rx'] == 1
    assert s['site_alone'] == {'jl1edu': 249, 'edo': 341} and s['conflicts_in'] == 0
    both = sum(1 for g in r.groups.values() if all(g.site_complete.values()))
    assert both == 39 and 249 + 341 - both + 1 == 552                       # the union counts the shared groups once
    assert r.conflicts_in == r.conflicts_any == [] and r.late_conflicts == []


def test_T4_pair_window_rows_of_table_4_8_with_covered_and_the_structural_taxonomy(pair, coverage):
    """Per window: S1+S2 (IN), S3+S4 (LATE), S5, S6, S7, complete at jl1edu alone, at edo alone, mixed_receiver, N1_num, against
    dryrun_table_4_8.csv. The S7 counts (48 and 104) come from covered(c) with the real receipt-linear spans and Kd."""
    _p, r = pair
    rows = read_csv('dryrun_table_4_8.csv')
    totals = Counter()
    for row in rows[:-1]:
        t = dt.datetime.strptime(row['window_utc'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc)
        w = int(t.timestamp()) * 1000 // 300000
        counters = list(clk.window_counters(w))
        assert len(counters) == 250 == int(row['N1_den'])
        status = Counter(mg.structural_status(r.groups.get(c), clk.covered(c, coverage)) for c in counters)
        groups = [r.groups[c] for c in counters if c in r.groups]
        got = dict(IN=status['IN'], LATE=status['LATE'], S5=status['S5'], S6=status['S6'], S7=status['S7'],
                   jl=sum(g.site_complete['jl1edu'] for g in groups), edo=sum(g.site_complete['edo'] for g in groups),
                   mixed=sum(g.mixed_rx for g in groups))
        want = dict(IN=int(row['S1']) + int(row['S2']), LATE=int(row['S3']) + int(row['S4']), S5=int(row['S5']), S6=int(row['S6']),
                    S7=int(row['S7']), jl=int(row['complete_jl1edu_alone']), edo=int(row['complete_edo_alone']),
                    mixed=int(row['mixed_receiver']))
        assert got == want, row['window_utc']
        assert got['IN'] == int(row['N1_num']) == int(row['N2_den'])
        assert sum(status.values()) == 250
        totals.update(got)
    tot = rows[-1]
    assert (totals['IN'], totals['LATE'], totals['S5'], totals['S6'], totals['S7']) == (552, 0, 266, 530, 152)
    assert (int(tot['S5']), int(tot['S6']), int(tot['S7']), int(tot['N1_num'])) == (266, 530, 152, 552)
    assert (totals['jl'], totals['edo'], totals['mixed']) == (249, 341, 1)


def test_T4_pair_overlap_numbers_of_2_8(pair):
    p, r = pair
    groups = [r.groups[c] for c in OVERLAP if c in r.groups]
    assert len(list(OVERLAP)) == 623
    assert sum(g.complete_any for g in groups) == 279 == sum(g.complete_in for g in groups)
    assert (sum(g.site_complete['jl1edu'] for g in groups), sum(g.site_complete['edo'] for g in groups)) == (132, 185)
    with_phase2 = [g for g in groups if g.t_ref is not None]
    assert len(with_phase2) == 316
    assert (sum(g.first_rx == 'jl1edu' for g in with_phase2), sum(g.first_rx == 'edo' for g in with_phase2)) == (144, 172)
    # in all complete groups t_complete equals t_ref (lag 0 ms): the last phase to arrive is phase 2 at the first receiver
    assert {(g.t_complete - g.t_ref) // 1_000_000 for g in r.groups.values() if g.complete_in} == {0}
    # the two receivers' copies of the 204 shared units arrive 27.5 ms apart (mean jl1edu minus edo -0.0275 s, std 0.00015 s)
    ja = {(int(c), int(q)): int(t) for c, q, t in zip(p[0].counters, p[0].phases, p[0].t_a)}
    ea = {(int(c), int(q)): int(t) for c, q, t in zip(p[1].counters, p[1].phases, p[1].t_a)}
    shared = sorted(set(ja) & set(ea))
    d = np.array([ja[k] - ea[k] for k in shared], dtype=np.float64) / 1e9
    assert len(shared) == 204 and round(float(d.mean()), 4) == -0.0275 and round(float(d.std()), 5) == 0.00015


def test_T4_pair_sensitivity_to_an_edo_arrival_shift_reproduces_the_full_grid(pair):
    """Fixture sensitivity_delta.csv: all edo arrivals shifted by delta seconds before admission, over the 623 overlap counters."""
    p, _r = pair
    rows = read_csv('sensitivity_delta.csv')
    assert len(rows) == 27
    for row in rows:
        shifted = dataclasses.replace(p[1], t_a=p[1].t_a + int(round(float(row['delta_s']) * 1e9)))
        groups = [g for c, g in mg.merge_frequency([p[0], shifted]).groups.items() if c in OVERLAP]
        ca, ci = sum(g.complete_any for g in groups), sum(g.complete_in for g in groups)
        got = (ca, ci, ca - ci, sum(g.first_rx == 'jl1edu' for g in groups), sum(g.first_rx == 'edo' for g in groups),
               sum(g.conflict_any != 0 for g in groups))
        want = tuple(int(row[k]) for k in ('complete_any', 'complete_in', 'late', 'first_jl', 'first_edo', 'conflict'))
        assert got == want, row['delta_s']
    by_delta = {float(r['delta_s']): int(r['complete_in']) for r in rows}
    assert by_delta[-8.0] == 272 == by_delta[-5.0] and by_delta[-4.5] == 273 and by_delta[0.0] == 279 and by_delta[4.5] == 278
    assert by_delta[8.0] == 276 == by_delta[5.0] and all(by_delta[x] == 279 for x in (-4.25, -2.0, 0.0, 2.0, 4.25))


def test_T4_pair_sensitivity_D_lambda_grid_is_flat(pair):
    """Fixture sensitivity_D_lambda.csv: D in {3, 4, 5} s x LAMBDA in {0, 0.5, 1} s (cutoff = t_ref + D - LAMBDA), the sensitivity
    entry points of merge_frequency; the literal verdict (4000, 0) stays the default."""
    p, _r = pair
    rows = read_csv('sensitivity_D_lambda.csv')
    assert len(rows) == 9
    for row in rows:
        r = mg.merge_frequency(p, d_ms=int(float(row['D_s']) * 1000), lambda_ms=int(float(row['lambda_s']) * 1000))
        groups = [g for c, g in r.groups.items() if c in OVERLAP]
        ca, ci = sum(g.complete_any for g in groups), sum(g.complete_in for g in groups)
        assert (ca, ci, ca - ci) == (int(row['complete_any']), int(row['complete_in']), int(row['late'])) == (279, 279, 0)
        assert (sum(g.first_rx == 'jl1edu' for g in groups), sum(g.first_rx == 'edo' for g in groups)) == (144, 172)


# ------------------------------------------------------------------------------------------------ 2.9, 3.5: worked examples

def test_T23_worked_example_2_9_arrival_chain_to_the_nanosecond(dev_cells, pair):
    arrivals, preps = dev_cells
    fx = H.fixture_json('worked_examples.json')
    ex = fx['example_2_9']
    a, prep = arrivals[JL], preps[JL]
    c = ex['counter']
    assert a.kd_ns == fx['Kd_ns'] and a.own_kd_ns == fx['Kd_ns'] and a.kd_source == 'own'
    assert clk.counter_time_ms(c) == ex['T_ms'] and clk.window_start_ms(clk.window_index(c)) == ex['window_start_ms']
    # the receipt-linear map of the fixture
    rc = prep.cell.clock
    assert rc.tier == 'K2' and (rc.first_s, rc.first_ns) == tuple(ex['receipt_first']) and (rc.last_s, rc.last_ns) == tuple(ex['receipt_last'])
    assert prep.cell.sample_pairs == ex['sample_pairs']
    idx = [int(np.flatnonzero((prep.cell.counters[prep.rows] == c) & (prep.cell.phases[prep.rows] == q))[0]) for q in range(3)]
    rec = [int(prep.records.rec[i]) for i in idx]
    E = prep.cell.E
    assert rec == ex['rec'] and [int(E[r]) for r in rec] == ex['E_at_rec']
    assert [3 * c + q - r for q, r in enumerate(rec)] == [133218195] * 3                     # tick - record offset of the cell
    want_t = ex['arrival_ns']
    assert [int(rc.map(int(E[r]))) for r in rec] == want_t                                     # the scalar map (Python ints)
    g = pair[1].groups[c]
    assert g.t_ref == ex['t_ref_ns'] and g.cutoff == ex['cutoff_ns'] and g.t_complete == ex['t_complete_ns']
    assert g.complete_in is ex['complete_in'] and g.first_t == tuple(want_t) and g.first_rx == 'jl1edu'
    assert list(g.tier_first) == ex['tiers']
    air = ar.air_ns(np.array([c, c, c]), np.array([0, 1, 2]))
    assert [round((t - x) / 1e9, 9) for t, x in zip(want_t, air)] == ex['offset_from_T_plus_0p4p_s']
    # M(s) = first_ns + (s - first_s) * 1199934280141 // 57596880 with slope 20833.3208 ns per pair (spec text of 2.9)
    assert rc.last_ns - rc.first_ns == 1_199_934_280_141 and rc.last_s - rc.first_s == 57_596_880
    assert rc.first_ns + (1733120 - rc.first_s) * 1_199_934_280_141 // 57_596_880 == want_t[0]
    assert all(clk.counter_time_ms(c) * 1_000_000 + 400 * q * 1_000_000 == int(air[q]) for q in range(3))


def test_T6_worked_example_3_5_arrivals_and_readiness(pair):
    fx = H.fixture_json('worked_examples.json')['example_3_5_hint_changes_accept']
    _p, r = pair
    prev, cur = r.groups[fx['prev']['counter']], r.groups[fx['cur']['counter']]
    for want, g in ((fx['prev'], prev), (fx['cur'], cur)):
        assert list(g.first_t) == want['arrival_ns'] and g.t_ref == want['t_ref_ns'] == g.t_complete == want['t_complete_ns']
        assert g.cutoff == want['cutoff_ns'] and g.complete_in and list(g.tier_first) == want['tiers']
    assert cur.t_complete - prev.t_complete == fx['gap_ns'] == 1_199_999_280
    assert fx['S1_ns'] == S1_NS and prev.t_complete + S1_NS <= cur.t_complete


@pytest.fixture(scope='module')
def solver_env():
    model_path = _repo.MODEL
    if not model_path.is_file():
        pytest.skip(f'text model missing: {model_path}')
    gtk = _repo.import_script('group_text_keys')
    return gtk, gtk.TextModel.load(model_path)


def _margins(res):
    return float(np.float32(min(res['column_margin'][:6]))), float(np.float32(res['margin']))


def test_T6_worked_example_3_5_hint_changes_accept_with_the_frozen_solver(pair, solver_env):
    """Pass-1 of c-1 gives ks 34bfaa0c... and prev_unit 48372; pass-2 of c: 4.135 / 2.350 without the hint (4.135 < 5.0, not
    accepted), 5.347 / 2.350 with it (>= 5.0). The neutral pair 44406093 / 44406094: 6.708 with and without."""
    gtk, model = solver_env
    fx = H.fixture_json('worked_examples.json')
    _p, r = pair
    cp = cx.ContextProvider(r.groups, model)
    ex = fx['example_3_5_hint_changes_accept']
    c = ex['cur']['counter']
    ctx = cp.context_for(c)
    assert ctx.used and ctx.reason == 'ready' and ctx.prev_counter == ex['prev']['counter']
    assert cp.pass1(ex['prev']['counter'])['ks'].tobytes().hex() == ex['prev_pass1_ks']
    assert ctx.prev_unit == ex['prev_unit'] == 48372
    tails = cx.tails_of(r.groups[c])
    with_hint = gtk.solve_group(tails, model, present=np.ones(3, bool), alternatives=6, prev_unit=ctx.prev_unit)
    without = gtk.solve_group(tails, model, present=np.ones(3, bool), alternatives=6)
    m5h, m8h = _margins(with_hint)
    m5n, m8n = _margins(without)
    assert m5h == float(ex['with_hint']['margin5']) and m8h == float(ex['with_hint']['margin8'])
    assert m5n == float(ex['without_hint']['margin5']) and m8n == float(ex['without_hint']['margin8'])
    assert m5h >= gtk.ACCEPT_MARGIN == 5.0 > m5n                           # the hint moves this one group over the margin gate
    neutral = fx['example_3_5_neutral']
    ctx2 = cp.context_for(neutral['counter'])
    assert ctx2.prev_counter == neutral['prev_counter'] and ctx2.prev_unit == neutral['prev_unit'] == 48059
    tails2 = cx.tails_of(r.groups[neutral['counter']])
    h = gtk.solve_group(tails2, model, present=np.ones(3, bool), alternatives=6, prev_unit=ctx2.prev_unit)
    n = gtk.solve_group(tails2, model, present=np.ones(3, bool), alternatives=6)
    assert _margins(h)[0] == _margins(n)[0] == float(neutral['with_hint']['margin5'])


def test_T6_dryrun_context_rule_counts_and_all_552_pass2_keys_and_margins(pair, solver_env):
    """3.5 / fixture dryrun_keys.csv: for each of the 552 complete groups of the pair run, in forward order, the context rule
    (416 groups with a prev_unit, 136 without: 89 partial + 47 absent, none not-ready), the pass-2 key of candidate 0, margin5
    and margin8 as float32 and the first-arriving receiver; assert_causal on every group."""
    gtk, model = solver_env
    _p, r = pair
    fx = {int(row['counter']): row for row in read_csv('dryrun_keys.csv')}
    order = cx.forward_order(r.groups)
    assert len(order) == len(fx) == 552 and sorted(order) == sorted(fx)
    cp = cx.ContextProvider(r.groups, model)
    reasons = Counter()
    for c in order:
        g, row = r.groups[c], fx[c]
        ctx = cp.context_for(c)
        cx.assert_causal(g, ctx, r.groups.get(c - 1))
        reasons[ctx.reason] += 1
        assert int(ctx.used) == int(row['prev_used']) and g.first_rx == row['first_rx']
        assert (g.t_complete - g.t_ref) // 1_000_000 == int(row['complete_lag_ms']) == 0
        res = gtk.solve_group(cx.tails_of(g), model, present=np.ones(3, bool), alternatives=6, prev_unit=ctx.prev_unit)
        assert res['ks'].tobytes().hex() == row['ks_hex'], c
        assert _margins(res) == (float(row['margin5']), float(row['margin8'])), c
        assert res['provenance'] == row['prov'], c
    assert reasons == {'ready': 416, 'partial': 89, 'absent': 47} and sum(reasons.values()) == 552
    assert reasons['not_ready'] == 0 and 89 + 47 == 136
    # pass-1 was run once per predecessor that supplied a hint, never for a partial, absent or late group
    assert len(cp.pass1_calls) == len(set(cp.pass1_calls)) <= 552
    assert set(cp.pass1_calls) <= {c - 1 for c in order if fx[c]['prev_used'] == '1'}


def test_T4_dev_cells_merge_of_each_single_cell_is_complete_at_the_literal_D(dev_cells):
    """3.5: every complete group of a single cell is complete_in at the literal D (the only time test is the readiness)."""
    arrivals, _ = dev_cells
    total = 0
    for c in DEV_CELLS:
        r = mg.merge_frequency([arrivals[c]])
        s = mg.summarize(r)
        assert s['late'] == 0 and s['complete_in'] == s['complete_any'] and s['conflicts_in'] == 0
        assert {(g.t_complete - g.t_ref) // 1_000_000 for g in r.groups.values() if g.complete_in} == {0}
        total += s['complete_in']
    assert total == 757                                                    # the 757 complete groups of 3.5 over the five cells


def test_T1_real_scout_csvs_V4_literal_result_short_csvs_fail_only_the_99_percent_clause():
    """1.2 V4 on the real Dec-5 scout csvs with a readable receipt (30 csvs, 20 of them in fixture clock_scout.csv): 19 pass; the
    11 that fail (4 of them among the fixture cells) fail ONLY on the clause 'at least 99 percent of rows timestamped', because
    the 3 to 9 leading rows without a timestamp (1.1) weigh more than 1 percent in a csv of under 110 rows. Under the literal
    rule they get the receipt-linear map K2 (reported as a spec observation: the clause is length dependent)."""
    if not SCOUT_DIR.is_dir():
        pytest.skip('scout raw directory missing')
    fixture = {r['cell'] for r in read_csv('clock_scout.csv')}
    seen_ok, failing = 0, {}
    for csv_path in sorted(SCOUT_DIR.glob('*.wav.timing.csv')):
        stem = csv_path.name[:-len('.wav.timing.csv')]
        receipt = cl.load_receipt(SCOUT_DIR / f'{stem}.wav.json')
        rows = clk.read_timing_csv(str(csv_path))
        if not receipt or not rows:
            continue
        ok, reasons = clk.validate_timing_rows(rows, receipt['sample_pairs'])
        if ok:
            seen_ok += 1
        else:
            failing[stem] = (reasons, len(rows), sum(1 for r in rows if r[2] is None))
    assert len(fixture) == 22 and len(fixture & set(failing)) == 4
    assert len(failing) == 11 and seen_ok == 19
    for stem, (reasons, n_rows, n_unstamped) in failing.items():
        assert reasons == ['timestamped_below_99_percent'] and n_rows < 110 and 3 <= n_unstamped <= 9
        assert 100 * n_unstamped > n_rows                                              # more than 1 percent of the rows
        receipt = cl.load_receipt(SCOUT_DIR / f'{stem}.wav.json')
        sel = clk.select_clock_map(receipt=receipt, rows=clk.read_timing_csv(str(SCOUT_DIR / f'{stem}.wav.timing.csv')),
                                   stamp=stem.rsplit('-', 1)[1], wav_sample_pairs=receipt['sample_pairs'])
        assert sel.clock.tier == 'K2' and sel.flags == ['csv_unusable']
