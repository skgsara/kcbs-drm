"""Step 4a, the three numbers, the coverage rows and the programme parity (ANALYSIS-SPEC 4.1, 4.4, 4.5, 4.6, 6.2; test T13): ratios
and Clopper-Pearson intervals, rows of every kind over a synthetic eleven-window block (two edge windows, a window with no units, a
recorder gap), the programmes against an independent call of mode_mix, the music caption, the status table and the groups rows.

Expected values come from the spec text (the caption, the formulas of 4.4, the toy), a bisection written here for the interval, plain
loops over raw events for every count, an independent copy of mode_mix loaded from its file, and exact arithmetic; nothing is the
implementation's own output."""
import csv
import importlib.util
import io
import json
import math
import random
import re
from collections import Counter
from fractions import Fraction

import numpy as np
import pytest

import step4a_support as S
from m1lib import clock as clk
from m1lib import contract
from m1lib import coverage as cv
from m1lib import groups as grp
from m1lib import interface
from m1lib import keys as keymod
from m1lib import merge as mg
from m1lib import taxonomy as tx
from m1lib import units as unitsmod

# ------------------------------------------------------------------------------------------------ an independent mode_mix

_spec = importlib.util.spec_from_file_location('mode_mix_independent_copy', S.M1 / 'mode_mix.py')
MM = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MM)

CAPTION = ('Music figures cover well-received music only: windows with at least 2,000 received words, in programmes with at least two '
           'such windows. Music heard through weaker reception is not in this row; %d of %d music windows qualified.')
MUSIC = ('music-TCX-heavy', 'music-HQ-heavy', 'music-mixed')
ALL_LABELS = ('speech',) + MUSIC + ('too-few-words',)


# ------------------------------------------------------------------------------------------------ ratios and intervals

def test_ratio_is_an_integer_pair_and_a_decimal_and_null_without_a_denominator():
    assert cv.ratio(5, 10) == {'num': 5, 'den': 10, 'value': 0.5}
    assert cv.ratio(1, 3)['value'] == 1 / 3
    assert cv.ratio(0, 0) == {'num': 0, 'den': 0, 'value': None}                       # null, never 0
    assert cv.ratio(7, 0)['value'] is None
    r = cv.ratio(np.int64(3), np.int64(4))
    assert type(r['num']) is int and type(r['den']) is int and r['value'] == 0.75        # plain ints (json-able)


def _binom_cdf(k, n, p):
    """P(X <= k) for X ~ Binomial(n, p), 0 < p < 1, summed in log space so n of a few thousand does not overflow."""
    lg = math.lgamma
    return sum(math.exp(lg(n + 1) - lg(i + 1) - lg(n - i + 1) + i * math.log(p) + (n - i) * math.log1p(-p)) for i in range(0, k + 1))


def _bisect(f, lo, hi):
    for _ in range(100):
        mid = (lo + hi) / 2
        if f(mid):
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def reference_cp(x, n, alpha=0.05):
    """Exact two-sided interval by bisection on the binomial tails: lower p with P(X >= x) = alpha/2, upper p with P(X <= x) = alpha/2."""
    lo = 0.0 if x == 0 else _bisect(lambda p: 1 - _binom_cdf(x - 1, n, p) >= alpha / 2, 0.0, 1.0)
    hi = 1.0 if x == n else _bisect(lambda p: _binom_cdf(x, n, p) <= alpha / 2, 0.0, 1.0)
    return lo, hi


@pytest.mark.parametrize('x,n', [(65, 71), (506, 552), (4, 5), (1, 10), (0, 250), (250, 250), (71, 250), (3, 400), (1, 1), (0, 1), (5, 10)])
def test_clopper_pearson_equals_an_independent_bisection_and_scipy_exact(x, n):
    lo, hi = cv.clopper_pearson(x, n)
    rlo, rhi = reference_cp(x, n)
    assert lo == pytest.approx(rlo, abs=1e-9) and hi == pytest.approx(rhi, abs=1e-9)
    from scipy.stats import binomtest
    ci = binomtest(x, n).proportion_ci(confidence_level=0.95, method='exact')
    assert lo == pytest.approx(ci.low, abs=1e-9) and hi == pytest.approx(ci.high, abs=1e-9)
    assert 0.0 <= lo <= x / n <= hi <= 1.0


@pytest.mark.parametrize('n', [1, 2, 5, 71, 250, 1500])
def test_clopper_pearson_boundaries_are_exact_with_no_zero_shape_parameter(n):
    """4.4: x = 0 gives the lower bound 0 and x = n the upper bound 1; the other bound has the closed form 1 - (a/2)^(1/n) or (a/2)^(1/n)."""
    lo, hi = cv.clopper_pearson(0, n)
    assert lo == 0.0 and hi == pytest.approx(1 - 0.025 ** (1 / n), rel=1e-9)
    lo, hi = cv.clopper_pearson(n, n)
    assert hi == 1.0 and lo == pytest.approx(0.025 ** (1 / n), rel=1e-9)


def test_clopper_pearson_none_without_trials_and_refuses_x_outside_0_n():
    assert cv.clopper_pearson(0, 0) is None
    for x, n in ((-1, 5), (6, 5), (1, 0)):
        with pytest.raises(ValueError):
            cv.clopper_pearson(x, n)
    r = cv.ratio_ci(0, 0)
    assert r == {'num': 0, 'den': 0, 'value': None, 'ci95': None}
    r = cv.ratio_ci(65, 71)
    assert (r['num'], r['den'], r['value']) == (65, 71, 65 / 71) and r['ci95'][0] < 65 / 71 < r['ci95'][1]


# ------------------------------------------------------------------------------------------------ an empty row, refusals of a row

def test_an_empty_row_has_null_ratios_and_zero_counts():
    row = cv.make_row([])
    assert row['windows'] == 0 and row['airtime_groups'] == 0 and set(row['S'].values()) == {0}
    for k in ('N1', 'N1_rec', 'N1_unit', 'N1_late', 'N2', 'N2_m8'):
        assert row[k]['value'] is None and row[k]['den'] == 0, k
    assert row['N1']['ci95'] is None and row['N2']['ci95'] is None
    assert all(v['value'] is None for v in row['N1_site'].values())
    assert all(e['value'] is None and e['den'] == 0 for e in row['N2_words'])
    assert [(e['value'], e['reliable'], e['reason']) for e in row['N1_hat']] == [(None, False, 'few_words')] * 4
    assert row['words']['Wrx'] == [0, 0, 0, 0] and row['words']['E3'] == 0
    assert row['N3_committer']['group'] == {'num': 0, 'den': 0, 'value': None} and row['N3_committer']['committer'] == 'off'


def test_make_row_refuses_accounts_that_do_not_fill_the_counters_on_air():
    acc = cv.account_classes(S.toy_classes(), 10)                                  # a ten-counter mini window
    with pytest.raises(tx.PartitionError):
        cv.make_row([acc])                                                         # 250 per window expected
    assert cv.make_row([acc], 10)['airtime_groups'] == 10


def test_account_classes_refuses_a_missing_duplicate_or_unknown_status_and_a_broken_identity():
    toy = S.toy_classes()
    with pytest.raises(tx.PartitionError):
        cv.account_classes(toy[:-1], 10)
    dup = toy[:-1] + [toy[0]]
    with pytest.raises(tx.PartitionError):
        cv.account_classes(dup, 10)
    odd = toy[:-1] + [tx.GroupClass(**dict(toy[-1].__dict__, status='S9'))]
    with pytest.raises(tx.PartitionError):
        cv.account_classes(odd, 10)
    short = toy[:]                                                                 # an S1 group with 59 words: Wkeyed != 60 S1
    m = toy[1].matrix.copy()
    m[0][0] -= 1
    short[1] = tx.GroupClass(**dict(toy[1].__dict__, matrix=m))
    with pytest.raises(cv.AccountingError) as e:
        cv.account_classes(short, 10)
    assert 'sum_Wrx_60_S1_S2' in str(e.value) and 'sum_Wkeyed_60_S1' in str(e.value)
    wrong = toy[:]                                                                 # an M8-usable S1 group marked m8lo: S1 strata no longer add up
    wrong[3] = tx.GroupClass(**dict(toy[3].__dict__, status='S2', stratum=None, s2_kind='margin_fail'))
    acc = cv.account_classes(wrong, 10)                                            # consistent: an S2 margin-fail group is fine
    assert acc.S['S2'] == 2 and acc.S2_margin_fail == 1 and acc.S2_audit_fail == 1


def test_is_music_window_is_the_unrounded_integer_test_of_4_4():
    """A window with 7494 transform words of 15000 (share 0.4996, printed as 0.5) is not music; 7500 of 15000 is; any word count counts;
    no word is no music window."""
    def row(words, hq, tcx):
        return {'words': words, 'hq': hq, 'tcx20': tcx}

    assert not cv.is_music_window(row(15000, 100, 7394))
    assert cv.is_music_window(row(15000, 100, 7400))
    assert cv.is_music_window(row(14998, 0, 7499))
    assert not cv.is_music_window(row(14999, 0, 7499))
    assert round(7494 / 15000, 3) == 0.5 and round(7497 / 15000, 3) == 0.5      # printed as 0.5, still not music
    assert not cv.is_music_window(row(15000, 0, 7497)) and cv.is_music_window(row(15000, 0, 7500))
    assert cv.is_music_window(row(1, 1, 0)) and cv.is_music_window(row(2, 0, 1)) and not cv.is_music_window(row(3, 0, 1))
    assert not cv.is_music_window(row(0, 0, 0))


def test_the_caption_is_the_fixed_wording_of_4_4_with_n_and_m_substituted():
    assert cv.caveat(4, 7) == CAPTION % (4, 7)
    assert cv.caveat(0, 0) == CAPTION % (0, 0)
    assert '2,000' in cv.CAVEAT_TEMPLATE and cv.CAVEAT_TEMPLATE.isascii()


# ------------------------------------------------------------------------------------------------ the synthetic block

KD = {S.JL: 3690939000, S.EDO: 3718186000}
KINDS = ('acc', 'lo', 'mf', 'acc', 'af', 'idle', 'acc', 'rescue', 'lo', 'acc')
SITE_CYCLE = (S.JL, S.EDO, 'mix', S.JL)
PARTIAL_KINDS = ('p0', 'p02', 'p0', 'p02')
LATE_FLAGS = (True, False, True)
POOLS = {'TCX': (0xFC, 0xFD, 0xFF), 'HQ': (0xF8, 0xF9, 0xFB), 'mixed': (0xF8, 0xFC), 'speech': (0x50, 0x6A, 0x9F)}
ACELP = (0x50, 0x70)
# (label pool, complete groups): the labels the plan means to produce; 11 windows, the first and the last are edge windows
PLAN = [('TCX', 40), ('TCX', 40), ('TCX', 40), ('HQ', 40), ('HQ', 40), ('mixed', 40), ('TCX', 10), (None, 0), ('speech', 40),
        ('HQ', 40), ('HQ', 40)]
