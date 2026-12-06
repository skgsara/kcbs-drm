"""Step 8a, phase select, part 6: the VALUES of selection.json (LISTEN-SESSION-SPEC 6.7) against an independent reference.

The reference of this file is written from the text of 6.2 to 6.7 with plain loops over the group dicts the replay files were built from
(it uses nothing of m1lib.listen_groups, listen_select or listen_span): the eligible windows and their counts, the ranking and the walk of
6.4, the replacement bookkeeping of 6.6, flo_index of 6.9 step 2, the span of 7.1 step 2 (with the origin rule of 4.1), the sums per programme.
selection.json produced by the whole phase (replay files -> input stage -> pass 1 -> injected measurements -> final selection -> file) must
equal the document the reference builds, field by field, for every excerpt and every programme: a field that is mis-wired (a swapped role, a
stratum, a rank, an origin, a used flag) changes a value here.

The night has three programmes with different shapes (the same shapes as the UT20 scenario: n_p 11, 9 and 5, a_p 8, 7 and 5, pools of 3, 2
and 0 windows), long runs that make n_eligible exceed n_selectable, groups of every status and stratum in the windows, padded groups, mixed
receivers, other_e8_f7 words and boundary mode bytes, a C_NOT_TESTED programme, null excerpts, a replacement by a pool window, a pool
window that fails itself, a pool window that is never used, a programme that ends with fewer excerpts than a_p, spans whose origin is a
later counter than c_start, and two refused frequency-blocks with their detail.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S  # noqa: E402

import listen_session as LSN  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import listen_constants as K  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402

TCX, HQ, MIX = 'music-TCX-heavy', 'music-HQ-heavy', 'music-mixed'

P0_START, P1_START, P2_START = '2026-12-06T18:00:00Z', '2026-12-06T19:00:00Z', '2026-12-07T18:00:00Z'


# ----------------------------------------------------------------------------------------------------------------
# the groups of a tile
# ----------------------------------------------------------------------------------------------------------------
def plant_modes(a1=0, a2=0, a3=0, e8=0, decoy=False):
    """60 mode bytes (word w = 20 p + j, role = w mod 4): TCX20 everywhere, a1 / a2 / a3 ACELP-class words in role 1 / 2 / 3 (the bytes 0x60,
    0x50 and 0x9F, the inclusive ends of 0x50-0x9F), e8 words of the byte range 0xE8-0xF7 in role 0 (0xE8, 0xF0, 0xF7); decoy: one word just
    above (0xA0) and one just below (0x4F) the ACELP range, which are class `other` and neither fill nor e8f7."""
    m = np.full(60, S.TCX, np.uint8)
    acelp = (0x60, 0x50, 0x9F)
    for i in range(a1):
        m[1 + 4 * i] = acelp[i % 3]
    for i in range(a2):
        m[2 + 4 * i] = acelp[(i + 1) % 3]
    for i in range(a3):
        m[3 + 4 * i] = acelp[(i + 2) % 3]
    for i in range(e8):
        m[0 + 4 * i] = (0xE8, 0xF0, 0xF7)[i % 3]
    if decoy:
        m[1 + 4 * a1] = 0xA0
        m[2 + 4 * a2] = 0x4F
    return m


def rich_tile(c0, seed, profile, long_run=False):
    """The groups of one tile (8 groups, 10 with long_run, whose groups 0..2 are S1 so that the windows c0, c0 + 1 and c0 + 2 are all
    eligible). Position 0 is S1; 0 to 3 S2 groups (admitted units: all three, two, or none = a padded group), maybe one S5 group (one or two
    admitted units); the S1 groups have a stratum and ACELP-class words by `profile`: 'rich' (a1 1..4, hi / lo / idle), 'low' (a1 0..1: fill
    below FILL_MIN), 'full' (a1 3..4, hi / idle only: fill at least 12). mixed_rx is set on some groups."""
    rng = np.random.default_rng(seed)
    n_s2 = int(rng.integers(0, 4))
    has_s5 = bool(rng.integers(0, 2))
    free = [3, 4, 5, 6, 7] if long_run else [1, 2, 3, 4, 5, 6, 7]
    rng.shuffle(free)
    s2_pos = set(free[:n_s2])
    s5_pos = free[n_s2] if has_s5 else None
    out = []
    for i in range(10 if long_run else 8):
        c = c0 + i
        mixed = int(rng.random() < 0.2)
        if i in s2_pos:
            ph = ((0, 1, 2), (0, 1), (1, 2), ())[int(rng.integers(0, 4))]
            out.append(S.grp(c, 'S2', modes=plant_modes(e8=int(rng.integers(0, 2))), phases=ph, mixed_rx=mixed))
        elif i == s5_pos:
            ph = ((0,), (0, 1), (0, 2))[int(rng.integers(0, 3))]
            out.append(S.grp(c, 'S5', modes=plant_modes(e8=1), phases=ph, mixed_rx=mixed))
        else:
            if profile == 'full':
                stratum, a1 = ('hi', 'idle')[int(rng.integers(0, 2))], int(rng.integers(3, 5))
            else:
                stratum = ('hi', 'hi', 'lo', 'idle')[int(rng.integers(0, 4))]
                a1 = int(rng.integers(0, 2)) if profile == 'low' else int(rng.integers(1, 5))
            out.append(S.grp(c, 'S1', stratum, modes=plant_modes(a1, int(rng.integers(0, 3)), int(rng.integers(0, 3)), int(rng.integers(0, 2)),
                                                                 decoy=bool(rng.integers(0, 2))), mixed_rx=mixed))
    return out


def rich_programme(start, windows, tiles, base, extra=()):
    """The groups of the counters of one programme: S6 rows (no unit), the tiles (a dict {k: (profile, long_run)}) at c_lo + 25 k, and the
    groups of `extra` ((offset from c_lo, maker of the group), ...). Returns (c_lo, groups). A long-run tile is followed by an empty tile
    slot, so that its windows c0 + 1 and c0 + 2 never come within 25 counters of another tile's window."""
    c_lo, _ = S.counter_span(start, windows)
    by = {}
    for o in range(250 * windows):
        by[c_lo + o] = S.grp(c_lo + o, 'S6')
    for k, (profile, long_run) in tiles.items():
        if long_run:
            assert k + 1 not in tiles
        for g in rich_tile(c_lo + 25 * k, base + 17 * k, profile, long_run):
            by[g['counter']] = g
    for off, make in extra:
        by[c_lo + off] = make(c_lo + off)
    return c_lo, [by[c] for c in sorted(by)]


