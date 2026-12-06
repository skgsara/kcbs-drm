"""Step 8a, phase select, part 1: eligibility, gap/fill counts and the development-data reproductions.

UT1  eligibility on random status strings: every clause of 6.2, S5 count, first S1, edge windows, transform share over all words
UT4  gap_words, fill_slots (FILL only, M8-usable groups only), fill_m8lo on a toy window with known S1, S2, S5, M8HI, M8LO and idle groups
     and word classes: the integers worked out by hand
FC6  the selection rule on the development sets (dev0448: one programme, 257 eligible windows, 11 selectable; dev1246: no programme);
     the stored `margin` of a dev set is not margin8 and is not read (13.1 item 3)
FC7  the supply of 8-group eligible windows on the Dec-4 merged pair (196 eligible, 21 non-overlapping, 16 with gap >= 60)

The expected values are the spec's words, the fixtures of results/spec-evidence/listen/ and independent computations in this file
(a naive window loop over plain python lists, hand-worked integers); nothing is compared with the implementation's own output.
"""
import csv
import importlib.util
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S  # noqa: E402

from m1lib import listen_dev as D  # noqa: E402
from m1lib import listen_groups as G  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402

PAD = {'hi': 1, 'idle': 2, 'lo': 3}


# ----------------------------------------------------------------------------------------------------------------
# the naive reference of 6.2 and 6.3 over plain python structures
# ----------------------------------------------------------------------------------------------------------------
def unit_modes(g):
    """[(phase, 20 mode bytes)] of the admitted units of a group dict."""
    return [(p, [int(b) for b in g['modes'][20 * p:20 * p + 20]]) for p in g['phases']]


def naive_windows(gs, c_lo, c_hi):
    """Every eligible window of the counter span by the clauses of 6.2, written as a loop per window; returns {c0: dict of the 6.3 and 6.7
    quantities}."""
    by = {g['counter']: g for g in gs}
    out = {}
    for c0 in range(c_lo, c_hi - 8 + 2):
        cs = list(range(c0, c0 + 8))
        if any(c not in by for c in cs):
            continue
        w = [by[c] for c in cs]
        if any(g['edge'] for g in w):                                            # 1
            continue
        if any(g['status'] not in ('S1', 'S2', 'S5') for g in w):                # 2
            continue
        if sum(1 for g in w if g['status'] == 'S5') > 1:                         # 3
            continue
        if w[0]['status'] != 'S1':                                               # 4
            continue
        if sum(1 for g in w if g['status'] == 'S1') < 4:                  # 5
            continue
        words = transform = 0
        for g in w:
            for _, ms in unit_modes(g):
                for b in ms:
                    words += 1
                    transform += S.naive_class(b) in ('hq', 'tcx')
        if words == 0 or Fraction(transform, words) < Fraction(4, 5):            # 6
            continue
        q = dict(gap=0, fill=0, fill_lo=0, e2=0, e3=0, padded=0, mixed=0, e8f7=0, hi=0, idle=0, lo=0, transform=transform, words=words)
        for g in w:
            u = unit_modes(g)
            q['padded'] += len(u) == 0
            q['mixed'] += g['mixed_rx']
            if g['status'] == 'S2':
                q['gap'] += 60
            if g['status'] == 'S5':
                q['gap'] += 20 * len(u)
            if g['status'] in ('S1', 'S2'):
                q['e8f7'] += sum(1 for _, ms in u for b in ms if 0xE8 <= b <= 0xF7)
            if g['status'] == 'S1':
                q[g['stratum']] += 1
                for p, ms in u:
                    for j, b in enumerate(ms):
                        if 0x50 <= b <= 0x9F:
                            role = (20 * p + j) % 4
                            if g['stratum'] == 'lo':
                                q['fill_lo'] += role == 1
                            else:
                                q['fill'] += role == 1
                                q['e2'] += role == 2
                                q['e3'] += role == 3
        out[c0] = q
    return out


