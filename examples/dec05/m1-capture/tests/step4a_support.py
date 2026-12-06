"""Shared builders of the step-4a tests (ANALYSIS-SPEC 4.2 to 4.8: taxonomy, word accounting, the three numbers, coverage rows,
programme parity). Not a test module.

Everything here constructs inputs or computes an expected value by a plain loop written from the spec text; nothing is taken from
the taxonomy, words or coverage modules under test (they appear only where a test calls them)."""
import random
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
M1 = HERE.parent
REPO = HERE.parents[3]
for _p in (str(M1), str(HERE), str(REPO / 'scripts')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import helpers as H  # noqa: E402
from group_key_audit import MODE_POSITIONS  # noqa: E402  (a geometry constant: where the 20 mode bytes of a unit lie)

# the constants of 0.2, written out here again so a test does not read them from the module under test
T_REF_MS, C_REF, GROUP_MS, W_MS = 1795934381232, 44000000, 1200, 300000
D_NS = 4000 * 1000000
COVER_NS = 800000000
JL, EDO = 'jl1edu', 'edo'
SITE_STEM = {JL: 'jl1edu-6140-20261204T220059Z', EDO: 'edo-6140-20261204T220757Z'}
CLASS = ('ACELP', 'HQ', 'TCX20', 'other')


def naive_class(b):
    """The word class of a mode byte (4.3): ACELP 0x50-0x9F, HQ 0xF8-0xFB, TCX20 0xFC-0xFF, else other."""
    if 0x50 <= b <= 0x9F:
        return 0
    if 0xF8 <= b <= 0xFB:
        return 1
    if 0xFC <= b <= 0xFF:
        return 2
    return 3


def unit_with_modes(modes, seed=0):
    """A 716-byte unit whose 20 clear mode bytes (word j at MODE_POSITIONS[j]) are `modes`."""
    assert len(modes) == 20
    b = bytearray(H.du_bytes(seed))
    for j, m in enumerate(modes):
        b[MODE_POSITIONS[j]] = m
    return bytes(b)


def naive_matrix(units):
    """[role][class] counts of the words of the given units (word j: role j mod 4, class of the byte at MODE_POSITIONS[j])."""
    m = [[0] * 4 for _ in range(4)]
    for u in units:
        for j in range(20):
            m[j % 4][naive_class(u[MODE_POSITIONS[j]])] += 1
    return m


def naive_e8f7(units):
    return sum(1 for u in units for j in range(20) if 0xE8 <= u[MODE_POSITIONS[j]] <= 0xF7)


def counter_time_ns(c):
    return (T_REF_MS + GROUP_MS * (c - C_REF)) * 1000000


def window_of(c):
    return (T_REF_MS + GROUP_MS * (c - C_REF)) // W_MS


def window_counters_naive(w):
    """Counters whose window is w, by brute force over a generous range."""
    lo = C_REF + (w * W_MS - T_REF_MS) // GROUP_MS - 2
    return [c for c in range(lo, lo + 260) if window_of(c) == w]


def naive_covered(c, cells):
    """covered(c) in integer ns: a cell span [a, b] with a <= T + kd - 0.8 s and T + 0.8 s + kd <= b (4.2)."""
    t = counter_time_ns(c)
    return any(a <= t + kd - COVER_NS and t + COVER_NS + kd <= b for spans, kd in cells for a, b in spans)


# ------------------------------------------------------------------------------------------------ a random block

MODE_CHOICES = [0x00, 0x4F, 0x50, 0x70, 0x9F, 0xA0, 0xE7, 0xE8, 0xF0, 0xF7, 0xF8, 0xFB, 0xFC, 0xFF]


def random_modes(rng, bias):
    """20 mode bytes: mostly from `bias` (a class-biased pool), sometimes any boundary value."""
    return [rng.choice(bias) if rng.random() < 0.8 else rng.choice(MODE_CHOICES) for _ in range(20)]


POOLS = [[0x50, 0x6A, 0x9F], [0xF8, 0xFB, 0x50], [0xFC, 0xFF, 0x50], [0xE8, 0xF7, 0x50, 0xFC]]


def random_block(seed, n_windows=2, p=None):
    """A random two-site block over n_windows consecutive 300 s windows starting at window index w0 = 5988072 (22:00 UTC
    of the Dec-4 night). Returns a dict with: windows list (start_ms, edge flags are decided by the caller), events {counter: {phase: [(t, site,
    bytes)]}} (the truth the naive reference works from), the sources (helpers.Src) for merge.merge_frequency, the expected
    per-counter facts (naive_status etc.) and the random cells."""
    rng = random.Random(seed)
    p = p or {'none': 0.10, 'partial': 0.15, 'in': 0.50, 'late': 0.10, 'conflict_in': 0.05, 'conflict_late': 0.05, 'miss_p2': 0.05}
    w0 = 5988072
    counters = []
    for w in range(w0, w0 + n_windows):
        counters += window_counters_naive(w)
    events = {}
    kd = {JL: 3690939000, EDO: 3718186000}
    for c in counters:
        kind = rng.choices(list(p), weights=list(p.values()))[0]
        pool = rng.choice(POOLS)
        base = {ph: unit_with_modes(random_modes(rng, pool), seed * 100003 + c * 7 + ph) for ph in range(3)}
        ev = {0: [], 1: [], 2: []}

        def add(ph, site, dt_ms, data=None):
            t = counter_time_ns(c) + (400 * ph + dt_ms) * 1000000 + kd[site] + rng.randrange(0, 3000000)
            ev[ph].append((t, site, base[ph] if data is None else data))

        site_a = rng.choice([JL, EDO])
        site_b = EDO if site_a == JL else JL
        if kind == 'none':
            pass
        elif kind == 'partial':
            for ph in rng.sample([0, 1, 2], rng.choice([1, 2])):
                add(ph, rng.choice([JL, EDO]), 0)
        elif kind in ('in', 'conflict_in', 'conflict_late'):
            for ph in range(3):
                if rng.random() < 0.5:
                    add(ph, site_a, 0)
                    if rng.random() < 0.4:
                        add(ph, site_b, 28)
                else:                                       # phases from different receivers (mixed-receiver)
                    add(ph, rng.choice([JL, EDO]), 0)
            if kind in ('conflict_in', 'conflict_late'):
                ph = rng.randrange(3)
                ev[ph] = ev[ph][:1]                         # one source holds it; the other source brings the conflicting copy
                other = bytearray(base[ph])
                other[5 if kind == 'conflict_in' else 7] ^= 0x01
                add(ph, EDO if ev[ph][0][1] == JL else JL, 5 if kind == 'conflict_in' else 5000, bytes(other))
        elif kind == 'late':                                # phase 0 or 1 only after t_ref + D
            for ph in range(3):
                add(ph, site_a, 0)
            ph = rng.choice([0, 1])
            ev[ph] = [(t + 6000000000 + 400000000 * ph, s, b) for t, s, b in ev[ph]]
        elif kind == 'miss_p2':
            for ph in (0, 1):
                add(ph, site_a, 0)
        events[c] = ev
    sources = []
    for site in (JL, EDO):
        units = [(c, ph, t, data) for c in counters for ph in range(3) for t, s, data in events[c][ph] if s == site]
        rng.shuffle(units)
        sources.append(H.Src(SITE_STEM[site], site, units))
    cells = []
    for site in (JL, EDO):
        lo = counter_time_ns(counters[0]) + rng.randrange(-20, 400) * 1000000000
        hi = counter_time_ns(counters[-1]) - rng.randrange(0, 200) * 1000000000
        a, b = lo, hi
        if rng.random() < 0.5:                              # a gap in the middle: two segments
            mid = (a + b) // 2
            cells.append(([(a, mid), (mid + 30 * 10 ** 9, b)], kd[site]))
        else:
            cells.append(([(a, b)], kd[site]))
    return dict(counters=counters, events=events, sources=sources, cells=cells, w0=w0, n_windows=n_windows, kd=kd)


def naive_merge(ev):
    """The merge of one counter from its raw events, written from 3.3: returns dict(t_ref, cutoff, admitted {p: bytes},
    held {p: bytes}, complete_in, complete_any, status_base, in_time bits, mixed_rx, site_alone {site: bool})."""
    def merged(events):
        data = {d for _t, _s, d in events}
        if not data:
            return ('absent', None)
        if len(data) > 1:
            return ('conflict', None)
        return ('unit', next(iter(data)))

    p2 = [t for t, _s, _d in ev[2]]
    t_ref = min(p2) if p2 else None
    cutoff = None if t_ref is None else t_ref + D_NS
    adm = {ph: merged([e for e in ev[ph] if cutoff is not None and e[0] <= cutoff]) for ph in range(3)}
    anyp = {ph: merged(ev[ph]) for ph in range(3)}
    complete_in = all(adm[ph][0] == 'unit' for ph in range(3))
    complete_any = all(anyp[ph][0] == 'unit' for ph in range(3))
    held_bits = sum(1 << ph for ph in range(3) if anyp[ph][0] == 'unit')
    site_alone = {}
    for site in (JL, EDO):
        own = {ph: [e for e in ev[ph] if e[1] == site] for ph in range(3)}
        if not own[2]:
            site_alone[site] = False
            continue
        co = min(t for t, _s, _d in own[2]) + D_NS
        site_alone[site] = all(merged([e for e in own[ph] if e[0] <= co])[0] == 'unit' for ph in range(3))
    return dict(t_ref=t_ref, cutoff=cutoff, adm={ph: adm[ph][1] for ph in range(3)},
                anyu={ph: anyp[ph][1] for ph in range(3)}, complete_in=complete_in, complete_any=complete_any,
                held_bits=held_bits, mixed_rx=bool(complete_in and not any(site_alone.values())), site_alone=site_alone)


def random_facts(rng, counter):
    """A random but rule-consistent key record of a complete_in group: dict(counter, accepted, choice, alt_choice, rescue,
    margin5, margin8, prov) with margins on the interesting values around 5.0 (float32)."""
    prov = 'idle' if rng.random() < 0.08 else 'text'
    choice = -1 if rng.random() < 0.15 else 0
    m5 = float(np.float32(rng.choice([5.0, 4.999999, 5.000001, 0.0, 2.5, 7.25, 52.6175, 4.9999999, rng.uniform(0, 60)])))
    m8 = float(np.float32(rng.choice([5.0, 4.999999, 5.000001, 1.0, 30.0, rng.uniform(0, 40)])))
    alt = -1
    if choice == -1 and prov != 'idle' and rng.random() < 0.6:
        alt = rng.randrange(1, 6)
    if prov == 'idle':
        m5 = m8 = None
    thr_ok = prov == 'idle' or (m5 is not None and float(np.float32(m5)) >= 5.0)
    accepted = bool(choice == 0 and thr_ok)
    rescue = int(choice == -1 and alt >= 1 and prov != 'idle' and m5 >= 5.0)
    return dict(counter=counter, accepted=accepted, choice=choice, alt_choice=alt, rescue=rescue, margin5=m5, margin8=m8, prov=prov)


# ------------------------------------------------------------------------------------------------ the toy of 4.7

def _m(rows):
    """(4, 4) [role][class] from four 4-lists."""
    return np.array(rows, dtype=np.int64)


def toy_classes():
    """The ten groups of the toy of 4.7 as taxonomy.GroupClass objects (a mini-window of 10 counters). The word counts
    are those of the text: g0 50 ACELP + 10 HQ (role-0 12 + 3, role-1 12 + 3, roles 2 and 3 together 26 + 4); g1 60 ACELP; g2 30 ACELP +
    30 TCX20 (role-0 8 + 7, role-1 9 + 6, roles 2 and 3 together 13 + 17); g3 60 ACELP; g4 60 ACELP (S2, the top-candidate audit
    failed, no rescue); g5 60 ACELP (S3); g6 40 ACELP in two held units (S5); g7 20 ACELP in one held unit (S5); g8 S6; g9 S7. The
    spec's role-2/role-3 split is not given; any split with the stated sums works and the tests use these. site_complete is the
    toy's own assignment (the spec gives none): g0 and g1 complete at jl1edu alone, g2 at edo alone, g3 at both, g4 at neither
    (a mixed-receiver group)."""
    from m1lib import taxonomy as tx
    z = np.zeros((4, 4), np.int64)

    def g(c, status, matrix, stratum=None, s2_kind=None, held=3, in_time=3, site=(False, False), mixed=0, late=None, covered=True):
        return tx.GroupClass(counter=c, window=0, status=status, stratum=stratum, s2_kind=s2_kind, rescue=0, mixed_rx=mixed,
                             covered=covered, held_units=held, in_time_units=in_time,
                             site_complete={'jl1edu': site[0], 'edo': site[1]}, late_accepted=late, matrix=matrix, e8f7=0)

    return [
        g(0, 'S1', _m([[12, 3, 0, 0], [12, 3, 0, 0], [13, 2, 0, 0], [13, 2, 0, 0]]), stratum='m8lo', site=(True, False)),
        g(1, 'S1', _m([[15, 0, 0, 0], [15, 0, 0, 0], [15, 0, 0, 0], [15, 0, 0, 0]]), stratum='m8hi', site=(True, False)),
        g(2, 'S1', _m([[8, 0, 7, 0], [9, 0, 6, 0], [6, 0, 9, 0], [7, 0, 8, 0]]), stratum='m8hi', site=(False, True)),
        g(3, 'S1', _m([[15, 0, 0, 0], [15, 0, 0, 0], [15, 0, 0, 0], [15, 0, 0, 0]]), stratum='m8hi', site=(True, True)),
        g(4, 'S2', _m([[15, 0, 0, 0]] * 4), s2_kind='audit_fail', mixed=1),
        g(5, 'S3', _m([[15, 0, 0, 0]] * 4), late=True, in_time=2),
        g(6, 'S5', _m([[10, 0, 0, 0]] * 4), held=2, in_time=2),
        g(7, 'S5', _m([[5, 0, 0, 0]] * 4), held=1, in_time=1),
        g(8, 'S6', z.copy(), held=0, in_time=0),
        g(9, 'S7', z.copy(), held=0, in_time=0, covered=False),
    ]


def sources_from_events(events):
    """Two helpers.Src (jl1edu, edo) from {counter: {phase: [(t_ns, site, bytes)]}}."""
    out = []
    for site in (JL, EDO):
        units = [(c, ph, t, d) for c, ev in sorted(events.items()) for ph in range(3) for t, s, d in ev.get(ph, []) if s == site]
        out.append(H.Src(SITE_STEM[site], site, units))
    return out


def one_window(w=5988072):
    """The single normal window w of a block [w start, w end) as clock.Window list."""
    from m1lib import clock as clk
    return clk.block_windows(w * W_MS, (w + 1) * W_MS)


def in_time_events(c, site=JL, seed=0, modes_pool=(0x50, 0x6A), kd=3690939000):
    """Events of a group complete in time at one site: {phase: [(t, site, bytes)]}."""
    rng = random.Random(seed * 31 + c)
    ev = {}
    for ph in range(3):
        ev[ph] = [(counter_time_ns(c) + 400 * ph * 1000000 + kd, site,
                   unit_with_modes([rng.choice(modes_pool) for _ in range(20)], seed=c * 3 + ph))]
    return ev


def naive_tallies(statuses, matrices, e8, strata, kinds, rescues):
    """A plain per-class loop over groups: the expected WordTally vectors of the given groups (all lists aligned)."""
    names = ('Wrx', 'Wkeyed', 'R0', 'R1', 'R1_8', 'R23', 'R23_8', 'Waf', 'Wmf', 'Wresc', 'Wlate', 'Wpart')
    out = {n: [0] * 4 for n in names}
    other = 0
    for st, m, e, sr, kd, rs in zip(statuses, matrices, e8, strata, kinds, rescues):
        for k in range(4):
            col = [m[r][k] for r in range(4)]
            if st in ('S1', 'S2'):
                out['Wrx'][k] += sum(col)
            if st == 'S1':
                out['Wkeyed'][k] += sum(col)
                out['R0'][k] += col[0]
                out['R1'][k] += col[1]
                out['R23'][k] += col[2] + col[3]
                if sr in ('m8hi', 'idle'):
                    out['R1_8'][k] += col[1]
                    out['R23_8'][k] += col[2] + col[3]
            if st == 'S2':
                if kd == 'audit_fail':
                    out['Waf'][k] += sum(col)
                    if rs:
                        out['Wresc'][k] += sum(col)
                else:
                    out['Wmf'][k] += sum(col)
            if st in ('S3', 'S4'):
                out['Wlate'][k] += sum(col)
            if st == 'S5':
                out['Wpart'][k] += sum(col)
        if st in ('S1', 'S2'):
            other += e
    return out, other
