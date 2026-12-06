"""Step 4a, word accounting (ANALYSIS-SPEC 4.3, 4.6, 4.7; test T9): the class of a word, the words of a unit, the toy of 4.7 to the
digit, random groups against a plain loop, the identities of 4.3, the N1_hat flag rule of 4.6 and the imputation. Every expected value
is the spec's text (the toy), a plain loop over raw bytes written in the test, or exact arithmetic; nothing is taken from the
implementation's own output."""
import random
from fractions import Fraction

import numpy as np
import pytest

import step4a_support as S
from m1lib import coverage as cv
from m1lib import words as wd


# ------------------------------------------------------------------------------------------------ constants of 0.2 and 4.3

def test_T9_constants_and_class_order():
    assert wd.BIAS_MIN_WORDS == 500
    assert wd.BIAS_MAX == Fraction(5, 100)
    assert wd.CLASS_NAMES == ('ACELP', 'HQ', 'TCX20', 'other')
    assert wd.WORDS_PER_GROUP == 60 == 3 * 20
    assert (wd.E8_LO, wd.E8_HI) == (0xE8, 0xF7)


# ------------------------------------------------------------------------------------------------ the words of one unit

@pytest.mark.parametrize('byte,cls', [
    (0x00, 3), (0x4F, 3), (0x50, 0), (0x9F, 0), (0xA0, 3), (0xE7, 3), (0xE8, 3), (0xF7, 3), (0xF8, 1), (0xFB, 1), (0xFC, 2), (0xFF, 2)])
def test_T9_class_boundaries_of_a_word(byte, cls):
    """ACELP 0x50-0x9F, HQ 0xF8-0xFB, TCX20 0xFC-0xFF, everything else other (4.3), role j mod 4, byte at MODE_POSITIONS[j]."""
    for j in (0, 1, 2, 3, 4, 5, 18, 19):
        modes = [0x00] * 20
        modes[j] = byte
        m = wd.unit_matrix(S.unit_with_modes(modes, seed=j))
        want = np.zeros((4, 4), int)                  # every other word has mode byte 0x00 (class other)
        for i in range(20):
            want[i % 4][3] += 1
        want[j % 4][3] -= 1
        want[j % 4][cls] += 1
        assert np.array_equal(m, want)


def test_T9_unit_matrix_equals_a_plain_loop_on_random_units():
    rng = random.Random(9)
    for trial in range(200):
        modes = [rng.choice(S.MODE_CHOICES + [rng.randrange(256)]) for _ in range(20)]
        u = S.unit_with_modes(modes, seed=trial)
        got = wd.unit_matrix(u)
        assert got.tolist() == S.naive_matrix([u])
        assert wd.unit_e8f7(u) == S.naive_e8f7([u])
        assert wd.unit_e8f7(u) == sum(1 for m in modes if 0xE8 <= m <= 0xF7)
        assert got.sum(axis=1).tolist() == [5, 5, 5, 5]            # five words per role in a unit


def test_T9_other_e8_f7_counts_only_the_e8_to_f7_range():
    """0xE8-0xF7 are class other for mode_mix.classify; the diagnostic counts exactly those bytes (contract C-6)."""
    for b in range(256):
        u = S.unit_with_modes([b] + [0x00] * 19)
        assert wd.unit_e8f7(u) == int(0xE8 <= b <= 0xF7)
        assert wd.unit_matrix(u)[0][S.naive_class(b)] >= 1


def test_T9_unit_matrix_refuses_a_wrong_length():
    with pytest.raises(ValueError):
        wd.unit_matrix(b'\x00' * 715)
    with pytest.raises(ValueError):
        wd.unit_matrix(np.zeros((2, 716), np.uint8))


# ------------------------------------------------------------------------------------------------ the toy of 4.7, to the digit

def toy_row():
    acc = cv.account_classes(S.toy_classes(), 10)
    return acc, cv.make_row([acc], 10)


