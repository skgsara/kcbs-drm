"""Step 8a, phase select, part 2: ranking, non-overlap and allocation.

UT2  ranking and non-overlap on constructed lists (ties in gap and fill, equal c0 distance): the order of 6.4, separation >= 25
UT3  allocation: P = 1..8 programmes with n_p in {0, 1, 2, 3, 5, 9, 11}, label families, N_EX = 20, the three cases of
     allocation-examples.json: the rules of 6.5 including reservation, P_MAX, thin, shortfall, never more than 8 per programme
     (and the whole of it again through the replay files, the input stage and pass 1, on a synthetic night)

The expected values come from the spec text (hand-worked lists), from allocation-examples.json, from the reference prototype that
produced that fixture (select_ref.py, stored in sources.json; run here as a cross-check, it is not the generator) and from a second
implementation written in this file from the text of 6.5.
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S  # noqa: E402

from m1lib import listen_groups as G  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402

FIX = json.loads((S.FIX_LISTEN / 'allocation-examples.json').read_text())
FAMILIES = ('music-TCX-heavy', 'music-HQ-heavy', 'music-mixed')


# ----------------------------------------------------------------------------------------------------------------
# UT2
# ----------------------------------------------------------------------------------------------------------------
def W(c0, gap, fill):
    return G.Window(c0=c0, statuses='11111111', gap_words=gap, fill_slots=fill, fill_m8lo=0, eligible_slots=(0, 0), padded_groups=0,
                    mixed_receiver=0, other_e8_f7=0, s1_m8hi=8, s1_idle=0, s1_m8lo=0, transform_words=160, words=160)


def naive_selectable(windows, sep=25):
    """6.4 from the text: sort by the tuple, walk, take a window if its c0 is at least `sep` from every window already taken."""
    def key(w):
        both = w.gap_words >= 60 and w.fill_slots >= 12
        return (0 if both else 1, 0 if w.gap_words >= 60 else 1, -w.gap_words, -w.fill_slots, w.c0)
    taken = []
    for w in sorted(windows, key=key):
        ok = True
        for t in taken:
            if abs(w.c0 - t.c0) < sep:
                ok = False
        if ok:
            taken.append(w)
    return [w.c0 for w in taken]


def test_UT2_ranking_and_separation_on_a_hand_worked_list():
    """(c0, gap, fill): keys (0,0,-240,-12,35) (0,0,-60,-20,40) (0,0,-60,-12,10) (0,0,-60,-12,70) (1,0,-180,0,30) (1,1,0,-50,60) (1,1,0,0,45):
    order 35, 40, 10, 70, 30, 60, 45. The walk: 35 taken; 40 is 5 away (no); 10 is exactly 25 away (taken); 70 is 35 and 60 away (taken);
    30 is 5 from 35 (no); 60 is 25 from 35 but 10 from 70 (no); 45 is 10 from 35 (no). L_p = 35, 10, 70."""
    ws = [W(10, 60, 12), W(30, 180, 0), W(40, 60, 20), W(60, 0, 50), W(35, 240, 12), W(70, 60, 12), W(45, 0, 0)]
    assert [w.c0 for w in sorted(ws, key=G.rank_key)] == [35, 40, 10, 70, 30, 60, 45]
    L = G.selectable(ws)
    assert [w.c0 for w in L] == [35, 10, 70]
    assert [w.rank for w in L] == [0, 1, 2]
    assert [(w.gap_words, w.fill_slots) for w in L] == [(240, 12), (60, 12), (60, 12)]


def test_UT2_ties_in_gap_and_fill_fall_to_c0_and_the_separation_edge_is_24_versus_25():
    ws = [W(130, 60, 12), W(100, 60, 12), W(150, 60, 12), W(75, 60, 12), W(124, 60, 12), W(126, 60, 12)]
    # all equal: the order is c0 ascending: 75, 100, 124, 126, 130, 150
    assert [w.c0 for w in sorted(ws, key=G.rank_key)] == [75, 100, 124, 126, 130, 150]
    # 75 taken; 100 is 25 from 75 (taken); 124 is 24 from 100 (rejected); 126 is 26 from 100 (taken); 130 is 4 from 126 (no);
    # 150 is 24 from 126 (no)
    assert [w.c0 for w in G.selectable(ws)] == [75, 100, 126]
    assert naive_selectable(ws) == [75, 100, 126]
    # equal c0 distance both sides of a taken window: 100 and 150 both exactly 25 from 125, both taken
    ws = [W(125, 300, 0), W(100, 60, 0), W(150, 60, 0), W(101, 60, 0)]
    assert [w.c0 for w in G.selectable(ws)] == [125, 100, 150]


def test_UT2_class_order_gap_ge_60_without_fill_precedes_fill_without_gap():
    """(0 if gap >= 60 and fill >= 12) first; then gap >= 60 whatever the fill; then the rest by -gap, -fill, c0: gap 59 with a large fill
    comes after gap 60 with none, and the boundary values 60 / 59 and 12 / 11 are on the stated side."""
    ws = [W(0, 59, 99), W(30, 60, 0), W(60, 60, 12), W(90, 60, 11), W(120, 0, 99), W(150, 59, 12)]
    order = [w.c0 for w in sorted(ws, key=G.rank_key)]
    # class (0,0): c0 60 only; class (1,0): gap >= 60 and fill < 12: -gap equal (60), then -fill: c0 90 (11) before c0 30 (0);
    # class (1,1): gap < 60, larger gap first (-gap ascending): gap 59 (c0 0 with fill 99 before c0 150 with fill 12), then gap 0 (c0 120)
    assert order == [60, 90, 30, 0, 150, 120]


@pytest.mark.parametrize('seed', range(8))
def test_UT2_random_lists_equal_a_naive_reference_and_keep_the_separation(seed):
    rng = np.random.default_rng(seed)
    n = int(rng.integers(5, 120))
    c0s = rng.choice(np.arange(0, 400), size=n, replace=False)
    ws = [W(int(c), int(rng.choice([0, 20, 60, 60, 120, 180])), int(rng.choice([0, 4, 12, 12, 30]))) for c in c0s]
    L = G.selectable(ws)
    assert [w.c0 for w in L] == naive_selectable(ws)
    c = sorted(w.c0 for w in L)
    assert all(b - a >= 25 for a, b in zip(c, c[1:]))
    assert [w.rank for w in L] == list(range(len(L)))
    taken = {w.c0 for w in L}
    # maximal: every eligible window that was not taken lies within 24 groups of a window that ranks before it
    pos = {w.c0: i for i, w in enumerate(sorted(ws, key=G.rank_key))}
    for w in ws:
        if w.c0 not in taken:
            assert any(abs(w.c0 - t) < 25 and pos[t] < pos[w.c0] for t in taken)


# ----------------------------------------------------------------------------------------------------------------
# UT3
# ----------------------------------------------------------------------------------------------------------------
def P(block, khz, start, label, minutes, n):
    return SimpleNamespace(key=(block, khz, start), label=label, minutes=minutes, n_p=n)


def case_programmes(name):
    return [P(x['block'], x['khz'], x['start_utc'], x['label'], x['minutes'], x['n_p']) for x in FIX[name]['input']]


@pytest.mark.parametrize('name', sorted(FIX))
def test_UT3_the_three_cases_of_allocation_examples(name):
    want = FIX[name]
    progs = case_programmes(name)
    al = LS.allocate(progs)
    assert [list(p.key) for p in al.used] == want['used_in_order']
    assert {'|'.join(map(str, k)): v for k, v in al.a_p.items()} == want['a_p']
    assert al.total == want['total']
    assert [{'key': list(k), 'reason': r} for k, r in al.unused] == want['unused']


def test_UT3_case_A_reservation_keeps_the_short_hq_programme():
    al = LS.allocate(case_programmes('A_hq_short_would_be_dropped_without_reservation'))
    assert ('b2', 6140, '2026-12-07T21:00:00Z') in al.a_p, 'the 10 minute HQ-heavy programme is reserved (6.5 step 2)'
    assert [k for k in al.reserved] == [('b1', 6140, '2026-12-06T18:00:00Z'), ('b2', 6140, '2026-12-07T21:00:00Z'),
                                        ('b1', 6140, '2026-12-06T19:30:00Z')]
    assert len(al.used) == 6 and sum(al.a_p.values()) == 20


def test_UT3_case_B_thin_programmes_empty_programme_and_the_cap_of_eight():
    al = LS.allocate(case_programmes('B_thin_and_empty'))
    # thin: n_p < 3 gives a_p = n_p; the empty programme is not a candidate; the 11-window programme is capped at MAX_PER = 8
    assert al.a_p[('b1', 6140, '2026-12-06T18:00:00Z')] == 2 and al.a_p[('b1', 6140, '2026-12-06T19:00:00Z')] == 1
    assert al.a_p[('b2', 6140, '2026-12-07T18:00:00Z')] == 8
    assert al.total == 11 < 20 and al.unused == [(('b1', 6140, '2026-12-06T20:00:00Z'), 'no_selectable_window')]


# an independent implementation of 6.5, written from the text with explicit loops
def reference_allocation(progs):
    order = sorted([p for p in progs if p.n_p >= 1], key=lambda p: ((0 if p.n_p >= 3 else 1), -p.minutes, p.key[2], p.key[0], p.key[1]))
    reserved = []
    for fam in FAMILIES:
        for p in order:
            if p.label == fam:
                reserved.append(p)
                break
    used = list(reserved)
    for p in order:
        if len(used) == 6:
            break
        if p not in used:
            used.append(p)
    used = [p for p in order if p in used]
    a = [min(p.n_p, 3) for p in used]
    while sum(a) < 20:
        best = None
        for i, p in enumerate(used):
            if a[i] < min(p.n_p, 8) and (best is None or a[i] < a[best]):
                best = i
        if best is None:
            break
        a[best] += 1
    return [p.key for p in used], {p.key: x for p, x in zip(used, a)}


def random_programmes(seed):
    rng = np.random.default_rng(seed)
    n = int(rng.integers(1, 9))
    out = []
    for i in range(n):
        out.append(P('b%d' % int(rng.integers(1, 4)), int(rng.choice([3205, 6140])), '2026-12-%02dT%02d:00:00Z' % (6 + i % 3, 18 + i),
                     str(rng.choice(FAMILIES)), float(rng.choice([5, 10, 15, 20, 30, 45, 60])), int(rng.choice([0, 1, 2, 3, 5, 9, 11]))))
    keys = [p.key for p in out]
    return [p for i, p in enumerate(out) if p.key not in keys[:i]]


@pytest.mark.parametrize('seed', range(60))
def test_UT3_random_programme_sets_obey_6_5_and_equal_the_second_implementation(seed):
    progs = random_programmes(seed)
    al = LS.allocate(progs)
    ref_used, ref_a = reference_allocation(progs)
    assert [p.key for p in al.used] == ref_used and al.a_p == ref_a
    by = {p.key: p for p in progs}
    cands = [p for p in progs if p.n_p >= 1]
    # P_MAX, the cap, the floor min(n_p, 3), the total
    assert len(al.used) <= 6 and all(v <= 8 for v in al.a_p.values()) and al.total <= 20
    assert all(al.a_p[k] >= min(by[k].n_p, 3) and al.a_p[k] <= by[k].n_p for k in al.a_p)
    # reservation: the first candidate of every family present is used
    for fam in FAMILIES:
        fam_c = sorted([p for p in cands if p.label == fam], key=lambda p: ((0 if p.n_p >= 3 else 1), -p.minutes, p.key[2], p.key[0], p.key[1]))
        if fam_c:
            assert fam_c[0].key in al.a_p, fam
    # shortfall: below 20 only when every used programme is at min(n_p, 8)
    if al.total < 20:
        assert all(al.a_p[k] == min(by[k].n_p, 8) for k in al.a_p)
    else:
        assert al.total == 20
    # unused: every programme not used appears once with the reason of 6.5 step 7, in input order
    want = [(p.key, 'no_selectable_window' if p.n_p == 0 else 'beyond_P_MAX') for p in progs if p.key not in al.a_p]
    assert al.unused == want
    # more than six candidates: the programmes beyond P_MAX are the ones the order of step 1 puts last, minus the reserved ones
    if len(cands) > 6:
        assert len(al.used) == 6


def test_UT3_prototype_cross_check_select_ref_from_the_fixture_sources():
    """The reference prototype that produced allocation-examples.json (sources.json, select_ref.py) agrees with the generator on 200 random
    programme sets. The prototype is evidence of the rule, not part of the generator."""
    src = json.loads((S.FIX_LISTEN / 'sources.json').read_text())['scripts']['select_ref.py']
    ns = {}
    exec('\n'.join(src), ns)                                            # noqa: S102 - the fixture's own script (numpy only)
    for seed in range(200):
        progs = random_programmes(1000 + seed)
        used, a, unused = ns['allocate']([dict(key=p.key, label=p.label, minutes=p.minutes, n_p=p.n_p) for p in progs])
        al = LS.allocate(progs)
        assert [p['key'] for p in used] == [p.key for p in al.used], seed
        assert a == al.a_p and [(k, r) for k, r in unused] == al.unused, seed


def test_UT3_programmes_of_a_refused_frequency_block_are_unused_and_counted_in_K():
    """6.5 step 7: K counts the programmes of the refused frequency-blocks, and they are unused with the reason frequency_invalid (the
    allocation never sees them)."""
    ok = [S.synth_programme('b1', 6140, '2026-12-06T18:00:00Z', FAMILIES[0], 30.0, S.tiles_n(4, n_s2=1, a1=2))]
    inv = [{'block_id': 'b2', 'frequency_khz': 6140, 'start_utc': '2026-12-07T18:00:00Z', 'label': FAMILIES[1], 'minutes': 20.0,
            'reasons': ['valid_false']}]
    p1 = LS.build_pass1(ok, inv, len(ok) + len(inv))
    assert p1.K == 2
    assert [u for u in p1.unused] == [{'block_id': 'b2', 'frequency_khz': 6140, 'start_utc': '2026-12-07T18:00:00Z',
                                       'label': FAMILIES[1], 'minutes': 20.0, 'reason': 'frequency_invalid'}]


def test_UT3_step_1_ties_fall_to_block_id_ascending_as_text_with_P_MAX_forcing_the_choice():
    """6.5 step 1: the key is (class of n_p, -minutes, start_utc, block_id, frequency_khz). Eight programmes identical in class, minutes, start_utc,
    label and frequency, different only in block_id, handed over in a scrambled order: the six used are the first six block ids in the order of the
    TEXT ('b10' sorts between 'b1' and 'b2'), in that order, and the two last are beyond_P_MAX (listed in input order)."""
    ids = ['b4', 'b7', 'b2', 'b10', 'b1', 'b6', 'b3', 'b5']
    progs = [P(b, 6140, '2026-12-06T18:00:00Z', FAMILIES[0], 30.0, 5) for b in ids]
    al = LS.allocate(progs)
    assert [p.key[0] for p in al.used] == ['b1', 'b10', 'b2', 'b3', 'b4', 'b5']
    assert al.unused == [(('b7', 6140, '2026-12-06T18:00:00Z'), 'beyond_P_MAX'), (('b6', 6140, '2026-12-06T18:00:00Z'), 'beyond_P_MAX')]
    assert al.total == 20 and [al.a_p[p.key] for p in al.used] == [4, 4, 3, 3, 3, 3], 'step 5 gives the two extra excerpts in the order of step 1'
    # the reserved programme of the family is the first of the order: block 'b1'
    assert al.reserved == [('b1', 6140, '2026-12-06T18:00:00Z')]


def test_UT3_step_1_ties_fall_to_frequency_ascending_when_everything_else_is_equal():
    """Seven programmes of one block identical but for the frequency: with P_MAX = 6 the largest frequency is the one beyond P_MAX."""
    freqs = [7000, 3205, 9000, 6140, 4000, 8000, 5000]
    progs = [P('b1', f, '2026-12-06T18:00:00Z', FAMILIES[1], 20.0, 4) for f in freqs]
    al = LS.allocate(progs)
    assert [p.key[1] for p in al.used] == [3205, 4000, 5000, 6140, 7000, 8000]
    assert al.unused == [(('b1', 9000, '2026-12-06T18:00:00Z'), 'beyond_P_MAX')]
    assert al.reserved == [('b1', 3205, '2026-12-06T18:00:00Z')]


def test_UT3_step_1_block_id_is_compared_before_frequency_and_start_utc_before_block_id():
    """The five fields in their order: (block, frequency) pairs that disagree in the order of the two fields, and a programme that starts earlier
    in a later block."""
    start = '2026-12-06T18:00:00Z'
    progs = [P('b1', 6140, start, FAMILIES[0], 30.0, 5), P('b2', 3205, start, FAMILIES[0], 30.0, 5), P('b1', 3205, start, FAMILIES[0], 30.0, 5),
             P('b2', 6140, start, FAMILIES[0], 30.0, 5)]
    assert [p.key for p in LS.allocate(progs).used] == [('b1', 3205, start), ('b1', 6140, start), ('b2', 3205, start), ('b2', 6140, start)]
    progs = [P('b1', 6140, '2026-12-06T19:00:00Z', FAMILIES[0], 30.0, 5), P('b2', 6140, '2026-12-06T18:00:00Z', FAMILIES[0], 30.0, 5)]
    assert [p.key[0] for p in LS.allocate(progs).used] == ['b2', 'b1']
    # and minutes before start_utc: the longer programme first, whatever the date; a programme with n_p < MIN_PER after one with n_p >= MIN_PER
    progs = [P('b1', 6140, '2026-12-06T18:00:00Z', FAMILIES[0], 10.0, 5), P('b2', 6140, '2026-12-06T19:00:00Z', FAMILIES[0], 40.0, 5),
             P('b3', 6140, '2026-12-06T17:00:00Z', FAMILIES[0], 90.0, 2)]
    assert [p.key[0] for p in LS.allocate(progs).used] == ['b2', 'b1', 'b3']


# ----------------------------------------------------------------------------------------------------------------
# the same three cases through files: replay output -> input stage -> pass 1
# ----------------------------------------------------------------------------------------------------------------
def night_for_case(tmp_path, name):
    """A synthetic night that has the programmes of the fixture case as tile programmes: n_p = the number of tiles."""
    blocks = {}
    for x in FIX[name]['input']:
        windows = 1 if x['n_p'] <= 10 else 2
        c_lo, _ = S.counter_span(x['start_utc'], windows)
        f = blocks.setdefault(x['block'], {}).setdefault(x['khz'], dict(gs=[], programmes=[]))
        f['gs'] += S.programme_groups(c_lo, windows, S.tiles_n(x['n_p'], n_s2=1, a1=2))
        f['programmes'].append(S.programme_entry(x['start_utc'], windows, x['minutes'], x['label']))
    return S.Night(tmp_path, blocks)


@pytest.mark.parametrize('name', sorted(FIX))
def test_UT3_allocation_examples_through_the_input_stage_and_pass_1(tmp_path, name):
    night = night_for_case(tmp_path, name)
    inputs = night.read()
    p1 = LS.run_pass1(inputs)
    want = FIX[name]
    assert [list(up.prog.key) for up in p1.used] == want['used_in_order']
    assert {'|'.join(map(str, up.prog.key)): up.a_p for up in p1.used} == want['a_p']
    assert p1.total == want['total']
    got_unused = [{'key': [u['block_id'], u['frequency_khz'], u['start_utc']], 'reason': u['reason']} for u in p1.unused]
    assert got_unused == want['unused']
    for up in p1.used:
        assert len(up.chosen) == up.a_p and [w.rank for w in up.chosen] == sorted(w.rank for w in up.chosen)
        assert all(w.rank < up.a_p for w in up.chosen) and [w.rank for w in up.pool] == list(range(up.a_p, up.a_p + len(up.pool)))
        assert len(up.pool) == min(4, up.prog.n_p - up.a_p)
    assert p1.K == len(want['input'])


def test_UT3_allocation_is_printed_whatever_the_outcome(tmp_path):
    night = night_for_case(tmp_path, 'B_thin_and_empty')
    p1 = LS.run_pass1(night.read())
    text = '\n'.join(LS.allocation_lines(p1))
    assert 'total 11 excerpts' in text and 'shortfall: 11 < N_EX = 20' in text and 'SUPPLEMENTARY' in text
    assert 'no_selectable_window' in text and 'thin' in text