def compare(gs, c_lo, c_hi):
    gt = S.table_of(gs)
    got = {w.c0: w for w in G.eligible_windows(gt, c_lo, c_hi)}
    want = naive_windows(gs, c_lo, c_hi)
    assert sorted(got) == sorted(want)
    for c0, w in got.items():
        q = want[c0]
        assert (w.gap_words, w.fill_slots, w.fill_m8lo) == (q['gap'], q['fill'], q['fill_lo']), c0
        assert w.eligible_slots == (q['e2'], q['e3']), c0
        assert (w.padded_groups, w.mixed_receiver, w.other_e8_f7) == (q['padded'], q['mixed'], q['e8f7']), c0
        assert (w.s1_m8hi, w.s1_idle, w.s1_m8lo) == (q['hi'], q['idle'], q['lo']), c0
        assert (w.transform_words, w.words) == (q['transform'], q['words']), c0
        assert w.statuses == ''.join(g['status'][1] for g in [g for g in gs if c0 <= g['counter'] < c0 + 8])
    return got


def random_groups(seed, n=420, first=5_000_000, gap_prob=0.03):
    """Random group dicts with counter gaps, edge runs, random statuses and random mode bytes (the transform share varies by region so
    that both sides of 0.80 occur)."""
    rng = np.random.default_rng(seed)
    status_names = ['S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7']
    weights = np.array([0.52, 0.14, 0.03, 0.02, 0.18, 0.08, 0.03])
    gs, c, edge_left = [], first, 0
    tshare = 0.9
    for i in range(n):
        c += 1 + int(rng.random() < gap_prob)
        if i % 30 == 0:
            tshare = rng.choice([0.62, 0.78, 0.82, 0.9, 0.97, 1.0])
        if edge_left == 0 and rng.random() < 0.02:
            edge_left = int(rng.integers(3, 25))
        edge = int(edge_left > 0)
        edge_left = max(0, edge_left - 1)
        st = status_names[int(rng.choice(7, p=weights / weights.sum()))]
        if st in ('S1', 'S2'):
            phases = (0, 1, 2)
        elif st == 'S5':
            phases = tuple(sorted(rng.choice(3, size=int(rng.integers(1, 3)), replace=False).tolist()))
        else:
            phases = tuple(sorted(rng.choice(3, size=int(rng.integers(0, 4)), replace=False).tolist()))
        modes = np.where(rng.random(60) < tshare, rng.choice([0xF8, 0xFA, 0xFB, 0xFC, 0xFF], 60), 0).astype(np.uint8)
        other = modes == 0
        # the non-transform words: ACELP, INACTIVE range edges, and class-other bytes (including 0xE8-0xF7 and 0xA0)
        pool = np.array([0x50, 0x6F, 0x70, 0x77, 0x9F, 0xA0, 0xE7, 0xE8, 0xF0, 0xF7, 0x4F, 0x00], np.uint8)
        modes[other] = rng.choice(pool, int(other.sum()))
        gs.append(S.grp(c, st, str(rng.choice(['hi', 'hi', 'lo', 'idle'])), modes, phases, edge, int(rng.random() < 0.1)))
    return gs


# ----------------------------------------------------------------------------------------------------------------
# UT1
# ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('seed', list(range(10)))
def test_UT1_eligibility_equals_a_naive_reference_on_random_status_strings(seed):
    gs = random_groups(seed)
    c_lo, c_hi = gs[0]['counter'] - 2, gs[-1]['counter'] + 3                     # a span that starts before and ends after the table
    got = compare(gs, c_lo, c_hi)
    if seed == 0:
        assert len(got) > 5, 'the random generator must produce eligible windows, or the test proves nothing'