PLAN_LABELS = ['music-TCX-heavy', 'music-TCX-heavy', 'music-TCX-heavy', 'music-HQ-heavy', 'music-HQ-heavy', 'music-mixed',
               'too-few-words', 'too-few-words', 'speech', 'music-HQ-heavy', 'music-HQ-heavy']
W0 = 5988072
NW = len(PLAN)


def facts_for(kind, c):
    base = dict(counter=c, accepted=True, choice=0, alt_choice=-1, rescue=0, margin5=8.0, margin8=8.0, prov='text', prev_used=False)
    base.update({'acc': {}, 'lo': dict(margin8=3.0), 'idle': dict(prov='idle', margin5=None, margin8=None),
                 'mf': dict(accepted=False, margin5=4.0, margin8=4.0), 'af': dict(accepted=False, choice=-1, margin5=9.0, margin8=9.0),
                 'rescue': dict(accepted=False, choice=-1, alt_choice=3, rescue=1, margin5=9.0, margin8=9.0)}[kind])
    return tx.make_facts(**base)


def full_events(c, site, pool, seed):
    if site == 'mix':                                          # phases 0 and 1 from jl1edu, phase 2 from edo: a mixed-receiver group
        ev = S.in_time_events(c, S.JL, seed, pool, KD[S.JL])
        ev[2] = S.in_time_events(c, S.EDO, seed, pool, KD[S.EDO])[2]
        return ev
    return S.in_time_events(c, site, seed, pool, KD[site])


class Design:
    """One counter of the block as the test constructs it: its events and what a plain reading of 3.3 and 4.2 says about it."""
    def __init__(self, c, status, events, units, held_units, in_time_units, site_alone, mixed, stratum=None, s2_kind=None, rescue=0,
                 facts=None, late=None):
        self.counter, self.status, self.events, self.units = c, status, events, units
        self.held_units, self.in_time_units, self.site_alone, self.mixed = held_units, in_time_units, site_alone, mixed
        self.stratum, self.s2_kind, self.rescue, self.facts, self.late = stratum, s2_kind, rescue, facts, late


def design_window(w, pool_name, n_full, seed):
    out = []
    if pool_name is None:
        return out
    cs = S.window_counters_naive(w)
    i = 0
    for k in range(n_full):
        c = cs[i]
        i += 1
        kind, site = KINDS[k % len(KINDS)], SITE_CYCLE[k % len(SITE_CYCLE)]
        ev = full_events(c, site, POOLS[pool_name], seed + k)
        units = [ev[p][0][2] for p in range(3)]
        f = facts_for(kind, c)
        st = 'S1' if kind in ('acc', 'lo', 'idle') else 'S2'
        stratum = {'acc': 'm8hi', 'lo': 'm8lo', 'idle': 'idle'}.get(kind)
        s2 = {'mf': 'margin_fail', 'af': 'audit_fail', 'rescue': 'audit_fail'}.get(kind)
        alone = {S.JL: site == S.JL, S.EDO: site == S.EDO}
        out.append(Design(c, st, {c: ev}, units, 3, 3, alone, site == 'mix', stratum, s2, int(kind == 'rescue'), f))
    for k, kind in enumerate(PARTIAL_KINDS):
        c = cs[i]
        i += 1
        ev = S.in_time_events(c, S.JL, seed + 100 + k, ACELP, KD[S.JL])
        ev = {0: ev[0]} if kind == 'p0' else {0: ev[0], 2: ev[2]}
        units = [ev[p][0][2] for p in sorted(ev)]
        out.append(Design(c, 'S5', {c: ev}, units, len(ev), 0 if kind == 'p0' else 2, {S.JL: False, S.EDO: False}, False))
    for k, flag in enumerate(LATE_FLAGS):
        c = cs[i]
        i += 1
        ev = S.in_time_events(c, S.JL, seed + 200 + k, ACELP, KD[S.JL])
        t, s, d = ev[0][0]
        ev[0] = [(t + 6000000000, s, d)]                       # phase 0 beyond the cutoff: all three held, not complete in time
        units = [ev[p][0][2] for p in range(3)]
        out.append(Design(c, 'S3' if flag else 'S4', {c: ev}, units, 3, 2, {S.JL: False, S.EDO: False}, False, late=flag))
    return out


def build_block():
    designs = {}
    for k, (pool, n_full) in enumerate(PLAN):
        for d in design_window(W0 + k, pool, n_full, 1000 * k):
            designs[d.counter] = d
    events = {}
    for d in designs.values():
        events.update(d.events)
    b0 = W0 * S.W_MS + 61000
    b1 = (W0 + NW) * S.W_MS - 61000
    windows = clk.block_windows(b0, b1)
    ns = 1000000
    cells_naive = [([(b0 * ns, (W0 + 7) * S.W_MS * ns + 100 * 10 ** 9)], KD[S.JL]),                # jl1edu: up to 100 s into window 7
                   ([((W0 + 7) * S.W_MS * ns + 150 * 10 ** 9, (b1 - 10000) * ns)], KD[S.EDO])]    # edo from 150 s into window 7
    cells = [clk.CoverageCell(S.SITE_STEM[S.JL], cells_naive[0][0], KD[S.JL]), clk.CoverageCell(S.SITE_STEM[S.EDO], cells_naive[1][0], KD[S.EDO])]
    res = mg.merge_frequency(S.sources_from_events(events))
    facts = {c: d.facts for c, d in designs.items() if d.facts is not None}
    late = {c: d.late for c, d in designs.items() if d.late is not None}
    blk = tx.classify_block(windows, res.groups, facts, late, cells)
    accs = cv.window_accounts(blk)
    units = {}
    for c, g in res.groups.items():
        for p, du in g.du_any.items():
            units[(c, p)] = np.frombuffer(du, dtype=np.uint8)
    rows, outside = clk.label_rows(units, windows)
    assert outside == 0
    return dict(designs=designs, events=events, windows=windows, cells=cells, cells_naive=cells_naive, res=res, facts=facts, late=late,
                blk=blk, accs=accs, units=units, label_rows=rows, b0=b0, b1=b1)


@pytest.fixture(scope='module')
def B():
    return build_block()


def naive_label(words, hq, tcx):
    """The label of mode_mix.label() as plain integer comparisons (plan section 3): MIN_WORDS 2000, MUSIC_SHARE 0.50, FAMILY_SHARE 0.60."""
    transform = hq + tcx
    if words < 2000:
        return 'too-few-words'
    if 2 * transform < words:
        return 'speech'
    if 10 * tcx >= 6 * transform:
        return 'music-TCX-heavy'
    if 10 * hq >= 6 * transform:
        return 'music-HQ-heavy'
    return 'music-mixed'


def expected_windows(B):
    """Per window: the plain-loop expectations from the designs, the recorder cells and the raw bytes."""
    out = []
    for k, w in enumerate(B['windows']):
        cs = S.window_counters_naive(w.index)
        statuses, mats, e8s, strata, kinds, rescues = [], [], [], [], [], []
        acc = Counter()
        site = {S.JL: 0, S.EDO: 0}
        units_held = units_in_time = groups_with_data = held_s5 = mixed = 0
        all_units = []
        for c in cs:
            d = B['designs'].get(c)
            if d is None:
                st = 'S6' if S.naive_covered(c, B['cells_naive']) else 'S7'
                statuses.append(st), mats.append([[0] * 4] * 4), e8s.append(0), strata.append(None), kinds.append(None), rescues.append(0)
                acc[st] += 1
                continue
            statuses.append(d.status), mats.append(S.naive_matrix(d.units)), e8s.append(S.naive_e8f7(d.units))
            strata.append(d.stratum), kinds.append(d.s2_kind), rescues.append(d.rescue)
            acc[d.status] += 1
            units_held += d.held_units
            units_in_time += d.in_time_units
            groups_with_data += 1
            held_s5 += d.held_units if d.status == 'S5' else 0
            mixed += int(d.mixed)
            for s in (S.JL, S.EDO):
                site[s] += int(d.site_alone[s])
            all_units += d.units
        tal, other = S.naive_tallies(statuses, mats, e8s, strata, kinds, rescues)
        mat = S.naive_matrix(all_units) if all_units else [[0] * 4] * 4
        classes = [sum(mat[r][k2] for r in range(4)) for k2 in range(4)]
        words = sum(classes)
        out.append(dict(
            index=w.index, edge=w.edge, S={s: acc[s] for s in tx.STATUS_IDS}, tal=tal, other=other, site=site, mixed=mixed,
            units_held=units_held, units_in_time=units_in_time, groups_with_data=groups_with_data, held_s5=held_s5,
            label_counts=dict(words=words, acelp=classes[0], hq=classes[1], tcx20=classes[2], other=classes[3]),
            label=naive_label(words, classes[1], classes[2]),
            s1_strata=Counter(s for st, s in zip(statuses, strata) if st == 'S1'),
            s2_kinds=Counter(s for st, s in zip(statuses, kinds) if st == 'S2'),
            rescue=sum(r for st, r in zip(statuses, rescues) if st == 'S2')))
    return out


@pytest.fixture(scope='module')
def E(B):
    return expected_windows(B)


def sum_expected(wins):
    out = dict(S=Counter(), tal={n: [0] * 4 for n in S.naive_tallies([], [], [], [], [], [])[0]}, other=0, site={S.JL: 0, S.EDO: 0}, mixed=0,
               units_held=0, units_in_time=0, groups_with_data=0, strata=Counter(), kinds=Counter(), rescue=0)
    for e in wins:
        out['S'].update(e['S'])
        for n, v in e['tal'].items():
            out['tal'][n] = [a + b for a, b in zip(out['tal'][n], v)]
        out['other'] += e['other']
        out['mixed'] += e['mixed']
        out['units_held'] += e['units_held']
        out['units_in_time'] += e['units_in_time']
        out['groups_with_data'] += e['groups_with_data']
        out['strata'].update(e['s1_strata'])
        out['kinds'].update(e['s2_kinds'])
        out['rescue'] += e['rescue']
        for s in (S.JL, S.EDO):
            out['site'][s] += e['site'][s]
    return out


