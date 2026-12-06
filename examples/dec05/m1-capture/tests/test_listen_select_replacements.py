"""Step 8a, phase select, part 3: the replacement pool, N_BUILD_MIN, C_TESTED, n_best and selection.json.

UT20  replacement pool: near-silence and rail replacements in rank order, empty pool, ids assigned after replacement, flo_index fixed
      before replacement, N_BUILD_MIN after the last replacement (B18)
B18   N_BUILD_MIN after the replacements: the total after the last replacement is at least 10, else NOT_MEASURED and no session; tested in
      pass 1 and again at step 4 of 6.9 (a synthetic selection of 9 excerpts stops the build: 13.1 item 6)
B15   (end of phase select) N_C_MIN equals the table of section 6; the build prints n_best and, when n_best < N_C_MIN, the line
      `conceal-only half under-sampled: n_best informative of N_C_MIN (best case, before any answer)` without stopping the build
FC19  the best case by structure (the informative_C_best_case numbers of fc19-stage1d-small-checks.json) from programmes built to those shapes
6.7   selection.json: the fields, the hash, determinism

The render phase is not part of this unit: the measurements it produces (S rms, rail flags, null flags, solved counts) are injected here
as WindowMeasure objects, the interface listen_select.finish_selection takes.
"""
import copy
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S  # noqa: E402

import listen_session as LSN  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import listen_constants as K  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402

FC19 = json.loads((S.FIX_LISTEN / 'fc19-stage1d-small-checks.json').read_text())
TCX, HQ, MIX = 'music-TCX-heavy', 'music-HQ-heavy', 'music-mixed'

GOOD = dict(n_s2=2, a1=2)            # gap 120, fill 2 * 6 = 12 (>= FILL_MIN)
LOWFILL = dict(n_s2=4, a1=1)         # gap 240, fill 4


def progs_of(spec):
    """spec: [(label, minutes, tiles dict)] -> programmes in distinct hours of one block and frequency."""
    out = []
    for i, (label, minutes, tiles) in enumerate(spec):
        windows = 1 if len(tiles) <= 10 else 2
        out.append(S.synth_programme('b1', 6140, '2026-12-06T%02d:00:00Z' % (10 + i), label, minutes, tiles, windows))
    return out


def tiles_k(n, **kw):
    return S.tiles_n(n, **kw)


def measures(p1, drop=None, rms=-30.0, nulls=(), solved=(0, 0)):
    """WindowMeasure for every chosen and pool window of pass 1. drop: {(programme index, rank): 'silence'|'rail'|'rail_floor'|'rail_e'|
    'rail_c'|'both'}; rank counts in L_p. nulls: {(programme index, rank)} that are null."""
    drop = drop or {}
    out = {}
    for up in p1.used:
        for w in up.chosen + up.pool:
            kind = drop.get((up.index, w.rank))
            kw = dict(s_rms_dbfs=rms, solved_slots=solved, null_c=(up.index, w.rank) in nulls)
            if kind == 'silence':
                kw['s_rms_dbfs'] = -60.0
            elif kind == 'rail':
                kw['rail_s'] = True
            elif kind == 'rail_floor':
                kw['rail_floor'] = True
            elif kind == 'rail_e':
                kw['rail_e'] = True
            elif kind == 'rail_c':
                kw['rail_c'] = True
            elif kind == 'both':
                kw['s_rms_dbfs'] = -60.0
                kw['rail_s'] = True
            out[(up.index, w.c0)] = LS.WindowMeasure(**kw)
    return LS.Measurements(out, {up.index: {'solved': (0, 0)} for up in p1.used}, ['2026-12-06T20:00:00Z'])


# ----------------------------------------------------------------------------------------------------------------
# the 6.6 rules on single measurements
# ----------------------------------------------------------------------------------------------------------------
def test_UT20_drop_reason_boundaries():
    M = LS.WindowMeasure
    assert LS.drop_reason(M(-49.9999)) is None and LS.drop_reason(M(-50.0)) is None          # below -50 dBFS only
    assert LS.drop_reason(M(-50.0001)) == 'near_silence'
    assert LS.drop_reason(M(None)) == 'near_silence' and LS.drop_reason(M(float('-inf'))) == 'near_silence'
    # rail: S before dither, E after the LR1 gain, FLOOR(S), or C when not null
    for flag in ('rail_s', 'rail_e', 'rail_floor'):
        assert LS.drop_reason(M(-20.0, **{flag: True})) == 'rail', flag
    assert LS.drop_reason(M(-20.0, rail_c=True, null_c=False)) == 'rail'
    assert LS.drop_reason(M(-20.0, rail_c=True, null_c=True)) is None, 'a null window plays one clip twice: the C test applies to non-null windows'
    # a window that fails both is recorded once: near_silence (the spec names no precedence: spec issue)
    assert LS.drop_reason(M(-70.0, rail_s=True)) == 'near_silence'