def test_UT1_the_random_sets_exercise_every_clause():
    """Over the seeds of the test above each clause of 6.2 rejects at least one window that passes all the others, so that no clause is
    untested: re-evaluated by the naive loop with one clause removed at a time."""
    rejected = {k: 0 for k in ('edge', 'status', 's5', 'first', 'min_s1', 'share')}
    for seed in range(10):
        gs = random_groups(seed)
        by = {g['counter']: g for g in gs}
        for c0 in range(gs[0]['counter'], gs[-1]['counter'] - 6):
            cs = range(c0, c0 + 8)
            if any(c not in by for c in cs):
                continue
            w = [by[c] for c in cs]
            words = sum(len(ms) for g in w for _, ms in unit_modes(g))
            tr = sum(S.naive_class(b) in ('hq', 'tcx') for g in w for _, ms in unit_modes(g) for b in ms)
            ok = dict(edge=not any(g['edge'] for g in w), status=all(g['status'] in ('S1', 'S2', 'S5') for g in w),
                      s5=sum(g['status'] == 'S5' for g in w) <= 1, first=w[0]['status'] == 'S1',
                      min_s1=sum(g['status'] == 'S1' for g in w) >= 4, share=words > 0 and Fraction(tr, words) >= Fraction(4, 5))
            for k in rejected:
                if not ok[k] and all(v for kk, v in ok.items() if kk != k):
                    rejected[k] += 1
    assert all(v > 0 for v in rejected.values()), rejected


def _eight(statuses, **kw):
    return [S.grp(1000 + i, s, **kw) for i, s in enumerate(statuses)]


def test_UT1_clause_by_clause_on_constructed_windows():
    base = ['S1', 'S2', 'S1', 'S1', 'S2', 'S1', 'S1', 'S1']
    assert len(compare(_eight(base), 1000, 1007)) == 1
    # 1: an edge group anywhere in the 8
    for i in range(8):
        gs = _eight(base)
        gs[i]['edge'] = 1
        assert compare(gs, 1000, 1007) == {}
    # 2: S3, S4, S6, S7 in any position
    for bad in ('S3', 'S4', 'S6', 'S7'):
        for i in range(1, 8):
            st = list(base)
            st[i] = bad
            assert compare(_eight(st), 1000, 1007) == {}, (bad, i)
    # 3: one S5 is allowed (gap counts its admitted units), two are not
    st = list(base)
    st[4] = 'S5'
    gs = _eight(st)
    gs[4]['phases'] = (0, 1)
    got = compare(gs, 1000, 1007)
    assert got[1000].gap_words == 60 + 20 * 2
    st[6] = 'S5'
    assert compare(_eight(st), 1000, 1007) == {}
    # 4: the first group must be S1 (S2 or S5 first: not eligible)
    for first in ('S2', 'S5'):
        st = list(base)
        st[0] = first
        assert compare(_eight(st), 1000, 1007) == {}
    # 5: at least 4 S1 (3 is not enough): S1 first + 2 S2 + 1 S5 + 4 S2 -> 1 S1 ... build exactly 3 and exactly 4
    assert compare(_eight(['S1', 'S1', 'S1', 'S2', 'S2', 'S2', 'S2', 'S5']), 1000, 1007) == {}
    assert len(compare(_eight(['S1', 'S1', 'S1', 'S1', 'S2', 'S2', 'S2', 'S5']), 1000, 1007)) == 1
    # a missing counter inside the 8 and a span that does not contain the 8
    gs = _eight(base)
    del gs[3]
    assert compare(gs, 1000, 1007) == {}
    assert compare(_eight(base), 1000, 1006) == {} and compare(_eight(base), 1001, 1008) == {}