def tiles_of(ks, profile, long_at=()):
    return {k: (profile, k in long_at) for k in ks}


def build_blocks():
    """b1 6140: P0 (TCX, 60 min, 11 tiles, 2 long runs, ten leading rows without an admitted unit, the first of them a late group with only
    non-held unit rows) and P1 (HQ, 50 min, 9 tiles of low fill, an S1 and an S2 group ahead of the first tile); b1 3205: valid false; b2 6140:
    P2 (mixed, 40 min, 5 tiles of full fill, an S5 group ahead of the first tile); b2 3205: a keys file with a legacy row."""
    lead0 = ((-10, lambda c: S.grp(c, 'S3', late=((0, False), (1, True)))), ) + tuple((o, lambda c: S.grp(c, 'S6')) for o in range(-9, 0))
    c0_, g0 = rich_programme(P0_START, 2, tiles_of((0, 1, 2, 4, 5, 6, 8, 9, 10, 11, 12), 'rich', long_at=(2, 6)), 1000, extra=lead0)
    c1_, g1 = rich_programme(P1_START, 2, tiles_of((0, 1, 2, 3, 4, 6, 7, 8, 9), 'low', long_at=(4,)), 2000, extra=(
        (-9, lambda c: S.grp(c, 'S1', 'hi', modes=plant_modes(2, 1, 1))), (-8, lambda c: S.grp(c, 'S2', mixed_rx=1))))
    c2_, g2 = rich_programme(P2_START, 1, tiles_of(range(5), 'full'), 3000, extra=((-3, lambda c: S.grp(c, 'S5', phases=(1,), mixed_rx=1)), ))
    cb, gb = rich_programme('2026-12-06T21:00:00Z', 1, tiles_of(range(5), 'rich'), 4000)
    cl, gl = rich_programme('2026-12-07T21:00:00Z', 1, tiles_of(range(6), 'rich'), 5000)
    freq = lambda gs, entries, **kw: dict(gs=gs, programmes=[S.programme_entry(*e) for e in entries], **kw)  # noqa: E731
    blocks = {
        'b1': {6140: freq(g0 + g1, [(P0_START, 2, 60.0, TCX), (P1_START, 2, 50.0, HQ)]),
               3205: freq(gb, [('2026-12-06T21:00:00Z', 1, 90.0, TCX)], valid=False, reasons=['c1_spread:jl1edu-3205-20261206T180000Z'])},
        'b2': {6140: freq(g2, [(P2_START, 1, 40.0, MIX)]),
               3205: freq(gl, [('2026-12-07T21:00:00Z', 1, 15.0, MIX)], mutate=[S.legacy_choice_row(1)])},
    }
    legacy_counter = sorted(g['counter'] for g in gl if g['status'] in ('S1', 'S2'))[1]
    progs = [dict(block='b1', khz=6140, start=P0_START, windows=2, label=TCX, minutes=60.0, c_lo=c0_),
             dict(block='b1', khz=6140, start=P1_START, windows=2, label=HQ, minutes=50.0, c_lo=c1_),
             dict(block='b2', khz=6140, start=P2_START, windows=1, label=MIX, minutes=40.0, c_lo=c2_)]
    return blocks, progs, legacy_counter


# ----------------------------------------------------------------------------------------------------------------
# the reference: 6.2, 6.3, 6.4 from the group dicts
# ----------------------------------------------------------------------------------------------------------------
def ref_counts(g):
    """The words of the ADMITTED units of one group: all words, transform (HQ or TCX20) words, ACELP-class words by role, e8f7 words."""
    c = dict(words=20 * len(g['phases']), transform=0, acelp=[0, 0, 0, 0], e8f7=0)
    for p in g['phases']:
        for j in range(20):
            b = int(g['modes'][20 * p + j])
            kind = S.naive_class(b)
            if kind in ('hq', 'tcx'):
                c['transform'] += 1
            if 0x50 <= b <= 0x9F:
                c['acelp'][j % 4] += 1
            if kind == 'other' and 0xE8 <= b <= 0xF7:
                c['e8f7'] += 1
    return c