# ----------------------------------------------------------------------------------------------------------------
# UT20 - the main scenario
# ----------------------------------------------------------------------------------------------------------------
def scenario_main():
    """P0 TCX 30 min n_p 11 (a_p 8, pool ranks 8, 9, 10), P1 HQ 20 min n_p 9 (a_p 7, pool ranks 7, 8), P2 mixed 10 min n_p 5 (a_p 5, no
    pool). Tiles vary in gap so the ranks are not the c0 order."""
    def varied(n):
        return {k: S.tile(n_s2=(k * 3) % 5, a1=1 + (k % 3)) for k in range(n)}
    return progs_of([(TCX, 30.0, varied(11)), (HQ, 20.0, varied(9)), (MIX, 10.0, varied(5))])


def test_UT20_pool_flo_index_replacements_and_ids():
    progs = scenario_main()
    p1 = LS.build_pass1(progs)
    assert [up.a_p for up in p1.used] == [8, 7, 5] and p1.total == 20
    assert [len(up.pool) for up in p1.used] == [3, 2, 0]
    L = [up.prog.L for up in p1.used]
    # the pool is the windows of L_p after the first a_p, in rank order
    assert [w.rank for w in p1.used[0].pool] == [8, 9, 10] and [w.rank for w in p1.used[1].pool] == [7, 8]
    # flo_index (0-based): the chosen windows in (programme index, c0 ascending) order, then the pool windows in (programme index, rank) order
    n = 0
    for up in p1.used:
        for w in sorted(up.chosen, key=lambda w: w.c0):
            assert up.flo[w.c0] == n
            n += 1
    assert n == 20
    for up in p1.used:
        for w in up.pool:
            assert up.flo[w.c0] == n
            n += 1
    assert n == 25
    # failures: P0 drops ranks 2 (near silence), 5 (rail), 6 (rail); pool rank 8 fails itself (rail) so replacements come from ranks 9 and 10
    # and the third drop has no replacement; P1 drops rank 0 (FLOOR rail) and is replaced by pool rank 7; P2 drops rank 4 (E rail), no pool
    drop = {(0, 2): 'silence', (0, 5): 'rail', (0, 6): 'rail', (0, 8): 'rail', (1, 0): 'rail_floor', (2, 4): 'rail_e'}
    final = LS.finish_selection(p1, measures(p1, drop))
    by = {}
    for e in final.excerpts:
        by.setdefault(e.prog_index, []).append(e)
    ranks = {i: sorted(e.window.rank for e in v) for i, v in by.items()}
    assert ranks[0] == [0, 1, 3, 4, 7, 9, 10]          # 8 chosen - 3 dropped + 2 replaced
    assert ranks[1] == [1, 2, 3, 4, 5, 6, 7]           # rank 0 dropped, replaced by pool rank 7 (rank 8 stays unused)
    assert ranks[2] == [0, 1, 2, 3]                    # rank 4 dropped, the pool is empty: the programme keeps fewer
    assert final.total == 7 + 7 + 4 == 18 and final.supplementary is True
    rep = {(e.prog_index, e.window.rank): (e.reason, e.replaced_c0) for e in final.excerpts if e.reason}
    assert rep == {(0, 9): ('near_silence', L[0][2].c0), (0, 10): ('rail', L[0][5].c0), (1, 7): ('rail', L[1][0].c0)}
    assert not any(e.reason for e in final.excerpts if (e.prog_index, e.window.rank) not in rep)
    # ids after the replacement: e01.. by (programme index, c0 ascending)
    order = [(e.prog_index, e.window.c0) for e in final.excerpts]
    assert order == sorted(order) and [e.id for e in final.excerpts] == ['e%02d' % i for i in range(1, 19)]
    # the pool bookkeeping: a pool window is used iff it replaced a dropped excerpt
    used = {i: sorted(k for k, v in final.per_programme[i]['pool_used'].items() if v) for i, _ in enumerate(p1.used)}
    assert used[0] == sorted([L[0][9].c0, L[0][10].c0]) and used[1] == [L[1][7].c0] and used[2] == []
    # nothing else removes or swaps an excerpt: every kept chosen window of P0 is still there
    assert {e.window.rank for e in by[0] if not e.reason} == {0, 1, 3, 4, 7}


def test_UT20_replacements_are_in_rank_order_and_flo_index_does_not_move():
    p1 = LS.build_pass1(scenario_main())
    before = [dict(up.flo) for up in p1.used]
    # P0 drops ranks 7 then 0 (so the order of the drops in rank order is 0 then 7): the first pool window (rank 8) goes to rank 0
    final = LS.finish_selection(p1, measures(p1, {(0, 7): 'silence', (0, 0): 'rail'}))
    rep = {e.replaced_c0: e.window.rank for e in final.excerpts if e.reason}
    assert rep == {p1.used[0].prog.L[0].c0: 8, p1.used[0].prog.L[7].c0: 9}
    assert [dict(up.flo) for up in p1.used] == before, 'flo_index is fixed in pass 1 and never reassigned'


