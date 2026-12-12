# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate the L1 salvage vectors of upstream/vectors/l1/ and upstream/vectors/recorded/.

Each hand-written case (S01 to S33) is built here from the rules of upstream/spec/L1-FORMAT.md and carries an
intent: the units, packet rows, conflicts and counters the rules predict. The generated sets (x3, x4, fuzz,
pool) are built from record kinds and seeds and have no intent; the oracle's output is their expectation.

Synthetic modes (they run no tool outside this folder):
  python3 gen_vectors.py check                build the cases and their intents, and compare each stored l1/ case file
                                              with the case and its intent; rebuild the set inputs and compare every
                                              key of the stored set files except each run's "expected"; check every
                                              digest of l1/INDEX.json; a missing or extra case or set file counts as a
                                              difference
  python3 gen_vectors.py inputs SET OUTDIR    write the input files of set x3, x4, fuzz or pool, one folder per
                                              run, and OUTDIR/runs.json (OUTDIR must not exist)

Differential modes (they run the salvage oracle, scripts/salvage_msc_packets.py, through blackbox.sh and convert its
output with oracle_convert.py; WORKDIR must not exist):
  python3 gen_vectors.py oracle WORKDIR       run the oracle on every case and compare with the intents
  python3 gen_vectors.py write WORKDIR        as oracle; if all agree, also run the sets and the bundled dumps, and
                                              write l1/*.json, l1/sets/*.json, recorded/*.json and the indexes

Run from the repository root or from this folder. Standard library; the differential modes also need NumPy."""

import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import kcbsvec as K  # noqa: E402

ORACLE = 'scripts/salvage_msc_packets.py'
C = 1000
LICENSE = 'SPDX-License-Identifier: GPL-2.0-or-later'
BATCH = 250
FUZZ_SEEDS = range(1000, 1300)
POOL_SEEDS = range(2000, 2300)
SETS = ('x3', 'x4', 'fuzz', 'pool')


class Unit:
    """A unit value the generator knows: phase, counter and the bytes."""

    def __init__(self, phase, counter, variant='v0', unit_crc_ok=True, du=None):
        self.phase, self.counter = phase, counter
        self.du = du if du is not None else K.make_unit(phase, counter, variant, unit_crc_ok)


def U(phase, counter, variant='v0', unit_crc_ok=True):
    return Unit(phase, counter, variant, unit_crc_ok)


def with_bodies(unit, other, positions):
    """A copy of unit whose packet bodies at the given positions come from other (no CRC update)."""
    a, b = K.packets_of(unit.du), K.packets_of(other.du)
    bodies = [b[k] if k in positions else a[k] for k in range(4)]
    return Unit(unit.phase, unit.counter, du=b''.join(bodies))


def R(unit, ok='1111', headers=None):
    return K.make_record(unit.du, ok, headers)


def mask(ok):
    return sum(1 << k for k in range(4) if ok[k] == '1')


def row(unit, ok, coord=None):
    """An expected packet row: the good packets of unit (ok is a mask string), at coord or the unit's own."""
    c, p = coord if coord else (unit.counter, unit.phase)
    bodies = K.packets_of(unit.du)
    return (c & 0xFFFFFFFF, p, mask(ok), [bodies[k] if ok[k] == '1' else None for k in range(4)])


def full(unit, coord=None):
    return row(unit, '1111', coord)


def intent(units=(), rows=(), conflicts=(), records_read=0, assigned=0, baseline=0, complete=0, extra=0,
           missing=(), reassembly=0, bad_unit_crc=0, unexpected_header=0, files=1, tails=()):
    """The expected neutral result. units: Unit objects (coordinate from the unit, or (coord, Unit))."""
    ulist = []
    for u in units:
        coord, unit = (u if isinstance(u, tuple) else ((u.counter, u.phase), u))
        ulist.append((coord[0] & 0xFFFFFFFF, coord[1], unit.du))
    ulist.sort(key=lambda t: (t[0], t[1]))
    rlist = sorted(rows, key=lambda t: (t[0], t[1]))
    return {
        'units': ulist, 'rows': rlist,
        'report': {
            'files': files, 'records_read': records_read, 'records_assigned': assigned,
            'units': len(ulist), 'packet_rows': len(rlist), 'complete_groups': complete,
            'baseline_groups': baseline, 'extra_groups': extra, 'missing_baseline': list(missing),
            'conflicts': [list(x) for x in conflicts], 'reassembly_failures': reassembly,
            'rejected': {'bad_unit_crc': bad_unit_crc, 'unexpected_header': unexpected_header},
            'truncated_tails': list(tails),
        },
    }


def cases():
    out = []

    def add(cid, spec, description, sources, expect, allow_tail=False, error=None):
        out.append({'id': cid, 'spec': spec, 'description': description, 'sources': sources,
                    'allow_truncated_tail': allow_tail, 'intent': expect, 'error': error})

    g0, g1, g2 = U(0, C), U(1, C), U(2, C)
    add('S01-rule-b-intact-group', ['L1-FORMAT 5.4', 'L1-FORMAT 7'],
        'Three intact consecutive records with phases 0, 1, 2: one baseline group, three units.',
        [[R(g0), R(g1), R(g2)]],
        intent([g0, g1, g2], [full(g0), full(g1), full(g2)], records_read=3, assigned=3, baseline=1, complete=1))

    add('S02-empty-source', ['L1-FORMAT 3'], 'An empty dump file is valid and gives nothing.', [[]],
        intent())

    a0, b0 = U(0, C), U(0, C + 5)
    add('S03-rule-a-standalone', ['L1-FORMAT 5.3'],
        'Rule A: a phase-0 record with packets 0 and 3 good is assigned alone; an intact one gives a unit.',
        [[R(a0, '1001'), R(b0)]],
        intent([b0], [row(a0, '1001'), full(b0)], records_read=2, assigned=2))

    add('S04-phase0-needs-packets-0-and-3', ['L1-FORMAT 5.3', 'L1-FORMAT 5.6'],
        'A phase-0 record with packet 0 or packet 3 bad is not assigned.',
        [[R(U(0, C), '1000'), R(U(0, C + 1), '0001'), R(U(0, C + 2), '0111')]],
        intent(records_read=3))

    add('S05-all-good-bad-unit-crc', ['L1-FORMAT 5.2'],
        'A record whose four packets are good but whose unit CRC fails is unusable and counted as rejected.',
        [[R(U(0, C, unit_crc_ok=False))]],
        intent(records_read=1, bad_unit_crc=1))

    h1 = U(0, C + 1)
    add('S06-header-anomaly', ['L1-FORMAT 5.1', 'L1-FORMAT 5.2'],
        'A good packet with an unexpected header makes the record unusable; a bad packet with a wrong header does '
        'not matter.',
        [[R(U(0, C), '1111', {1: 0x55}), R(h1, '1101', {2: 0x55})]],
        intent([], [row(h1, '1101')], records_read=2, assigned=1, unexpected_header=1))

    c0, c1, c2, c3 = U(0, C), U(1, C), U(2, C), U(0, C + 1)
    add('S07-rule-c-run', ['L1-FORMAT 5.5'],
        'Rule C: phases 0, 1, 2, 0 with counters c and c+1 assign the two middle records, which need only packet 0.',
        [[R(c0, '1001'), R(c1, '1000'), R(c2, '1000'), R(c3, '1001')]],
        intent([], [row(c0, '1001'), row(c1, '1000'), row(c2, '1000'), row(c3, '1001')], records_read=4,
               assigned=4))

    d3 = U(0, C + 2)
    add('S08-rule-c-wrong-delta', ['L1-FORMAT 5.5'],
        'Rule C needs a counter difference of exactly +1; with +2 only the two phase-0 records are assigned.',
        [[R(c0, '1001'), R(c1, '1000'), R(c2, '1000'), R(d3, '1001')]],
        intent([], [row(c0, '1001'), row(d3, '1001')], records_read=4, assigned=2))

    W = 0xFFFFFFFF
    w0, w1, w2, w3 = U(0, W), U(1, W), U(2, W), U(0, 0)
    add('S09-rule-c-counter-wrap', ['L1-FORMAT 5.5'],
        'Rule C across the counter wrap: 0xFFFFFFFF then 0 is a difference of +1.',
        [[R(w0, '1001'), R(w1, '1000'), R(w2, '1000'), R(w3, '1001')]],
        intent([], [row(w0, '1001'), row(w1, '1000'), row(w2, '1000'), row(w3, '1001')], records_read=4,
               assigned=4))

    add('S10-odd-length-breaks-run', ['L1-FORMAT 3', 'L1-FORMAT 5.2'],
        'A record of 729 bytes is read, is unusable and breaks the 0, 1, 2 run around it.',
        [[R(g0), K.stream('odd729', 729), R(g1), R(g2)]],
        intent([g0], [full(g0)], records_read=4, assigned=1))

    add('S11-same-group-two-sources', ['L1-FORMAT 6.1'],
        'Two sources with byte-identical copies of one group: identical copies are one copy.',
        [[R(g0), R(g1), R(g2)], [R(g0), R(g1), R(g2)]],
        intent([g0, g1, g2], [full(g0), full(g1), full(g2)], records_read=6, assigned=6, baseline=1, complete=1,
               files=2))

    add('S12-complementary-packets', ['L1-FORMAT 6.1', 'L1-FORMAT 6.2'],
        'Packets 0, 2, 3 from one source and 0, 1, 3 from another complete one unit. The bad packet 1 of the first '
        'source differs from the good one and does not conflict.',
        [[R(a0, '1011')], [R(a0, '1101')]],
        intent([a0], [full(a0)], records_read=2, assigned=2, files=2))

    v0, v1, v2 = U(0, C, 'v1'), U(1, C, 'v1'), U(2, C, 'v1')
    add('S13-conflicting-groups', ['L1-FORMAT 6.3'],
        'Two sources hold different complete groups for one counter: all three coordinates are quarantined.',
        [[R(g0), R(g1), R(g2)], [R(v0), R(v1), R(v2)]],
        intent(records_read=6, assigned=6, baseline=1, missing=[C], conflicts=[(C, 0), (C, 1), (C, 2)],
               files=2))

    add('S14-conflicting-groups-swapped', ['L1-FORMAT 6.3'],
        'S13 with the sources in the other order: the same result (quarantine does not depend on order).',
        [[R(v0), R(v1), R(v2)], [R(g0), R(g1), R(g2)]],
        intent(records_read=6, assigned=6, baseline=1, missing=[C], conflicts=[(C, 0), (C, 1), (C, 2)],
               files=2))

    c1b = with_bodies(c1, U(1, C, 'other'), [2])
    add('S15-conflict-one-packet', ['L1-FORMAT 6.3'],
        'Two sources assign phase 1 of counter c by rule C and its packet 2 differs: only (c, 1) is quarantined.',
        [[R(c0, '1001'), R(c1, '1010'), R(c2, '1000'), R(c3, '1001')],
         [R(c0, '1001'), R(c1b, '1010'), R(c2, '1000'), R(c3, '1001')]],
        intent([], [row(c0, '1001'), row(c2, '1000'), row(c3, '1001')], records_read=8, assigned=8,
               conflicts=[(C, 1)], files=2))

    x = U(0, C)
    y = with_bodies(x, U(0, C, 'stale'), [1, 2])
    add('S16-reassembly-failure', ['L1-FORMAT 6.4'],
        'Packets 0, 1, 3 of one unit and packets 0, 2, 3 of a unit that differs in packets 1 and 2: no conflict, '
        'but the assembled unit fails its CRC.',
        [[R(x, '1101')], [R(y, '1011')]],
        intent(records_read=2, assigned=2, reassembly=1, files=2))

    p3 = U(3, C)
    add('S17-phase-nibble-3', ['L1-FORMAT 5.1', 'L1-FORMAT 5.5'],
        'A phase nibble of 3 matches no rule: only the two phase-0 records of the run are assigned.',
        [[R(c0, '1001'), R(p3, '1000'), R(c2, '1000'), R(c3, '1001')]],
        intent([], [row(c0, '1001'), row(c3, '1001')], records_read=4, assigned=2))

    add('S18-run-across-sources', ['L1-FORMAT 5', 'L1-FORMAT 6.1'],
        'Windows never span two sources: 0, 1 in one and 2, 0 in the other assign only the phase-0 records.',
        [[R(c0, '1001'), R(c1, '1000')], [R(c2, '1000'), R(c3, '1001')]],
        intent([], [row(c0, '1001'), row(c3, '1001')], records_read=4, assigned=2, files=2))

    e0, e1, e2 = U(0, C), U(1, C + 1), U(2, C + 1)
    e3, e4, e5, e6 = U(0, C + 1), U(1, C + 1, 'e'), U(2, C + 1, 'e'), U(0, C + 2)
    add('S19-extra-group', ['L1-FORMAT 6.5'],
        'Counter c is a baseline group (rule B). Counter c+1 is completed only by pooling two sources: an extra group.',
        [[R(g0), R(g1), R(g2), R(e3), R(e4), R(e5, '1110'), R(e6, '1001')],
         [R(e3, '1001'), R(e4, '1000'), R(e5), R(e6, '1001')]],
        intent([g0, g1, g2, e3, e4, e5], [full(g0), full(g1), full(g2), full(e3), full(e4), full(e5),
                                          row(e6, '1001')],
               records_read=11, assigned=11, baseline=1, complete=2, extra=1, files=2))

    add('S20-rule-b-ignores-fourth', ['L1-FORMAT 5.2', 'L1-FORMAT 5.4'],
        'A phase-0 record whose four packets are good but whose unit CRC fails, after a 0, 1, 2 run, does not stop '
        'rule B.',
        [[R(g0), R(g1), R(g2), R(U(0, C + 1, unit_crc_ok=False))]],
        intent([g0, g1, g2], [full(g0), full(g1), full(g2)], records_read=4, assigned=3, baseline=1, complete=1,
               bad_unit_crc=1))

    add('S21-unusable-middle-breaks-rule-c', ['L1-FORMAT 5.2', 'L1-FORMAT 5.5'],
        'A phase-1 record whose four packets are good but whose unit CRC fails breaks a 0, 1, 2, 0 run.',
        [[R(c0, '1001'), R(U(1, C, unit_crc_ok=False)), R(c2, '1000'), R(c3, '1001')]],
        intent([], [row(c0, '1001'), row(c3, '1001')], records_read=4, assigned=2, bad_unit_crc=1))

    add('S22-rejected-reason-precedence', ['L1-FORMAT 5.2'],
        'A record with both an unexpected header on a good packet and a bad unit CRC counts as an unexpected header.',
        [[R(U(0, C, unit_crc_ok=False), '1111', {0: 0x55})]],
        intent(records_read=1, unexpected_header=1))

    add('S23-odd-lengths-accepted', ['L1-FORMAT 3'],
        'Records of 1, 100, 727 and 729 bytes are read and are unusable; they are not counted as rejected.',
        [[K.stream('len1', 1), K.stream('len100', 100), K.stream('len727', 727), K.stream('len729', 729)]],
        intent(records_read=4))

    # Container errors and truncated tails: sources given as raw container bytes.
    add('S24-zero-length-record', ['L1-FORMAT 3'], 'A record length of 0 is an error.',
        [{'raw': (0).to_bytes(4, 'little')}], None, error='bad_record_length')
    add('S25-length-over-limit', ['L1-FORMAT 3'],
        'A record length of 1048577 is an error, also when truncated tails are allowed.',
        [{'raw': (1048577).to_bytes(4, 'little') + b'\0' * 10}], None, allow_tail=True, error='bad_record_length')
    add('S26-max-length-truncated', ['L1-FORMAT 3'],
        'A record length of 1048576 with only 10 bytes after it is a truncated record.',
        [{'raw': (1048576).to_bytes(4, 'little') + b'\0' * 10}], None, error='truncated_record')
    add('S27-max-length-truncated-allowed', ['L1-FORMAT 3'],
        'S26 with truncated tails allowed: the tail is ignored and listed.',
        [{'raw': (1048576).to_bytes(4, 'little') + b'\0' * 10}],
        intent(tails=[{'source': 0, 'record': 0, 'kind': 'payload', 'declared': 1048576, 'bytes': 10}]),
        allow_tail=True)
    add('S28-short-header-tail', ['L1-FORMAT 3'], 'Two bytes after the last record are a truncated header.',
        [{'raw': K.container([R(g0)], b'\x01\x02')}], None, error='truncated_header')
    add('S29-short-header-tail-allowed', ['L1-FORMAT 3'],
        'S28 with truncated tails allowed: the record before the tail is used, the tail is listed.',
        [{'raw': K.container([R(g0)], b'\x01\x02')}],
        intent([g0], [full(g0)], records_read=1, assigned=1,
               tails=[{'source': 0, 'record': 1, 'kind': 'header', 'bytes': 2}]),
        allow_tail=True)

    # Several sources: the first container error in source order is the result.
    zero = (0).to_bytes(4, 'little')
    add('S30-first-error-in-source-order', ['L1-FORMAT 3'],
        'Source 0 ends in a truncated header and source 1 has a record length of 0: the error of source 0 is the '
        'result.',
        [{'raw': b'\x01\x02'}, {'raw': zero}], None, error='truncated_header')
    add('S31-first-error-swapped', ['L1-FORMAT 3'],
        'S30 with the sources in the other order: the error of the new source 0, a bad record length, is the result.',
        [{'raw': zero}, {'raw': b'\x01\x02'}], None, error='bad_record_length')
    add('S32-allowed-tail-then-bad-length', ['L1-FORMAT 3'],
        'S30 with truncated tails allowed and a record before the tail: the tail is no error, so the bad record '
        'length of source 1 is the result.',
        [{'raw': K.container([R(g0)], b'\x01\x02')}, {'raw': zero}], None, allow_tail=True,
        error='bad_record_length')
    add('S33-tail-in-second-source', ['L1-FORMAT 3', 'L1-FORMAT 5', 'L1-FORMAT 7'],
        'Truncated tails allowed: phases 0 and 1 in source 0, and phase 2 then a truncated header in source 1. '
        'The tail is listed with source 1, and no window spans the two sources.',
        [[R(g0), R(g1)], {'raw': K.container([R(g2)], b'\x01\x02')}],
        intent([g0], [full(g0)], records_read=3, assigned=1, files=2,
               tails=[{'source': 1, 'record': 1, 'kind': 'header', 'bytes': 2}]),
        allow_tail=True)
    return out


def source_bytes(src):
    return src['raw'] if isinstance(src, dict) else K.container(src)


# Differential inputs (no expected output: the oracle's output is the expectation). Each symbol is one record at a
# slot of the broadcast: slot s has phase s % 3 and counter base + s // 3.
SYMBOLS = {
    'F': ('1111', None, True, None),        # intact
    'A': ('1001', None, True, None),
    'P': ('1000', None, True, None),
    'Q': ('0001', None, True, None),
    'T': ('1011', None, True, None),
    'S': ('1101', None, True, None),
    'Z': ('0000', None, True, None),
    'X': ('0111', None, True, None),
    'D': ('1111', None, False, None),       # intact, unit CRC bad
    'H': ('1111', {1: 0x55}, True, None),   # good packet 1 with an unexpected header
    'h': ('1101', {2: 0x55}, True, None),   # bad packet 2 with an unexpected header
    'O': (None, None, True, 729),           # a 729-byte record
    'N': ('1001', None, True, 'nibble3'),   # phase nibble 3
    '-': None,                              # no record (a gap)
}
EXHAUSTIVE_SETS = {3: 'FAPQTSZXDHhON-', 4: 'FAPQTDHN-'}


def slot_record(sym, slot, base, variant='v0'):
    spec = SYMBOLS[sym]
    if spec is None:
        return None
    ok, headers, unit_ok, extra = spec
    if extra == 729:
        return K.stream('odd/%d/%d' % (base, slot), 729)
    phase = 3 if extra == 'nibble3' else slot % 3
    return R(U(phase, base + slot // 3, variant, unit_ok), ok, headers)


def exhaustive_files(length):
    """Every sequence of `length` symbols at each of the three group offsets, one file each, disjoint counters."""
    import itertools
    n = 0
    for offset in range(3):
        for seq in itertools.product(EXHAUSTIVE_SETS[length], repeat=length):
            base = 100000 + 10 * n
            recs = [slot_record(s, offset + i, base) for i, s in enumerate(seq)]
            yield 'x%d-%06d-%d-%s.msc.bin' % (length, n, offset, ''.join(seq).replace('-', '_')), \
                K.container([r for r in recs if r is not None])
            n += 1


def fuzz_case(seed):
    """One random multi-source case: (list of container bytes, allow_truncated_tail)."""
    import random
    rnd = random.Random(seed)
    base = 200000 + 100 * (seed % 1000)
    syms = 'FFFFAAPQTSZXDHhON-'
    n_src = rnd.choice((1, 1, 2, 2, 3))
    allow = rnd.random() < 0.7
    conflict_slots = {rnd.randrange(18) for _ in range(rnd.choice((0, 0, 1, 2)))}
    stale_slots = {rnd.randrange(18) for _ in range(rnd.choice((0, 0, 1)))}
    sources = []
    for si in range(n_src):
        start = rnd.randrange(0, 9)
        recs = []
        for slot in range(start, start + rnd.randrange(3, 13)):
            sym = rnd.choice(syms)
            if sym == '-':
                continue
            variant = 'v0'
            if slot in conflict_slots and si == n_src - 1 and si > 0:
                variant = 'v-conflict'
            rec = slot_record(sym, slot, base, variant)
            if slot in stale_slots and si % 2 == 1 and len(rec) == K.RECORD_LEN:
                good = U(slot % 3, base + slot // 3)
                stale = with_bodies(good, U(slot % 3, base + slot // 3, 'stale'), [1, 2])
                rec = R(stale, rnd.choice(('1011', '0011', '1010', '1111')))
            recs.append(rec)
        tail = b''
        if rnd.random() < 0.1:
            tail = rnd.choice((b'\x01\x02', (728).to_bytes(4, 'little') + b'\0' * 10))
        sources.append(K.container(recs, tail))
    return sources, allow


def pool_case(seed):
    """One random case of two to four sources that receive the same broadcast with different damage.

    Some coordinates have a second version of their unit, either whole or in one or two packets, which some sources
    receive instead of the first; a source may also step back and repeat earlier records byte for byte. One group may be
    received intact by no source. The set aims at conflicts, reassembly failures, extra groups and missing baseline
    groups."""
    import random
    rnd = random.Random(seed)
    base = 400000 + 100 * (seed % 1000)
    n_slots = 3 * rnd.randrange(2, 6) + 1
    n_src = rnd.choice((2, 2, 3, 3, 4))
    alt = {}
    for slot in range(n_slots):
        if rnd.random() < ALT_P:
            positions = rnd.choice(([0, 1, 2, 3], [0, 1, 2, 3], [1], [2], [1, 2], [3]))
            if len(positions) < 4:
                deviants = set(range(n_src))
            else:
                deviants = {si for si in range(n_src) if rnd.random() < 0.5}
            alt[slot] = (positions, deviants)
    # a group that no source receives intact, so that only pooling can complete it
    pooled = rnd.randrange(n_slots // 3) if rnd.random() < 0.6 else None
    sources = []
    for si in range(n_src):
        q = rnd.choice(DAMAGE)
        cache = {}

        def record(slot):
            if slot not in cache:
                phase, counter = slot % 3, base + slot // 3
                unit = U(phase, counter)
                stale = slot in alt and si in alt[slot][1] and len(alt[slot][0]) < 4
                if slot in alt and si in alt[slot][1]:
                    unit = with_bodies(unit, U(phase, counter, 'alt'), alt[slot][0])
                x = rnd.random()
                if x < 0.02:
                    cache[slot] = K.stream('pool/%d/%d/%d' % (seed, si, slot), 729)
                else:
                    ok = ''.join('0' if rnd.random() < q else '1' for _ in range(4))
                    if pooled == slot // 3 and slot not in alt:
                        options = (1, 2) if phase == 0 else (1, 2, 3)
                        bad = options[(si + slot) % len(options)]
                        ok = ''.join('0' if k == bad else '1' for k in range(4))
                    if stale and rnd.random() < 0.8:
                        # a stale copy that stays usable: one packet outside the second version is bad
                        bad = rnd.choice([k for k in range(4) if k not in alt[slot][0] and k not in (0, 3)] or [1])
                        ok = ''.join('0' if k == bad else '1' for k in range(4))
                    headers = None
                    if x > 0.97 and '1' in ok:
                        headers = {rnd.choice([k for k in range(4) if ok[k] == '1']): 0x55}
                    cache[slot] = None if rnd.random() < 0.06 else R(unit, ok, headers)
            return cache[slot]
        start = rnd.choice((0, 0, 0, 1, 2))
        order = list(range(start, n_slots - rnd.choice((0, 0, 1, 2))))
        if rnd.random() < 0.25 and len(order) > 4:
            k = rnd.randrange(2, len(order) - 1)
            order = order[:k] + order[k - rnd.randrange(1, k + 1):]
        sources.append(K.container([r for r in (record(s) for s in order) if r is not None]))
    return sources


ALT_P = 0.25
DAMAGE = (0.05, 0.1, 0.15)


def intent_result(case):
    """The neutral result the intent predicts, in the form oracle_convert.convert returns."""
    if case['error']:
        return {'error': case['error']}
    it = case['intent']
    by = {(c, p): d for c, p, d in it['units']}
    complete = sorted({c for c, _, _ in it['units'] if all((c, q) in by for q in range(3))})
    groups = [(c, [w for q in range(3) for w in K.unit_words(by[(c, q)])]) for c in complete]
    return {
        'report': it['report'],
        'units': [{'counter': c, 'phase': p, 'du_sha256': hashlib.sha256(d).hexdigest()} for c, p, d in it['units']],
        'packet_rows': [{'counter': c, 'phase': p, 'ok': m,
                         'bodies_sha256': [hashlib.sha256(b).hexdigest() if b is not None else None for b in bs]}
                        for c, p, m, bs in it['rows']],
        'digests': {'units': K.units_digest(it['units']), 'packet_rows': K.rows_digest(it['rows']),
                    'words': K.words_digest(groups)},
    }


def run_oracle(case, workdir):
    import oracle_convert
    cdir = os.path.join(workdir, case['id'])
    os.makedirs(os.path.join(cdir, 'in'))
    inputs = []
    for i, src in enumerate(case['sources']):
        path = os.path.join(cdir, 'in', 's%d.msc.bin' % i)
        with open(path, 'wb') as f:
            f.write(source_bytes(src))
        inputs.append(path)
    cmd = [os.path.join(HERE, 'blackbox.sh'), os.path.join(cdir, 'log'), sys.executable, ORACLE] + inputs + [
        '--transport-only', '--save-packets', '--out', os.path.join(cdir, 'out')]
    if case['allow_truncated_tail']:
        cmd.append('--allow-truncated-tail')
    shown = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    status = int(shown[0].split()[1])
    if status != 0:
        last = shown[1] if len(shown) > 1 else ''
        return {'error': oracle_convert.error_code(last)}, status
    return oracle_convert.convert(os.path.join(cdir, 'out'), inputs), status


def vector_json(case, expected):
    return {
        'license': LICENSE,
        'id': case['id'],
        'spec': case['spec'],
        'description': case['description'],
        'allow_truncated_tail': case['allow_truncated_tail'],
        'sources': [{'name': 's%d.msc.bin' % i, 'hex': source_bytes(src).hex()}
                    for i, src in enumerate(case['sources'])],
        'expected': expected,
    }


def set_runs(name):
    """The runs of a generated set: (run id, list of (file name, bytes), allow_truncated_tail, extra keys)."""
    if name in ('x3', 'x4'):
        files = list(exhaustive_files(int(name[1:])))
        for n, i in enumerate(range(0, len(files), BATCH)):
            yield '%s-%03d' % (name, n), files[i:i + BATCH], False, {'first': i, 'count': len(files[i:i + BATCH])}
    elif name == 'fuzz':
        for seed in FUZZ_SEEDS:
            srcs, allow = fuzz_case(seed)
            yield 'fuzz-%d' % seed, [('s%d.msc.bin' % k, b) for k, b in enumerate(srcs)], allow, {'seed': seed}
    elif name == 'pool':
        for seed in POOL_SEEDS:
            yield 'pool-%d' % seed, [('s%d.msc.bin' % k, b) for k, b in enumerate(pool_case(seed))], False, \
                {'seed': seed}
    else:
        raise SystemExit('unknown set %r (x3, x4, fuzz or pool)' % name)


SET_SPEC = {
    'x3': (['L1-FORMAT 5', 'L1-FORMAT 6'], 'Every sequence of three records over 14 record kinds (13 kinds and a '
           'missing record; ../../README.md section 3.5) at each of the three group offsets (8,232 files, one '
           'source each, disjoint counters), in runs of 250 files.'),
    'x4': (['L1-FORMAT 5', 'L1-FORMAT 6'], 'Every sequence of four records over 9 record kinds (F A P Q T D H N and a '
           'missing record; ../../README.md section 3.5) at each of the three group offsets (19,683 files), in runs '
           'of 250 files.'),
    'fuzz': (['L1-FORMAT 3', 'L1-FORMAT 5', 'L1-FORMAT 6'], 'Random cases of one to three sources, mostly with '
             'disjoint records, a few conflicting copies and some truncated tails; seeds 1000 to 1299, one run per '
             'seed.'),
    'pool': (['L1-FORMAT 5', 'L1-FORMAT 6', 'L1-FORMAT 7'], 'Random cases of two to four sources that receive the '
             'same groups with different damage, second versions of some units or packets, and repeated records; '
             'they give conflicts, reassembly failures, extra groups and missing baseline groups. Seeds 2000 to '
             '2299, one run per seed.'),
}


def file_sha256(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def inputs_digest(files):
    """SHA-256 of the SHA-256 digests (32 bytes each) of a run's files, joined in file order (HARNESS.md 4.2)."""
    return hashlib.sha256(b''.join(hashlib.sha256(data).digest() for _, data in files)).hexdigest()


def write_inputs(name, outdir):
    os.makedirs(outdir)
    runs = []
    for run, files, allow, extra in set_runs(name):
        rdir = os.path.join(outdir, run)
        os.makedirs(rdir)
        for fname, data in files:
            with open(os.path.join(rdir, fname), 'wb') as f:
                f.write(data)
        runs.append(dict({'run': run, 'files': [f for f, _ in files], 'allow_truncated_tail': allow}, **extra,
                         inputs_sha256=inputs_digest(files)))
    with open(os.path.join(outdir, 'runs.json'), 'w') as f:
        json.dump({'set': name, 'runs': runs}, f, indent=1)
        f.write('\n')
    print('%s: %d runs written to %s' % (name, len(runs), outdir))


def run_oracle_files(paths, allow, workdir, tag):
    import oracle_convert
    cmd = [os.path.join(HERE, 'blackbox.sh'), os.path.join(workdir, tag + '.log'), sys.executable, ORACLE] + paths + [
        '--transport-only', '--save-packets', '--out', os.path.join(workdir, tag + '.out')]
    if allow:
        cmd.append('--allow-truncated-tail')
    shown = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    status = int(shown[0].split()[1])
    if status != 0:
        return {'error': oracle_convert.error_code(shown[1] if len(shown) > 1 else '')}
    full = oracle_convert.convert(os.path.join(workdir, tag + '.out'), paths)
    return {'report': full['report'], 'digests': full['digests']}


def write_json(path, obj):
    data = json.dumps(obj, indent=1, ensure_ascii=False) + '\n'
    with open(path, 'w') as f:
        f.write(data)
    return hashlib.sha256(data.encode()).hexdigest()


def write_sets(workdir):
    outdir = os.path.join(HERE, 'l1', 'sets')
    os.makedirs(outdir, exist_ok=True)
    index = []
    for name in SETS:
        sdir = os.path.join(workdir, 'set-' + name)
        write_inputs(name, sdir)
        runs = json.load(open(os.path.join(sdir, 'runs.json')))['runs']
        for r in runs:
            paths = [os.path.join(sdir, r['run'], f) for f in r['files']]
            r['expected'] = run_oracle_files(paths, r['allow_truncated_tail'], workdir, 'o-' + r['run'])
            del r['files']
        spec, desc = SET_SPEC[name]
        sha = write_json(os.path.join(outdir, name + '.json'), {
            'license': LICENSE, 'set': name, 'spec': spec, 'description': desc,
            'inputs': 'python3 gen_vectors.py inputs %s OUTDIR' % name, 'runs': runs})
        index.append({'set': name, 'runs': len(runs), 'sha256': sha})
        print('%s: %d runs, %d with an error result' % (name, len(runs), sum('error' in r['expected'] for r in runs)))
    return index


def write_recorded(workdir):
    import glob
    outdir = os.path.join(HERE, 'recorded')
    os.makedirs(outdir, exist_ok=True)
    dumps = sorted(glob.glob(os.path.join(ROOT, 'dumps', '*.msc.bin')))
    items = [[d] for d in dumps] + [dumps]
    index = []
    for n, group in enumerate(items, 1):
        rel = [os.path.relpath(d, ROOT) for d in group]
        vid = 'R%02d-%s' % (n, 'all-six-dumps' if len(group) > 1 else
                            os.path.basename(group[0]).split('_', 1)[1].replace('.msc.bin', '').replace('.', '-'))
        expected = run_oracle_files(group, False, workdir, 'r%02d' % n)
        obj = {'license': LICENSE, 'id': vid, 'spec': ['L1-FORMAT 3', 'L1-FORMAT 5', 'L1-FORMAT 6', 'L1-FORMAT 7'],
               'description': 'Bundled dump%s of 2026-03-16 (3,205 kHz). Skip when a file is absent or its SHA-256 '
                              'differs. Never proposed upstream.' % ('s, all six together' if len(group) > 1 else ''),
               'allow_truncated_tail': False,
               'sources': [{'path': r, 'sha256': hashlib.sha256(open(d, 'rb').read()).hexdigest()}
                           for r, d in zip(rel, group)],
               'expected': expected}
        index.append({'id': vid, 'sha256': write_json(os.path.join(outdir, vid + '.json'), obj)})
        print(vid, expected['report']['units'], 'units', expected['report']['complete_groups'], 'complete groups')
    write_json(os.path.join(outdir, 'INDEX.json'), {'license': LICENSE, 'oracle': ORACLE, 'vectors': index})


def main(argv):
    mode = argv[1] if len(argv) > 1 else 'check'
    allc = cases()
    if mode == 'check':
        ids = [c['id'] for c in allc]
        assert len(ids) == len(set(ids))
        bad = 0
        stored = 0
        for c in allc:
            want = intent_result(c)
            path = os.path.join(HERE, 'l1', c['id'] + '.json')
            if not os.path.exists(path):
                bad += 1
                print('%s: no stored file' % c['id'])
                continue
            stored += 1
            with open(path) as f:
                vec = json.load(f)
            if vec != vector_json(c, want):
                bad += 1
                print('%s: the stored file differs from the case and its intent' % c['id'])
        extra = sorted(set(f[:-5] for f in os.listdir(os.path.join(HERE, 'l1'))
                           if f.endswith('.json') and f != 'INDEX.json') - set(ids))
        for e in extra:
            print('l1/%s.json: stored but not built' % e)
        print('%d cases built; %d stored files compared, %d differ or are missing, %d extra'
              % (len(allc), stored, bad, len(extra)))
        bad += len(extra)
        sdir = os.path.join(HERE, 'l1', 'sets')
        extra = sorted(set(f[:-5] for f in os.listdir(sdir) if f.endswith('.json')) - set(SETS))
        for e in extra:
            print('l1/sets/%s.json: stored but not built' % e)
        bad += len(extra)
        for name in SETS:
            path = os.path.join(sdir, name + '.json')
            if not os.path.exists(path):
                bad += 1
                print('set %s: no stored file' % name)
                continue
            with open(path) as f:
                obj = json.load(f)
            spec, desc = SET_SPEC[name]
            head = {'license': LICENSE, 'set': name, 'spec': spec, 'description': desc,
                    'inputs': 'python3 gen_vectors.py inputs %s OUTDIR' % name}
            keys = sum(obj.get(k) != v for k, v in head.items()) + len(set(obj) - set(head) - {'runs'})
            stored_runs = [{k: v for k, v in r.items() if k != 'expected'} for r in obj.get('runs', [])]
            built = [dict({'run': run, 'allow_truncated_tail': allow}, **extra, inputs_sha256=inputs_digest(files))
                     for run, files, allow, extra in set_runs(name)]
            differ = sum(a != b or list(a) != list(b) for a, b in zip(stored_runs, built))
            differ += abs(len(stored_runs) - len(built)) + sum('expected' not in r for r in obj.get('runs', []))
            bad += differ + keys
            print('set %s: %d runs built, %d runs and %d other keys differ from the set file'
                  % (name, len(built), differ, keys))
        ipath = os.path.join(HERE, 'l1', 'INDEX.json')
        idiff = 0
        if not os.path.exists(ipath):
            idiff = 1
            print('l1/INDEX.json: no stored file')
        else:
            with open(ipath) as f:
                index = json.load(f)
            idiff += (index.get('license') != LICENSE) + (index.get('oracle') != ORACLE)
            idiff += len(set(index) - {'license', 'oracle', 'vectors', 'sets'})
            want = [(c['id'], os.path.join(HERE, 'l1', c['id'] + '.json')) for c in allc]
            got = index.get('vectors', [])
            idiff += abs(len(got) - len(want))
            for e, (cid, path) in zip(got, want):
                idiff += e.get('id') != cid or not os.path.exists(path) or e.get('sha256') != file_sha256(path)
            got = index.get('sets', [])
            idiff += abs(len(got) - len(SETS))
            for e, name in zip(got, SETS):
                path = os.path.join(sdir, name + '.json')
                if e.get('set') != name or not os.path.exists(path) or e.get('sha256') != file_sha256(path):
                    idiff += 1
                    continue
                with open(path) as f:
                    idiff += e.get('runs') != len(json.load(f).get('runs', []))
            print('l1/INDEX.json: %d entries for %d cases and %d sets, %d differ'
                  % (len(index.get('vectors', [])) + len(got), len(allc), len(SETS), idiff))
        bad += idiff
        return 1 if bad else 0
    if mode == 'inputs':
        write_inputs(argv[2], argv[3])
        return 0
    if mode not in ('oracle', 'write'):
        raise SystemExit(__doc__)
    workdir = argv[2]
    os.makedirs(workdir)
    bad = 0
    results = {}
    for c in allc:
        got, status = run_oracle(c, workdir)
        want = intent_result(c)
        same = got == want
        bad += not same
        results[c['id']] = got
        print('%-40s oracle status %d  %s' % (c['id'], status, 'agrees' if same else 'DIFFERS'))
        if not same:
            with open(os.path.join(workdir, c['id'] + '.diff.json'), 'w') as f:
                json.dump({'oracle': got, 'intent': want}, f, indent=1)
    print('%d of %d cases differ from the intent' % (bad, len(allc)))
    if mode == 'write':
        if bad:
            print('not writing: fix the differences first')
            return 1
        outdir = os.path.join(HERE, 'l1')
        os.makedirs(outdir, exist_ok=True)
        index = []
        for c in allc:
            index.append({'id': c['id'], 'sha256': write_json(os.path.join(outdir, c['id'] + '.json'),
                                                              vector_json(c, results[c['id']]))})
        sets = write_sets(workdir)
        write_json(os.path.join(outdir, 'INDEX.json'),
                   {'license': LICENSE, 'oracle': ORACLE, 'vectors': index, 'sets': sets})
        write_recorded(workdir)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