def ref_window(gmap, c0):
    """The eligible window c0 of 6.2 with its 6.3 quantities and the 6.7 counts, or None."""
    gs = [gmap.get(c0 + i) for i in range(8)]
    if any(g is None for g in gs):
        return None
    st = [g['status'] for g in gs]
    if any(g['edge'] for g in gs) or any(s not in ('S1', 'S2', 'S5') for s in st) or st.count('S5') > 1 or st[0] != 'S1' or st.count('S1') < 4:
        return None
    cnt = [ref_counts(g) for g in gs]
    words, transform = sum(c['words'] for c in cnt), sum(c['transform'] for c in cnt)
    if words == 0 or 5 * transform < 4 * words:
        return None
    usable = [s == 'S1' and g['stratum'] in ('hi', 'idle') for g, s in zip(gs, st)]
    lo = [s == 'S1' and g['stratum'] == 'lo' for g, s in zip(gs, st)]
    return dict(
        c0=c0, statuses=st, gap_words=60 * st.count('S2') + 20 * sum(len(g['phases']) for g, s in zip(gs, st) if s == 'S5'),
        fill_slots=sum(c['acelp'][1] for c, u in zip(cnt, usable) if u), fill_m8lo=sum(c['acelp'][1] for c, u in zip(cnt, lo) if u),
        eligible=(sum(c['acelp'][2] for c, u in zip(cnt, usable) if u), sum(c['acelp'][3] for c, u in zip(cnt, usable) if u)),
        padded_groups=sum(1 for g in gs if not g['phases']), mixed_receiver=sum(1 for g in gs if g['mixed_rx']),
        other_e8_f7=sum(c['e8f7'] for c, s in zip(cnt, st) if s in ('S1', 'S2')),
        s1_m8hi=sum(1 for g, s in zip(gs, st) if s == 'S1' and g['stratum'] == 'hi'),
        s1_idle=sum(1 for g, s in zip(gs, st) if s == 'S1' and g['stratum'] == 'idle'), s1_m8lo=sum(1 for u in lo if u))


def ref_rank_key(w):
    return (0 if w['gap_words'] >= 60 and w['fill_slots'] >= 12 else 1, 0 if w['gap_words'] >= 60 else 1, -w['gap_words'], -w['fill_slots'],
            w['c0'])


def ref_selectable(wins):
    taken = []
    for w in sorted(wins, key=ref_rank_key):
        if all(abs(w['c0'] - t['c0']) >= 25 for t in taken):
            taken.append(dict(w, rank=len(taken)))
    return taken


def ref_span(gmap, c_lo, c_hi, c0s):
    """7.1 step 2 with the origin rule of 4.1: the counters are those of the groups csv, an admitted unit is a held row."""
    first, last = min(gmap), max(gmap)
    c_start = max(c_lo - 25, first)
    c_stop = min(c_hi + 5, last, 5 + max(c0s) + 7)
    adm = [c for c in sorted(gmap) if gmap[c]['phases'] and c_start <= c <= c_stop]
    origin, c_last = adm[0], adm[-1]
    s1 = sum(1 for c in gmap if origin <= c <= c_last and gmap[c]['status'] == 'S1')
    return dict(c_start=c_start, c_stop=c_stop, c_origin=origin, c_last=c_last, span_groups=c_last - origin + 1, span_s1=s1)


# ----------------------------------------------------------------------------------------------------------------
# the injected render measurements: functions of (programme index, c0), so that nothing is constant
# ----------------------------------------------------------------------------------------------------------------
def m_rms(i, c0):
    return -20.0 - ((c0 * 7 + i) % 97) / 8.0


def m_solved(i, c0):
    return ((c0 % 5) + 1 + i, (c0 % 3) + 4 + 2 * i)


def m_fill_removed(i, c0):
    return (c0 % 4) + i


def m_solved_removed(i, c0):
    return ((c0 % 2) + 1 + i, (c0 % 3) + 1)


SPAN_SOLVED = {0: (100, 300), 1: (107, 311), 2: (114, 322)}
RENDER_LOG = ['2026-12-06T20:00:00Z', '2026-12-06T20:01:30Z', '2026-12-06T20:03:00Z']

# (programme index, rank in L_p): what the render phase reports for that window
DROPS = {(0, 2): 'silence', (0, 5): 'rail', (1, 0): 'rail_floor', (1, 7): 'rail', (2, 1): 'silence', (2, 3): 'rail_e'}
NULLS = {(0, 0), (0, 4), (1, 3), (2, 0), (2, 2)}
REASON = {'silence': 'near_silence', 'rail': 'rail', 'rail_floor': 'rail', 'rail_e': 'rail'}


def make_measure(p1, c0_of_rank):
    """Measurements for every chosen and pool window of pass 1: rank -> window through the reference lists (c0_of_rank[(i, rank)])."""
    rank_of = {(i, c0): r for (i, r), c0 in c0_of_rank.items()}
    out = {}
    for up in p1.used:
        for w in up.chosen + up.pool:
            r = rank_of[(up.index, w.c0)]
            kind = DROPS.get((up.index, r))
            kw = dict(s_rms_dbfs=m_rms(up.index, w.c0), solved_slots=m_solved(up.index, w.c0), null_c=(up.index, r) in NULLS,
                      m8lo_removed_fill=m_fill_removed(up.index, w.c0), m8lo_removed_solved=m_solved_removed(up.index, w.c0))
            if kind == 'silence':
                kw['s_rms_dbfs'] = -60.0
            elif kind == 'rail':
                kw['rail_s'] = True
            elif kind == 'rail_floor':
                kw['rail_floor'] = True
            elif kind == 'rail_e':
                kw['rail_e'] = True
            out[(up.index, w.c0)] = LS.WindowMeasure(**kw)
    return LS.Measurements(out, {i: {'solved': v} for i, v in SPAN_SOLVED.items()}, list(RENDER_LOG))