def test_T9_toy_statuses_and_substrata():
    """4.7: S1 = 4, S1_m8 = 3 (S1_m8hi 3, S1_idle 0, S1_m8lo 1), S2 = 1 (audit fail 1, margin fail 0, rescue 0), S3 = 1, S4 = 0,
    S5 = 2, S6 = 1, S7 = 1 (sum 10)."""
    acc, row = toy_row()
    assert row['S'] == {'S1': 4, 'S2': 1, 'S3': 1, 'S4': 0, 'S5': 2, 'S6': 1, 'S7': 1}
    assert sum(row['S'].values()) == 10 == row['airtime_groups']
    assert (row['S1_m8'], row['S1_m8hi'], row['S1_idle'], row['S1_m8lo']) == (3, 3, 0, 1)
    assert (row['S2_audit_fail'], row['S2_margin_fail'], row['rescue']) == (1, 0, 0)


def test_T9_toy_three_numbers():
    """N1 = (4 + 1) / 10 = 5/10; N1_rec = 5 / (10 - 1) = 5/9; N1_late = 1/10; N1_unit = 21/30 (15 + 3 + 2 + 1 held units);
    N2 = 4/5; N2_m8 = 3/5 and S1_m8 / S1 = 3/4; N3_committer 0/4 and 0/3 (group), 0/6 and 0/6 (word); N3_solved not measured."""
    _acc, row = toy_row()
    assert (row['N1']['num'], row['N1']['den'], row['N1']['value']) == (5, 10, 0.5)
    assert (row['N1_rec']['num'], row['N1_rec']['den']) == (5, 9) and row['N1_rec']['value'] == 5 / 9
    assert (row['N1_late']['num'], row['N1_late']['den']) == (1, 10)
    assert (row['N1_unit']['num'], row['N1_unit']['den']) == (21, 30) and row['N1_unit']['value'] == 0.7
    assert (row['N2']['num'], row['N2']['den'], row['N2']['value']) == (4, 5, 0.8)
    assert (row['N2_m8']['num'], row['N2_m8']['den']) == (3, 5)
    assert (row['S1_m8'], row['S']['S1']) == (3, 4)                                   # S1_m8 / S1 = 3/4
    n3 = row['N3_committer']
    assert [(n3[k]['num'], n3[k]['den']) for k in ('group', 'm8_group', 'word', 'm8_word')] == [(0, 4), (0, 3), (0, 6), (0, 6)]
    assert n3['committer'] == 'off' and row['N3_solved'] == 'not_measured'
    assert row['label_caveat'] == '' and 'music_qualified' not in row


def test_T9_toy_site_alone_and_mixed_receiver_plumbing():
    """The toy gives no single-site numbers; the test assigns them (see toy_classes) and checks the sums reach the row:
    jl1edu alone g0 g1 g3 (3), edo alone g2 g3 (2), mixed_receiver 1 (g4), each over 250 n_w = 10."""
    _acc, row = toy_row()
    assert (row['N1_site']['jl1edu']['num'], row['N1_site']['jl1edu']['den']) == (3, 10)
    assert (row['N1_site']['edo']['num'], row['N1_site']['edo']['den']) == (2, 10)
    assert row['mixed_receiver'] == 1