def test_UT20_no_drop_means_no_replacement_and_nothing_changes():
    p1 = LS.build_pass1(scenario_main())
    final = LS.finish_selection(p1, measures(p1))
    assert final.total == 20 and not final.supplementary and not any(e.reason for e in final.excerpts)
    assert [(e.prog_index, e.window.rank) for e in final.excerpts if e.prog_index == 0] == [
        (0, r) for r in sorted(range(8), key=lambda r: p1.used[0].prog.L[r].c0)]


def test_UT20_a_pool_window_that_fails_both_tests_is_skipped_and_an_exhausted_pool_leaves_the_programme_short():
    p1 = LS.build_pass1(scenario_main())
    drop = {(1, 0): 'silence', (1, 1): 'silence', (1, 2): 'silence', (1, 7): 'both', (1, 8): 'rail_c'}
    final = LS.finish_selection(p1, measures(p1, drop))
    r1 = sorted(e.window.rank for e in final.excerpts if e.prog_index == 1)
    assert r1 == [3, 4, 5, 6]                           # three drops, both pool windows fail: no replacement at all
    assert final.per_programme[1]['n_final'] == 4 and not final.per_programme[1]['thin']
    # a rail_c in a window that is null does not drop it (6.6: C when the keep masks differ)
    final = LS.finish_selection(p1, measures(p1, {(1, 0): 'rail_c'}, nulls={(1, 0)}))
    assert 0 in [e.window.rank for e in final.excerpts if e.prog_index == 1]


def test_UT20_a_programme_that_falls_below_three_excerpts_is_thin():
    p1 = LS.build_pass1(scenario_main())
    drop = {(2, r): 'silence' for r in (0, 1, 2)}
    final = LS.finish_selection(p1, measures(p1, drop))
    assert final.per_programme[2]['n_final'] == 2 and final.per_programme[2]['thin'] is True
    assert final.per_programme[0]['thin'] is False


# ----------------------------------------------------------------------------------------------------------------
# B18 - N_BUILD_MIN, in pass 1 and after the last replacement
# ----------------------------------------------------------------------------------------------------------------
def test_B18_pass_1_stops_below_ten_and_passes_at_ten():
    nine = LS.build_pass1(progs_of([(TCX, 30.0, tiles_k(3, **GOOD)), (HQ, 20.0, tiles_k(3, **GOOD)), (MIX, 10.0, tiles_k(3, **GOOD))]))
    assert nine.total == 9
    with pytest.raises(LS.NotMeasured) as e:
        LS.check_pass1(nine)
    assert e.value.total == 9 and e.value.stage == 'pass1'
    ten = LS.build_pass1(progs_of([(TCX, 30.0, tiles_k(4, **GOOD)), (HQ, 20.0, tiles_k(3, **GOOD)), (MIX, 10.0, tiles_k(3, **GOOD))]))
    assert ten.total == 10
    LS.check_pass1(ten)


def test_B18_nine_excerpts_after_the_last_replacement_stop_the_build_and_ten_pass():
    """13.1 item 6: a synthetic selection of 9 excerpts after the replacements stops the build. Pass 1 holds 10 (5 + 5, nothing in the pool);
    one drop leaves 9 (stop), no drop leaves 10 (done)."""
    p1 = LS.build_pass1(progs_of([(TCX, 30.0, tiles_k(5, **GOOD)), (HQ, 20.0, tiles_k(5, **GOOD))]))
    assert p1.total == 10 and [len(up.pool) for up in p1.used] == [0, 0]
    LS.check_pass1(p1)
    assert LS.finish_selection(p1, measures(p1)).total == 10
    with pytest.raises(LS.NotMeasured) as e:
        LS.finish_selection(p1, measures(p1, {(0, 0): 'silence'}))
    assert e.value.total == 9 and e.value.stage == 'replacements'
    # exactly 10 after the last replacement is not a stop: P2 loses all five (no pool), P1 loses five of seven (both pool windows fail too)
    p1 = LS.build_pass1(scenario_main())
    drop = {(2, r): 'rail' for r in range(5)}
    drop.update({(1, r): 'rail' for r in range(5)})
    drop.update({(1, 7): 'rail', (1, 8): 'rail'})
    final = LS.finish_selection(p1, measures(p1, drop))
    assert final.total == 10 and final.supplementary is True
    drop[(1, 5)] = 'rail'
    with pytest.raises(LS.NotMeasured) as e:
        LS.finish_selection(p1, measures(p1, drop))
    assert e.value.total == 9 and e.value.stage == 'replacements'


def test_B18_a_missing_measurement_is_an_error_not_a_pass():
    p1 = LS.build_pass1(scenario_main())
    meas = measures(p1)
    del meas.windows[(0, p1.used[0].chosen[0].c0)]
    with pytest.raises(ValueError):
        LS.finish_selection(p1, meas)