def reference(blocks, progs, legacy_counter):
    """The whole expected content of selection.json (except the replay hashes), built from the group dicts."""
    gmaps = {(b, k): {g['counter']: g for g in f['gs']} for b, fr in blocks.items() for k, f in fr.items()}
    ref = []
    for i, p in enumerate(progs):
        gm = gmaps[(p['block'], p['khz'])]
        c_lo, c_hi = p['c_lo'], p['c_lo'] + 250 * p['windows'] - 1
        wins = [w for w in (ref_window(gm, c0) for c0 in range(c_lo, c_hi - 6)) if w]
        L = ref_selectable(wins)
        ref.append(dict(p, index=i, gm=gm, c_hi=c_hi, n_eligible=len(wins), L=L))
    # the order of 6.5 step 1 for these three (n_p >= 3 for all): longer first; and the hand-worked allocation of 6.5 steps 4 and 5
    assert [len(r['L']) for r in ref] == [11, 9, 5] and [-r['minutes'] for r in ref] == sorted(-r['minutes'] for r in ref)
    a_p = [8, 7, 5]                         # 3,3,3 -> +1 in the order of step 1 while any programme is below min(n_p, 8): 5,5,5 -> 8,7,5
    assert sum(a_p) == 20
    n = 0
    flo = {}
    for r, a in zip(ref, a_p):
        r['a_p'], r['chosen'], r['pool'] = a, r['L'][:a], r['L'][a:a + 4]
        for w in sorted(r['chosen'], key=lambda w: w['c0']):
            flo[(r['index'], w['c0'])] = n
            n += 1
    for r in ref:
        for w in r['pool']:
            flo[(r['index'], w['c0'])] = n
            n += 1
    assert n == 25
    c0_of_rank = {(r['index'], w['rank']): w['c0'] for r in ref for w in r['L']}
    # 6.6: the dropped chosen windows in rank order take the valid pool windows in rank order
    for r in ref:
        i = r['index']
        dropped = [w for w in r['chosen'] if (i, w['rank']) in DROPS]
        valid = [w for w in r['pool'] if (i, w['rank']) not in DROPS]
        kept = [(w, None, None) for w in r['chosen'] if (i, w['rank']) not in DROPS]
        repl = [(new, REASON[DROPS[(i, old['rank'])]], old['c0']) for old, new in zip(dropped, valid)]
        r['final'] = sorted(kept + repl, key=lambda t: t[0]['c0'])
        r['pool_used'] = {w['c0']: w['c0'] in {t[0]['c0'] for t in repl} for w in r['pool']}
        r['c_tested'] = sum(1 for t in r['final'] if t[0]['fill_slots'] >= 12) >= 3
        r['span'] = ref_span(r['gm'], r['c_lo'], r['c_hi'], [w['c0'] for w in r['chosen'] + r['pool']])
    excerpts, programmes, num = [], [], 0
    for r in ref:
        i = r['index']
        for w, reason, replaced in r['final']:
            num += 1
            sl = m_solved(i, w['c0'])
            rs = m_solved_removed(i, w['c0'])
            excerpts.append({
                'id': 'e%02d' % num, 'block_id': r['block'], 'frequency_khz': r['khz'], 'programme': i, 'start_utc': r['start'], 'c0': w['c0'],
                'c_origin': r['span']['c_origin'], 'statuses': w['statuses'], 'gap_words': w['gap_words'], 'fill_slots': w['fill_slots'],
                'fill_m8lo': w['fill_m8lo'], 'rank': w['rank'], 'flo_index': flo[(i, w['c0'])], 'solved_slots': {'2': sl[0], '3': sl[1]},
                'eligible_slots': {'2': w['eligible'][0], '3': w['eligible'][1]}, 'm8lo_removed_fill': m_fill_removed(i, w['c0']),
                'm8lo_removed_solved': {'2': rs[0], '3': rs[1]}, 'padded_groups': w['padded_groups'], 'mixed_receiver': w['mixed_receiver'],
                'other_e8_f7': w['other_e8_f7'], 'S1_m8hi': w['s1_m8hi'], 'S1_idle': w['s1_idle'], 'S1_m8lo': w['s1_m8lo'],
                's_rms_dbfs': m_rms(i, w['c0']), 'null_c': ((i, w['rank']) in NULLS) if r['c_tested'] else None,
                'replacement_reason': reason, 'replaced_c0': replaced})
        fin = [t[0] for t in r['final']]
        programmes.append({
            'index': i, 'block_id': r['block'], 'frequency_khz': r['khz'], 'start_utc': r['start'], 'label': r['label'], 'minutes': r['minutes'],
            'n_eligible': r['n_eligible'], 'n_selectable': len(r['L']), 'a_p': r['a_p'], 'n_final': len(fin), 'thin': len(fin) < 3,
            'c_tested': r['c_tested'], 'c_start': r['span']['c_start'], 'c_stop': r['span']['c_stop'], 'c_origin': r['span']['c_origin'],
            'c_last': r['span']['c_last'], 'span_groups': r['span']['span_groups'], 'span_s1': r['span']['span_s1'],
            'span_solved': {'2': SPAN_SOLVED[i][0], '3': SPAN_SOLVED[i][1]}, 'fill_m8lo': sum(w['fill_m8lo'] for w in fin),
            'm8lo_removed_fill': sum(m_fill_removed(i, w['c0']) for w in fin),
            'm8lo_removed_solved': {'2': sum(m_solved_removed(i, w['c0'])[0] for w in fin), '3': sum(m_solved_removed(i, w['c0'])[1] for w in fin)},
            'S1_m8hi': sum(w['s1_m8hi'] for w in fin), 'S1_idle': sum(w['s1_idle'] for w in fin), 'S1_m8lo': sum(w['s1_m8lo'] for w in fin),
            'pool': [{'c0': w['c0'], 'rank': w['rank'], 'flo_index': flo[(i, w['c0'])], 'used': r['pool_used'][w['c0']]} for w in r['pool']]})
    return ref, excerpts, programmes, c0_of_rank