def test_T9_toy_words():
    """Wrx = [260, 10, 30, 0] (60 x 5); Wkeyed = [200, 10, 30, 0]; Waf = [60, 0, 0, 0]; Wmf = 0 (Wrx = Wkeyed + Waf + Wmf per class);
    N2_ACELP = 200/260, N2_HQ = 10/10, N2_TCX20 = 30/30; R0 = [50, 3, 7, 0]; R1 = [51, 3, 6, 0]; R1_8 = [39, 0, 6, 0]; R23 = [99, 4, 17,
    0]; R23_8 = [73, 0, 17, 0]; E3 = 6; E3_8 = 6; Wresc = 0; Wlate = [60, 0, 0, 0]; Wpart = [60, 0, 0, 0]; Wany = [380, 10, 30, 0]."""
    _acc, row = toy_row()
    w = row['words']
    assert w['Wrx'] == [260, 10, 30, 0] and sum(w['Wrx']) == 300 == 60 * 5
    assert w['Wkeyed'] == [200, 10, 30, 0] and sum(w['Wkeyed']) == 240
    assert w['Waf'] == [60, 0, 0, 0] and w['Wmf'] == [0, 0, 0, 0] and w['Wresc'] == [0, 0, 0, 0]
    assert [a == b + c + d for a, b, c, d in zip(w['Wrx'], w['Wkeyed'], w['Waf'], w['Wmf'])] == [True] * 4
    assert w['R0'] == [50, 3, 7, 0] and sum(w['R0']) == 60 == 15 * 4
    assert w['R1'] == [51, 3, 6, 0] and sum(w['R1']) == 60
    assert w['R1_8'] == [39, 0, 6, 0] and sum(w['R1_8']) == 45 == 15 * 3
    assert w['R23'] == [99, 4, 17, 0] and sum(w['R23']) == 120 == 30 * 4
    assert w['R23_8'] == [73, 0, 17, 0] and sum(w['R23_8']) == 90 == 30 * 3
    assert [r0 + r1 + r23 for r0, r1, r23 in zip(w['R0'], w['R1'], w['R23'])] == w['Wkeyed']
    assert (w['E3'], w['E3_8']) == (6, 6) and w['other_e8_f7'] == 0
    assert w['Wlate'] == [60, 0, 0, 0] and w['Wpart'] == [60, 0, 0, 0]
    assert w['Wany'] == [380, 10, 30, 0] and sum(w['Wany']) == 420
    assert [(e['class'], e['num'], e['den']) for e in row['N2_words']] == [
        ('ACELP', 200, 260), ('HQ', 10, 10), ('TCX20', 30, 30), ('other', 0, 0)]
    assert row['N2_words'][3]['value'] is None and row['N2_words'][1]['value'] == 1.0


def test_T9_toy_n1_hat_and_the_flag_rule():
    """s = [0.9048, 0.0238, 0.0714, 0]; imputed airtime words 600 s_k = [542.86, 14.29, 42.86, 0]; N1_hat = [260 / 542.86 = 0.479,
    10 / 14.29 = 0.700, 30 / 42.86 = 0.700]; b_ACELP = 260/300 - 60/60 = -0.133 (printed); every class has Wrx < 500, so all three are
    flagged unreliable with reason few_words."""
    acc, row = toy_row()
    s = [Fraction(380, 420), Fraction(10, 420), Fraction(30, 420), Fraction(0)]
    assert [round(float(x), 4) for x in s] == [0.9048, 0.0238, 0.0714, 0.0]
    imputed = wd.imputed_airtime_words([acc.tally], 10)
    assert [round(float(600 * x), 2) for x in s] == [542.86, 14.29, 42.86, 0.0]
    assert imputed == [600 * x for x in s]
    h = row['N1_hat']
    assert [e['class'] for e in h] == ['ACELP', 'HQ', 'TCX20', 'other']
    assert [round(e['value'], 3) for e in h[:3]] == [0.479, 0.700, 0.700] and h[3]['value'] is None
    assert h[0]['value'] == pytest.approx(260 / (600 * 380 / 420), rel=1e-15)
    assert round(h[0]['bias'], 3) == -0.133 and h[0]['bias'] == pytest.approx(260 / 300 - 60 / 60, abs=1e-15)
    assert all(e['imputed'] is True for e in h)
    assert [(e['reliable'], e['reason']) for e in h] == [(False, 'few_words')] * 4


def test_T9_toy_identities_hold_and_a_planted_break_is_named():
    acc, _row = toy_row()
    counts = dict(acc.S)
    counts['S1_m8'] = acc.S1_m8
    assert wd.identity_violations(acc.tally, counts, acc.held_units_s5) == []
    assert acc.held_units_s5 == 3 and acc.tally.Wpart.sum() == 20 * 3
    bad = {'S1': 4, 'S2': 1, 'S3': 1, 'S4': 0, 'S1_m8': 4}                            # one more M8-usable group than there is
    assert 'sum_R1_8_15_S1_m8' in wd.identity_violations(acc.tally, bad, 3)
    assert 'sum_Wpart_20_units_S5' in wd.identity_violations(acc.tally, counts, 4)
    t = wd.sum_tallies([acc.tally])
    t.Wmf[0] += 1
    assert 'Wrx_eq_Wkeyed_Waf_Wmf' in wd.identity_violations(t, counts, 3)
    t = wd.sum_tallies([acc.tally])
    t.Wresc[1] += 1
    assert 'Wresc_le_Waf' in wd.identity_violations(t, counts, 3)
    t = wd.sum_tallies([acc.tally])
    t.R1_8[0] += 40
    assert 'R1_8_le_R1' in wd.identity_violations(t, counts, 3)