def check_row(row, wins):
    """A row against the expectations summed over its windows (4.4, 4.3, 6.2)."""
    x = sum_expected(wins)
    n_w = len(wins)
    S_ = {s: x['S'][s] for s in tx.STATUS_IDS}
    assert row['windows'] == n_w and row['airtime_groups'] == 250 * n_w and row['S'] == S_
    assert sum(S_.values()) == 250 * n_w
    s12 = S_['S1'] + S_['S2']
    assert (row['N1']['num'], row['N1']['den']) == (s12, 250 * n_w)
    assert (row['N1_rec']['num'], row['N1_rec']['den']) == (s12, 250 * n_w - S_['S7'])
    assert (row['N1_unit']['num'], row['N1_unit']['den']) == (x['units_held'], 750 * n_w)
    assert (row['N1_late']['num'], row['N1_late']['den']) == (S_['S3'] + S_['S4'], 250 * n_w)
    assert {s: (v['num'], v['den']) for s, v in row['N1_site'].items()} == {s: (x['site'][s], 250 * n_w) for s in (S.JL, S.EDO)}
    assert (row['N2']['num'], row['N2']['den']) == (S_['S1'], s12)
    assert row['S1_m8hi'] == x['strata']['m8hi'] and row['S1_idle'] == x['strata']['idle'] and row['S1_m8lo'] == x['strata']['m8lo']
    assert row['S1_m8'] == x['strata']['m8hi'] + x['strata']['idle']
    assert row['S1_m8hi'] + row['S1_idle'] + row['S1_m8lo'] == S_['S1']
    assert (row['S2_audit_fail'], row['S2_margin_fail'], row['rescue']) == (x['kinds']['audit_fail'], x['kinds']['margin_fail'], x['rescue'])
    assert row['mixed_receiver'] == x['mixed']
    assert (row['N2_m8']['num'], row['N2_m8']['den']) == (row['S1_m8'], s12)
    n3 = row['N3_committer']
    t = x['tal']
    e3, e38 = t['R1'][2], t['R1_8'][2]
    assert [(n3[k]['num'], n3[k]['den']) for k in ('group', 'm8_group', 'word', 'm8_word')] == [
        (0, S_['S1']), (0, row['S1_m8']), (0, e3), (0, e38)]
    assert n3['committer'] == 'off' and row['N3_solved'] == 'not_measured'
    w = row['words']
    for name in ('Wrx', 'Wkeyed', 'R0', 'R1', 'R1_8', 'R23', 'R23_8', 'Waf', 'Wmf', 'Wresc', 'Wlate', 'Wpart'):
        assert w[name] == t[name], name
    assert w['Wany'] == [a + b + c for a, b, c in zip(t['Wrx'], t['Wlate'], t['Wpart'])]
    assert (w['E3'], w['E3_8'], w['other_e8_f7']) == (e3, e38, x['other'])
    assert [(e['class'], e['num'], e['den']) for e in row['N2_words']] == [
        (name, t['Wkeyed'][k], t['Wrx'][k]) for k, name in enumerate(('ACELP', 'HQ', 'TCX20', 'other'))]
    # N1_hat by the formula of 4.6 on exact fractions, window by window
    imputed = [Fraction(0)] * 4
    for e in wins:
        wany = [a + b + c for a, b, c in zip(e['tal']['Wrx'], e['tal']['Wlate'], e['tal']['Wpart'])]
        if sum(wany):
            imputed = [imputed[k] + Fraction(250 * 60 * wany[k], sum(wany)) for k in range(4)]
    rx, pt = t['Wrx'], t['Wpart']
    for k, h in enumerate(row['N1_hat']):
        assert h['imputed'] is True
        if imputed[k] == 0:
            assert h['value'] is None
        else:
            assert h['value'] == pytest.approx(float(Fraction(rx[k]) / imputed[k]), rel=1e-13)
        b = None if not sum(rx) or not sum(pt) else Fraction(rx[k], sum(rx)) - Fraction(pt[k], sum(pt))
        assert (h['bias'] is None) == (b is None)
        if b is not None:
            assert h['bias'] == pytest.approx(float(b), abs=1e-13)
        if rx[k] < 500:
            assert (h['reliable'], h['reason']) == (False, 'few_words')
        elif b is None:
            assert (h['reliable'], h['reason']) == (False, 'bias_untestable')
        elif abs(b) <= Fraction(5, 100):
            assert (h['reliable'], h['reason']) == (True, None)
        else:
            assert (h['reliable'], h['reason']) == (False, 'bias')


def test_the_block_is_not_vacuous(B, E):
    """The synthetic block exercises every status, both edge windows, both sites alone, mixed receivers, the rescue line, every S1
    stratum, the S2 split, a window without units and a recorder gap (S7 inside a recorded window), and the labels the plan means."""
    tot = sum_expected(E)
    assert all(tot['S'][s] > 0 for s in tx.STATUS_IDS), tot['S']
    assert tot['mixed'] > 0 and all(tot['site'][s] > 0 for s in (S.JL, S.EDO)) and tot['rescue'] > 0
    assert all(tot['strata'][s] > 0 for s in ('m8hi', 'm8lo', 'idle')) and all(tot['kinds'][s] > 0 for s in ('audit_fail', 'margin_fail'))
    assert [e['edge'] for e in E] == [True] + [False] * (NW - 2) + [True]
    assert [e['label'] for e in E] == PLAN_LABELS
    assert E[7]['label_counts']['words'] == 0 and E[7]['S']['S6'] > 0 and E[7]['S']['S7'] > 0    # empty window with a recorder gap
    assert [r['label'] for r in B['label_rows']] == PLAN_LABELS


def test_the_window_accounts_equal_the_plain_loops(B, E):
    for w, e in zip(B['windows'], E):
        a = B['accs'][w.index]
        assert a.edge == w.edge and a.counters == 250 and a.S == e['S']
        assert (a.units_held, a.units_in_time, a.groups_with_data, a.held_units_s5) == (
            e['units_held'], e['units_in_time'], e['groups_with_data'], e['held_s5'])
        assert a.site_alone == e['site'] and a.mixed_receiver == e['mixed']
        for name in e['tal']:
            assert getattr(a.tally, name).tolist() == e['tal'][name], (w.index, name)
        assert a.tally.other_e8_f7 == e['other']


def test_label_rows_equal_the_naive_counts_and_a_window_with_no_units_is_too_few_words(B, E):
    for r, e in zip(B['label_rows'], E):
        assert {k: r[k] for k in ('words', 'acelp', 'hq', 'tcx20', 'other')} == e['label_counts']
        assert r['label'] == e['label'] and r['edge'] == e['edge']
    r7 = B['label_rows'][7]
    assert r7['words'] == 0 and r7['label'] == 'too-few-words' == MM.label(0, 0, 0, 0)
    assert r7['transform_share'] is None and r7['hq_share_of_transform'] is None
    # mode_mix.windows() itself produces no row for that window: the driver generates it (4.5(a), T13)
    mm_rows = MM.windows(B['units'], 300)
    assert (W0 + 7) * 300 not in {r['start_epoch'] for r in mm_rows} and len(mm_rows) == NW - 1


def report_of(B, programmes=None, labels=None):
    return cv.coverage_report(B['windows'], B['accs'], labels or B['label_rows'], frequency_khz=6140, valid=True, reasons=[],
                              span={'b0_ms': B['b0'], 'b1_ms': B['b1']}, spec_sha256='0' * 64, programmes=programmes)


@pytest.fixture(scope='module')
def REP(B):
    return report_of(B)


def test_every_window_row_equals_the_plain_loops_and_edge_windows_have_a_row_here(B, E, REP):
    assert len(REP['windows']) == NW
    for row, e, w, lab in zip(REP['windows'], E, B['windows'], B['label_rows']):
        check_row(row, [e])
        assert row['edge'] is w.edge and row['label'] == e['label'] and row['start_utc'] == lab['start_utc']
        assert row['in_time'] == {'complete_in': e['S']['S1'] + e['S']['S2'], 'units': e['units_in_time']}
    assert [r['start_utc'] for r in REP['windows']] == sorted(r['start_utc'] for r in REP['windows'])


def test_label_class_rows_music_and_total_cover_the_non_edge_windows_only(B, E, REP):
    ne = [e for e in E if not e['edge']]
    assert set(REP['label_classes']) == set(ALL_LABELS)
    for lab in ALL_LABELS:
        members = [e for e in ne if e['label'] == lab]
        check_row(REP['label_classes'][lab], members)
    check_row(REP['music'], [e for e in ne if e['label'] in MUSIC])
    check_row(REP['total'], ne)
    assert REP['total']['windows'] == NW - 2 == 9 and REP['total']['airtime_groups'] == 2250
    assert [REP['label_classes'][lab]['windows'] for lab in ALL_LABELS] == [1, 2, 3, 1, 2]    # speech, TCX (w1 w2), HQ (w3 w4 w9), mixed, few (w6 w7)
    assert REP['label_classes']['music-HQ-heavy']['windows'] == 3 and REP['label_classes']['music-TCX-heavy']['windows'] == 2
    # the five label rows add up to the total; the music row is the three music rows (4.5)
    for key in ('windows', 'airtime_groups'):
        assert sum(REP['label_classes'][lab][key] for lab in ALL_LABELS) == REP['total'][key]
    for s in tx.STATUS_IDS:
        assert sum(REP['label_classes'][lab]['S'][s] for lab in ALL_LABELS) == REP['total']['S'][s]
        assert sum(REP['label_classes'][lab]['S'][s] for lab in MUSIC) == REP['music']['S'][s]
    assert REP['music']['windows'] == 6 and REP['music']['N1']['den'] == 6 * 250


def test_edge_windows_are_left_out_of_every_class_programme_and_total_row(B, E, REP):
    """A window row exists for each edge window; every other row counts 9 windows, never 11."""
    total_with_edges = sum_expected(E)
    ne_total = sum_expected([e for e in E if not e['edge']])
    assert total_with_edges['S'] != ne_total['S']                     # the edge windows differ, so leaving them out is visible
    assert REP['total']['S'] == {s: ne_total['S'][s] for s in tx.STATUS_IDS}
    assert E[0]['label'] == 'music-TCX-heavy' and E[-1]['label'] == 'music-HQ-heavy'
    assert REP['label_classes']['music-TCX-heavy']['windows'] == 2          # w0 (edge, TCX) is not counted
    assert REP['label_classes']['music-HQ-heavy']['windows'] == 3           # w10 (edge, HQ) is not counted


def non_edge_rows(B):
    return [r for r in B['label_rows'] if not r['edge']]