# ----------------------------------------------------------------------------------------------------------------
# the tests
# ----------------------------------------------------------------------------------------------------------------
def run_night(tmp_path):
    blocks, progs, legacy_counter = build_blocks()
    night = S.Night(tmp_path, blocks)
    ref, excerpts, programmes, c0_of_rank = reference(blocks, progs, legacy_counter)
    work = tmp_path / 'work'
    lines = []

    def measure(p1, inputs):
        return make_measure(p1, c0_of_rank)
    rc = LSN.run_select(night.repo, night.out, work, work / 'custody.json', measure=measure, out=lines.append)
    return night, work, lines, rc, ref, excerpts, programmes, legacy_counter


def test_6_7_the_designed_night_has_the_shapes_the_values_below_rely_on():
    """The fixture, not the code under test: the shapes that make every field of 6.7 take a distinct, non-trivial value."""
    blocks, progs, _ = build_blocks()
    ref, excerpts, programmes, _ = reference(blocks, progs, 0)
    assert [r['n_eligible'] for r in ref] == [11 + 4, 9 + 2, 5] and [len(r['L']) for r in ref] == [11, 9, 5]
    assert [r['c_tested'] for r in ref] == [True, False, True], [[w[0]['fill_slots'] for w in r['final']] for r in ref]
    assert [p['n_final'] for p in programmes] == [8, 7, 3] and [p['a_p'] for p in programmes] == [8, 7, 5]
    assert [p['thin'] for p in programmes] == [False, False, False]
    assert programmes[0]['pool'][2]['used'] is False and [q['used'] for q in programmes[1]['pool']] == [False, True] and programmes[2]['pool'] == []
    # the origin differs from c_start for P0 (ten leading rows, the first a late group), P1 (an S1 group 9 counters ahead of the tiles) and
    # not for P2 (an S5 group is the first counter of the block)
    assert [(p['c_origin'] - p['c_start']) for p in programmes] == [10, 16, 0]
    assert [p['c_origin'] for p in programmes] == [ref[0]['c_lo'], ref[1]['c_lo'] - 9, ref[2]['c_lo'] - 3]
    # every field takes more than one value over the excerpts
    for field in ('gap_words', 'fill_slots', 'fill_m8lo', 'padded_groups', 'mixed_receiver', 'other_e8_f7', 'S1_m8hi', 'S1_idle', 'S1_m8lo',
                  'flo_index', 'rank', 'c0'):
        assert len({x[field] for x in excerpts}) > 2, field
    assert any(x['eligible_slots']['2'] != x['eligible_slots']['3'] for x in excerpts)
    assert any(x['solved_slots']['2'] != x['solved_slots']['3'] for x in excerpts)
    assert any(x['m8lo_removed_solved']['2'] != x['m8lo_removed_solved']['3'] for x in excerpts)
    assert any(x['padded_groups'] and x['mixed_receiver'] and x['other_e8_f7'] for x in excerpts)
    assert sum(1 for x in excerpts if x['replacement_reason']) == 3 and sum(1 for x in excerpts if x['null_c'] is True) == 4
    assert all(x['null_c'] is None for x in excerpts if x['programme'] == 1)