# ------------------------------------------------------------------------------------------------ the tally refuses bad input

def test_T9_tally_add_refuses_what_the_rules_cannot_produce():
    t = wd.WordTally()
    z = np.zeros((4, 4), int)
    with pytest.raises(ValueError):
        t.add('S8', None, None, 0, z)
    with pytest.raises(ValueError):
        t.add('S1', None, None, 0, z)                              # an S1 group needs a stratum
    with pytest.raises(ValueError):
        t.add('S1', 'm8x', None, 0, z)
    with pytest.raises(ValueError):
        t.add('S2', None, None, 0, z)                              # an S2 group needs its kind
    with pytest.raises(ValueError):
        t.add('S2', None, 'margin_fail', 1, z)                     # a rescue group is an audit failure
    with pytest.raises(ValueError):
        t.add('S5', None, None, 0, np.zeros((3, 4), int))
    assert not any(getattr(t, n).any() for n in ('Wrx', 'Wkeyed', 'Wlate', 'Wpart')) and t.other_e8_f7 == 0


def test_T9_rescue_words_are_a_subset_of_the_audit_failure_words():
    t = wd.WordTally()
    m = np.array([[3, 1, 1, 0]] * 4)
    t.add('S2', None, 'audit_fail', 1, m, e8f7=2)
    t.add('S2', None, 'audit_fail', 0, m, e8f7=1)
    t.add('S2', None, 'margin_fail', 0, m)
    assert t.Waf.tolist() == [24, 8, 8, 0] and t.Wresc.tolist() == [12, 4, 4, 0] and t.Wmf.tolist() == [12, 4, 4, 0]
    assert t.Wrx.tolist() == [36, 12, 12, 0] and t.Wkeyed.tolist() == [0, 0, 0, 0] and t.other_e8_f7 == 3
    assert t.Wany.tolist() == t.Wrx.tolist()


# ------------------------------------------------------------------------------------------------ random groups