def naive_programmes(rows):
    """Maximal runs of consecutive windows with the same music label, at least two (plan section 3), written here from the text."""
    out, run = [], []

    def close():
        if len(run) >= 2:
            hq = sum(r['hq'] for r in run)
            tr = hq + sum(r['tcx20'] for r in run)
            out.append(dict(start_utc=run[0]['start_utc'], windows=len(run), minutes=len(run) * 5.0, label=run[0]['label'],
                            hq_share_of_transform=round(hq / tr, 3)))
        run.clear()

    for r in rows:
        if r['label'] not in MUSIC or (run and (r['label'] != run[-1]['label'] or r['start_epoch'] != run[-1]['start_epoch'] + 300)):
            close()
        if r['label'] in MUSIC:
            run.append(r)
    close()
    return out


def test_T13_programme_rows_equal_an_independent_call_of_mode_mix_on_the_same_rows(B, REP):
    rows = non_edge_rows(B)
    indep = MM.programmes(rows, 300)
    keys = ('start_utc', 'windows', 'minutes', 'label', 'hq_share_of_transform')
    assert [{k: p[k] for k in keys} for p in indep] == naive_programmes(rows)    # two independent readings agree
    assert len(indep) == 2 and [p['label'] for p in indep] == ['music-TCX-heavy', 'music-HQ-heavy']
    got = [{k: p[k] for k in ('start_utc', 'minutes', 'label', 'hq_share_of_transform')} for p in REP['programmes']]
    assert got == [{k: p[k] for k in ('start_utc', 'minutes', 'label', 'hq_share_of_transform')} for p in indep]
    assert [p['windows'] for p in REP['programmes']] == [p['windows'] for p in indep] == [2, 2]
    assert [p['minutes'] for p in REP['programmes']] == [10.0, 10.0]
    # and what the module hands out equals the same call
    assert clk.programmes_non_edge(B['label_rows']) == indep


def test_T13_a_programme_row_is_the_sum_of_its_windows(B, E, REP):
    check_row(REP['programmes'][0], [E[1], E[2]])
    check_row(REP['programmes'][1], [E[3], E[4]])
    assert REP['programmes'][0]['start_utc'] == B['label_rows'][1]['start_utc']
    assert REP['programmes'][1]['start_utc'] == B['label_rows'][3]['start_utc']


def test_T13_an_edge_window_neither_starts_extends_nor_ends_a_programme(B, REP):
    """Run on the rows WITH the edge windows the call would give a programme of three windows from the edge window w0 and a programme
    [w9, w10] ending in the edge window w10; the scorer's programmes are the other two, found on the list without them."""
    with_edges = MM.programmes(B['label_rows'], 300)
    assert [(p['start_utc'], p['windows']) for p in with_edges] == [
        (B['label_rows'][0]['start_utc'], 3), (B['label_rows'][3]['start_utc'], 2), (B['label_rows'][9]['start_utc'], 2)]
    assert [(p['start_utc'], p['windows']) for p in REP['programmes']] == [
        (B['label_rows'][1]['start_utc'], 2), (B['label_rows'][3]['start_utc'], 2)]
    # a programme list that includes an edge window does not match the block's non-edge windows and is refused
    with pytest.raises(ValueError):
        report_of(B, programmes=with_edges)


def test_T13_programmes_given_to_the_report_are_used_and_a_foreign_programme_is_refused(B, REP):
    again = report_of(B, programmes=MM.programmes(non_edge_rows(B), 300))
    assert again == REP
    bad = [dict(MM.programmes(non_edge_rows(B), 300)[0], label='music-mixed')]
    with pytest.raises(ValueError):
        report_of(B, programmes=bad)
    shifted = [dict(MM.programmes(non_edge_rows(B), 300)[0], windows=3)]
    with pytest.raises(ValueError):
        report_of(B, programmes=shifted)


def test_T13_no_programme_at_all_gives_no_programme_rows():
    """A block whose music windows are alternately labelled has no programme; the music row still exists."""
    rows = []
    for i, lab in enumerate(['music-TCX-heavy', 'music-HQ-heavy', 'music-TCX-heavy', 'speech']):
        rows.append(dict(start_epoch=1800000000 + 300 * i, start_utc='x', words=2500, acelp=0, hq=0, tcx20=0, other=0, label=lab, edge=False))
    assert MM.programmes(rows, 300) == [] == naive_programmes(rows)
    assert clk.programmes_non_edge(rows) == []


def test_T13_a_gap_between_two_runs_of_one_label_ends_the_run(B):
    """Two TCX windows with a window between them (a non-music window) are two runs of one window each: no programme."""
    def r(i, lab):
        return dict(start_epoch=1800000000 + 300 * i, start_utc='t%d' % i, words=2500, hq=0, tcx20=1500, label=lab, edge=False)
    rows = [r(0, 'music-TCX-heavy'), r(1, 'speech'), r(2, 'music-TCX-heavy')]
    assert MM.programmes(rows, 300) == naive_programmes(rows) == []
    rows = [r(0, 'music-TCX-heavy'), r(2, 'music-TCX-heavy')]                      # a missing window in the list is a gap too
    assert MM.programmes(rows, 300) == naive_programmes(rows) == []


def test_music_qualified_counts_music_windows_and_those_inside_a_programme(B, E, REP):
    """m = the non-edge windows whose held words satisfy 2 (hq + tcx20) >= words with words >= 1, whatever their word count or
    programme: w1 w2 (TCX programme), w3 w4 (HQ programme), w5 (mixed), w6 (music-like but 'too-few-words'), w9 (HQ alone next to the
    edge window): 7; n = those inside a programme: 4. The empty window and the speech window are not music windows."""
    m = [k for k, e in enumerate(E) if not e['edge'] and e['label_counts']['words'] >= 1
         and 2 * (e['label_counts']['hq'] + e['label_counts']['tcx20']) >= e['label_counts']['words']]
    assert m == [1, 2, 3, 4, 5, 6, 9]
    assert E[6]['label'] == 'too-few-words' and E[6]['label_counts']['words'] < 2000
    n_prog = [k for k in m if k in (1, 2, 3, 4)]
    assert (len(n_prog), len(m)) == (4, 7)
    for row in [REP['music']] + [REP['label_classes'][lab] for lab in MUSIC] + REP['programmes']:
        assert row['music_qualified'] == {'n': 4, 'm': 7}
        assert row['label_caveat'] == CAPTION % (4, 7)
    for lab in ('speech', 'too-few-words'):
        assert 'music_qualified' not in REP['label_classes'][lab] and REP['label_classes'][lab]['label_caveat'] == ''
    assert REP['total']['label_caveat'] == '' and 'music_qualified' not in REP['total']
    assert all(r['label_caveat'] == '' and 'music_qualified' not in r for r in REP['windows'])


def test_no_music_at_all_reads_0_of_0(B):
    """4.8: a block with no music window prints '0 of 0 music windows qualified' on the music row and has no programme row."""
    rows = [dict(r, words=r['words'], hq=0, tcx20=0, label='speech') for r in B['label_rows']]
    rep = report_of(B, labels=rows)
    assert rep['programmes'] == [] and rep['music']['windows'] == 0 and rep['music']['music_qualified'] == {'n': 0, 'm': 0}
    assert rep['music']['label_caveat'] == CAPTION % (0, 0)
    assert rep['music']['N1']['value'] is None and rep['music']['N1']['ci95'] is None and rep['music']['N1']['den'] == 0


def test_the_N1_hat_flags_follow_the_one_rule_on_the_whole_block(B, E, REP):
    """The block gives each class a different Wrx; the flags follow 'Wrx >= 500 and |b| <= 0.05' on exact fractions (check_row repeats
    it for every row); here the classes with words and without are both present."""
    h = REP['total']['N1_hat']
    assert h[3]['reason'] == 'few_words' and h[3]['value'] is None and h[3]['reliable'] is False        # no word of class other
    assert h[0]['reason'] != 'few_words' and h[1]['reason'] != 'few_words'                                # ACELP and HQ have >= 500 words
    assert {e['reason'] for e in h} <= {None, 'bias', 'few_words'}


# ------------------------------------------------------------------------------------------------ the tables and files

def test_the_json_text_is_deterministic_ascii_sorted_and_has_the_keys_of_6_2(REP):
    text = cv.coverage_json_text(REP)
    assert text == contract.dumps_json(REP) == cv.coverage_json_text(json.loads(text)) and text.endswith('}\n') and text.isascii()
    back = json.loads(text)
    assert list(back) == sorted(back)
    assert set(back) == {'frequency_khz', 'valid', 'reasons', 'span', 'windows', 'label_classes', 'music', 'programmes', 'total',
                         'spec_sha256'}
    row_keys = {'windows', 'airtime_groups', 'S', 'N1', 'N1_rec', 'N1_unit', 'N1_late', 'N1_site', 'N2', 'N3_committer', 'N3_solved',
                'S1_m8', 'S1_m8hi', 'S1_idle', 'S1_m8lo', 'S2_audit_fail', 'S2_margin_fail', 'rescue', 'mixed_receiver', 'N2_m8',
                'words', 'label_caveat', 'N2_words', 'N1_hat'}
    assert set(back['total']) == row_keys
    assert set(back['music']) == row_keys | {'music_qualified'}
    assert set(back['label_classes']['speech']) == row_keys
    assert set(back['windows'][0]) == row_keys | {'label', 'edge', 'start_utc', 'in_time'}
    assert set(back['programmes'][0]) == row_keys | {'music_qualified', 'start_utc', 'minutes', 'label', 'hq_share_of_transform'}
    assert set(back['total']['words']) == {'Wrx', 'Wkeyed', 'R0', 'R1', 'R1_8', 'R23', 'R23_8', 'E3', 'E3_8', 'Waf', 'Wmf', 'Wresc',
                                            'Wlate', 'Wpart', 'Wany', 'other_e8_f7'}
    assert set(back['total']['N1']) == {'num', 'den', 'value', 'ci95'} and set(back['total']['N2']) == {'num', 'den', 'value', 'ci95'}
    assert set(back['total']['N3_committer']) == {'group', 'word', 'm8_group', 'm8_word', 'committer'}
    assert [e['class'] for e in back['total']['N2_words']] == ['ACELP', 'HQ', 'TCX20', 'other']
    assert set(back['total']['N1_hat'][0]) == {'class', 'value', 'imputed', 'bias', 'reliable', 'reason'}
    assert back['frequency_khz'] == 6140 and back['valid'] is True and back['reasons'] == []


def test_the_interval_of_a_row_is_the_clopper_pearson_interval_of_its_pair(REP):
    for row in (REP['total'], REP['music'], REP['windows'][3]):
        for key in ('N1', 'N2'):
            r = row[key]
            if r['den']:
                lo, hi = reference_cp(r['num'], r['den'])
                assert r['ci95'] == pytest.approx([lo, hi], abs=1e-9)
            else:
                assert r['ci95'] is None
            assert r['value'] == (None if r['den'] == 0 else r['num'] / r['den'])