def test_UT1_transform_share_is_exact_at_the_edge_and_counts_all_words():
    """480 words (8 S1 groups x 3 units x 20): 96 non-transform words give 384 / 480 = 0.80 exactly (eligible), 97 do not; HQ 0xF8-0xFB and
    TCX20 0xFC-0xFF count, 0xE8-0xF7 and 0xA0-0xE7 do not (class other), ACELP does not."""
    def window(n_bad, bad_byte):
        gs = _eight(['S1'] * 8)
        left = n_bad
        for g in gs:
            m = S.modes60(S.TCX)
            for w in range(60):
                if left:
                    m[w] = bad_byte
                    left -= 1
            g['modes'] = m
        return gs
    for bad in (0x60, 0xA0, 0xE8, 0xF7, 0x00, 0x4F):
        assert len(compare(window(96, bad), 1000, 1007)) == 1, hex(bad)
        assert compare(window(97, bad), 1000, 1007) == {}, hex(bad)
    # transform bytes: any of them never counts against the share
    for good in (0xF8, 0xFB, 0xFC, 0xFF):
        gs = window(0, 0)
        for g in gs:
            g['modes'] = S.modes60(good)
        assert len(compare(gs, 1000, 1007)) == 1
    # the admitted units of the S5 group count in the share (all words), a group without admitted unit adds no word
    gs = _eight(['S1', 'S1', 'S1', 'S1', 'S5', 'S5'][:5] + ['S2'] * 3)
    gs[4]['phases'] = (0,)
    gs[4]['modes'] = S.modes60(0x30)                                        # 20 class-other words: 20 / (7 * 60 + 20) = 0.0476 non-transform
    assert len(compare(gs, 1000, 1007)) == 1
    gs[4]['modes'] = S.modes60(0x30)
    for g in gs[5:]:
        g['modes'] = S.modes60(0x30)                                         # the S2 groups are class other too: share falls below 0.8
    assert compare(gs, 1000, 1007) == {}


# ----------------------------------------------------------------------------------------------------------------
# UT4 - the toy window worked out by hand
# ----------------------------------------------------------------------------------------------------------------
def toy_window():
    """c0 = 1000. Statuses 1 2 1 1 5 1 2 1. Per group (planted words; every other word is TCX20 0xFC):
      g0 S1 hi    role 1: 0x50, 0x9F, 0x60 (ACELP), 0x4F, 0xA0 (class other); role 2: two ACELP; role 3: one ACELP
      g1 S2       role 0: 0xE8 x2 (other, e8f7); role 1: six ACELP
      g2 S1 lo    role 1: two ACELP; role 2: four; role 3: four          (mixed_rx 1)
      g3 S1 idle  role 0: 0xF7 (e8f7); role 1: four ACELP; role 2: one; role 3: three   (mixed_rx 1)
      g4 S5       phases 0 and 1 (two admitted units); role 1: five ACELP; role 0: 0xE8 x4
      g5 S1 hi    role 1: one ACELP; role 3: two
      g6 S2       nothing planted
      g7 S1 lo    role 1: five ACELP"""
    A = S.ACELP

    def mk(plant):
        return S.modes60(plant=plant)
    return [
        S.grp(1000, 'S1', 'hi', mk([(1, 0x50), (1, 0x9F), (1, A), (1, 0x4F), (1, 0xA0), (2, A), (2, A), (3, A)])),
        S.grp(1001, 'S2', modes=mk([(0, 0xE8)] * 2 + [(1, A)] * 6)),
        S.grp(1002, 'S1', 'lo', mk([(1, A)] * 2 + [(2, A)] * 4 + [(3, A)] * 4), mixed_rx=1),
        S.grp(1003, 'S1', 'idle', mk([(0, 0xF7)] + [(1, A)] * 4 + [(2, A)] + [(3, A)] * 3), mixed_rx=1),
        S.grp(1004, 'S5', modes=mk([(1, A)] * 5 + [(0, 0xE8)] * 4), phases=(0, 1)),
        S.grp(1005, 'S1', 'hi', mk([(1, A)] + [(3, A)] * 2)),
        S.grp(1006, 'S2'),
        S.grp(1007, 'S1', 'lo', mk([(1, A)] * 5)),
    ]