# ----------------------------------------------------------------------------------------------------------------
# C_TESTED (6.8) after the replacements, n_best (B15)
# ----------------------------------------------------------------------------------------------------------------
def scenario_six():
    """Six programmes, a_p = 4, 4, 3, 3, 3, 3 (total 20); the last has n_p = 4 and its pool window has fill 4."""
    low = {k: S.tile(**GOOD) for k in range(3)}
    low[3] = S.tile(**LOWFILL)
    return progs_of([(TCX, 60.0, tiles_k(5, **GOOD)), (HQ, 50.0, tiles_k(5, **GOOD)), (MIX, 40.0, tiles_k(5, **GOOD)),
                     (TCX, 30.0, tiles_k(5, **GOOD)), (TCX, 20.0, tiles_k(5, **GOOD)), (TCX, 10.0, low)])


def test_C_TESTED_is_decided_after_the_replacements_not_before():
    p1 = LS.build_pass1(scenario_six())
    assert [up.a_p for up in p1.used] == [4, 4, 3, 3, 3, 3] and p1.total == 20
    assert [len(up.pool) for up in p1.used] == [1, 1, 2, 2, 2, 1]
    # before any drop all six are C_TESTED (every window has fill 12); the programme 5 has three windows of fill 12
    final = LS.finish_selection(p1, measures(p1))
    assert all(v['c_tested'] for v in final.per_programme.values())
    # a drop in programme 5 replaced by its pool window (fill 4) leaves two excerpts with fill >= 12: C_NOT_TESTED, decided after
    final = LS.finish_selection(p1, measures(p1, {(5, 0): 'silence'}))
    assert [v['c_tested'] for v in final.per_programme.values()] == [True] * 5 + [False]
    assert [e.window.fill_slots for e in final.excerpts if e.prog_index == 5 and e.reason] == [4]
    assert LS.c_tested([w for w in p1.used[5].prog.L[:3]]) and not LS.c_tested([w for w in p1.used[5].prog.L[1:4]])


def test_B15_n_best_counts_non_null_excerpts_of_c_tested_programmes_and_prints_the_line():
    p1 = LS.build_pass1(scenario_six())
    # programme 5 becomes C_NOT_TESTED (3 excerpts, not counted); two excerpts of programme 0 are null (not counted)
    final = LS.finish_selection(p1, measures(p1, {(5, 0): 'silence'}, nulls={(0, 0), (0, 1), (5, 1), (5, 2)}))
    assert final.n_best == (4 + 4 + 3 + 3 + 3) - 2 == 15
    assert LS.n_best_line(15) == 'conceal-only half under-sampled: 15 informative of 20 (best case, before any answer)'
    # exactly N_C_MIN: no line (the rule is n_best < N_C_MIN)
    assert LS.n_best_line(20) is None and LS.n_best_line(19) is not None and LS.n_best_line(0) is not None
    final = LS.finish_selection(p1, measures(p1))
    assert final.n_best == 20 and LS.n_best_line(final.n_best) is None


def test_B15_N_C_MIN_equals_the_table_of_section_6():
    table = {}
    text = (S.SPEC).read_text()
    block = text[text.index('| constant | value | constant | value |'):text.index('dBFS in this spec is')]
    assert re.search(r'\| N_C_MIN \| 20 \(= N_EX', block) and re.search(r'\| N_EX \| 20 \(protocol section 6\) \|', block)
    assert K.N_C_MIN == 20 == K.N_EX and K.check_n_c_min() is True
    for name, value in K.SECTION_6:
        table[name] = value
    assert table['N_C_MIN'] == 20 and table['N_EX'] == 20 and table['N_BUILD_MIN'] == 10 and table['POOL_MAX'] == 4
    # the compiled table is printed at the start of every run, N_C_MIN included
    assert 'constant [6] N_C_MIN = 20' in K.constants_lines()


@pytest.mark.parametrize('letter', sorted(FC19['informative_conceal_only_best_case_by_structure']))
def test_FC19_best_case_by_structure(letter):
    """Programmes built to the shapes of fc19: excerpts per programme and which programmes are C_TESTED are read off the fixture (N,
    T_E_per_programme, c_tested_programmes, informative_C_best_case). The shape is: a C_NOT_TESTED programme has all its excerpts as T-E; the
    informative count of the fixture is N minus the excerpts of the C_NOT_TESTED programmes."""
    row = FC19['informative_conceal_only_best_case_by_structure'][letter]
    shapes = {'A': ([7, 7, 6], [1, 1, 1]), 'B': ([7, 7, 6], [0, 1, 1]), 'C': ([7, 7, 6], [0, 0, 1]), 'D': ([7, 7, 6], [0, 0, 0]),
              'E': ([4, 4, 3, 3, 3, 3], [1] * 6), 'F': ([5, 5], [1, 1]), 'G': ([7, 6], [1, 1]),
              'H': ([4, 4, 3, 3, 3, 3], [0, 0, 1, 1, 0, 1])}
    sizes, tested = shapes[letter]
    assert sum(sizes) == row['N'] and sum(tested) == row['c_tested_programmes']
    spec = []
    for i, (n, t) in enumerate(zip(sizes, tested)):
        spec.append(([TCX, HQ, MIX, TCX, TCX, TCX][i], 60.0 - 5 * i, tiles_k(n, **(dict(n_s2=0, a1=2) if t else dict(n_s2=1, a1=1)))))
    p1 = LS.build_pass1(progs_of(spec))
    assert p1.total == row['N'] and [up.a_p for up in p1.used] == sizes
    final = LS.finish_selection(p1, measures(p1))
    assert [v['c_tested'] for v in final.per_programme.values()] == [bool(t) for t in tested]
    assert final.n_best == row['informative_C_best_case']
    verdict = row['CONDITION2_LISTEN_ideal_listener_best_case']
    line = LS.n_best_line(final.n_best)
    m = re.search(r'conceal-only half under-sampled: (\d+) informative of (\d+)', verdict)
    if m:
        assert line == 'conceal-only half under-sampled: %s informative of %s (best case, before any answer)' % m.groups()
    elif verdict.startswith('NOT_MEASURED (supplementary'):
        assert final.supplementary is True and final.total < K.N_EX
    else:
        assert verdict == 'PASS' and line is None and final.total == K.N_EX