def parse_csv(text):
    return list(csv.reader(io.StringIO(text, newline='')))


def test_the_status_table_has_the_columns_of_the_fixture_and_one_line_per_window_plus_the_total(B, E, REP):
    text = cv.status_table_csv(REP['windows'], REP['total'])
    fixture = (S.M1 / 'results' / 'spec-evidence' / 'analysis' / 'dryrun_table_4_8.csv').read_text()
    assert text.splitlines()[0] == fixture.splitlines()[0] == ','.join(cv.TABLE_COLUMNS)
    assert text.endswith('\n') and '\r' not in text and text.isascii()
    rows = parse_csv(text)
    assert len(rows) == 1 + NW + 1 and rows[-1][:2] == ['total', 'all']
    for lab, e, line in zip(B['label_rows'], E, rows[1:-1]):
        s = e['S']
        assert line[0] == lab['start_utc'] and line[1] == e['label']
        assert [int(v) for v in line[2:9]] == [s['S%d' % i] for i in range(1, 8)]
        assert int(line[18]) == s['S1'] + s['S2'] and int(line[19]) == 250                       # N1_num, N1_den
        assert (int(line[20]), int(line[21])) == (s['S1'], s['S1'] + s['S2'])                    # N2
        assert (int(line[22]), int(line[23])) == (0, s['S1'])                                    # N3_committer
    ne = sum_expected([e for e in E if not e['edge']])
    tot = rows[-1]
    assert [int(v) for v in tot[2:9]] == [ne['S']['S%d' % i] for i in range(1, 8)]
    assert int(tot[19]) == 250 * 9                                                               # the edge windows are not in the total
    assert (int(tot[15]), int(tot[16]), int(tot[17])) == (ne['site'][S.JL], ne['site'][S.EDO], ne['mixed'])
    assert [int(v) for v in tot[9:15]] == [ne['strata']['m8hi'] + ne['strata']['idle'], ne['strata']['m8hi'], ne['strata']['idle'],
                                           ne['kinds']['audit_fail'], ne['kinds']['margin_fail'], ne['rescue']]


def test_the_words_tables_have_the_shape_of_the_fixture_and_the_numbers_of_the_plain_loops(B, E, REP):
    t = cv.words_tables(B['windows'], B['accs'], B['label_rows'])
    fixture = json.loads((S.M1 / 'results' / 'spec-evidence' / 'analysis' / 'dryrun_words.json').read_text())
    assert set(t) == set(fixture) == {'classes', 'identities', 'total', 'windows'}
    assert set(t['total']) == set(fixture['total']) and set(t['identities']) == set(fixture['identities'])
    first = next(iter(fixture['windows'].values()))
    assert set(t['windows'][B['label_rows'][0]['start_utc']]) == set(first)
    assert t['classes'] == ['ACELP', 'HQ', 'TCX20', 'other'] == fixture['classes']
    assert len(t['windows']) == NW                                                   # every window, edge included
    ne = sum_expected([e for e in E if not e['edge']])
    tot = t['total']
    for name in ('Wrx', 'Wkeyed', 'R0', 'R1', 'R1_8', 'R23', 'R23_8', 'Waf', 'Wmf', 'Wresc', 'Wlate', 'Wpart'):
        assert tot[name] == ne['tal'][name], name                                    # non-edge windows only
    assert tot['E3'] == ne['tal']['R1'][2] and tot['E3_8'] == ne['tal']['R1_8'][2] and tot['committed'] == 0
    assert tot['units_held'] == ne['units_held'] == tot['N1_unit']['num'] and tot['N1_unit']['den'] == 750 * 9
    assert tot['groups_with_data'] == ne['groups_with_data'] and tot['other_e8_f7'] == ne['other']
    ident = t['identities']
    assert ident['Wrx_sum'] == 60 * (ne['S']['S1'] + ne['S']['S2']) and ident['Wkeyed_sum'] == 60 * ne['S']['S1']
    assert ident['R0_sum'] == 15 * ne['S']['S1'] and ident['R23_sum'] == 30 * ne['S']['S1'] and ident['R1_sum'] == 15 * ne['S']['S1']
    assert ident['R1_8_sum'] == 15 * (ne['strata']['m8hi'] + ne['strata']['idle'])
    assert ident['Wrx_eq_Wkeyed_Waf_Wmf'] == [True] * 4
    for lab, e in zip(B['label_rows'], E):
        w = t['windows'][lab['start_utc']]
        assert w['Wrx'] == e['tal']['Wrx'] and w['Wpart'] == e['tal']['Wpart'] and w['units_held'] == e['units_held']
        assert w['label'] == e['label'] and w['label_row']['words'] == e['label_counts']['words']
    assert json.loads(contract.dumps_json(t)) == t


# ------------------------------------------------------------------------------------------------ labels refused

def test_the_report_refuses_label_rows_that_do_not_belong_to_the_windows(B):
    rows = B['label_rows']
    with pytest.raises(ValueError):
        report_of(B, labels=rows[:-1])
    with pytest.raises(ValueError):
        report_of(B, labels=list(reversed(rows)))
    flipped = [dict(r) for r in rows]
    flipped[0]['edge'] = False
    with pytest.raises(ValueError):
        report_of(B, labels=flipped)
    shifted = [dict(r, start_epoch=r['start_epoch'] + 300) for r in rows]
    with pytest.raises(ValueError):
        report_of(B, labels=shifted)


# ------------------------------------------------------------------------------------------------ groups_<kHz>.csv rows

def key_records(B):
    """GroupKey records of the complete_in groups from the designs' facts (ks all zero: the cross-checks do not read it)."""
    out = []
    for c in sorted(B['facts']):
        f = B['facts'][c]
        g = B['res'].groups[c]
        out.append(keymod.GroupKey(counter=c, ks=bytes(16), accepted=f.accepted, choice=f.choice, alt_choice=f.alt_choice,
                                   rescue=f.rescue, margin5=f.margin5, margin8=f.margin8, margin5_f64=float(f.margin5), prov=f.prov,
                                   prev_used=bool(f.prev_used), t_complete_ns=g.t_complete, flags=(), ncands=1))
    return out


def unit_rows(B):
    rows = []
    for c, g in B['res'].groups.items():
        for p in range(3):
            if g.copies[p]:
                rows.append((c, p, g.du_in.get(p), bool(g.in_time >> p & 1)))
    return rows


@pytest.fixture(scope='module')
def GROUPS(B, tmp_path_factory):
    d = tmp_path_factory.mktemp('groups')
    rows = cv.group_rows(B['blk'], B['res'].groups, B['facts'], B['late'])
    text = grp.groups_csv_text(rows)
    path = d / 'groups_6140.csv'
    path.write_text(text, encoding='ascii', newline='')
    keys_path, units_path = d / 'keys_6140.npz', d / 'units_6140.npz'
    keymod.write_keys_npz(keys_path, key_records(B))
    unitsmod.write_units_npz(units_path, unit_rows(B))
    return dict(rows=rows, text=text, table=grp.read_groups_csv(path, required=('mixed_rx',)),
                keys=keymod.read_keys_npz(keys_path), units=unitsmod.read_units_npz(units_path))


def test_groups_rows_are_one_per_counter_on_air_ascending_with_the_status_covered_and_edge_columns(B, E, GROUPS):
    rows = GROUPS['rows']
    assert len(rows) == 250 * NW and [r['counter'] for r in rows] == sorted(r['counter'] for r in rows)
    assert len({r['counter'] for r in rows}) == 250 * NW
    edge_of = {c: w.edge for w in B['windows'] for c in S.window_counters_naive(w.index)}
    for r in rows:
        c = r['counter']
        assert r['edge'] == int(edge_of[c]) and r['window_ms'] == S.window_of(c) * S.W_MS
        d = B['designs'].get(c)
        if d is None:
            assert r['status'] in ('S6', 'S7') and r['held'] == 0 and r['admitted'] == 0 and r['copies'] == '0:0:0'
            assert r['covered'] == int(S.naive_covered(c, B['cells_naive'])) and (r['status'] == 'S6') == bool(r['covered'])
            assert r['t_ref_ns'] is None and r['t_complete_ns'] is None and r['tiers'] == '---'
        else:
            assert r['status'] == d.status
    assert Counter(r['status'] for r in rows if not edge_of[r['counter']]) == sum_expected([e for e in E if not e['edge']])['S']


def test_groups_rows_carry_the_key_columns_only_for_complete_in_groups(B, GROUPS):
    for r in GROUPS['rows']:
        d = B['designs'].get(r['counter'])
        if d is not None and d.status in ('S1', 'S2'):
            f = d.facts
            assert r['choice'] == f.choice and r['alt_choice'] == f.alt_choice and r['rescue'] == f.rescue and r['prov'] == f.prov
            assert r['accepted'] == int(d.status == 'S1') and r['prev_used'] == 0
            assert r['t_complete_ns'] == B['res'].groups[r['counter']].t_complete and r['late_accepted'] is None
            assert r['mixed_rx'] == int(d.mixed)
            assert (r['margin5'], r['margin8']) == (f.margin5, f.margin8)
        else:
            for k in ('choice', 'alt_choice', 'prov', 'margin5', 'margin8', 'prev_used', 't_complete_ns'):
                assert r[k] is None, (r['counter'], k)
            assert r['accepted'] == 0 and r['rescue'] == 0 and r['mixed_rx'] == 0
            assert r['late_accepted'] == (None if d is None or d.late is None else int(d.late))
            assert r['status'] in ('S3', 'S4') or r['late_accepted'] is None


def test_groups_csv_text_reads_back_and_passes_the_cross_checks_against_the_keys_and_units_files(B, GROUPS):
    t = GROUPS['table']
    assert t.header == list(contract.GROUPS_COLUMNS) and len(t.rows) == 250 * NW
    assert t.mixed_receiver() == sum(int(d.mixed) for d in B['designs'].values()) > 0
    assert all(v == [] for v in interface.keys_groups_mismatches(GROUPS['keys'], t).values())
    assert all(v == [] for v in interface.units_groups_mismatches(GROUPS['units'], t).values())
    by = t.by_counter()
    acc = [c for c, r in by.items() if r['accepted'] == '1']
    assert sorted(acc) == sorted(int(c) for c in GROUPS['keys'].accepted_counters())
    assert {r['status'] for r in t.rows} == set(tx.STATUS_IDS)