def test_UT4_gap_fill_and_strata_on_the_hand_worked_toy_window():
    gt = S.table_of(toy_window())
    (w,) = G.eligible_windows(gt, 1000, 1007)
    assert w.c0 == 1000 and w.statuses == '12115121'
    # gap_words = 60 * n_S2 + 20 * (admitted units of the S5 group) = 60 * 2 + 20 * 2
    assert w.gap_words == 160
    # fill_slots: role-1 ACELP-class slots of the M8-usable S1 groups only (hi g0, idle g3, hi g5): 3 + 4 + 1; the S2 group's six, the S5
    # group's five and the M8LO groups' are not FILL; 0x4F and 0xA0 are not ACELP class
    assert w.fill_slots == 8
    # fill_m8lo: the same count over the M8LO S1 groups (g2: 2, g7: 5), never in fill_slots
    assert w.fill_m8lo == 7
    # eligible_slots (role 2, role 3) in the M8-usable S1 groups: g0 (2, 1) + g3 (1, 3) + g5 (0, 2)
    assert w.eligible_slots == (3, 6)
    assert (w.s1_m8hi, w.s1_idle, w.s1_m8lo) == (2, 1, 2)
    assert w.mixed_receiver == 2 and w.padded_groups == 0
    # other_e8_f7: class other with a byte 0xE8-0xF7 in the S1 and S2 groups (g1: 2, g3: 1); the S5 group's four are not counted
    assert w.other_e8_f7 == 3
    # transform share: 7 groups x 60 + 40 words = 460; non-transform words = 8 + 8 + 10 + 9 + 9 + 3 + 0 + 5 = 52 -> 408 / 460
    assert (w.words, w.transform_words) == (460, 408)


def test_UT4_a_group_without_admitted_unit_is_padded_and_the_strata_edge_is_on_the_float32_value():
    gs = toy_window()
    # an S2 group whose unit rows are all absent: padded (no admitted unit), contributes no word
    gs[6]['phases'] = ()
    (w,) = G.eligible_windows(S.table_of(gs), 1000, 1007)
    assert w.padded_groups == 1 and w.words == 460 - 60 and w.gap_words == 160            # an S2 group still adds 60 gap words
    # the margin edge: float32 5.0 is M8HI, its float32 neighbour below (4.999999523162842) is M8LO (2.4)
    below = float(np.nextafter(np.float32(5.0), np.float32(0)))
    assert below == 4.999999523162842
    assert G.stratum_of('text', np.float32(5.0)) == G.STRATUM_HI
    assert G.stratum_of('text', np.float32(below)) == G.STRATUM_LO
    assert G.stratum_of('idle', np.float32(np.inf)) == G.STRATUM_IDLE
    assert G.stratum_of('idle', np.float32(1.0)) == G.STRATUM_IDLE, 'idle is decided by prov, never by the margin'
    assert G.stratum_of('text', np.float32(np.inf)) == G.STRATUM_HI
    with pytest.raises(ValueError):
        G.stratum_of('text', np.float32(np.nan))


def test_UT4_every_mode_byte_is_classified_as_the_spec_says():
    """256 byte values: mode_mix.classify (the pinned module the generator imports), frame_policy.mode_class (ACELP or INACTIVE iff
    0x50-0x9F) and the unit features of the table agree with the byte ranges of 2.1 and 6.3."""
    from m1lib import clock
    mm = clock._mode_mix()
    spec = importlib.util.spec_from_file_location('fp8a', S.REPO / 'examples' / 'dec04' / 'scheduler' / 'frame_policy.py')
    fp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fp)
    for b in range(256):
        c = int(mm.classify(np.array([b], np.uint8))[0])
        assert {'acelp': 0, 'hq': 1, 'tcx': 2, 'other': 3}[S.naive_class(b)] == c, hex(b)
        assert (fp.mode_class(b) in (fp.ACELP, fp.INACTIVE)) == (0x50 <= b <= 0x9F), hex(b)
        du = np.full((1, 716), 0x11, np.uint8)
        du[0, mm.POS] = b
        f = G.unit_features(du)
        want_transform = 20 if S.naive_class(b) in ('hq', 'tcx') else 0
        want_acelp = 5 if 0x50 <= b <= 0x9F else 0
        assert int(f['transform'][0]) == want_transform and int(f['words'][0]) == 20, hex(b)
        assert [int(f['r%d' % r][0]) for r in (1, 2, 3)] == [want_acelp] * 3, hex(b)
        assert int(f['e8f7'][0]) == (20 if 0xE8 <= b <= 0xF7 else 0), hex(b)