# ----------------------------------------------------------------------------------------------------------------
# selection.json (6.7) through the whole phase: files -> inputs -> pass 1 -> measurements -> final -> hash -> custody
# ----------------------------------------------------------------------------------------------------------------
def e2e_night(tmp_path):
    """b1 6140: three valid programmes; b1 3205: valid false (its programme counts in K, unused frequency_invalid); b2 6140: three valid
    programmes (the last with a low-fill pool window); b2 3205: partial, labels file listed."""
    def freq(gs_progs, **kw):
        gs, pr = [], []
        for start, label, minutes, tiles in gs_progs:
            c_lo, _ = S.counter_span(start, 1)
            gs += S.programme_groups(c_lo, 1, tiles)
            pr.append(S.programme_entry(start, 1, minutes, label))
        return dict(gs=gs, programmes=pr, **kw)
    low = {k: S.tile(**GOOD) for k in range(3)}
    low[3] = S.tile(**LOWFILL)
    blocks = {
        'b1': {6140: freq([('2026-12-06T18:00:00Z', TCX, 60.0, tiles_k(5, **GOOD)), ('2026-12-06T19:00:00Z', HQ, 50.0, tiles_k(5, **GOOD)),
                           ('2026-12-06T20:00:00Z', MIX, 40.0, tiles_k(5, **GOOD))]),
               3205: freq([('2026-12-06T18:00:00Z', TCX, 90.0, tiles_k(5, **GOOD))], valid=False, reasons=['c1_spread:jl1edu-3205'])},
        'b2': {6140: freq([('2026-12-07T18:00:00Z', TCX, 30.0, tiles_k(5, **GOOD)), ('2026-12-07T19:00:00Z', TCX, 20.0, tiles_k(5, **GOOD)),
                           ('2026-12-07T20:00:00Z', TCX, 10.0, low)]),
               3205: freq([('2026-12-07T21:00:00Z', MIX, 10.0, tiles_k(5, **GOOD))], partial=True, labels='partial')},
    }
    return S.Night(tmp_path, blocks)


def run_e2e(night, work, drop=None, nulls=(), out=None):
    lines = [] if out is None else out

    def measure(p1, inputs):
        return measures(p1, drop, nulls=nulls, solved=(1, 2))
    rc = LSN.run_select(night.repo, night.out, work, Path(work) / 'custody.json', measure=measure, out=lines.append)
    return rc, lines