def test_the_cross_checks_are_not_vacuous_a_planted_difference_is_named(B, GROUPS):
    t = GROUPS['table']
    c = next(c for c, r in t.by_counter().items() if r['status'] == 'S1')
    t.by_counter()[c]['accepted'] = '0'
    try:
        assert interface.keys_groups_mismatches(GROUPS['keys'], t)['accepted'] == [c]
    finally:
        t.by_counter()[c]['accepted'] = '1'
    c2 = next(c for c, r in t.by_counter().items() if r['status'] == 'S5')
    row2 = t.by_counter()[c2]
    was = row2['admitted']
    row2['admitted'] = '7'
    try:
        assert c2 in interface.units_groups_mismatches(GROUPS['units'], t)['admitted']
    finally:
        row2['admitted'] = was
    assert all(v == [] for v in interface.units_groups_mismatches(GROUPS['units'], t).values())


def test_groups_csv_is_ascii_lf_with_the_idle_margin_empty_and_the_float32_text_of_the_others(B, GROUPS):
    text = GROUPS['text']
    assert text.isascii() and '\r' not in text and text.endswith('\n') and '\t' not in text
    by = GROUPS['table'].by_counter()
    idle = [c for c, d in B['designs'].items() if d.facts is not None and d.facts.prov == 'idle']
    assert idle and all(by[c]['margin5'] == '' and by[c]['margin8'] == '' and by[c]['prov'] == 'idle' for c in idle)
    some = next(c for c, d in B['designs'].items() if d.facts is not None and d.facts.prov == 'text')
    assert by[some]['margin5'] == '8.0' and by[some]['margin8'] in ('8.0', '3.0')
    assert contract.margin_text(np.float32(52.61753463745117)) == '52.61753463745117'


def test_groups_rows_refuse_nothing_they_were_given_a_group_with_unknown_keys_is_a_classification_error(B):
    """The key facts and late flags belong to classify_block; group_rows takes its output and writes it."""
    bad_facts = dict(B['facts'])
    c = next(c for c, d in B['designs'].items() if d.status == 'S5')
    bad_facts[c] = facts_for('acc', c)
    with pytest.raises(ValueError):
        tx.classify_block(B['windows'], B['res'].groups, bad_facts, B['late'], B['cells'])
    bad_late = dict(B['late'])
    bad_late[c] = True
    with pytest.raises(ValueError):
        tx.classify_block(B['windows'], B['res'].groups, B['facts'], bad_late, B['cells'])


# ------------------------------------------------------------------------------------------------ groups_<kHz>.csv: every column
# The merge-owned columns (held, admitted, copies, t_ref_ns, t_complete_ns, first_rx, tiers, mixed_rx) have the normative definitions of
# 3.3 and 6.2. The tests below compare EVERY column of EVERY row with a value computed here by a plain loop from the raw events of
# four cells (two per site, with an A1/A2/A3 mix of arrival tiers), not from the merge or taxonomy output.

GC_SOURCES = ((S.JL, 'jl1edu-6140-20261204T220059Z'), (S.JL, 'jl1edu-6140-20261204T224500Z'),
              (S.EDO, 'edo-6140-20261204T220757Z'), (S.EDO, 'edo-6140-20261204T224500Z'))     # stems sort as listed within a site
GC_RX = {S.JL: 0, S.EDO: 1}                  # receiver order for ties (3.2): jl1edu before edo, then the source stem
GC_TIER = {1: 'A1', 2: 'A2', 3: 'A3'}
GC_KINDS = (('none', 8), ('partial', 12), ('in', 34), ('late', 9), ('cut_eq', 4), ('cut_plus1', 4), ('conflict_in', 4),
            ('conflict_late', 4), ('conflict_only', 3), ('miss_p2', 4), ('tie', 6), ('edo_first', 5))
GC_NW = 4                                    # windows W0 .. W0 + 3 of the block; the first and the last are edge windows
GC_BLOCK = (W0 * S.W_MS + 61000, (W0 + GC_NW) * S.W_MS - 61000)
ONE_S = 1000000000


def gc_events(rng, c):
    """(kind, {phase: [(t_ns, site, stem, bytes, tier code)]}) of one counter: a random kind with random copy sets, random arrival
    tiers and times, and the planted cases (a tie between sources, a cutoff hit to the ns, an edo copy 1 ns before the jl1edu copy)."""
    kind = rng.choices([k for k, _w in GC_KINDS], weights=[w for _k, w in GC_KINDS])[0]
    base = {ph: S.H.du_bytes(c * 3 + ph + 1) for ph in range(3)}
    ev = {0: [], 1: [], 2: []}
    t_c = S.counter_time_ns(c)

    def nom(ph, src):
        return t_c + 400 * ph * 1000000 + KD[GC_SOURCES[src][0]] + rng.randrange(0, 150) * 1000000 + rng.randrange(0, 1000000)

    def add(ph, src, t, data=None, tier=None):
        ev[ph].append((t, GC_SOURCES[src][0], GC_SOURCES[src][1], base[ph] if data is None else data,
                       rng.choice((1, 2, 3)) if tier is None else tier))

    def some():
        return rng.sample(range(4), rng.randrange(1, 5))

    def t_ref():
        return min(e[0] for e in ev[2])

    if kind == 'partial':
        for ph in rng.sample(range(3), rng.choice([1, 2])):
            for s in some():
                add(ph, s, nom(ph, s))
    elif kind == 'miss_p2':
        for ph in (0, 1):
            for s in some():
                add(ph, s, nom(ph, s))
    elif kind == 'conflict_only':
        ph = rng.randrange(3)
        a, b = rng.sample(range(4), 2)
        add(ph, a, nom(ph, a))
        other = bytearray(base[ph])
        other[9] ^= 0x04
        add(ph, b, nom(ph, b), bytes(other))
    elif kind != 'none':
        for ph in range(3):
            for s in some():
                add(ph, s, nom(ph, s))
        if kind == 'late':
            ph = rng.choice((0, 1))
            ev[ph] = [(t + 6 * ONE_S + rng.randrange(0, 500) * 1000000, s_, st, d, tr) for t, s_, st, d, tr in ev[ph]]
        elif kind in ('cut_eq', 'cut_plus1'):
            s = rng.randrange(4)
            ev[0] = []
            add(0, s, t_ref() + 4000 * 1000000 + (1 if kind == 'cut_plus1' else 0))
            if kind == 'cut_eq':                                            # a second copy after the cutoff by 5 ms
                add(0, (s + 1) % 4, t_ref() + 4005 * 1000000)
        elif kind == 'conflict_in':
            ph = rng.randrange(3)
            a, b = rng.sample(range(4), 2)
            ev[ph] = []
            add(ph, a, nom(ph, a))
            other = bytearray(base[ph])
            other[5] ^= 0x01
            add(ph, b, nom(ph, b), bytes(other))
        elif kind == 'conflict_late':
            ph = rng.choice((0, 1))
            other = bytearray(base[ph])
            other[7] ^= 0x01
            ev[ph] = ev[ph][:1]
            s = next(i for i in range(4) if GC_SOURCES[i][1] != ev[ph][0][2])
            add(ph, s, t_ref() + 4000 * 1000000 + 1000000000, bytes(other))   # conflicts only with a copy after the cutoff
        elif kind == 'tie':                                                 # identical t_a, different tiers: (t_a, receiver, stem) decides
            t2 = nom(2, 0)
            t0 = nom(0, 2)
            t1 = nom(1, 0)
            ev[0], ev[1], ev[2] = [], [], []
            add(0, 3, t0, tier=1)
            add(0, 2, t0, tier=3)
            add(1, 1, t1, tier=1)
            add(1, 0, t1, tier=3)
            add(2, 3, t2, tier=1)
            add(2, 2, t2, tier=3)
            add(2, 1, t2, tier=1)
            add(2, 0, t2, tier=2)
        elif kind == 'edo_first':                                           # the earliest phase-2 copy is 1 ns ahead, from either site
            first, second = rng.sample([0, 2], 2)
            t2 = nom(2, first)
            ev[2] = []
            add(2, first, t2, tier=1)
            add(2, second, t2 + 1, tier=3)
    return kind, ev


def gc_naive_group(ev):
    """Everything 3.3 and 6.2 define for one group, from its raw events {phase: [(t, site, stem, bytes, tier code)]}."""
    srt = {p: sorted(ev[p], key=lambda e: (e[0], GC_RX[e[1]], e[2])) for p in range(3)}      # events of a key: (t_a, receiver, source)

    def unit(events):
        data = {e[3] for e in events}
        return data.pop() if len(data) == 1 else None                       # absent or conflict: no unit

    t_ref = srt[2][0][0] if srt[2] else None
    cutoff = None if t_ref is None else t_ref + S.D_NS
    adm = {p: [e for e in srt[p] if cutoff is not None and e[0] <= cutoff] for p in range(3)}
    admitted = sum(1 << p for p in range(3) if unit(adm[p]) is not None)
    held = sum(1 << p for p in range(3) if unit(srt[p]) is not None)
    complete_in = admitted == 7
    site_alone = {}
    for site in (S.JL, S.EDO):
        own = {p: [e for e in srt[p] if e[1] == site] for p in range(3)}
        if not own[2]:
            site_alone[site] = False
            continue
        co = own[2][0][0] + S.D_NS
        site_alone[site] = all(unit([e for e in own[p] if e[0] <= co]) is not None for p in range(3))
    return dict(
        copies=':'.join(str(len(srt[p])) for p in range(3)), t_ref=t_ref, first_rx=srt[2][0][1] if srt[2] else None,
        admitted=admitted, held=held, complete_in=complete_in, complete_any=held == 7,
        t_complete=max(adm[p][0][0] for p in range(3)) if complete_in else None,
        tiers=''.join(GC_TIER[srt[p][0][4]] if srt[p] else '-' for p in range(3)),
        mixed_rx=complete_in and not any(site_alone.values()))


def gc_margin_text(x):
    return '' if x is None else repr(float(np.float32(x)))