def test_6_7_every_field_of_every_excerpt_and_programme_equals_the_independent_reference(tmp_path):
    night, work, lines, rc, ref, excerpts, programmes, legacy_counter = run_night(tmp_path)
    text = '\n'.join(lines)
    assert rc == K.EXIT_OK, text
    doc = json.loads((work / '_internal' / 'selection.json').read_text())
    assert doc['excerpts'] == excerpts
    assert doc['programmes'] == programmes
    # the pool bookkeeping, by value: the pool windows of P0 are ranks 8, 9, 10 (flo_index 20, 21, 22), those of P1 ranks 7, 8 (23, 24); the
    # windows that replaced a dropped one are used, rank 10 of P0 and rank 7 of P1 (it fails itself) are not
    assert [[(p['rank'], p['flo_index'], p['used']) for p in q['pool']] for q in doc['programmes']] == [
        [(8, 20, True), (9, 21, True), (10, 22, False)], [(7, 23, False), (8, 24, True)], []]
    reps = sorted((x['programme'], x['rank'], x['replacement_reason'], x['replaced_c0']) for x in doc['excerpts'] if x['replacement_reason'])
    L = [r['L'] for r in ref]
    assert reps == [(0, 8, 'near_silence', L[0][2]['c0']), (0, 9, 'rail', L[0][5]['c0']), (1, 8, 'rail', L[1][0]['c0'])]
    # the session part: totals, K, unused with the reason, refused with detail, frequencies, mixed_receiver_all, the N3 sample, the hashes
    assert doc['version'] == 1 and doc['total'] == 8 + 7 + 3 == 18 and doc['supplementary'] is True and doc['K'] == 3 + 2
    assert doc['unused'] == [
        {'block_id': 'b1', 'frequency_khz': 3205, 'start_utc': '2026-12-06T21:00:00Z', 'label': TCX, 'minutes': 90.0, 'reason': 'frequency_invalid'},
        {'block_id': 'b2', 'frequency_khz': 3205, 'start_utc': '2026-12-07T21:00:00Z', 'label': MIX, 'minutes': 15.0, 'reason': 'frequency_invalid'}]
    assert doc['refused'] == [
        {'block_id': 'b1', 'frequency_khz': 3205, 'reasons': ['valid_false'],
         'detail': {'report_reasons': ['c1_spread:jl1edu-3205-20261206T180000Z'], 'stage': 'done'}},
        {'block_id': 'b2', 'frequency_khz': 3205, 'reasons': ['legacy_choice'],
         'detail': {'legacy_choice_rows': 1, 'legacy_choice_counters': [legacy_counter]}}]
    assert doc['frequencies'] == {
        '3205': {'blocks_measured': 0, 'blocks_total': 2, 'measured': [],
                 'not_measured': [{'block_id': 'b1', 'reasons': ['valid_false']}, {'block_id': 'b2', 'reasons': ['legacy_choice']}]},
        '6140': {'blocks_measured': 2, 'blocks_total': 2, 'measured': ['b1', 'b2'], 'not_measured': []}}
    blocks, progs, _ = build_blocks()
    mr = []
    for b, k in (('b1', 6140), ('b2', 6140)):
        complete = [g for g in blocks[b][k]['gs'] if g['status'] in ('S1', 'S2')]
        mr.append({'block_id': b, 'frequency_khz': k, 'mixed_receiver': sum(1 for g in complete if g['mixed_rx']), 'complete_in': len(complete)})
    assert doc['mixed_receiver_all'] == mr and mr[0]['mixed_receiver'] > 0
    assert doc['n3_solved_sample'] == {'solved': sum(sum(x['solved_slots'].values()) for x in excerpts),
                                       'eligible': sum(sum(x['eligible_slots'].values()) for x in excerpts)}
    assert doc['pins_digest'] is None and doc['render_log'] == RENDER_LOG
    assert doc['spec_sha256'] == contract.sha256_bytes(S.SPEC.read_bytes())
    assert set(doc) == {'version', 'total', 'supplementary', 'K', 'excerpts', 'programmes', 'unused', 'refused', 'frequencies',
                        'mixed_receiver_all', 'n3_solved_sample', 'replay_sha256', 'spec_sha256', 'pins_digest', 'render_log'}
    assert set(doc['replay_sha256']) == {'b1', 'b2'}
    for bid, files in doc['replay_sha256'].items():
        assert set(files) == {'report.json', 'groups_6140.csv', 'keys_6140.npz', 'units_6140.npz', 'units_6140.json', 'labels_6140.json'}
        for name, sha in files.items():
            assert contract.sha256_file(night.out / bid / name) == sha


def test_6_7_the_document_function_gives_the_same_values_as_the_file(tmp_path):
    """selection_document (what is hashed and written) equals the JSON read back: no value changes on the way to the file."""
    night, work, lines, rc, ref, excerpts, programmes, _ = run_night(tmp_path)
    blocks, progs, lc = build_blocks()
    _, _, _, c0_of_rank = reference(blocks, progs, lc)
    inputs = night.read()
    p1 = LS.run_pass1(inputs)
    meas = make_measure(p1, c0_of_rank)
    final = LS.finish_selection(p1, meas)
    doc = LS.selection_document(p1, final, inputs, contract.sha256_bytes(S.SPEC.read_bytes()), None, meas)
    assert doc['excerpts'] == excerpts and doc['programmes'] == programmes
    assert LS.selection_bytes(doc) == (work / '_internal' / 'selection.json').read_bytes()