def test_selection_json_fields_hash_custody_and_printed_lines(tmp_path):
    night = e2e_night(tmp_path)
    work = tmp_path / 'work'
    drop = {(5, 0): 'silence', (0, 1): 'rail'}
    rc, lines = run_e2e(night, work, drop, nulls={(0, 0)})
    text = '\n'.join(lines)
    assert rc == K.EXIT_OK, text
    # the constants table is printed first, N_C_MIN included (2.2 item 3)
    assert lines[1].startswith('constant [2.2 item 3') and 'constant [6] N_C_MIN = 20' in lines
    # K = 6 valid programmes + the programmes of the two refused frequency-blocks (valid false with labels, partial with labels listed)
    doc = json.loads((work / '_internal' / 'selection.json').read_text())
    assert doc['K'] == 8 and doc['total'] == 20 and doc['supplementary'] is False
    assert [u['reason'] for u in doc['unused']] == ['frequency_invalid'] * 2
    assert [(r['block_id'], r['frequency_khz'], r['reasons']) for r in doc['refused']] == [('b1', 3205, ['valid_false']), ('b2', 3205, ['partial'])]
    assert doc['frequencies'] == {'3205': {'blocks_measured': 0, 'blocks_total': 2, 'measured': [],
                                           'not_measured': [{'block_id': 'b1', 'reasons': ['valid_false']},
                                                            {'block_id': 'b2', 'reasons': ['partial']}]},
                                  '6140': {'blocks_measured': 2, 'blocks_total': 2, 'measured': ['b1', 'b2'], 'not_measured': []}}
    assert 'frequency 3205 kHz: 0 of 2 blocks measured' in lines and 'frequency 6140 kHz: 2 of 2 blocks measured' in lines
    assert doc['mixed_receiver_all'] == [{'block_id': 'b1', 'frequency_khz': 6140, 'mixed_receiver': 0, 'complete_in': 120},
                                         {'block_id': 'b2', 'frequency_khz': 6140, 'mixed_receiver': 0, 'complete_in': 112}]
    # per excerpt: the fields of 6.7
    want_x = {'id', 'block_id', 'frequency_khz', 'programme', 'start_utc', 'c0', 'c_origin', 'statuses', 'gap_words', 'fill_slots', 'fill_m8lo',
              'rank', 'flo_index', 'solved_slots', 'eligible_slots', 'm8lo_removed_fill', 'm8lo_removed_solved', 'padded_groups',
              'mixed_receiver', 'other_e8_f7', 'S1_m8hi', 'S1_idle', 'S1_m8lo', 's_rms_dbfs', 'null_c', 'replacement_reason', 'replaced_c0'}
    assert all(set(x) == want_x for x in doc['excerpts']) and len(doc['excerpts']) == 20
    assert [x['id'] for x in doc['excerpts']] == ['e%02d' % i for i in range(1, 21)]
    x0 = doc['excerpts'][0]
    assert x0['statuses'] == ['S1', 'S2', 'S2', 'S1', 'S1', 'S1', 'S1', 'S1'] and x0['gap_words'] == 120 and x0['fill_slots'] == 12
    assert x0['solved_slots'] == {'2': 1, '3': 2} and x0['eligible_slots'] == {'2': 0, '3': 0}
    # per programme
    want_p = {'index', 'block_id', 'frequency_khz', 'start_utc', 'label', 'minutes', 'n_eligible', 'n_selectable', 'a_p', 'n_final', 'thin',
              'c_tested', 'c_start', 'c_stop', 'c_origin', 'c_last', 'span_groups', 'span_s1', 'span_solved', 'fill_m8lo', 'm8lo_removed_fill',
              'm8lo_removed_solved', 'S1_m8hi', 'S1_idle', 'S1_m8lo', 'pool'}
    assert all(set(p) == want_p for p in doc['programmes']) and [p['index'] for p in doc['programmes']] == list(range(6))
    assert [p['c_tested'] for p in doc['programmes']] == [True] * 5 + [False]
    # null_c is null for the C_NOT_TESTED programme (index 5) and a boolean elsewhere
    assert all(x['null_c'] is None for x in doc['excerpts'] if x['programme'] == 5)
    assert all(isinstance(x['null_c'], bool) for x in doc['excerpts'] if x['programme'] != 5)
    assert sum(1 for x in doc['excerpts'] if x['null_c'] is True) == 1
    # replacements are written with their reason and the c0 they replaced; nothing else is
    reps = [(x['programme'], x['replacement_reason'], x['replaced_c0']) for x in doc['excerpts'] if x['replacement_reason']]
    assert sorted((p, r) for p, r, _ in reps) == [(0, 'rail'), (5, 'near_silence')]
    assert all(x['replaced_c0'] is None for x in doc['excerpts'] if x['replacement_reason'] is None)
    # the pool of every programme with its used flag; the pool windows have flo_index >= 20
    pool5 = doc['programmes'][5]['pool']
    assert [p['used'] for p in pool5] == [True] and pool5[0]['flo_index'] >= 20
    # n3_solved_sample = the sums of solved_slots and eligible_slots over the excerpts
    assert doc['n3_solved_sample'] == {'solved': 20 * 3, 'eligible': 0}
    # hashes: selection.json sha256 is the sha256 of the file, custody.json holds it with the spec sha256, HEAD and the render_log sha256
    raw = (work / '_internal' / 'selection.json').read_bytes()
    sel_sha = contract.sha256_bytes(raw)
    assert 'selection.json sha256: %s' % sel_sha in lines
    cust = json.loads((work / 'custody.json').read_text())
    spec_sha = contract.sha256_bytes(S.SPEC.read_bytes())
    head = S.git(night.repo, 'rev-parse', 'HEAD').stdout.decode().strip()
    assert cust == {'selection_sha256': sel_sha, 'spec_sha256': spec_sha, 'head': head,
                    'render_log_sha256': contract.sha256_bytes((work / '_internal' / 'render_log.json').read_bytes())}
    assert doc['spec_sha256'] == spec_sha and doc['render_log'] == ['2026-12-06T20:00:00Z']
    # replay_sha256: every file read, report.json included, equals the sha256 of the file on disk
    for bid, files in doc['replay_sha256'].items():
        for name, sha in files.items():
            assert contract.sha256_file(night.out / bid / name) == sha
    assert set(doc['replay_sha256']['b1']) >= {'report.json', 'groups_6140.csv', 'keys_6140.npz', 'units_6140.npz', 'units_6140.json',
                                               'labels_6140.json'}
    # the text is ASCII, sorted keys, LF, final newline, and nothing in it names an arm of any clip
    assert raw.isascii() and raw.endswith(b'\n') and b'\t' not in raw
    assert raw.decode() == json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=True) + '\n'
    # n_best is printed, the line is printed when n_best < N_C_MIN (excerpts of the C_NOT_TESTED programme and the null one do not count)
    assert 'n_best = 16 (non-null excerpts of C_TESTED programmes)' in lines
    assert 'conceal-only half under-sampled: 16 informative of 20 (best case, before any answer)' in lines
    assert any(l.startswith('replacement: e') and 'near_silence' in l for l in lines)