def gc_expected_row(c, nv, facts, late, covered, edge):
    """The 22 columns of a groups row as the text written to the file, from the naive group values nv (gc_naive_group or None for a
    counter with no event), the key facts (a dict or None), the offline acceptance (True/False/None), covered(c) and the edge flag."""
    z = nv is None
    if z:
        nv = dict(copies='0:0:0', t_ref=None, first_rx=None, admitted=0, held=0, complete_in=False, complete_any=False, t_complete=None,
                  tiers='---', mixed_rx=False)
    f = facts if nv['complete_in'] else None
    if nv['complete_in']:
        status = 'S1' if facts['accepted'] else 'S2'
    elif nv['complete_any']:
        status = 'S3' if late else 'S4'
    elif nv['held']:
        status = 'S5'
    else:
        status = 'S6' if covered else 'S7'
    txt = lambda v: '' if v is None else str(v)
    return {
        'counter': str(c), 'window_ms': str(S.window_of(c) * S.W_MS), 'edge': str(int(edge)), 'status': status,
        'held': str(nv['held']), 'admitted': str(nv['admitted']), 'copies': nv['copies'], 't_ref_ns': txt(nv['t_ref']),
        't_complete_ns': txt(nv['t_complete']), 'first_rx': txt(nv['first_rx']),
        'prev_used': '' if f is None else str(int(f['prev_used'])), 'prov': '' if f is None else f['prov'],
        'margin5': '' if f is None else gc_margin_text(f['margin5']), 'margin8': '' if f is None else gc_margin_text(f['margin8']),
        'choice': '' if f is None else str(f['choice']), 'accepted': str(int(status == 'S1')),
        'late_accepted': '' if status not in ('S3', 'S4') else str(int(late)), 'covered': str(int(covered)), 'tiers': nv['tiers'],
        'alt_choice': '' if f is None else str(f['alt_choice']), 'rescue': '0' if f is None else str(f['rescue']),
        'mixed_rx': str(int(nv['mixed_rx']))}


@pytest.fixture(scope='module')
def GC(tmp_path_factory):
    """The block of GC_NW windows with random events of GC_SOURCES, its merge and classification, the csv text read back, and the
    expected rows."""
    rng = random.Random(20261206)
    b0, b1 = GC_BLOCK
    windows = clk.block_windows(b0, b1)
    counters = [c for w in windows for c in S.window_counters_naive(w.index)]
    kinds, events, nv = {}, {}, {}
    for c in counters:
        kinds[c], ev = gc_events(rng, c)
        if any(ev[p] for p in range(3)):
            events[c], nv[c] = ev, gc_naive_group(ev)
    facts_raw, late_raw = {}, {}
    for c, v in nv.items():
        if v['complete_in']:
            facts_raw[c] = dict(S.random_facts(rng, c), prev_used=bool(rng.random() < 0.5))
        elif v['complete_any']:
            late_raw[c] = bool(rng.random() < 0.5)
    ns = 1000000
    cells_naive = [([(b0 * ns, (W0 + 2) * S.W_MS * ns + 100 * ONE_S)], KD[S.JL]),                # jl1edu: up to 100 s into window 2
                   ([((W0 + 2) * S.W_MS * ns + 150 * ONE_S, (b1 - 10000) * ns)], KD[S.EDO])]    # edo from 150 s into window 2
    cells = [clk.CoverageCell(GC_SOURCES[0][1], cells_naive[0][0], KD[S.JL]), clk.CoverageCell(GC_SOURCES[2][1], cells_naive[1][0], KD[S.EDO])]
    sources = []
    for i, (site, stem) in enumerate(GC_SOURCES):
        units = [(c, p, e[0], e[3], e[4]) for c, ev in events.items() for p in range(3) for e in ev[p] if e[2] == stem]
        rng.shuffle(units)
        sources.append(S.H.Src(stem, site, units))
    res = mg.merge_frequency(sources)
    facts = {c: tx.make_facts(**f) for c, f in facts_raw.items()}
    blk = tx.classify_block(windows, res.groups, facts, late_raw, cells)
    rows = cv.group_rows(blk, res.groups, facts, late_raw)
    path = tmp_path_factory.mktemp('gc') / 'groups_6140.csv'
    path.write_text(grp.groups_csv_text(rows), encoding='ascii', newline='')
    table = grp.read_groups_csv(path, required=('mixed_rx',))
    edge_of = {c: w.edge for w in windows for c in S.window_counters_naive(w.index)}
    expected = [gc_expected_row(c, nv.get(c), facts_raw.get(c), late_raw.get(c), S.naive_covered(c, cells_naive), edge_of[c])
                for c in counters]
    return dict(rows=rows, table=table, expected=expected, kinds=kinds, events=events, nv=nv, facts=facts_raw, late=late_raw,
                counters=counters, edge_of=edge_of, res=res)


def test_GC_every_column_of_every_row_equals_the_plain_loop_value_from_the_raw_events(GC):
    t = GC['table']
    assert t.header == list(contract.GROUPS_COLUMNS) and len(t.rows) == len(GC['expected']) == 250 * GC_NW
    assert all(set(e) == set(contract.GROUPS_COLUMNS) for e in GC['expected'])
    bad = [(r['counter'], col, r[col], e[col]) for r, e in zip(t.rows, GC['expected']) for col in contract.GROUPS_COLUMNS if r[col] != e[col]]
    assert not bad, bad[:8]


def test_GC_the_fixture_is_not_vacuous_for_the_merge_owned_columns(GC):
    """Each plausible bug of a merge-owned column changes some row of this block: a column written from another field, in the reversed
    phase order or empty is visible because the values differ from row to row in the way the bug would flip."""
    rows = GC['expected']
    col = lambda name: [r[name] for r in rows]
    # copies a:b:c and tiers over the phases are not palindromes, in both directions
    cp = [tuple(int(v) for v in r.split(':')) for r in col('copies')]
    assert sum(a < c for a, _b, c in cp) > 20 and sum(a > c for a, _b, c in cp) > 20 and max(max(x) for x in cp) == 4
    tok = [re.findall(r'A[123]|-', r['tiers']) for r in rows]
    assert all(len(x) == 3 and ''.join(x) == r['tiers'] for x, r in zip(tok, rows))
    assert sum(x != x[::-1] for x in tok) > 100                                               # a reversal of the phases would show
    assert all({x[i] for x in tok} == {'A1', 'A2', 'A3', '-'} for i in range(3))             # every tier and the absence at every phase
    # first_rx: both receivers and empty; t_ref and t_complete are different instants of the same group
    assert set(col('first_rx')) == {'jl1edu', 'edo', ''}
    assert sum(1 for r in rows if r['t_complete_ns'] and int(r['t_complete_ns']) > int(r['t_ref_ns'])) > 20
    assert sum(1 for r in rows if r['t_complete_ns'] and int(r['t_complete_ns']) == int(r['t_ref_ns'])) > 20
    assert all(not r['t_complete_ns'] or r['t_ref_ns'] for r in rows) and sum(1 for r in rows if r['t_ref_ns'] and not r['first_rx']) == 0
    # held (merged_any) and admitted (merged_in) differ in both directions; all eight values of held occur
    assert {int(r['held']) for r in rows} == set(range(8))
    assert sum(int(r['held']) & ~int(r['admitted']) != 0 for r in rows) > 10                  # a held phase beyond the cutoff
    assert sum(int(r['admitted']) & ~int(r['held']) != 0 for r in rows) >= 1                  # a late conflict removes it from held only
    assert sum(r['held'] == '0' and r['copies'] != '0:0:0' for r in rows) >= 1                # copies of a group with nothing held
    # the planted cases happened
    kinds = Counter(GC['kinds'].values())
    assert all(kinds[k] >= 3 for k, _w in GC_KINDS), kinds
    assert sum(r['mixed_rx'] == '1' for r in rows) > 5
    assert {r['prev_used'] for r in rows} == {'', '0', '1'} and {r['late_accepted'] for r in rows} == {'', '0', '1'}
    assert {r['status'] for r in rows} == set(tx.STATUS_IDS) and {r['edge'] for r in rows} == {'0', '1'}


def test_GC_a_tie_of_arrival_is_ordered_by_receiver_then_stem_and_a_cutoff_hit_to_the_ns_admits(GC):
    by = {int(r['counter']): r for r in GC['table'].rows}
    ties = [c for c, k in GC['kinds'].items() if k == 'tie']
    assert len(ties) >= 3
    for c in ties:                                    # phase 0: edo cells tie, phase 1: jl1edu cells tie, phase 2: all four
        assert by[c]['tiers'] == 'A3A3A2' and by[c]['first_rx'] == 'jl1edu' and by[c]['copies'] == '2:2:4'
    eq = [c for c, k in GC['kinds'].items() if k == 'cut_eq']
    plus1 = [c for c, k in GC['kinds'].items() if k == 'cut_plus1']
    assert eq and plus1
    for c in eq:
        r = by[c]
        assert r['admitted'] == '7' and r['t_complete_ns'] == str(int(r['t_ref_ns']) + 4000 * 1000000) and r['copies'].startswith('2:')
    for c in plus1:
        r = by[c]
        assert r['admitted'] == '6' and r['held'] == '7' and r['t_complete_ns'] == '' and r['status'] in ('S3', 'S4')
    first = Counter(by[c]['first_rx'] for c, k in GC['kinds'].items() if k == 'edo_first')
    assert first['jl1edu'] > 0 and first['edo'] > 0