def test_6_7_digital_silence_is_null_in_the_file_and_the_file_is_strict_json(tmp_path):
    """The S rms of a digital-silence clip is -inf (or None): 6.7 writes it as null; JSON has no -Infinity. (Such an excerpt is dropped by
    6.6, so this goes through selection_document on a hand-made final selection.)"""
    night, work, lines, rc, ref, excerpts, programmes, _ = run_night(tmp_path)
    blocks, progs, lc = build_blocks()
    _, _, _, c0_of_rank = reference(blocks, progs, lc)
    inputs = night.read()
    p1 = LS.run_pass1(inputs)
    meas = make_measure(p1, c0_of_rank)
    final = LS.finish_selection(p1, meas)
    e = final.excerpts
    e[0] = replace(e[0], measure=replace(e[0].measure, s_rms_dbfs=float('-inf')))
    e[1] = replace(e[1], measure=replace(e[1].measure, s_rms_dbfs=None))
    e[2] = replace(e[2], measure=replace(e[2].measure, s_rms_dbfs=np.float32(-33.25)))
    doc = LS.selection_document(p1, final, inputs, 'a' * 64, None, meas)
    assert doc['excerpts'][0]['s_rms_dbfs'] is None and doc['excerpts'][1]['s_rms_dbfs'] is None
    assert doc['excerpts'][2]['s_rms_dbfs'] == -33.25 and type(doc['excerpts'][2]['s_rms_dbfs']) is float
    raw = LS.selection_bytes(doc)
    assert b'Infinity' not in raw and b'NaN' not in raw

    def refuse(_):
        raise AssertionError('non-finite constant in selection.json')
    json.loads(raw.decode('ascii'), parse_constant=refuse)


def test_6_7_a_programme_with_exactly_three_excerpts_is_not_thin_and_one_with_two_is(tmp_path):
    """6.9 step 4 recomputes thin after the replacements: fewer than MIN_PER = 3 final excerpts. P2 of the designed night ends with 3 (not
    thin: the boundary); with one more drop it ends with 2 (thin)."""
    night, work, lines, rc, ref, excerpts, programmes, _ = run_night(tmp_path)
    assert [p['n_final'] for p in programmes] == [8, 7, 3] and [p['thin'] for p in programmes] == [False, False, False]
    blocks, progs, lc = build_blocks()
    _, _, _, c0_of_rank = reference(blocks, progs, lc)
    inputs = night.read()
    p1 = LS.run_pass1(inputs)
    meas = make_measure(p1, c0_of_rank)
    c0 = c0_of_rank[(2, 4)]                           # rank 4 of P2 is chosen and not yet dropped: drop it as well
    meas.windows[(2, c0)] = replace(meas.windows[(2, c0)], rail_s=True)
    final = LS.finish_selection(p1, meas)
    assert [final.per_programme[i]['n_final'] for i in range(3)] == [8, 7, 2]
    assert [final.per_programme[i]['thin'] for i in range(3)] == [False, False, True]
    doc = LS.selection_document(p1, final, inputs, 'a' * 64, None, meas)
    assert [p['thin'] for p in doc['programmes']] == [False, False, True] and [p['n_final'] for p in doc['programmes']] == [8, 7, 2]


# ----------------------------------------------------------------------------------------------------------------
# the unused list by value (6.5 step 7, 6.7), no shortfall line at exactly N_EX, the pins digest
# ----------------------------------------------------------------------------------------------------------------
def hour(i):
    return '2026-12-06T%02d:00:00Z' % (18 + i) if i < 6 else '2026-12-07T%02d:00:00Z' % (i - 6)


def unused_night(tmp_path):
    """The night of the unused list. b1 6140, in file order: A (HQ, 55 min), H (MIX, 99 min, NO selectable window: its counters are S6 rows),
    B (TCX, 60), C (MIX, 50), D (TCX, 45), E (TCX, 40), F (HQ, 35), G (TCX, 30); five tiles each; b1 3205: a programme of a frequency-block with
    valid false (frequency_invalid); b2 6140: I (MIX, 10 min, five tiles). The order of step 1 is by minutes: B, A, C, D, E, F, G, I; the
    reservation takes the first of each family (B, A, C), P_MAX = 6 takes D, E, F, and G and I are beyond_P_MAX. Three excerpts each (18) and
    one more for the first two of the order of step 1: total 20 = N_EX exactly. programmes[0] of the input is A (HQ, 55 min), so that no
    unused entry has the label or the minutes of the first programme of the input."""
    def freq(plan, **kw):
        gs, pr = [], []
        for i, label, minutes, n_tiles in plan:
            c_lo, _ = S.counter_span(hour(i), 1)
            gs += S.programme_groups(c_lo, 1, S.tiles_n(n_tiles, n_s2=1, a1=2))
            pr.append(S.programme_entry(hour(i), 1, minutes, label))
        return dict(gs=gs, programmes=pr, **kw)
    blocks = {
        'b1': {3205: freq([(0, TCX, 20.0, 5)], valid=False, reasons=['c1_spread:jl1edu-3205-20261206T180000Z']),
               6140: freq([(0, HQ, 55.0, 5), (1, MIX, 99.0, 0), (2, TCX, 60.0, 5), (3, MIX, 50.0, 5), (4, TCX, 45.0, 5), (5, TCX, 40.0, 5),
                           (6, HQ, 35.0, 5), (7, TCX, 30.0, 5)])},
        'b2': {6140: freq([(0, MIX, 10.0, 5)])},
    }
    return S.Night(tmp_path, blocks)


def measure_all_good(p1, inputs):
    return LS.Measurements({(up.index, w.c0): LS.WindowMeasure(s_rms_dbfs=-30.0) for up in p1.used for w in up.chosen + up.pool}, {},
                           ['2026-12-06T22:00:00Z'])


