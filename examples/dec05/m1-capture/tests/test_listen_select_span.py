"""Step 8a, phase select, part 4: the span origin (LISTEN-SESSION-SPEC 4.1, 7.1 step 2, FC16).

UT21  a programme whose c_start has no admitted unit (the first counter with an admitted unit is later): c_origin is that counter, the stream,
      the FLOOR draws and the E ticks are counted from it, padded groups are counted; a start that has an admitted unit gives c_origin = c_start

The fixtures are span-origin-lead25.json and span-origin-lead4.json (dev0448 counters 43679422..43679640, the first 25 and the first 4 rows
without an admitted unit). What this unit reproduces from them is the counter arithmetic: c_origin, the leading groups without a unit, the
stream lengths of the two conventions (SHIFT from c_origin, PAD back to c_start) and the cut offsets. The sample counts of the fixtures that
need the EVS decoder (window_samples_differing, floor_s_window_samples_differing) are not reproduced here: the render phase is not part of this
unit; what is checked instead is that the draw and the tick that would differ do differ, by arithmetic on the indices.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S  # noqa: E402

from m1lib import listen_dev as D  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402
from m1lib import listen_span as SP  # noqa: E402

LEAD = {25: json.loads((S.FIX_LISTEN / 'span-origin-lead25.json').read_text()), 4: json.loads((S.FIX_LISTEN / 'span-origin-lead4.json').read_text())}
G = 38400


# ----------------------------------------------------------------------------------------------------------------
# the rule on constructed counter sets
# ----------------------------------------------------------------------------------------------------------------
def test_UT21_origin_is_the_first_admitted_counter_at_or_after_c_start():
    admitted = list(range(130, 400)) + list(range(410, 500))
    sp = SP.make_span(c_lo=150, c_hi=449, window_c0s=[300], first_counter=100, last_counter=520, admitted_counters=admitted)
    assert sp.c_start == 125 and sp.c_origin == 130 and sp.leading_groups_without_unit == 5
    assert sp.c_stop == min(449 + 5, 520, 5 + 300 + 7) == 312 and sp.c_last == 312
    assert sp.span_groups == 312 - 130 + 1
    # a start that has an admitted unit: c_origin = c_start
    sp = SP.make_span(150, 449, [300], 100, 520, list(range(125, 400)))
    assert sp.c_start == sp.c_origin == 125 and sp.leading_groups_without_unit == 0
    # the first counter of the block clamps c_start (not c_lo - 25) and counters before c_start are never origins
    sp = SP.make_span(110, 400, [200], 100, 520, [100, 101, 105, 120, 121])
    assert sp.c_start == 100 and sp.c_origin == 100
    sp = SP.make_span(130, 400, [200], 100, 520, [100, 101, 105, 120, 121])
    assert sp.c_start == 105 and sp.c_origin == 105
    # a lost frame inside the span does not move the origin: the stream is written from c_origin through c_last with lost frames in between
    sp = SP.make_span(150, 449, [300], 100, 520, [125, 126, 140, 141, 312])
    assert sp.c_origin == 125 and sp.c_last == 312 and sp.span_groups == 188
    # no admitted unit in [c_start, c_stop]: no span
    assert SP.make_span(150, 449, [300], 100, 520, [10, 20, 600]) is None


def test_UT21_c_stop_takes_the_smallest_of_the_three_bounds():
    adm = list(range(0, 1000))
    assert SP.span_bounds(500, 749, [600], 400, 900) == (475, min(754, 900, 5 + 600 + 7))
    assert SP.span_bounds(500, 749, [742], 400, 900) == (475, 754)                 # c_hi + 5
    assert SP.span_bounds(500, 749, [742], 400, 750) == (475, 750)                 # the last counter of the block
    assert SP.span_bounds(500, 749, [600, 610], 400, 900)[1] == 5 + 610 + 7        # the largest c0 of chosen and pool windows
    with pytest.raises(ValueError):
        SP.span_bounds(500, 749, [], 400, 900)
    assert SP.make_span(500, 749, [600], 400, 900, adm).c_stop == 612


def test_UT21_indices_are_counted_from_the_origin_not_from_c_start():
    sp = SP.Span(c_start=1000, c_stop=1300, c_origin=1004, c_last=1290)
    assert sp.leading_groups_without_unit == 4
    # the cut: a window at c0 is cut at (c0 - c_origin) * 38,400 samples; before the origin there is nothing to cut
    assert SP.cut_start_sample(sp, 1100) == 96 * G and SP.cut_range(sp, 1100) == (96 * G, 96 * G + 307200)
    assert SP.cut_start_sample(sp, 1004) == 0
    with pytest.raises(ValueError):
        SP.cut_start_sample(sp, 1003)
    # the slot index and the E tick of (counter, word) and (counter, phase)
    assert SP.slot_index(sp, 1004, 0) == 0 and SP.slot_index(sp, 1005, 7) == 67
    assert SP.e_tick(sp, 1004, 0) == 0 and SP.e_tick(sp, 1004, 2) == 2 and SP.e_tick(sp, 1010, 1) == 3 * 6 + 1
    # the wrong convention (padding back to c_start) cuts every window 4 * 38,400 samples later and ticks 12 higher
    assert (1100 - sp.c_start) * G - SP.cut_start_sample(sp, 1100) == 4 * G
    assert 3 * (1010 - sp.c_start) + 1 - SP.e_tick(sp, 1010, 1) == 12
    # n of the FLOOR(S) draw: the slots from the origin up to the window end (c0 + 7)
    assert SP.floor_n_slots(sp, 1100) == (1100 + 8 - 1004) * 60


def test_UT21_floor_draw_is_default_rng_of_seed_tag_flo_index_counted_from_the_origin():
    draw = SP.floor_draw(7, 5000)
    assert np.array_equal(draw, np.random.default_rng([20261205, 41, 7]).random(5000))
    assert np.array_equal(SP.floor_draw(7, 100), draw[:100]), 'slot i of the draw is slot i of the stream (prefix property)'
    assert not np.array_equal(SP.floor_draw(8, 100), draw[:100])
    keep = np.ones(5000, bool)
    kf = SP.floor_keep(7, keep)
    assert np.array_equal(kf, draw >= 0.80) and 0.15 < kf.mean() < 0.25
    keep[::4] = False
    assert not SP.floor_keep(7, keep)[::4].any(), 'FLOOR(S) never keeps a slot that S does not keep'
    # the two conventions draw differently over the same window: SHIFT indexes the draw from c_origin, PAD from c_start (4 groups earlier)
    sp = SP.Span(1000, 1300, 1004, 1290)
    n = SP.floor_n_slots(sp, 1100)
    shift = SP.floor_draw(3, n)[(1100 - 1004) * 60:(1100 - 1004) * 60 + 480] >= 0.80
    pad = SP.floor_draw(3, n + 4 * 60)[(1100 - 1000) * 60:(1100 - 1000) * 60 + 480] >= 0.80
    assert (shift != pad).any()


# ----------------------------------------------------------------------------------------------------------------
# through pass 1: a programme whose first groups have no admitted unit
# ----------------------------------------------------------------------------------------------------------------
def programme_with_lead(lead, tiles=None):
    """A programme whose table starts `lead` counters before c_lo with S6 rows (no admitted unit); the first tile starts at c_lo."""
    c_lo, _ = S.counter_span('2026-12-06T18:00:00Z', 1)
    gs = [S.grp(c_lo - i, 'S6') for i in range(lead, 0, -1)] + S.programme_groups(c_lo, 1, tiles or S.tiles_n(4, n_s2=1, a1=2))
    table = S.table_of(gs)
    adm = np.array([g['counter'] for g in gs if g['phases']], np.int64)
    ref = LS.BlockRef(table, int(table.counters[0]), int(table.counters[-1]), adm)
    prog = LS.programme_from_table('b', 6140, S.programme_entry('2026-12-06T18:00:00Z', 1, 30.0, 'music-TCX-heavy'), ref)
    return c_lo, prog


@pytest.mark.parametrize('lead', [0, 4, 25, 40])
def test_UT21_pass_1_origin_for_a_programme_with_leading_groups_without_unit(lead):
    c_lo, prog = programme_with_lead(lead)
    p1 = LS.build_pass1([prog])
    sp = p1.used[0].span
    # c_start = max(c_lo - 25, first counter): the first counter is c_lo - lead; the origin is the first tile (c_lo), the first counter with a unit
    assert sp.c_start == c_lo - min(lead, 25) and sp.c_origin == c_lo
    assert sp.leading_groups_without_unit == min(lead, 25)
    assert sp.c_origin == min(g for g in prog.ref.admitted_counters.tolist() if g >= sp.c_start)
    # every window starts at or after the origin and is cut at (c0 - c_origin) * 38,400
    for w in p1.used[0].chosen:
        assert SP.cut_start_sample(sp, w.c0) == (w.c0 - c_lo) * G
    # padded groups are counted per excerpt (here: none, every group of a tile has its units)
    assert all(w.padded_groups == 0 for w in p1.used[0].chosen)


def test_UT21_a_window_whose_groups_have_no_unit_counts_them_as_padded_groups():
    """An S2 group whose unit rows are absent is a padded group (no admitted unit, 4.1): counted in padded_groups of the excerpt."""
    c_lo, _ = S.counter_span('2026-12-06T18:00:00Z', 1)
    gs = S.programme_groups(c_lo, 1, S.tiles_n(4, n_s2=2, a1=2))
    for g in gs:
        if g['status'] == 'S2' and g['counter'] in (c_lo + 1, c_lo + 26):
            g['phases'] = ()
    table = S.table_of(gs)
    adm = np.array([g['counter'] for g in gs if g['phases']], np.int64)
    ref = LS.BlockRef(table, c_lo, int(table.counters[-1]), adm)
    prog = LS.programme_from_table('b', 6140, S.programme_entry('2026-12-06T18:00:00Z', 1, 30.0, 'music-TCX-heavy'), ref)
    pad = {w.c0: w.padded_groups for w in prog.L}
    assert pad[c_lo] == 1 and pad[c_lo + 25] == 1 and pad[c_lo + 50] == 0 and pad[c_lo + 75] == 0


# ----------------------------------------------------------------------------------------------------------------
# the wiring of the span inputs in the select phase: replay files -> input stage -> pass 1 (7.1 step 2, 4.1 origin rule)
# ----------------------------------------------------------------------------------------------------------------
START = '2026-12-06T18:00:00Z'
TCX = 'music-TCX-heavy'


def ref_span(gs, c_lo, c_hi, c0s):
    """7.1 step 2 and 4.1 from the group dicts the replay files were written from: the counters are those of groups_<kHz>.csv, an admitted
    unit is a held row (a group dict's `phases`; its `late` rows are not admitted), the origin is the first admitted counter at or after c_start."""
    counters = sorted(g['counter'] for g in gs)
    c_start = max(c_lo - 25, counters[0])
    c_stop = min(c_hi + 5, counters[-1], 5 + max(c0s) + 7)
    adm = sorted(g['counter'] for g in gs if g['phases'] and c_start <= g['counter'] <= c_stop)
    s1 = sum(1 for g in gs if g['status'] == 'S1' and adm[0] <= g['counter'] <= adm[-1])
    return dict(c_start=c_start, c_stop=c_stop, c_origin=adm[0], c_last=adm[-1], span_groups=adm[-1] - adm[0] + 1, span_s1=s1)


def pass1_of(tmp_path, gs, windows):
    night = S.Night(tmp_path, {'b1': {6140: dict(gs=gs, programmes=[S.programme_entry(START, windows, 30.0, TCX)])}})
    p1 = LS.run_pass1(night.read())
    assert len(p1.used) == 1
    return p1.used[0]


def check_span(up, gs, c_lo, c_hi):
    """The span of the used programme against the reference, field by field, and the properties the render phase relies on."""
    want = ref_span(gs, c_lo, c_hi, [w.c0 for w in up.chosen + up.pool])
    sp = up.span
    assert dict(c_start=sp.c_start, c_stop=sp.c_stop, c_origin=sp.c_origin, c_last=sp.c_last, span_groups=sp.span_groups, span_s1=up.span_s1) == want
    assert all(sp.c_origin <= w.c0 and w.c0 + 7 <= sp.c_last for w in up.chosen + up.pool), 'every chosen and pool window is inside the span'
    return want


def test_UT21_select_wiring_c_stop_counts_the_pool_windows_not_only_the_chosen_ones(tmp_path):
    """7.1 step 2: c_stop = min(c_hi + 5, last counter, 5 + the largest c0 + 7 over the chosen AND the pool windows). Eleven equal tiles in two
    windows: a_p = 8, the pool is the three last tiles, so the largest c0 is a POOL window (tile 10) and 5 + c0 + 7 (= c_lo + 262) is the binding
    bound, well below c_hi + 5 (= c_lo + 504) and the last counter (c_lo + 499). A chosen-only c_stop (c_lo + 187) would cut the pool windows out
    of the rendered span: a replacement could not be rendered."""
    c_lo, c_hi = S.counter_span(START, 2)
    gs = S.programme_groups(c_lo, 2, S.tiles_n(11, n_s2=1, a1=2))
    up = pass1_of(tmp_path, gs, 2)
    assert up.a_p == 8 and [w.c0 for w in up.pool] == [c_lo + 25 * k for k in (8, 9, 10)]
    assert max(w.c0 for w in up.chosen) + 12 < c_hi + 5 and max(w.c0 for w in up.pool) > max(w.c0 for w in up.chosen)
    want = check_span(up, gs, c_lo, c_hi)
    assert want['c_stop'] == c_lo + 250 + 12 and up.span.c_stop == c_lo + 262
    assert up.span.c_last == c_lo + 250 + 7 and up.span.c_origin == up.span.c_start == c_lo


def test_UT21_select_wiring_the_last_counter_of_the_block_is_the_groups_csv_and_c_last_the_last_admitted_counter(tmp_path):
    """A block whose groups csv ends with two S7 rows (no recording) after the last admitted counter: c_stop is the LAST COUNTER OF THE CSV
    (c_lo + 234, below 5 + c0 + 7 = c_lo + 237 and c_hi + 5 = c_lo + 254), c_last is the last counter with an admitted unit (c_lo + 232), and
    the stream of the span ends there (span_groups)."""
    c_lo, c_hi = S.counter_span(START, 1)
    gs = [g for g in S.programme_groups(c_lo, 1, S.tiles_n(10, n_s2=1, a1=2)) if g['counter'] <= c_lo + 232]
    gs += [S.grp(c_lo + 233, 'S7'), S.grp(c_lo + 234, 'S7')]
    up = pass1_of(tmp_path, gs, 1)
    assert [w.c0 for w in up.pool] == [c_lo + 200, c_lo + 225]
    want = check_span(up, gs, c_lo, c_hi)
    assert up.prog.ref.last_counter == c_lo + 234 and up.prog.ref.first_counter == c_lo
    assert (up.span.c_stop, up.span.c_last) == (c_lo + 234, c_lo + 232) == (want['c_stop'], want['c_last'])
    assert up.span.span_groups == 233 and c_lo + 233 > up.span.c_last


@pytest.mark.parametrize('first', ['S2', 'S5'])
def test_UT21_select_wiring_origin_is_the_first_admitted_counter_whatever_its_status_and_late_rows_are_not_admitted(tmp_path, first):
    """c_start is the FIRST COUNTER OF THE CSV (c_lo - 12, a late group S3 whose unit rows are all not held: one of them in_time, dropped by a
    conflict), then S6 rows; the first counter with an ADMITTED unit (a held row) is an S2 group (three units) or an S5 group (one unit) at
    c_lo - 6, before the first S1 group of the first tile: c_origin = c_lo - 6, not c_lo (S1 only), not c_lo - 12 (any row of the units file),
    not c_start. c_start itself is the first counter of the csv, not the first admitted counter."""
    c_lo, c_hi = S.counter_span(START, 1)
    lead = [S.grp(c_lo - 12, 'S3', late=((0, False), (1, True), (2, False))), S.grp(c_lo - 11, 'S6'), S.grp(c_lo - 10, 'S6'),
            S.grp(c_lo - 6, first, phases=(0, 1, 2) if first == 'S2' else (2,))] + [S.grp(c_lo - i, 'S6') for i in range(5, 0, -1)]
    gs = lead + S.programme_groups(c_lo, 1, S.tiles_n(5, n_s2=1, a1=2))
    up = pass1_of(tmp_path, gs, 1)
    want = check_span(up, gs, c_lo, c_hi)
    assert (up.span.c_start, up.span.c_origin) == (c_lo - 12, c_lo - 6) == (want['c_start'], want['c_origin'])
    assert up.span.leading_groups_without_unit == 6
    assert up.prog.ref.first_counter == c_lo - 12 and c_lo - 12 not in up.prog.ref.admitted_counters.tolist()
    assert up.prog.ref.admitted_counters.tolist()[0] == c_lo - 6


def test_UT21_select_wiring_span_s1_counts_the_s1_groups_of_the_span_only(tmp_path):
    """span_s1 = the S1 groups of the counters c_origin .. c_last, S2 and S5 groups excluded, S1 groups before c_start and after c_stop excluded.
    Fifteen S1 groups before c_start, an S5 and an S2 group ahead of the tiles (the S5 is the first admitted counter), ten tiles (7 S1 and 1 S2
    each), an S2 group with one unit as the LAST admitted counter of the span (c_lo + 236, c_stop = c_lo + 237) and five S1 groups after c_stop."""
    c_lo, c_hi = S.counter_span(START, 1)
    before = [S.grp(c_lo - 40 + i, 'S1', modes=S.modes60(plant=[(1, S.ACELP)])) for i in range(15)]          # c_lo - 40 .. c_lo - 26
    mid = [S.grp(c_lo - 25 + i, 'S6') for i in range(18)]                                                      # c_lo - 25 .. c_lo - 8
    mid += [S.grp(c_lo - 7, 'S5', phases=(0,)), S.grp(c_lo - 6, 'S2')] + [S.grp(c_lo - i, 'S6') for i in range(5, 0, -1)]
    tiles = {g['counter']: g for g in S.programme_groups(c_lo, 1, S.tiles_n(10, n_s2=1, a1=2))}
    tiles[c_lo + 236] = S.grp(c_lo + 236, 'S2', phases=(0,))
    for c in range(c_lo + 240, c_lo + 245):
        tiles[c] = S.grp(c, 'S1')
    gs = before + mid + [tiles[c] for c in sorted(tiles)]
    up = pass1_of(tmp_path, gs, 1)
    want = check_span(up, gs, c_lo, c_hi)
    assert want == dict(c_start=c_lo - 25, c_stop=c_lo + 237, c_origin=c_lo - 7, c_last=c_lo + 236, span_groups=244, span_s1=70)
    assert up.span_s1 == 70 and up.span.span_groups == 244
    assert sum(1 for g in gs if g['status'] == 'S1') == 90, 'the fixture has 20 S1 groups outside the span'
    # the S5 group (first admitted counter) and the S2 groups are not S1
    t = up.prog.ref.table
    assert int((t.status == 1).sum()) == 90 and int(((t.status == 1) & (t.counters >= up.span.c_origin) & (t.counters <= up.span.c_last)).sum()) == 70


# ----------------------------------------------------------------------------------------------------------------
# FC16 fixtures on dev0448
# ----------------------------------------------------------------------------------------------------------------
def _need():
    why = D.dev_data_missing('dev0448')
    if why:
        pytest.skip(why)


@pytest.mark.parametrize('lead', [4, 25])
def test_UT21_fc16_fixture_arithmetic_on_dev0448(lead):
    """dev0448 counters 43679422..43679640 with the first `lead` ROWS without an admitted unit (the fixture drops rows, so a counter gap inside
    the first 25 rows makes the leading groups 26). c_origin, the leading groups, the two stream lengths and the cut offsets of the fixture are
    reproduced from the counters alone."""
    _need()
    fx = LEAD[lead]
    ds = D.load_devset('dev0448')
    rows = [int(c) for c in ds.counters.tolist() if 43679422 <= c <= 43679640]
    assert rows[0] == fx['c_start'] == 43679422
    admitted = rows[lead:]                                                   # the first `lead` rows have no admitted unit
    # c_lo is chosen so that c_start = max(c_lo - 25, first counter of the block) = 43679422; two windows make c_stop = 43679640 (5 + 628 + 7)
    sp = SP.make_span(c_lo=43679447, c_hi=43679700, window_c0s=[fx['window_c0'], 43679628], first_counter=43679422, last_counter=43679640,
                      admitted_counters=admitted)
    assert sp.c_start == fx['c_start'] and sp.c_origin == fx['c_origin']
    assert sp.leading_groups_without_unit == fx['leading_groups_without_unit']
    assert sp.c_last == 43679640 and sp.c_stop == 43679640
    assert sp.span_groups == fx['stream_groups_shift']                      # SHIFT: the stream starts at c_origin
    assert sp.c_last - sp.c_start + 1 == fx['stream_groups_pad']             # PAD: lost frames written back to c_start
    c0 = fx['window_c0']
    a_shift, a_pad = SP.cut_start_sample(sp, c0), (c0 - sp.c_start) * G
    assert a_shift == (c0 - fx['c_origin']) * G
    assert a_pad - a_shift == sp.leading_groups_without_unit * G != 0         # the wrong cut is a different window
    assert fx['window_frames'] * 640 == fx['window_samples'] == SP.cut_range(sp, c0)[1] - SP.cut_range(sp, c0)[0] == 307200
    assert fx['window_cut_at_c0_minus_c_start_inside_shift_stream_differs_from_correct_cut'] is True
    # the E tick of the first admitted unit is 0 under SHIFT and 3 * leading groups under PAD
    assert SP.e_tick(sp, fx['c_origin'], 0) == 0 and 3 * (fx['c_origin'] - sp.c_start) == 3 * sp.leading_groups_without_unit
    # the FLOOR(S) draws differ between the two conventions over the window (the fixture measured the sample difference with the decoder)
    n_shift = SP.floor_n_slots(sp, c0)
    d_shift = SP.floor_draw(0, n_shift)[(c0 - sp.c_origin) * 60:(c0 - sp.c_origin) * 60 + 480] >= 0.80
    d_pad = SP.floor_draw(0, n_shift + sp.leading_groups_without_unit * 60)[(c0 - sp.c_start) * 60:(c0 - sp.c_start) * 60 + 480] >= 0.80
    assert (d_shift != d_pad).any()


def test_UT21_fc16_dev_span_through_the_pass_1_function():
    """The same span through build_pass1 on a programme built from the dev set (all windows of the set eligible or not): the origin of every
    used programme is an admitted counter at or after c_start and no window starts before it."""
    _need()
    ds = D.load_devset('dev0448')
    labels = json.loads(json.dumps(D.dev_labels(ds)))
    gt = D.dev_group_table(ds)
    ref = LS.BlockRef(gt, int(gt.counters[0]), int(gt.counters[-1]), ds.counters)
    prog = LS.programme_from_table('dev', 6140, labels['programmes'][0], ref)
    p1 = LS.build_pass1([prog])
    sp = p1.used[0].span
    assert sp.c_start == max(prog.c_lo - 25, int(gt.counters[0])) == 43679422
    assert sp.c_origin == 43679422 and sp.leading_groups_without_unit == 0, 'dev0448 has an admitted unit at its first counter'
    assert all(w.c0 >= sp.c_origin for w in p1.used[0].chosen + p1.used[0].pool)