@pytest.mark.parametrize('seed', range(40))
def test_T9_random_groups_tally_equals_a_plain_loop_and_identities_hold(seed):
    rng = random.Random(seed)
    statuses, matrices, e8s, strata, kinds, rescues, held_s5 = [], [], [], [], [], [], 0
    t = wd.WordTally()
    for i in range(rng.randrange(1, 60)):
        st = rng.choice(['S1', 'S1', 'S1', 'S2', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7'])
        n_units = {'S1': 3, 'S2': 3, 'S3': 3, 'S4': 3, 'S5': rng.choice([1, 2]), 'S6': 0, 'S7': 0}[st]
        units = [S.unit_with_modes(S.random_modes(rng, rng.choice(S.POOLS)), seed=seed * 1000 + i * 3 + k) for k in range(n_units)]
        mat = S.naive_matrix(units) if units else [[0] * 4 for _ in range(4)]
        e8 = S.naive_e8f7(units)
        sr = rng.choice(['m8hi', 'idle', 'm8lo']) if st == 'S1' else None
        kd = rng.choice(['audit_fail', 'margin_fail']) if st == 'S2' else None
        rs = int(kd == 'audit_fail' and rng.random() < 0.3)
        got = wd.units_matrix(units)
        assert got.tolist() == mat
        t.add(st, sr, kd, rs, got, wd.unit_e8f7(units[0]) + sum(wd.unit_e8f7(u) for u in units[1:]) if units else 0)
        statuses.append(st); matrices.append(mat); e8s.append(e8); strata.append(sr); kinds.append(kd); rescues.append(rs)
        if st == 'S5':
            held_s5 += n_units
    want, other = S.naive_tallies(statuses, matrices, e8s, strata, kinds, rescues)
    for name, vec in want.items():
        assert getattr(t, name).tolist() == vec, name
    assert t.other_e8_f7 == other
    assert t.E3 == want['R1'][2] and t.E3_8 == want['R1_8'][2]
    assert t.Wany.tolist() == [a + b + c for a, b, c in zip(want['Wrx'], want['Wlate'], want['Wpart'])]
    n = {s: statuses.count(s) for s in ('S1', 'S2', 'S3', 'S4')}
    n['S1_m8'] = sum(1 for s, sr in zip(statuses, strata) if s == 'S1' and sr in ('m8hi', 'idle'))
    assert wd.identity_violations(t, n, held_s5) == []


def test_T9_tallies_are_summable_across_windows():
    rng = random.Random(77)
    parts = []
    for w in range(4):
        t = wd.WordTally()
        for i in range(10):
            m = np.array([[rng.randrange(4) for _ in range(4)] for _ in range(4)])
            t.add(rng.choice(['S1', 'S2', 'S5']), 'm8hi', 'audit_fail', 0, m, e8f7=rng.randrange(3))
        parts.append(t)
    total = wd.sum_tallies(parts)
    for name in ('Wrx', 'Wkeyed', 'R0', 'R1', 'R1_8', 'R23', 'R23_8', 'Waf', 'Wmf', 'Wresc', 'Wlate', 'Wpart'):
        assert getattr(total, name).tolist() == np.sum([getattr(p, name) for p in parts], axis=0).tolist()
    assert total.other_e8_f7 == sum(p.other_e8_f7 for p in parts)
    assert wd.sum_tallies([]).Wrx.tolist() == [0, 0, 0, 0]


# ------------------------------------------------------------------------------------------------ N1_hat and its flag rule (4.6)

def tally_with(wrx, wpart, wany_extra=(0, 0, 0, 0)):
    t = wd.WordTally()
    t.Wrx = np.array(wrx, dtype=np.int64)
    t.Wpart = np.array(wpart, dtype=np.int64)
    t.Wlate = np.array(wany_extra, dtype=np.int64)
    return t


def test_T9_flag_rule_few_words_boundary_is_500():
    """Wrx[k] < 500 is few_words, 500 is tested for bias (4.6; BIAS_MIN_WORDS = 500)."""
    t = tally_with([499, 500, 600, 0], [499, 500, 600, 0])
    h = wd.n1_hat([t], 250)
    assert (h[0]['reliable'], h[0]['reason']) == (False, 'few_words') and h[0]['bias'] == 0.0     # b_k still printed
    assert (h[1]['reliable'], h[1]['reason']) == (True, None)
    assert (h[2]['reliable'], h[2]['reason']) == (True, None)
    assert (h[3]['reliable'], h[3]['reason']) == (False, 'few_words')


def test_T9_flag_rule_equal_mixes_are_reliable():
    t = tally_with([1000, 0, 0, 0], [30, 0, 0, 0])                              # both mixes are all ACELP: b = 0
    h = wd.n1_hat([t], 250)
    assert (h[0]['reliable'], h[0]['bias']) == (True, 0.0)


def test_T9_flag_rule_bias_boundary_exactly_0_05_is_reliable_and_beyond_is_not():
    """|b_k| <= 0.05 is reliable. Received mix 1100 : 900 (0.55 : 0.45) against a partial mix 1000 : 1000 gives b = +0.05 and -0.05
    exactly (the comparison is exact, not a float one); one more received ACELP word moves both beyond 0.05 (reason bias)."""
    t = tally_with([1100, 900, 0, 0], [1000, 1000, 0, 0])
    h = wd.n1_hat([t], 250)
    assert wd.bias(t)[0] == Fraction(1, 20) and wd.bias(t)[1] == Fraction(-1, 20)
    assert [(e['reliable'], e['reason']) for e in h[:2]] == [(True, None), (True, None)]
    t = tally_with([1101, 900, 0, 0], [1000, 1000, 0, 0])
    h = wd.n1_hat([t], 250)
    assert wd.bias(t)[0] > Fraction(1, 20) and wd.bias(t)[1] < Fraction(-1, 20)
    assert [(e['reliable'], e['reason']) for e in h[:2]] == [(False, 'bias'), (False, 'bias')]
    assert h[0]['bias'] == float(Fraction(1101, 2001) - Fraction(1, 2))
    t = tally_with([1099, 900, 0, 0], [1000, 1000, 0, 0])                       # just inside: 1099/1999 - 1/2 < 0.05
    assert [e['reliable'] for e in wd.n1_hat([t], 250)[:2]] == [True, True]


def test_T9_flag_rule_one_rule_few_words_wins_over_bias():
    t = tally_with([400, 100, 0, 0], [100, 400, 0, 0])             # huge bias, but Wrx[0] = 400 < 500 and Wrx[1] = 100 < 500
    h = wd.n1_hat([t], 250)
    assert [e['reason'] for e in h[:2]] == ['few_words', 'few_words']
    assert abs(h[0]['bias']) > 0.05


def test_T9_flag_rule_without_held_partial_words_the_bias_cannot_be_tested():
    """A row with plenty of received words and no held word in an S5 group has no b_k. The spec gives no reason for it: the
    implementation reports bias null, unreliable, reason bias_untestable (spec issue of step 4a)."""
    t = tally_with([2000, 600, 0, 0], [0, 0, 0, 0])
    h = wd.n1_hat([t], 250)
    assert [e['bias'] for e in h] == [None] * 4
    assert (h[0]['reliable'], h[0]['reason']) == (False, 'bias_untestable')
    t = tally_with([0, 0, 0, 0], [10, 0, 0, 0])
    assert [e['reason'] for e in wd.n1_hat([t], 250)] == ['few_words'] * 4


def test_T9_imputation_uses_the_class_mix_of_every_window_not_of_the_row():
    """N1_hat_k = sum_w Wrx[k](w) / sum_w 15000 s_k(w), s_k(w) = Wany[k](w) / sum_j Wany[j](w) (4.6). Two windows with different
    mixes: the row-level mix would give another denominator."""
    t1 = tally_with([3000, 0, 0, 0], [0, 0, 0, 0], (1000, 0, 0, 0))            # Wany = [4000, 0, 0, 0]
    t2 = tally_with([0, 0, 2000, 0], [0, 1000, 0, 0], (0, 0, 0, 0))            # Wany = [0, 1000, 2000, 0]
    h = wd.n1_hat([t1, t2], 250)
    den_acelp = Fraction(15000)                                                 # window 1: s = 1; window 2: 0
    den_hq = 15000 * Fraction(1000, 3000)
    den_tcx = 15000 * Fraction(2000, 3000)
    assert h[0]['value'] == float(Fraction(3000) / den_acelp) == 0.2
    assert h[1]['value'] is None or h[1]['value'] == 0.0                         # Wrx[HQ] = 0 over 5000 imputed words
    assert h[1]['value'] == 0.0
    assert h[2]['value'] == float(Fraction(2000) / den_tcx) == 0.2
    row_mix_acelp = Fraction(4000, 7000)                                         # what a row-level mix would give
    assert float(Fraction(3000) / (2 * 15000 * row_mix_acelp)) != h[0]['value']
    # order of the windows does not matter (exact arithmetic)
    assert wd.n1_hat([t2, t1], 250) == h


def test_T9_a_window_with_nothing_delivered_adds_no_imputed_airtime():
    t1 = tally_with([3000, 0, 0, 0], [0, 0, 0, 0])
    empty = wd.WordTally()
    assert wd.n1_hat([t1, empty], 250)[0]['value'] == wd.n1_hat([t1], 250)[0]['value'] == 0.2
    assert wd.n1_hat([empty], 250)[0]['value'] is None
    assert wd.n1_hat([], 250)[0]['value'] is None


def test_T9_imputed_airtime_scales_with_the_counters_on_air():
    """15000 = 250 x 60 words per window; the toy uses 10 x 60 = 600."""
    t1 = tally_with([10, 0, 0, 0], [0, 0, 0, 0])
    assert wd.imputed_airtime_words([t1], 250) == [Fraction(15000), 0, 0, 0]
    assert wd.imputed_airtime_words([t1], 10) == [Fraction(600), 0, 0, 0]
    assert wd.imputed_airtime_words([t1, t1], 250)[0] == 30000