def test_selection_json_is_deterministic_and_b1_rereads_the_statuses(tmp_path):
    """B2 (the part this unit owns): two complete runs of steps 1 to 5 on two separately built nights give the same selection.json, byte for
    byte (7.3 B2 compares selection.json). render_log.json is the same too. What this test does NOT compare: custody.json and the printed
    lines, which can differ between two separately built nights through HEAD of each temporary repository (a commit hash carries the commit
    time) and the paths of each work directory (the same night run twice into two work directories gives identical files and stdout once the
    work path is normalised)."""
    a, b = tmp_path / 'a', tmp_path / 'b'
    shas, logs, customs = [], [], []
    for d in (a, b):
        d.mkdir()
        night = e2e_night(d)
        rc, lines = run_e2e(night, d / 'work', {(5, 0): 'silence'})
        assert rc == K.EXIT_OK
        shas.append(contract.sha256_file(d / 'work' / '_internal' / 'selection.json'))
        logs.append((d / 'work' / '_internal' / 'render_log.json').read_bytes())
        customs.append(json.loads((d / 'work' / 'custody.json').read_text()))
    assert shas[0] == shas[1], 'two complete runs of steps 1 to 5 give the same selection.json (B2, the part this unit owns)'
    assert logs[0] == logs[1]
    # custody.json carries the sha256 of selection.json and of render_log.json, which are equal; its other fields (HEAD) are not part of B2
    assert customs[0]['selection_sha256'] == customs[1]['selection_sha256'] == shas[0]
    assert customs[0]['render_log_sha256'] == customs[1]['render_log_sha256']
    # B1: the statuses in selection.json equal those re-read from groups_<kHz>.csv; one changed status stops the build
    c = tmp_path / 'c'
    c.mkdir()
    night = e2e_night(c)
    p1 = LS.run_pass1(night.read())
    inputs = night.read()
    final = LS.finish_selection(p1, measures(p1))
    doc = LS.selection_document(p1, final, inputs, contract.sha256_bytes(S.SPEC.read_bytes()), None, measures(p1))
    LS.check_b1(doc, night.out)
    doc['excerpts'][3]['statuses'][2] = 'S1' if doc['excerpts'][3]['statuses'][2] != 'S1' else 'S2'
    with pytest.raises(LS.BuildCheckFailed) as e:
        LS.check_b1(doc, night.out)
    assert e.value.check == 'B1'


def b1_document(tmp_path):
    night = e2e_night(tmp_path)
    inputs = night.read()
    p1 = LS.run_pass1(inputs)
    meas = measures(p1)
    final = LS.finish_selection(p1, meas)
    doc = LS.selection_document(p1, final, inputs, contract.sha256_bytes(S.SPEC.read_bytes()), None, meas)
    return night, doc


def test_B1_every_one_of_the_eight_statuses_of_every_excerpt_is_compared(tmp_path):
    """B1: the replay statuses of the 8 groups of EVERY excerpt equal those of the csv. One status of one excerpt changed, at each of the 8
    positions of each of the 20 excerpts (the first position of the first excerpt, the eighth of the last included), stops the build and names
    exactly that excerpt with both status lists; the unchanged document passes."""
    night, doc = b1_document(tmp_path)
    assert len(doc['excerpts']) == 20 and all(len(x['statuses']) == 8 for x in doc['excerpts'])
    assert LS.check_b1(doc, night.out) is None
    for i, x in enumerate(doc['excerpts']):
        for j in range(8):
            bad = copy.deepcopy(doc)
            st = bad['excerpts'][i]['statuses']
            st[j] = 'S2' if st[j] != 'S2' else 'S1'
            with pytest.raises(LS.BuildCheckFailed) as e:
                LS.check_b1(bad, night.out)
            assert e.value.check == 'B1', (i, j)
            assert e.value.detail == {'excerpts': [{'id': x['id'], 'c0': x['c0'], 'selection': st, 'csv': x['statuses']}]}, (i, j)