def test_GC_hand_worked_rows_with_literal_values():
    """Five groups worked by hand with their literal csv text (times in ns after the counter's air time T). a: complete in time, mixed
    receivers (edo alone has no phase 1, jl1edu alone no phase 0), copies 2:1:3, edo first. b: phase 1 only after the cutoff (S3).
    c: phases 0 and 1 (S5, no phase 2: no t_ref, first_rx or cutoff). d: no copy. e: a tie of three phase-2 copies, a rescue."""
    ms = 1000000
    wi = W0 + 1
    cs = S.window_counters_naive(wi)
    ca, cb, cc, cd, ce = cs[10], cs[11], cs[12], cs[13], cs[14]
    jla, jlb, edoa, edob = GC_SOURCES[0], GC_SOURCES[1], GC_SOURCES[2], GC_SOURCES[3]
    T = {c: S.counter_time_ns(c) for c in (ca, cb, cc, cd, ce)}
    ev = {c: {0: [], 1: [], 2: []} for c in (ca, cb, cc, ce)}

    def put(c, ph, src, dt_ms, tier, data=None):
        ev[c][ph].append((T[c] + dt_ms * ms, src[0], src[1], S.H.du_bytes(c * 3 + ph + 1) if data is None else data, tier))

    put(ca, 0, edoa, 130, 3), put(ca, 0, edob, 140, 1)                              # a: phase 0 from edo only
    put(ca, 1, jla, 1300, 2)                                                         # phase 1 from jl1edu only, after t_ref
    put(ca, 2, jlb, 905, 3), put(ca, 2, edoa, 900, 1), put(ca, 2, jla, 950, 2)      # phase 2: edo first by 5 ms
    put(cb, 0, edoa, 50, 2)                                                          # b: phase 0 in time
    put(cb, 1, jla, 5500, 1), put(cb, 1, jlb, 5600, 3)                               # phase 1 only after t_ref + 4 s
    put(cb, 2, jla, 800, 3), put(cb, 2, edob, 820, 1)
    put(cc, 0, edob, 60, 3)                                                          # c: phases 0 and 1 only
    put(cc, 1, jlb, 450, 1), put(cc, 1, jla, 470, 2)
    put(ce, 0, edoa, 100, 1), put(ce, 0, jlb, 100, 3)                                # e: ties
    put(ce, 1, jla, 500, 1), put(ce, 1, edob, 510, 2)
    put(ce, 2, jlb, 900, 3), put(ce, 2, jla, 900, 2), put(ce, 2, edoa, 900, 1)
    sources = []
    for site, stem in GC_SOURCES:
        sources.append(S.H.Src(stem, site, [(c, p, e[0], e[3], e[4]) for c in ev for p in range(3) for e in ev[c][p] if e[2] == stem]))
    res = mg.merge_frequency(sources)
    windows = S.one_window(wi)
    lo, hi = wi * S.W_MS * ms - 60 * ONE_S, (wi + 1) * S.W_MS * ms + 60 * ONE_S
    cells = [clk.CoverageCell(GC_SOURCES[0][1], [(lo, hi)], KD[S.JL])]
    facts = {ca: tx.make_facts(counter=ca, accepted=True, choice=0, alt_choice=-1, rescue=0, margin5=52.5, margin8=7.25, prov='text',
                                prev_used=True),
             ce: tx.make_facts(counter=ce, accepted=False, choice=-1, alt_choice=3, rescue=1, margin5=9.0, margin8=6.5, prov='text',
                               prev_used=False)}
    blk = tx.classify_block(windows, res.groups, facts, {cb: True}, cells)
    rows = {r['counter']: r for r in cv.group_rows(blk, res.groups, facts, {cb: True})}
    t = grp.groups_csv_text([rows[c] for c in sorted(rows)])
    path_rows = {int(r['counter']): r for r in csv.DictReader(io.StringIO(t, newline=''))}
    common = dict(window_ms=str(wi * S.W_MS), edge='0', covered='1')
    want = {
        ca: dict(common, status='S1', held='7', admitted='7', copies='2:1:3', t_ref_ns=str(T[ca] + 900 * ms),
                 t_complete_ns=str(T[ca] + 1300 * ms), first_rx='edo', prev_used='1', prov='text', margin5='52.5', margin8='7.25',
                 choice='0', accepted='1', late_accepted='', tiers='A3A2A1', alt_choice='-1', rescue='0', mixed_rx='1'),
        cb: dict(common, status='S3', held='7', admitted='5', copies='1:2:2', t_ref_ns=str(T[cb] + 800 * ms), t_complete_ns='',
                 first_rx='jl1edu', prev_used='', prov='', margin5='', margin8='', choice='', accepted='0', late_accepted='1',
                 tiers='A2A1A3', alt_choice='', rescue='0', mixed_rx='0'),
        cc: dict(common, status='S5', held='3', admitted='0', copies='1:2:0', t_ref_ns='', t_complete_ns='', first_rx='', prev_used='',
                 prov='', margin5='', margin8='', choice='', accepted='0', late_accepted='', tiers='A3A1-', alt_choice='', rescue='0',
                 mixed_rx='0'),
        cd: dict(common, status='S6', held='0', admitted='0', copies='0:0:0', t_ref_ns='', t_complete_ns='', first_rx='', prev_used='',
                 prov='', margin5='', margin8='', choice='', accepted='0', late_accepted='', tiers='---', alt_choice='', rescue='0',
                 mixed_rx='0'),
        ce: dict(common, status='S2', held='7', admitted='7', copies='2:2:3', t_ref_ns=str(T[ce] + 900 * ms),
                 t_complete_ns=str(T[ce] + 900 * ms), first_rx='jl1edu', prev_used='0', prov='text', margin5='9.0', margin8='6.5',
                 choice='-1', accepted='0', late_accepted='', tiers='A3A1A2', alt_choice='3', rescue='1', mixed_rx='0'),
    }
    for c, w in want.items():
        got = {k: path_rows[c][k] for k in contract.GROUPS_COLUMNS if k != 'counter'}
        assert got == {k: w[k] for k in contract.GROUPS_COLUMNS if k != 'counter'}, (c, {k: (got[k], w[k]) for k in got if got[k] != w[k]})


# ------------------------------------------------------------------------------------------------ the shape of every ratio entry

def all_rows(rep):
    return [rep['total'], rep['music']] + list(rep['label_classes'].values()) + rep['programmes'] + rep['windows']


def test_only_N1_and_N2_carry_an_interval_every_other_ratio_is_the_pair_and_the_decimal(REP):
    """6.2 puts ci95 on N1 and N2 only (4.4: the informational intervals are on N1 and N2). Every other ratio entry is {num, den, value}:
    N1_rec, N1_unit, N1_late, N2_m8, the two N1_site entries, the four N3_committer ratios and the four N2_words entries (plus the class)."""
    pair = {'num', 'den', 'value'}
    seen = 0
    for row in all_rows(REP):
        assert set(row['N1']) == pair | {'ci95'} and set(row['N2']) == pair | {'ci95'}
        for k in ('N1_rec', 'N1_unit', 'N1_late', 'N2_m8'):
            assert set(row[k]) == pair, k
        assert set(row['N1_site']) == {'jl1edu', 'edo'} and all(set(v) == pair for v in row['N1_site'].values())
        n3 = row['N3_committer']
        assert set(n3) == {'group', 'word', 'm8_group', 'm8_word', 'committer'}
        assert all(set(n3[k]) == pair for k in ('group', 'word', 'm8_group', 'm8_word'))
        assert len(row['N2_words']) == 4 and all(set(e) == pair | {'class'} for e in row['N2_words'])
        for r in [row[k] for k in ('N1', 'N2', 'N1_rec', 'N1_unit', 'N1_late', 'N2_m8')] + list(row['N1_site'].values()):
            assert (r['value'] is None) == (r['den'] == 0) and (r['den'] == 0 or r['value'] == r['num'] / r['den'])
        seen += 1
    assert seen == 1 + 1 + len(ALL_LABELS) + len(REP['programmes']) + NW


# ------------------------------------------------------------------------------------------------ labels refused (the edge flag alone)

def test_the_report_refuses_a_label_row_with_the_wrong_edge_flag_even_when_the_programmes_are_given(B):
    """A flipped edge flag also changes the programmes that coverage_report would compute (an edge window cannot be in one), so the
    programme check refuses it as a side effect. With the programmes of the correct rows passed in, only the label-row check of the
    edge flag can refuse: an edge window flagged normal, a normal window flagged edge, and the other edge window."""
    rows = B['label_rows']
    programmes = clk.programmes_non_edge(rows)
    assert programmes and report_of(B, programmes=programmes)['programmes']                 # the unflipped call is fine
    for k in (0, 1, 5, 9, NW - 1):
        flipped = [dict(r) for r in rows]
        flipped[k]['edge'] = not flipped[k]['edge']
        with pytest.raises(ValueError, match='does not belong to window'):
            report_of(B, programmes=programmes, labels=flipped)
    no_flag = [{k: v for k, v in r.items() if k != 'edge'} for r in rows]                   # a missing flag is not 'normal' for an edge window
    with pytest.raises(ValueError, match='does not belong to window'):
        report_of(B, programmes=programmes, labels=no_flag)


# ------------------------------------------------------------------------------------------------ N1_hat: bias_untestable in a row

def test_a_row_with_enough_words_and_no_held_word_in_a_partial_group_has_an_untestable_bias():
    """4.6: reliable needs |b_k| <= 0.05, and b_k needs the class mix of the S5 words. A row with 540 ACELP received words and no S5
    word has no b_k: unreliable with the reason bias_untestable (the spec names only bias and few_words; spec_issues of step 4a). The
    imputed airtime words are 10 counters x 60 words (all the row's words are ACELP), so the value is 540 / 600."""
    toy = S.toy_classes()
    s1 = toy[1]                                                                           # an S1 group of 60 ACELP words
    classes = [tx.GroupClass(**dict(s1.__dict__, counter=i)) for i in range(9)] + [tx.GroupClass(**dict(toy[8].__dict__, counter=9))]   # nine S1 groups, one S6 group
    acc = cv.account_classes(classes, 10)
    assert acc.S['S1'] == 9 and acc.S['S6'] == 1 and acc.held_units_s5 == 0
    row = cv.make_row([acc], 10)
    acelp, hq, tcx, other = row['N1_hat']
    assert (acelp['reliable'], acelp['reason'], acelp['bias'], acelp['imputed']) == (False, 'bias_untestable', None, True)
    assert acelp['value'] == pytest.approx(540 / 600)
    for e in (hq, tcx, other):
        assert (e['reliable'], e['reason'], e['value'], e['bias']) == (False, 'few_words', None, None)
    assert row['words']['Wrx'] == [540, 0, 0, 0] and row['words']['Wpart'] == [0, 0, 0, 0]


# ------------------------------------------------------------------------------------------------ the defensive checks of an account

def test_the_account_checks_name_a_broken_strata_split_or_rescue_count_when_a_count_is_tampered_with():
    """account_classes derives S1_m8hi/idle/m8lo, the S2 split and the rescue count from the same classes as the statuses, so a
    classified block can never break these three identities; a WindowAccount edited afterwards (a bug in a caller) is named by the
    check that the run stops on."""
    import dataclasses
    acc = cv.account_classes(S.toy_classes(), 10)
    cv._check_identities(acc)                                                            # the honest account passes
    assert (acc.S1_m8hi, acc.S1_idle, acc.S1_m8lo, acc.S2_audit_fail, acc.S2_margin_fail, acc.rescue) == (3, 0, 1, 1, 0, 0)

    def named(**changes):
        with pytest.raises(cv.AccountingError) as e:
            cv._check_identities(dataclasses.replace(acc, **changes))
        return str(e.value)

    assert 'S1_strata_sum' in named(S1_m8lo=acc.S1_m8lo + 1)
    assert 'S1_strata_sum' in named(S1_idle=acc.S1_idle + 1) and 'S1_strata_sum' in named(S1_m8lo=acc.S1_m8lo - 1)
    assert 'S2_split_sum' in named(S2_margin_fail=acc.S2_margin_fail + 1)
    assert 'S2_split_sum' in named(S2_audit_fail=acc.S2_audit_fail - 1)
    assert 'rescue_le_audit_fail' in named(rescue=acc.S2_audit_fail + 1)
    cv._check_identities(dataclasses.replace(acc, rescue=acc.S2_audit_fail))               # equal to the audit-fail count is allowed