def test_6_7_unused_programmes_are_listed_by_value_with_their_own_label_and_minutes_and_no_shortfall_at_exactly_n_ex(tmp_path):
    """doc['unused'] compared whole: a programme with no selectable window (no_selectable_window), two beyond P_MAX (beyond_P_MAX, one of them in
    another block), then the programme of the refused frequency-block (frequency_invalid), in the input order, each with its own block, frequency,
    start, label and minutes (not those of the first programme of the input, not those of the reserved ones). The total is exactly N_EX = 20: the
    allocation prints no shortfall line, the session is not supplementary."""
    night = unused_night(tmp_path)
    work = tmp_path / 'work'
    lines = []
    rc = LSN.run_select(night.repo, night.out, work, work / 'custody.json', measure=measure_all_good, out=lines.append)
    text = '\n'.join(lines)
    assert rc == K.EXIT_OK, text
    doc = json.loads((work / '_internal' / 'selection.json').read_text())
    assert doc['unused'] == [
        {'block_id': 'b1', 'frequency_khz': 6140, 'start_utc': hour(1), 'label': MIX, 'minutes': 99.0, 'reason': 'no_selectable_window'},
        {'block_id': 'b1', 'frequency_khz': 6140, 'start_utc': hour(7), 'label': TCX, 'minutes': 30.0, 'reason': 'beyond_P_MAX'},
        {'block_id': 'b2', 'frequency_khz': 6140, 'start_utc': hour(0), 'label': MIX, 'minutes': 10.0, 'reason': 'beyond_P_MAX'},
        {'block_id': 'b1', 'frequency_khz': 3205, 'start_utc': hour(0), 'label': TCX, 'minutes': 20.0, 'reason': 'frequency_invalid'}]
    # the allocation behind it, by hand: K = 8 + 1 + 1, the order of step 1 and a_p (3 each, then one more for the first two), total 20
    assert doc['K'] == 10 and doc['total'] == 20 and doc['supplementary'] is False
    assert [(p['start_utc'], p['label'], p['minutes'], p['a_p'], p['n_selectable'], p['n_final']) for p in doc['programmes']] == [
        (hour(2), TCX, 60.0, 4, 5, 4), (hour(0), HQ, 55.0, 4, 5, 4), (hour(3), MIX, 50.0, 3, 5, 3), (hour(4), TCX, 45.0, 3, 5, 3),
        (hour(5), TCX, 40.0, 3, 5, 3), (hour(6), HQ, 35.0, 3, 5, 3)]
    # the printed report: the allocation line, the unused lines in the same order, and no shortfall line at exactly N_EX
    assert 'allocation: 6 programmes of K = 10 music programmes, total 20 excerpts (N_EX = 20, N_BUILD_MIN = 10)' in lines
    assert [l for l in lines if l.startswith('  unused')] == [
        '  unused  b1 6140 kHz %s  no_selectable_window' % hour(1), '  unused  b1 6140 kHz %s  beyond_P_MAX' % hour(7),
        '  unused  b2 6140 kHz %s  beyond_P_MAX' % hour(0), '  unused  b1 3205 kHz %s  frequency_invalid' % hour(0)]
    assert not any('shortfall' in l or 'SUPPLEMENTARY' in l for l in lines), text
    assert 'final selection: 20 excerpts, 6 programmes' in lines


def test_6_5_the_shortfall_line_appears_at_nineteen_and_not_at_twenty():
    """The boundary of the printed shortfall: the allocation total 19 (one short of N_EX) prints it with the supplementary text, 20 does not."""
    def lines_for(counts):
        progs = [S.synth_programme('b1', 6140, hour(i), TCX, 60.0 - i, S.tiles_n(n, n_s2=1, a1=2)) for i, n in enumerate(counts)]
        p1 = LS.build_pass1(progs)
        return p1.total, LS.allocation_lines(p1)
    total, lines = lines_for([4, 3, 3, 3, 3, 3])                 # 3 each = 18, one more for the first programme (4 windows) = 19
    assert total == 19 and '  shortfall: 19 < N_EX = 20, nothing is relaxed; SUPPLEMENTARY, CONDITION2_LISTEN reads NOT_MEASURED' in lines
    total, lines = lines_for([4, 4, 3, 3, 3, 3])                 # one more for the second programme as well = 20
    assert total == 20 and not any('shortfall' in l for l in lines)
    total, lines = lines_for([8, 8, 8, 8, 8, 8])                 # 3 each = 18, then +1 +1 to the first two: stops at N_EX, never above it
    assert total == 20 and not any('shortfall' in l for l in lines)


def test_6_7_a_pins_digest_given_to_the_command_is_written_to_selection_json(tmp_path):
    """The digest of the pins (B14, a later unit) is passed through to selection.json unchanged; None when there is none."""
    night = unused_night(tmp_path)
    digest = '0123456789abcdef' * 4
    work = tmp_path / 'work'
    rc = LSN.run_select(night.repo, night.out, work, work / 'custody.json', measure=measure_all_good, out=lambda l: None, pins_digest=digest)
    assert rc == K.EXIT_OK
    assert json.loads((work / '_internal' / 'selection.json').read_text())['pins_digest'] == digest
    work2 = tmp_path / 'work2'
    assert LSN.run_select(night.repo, night.out, work2, work2 / 'custody.json', measure=measure_all_good, out=lambda l: None) == K.EXIT_OK
    assert json.loads((work2 / '_internal' / 'selection.json').read_text())['pins_digest'] is None