# ----------------------------------------------------------------------------------------------------------------
# FC6 - the development sets
# ----------------------------------------------------------------------------------------------------------------
FC6 = json.loads((S.FIX_LISTEN / 'fc6-selection.json').read_text())


def _need(name):
    why = D.dev_data_missing(name)
    if why:
        pytest.skip(why)


def _dev_programmes(name):
    ds = D.load_devset(name)
    labels = json.loads(json.dumps(D.dev_labels(ds)))
    gt = D.dev_group_table(ds)
    ref = LS.BlockRef(gt, int(gt.counters[0]), int(gt.counters[-1]), ds.counters)
    return ds, [LS.programme_from_table('dev', 6140, p, ref) for p in labels['programmes'] if p['label'].startswith('music-')], gt


def test_FC6_dev0448_one_programme_257_eligible_11_selectable():
    _need('dev0448')
    ds, progs, gt = _dev_programmes('dev0448')
    text = '\n'.join(FC6['lines'])
    m = re.search(r"programme (\S+) (\S+) c_lo (\d+) c_hi (\d+) eligible \(stride 1\) (\d+) gap_words>=60 (\d+) fill_slots>=12 (\d+) "
                  r"selectable \(MIN_SEP 25\) (\d+)", text)
    start, label, c_lo, c_hi, n_elig, n_gap, n_fill, n_sel = m.groups()
    assert [(p.start_utc, p.windows, p.minutes, p.label) for p in progs] == [(start, 2, 10.0, label)]
    p = progs[0]
    assert (p.c_lo, p.c_hi) == (int(c_lo), int(c_hi)) == S.counter_span(start, 2) == (43679266, 43679765)
    assert p.n_eligible == int(n_elig) == 257
    elig = G.eligible_windows(gt, p.c_lo, p.c_hi)
    assert sum(1 for w in elig if w.gap_words >= 60) == int(n_gap) == 109
    assert sum(1 for w in elig if w.fill_slots >= 12) == int(n_fill) == 0
    assert p.n_p == int(n_sel) == 11
    top = re.search(r'top by rank: (.*)', text).group(1)
    assert str([(w.c0, w.gap_words, w.fill_slots) for w in p.L[:8]]) == top
    top_st = re.search(r'statuses of top: (.*)', text).group(1)
    assert str([w.statuses for w in p.L[:4]]) == top_st
    # C-informative among the first 3 selected: none -> C_NOT_TESTED
    assert not LS.c_tested(p.L[:3]) and sum(1 for w in p.L[:3] if w.fill_slots >= 12) == 0
    # and the naive loop agrees on the whole programme (the dev set is complete groups only: S1 if accepted, else S2, absent -> not eligible)
    gs = []
    for i, c in enumerate(ds.counters.tolist()):
        modes = ds.du[i].reshape(3, 716)[:, S.mm().POS].reshape(60)
        gs.append(S.grp(c, 'S1' if ds.accepted[i] else 'S2', 'hi', modes, (0, 1, 2)))
    want = naive_windows(gs, p.c_lo, p.c_hi)
    assert sorted(want) == [w.c0 for w in elig]
    assert [want[w.c0]['gap'] for w in elig] == [w.gap_words for w in elig]


def test_FC6_dev1246_has_no_programme():
    _need('dev1246')
    ds = D.load_devset('dev1246')
    assert D.dev_labels(ds)['programmes'] == []
    assert D.dev_programmes(ds) == []