def test_B1_a_status_list_of_another_length_or_a_window_at_another_counter_stops_the_build(tmp_path):
    night, doc = b1_document(tmp_path)
    for i in (0, len(doc['excerpts']) - 1):
        for edit in (lambda x: x['statuses'].pop(), lambda x: x['statuses'].append('S1'), lambda x: x['statuses'].pop(0),
                     lambda x: x.update(c0=x['c0'] + 1), lambda x: x.update(c0=x['c0'] - 1), lambda x: x.update(c0=x['c0'] + 10 ** 6)):
            bad = copy.deepcopy(doc)
            edit(bad['excerpts'][i])
            with pytest.raises(LS.BuildCheckFailed) as e:
                LS.check_b1(bad, night.out)
            assert e.value.check == 'B1' and [b['id'] for b in e.value.detail['excerpts']] == [doc['excerpts'][i]['id']]


def test_B1_a_replay_file_that_changes_during_the_build_stops_the_command_and_nothing_is_written(tmp_path):
    """B1 runs inside the command, after the replacements and before anything is written: the groups csv read again must be the file whose
    sha256 selection.json records. Here the csv is changed after the input stage read it (as a replay that rewrote its output would)."""
    night = e2e_night(tmp_path)
    work = tmp_path / 'work'
    lines = []

    def measure(p1, inputs):
        with open(night.out / 'b1' / 'groups_6140.csv', 'ab') as f:
            f.write(b'\n')
        return measures(p1, solved=(1, 2))
    rc = LSN.run_select(night.repo, night.out, work, work / 'custody.json', measure=measure, out=lines.append)
    text = '\n'.join(lines)
    assert rc == K.EXIT_REFUSAL == 2, text
    assert 'build check B1 failed' in text and 'groups csv differs from the sha256 recorded' in text and 'nothing is written for the owner' in lines
    assert not (work / '_internal' / 'selection.json').exists() and not (work / 'custody.json').exists() and not (work / '_internal' / 'render_log.json').exists()
    assert not any(l.startswith('selection.json sha256') for l in lines)


def test_UT3_the_allocation_lines_flag_thin_below_three_selectable_windows_only():
    """The printed allocation marks a programme `thin` iff n_p < MIN_PER = 3: n_p = 3 is not thin (the boundary), n_p = 2 is."""
    p1 = LS.build_pass1(progs_of([(TCX, 30.0, tiles_k(3, **GOOD)), (HQ, 20.0, tiles_k(2, **GOOD)), (MIX, 10.0, tiles_k(4, **GOOD))]))
    lines = [l for l in LS.allocation_lines(p1) if l.startswith('  programme')]
    assert [up.prog.n_p for up in p1.used] == [3, 4, 2], 'the programme with n_p < MIN_PER comes last in the order of step 1'
    for up, line in zip(p1.used, lines):
        assert ('a_p %d thin' % up.a_p in line) == (up.prog.n_p < 3), line
    assert sum(1 for l in lines if ' thin' in l) == 1


def test_nothing_is_written_when_the_build_stops(tmp_path):
    night = e2e_night(tmp_path)
    work = tmp_path / 'work'
    # every chosen and pool window fails the rail test: nothing is left after the last replacement (B18)
    everything = {(i, r): 'rail' for i in range(6) for r in range(5)}
    rc, lines = run_e2e(night, work, everything)
    assert rc == K.EXIT_NOT_MEASURED, '\n'.join(lines)
    assert 'NOT_MEASURED' in '\n'.join(lines) and not (work / '_internal' / 'selection.json').exists() and not (work / 'custody.json').exists()
    assert 'nothing is written for the owner' in '\n'.join(lines)


def test_without_the_render_phase_the_command_stops_after_pass_1(tmp_path):
    night = e2e_night(tmp_path)
    lines = []
    rc = LSN.run_select(night.repo, night.out, tmp_path / 'w', tmp_path / 'c.json', out=lines.append)
    text = '\n'.join(lines)
    assert rc == K.EXIT_NO_RENDER and 'allocation: 6 programmes of K = 8 music programmes, total 20 excerpts' in text
    assert not (tmp_path / 'w').exists() and not (tmp_path / 'c.json').exists()


def test_pass_1_below_n_build_min_stops_before_any_render(tmp_path):
    spec = [('2026-12-06T18:00:00Z', TCX, 60.0, tiles_k(3, **GOOD)), ('2026-12-06T19:00:00Z', HQ, 50.0, tiles_k(3, **GOOD)),
            ('2026-12-06T20:00:00Z', MIX, 40.0, tiles_k(3, **GOOD))]
    gs, pr = [], []
    for start, label, minutes, tiles in spec:
        c_lo, _ = S.counter_span(start, 1)
        gs += S.programme_groups(c_lo, 1, tiles)
        pr.append(S.programme_entry(start, 1, minutes, label))
    night = S.Night(tmp_path, {'b1': {6140: dict(gs=gs, programmes=pr)}})
    called = []
    lines = []
    rc = LSN.run_select(night.repo, night.out, tmp_path / 'w', tmp_path / 'c.json', measure=lambda *a: called.append(1), out=lines.append)
    assert rc == K.EXIT_NOT_MEASURED and called == [] and 'total 9 excerpts' in '\n'.join(lines)
    assert 'not measured on this capture' in '\n'.join(lines)
