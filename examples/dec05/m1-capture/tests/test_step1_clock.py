"""ANALYSIS-SPEC 6.8: T1 (clock map), T3 (counter clock and windows), T19 (edge windows, the S7 tail and the guard gaps).

Expected values come from the spec text, from the committed fixtures (results/spec-evidence/analysis) or from an independent
computation in the test (exact rationals, a float formula, a brute-force loop), never from m1lib's own output."""
import csv
import math
from fractions import Fraction

import numpy as np
import pytest

import helpers as H
from conftest import FIXTURES, REPO, SCOUT_DIR
from m1lib import cells as cl
from m1lib import clock as clk
from m1lib.constants import BREAK_NS


# ================================================================================================================= T1

def _k1_errors(k1, truth, base_ns, rows, extra=0):
    """map(s) - truth(s) in ns over every packet start and every 977th sample (an integer-ns map against a float truth)."""
    samples = sorted({r[0] for r in rows} | set(range(0, k1.sample_pairs, 977)) | {k1.sample_pairs - 1})
    got = k1.map_many(np.array(samples, dtype=np.int64)) - base_ns
    return samples, got - np.array([truth(s) for s in samples])


def test_T1_k1_linear_level_with_10us_noise():
    rows, truth, _step, base = H.synth_rows(57_600_000)
    ok, reasons = clk.validate_timing_rows(rows, 57_600_000)
    assert ok, reasons
    k1 = clk.MapK1.from_rows(rows, 57_600_000)
    assert len(k1.segments) == 1 and k1.breaks == []
    assert k1.anchor_count() == 301                      # 1.5: 301 anchors per 1200 s without breaks
    _s, err = _k1_errors(k1, truth, base, rows)
    assert np.abs(err).max() < 50_000                    # T1 pass: K1 error below 50 us
    # the end anchors take a ONE-SIDED 2 s median (half a window) on a clock that drifts by 12 ppm, so their level is that of a
    # point 1 s inside: a bias of about 12 us there and nowhere else; the interior is limited by the 10 us scatter of the medians
    assert np.abs(err).max() < 15_000
    interior = err[(np.array(_s) > 200_000) & (np.array(_s) < 57_400_000)]
    assert np.abs(interior).max() < 3_000
    rows0, truth0, _s0, base0 = H.synth_rows(57_600_000, ppm=0.0)
    _s2, err0 = _k1_errors(clk.MapK1.from_rows(rows0, 57_600_000), truth0, base0, rows0)
    assert np.abs(err0).max() < 5_000                    # a steady clock: the medians leave a couple of us (spec: 1.1 us)
    # the map is the integer formula of 1.5: nominal sample time plus the interpolated level
    assert k1.map(0) == (0 * 10 ** 9 // 48000) + k1.segments[0].ls[0]


def test_T1_k1_5ms_step_gives_break_at_the_step_and_tiles_the_wav():
    n = 57_600_000
    rows, truth, step_sample, base = H.synth_rows(n, step_ns=5_000_000)
    k1 = clk.MapK1.from_rows(rows, n)
    assert len(k1.segments) == 2
    assert [b[0] for b in k1.breaks] == [step_sample]    # the break is found at the step
    assert abs(k1.breaks[0][1] - 5_000_000) < 50_000
    a0, b0, a1, b1 = k1.segments[0].a, k1.segments[0].b, k1.segments[1].a, k1.segments[1].b
    assert (a0, b0, a1, b1) == (0, step_sample, step_sample, n)          # the segments tile the wav
    _s, err = _k1_errors(k1, truth, base, rows)
    assert np.abs(err).max() < 50_000                    # error below 50 us on BOTH sides of the step
    samples = np.array(_s)
    assert np.abs(err[samples < step_sample]).max() < 50_000 and np.abs(err[samples >= step_sample]).max() < 50_000
    # time gap (or overlap) between M_0(b_0) and M_1(b_0) is the step: "break gap" is a time notion, not a sample gap
    spans = k1.spans()
    assert abs((spans[1][0] - spans[0][1]) - 5_000_000) < 50_000


def test_T1_step_and_five_untimestamped_first_rows_two_segments_tile_error_small():
    n = 57_600_000                                        # the 1200 s cell of 1.5
    rows, truth, step_sample, base = H.synth_rows(n, step_ns=5_000_000, untimestamped_first=5)
    ok, reasons = clk.validate_timing_rows(rows, n)
    assert ok, reasons                                    # 5 of 180000 rows untimestamped: well above 99 percent
    k1 = clk.MapK1.from_rows(rows, n)
    assert len(k1.segments) == 2 and k1.segments[0].a == 0 and k1.segments[-1].b == n
    _s, err = _k1_errors(k1, truth, base, rows)
    assert np.abs(err).max() < 50_000
    first_stamped = rows[5][0]
    # samples before the first timestamped packet are placed by constant extrapolation of the first anchor's level
    pre = k1.map_many(np.arange(0, first_stamped, 100, dtype=np.int64)) - base
    pre_truth = np.array([truth(s) for s in range(0, first_stamped, 100)])
    assert np.abs(pre - pre_truth).max() < 50_000


@pytest.mark.parametrize('step,expect_break', [(BREAK_NS, False), (BREAK_NS + 1, True), (-BREAK_NS - 1, True), (-BREAK_NS, False)])
def test_T1_break_threshold_is_strictly_greater_than_1ms(step, expect_break):
    # a noise-free csv: the level step between two consecutive timestamped packets is exactly `step` ns
    rows = []
    s = 0
    for i in range(400):
        n = (360, 360, 240)[i % 3]
        t = 1_796_000_000_000_000_000 + s * 10 ** 9 // 48000 + (step if i >= 200 else 0)
        rows.append((s, n, t))
        s += n
    k1 = clk.MapK1.from_rows(rows, s)
    assert (len(k1.segments) == 2) == expect_break


def test_T1_break_threshold_is_literally_1_ms_and_a_1p5_ms_step_is_a_break():
    """The tests above take BREAK_NS from m1lib, so they would follow a changed constant; this one states the 1 ms of 1.5 itself."""
    assert BREAK_NS == 1_000_000
    n = 57_600_000
    rows, _t, step_sample, _b = H.synth_rows(n, step_ns=1_500_000)
    k1 = clk.MapK1.from_rows(rows, n)
    assert [b[0] for b in k1.breaks] == [step_sample]
    rows, _t, step_sample, _b = H.synth_rows(n, step_ns=900_000)                     # 0.9 ms (+- noise 10 us): below 1 ms, no break
    assert clk.MapK1.from_rows(rows, n).breaks == []


def test_T1_k2_equals_float_slope_map_to_1us_and_exact_integer_formula():
    fs, fns, ls_, lns = 2880, 1_796_421_660_503_163_604, 57_599_760, 1_796_422_860_437_443_745      # receipt of 2.9
    k2 = clk.MapK2(fs, fns, ls_, lns, 57_600_000)
    rng = np.random.default_rng(7)
    samples = np.concatenate([rng.integers(0, 57_600_001, 2000), [0, fs, ls_, 57_600_000]]).astype(np.int64)
    slope = (lns - fns) / (ls_ - fs)
    for s in samples[:200]:
        exact = fns + math.floor(Fraction((int(s) - fs) * (lns - fns), ls_ - fs))   # exact rationals, floor
        assert k2.map(int(s)) == exact
        assert abs(k2.map(int(s)) - (fns + (int(s) - fs) * slope)) < 1000         # float-slope map to 1 us
    got = k2.map_many(samples)
    assert [int(v) for v in got] == [k2.map(int(s)) for s in samples]
    # the 2.9 worked example: M(1733120) of the receipt-linear map
    assert k2.map(1_733_120) == 1_796_421_696_549_808_645


def test_T1_k2_overflow_regression_6e11_ns_times_2_9e7_samples():
    # (s - first_s) * (last_ns - first_ns) reaches 1.7e19 here: int64 limit is 9.2e18 (the spurious 640 s error of 0.3)
    fs, fns = 0, 1_796_000_000_000_000_000
    ls_, lns = 29_000_000, fns + 604_166_666_667
    s = np.array([29_000_000, 28_999_999, 14_500_000, 1], dtype=np.int64)
    naive = (s - fs) * np.int64(lns - fns) // np.int64(ls_ - fs) + fns             # numpy int64: wraps silently
    exact = [fns + math.floor(Fraction(int(x) * (lns - fns), ls_ - fs)) for x in s]
    assert (29_000_000 * (lns - fns)) > 2 ** 63                                     # the product really exceeds int64
    assert abs(int(naive[0]) - exact[0]) > 10 ** 9                                  # and the naive form is wrong by seconds
    k2 = clk.MapK2(fs, fns, ls_, lns, ls_)
    assert [k2.map(int(x)) for x in s] == exact
    assert [int(v) for v in k2.map_many(s)] == exact
    slope = (lns - fns) / (ls_ - fs)
    assert abs(k2.map(29_000_000) - (fns + 29_000_000 * slope)) < 1000


def test_T1_anchor_levels_use_the_lower_median_and_nearest_packet_tie_rule():
    base = 1_796_000_000_000_000_000
    # two packets 360 samples apart both inside the 2 s window of anchor f_0: n = 2, the LOWER median is the smaller level
    lo, hi = 1000, 1700
    rows = [(0, 360, base + 0 + lo), (360, 360, base + 360 * 10 ** 9 // 48000 + hi)]
    k1 = clk.MapK1.from_rows(rows, 720)
    assert k1.segments[0].xs == [0, 360]
    # levels are t - nominal(s) = base + lo and base + hi; every anchor window holds both packets: lower median = base + lo
    assert k1.segments[0].ls == [base + lo, base + lo]
    assert k1.map(0) == base + lo and k1.map(360) == 360 * 10 ** 9 // 48000 + base + lo
    # three packets: the median is the middle one
    rows3 = [(0, 360, base + 5), (360, 360, base + 360 * 10 ** 9 // 48000 + 9), (720, 240, base + 720 * 10 ** 9 // 48000 + 7)]
    assert clk.MapK1.from_rows(rows3, 960).segments[0].ls[0] == base + 7
    # no packet within +-96000 samples of the interior anchor 192000: the single nearest packet, tie -> smaller sample
    a, b = 92_000, 292_000
    rows = [(a, 360, base + a * 10 ** 9 // 48000 + 111), (b, 360, base + b * 10 ** 9 // 48000 + 999)]
    k1 = clk.MapK1.from_rows(rows, 300_000)
    seg = k1.segments[0]
    assert seg.xs == [a, 192_000, b]
    base_l = lambda off: base + off
    assert seg.ls == [base_l(111), base_l(111), base_l(999)]                         # anchor 192000: tie 100000/100000 -> a
    # one sample closer to b: b is now the single nearest packet
    rows = [(a, 360, base + a * 10 ** 9 // 48000 + 111), (b - 2, 360, base + (b - 2) * 10 ** 9 // 48000 + 999)]
    seg = clk.MapK1.from_rows(rows, 300_000).segments[0]
    assert seg.ls[1] == base + 999


@pytest.mark.parametrize('l1,l2,l3', [(1000, 3000, 2000), (3000, 1000, 2000)])
def test_T1_anchor_median_window_includes_packets_exactly_96000_samples_away(l1, l2, l3):
    """1.5: the anchor level is the lower median over the packets with abs(s - x) <= MEDIAN_HALF_SAMPLES (inclusive). The packets
    at x - 96000 (level l1) and x + 96000 (level l2) sit exactly on the boundary; in each of the two orders a window that dropped
    its left or its right end would move the median (to 1000 for the first order or the second respectively)."""
    base = 1_796_000_000_000_000_000
    n = lambda s: s * 10 ** 9 // 48000
    rows = [(0, 360, base + n(0) + 50), (96_000, 360, base + n(96_000) + l1), (192_000, 360, base + n(192_000) + l3),
            (288_000, 360, base + n(288_000) + l2), (384_000, 360, base + n(384_000) + 50)]
    seg = clk.MapK1.from_rows(rows, 400_000).segments[0]
    assert seg.xs == [0, 192_000, 384_000]
    assert seg.ls[1] == base + sorted([l1, l2, l3])[1]          # all three packets are inside abs(s - x) <= 96000
    # one sample further out and a packet leaves the window: the median of the remaining two (lower) is the smaller level
    rows = [(0, 360, base + n(0) + 50), (95_999, 360, base + n(95_999) + 3000), (192_000, 360, base + n(192_000) + 2000),
            (288_001, 360, base + n(288_001) + 1000), (384_000, 360, base + n(384_000) + 50)]
    assert clk.MapK1.from_rows(rows, 400_000).segments[0].ls[1] == base + 2000          # only the packet on x itself is inside


def test_T1_anchors_are_the_multiples_strictly_between_the_first_and_the_last_packet_of_a_segment():
    """1.5: the anchors are f_j, the multiples of ANCHOR_SAMPLES strictly between f_j and e_j, and e_j: no duplicate anchor when the
    last (or the first) packet of the segment sits on a multiple."""
    base = 1_796_000_000_000_000_000
    n = lambda s: s * 10 ** 9 // 48000
    rows = [(s, 360, base + n(s) + 100) for s in (0, 100_000, 192_000, 300_000, 384_000)]
    assert clk.MapK1.from_rows(rows, 390_000).segments[0].xs == [0, 192_000, 384_000]            # last packet on 2 x 192000
    rows = [(s, 360, base + n(s) + 100) for s in (192_000, 250_000, 384_000, 420_000)]            # first packet on a multiple
    assert clk.MapK1.from_rows(rows, 430_000).segments[0].xs == [192_000, 384_000, 420_000]
    rows = [(s, 360, base + n(s) + 100) for s in (10, 100_000, 192_001)]                          # multiple 192000 below the last packet
    assert clk.MapK1.from_rows(rows, 200_000).segments[0].xs == [10, 192_000, 192_001]
    rows = [(s, 360, base + n(s) + 100) for s in (10, 100_000, 191_999)]                          # last packet below the multiple
    assert clk.MapK1.from_rows(rows, 200_000).segments[0].xs == [10, 191_999]


def test_T1_map_many_equals_scalar_map_on_a_two_segment_map():
    n = 5_000_000
    rows, _truth, _s, _b = H.synth_rows(n, step_ns=3_000_000)
    k1 = clk.MapK1.from_rows(rows, n)
    rng = np.random.default_rng(3)
    s = np.concatenate([rng.integers(0, n + 1, 500), [0, n, k1.segments[1].a - 1, k1.segments[1].a]]).astype(np.int64)
    assert [int(v) for v in k1.map_many(s)] == [k1.map(int(x)) for x in s]
    with pytest.raises(clk.ClockMapError):
        k1.map(n + 1)


def test_T1_scout_csvs_k1_minus_k2_reproduces_fixture_clock_scout_csv():
    """The 22 scout csvs of fixture clock_scout.csv (development data under work/m1-scout): rows, timestamped rows, no break, the
    largest step against nominal, and K1 minus K2 min and max in us over the timestamped packets, to the fixture's 0.1 us."""
    if not (SCOUT_DIR / 'edo-3205-r1-20261205T180056Z.wav.timing.csv').is_file():
        pytest.skip('scout cells not present')
    with open(FIXTURES / 'clock_scout.csv', newline='') as fh:
        fixture = list(csv.DictReader(fh))
    assert len(fixture) == 22
    for row in fixture:
        stem = row['cell']
        rows = clk.read_timing_csv(SCOUT_DIR / f'{stem}.wav.timing.csv')
        pts = [(s, t) for s, _n, t in rows if t is not None]
        assert (len(rows), len(pts)) == (int(row['csv_rows']), int(row['timestamped_rows']))
        total = rows[-1][0] + rows[-1][1]
        k1 = clk.MapK1.from_rows(rows, total)
        assert len(k1.segments) == 1 and int(row['breaks_found']) == 0
        levels = np.array([t - (s * 10 ** 9 // 48000) for s, t in pts], dtype=np.int64)
        step = np.abs(np.diff(levels)).max() / 1000 if len(levels) > 1 else 0.0
        assert round(float(step), 1) == float(row['max_abs_step_minus_nominal_us'])
        receipt = cl.load_receipt(SCOUT_DIR / f'{stem}.wav.json')
        assert (receipt is not None) == bool(int(row['receipt_readable']))
        if receipt is None:
            assert row['K1_minus_K2_min_us'] == '' and row['K1_minus_K2_max_us'] == ''
            continue
        k2 = clk.MapK2.from_receipt(receipt)
        s = np.array([p[0] for p in pts], dtype=np.int64)
        d = (k1.map_many(s) - k2.map_many(s)) / 1000.0
        assert round(float(d.min()), 1) == float(row['K1_minus_K2_min_us'])
        assert round(float(d.max()), 1) == float(row['K1_minus_K2_max_us'])
        assert float(np.abs(d).max()) < 30.0              # "K1 and K2 differ by less than 30 us on every scout csv"


# ---------------------------------------------------------------------------- refusals of 1.2 (V4) and 1.5 (tiers)

def _rows_ok(n=100_000):
    rows, _t, _s, _b = H.synth_rows(n, noise_us=2.0)
    return rows


def _receipt(n, jump=19459, first=None, last=None):
    return {'sample_pairs': n, 'max_abs_timestamp_jump_ns': jump, 'sample_rate_hz': 48000,
            'first_timestamp_sample_and_unix_ns': first or [1920, 1_796_000_000_040_000_000],
            'last_timestamp_sample_and_unix_ns': last or [n - 240, 1_796_000_000_000_000_000 + (n - 240) * 10 ** 9 // 48000]}


def test_T1_v4_refusals_each_falls_back_to_the_receipt_linear_map():
    n = 100_000
    good = _rows_ok(n)
    stamp = '20261204T220059Z'
    assert clk.validate_timing_rows(good, n) == (True, [])
    sel = clk.select_clock_map(receipt=_receipt(n), rows=good, stamp=stamp, wav_sample_pairs=n)
    assert sel.clock.tier == 'K1' and sel.flags == []
    gap = [r for i, r in enumerate(good) if i != 10]                                 # a missing row: a sample gap
    short = good[:-1]                                                                # sum(sample_pairs) != receipt
    unstamped = [(s, k, None if i % 50 == 0 else t) for i, (s, k, t) in enumerate(good)]       # 2 percent untimestamped
    # time not increasing inside a segment: packet 100 is split into a 1-sample packet and the rest, whose timestamp is 100 us
    # EARLIER than the 1-sample packet (a level step of -79 us: below the 1 ms break threshold, so no break cuts the segment)
    s100, k100, t100 = good[100]
    back = good[:100] + [(s100, 1, t100), (s100 + 1, k100 - 1, t100 - 100_000)] + good[101:]
    shifted = [(s + 360, k, t) for s, k, t in good]                                  # does not start at sample 0
    cases = {'not_contiguous': gap, 'sum_sample_pairs_mismatch': short, 'timestamped_below_99_percent': unstamped,
             'timestamps_not_increasing_in_segment': back, 'not_contiguous ': shifted}
    for reason, rows in cases.items():
        ok, reasons = clk.validate_timing_rows(rows, n)
        assert not ok and reason.strip() in reasons, (reason, reasons)
        sel = clk.select_clock_map(receipt=_receipt(n), rows=rows, stamp=stamp, wav_sample_pairs=n)
        assert sel.clock.tier == 'K2' and 'csv_unusable' in sel.flags
    assert clk.validate_timing_rows([], n) == (False, ['no_rows'])


def _stamped_rows(n_rows, first_stamped, step=240, base=1_796_000_000_000_000_000):
    return [(i * step, step, (base + (i * step) * 10 ** 9 // 48000) if i >= first_stamped else None) for i in range(n_rows)]


def test_T1_V4_99_percent_boundary_is_inclusive():
    """1.2 V4: at least 99 percent of the rows are timestamped. 99 of 100 passes, 98 of 100 fails."""
    ok, reasons = clk.validate_timing_rows(_stamped_rows(100, 1), 100 * 240)
    assert ok and reasons == []
    ok, reasons = clk.validate_timing_rows(_stamped_rows(100, 2), 100 * 240)
    assert not ok and reasons == ['timestamped_below_99_percent']
    ok, reasons = clk.validate_timing_rows(_stamped_rows(1000, 10), 1000 * 240)               # 990 of 1000
    assert ok and reasons == []
    ok, reasons = clk.validate_timing_rows(_stamped_rows(1000, 11), 1000 * 240)               # 989 of 1000
    assert not ok and reasons == ['timestamped_below_99_percent']


def test_T1_V4_equal_timestamps_in_one_segment_are_not_strictly_increasing():
    base = 1_796_000_000_000_000_000
    rows = [(0, 1, base), (1, 1, base + 20833), (2, 1, base + 20833), (3, 1, base + 62499)]     # packet 3 repeats packet 2's time
    ok, reasons = clk.validate_timing_rows(rows, 4)
    assert not ok and reasons == ['timestamps_not_increasing_in_segment']
    rows = [(0, 1, base), (1, 1, base + 20833), (2, 1, base + 20834), (3, 1, base + 62499)]     # strictly increasing by 1 ns: fine
    assert clk.validate_timing_rows(rows, 4) == (True, [])


def test_T1_receipt_with_a_clock_jump_and_no_csv_has_no_map_only_tier_a3():
    n = 100_000
    sel = clk.select_clock_map(receipt=_receipt(n, jump=BREAK_NS), rows=None, stamp='20261204T220059Z', wav_sample_pairs=n)
    assert sel.clock is None and sel.flags == ['clock_break_no_csv']
    with pytest.raises(clk.ClockMapError):
        clk.MapK2.from_receipt(_receipt(n, jump=BREAK_NS))
    assert clk.MapK2.from_receipt(_receipt(n, jump=BREAK_NS - 1)).tier == 'K2'     # strictly below the break threshold
    # a csv that fails V4 together with a jumpy receipt: no map either
    bad = _rows_ok(n)[:-1]
    sel = clk.select_clock_map(receipt=_receipt(n, jump=5_000_000), rows=bad, stamp='20261204T220059Z', wav_sample_pairs=n)
    assert sel.clock is None and sel.flags == ['csv_unusable', 'clock_break_no_csv']


def test_T1_no_receipt_cell_gets_k3_from_the_stamp_and_never_arrival():
    n = 48000 * 100
    sel = clk.select_clock_map(receipt=None, rows=_rows_ok(1000), stamp='20261205T180209Z', wav_sample_pairs=n)
    assert sel.clock.tier == 'K3' and not sel.clock.usable_for_arrival and sel.flags == ['no_receipt']
    start = clk.utc_to_ms('2026-12-05T18:02:09Z') * 10 ** 6
    assert sel.clock.spans() == [(start, start + 100 * 10 ** 9)]                    # stamp, nominal rate, wav length
    assert clk.stamp_to_ns('20261205T180209Z') == start
    assert clk.select_clock_map(receipt={}, rows=None, stamp='20261205T180209Z', wav_sample_pairs=n).clock.tier == 'K3'


# ================================================================================================================= T3

def test_T3_constants_table_of_0_2_is_literal():
    """0.2: the constants table is normative. The values are written out here, not imported from the module under test twice."""
    from fractions import Fraction
    from m1lib import constants as K
    table = {'T_REF_MS': 1795934381232, 'C_REF': 44000000, 'W_MS': 300000, 'D_MS': 4000, 'LAMBDA_MS': 0,
             'LAMBDA_SENS_MS': (0, 500, 1000), 'S1_MS': 150, 'KD_PRIOR_S': 3.72, 'KD_MIN_UNITS': 20, 'KD_BAND_S': 0.40,
             'SPREAD_MAX_S': 0.10, 'OUTLIER_S': 0.25, 'BREAK_NS': 1000000, 'ANCHOR_SAMPLES': 192000,
             'MEDIAN_HALF_SAMPLES': 96000, 'COVER_LEAD_S': 0.8, 'COVER_TAIL_S': 0.8, 'CELL_WALL_LIMIT_S': 900,
             'BLOCK_WALL_LIMIT_S': 10800, 'GUARD_S': 10, 'IMPLAUSIBLE_SLACK_S': 120}
    for name, value in table.items():
        assert getattr(K, name) == value and type(getattr(K, name)) is type(value), name
    assert K.GROUP_MS == 1200 and K.PHASE_MS == 400 and K.COUNTERS_PER_WINDOW == 250
    # the integer-ns forms are exactly the table values in ns (decimal fractions taken as exact rationals, no float rounding)
    ns = lambda x: int(Fraction(str(x)) * 10 ** 9)
    assert K.D_NS == K.D_MS * 10 ** 6 == 4_000_000_000 and K.S1_NS == 150_000_000
    assert K.KD_PRIOR_NS == ns(3.72) == 3_720_000_000 and K.OUTLIER_NS == ns(0.25) == 250_000_000
    assert K.COVER_LEAD_NS == ns(0.8) == 800_000_000 and K.COVER_TAIL_NS == ns(0.8) == 800_000_000
    assert K.IMPLAUSIBLE_SLACK_NS == 120 * 10 ** 9
    assert K.SAMPLE_RATE_HZ == 48000 and K.WAV_HEADER_BYTES == 44 and K.DU_BYTES == 716 and K.RECORD_BYTES == 732


def test_T3_counter_clock_integer_ms_known_values():
    assert clk.counter_time_ms(44_000_000) == 1_795_934_381_232                      # T_REF_MS
    assert clk.counter_time_ms(44_406_093) == 1_796_421_692_832                      # 2.9: 2026-12-04T22:01:32.832Z
    assert clk.counter_time_ns(44_406_093) == 1_796_421_692_832_000_000
    assert clk.unit_air_ns(44_406_093, 2) == (1_796_421_692_832 + 800) * 10 ** 6
    assert clk.utc_to_ms('2026-12-04T22:00:00Z') == 1_796_421_600_000                # window start of 2.9
    assert clk.window_index(44_406_093) * 300_000 == 1_796_421_600_000


def test_T3_residues_are_exactly_the_250_values_432_plus_1200j():
    expected = {432 + 1200 * j for j in range(250)}
    assert min(expected) == 432 and max(expected) == 299_232                            # fixture window_arithmetic.json
    fx = H.fixture_json('window_arithmetic.json')
    assert (fx['window_residues_ms_first'], fx['window_residues_ms_last']) == (432, 299_232)
    rng = np.random.default_rng(0)
    counters = list(range(44_406_016, 44_406_016 + 1000)) + rng.integers(43_000_000, 46_000_000, 20_000).tolist()
    residues = {clk.counter_time_ms(c) % 300_000 for c in counters}
    assert residues == expected


def test_T3_250_counters_per_window_and_known_example_windows():
    fx = H.fixture_json('window_arithmetic.json')
    for start, ex in fx['example_windows'].items():
        w = int(start) // 300_000
        cs = list(clk.window_counters(w))
        assert len(cs) == 250 == fx['counters_per_window']
        assert (cs[0], cs[-1]) == (ex['first_counter'], ex['last_counter'])
        assert (clk.counter_time_ms(cs[0]), clk.counter_time_ms(cs[-1])) == (ex['first_T_ms'], ex['last_T_ms'])
        assert all(clk.window_index(c) == w for c in cs)
        assert clk.window_index(cs[0] - 1) == w - 1 and clk.window_index(cs[-1] + 1) == w + 1
    # consecutive windows tile the counter axis with no gap and no overlap
    for w in range(5_988_072, 5_988_090):
        assert list(clk.window_counters(w + 1))[0] == list(clk.window_counters(w))[-1] + 1


def test_T3_window_of_a_counter_equals_the_float_rule():
    # the float rule of mode_mix: floor((1795934381.232 + (c - 44e6) * 1.2) / 300), on every counter of a long range
    c = np.arange(43_900_000, 46_100_000, dtype=np.int64)
    float_rule = np.floor((1795934381.232 + (c - 44_000_000) * 1.2) / 300.0).astype(np.int64)
    ours = np.array([clk.window_index(int(x)) for x in c[::7]])
    assert np.array_equal(ours, float_rule[::7])
    # and exactly at the boundaries (first and last counter of each window), where a float error would show
    for w in range(5_980_000, 5_980_400):
        cs = list(clk.window_counters(w))
        for x in (cs[0], cs[-1]):
            assert clk.window_index(x) == w == int(math.floor((1795934381.232 + (x - 44e6) * 1.2) / 300.0))


def test_T3_utc_and_stamp_parsing_refuses_malformed_text():
    for bad in ('2026-12-04 22:00:00Z', '2026-12-04T22:00:00', '20261204T220000', ''):
        with pytest.raises(ValueError):
            clk.utc_to_ms(bad)
    with pytest.raises(ValueError):
        clk.stamp_to_ns('2026-12-04T22:00:00Z')


# ================================================================================================================ T19

def test_T19_block_windows_72_per_6h_and_edge_windows_for_an_unaligned_span():
    b0 = clk.utc_to_ms('2026-12-04T20:00:00Z')
    ws = clk.block_windows(b0, b0 + 6 * 3600 * 1000)
    assert len(ws) == 72 and not any(w.edge for w in ws)
    assert ws[0].start_ms == b0 and ws[-1].end_ms == b0 + 6 * 3600 * 1000
    # unaligned span: the partly covered first and last windows are EDGE windows, the others are not
    b0, b1 = clk.utc_to_ms('2026-12-04T22:02:30Z'), clk.utc_to_ms('2026-12-04T22:17:30Z')
    ws = clk.block_windows(b0, b1)
    assert [(w.start_ms // 1000 % 3600, w.edge) for w in ws] == [(0, True), (300, False), (600, False), (900, True)]
    assert [w.index for w in clk.non_edge(ws)] == [ws[1].index, ws[2].index]
    # a span that starts exactly on a window boundary and ends one ms later has an edge window at the end only
    ws = clk.block_windows(1_796_421_600_000, 1_796_421_900_001)
    assert [w.edge for w in ws] == [False, True]
    with pytest.raises(ValueError):
        clk.block_windows(5, 5)
    # every window has its 250 counters; groups.csv has all of them including the edge windows
    assert len(clk.block_counters(ws)) == 500


def _music_units(window_index, mode_byte):
    mm = clk._mode_mix()
    units = {}
    for c in clk.window_counters(window_index):
        for p in range(3):
            du = np.zeros(716, np.uint8)
            du[mm.POS] = mode_byte
            units[(c, p)] = du
    return units


def test_T19_edge_windows_are_labelled_but_never_passed_to_programmes(monkeypatch):
    import importlib
    mm = clk._mode_mix()
    b0, b1 = clk.utc_to_ms('2026-12-04T22:02:30Z'), clk.utc_to_ms('2026-12-04T22:17:30Z')
    ws = clk.block_windows(b0, b1)                       # 22:00 edge, 22:05, 22:10, 22:15 edge
    HQ, SPEECH = 0xF8, 0x60
    units = {}
    for w, byte in zip(ws, (HQ, HQ, SPEECH, HQ)):         # music at both edges and at 22:05, speech at 22:10
        units.update(_music_units(w.index, byte))
    rows, outside = clk.label_rows(units, ws)
    assert outside == 0 and len(rows) == 4                # a row is generated for EVERY window of the block, edge included
    assert [r['label'] for r in rows] == ['music-HQ-heavy', 'music-HQ-heavy', 'speech', 'music-HQ-heavy']
    assert [r['edge'] for r in rows] == [True, False, False, True]
    assert all(r['words'] == 15000 for r in rows)
    # the independent expectation: the same rows WITHOUT the edge windows give no programme (one music window only) ...
    assert mm.programmes([r for r in rows if not r['edge']], 300) == []
    assert clk.programmes_non_edge(rows) == []
    # ... whereas passing the edge window would have started a programme at 22:00:00 (what the rule exists to prevent)
    all_rows = mm.programmes(rows, 300)
    assert len(all_rows) == 1 and all_rows[0]['start_utc'] == '2026-12-04T22:00:00Z' and all_rows[0]['windows'] == 2
    # spy: the list handed to mode_mix.programmes contains no edge row
    seen = []
    real = mm.programmes
    monkeypatch.setattr(mm, 'programmes', lambda r, s, *a, **k: seen.append(list(r)) or real(r, s, *a, **k))
    clk.programmes_non_edge(rows)
    assert len(seen) == 1 and [r['start_epoch'] % 3600 for r in seen[0]] == [300, 600]
    assert not any(r.get('edge') for r in seen[0])


def test_T19_interior_music_programme_excludes_the_adjacent_edge_windows():
    b0, b1 = clk.utc_to_ms('2026-12-04T22:02:30Z'), clk.utc_to_ms('2026-12-04T22:27:30Z')
    ws = clk.block_windows(b0, b1)                       # 22:00e 22:05 22:10 22:15 22:20 22:25e
    units = {}
    for w in ws:
        units.update(_music_units(w.index, 0xF8))        # music everywhere, edges included
    rows, _ = clk.label_rows(units, ws)
    progs = clk.programmes_non_edge(rows)
    assert len(progs) == 1                                # one programme over the four interior windows, not six
    assert progs[0]['start_utc'] == '2026-12-04T22:05:00Z' and progs[0]['windows'] == 4 and progs[0]['minutes'] == 20.0


def test_T19_window_without_units_gets_words_0_and_too_few_words_and_outside_units_are_not_labelled():
    ws = clk.block_windows(1_796_421_600_000, 1_796_421_600_000 + 900_000)       # three windows 22:00, 22:05, 22:10
    units = _music_units(ws[1].index, 0x60)
    units.update(_music_units(ws[2].index + 5, 0x60))                            # a window that is NOT in the block
    rows, outside = clk.label_rows(units, ws)
    assert outside == 1
    assert [r['words'] for r in rows] == [0, 15000, 0]
    assert [r['label'] for r in rows] == ['too-few-words', 'speech', 'too-few-words']
    empty, full = rows[0], rows[1]
    assert set(empty) == set(full)                       # same fields as a populated mode_mix row (plus edge)
    assert empty['transform_share'] is None and empty['start_utc'] == '2026-12-04T22:00:00Z'
    assert empty['start_epoch'] == 1_796_421_600 and [r['edge'] for r in rows] == [False] * 3


def _tail_count(window_start_ms, end_ns, kd_s):
    """Brute force over floats and rationals: counters of the window with T(c) + Kd + 0.8 s > end of the recorded span."""
    first = -((-(window_start_ms - 1_795_934_381_232)) // 1200) + 44_000_000
    count = 0
    for c in range(first, first + 250):
        t = Fraction(1_795_934_381_232 + 1200 * (c - 44_000_000), 1000)
        if t + Fraction(kd_s).limit_denominator(10 ** 6) + Fraction(8, 10) > Fraction(end_ns, 10 ** 9):
            count += 1
    return count


def test_T19_s7_tail_of_the_last_window_reproduces_fixture_window_arithmetic():
    fx = H.fixture_json('window_arithmetic.json')['last_window_tail']
    b1_ms = fx['block_end_ms']
    last = b1_ms // 300_000 - 1
    counters = np.array(list(clk.window_counters(last)))
    for name, case in fx['cases'].items():
        end_offset_s = case.get('end_offset_s', -10)                                 # recorder end relative to B1
        end_ns = b1_ms * 10 ** 6 + end_offset_s * 10 ** 9
        kd_ns = int(round(case['kd_s'] * 10 ** 9))
        cell = clk.CoverageCell('last', [(0, end_ns)], kd_ns)
        s7 = int((~clk.covered_mask(counters, [cell])).sum())
        assert s7 == case['S7_counters'], name
        assert s7 == _tail_count(last * 300_000, end_ns, case['kd_s']), name         # independent brute force
        assert sum(not clk.covered(int(c), [cell]) for c in counters) == s7          # scalar and vector forms agree
    # the stated range: recorder ending 8 to 10 s before B1 gives 10 to 12 groups, 4.0 to 4.8 percent of the window
    by_end = {off: int((~clk.covered_mask(counters, [clk.CoverageCell('x', [(0, b1_ms * 10 ** 6 + off * 10 ** 9)], 3_720_000_000)])).sum())
              for off in (-10, -9, -8)}
    assert by_end[-10] == 12 and by_end[-8] == 10 and 9 <= by_end[-9] <= 12
    assert (100 * 10 / 250, 100 * 12 / 250) == (4.0, 4.8)
    assert fx['premise_old_spec_recorder_ends_at_B1'] == 4                           # the revision-1 figure assumed reception to B1


def test_T19_interior_guard_gaps_reproduce_fixture_9_to_13_counters_per_boundary():
    fx = H.fixture_json('window_arithmetic.json')['interior_boundary_gap']['counters_per_boundary_range']
    kd_ns = 3_720_000_000
    cases = {'guard10_start0': (10, 0), 'guard10_start3': (10, 3), 'guard8_start0': (8, 0)}
    counters = np.arange(44_406_000, 44_407_600)
    t_ns = np.array([clk.counter_time_ns(int(c)) for c in counters], dtype=np.int64)
    for name, (guard, start) in cases.items():
        counts = []
        for k in range(48):                              # 48 positions of the boundary against the 1.2 s counter lattice
            boundary = (1_796_421_600_000 + 25 * k) * 10 ** 6
            first = clk.CoverageCell('a', [(0, boundary - guard * 10 ** 9)], kd_ns)
            second = clk.CoverageCell('b', [(boundary + start * 10 ** 9, boundary + 10 ** 15)], kd_ns)
            near = (t_ns > boundary - guard * 10 ** 9 - 20 * 10 ** 9) & (t_ns < boundary + start * 10 ** 9 + 20 * 10 ** 9)
            counts.append(int(((~clk.covered_mask(counters, [first, second])) & near).sum()))
        assert (min(counts), max(counts)) == (fx[name]['min'], fx[name]['max']), name
    # cross-check one position by hand: the S7 counters are the lattice points in the open interval
    # (E1 - Kd - 0.8 s, S2 - Kd + 0.8 s), whose length is gap + 1.6 s = 11.6 s = 9.67 counters for guard 10 s, start 0 s
    assert 9 <= math.floor(11.6 / 1.2) <= 10 <= math.ceil(11.6 / 1.2)


def test_T19_covered_needs_the_whole_test_interval_inside_one_segment_and_boundaries_admit():
    kd = 3_720_000_000
    c = 44_406_100
    t = clk.counter_time_ns(c)
    lo, hi = t + kd - 800_000_000, t + kd + 800_000_000
    assert clk.covered(c, [clk.CoverageCell('x', [(lo, hi)], kd)])                      # equality admits at both ends
    assert not clk.covered(c, [clk.CoverageCell('x', [(lo + 1, hi)], kd)])             # lead short by 1 ns
    assert not clk.covered(c, [clk.CoverageCell('x', [(lo, hi - 1)], kd)])             # tail short by 1 ns
    # two segments with a 2 ms time gap in the middle of the test interval: the union covers it, ONE segment does not
    mid = (lo + hi) // 2
    split = clk.CoverageCell('x', [(lo - 10 ** 9, mid), (mid + 2_000_000, hi + 10 ** 9)], kd)
    assert not clk.covered(c, [split])
    assert clk.covered(c, [clk.CoverageCell('x', [(lo - 10 ** 9, hi + 10 ** 9)], kd)])
    # another cell may cover what the first does not; a cell without spans (no usable map) covers nothing
    assert clk.covered(c, [split, clk.CoverageCell('y', [(lo, hi)], kd)])
    assert not clk.covered(c, [clk.CoverageCell('z', [], kd)]) and not clk.covered(c, [])
    # Kd moves the test interval: the same span with Kd 0.5 s larger no longer covers (tail short)
    assert not clk.covered(c, [clk.CoverageCell('x', [(lo, hi)], kd + 500_000_000)])


def test_T19_covered_mask_is_the_vector_form_of_covered_with_the_same_integer_boundaries():
    kd = 3_720_000_000
    c = 44_406_100
    t = clk.counter_time_ns(c)
    lo, hi = t + kd - 800_000_000, t + kd + 800_000_000
    cases = [((lo, hi), True), ((lo + 1, hi), False), ((lo, hi - 1), False), ((lo - 1, hi + 1), True), ((lo, hi + 5), True)]
    for span, want in cases:
        cell = clk.CoverageCell('x', [span], kd)
        assert clk.covered(c, [cell]) is want and bool(clk.covered_mask(np.array([c]), [cell])[0]) is want, span
    # random spans and Kd over a run of counters: vector and scalar forms agree everywhere
    rng = np.random.default_rng(2)
    counters = np.arange(44_406_000, 44_406_400)
    for _ in range(25):
        a = int(clk.counter_time_ns(44_406_000)) + int(rng.integers(-5, 200)) * 1_000_000_000 + int(rng.integers(0, 10 ** 9))
        b = a + int(rng.integers(1, 300)) * 1_000_000_000 + int(rng.integers(0, 10 ** 9))
        cell = clk.CoverageCell('x', [(a, b)], int(rng.integers(3_600, 3_800)) * 1_000_000)
        want = np.array([clk.covered(int(x), [cell]) for x in counters])
        assert np.array_equal(clk.covered_mask(counters, [cell]), want)
    assert not clk.covered_mask(counters, []).any()