def test_FC6_the_dev_margin_field_is_never_read(tmp_path):
    """13.1 item 3: the stored margin of a dev set is neither margin8 nor margin5. Replace it with NaN (and with zeros): the table, the
    strata and the window numbers must not move."""
    _need('dev0448')
    src = D.DEVSETS_DIR / 'dev0448.npz'
    with np.load(src) as z:
        arrays = {k: z[k] for k in z.files}
    ref = D.dev_group_table(D.load_devset('dev0448'))
    for fill in (np.nan, 0.0, 1e9):
        arrays['margin'] = np.full_like(arrays['margin'], fill)
        p = tmp_path / ('m%s.npz' % str(fill).replace('.', '_'))
        np.savez(p, **arrays)
        t = D.dev_group_table(D.load_devset(p))
        assert (t.stratum == ref.stratum).all() and (t.status == ref.status).all()
    # every accepted dev group is M8HI (the declared simplification); with no declared M8LO counter there is no M8LO group
    assert int((ref.stratum == G.STRATUM_LO).sum()) == 0 and int((ref.stratum == G.STRATUM_HI).sum()) == int((ref.status == 1).sum())
    assert not hasattr(D.load_devset('dev0448'), 'margin')
    # declared M8LO counters are removed from FILL and counted in fill_m8lo
    ds = D.load_devset('dev0448')
    lo = [int(c) for c, a in zip(ds.counters, ds.accepted) if a][::50]
    t = D.dev_group_table(ds, m8lo_counters=lo)
    assert int((t.stratum == G.STRATUM_LO).sum()) == len(lo)
    with pytest.raises(ValueError):
        D.dev_group_table(ds, m8lo_counters=[int(ds.counters[ds.accepted == 0][0])])


# ----------------------------------------------------------------------------------------------------------------
# FC7 - the supply on the Dec-4 merged pair
# ----------------------------------------------------------------------------------------------------------------
FC7 = json.loads((S.FIX_LISTEN / 'fc7-supply.json').read_text())


def fc7_table():
    rows = list(csv.DictReader(open(S.FIX_LISTEN / 'fc7-counter-status.csv')))
    gs = []
    for r in rows:
        held = int(r['phases_held'])
        gs.append(S.grp(int(r['counter']), 'S%s' % r['status'], 'hi', phases=tuple(range(held))))
    return gs


def test_FC7_written_rule_supply_on_the_dec4_pair():
    """The CSV is the status supply of the Dec-4 merged pair (S1 506, S2 46, S5 266, S6 469 over 1287 counters). Speech content: every word
    is TCX here so that the share clause passes and the status clauses alone decide, as in the fixture's own script."""
    gs = fc7_table()
    st = [g['status'] for g in gs]
    assert (len(gs), st.count('S1'), st.count('S2'), st.count('S5'), st.count('S6')) == (FC7['span_groups'], FC7['S1'], FC7['S2'], FC7['S5'],
                                                                                      FC7['S6'])
    gt = S.table_of(gs)
    first, last = gs[0]['counter'], gs[-1]['counter']
    elig = G.eligible_windows(gt, first, last)
    want = FC7['written_rule_max_S5_1_first_S1_min_S1_4_sep_25']
    assert len(elig) == want['eligible'] == 196
    L = G.selectable(elig)
    assert len(L) == want['non_overlapping'] == 21
    assert sum(1 for w in L if w.gap_words >= 60) == want['with_gap_ge_60'] == 16
    per = {}
    for w in L:
        per[str((w.c0 - first) // 500)] = per.get(str((w.c0 - first) // 500), 0) + 1
    assert per == want['per_500_block']
    # the separation variants of the fixture are the same walk with another MIN_SEP
    for sep in (40, 8, 12, 16):
        v = FC7['variants']['max_S5=1 first_S1=True last_S1=False min_S1=4 sep=%d' % sep]
        Ls = G.selectable(elig, sep)
        assert (len(Ls), sum(1 for w in Ls if w.gap_words >= 60)) == (v['non_overlapping'], v['with_gap_ge_60']), sep
