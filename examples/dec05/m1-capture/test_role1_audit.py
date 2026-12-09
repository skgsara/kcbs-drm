#!/usr/bin/env python3
"""Stage-2 tests of role1_audit.py: TS1 to TS25 of ROLE1-TRUTH-SPEC.md 6.10, the DRY-1 dry run of 6.11 through the real npz
interface and the regression table of 7.1.

    /usr/local/bin/python3 -m pytest examples/dec05/m1-capture/test_role1_audit.py -q

Assertions are made against the spec's numbers and the committed fixtures of results/spec-evidence/role1 (7.0), never
against the module's own output. Tests that need development data (work/devsets, the merged Dec-4 transport, the traced
decoder) are skipped when the data is absent (marked D in 6.10). Tests run under whatever interpreter pytest uses; the
interpreter pin of 3.12 (python 3.11, numpy 1.26.4, scipy 1.13.1) is satisfied through the `interpreter` seam of the entry
point, and float values that scipy reports differently in the last digit are compared to 1e-12 relative while counts and
printed percentages are compared exactly.
"""
import csv
import hashlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / 'scripts'))

import group_text_keys  # noqa: E402,F401  (pinned module; imported first so that the audit finds it cached)
import role1_audit as ra  # noqa: E402

FIX = HERE / 'results' / 'spec-evidence' / 'role1'
DEVSETS = REPO / 'work' / 'devsets'
MERGED = REPO / 'work' / 'store-wiring' / 'pair-offline-merge'
TRACED = REPO / ra.TRACED_PATH
PINNED = {'python': '3.11.9', 'numpy': '1.26.4', 'scipy': '1.13.1'}
SETS = ('dev0448', 'dev1246', 'dec4merged')
FREQ = 6140
SPEC_SHA = hashlib.sha256((HERE / ra.SPEC_NAME).read_bytes()).hexdigest()

need_dev = pytest.mark.skipif(not (DEVSETS / 'dev0448.npz').is_file() or not (DEVSETS / 'dev1246.npz').is_file()
                              or not (MERGED / 'data_units.npz').is_file() or not TRACED.is_file(),
                              reason='development data or the traced decoder is absent (tests marked D in 6.10)')


# ----------------------------------------------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------------------------------------------
def J(name):
    return json.loads((FIX / name).read_text())


def close(a, b, rel=1e-12):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= rel * max(1.0, abs(b))


def vp_equal(a, b):
    """{value, pct} equal: printed percentage exactly, value to 1e-12 relative."""
    if a is None or b is None:
        return a is None and b is None
    return a['pct'] == b['pct'] and close(a['value'], b['value'])


@lru_cache(maxsize=None)
def model():
    return ra.load_model()


@lru_cache(maxsize=None)
def table_of(name):
    return ra.load_fixture_table(FIX, name)


@lru_cache(maxsize=None)
def audited(name):
    t = table_of(name)
    parsed = ra.parse_table(t)
    res = ra.audit_table(t, model(), parsed=parsed)
    return t, parsed, res


@lru_cache(maxsize=None)
def truth_rows():
    return J('role1_truth_dev.json')['rows']


def counts_of(name):
    return ra.count_strata(audited(name)[2])


def status_by_counter(res):
    return {int(c): str(s) for c, s in zip(res.table.counters, res.status)}


def real_record(L):
    """The plain blocks (list of 16-byte blocks) of the first crc_ok record of length L in the merged Dec-4 fixture."""
    recs = audited('dec4merged')[1][0]
    for r in recs:
        if r.state == 'crc_ok' and r.L == L:
            return [bytes(r.R[16 * k:16 * k + 16]) for k in range(r.nb)], r
    raise AssertionError('no crc_ok record of length %d in the fixture' % L)


def make_record(L, text, b0=0x05):
    """A synthetic record: header b0, b1 = low nibble of L, text of L bytes, big-endian CRC, padded to whole blocks.
    The CRC is computed independently here (spec 3.3: crc_hqx(R[:L+2], 0xFFFF) xor 0xFFFF)."""
    import binascii
    assert L % 2 == 0 and 2 <= L <= 92 and len(text) == L and (b0 & 0x58) == 0
    hdr = bytes([(b0 & ~7 & 0xFF) | (L >> 4), L & 0x0F])
    body = hdr + bytes(text)
    crc = binascii.crc_hqx(body, 0xFFFF) ^ 0xFFFF
    R = body + crc.to_bytes(2, 'big')
    nb = (len(R) + 15) // 16
    R = R + bytes([0x11 * (i % 15 + 1) for i in range(nb * 16 - len(R))])
    return [R[16 * k:16 * k + 16] for k in range(nb)], R


FILLB = bytes([0xBB]) * 16
JUNK = bytes([0xFF]) * 16                       # b0 & 0x58 != 0: never a record header, not fill, 1 distinct value


def near_fill_block(n_fill=13, tail=(1, 2, 3)):
    return bytes([0xBB] * n_fill + list(tail) + [0x55] * (16 - n_fill - len(tail)))[:16]


def synth_table(blocks, ks_error=None, margin8=None, base=1000, seed=7, models=None):
    """A table over a synthetic stream: group g (counter base + g) owns blocks[3g:3g+3]. The audit key is the true key
    except where ks_error = {g: {byte: xor}} changes it. margin8 = {g: value} (default 20.0)."""
    assert len(blocks) % 3 == 0
    n = len(blocks) // 3
    rng = np.random.default_rng(seed)
    ks_true = rng.integers(0, 256, (n, 16), dtype=np.uint8)
    tails = np.zeros((n, 3, 16), np.uint8)
    for g in range(n):
        for p in range(3):
            tails[g, p] = np.frombuffer(blocks[3 * g + p], np.uint8) ^ ks_true[g]
    ks = ks_true.copy()
    for g, ch in (ks_error or {}).items():
        for b, x in ch.items():
            ks[g, b] ^= x
    m8 = np.full(n, 20.0)
    for g, v in (margin8 or {}).items():
        m8[g] = v
    return ra.Table(np.arange(base, base + n), ks, m8, tails, np.zeros((n, 60), np.uint8))


def pad3(blocks, filler=None):
    blocks = list(blocks)
    k = 0
    while len(blocks) % 3:
        blocks.append(filler[k % len(filler)] if filler else JUNK)
        k += 1
    return blocks


_GOOD = {}


def good_root():
    """A repository root for the audit tests: byte copies of the six hard-pin files and a stand-in file for the traced decoder
    (so that the tests of the pipeline do not need the 1.5 MB decoder), the sha256 of the stand-in passed as the traced sha."""
    if not _GOOD:
        import atexit
        import tempfile
        d = Path(tempfile.mkdtemp(prefix='role1root_'))
        atexit.register(shutil.rmtree, d, True)
        for rel in ra.HARD_PINS:
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / rel, d / rel)
        (d / ra.TRACED_PATH).parent.mkdir(parents=True, exist_ok=True)
        (d / ra.TRACED_PATH).write_bytes(b'stand-in for the traced decoder\n' * 40)
        _GOOD['root'] = d
        _GOOD['sha'] = hashlib.sha256((d / ra.TRACED_PATH).read_bytes()).hexdigest()
    return _GOOD['root'], _GOOD['sha']


def run_audit_table(table, plaus=ra.PLAUS):
    return ra.audit_table(table, model(), plaus)


# ----------------------------------------------------------------------------------------------------------------
# TS1 to TS3: rounding, bound, tiers
# ----------------------------------------------------------------------------------------------------------------
def test_TS1():
    cases = [(0.0107, 1.07), (0.01, 1.00), (0.0100000000000001, 1.00), (0.01000001, 1.01), (1e-12, 0.01),
             (0.99999, 100.00), (1.0, 100.00)]
    for v, want in cases:
        assert ra.pct_up(v) == want, (v, ra.pct_up(v), want)
    assert ra.pct_up(None) is None
    assert ra.pct_up(0.0) == 0.0
    # the unrounded value is what the tests use; the printed value is the rounded-up one
    d = ra.val_pct(0.0107)
    assert d == {'value': 0.0107, 'pct': 1.07}
    assert ra.val_pct(None) is None
    # groups per text is also rounded up to two decimals (554 / 92 = 6.0217 prints 6.03, fixture dev1246)
    assert ra.up2(554 / 92) == 6.03
    assert ra.up2(6.0) == 6.0
    # D11: the printed percentage of an exact 1.00 % stays 1.00 even though 0.01 x 10000 is 100.00000000000001
    assert ra.pct_up(0.01) == 1.00


def test_TS2():
    zf = J('zero_failure.json')
    assert zf['rows']
    for r in zf['rows']:
        got = ra.ub(r['x'], r['n'])
        assert close(got, r['bound'], 1e-9), r
        assert ra.pct_up(got) == r['pct_up'], r
    # the smallest n of a zero-failure bound at 5, 3, 2, 1 and 0.5 percent
    for thr, n in zf['min_n'].items():
        t = float(thr) / 100.0
        assert ra.ub(0, n) <= t < ra.ub(0, n - 1), (thr, n)
    # x >= n gives 1, n = 0 prints no bound
    assert ra.ub(5, 5) == 1.0 and ra.ub(9, 5) == 1.0 and ra.ub(1, 1) == 1.0
    assert ra.ub(0, 0) is None and ra.ub(3, 0) is None
    # bounds_of: no bound is printed for an empty population; x >= n prints 100.00
    empty = {'accepted': 0, 'n_crc': 0, 'n_crc_adj': 0, 'audited': 0, 'F_cons': 0, 'F': 0, 'N_c': 0, 'x_c': 0,
             'N_c_adj': 0, 'x_c_adj': 0, 'N_c_aud': 0}
    b = ra.bounds_of(empty, None)
    assert b['H_g'] is None and b['A_g'] is None and b['P_g'] is None and b['H_c'] is None and b['S_bound'] is None
    one = dict(empty, accepted=3, n_crc=3, n_crc_adj=3, audited=3, F_cons=3, F=3, N_c=1, x_c=1, N_c_adj=1, x_c_adj=1,
               N_c_aud=1)
    b = ra.bounds_of(one, 0.5)
    assert b['H_g']['pct'] == 100.0 and b['H_c']['pct'] == 100.0
    # lower bound of the planted control: beta.ppf(0.05, k, n - k + 1); 0 for k = 0
    assert ra.lb(0, 60) == 0.0 and ra.lb(0, 0) is None
    assert close(ra.lb(57, 60), 0.8758127895225639, 1e-9)


def test_TS3():
    de = J('derived.json')['tier_edge_cases']
    assert len(de) >= 10
    for r in de:
        a, n = r['accepted'], r['n_crc']
        assert ra.tier_of(n, a) == r['tier'], r
        assert (5 * n >= 4 * a and a > 0) == r['coverage_ok'] or r['tier'] == 'not measured', r
        cov = ra.coverage_of({'accepted': a, 'n_crc': n, 'audited': n})['audit']
        if a == 0:
            assert cov is None
        else:
            assert cov['pct'] == r['coverage_printed_pct_up'], r
        b = ra.ub(0, n)
        assert (None if b is None else ra.pct_up(b)) == r['zero_failure_bound_pct_up'], r
    # tier by the integer test, not by the printed percentage: 79999 of 100000 prints 80.00 and is partial
    cov = ra.coverage_of({'accepted': 100000, 'n_crc': 79999, 'audited': 79999})['audit']
    assert cov['pct'] == 80.0
    assert ra.tier_of(79999, 100000) == 'partial'
    assert ra.tier_of(80000, 100000) == 'bounded'
    # (299, 373) bounded and (299, 374) partial; (1000, 1250) bounded; 58 not measured, 59 partial
    assert ra.tier_of(299, 373) == 'bounded' and ra.tier_of(299, 374) == 'partial'
    assert ra.tier_of(1000, 1250) == 'bounded' and ra.tier_of(1000, 1251) == 'partial'
    assert ra.tier_of(58, 58) == 'not measured' and ra.tier_of(59, 59) == 'partial'
    assert ra.tier_of(298, 298) == 'partial' and ra.tier_of(299, 299) == 'bounded'
    assert ra.tier_of(0, 0) == 'not measured'
    # the tiers of the three development rows
    for name in SETS:
        hi = counts_of(name)['M8HI']
        assert ra.tier_of(hi['n_crc'], hi['accepted']) == truth_rows()[name]['tier']


# ----------------------------------------------------------------------------------------------------------------
# synthetic streams: group g owns blocks 3g..3g+2; an explicit layout of groups, each with its three plain blocks
# ----------------------------------------------------------------------------------------------------------------
class Layout:
    def __init__(self, base=1000, seed=7):
        self.base, self.seed = base, seed
        self.items = []
        self.names = {}

    def group(self, name, b0, b1, b2, margin8=20.0, err=None):
        self.names[name] = len(self.items)
        self.items.append(((b0, b1, b2), margin8, err or {}))
        return self.names[name]

    def table(self):
        blocks = [b for it in self.items for b in it[0]]
        t = synth_table(blocks, {g: it[2] for g, it in enumerate(self.items) if it[2]},
                        {g: it[1] for g, it in enumerate(self.items) if it[1] != 20.0}, self.base, self.seed)
        return t

    def counter(self, name):
        return self.base + self.names[name]


def distinct_real_records(n, L=92, avoid=()):
    """n crc_ok records of length L of the merged Dec-4 fixture with pairwise different clusters (and not in avoid)."""
    out, seen = [], set(avoid)
    for r in audited('dec4merged')[1][0]:
        if r.state == 'crc_ok' and r.L == L and r.cluster not in seen:
            seen.add(r.cluster)
            out.append(([bytes(r.R[16 * k:16 * k + 16]) for k in range(r.nb)], r))
        if len(out) == n:
            return out
    raise AssertionError('not enough distinct records')


def expected_cluster(R):
    """Spec 3.3, spelled independently: first 16 hex digits of sha256(bytes([R[0] & 0x7f]) + R[1:12])."""
    return hashlib.sha256(bytes([R[0] & 0x7F]) + bytes(R[1:12])).hexdigest()[:16]


def rec_groups(L_blocks, name, lay, err_group1=None, margin1=20.0, pad_a=JUNK, pad_b=JUNK):
    """Lay a six-block record after a fill block as the groups name0, name1, name2 (L = 92: every block fully inside)."""
    lay.group(name + '0', FILLB, L_blocks[0], L_blocks[1])
    lay.group(name + '1', L_blocks[2], L_blocks[3], L_blocks[4], margin8=margin1, err=err_group1)
    lay.group(name + '2', L_blocks[5], pad_a, pad_b)


def synth_record_blocks(tag, L=60, b0=0x05, text=None):
    rng = np.random.default_rng(1000 + tag)
    if text is None:
        text = bytes(rng.integers(1, 255, L, dtype=np.uint8))
    blocks, R = make_record(L, text, b0)
    return blocks, R, text


def sections_table(n_ok, n_fail=0, extra_groups=(), base=5000, texts=None, variant_b0=None, n_junk=0, junk_m8=20.0, rec_m8=20.0):
    """A synthetic frequency table: n_ok crc_ok and n_fail crc_fail records of length 60 (four blocks, laid as two groups
    each), then the extra groups (name, b0, b1, b2, margin8). Record j has text index texts[j] (default: its own text)
    and header byte variant_b0[j] (default 0x05)."""
    lay = Layout(base=base)
    for j in range(n_ok + n_fail):
        ti = texts[j] if texts else j
        b0 = variant_b0[j] if variant_b0 else 0x05
        blocks, R, text = synth_record_blocks(ti, 60, b0)
        err = {12: 0x5A} if j >= n_ok else None
        lay.group('r%d_0' % j, FILLB, blocks[0], blocks[1], margin8=rec_m8)
        lay.group('r%d_1' % j, blocks[2], blocks[3], JUNK, margin8=rec_m8, err=err)
    for name, b0_, b1_, b2_, m8 in extra_groups:
        lay.group(name, b0_, b1_, b2_, margin8=m8)
    for j in range(n_junk):
        lay.group('junk%d' % j, JUNK, JUNK, JUNK, margin8=junk_m8)
    return lay


# ----------------------------------------------------------------------------------------------------------------
# TS4: block table and record parser
# ----------------------------------------------------------------------------------------------------------------
def blkdict(blocks, start=0):
    return {start + i: b for i, b in enumerate(blocks)}


def test_TS4():
    # header rule, L and nb, fully inside
    expect_nb = {2: 1, 12: 1, 14: 2, 28: 2, 30: 3, 36: 3, 60: 4, 90: 6, 92: 6}
    for L, nb in expect_nb.items():
        text = bytes(range(1, L + 1))
        blocks, R = make_record(L, text)
        assert len(blocks) == nb, (L, len(blocks), nb)
        recs = ra.parse_records(blkdict([FILLB] + blocks))
        assert len(recs) == 1 and recs[0].state == 'crc_ok' and recs[0].L == L and recs[0].nb == nb
        assert recs[0].start == 1 and recs[0].idxs == list(range(1, 1 + nb))
        for k in range(nb):
            assert ra.fully_inside(k, L) == (16 * (k + 1) <= L + 4)
    assert [ra.fully_inside(k, 92) for k in range(6)] == [True] * 6
    assert [ra.fully_inside(k, 36) for k in range(3)] == [True, True, False]
    assert [ra.fully_inside(k, 12) for k in range(1)] == [True] and [ra.fully_inside(k, 14) for k in range(2)] == [True, False]
    # headers that are not records: bit 6, 4 or 3 of byte 0 set; odd L; L = 0; L = 94 (> 92)
    pad = bytes(14)
    for b0, b1, why in ((0x45, 0x0C, 'bit6'), (0x15, 0x0C, 'bit4'), (0x0D, 0x0C, 'bit3'), (0x02, 0x0D, 'odd'),
                        (0x00, 0x00, 'L0'), (0x05, 0x0E, 'L94'), (0x06, 0x00, 'L96')):
        assert ra.parse_records({0: FILLB, 1: bytes([b0, b1]) + pad, 2: bytes(16), 3: bytes(16), 4: bytes(16),
                                 5: bytes(16), 6: bytes(16), 7: bytes(16)}) == [], why
    # bit 7 and bit 5 of byte 0 are free: 0x85 and 0xa5 parse
    blocks, R = make_record(30, bytes(range(40, 70)), b0=0x25)
    assert ra.parse_records(blkdict([FILLB] + blocks))[0].state == 'crc_ok'
    # incomplete: a block missing; record states
    blocks, R = make_record(60, bytes(range(1, 61)))
    blk = blkdict([FILLB] + blocks)
    del blk[3]
    r = ra.parse_records(blk)
    assert len(r) == 1 and r[0].state == 'incomplete' and r[0].R is None
    # crc_fail: one byte of the message changed; the state and a nonzero syndrome
    bad = list(blocks)
    bad[1] = bytes([bad[1][0] ^ 1]) + bad[1][1:]
    r = ra.parse_records(blkdict([FILLB] + bad))
    assert r[0].state == 'crc_fail' and r[0].syndrome != 0
    # a fill block right before another fill block starts nothing; the record starts after the last fill
    r = ra.parse_records(blkdict([FILLB, FILLB] + blocks))
    assert len(r) == 1 and r[0].start == 2
    # cluster id with bit 7 of byte 0 masked: 0x05 and 0x85 give one id (and one text), different CRC
    text = bytes(range(50, 110))
    b05, R05 = make_record(60, text, b0=0x05)
    b85, R85 = make_record(60, text, b0=0x85)
    assert R05[0] == 0x03 and R85[0] == 0x83 and R05 != R85          # byte 0: flag bits of b0 and L >> 4 (60 >> 4 = 3)
    r05 = ra.parse_records(blkdict([FILLB] + b05))[0]
    r85 = ra.parse_records(blkdict([FILLB] + b85))[0]
    assert r05.state == r85.state == 'crc_ok'
    assert r05.cluster == r85.cluster == expected_cluster(R05) == expected_cluster(R85)
    assert r05.text == r85.text == hashlib.sha256(text).hexdigest()
    # bit 5 is not masked: a different cluster, the same text
    b25, R25 = make_record(60, text, b0=0x25)
    r25 = ra.parse_records(blkdict([FILLB] + b25))[0]
    assert r25.cluster != r05.cluster and r25.text == r05.text
    # per-set record states, the gate counts, ids and the byte-0 values of regression.json
    rg = J('regression.json')['sets']
    for name in SETS:
        recs, per_block, owner, cnt = audited(name)[1]
        fx = rg[name]
        assert {k: cnt[k] for k in ('crc_ok', 'crc_fail', 'incomplete')} == fx['records'], name
        assert (cnt['crc_ok'], cnt['crc_ok'] + cnt['crc_fail']) == (fx['grammar']['crc_ok'], fx['grammar']['parsed'])
        assert cnt['ids'] == fx['invariance']['ids_masked'] and cnt['texts'] == fx['invariance']['texts'], name
        ok = [r for r in recs if r.state == 'crc_ok']
        assert dict(Counter(hex(r.R[0]) for r in ok)) == fx['b0_values'], name
        unmasked = set(hashlib.sha256(bytes(r.R[:12])).hexdigest()[:16] for r in ok)
        assert len(unmasked) == fx['invariance']['ids_unmasked'], name
        assert len(set(expected_cluster(r.R) for r in ok)) == cnt['ids']
        # the failing records of the fixture: start, L, nb, cluster and the statuses of the groups they contain
        res = audited(name)[2]
        stat = status_by_counter(res)
        got = [(r.start, r.L, r.nb, r.cluster) for r in recs if r.state == 'crc_fail']
        want = [(f['s'], f['L'], f['nb'], f['cluster']) for f in fx['failing_records']]
        assert got == want, name
        for f in fx['failing_records']:
            for c, st, _stratum in f['groups']:
                assert stat[int(c)] == st, (name, c)
    # the stage-1 count 100 of unmasked ids on the merged Dec-4 pair is what the masking removes
    assert rg['dec4merged']['invariance']['ids_unmasked'] == 100 and rg['dec4merged']['invariance']['ids_masked'] == 78


# ----------------------------------------------------------------------------------------------------------------
# TS5: statuses on synthetic keys, precedence I V W Uc U NF D N
# ----------------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=None)
def ts5_world():
    recs = distinct_real_records(6)
    rA, rB, rC, rE, _, _ = [r[0] for r in recs]
    clusters = {k: recs[i][1].cluster for i, k in enumerate('ABCE')}
    pads = recs[4][0][1:5]
    r36, rec36 = real_record(36)
    lay = Layout(base=2000)
    # A: idle before V (A1), V (A0, A2), a V group with a near-fill block (A2)
    NFB = near_fill_block(13)
    lay.group('A0', FILLB, rA[0], rA[1])
    lay.group('A1', rA[2], rA[3], rA[4], margin8=float('inf'))
    lay.group('A2', rA[5], NFB, JUNK)
    # B: one key byte wrong in B1 -> unique plausible repair: W; its neighbours in the record: Uc
    rec_groups(rB, 'B', lay, err_group1={12: 0x5A})
    # C: two columns wrong in C1 -> no single-column repair: U for every suspect
    rec_groups(rC, 'C', lay, err_group1={12: 0x5A, 2: 0x33})
    # D: a failing record whose second group owns only the partial last block (L = 36)
    lay.group('D0', FILLB, r36[0], r36[1])
    lay.group('D1', r36[2], pads[0], pads[1], err={2: 0x21})
    # E: NF before D (E0 has a near-fill block and a block equal to a seed), D (E1), a copy of a seed in an idle group
    lay.group('E0', near_fill_block(12, (9, 8, 7, 6)), rA[3], JUNK)
    lay.group('E1', rA[3], JUNK, JUNK)
    lay.group('E2', rA[4], JUNK, JUNK, margin8=float('inf'))
    # F: a record of length 36 whose partial last block is not a seed; its copy is N, a copy of block 1 is D
    bF, RF, _ = synth_record_blocks(11, 36)
    assert len(set(bF[2])) >= 8
    lay.group('F0', FILLB, bF[0], bF[1])
    lay.group('F1', bF[2], JUNK, JUNK)
    lay.group('F2', bF[2], JUNK, JUNK)
    lay.group('F3', bF[1], JUNK, JUNK)
    # G: seed rule: a block with 7 distinct byte values is no seed (N), a block with 8 is one (D)
    rng = np.random.default_rng(55)
    text = bytearray(rng.integers(1, 255, 60, dtype=np.uint8))
    text[14:30] = bytes([1, 2, 3, 4, 5, 6, 7, 1, 2, 3, 4, 5, 6, 7, 1, 2])
    text[30:46] = bytes([1, 2, 3, 4, 5, 6, 7, 8, 1, 2, 3, 4, 5, 6, 7, 8])
    bG, RG = make_record(60, bytes(text))
    assert len(set(bG[1])) == 7 and len(set(bG[2])) == 8
    lay.group('G0', FILLB, bG[0], bG[1])
    lay.group('G1', bG[2], bG[3], JUNK)
    lay.group('G2', bG[1], JUNK, JUNK)
    lay.group('G3', bG[2], JUNK, JUNK)
    # H, I: all-fill group and an unrelated group
    lay.group('H0', FILLB, FILLB, FILLB)
    lay.group('I0', JUNK, JUNK, JUNK)
    t = lay.table()
    res = run_audit_table(t)
    return lay, t, res, clusters, RF, RG


def test_TS5():
    lay, t, res, clusters, RF, RG = ts5_world()
    st = lambda n: str(res.status[lay.names[n]])  # noqa: E731
    want = {'A0': 'V', 'A1': 'I', 'A2': 'V', 'B0': 'Uc', 'B1': 'W', 'B2': 'Uc', 'C0': 'U', 'C1': 'U', 'C2': 'U',
            'D0': 'Uc', 'D1': 'W', 'E0': 'NF', 'E1': 'D', 'E2': 'I', 'F0': 'V', 'F1': 'N', 'F2': 'N', 'F3': 'D',
            'G0': 'V', 'G1': 'V', 'G2': 'N', 'G3': 'D', 'H0': 'N', 'I0': 'N'}
    got = {n: st(n) for n in want}
    assert got == want, {n: (got[n], want[n]) for n in want if got[n] != want[n]}
    # clusters: V by its record, W and Uc and U by the failing record, D by the seed, NF by 'nf' + counter
    g = lambda n: str(res.cluster[lay.names[n]])  # noqa: E731
    assert g('A0') == g('A2') == clusters['A'] and g('E1') == clusters['A']
    assert g('B0') == g('B1') == g('B2') == clusters['B']
    assert g('C0') == g('C1') == g('C2') == clusters['C']
    assert g('E0') == 'nf%d' % lay.counter('E0')
    assert g('F3') == expected_cluster(RF) and g('G3') == expected_cluster(RG)
    # the repair of the W group is the true key bytes 12-13 (column 6) and plausible
    col, key16, gain, n_valid, start = res.repair[lay.names['B1']]
    ks_true = t.ks[lay.names['B1']].copy()
    ks_true[12] ^= 0x5A
    assert col == 6 and key16 == int(ks_true[12]) | (int(ks_true[13]) << 8) and gain >= ra.PLAUS and n_valid >= 1
    # a V group with a near-fill block stays V and is listed as an anomaly; the near-fill list holds only NF groups
    assert res.anomalies == [{'name': 'v_group_near_fill', 'counters': [lay.counter('A2')]}]
    assert [e['counter'] for e in res.near_fill] == [lay.counter('E0')]
    assert res.near_fill[0]['fill_bytes'] == 12 and res.near_fill[0]['differing_positions'] == [12, 13, 14, 15]
    # NF counts: 12 to 15 bytes equal 0xbb; 11 is not near-fill, 16 (a fill block) is not near-fill either
    assert not ra.is_near_fill(near_fill_block(11, (1, 2, 3, 4, 5))) and not ra.is_near_fill(FILLB)
    assert ra.is_near_fill(near_fill_block(12, (1, 2, 3, 4))) and ra.is_near_fill(near_fill_block(15, (9,)))
    # counts per stratum from the statuses (precedence leaves each group in exactly one status)
    cs = ra.count_strata(res)
    assert cs['I']['accepted'] == 2
    hi = cs['M8HI']
    assert hi['accepted'] == len(t) - 2
    assert sum(hi[k] for k in ('V', 'D', 'W', 'U', 'Uc', 'NF', 'N')) == hi['accepted']
    assert (hi['W'], hi['Uc'], hi['U'], hi['NF']) == (2, 3, 3, 1)
    assert hi['F'] == hi['W'] + hi['U'] + hi['NF'] == 6 and hi['F_cons'] == 9
    assert hi['n_crc'] == hi['V'] + hi['F_cons'] and hi['n_crc_adj'] == hi['V'] + hi['F']
    assert hi['audited'] == hi['V'] + hi['W'] + hi['Uc'] + hi['U'] + hi['NF'] + hi['D']


# ----------------------------------------------------------------------------------------------------------------
# TS6: audited and F_nospan
# ----------------------------------------------------------------------------------------------------------------
def test_TS6():
    lay, t, res, clusters, RF, RG = ts5_world()
    d0, d1 = lay.names['D0'], lay.names['D1']
    # D1 owns only the partial last block of the failing L = 36 record: no block fully inside, still a failure
    assert not res.span[d1] and res.span[d0]
    assert str(res.status[d1]) in ('W', 'U') and str(res.status[d0]) in ('Uc', 'U')
    cs = ra.count_strata(res)['M8HI']
    assert cs['F_nospan'] == 1
    # it stays in x and n_crc (which can only raise the bound): counted among the failures
    assert cs['n_crc'] == cs['V'] + cs['F_cons'] and cs['F_cons'] >= 1
    # listed in T2: the status csv carries span12_15 = 0 for it and for it alone among the failing groups
    rows = ra.parse_status_csv(ra.status_csv_text(res))
    nos = [r['counter'] for r in rows if r['status'] in ('W', 'Uc', 'U') and r['span12_15'] == '0']
    assert nos == [str(lay.counter('D1'))]
    assert all(r['span12_15'] == '1' for r in rows if r['status'] == 'V')
    # on the three development sets every V group has a fully inside block and F_nospan is 0 (3.4 FEASIBILITY)
    for name in SETS:
        text = (FIX / ('status_%s.csv' % name)).read_text()
        rws = ra.parse_status_csv(text)
        assert all(r['span12_15'] == '1' for r in rws if r['status'] == 'V'), name
        assert ra.count_strata(audited(name)[2])['M8HI']['F_nospan'] == 0
        assert J('regression.json')['sets'][name]['span12_15']['V_without'] == 0


# ----------------------------------------------------------------------------------------------------------------
# TS7: localisation
# ----------------------------------------------------------------------------------------------------------------
PLAUS_SWEEP = ('-2.0', '-10.0', '-20.0', '-25.0', '-30.0')


def tally(res, stratum):
    t = res.table
    idx = np.flatnonzero(t.stratum_names() == stratum)
    c = Counter(str(res.status[i]) for i in idx)
    d = {k: c.get(k, 0) for k in ('D', 'N', 'NF', 'U', 'Uc', 'V', 'W')}
    d['F'] = d['W'] + d['U'] + d['NF']
    d['F_cons'] = d['F'] + d['Uc']
    return d


def test_TS7():
    ps = J('plaus_sensitivity.json')['plaus']
    assert sorted(ps, key=float) == sorted(PLAUS_SWEEP, key=float)
    assert ra.PLAUS == -10.0
    f_cons = {}
    for key in PLAUS_SWEEP:
        for name in SETS:
            t = table_of(name)
            res = ra.audit_table(t, model(), plaus=float(key), parsed=audited(name)[1])
            for stratum in ('M8HI', 'M8LO'):
                got = tally(res, stratum)
                want = ps[key][name][stratum]
                assert got == want, (key, name, stratum, got, want)
                f_cons.setdefault((name, stratum), set()).add(got['F_cons'])
    # F_cons does not depend on PLAUS
    assert all(len(v) == 1 for v in f_cons.values()), f_cons
    # W iff exactly one plausible CRC-valid repair: with PLAUS very high no repair is plausible (W cannot occur), with
    # PLAUS very low every CRC-valid repair is plausible (the repair is no longer unique)
    lay, t, res, clusters, RF, RG = ts5_world()
    hi = run_audit_table(t, plaus=1e9)
    lo = run_audit_table(t, plaus=-1e9)
    b1 = lay.names['B1']
    assert str(res.status[b1]) == 'W' and str(hi.status[b1]) == 'U' and str(lo.status[b1]) == 'U'
    for r in (hi, lo):
        assert 'W' not in set(str(s) for s in r.status)
    # F_cons stays equal in the three runs of the synthetic stream
    fc = [ra.count_strata(r)['M8HI']['F_cons'] for r in (res, hi, lo)]
    assert len(set(fc)) == 1
    # the vectorised search agrees with the definition evaluated literally (8 columns x 65535 values, one CRC each) on the
    # failing records of the three development sets and of the synthetic stream
    pairs_checked = 0
    for name in SETS:
        tt, parsed, rr = audited(name)
        for rec in [r for r in parsed[0] if r.state == 'crc_fail']:
            owner = parsed[2]
            own = {}
            for k, s in enumerate(rec.idxs):
                i, p = owner[s]
                own.setdefault(i, []).append((k, p))
            for i, blocks in sorted(own.items())[:2]:
                if str(rr.status[i]) == 'I':
                    continue
                a = ra.localise_pair(rec, blocks, tt.tails[i], tt.ks[i], model().lp_unit, model().lp_unit0)
                b = ra.localise_pair_bruteforce(rec, blocks, tt.tails[i], tt.ks[i], model().lp_unit, model().lp_unit0)
                assert a['n_valid'] == b['n_valid'] and a['n_plausible'] == b['n_plausible'], (name, i)
                assert sorted((x[0], x[1], x[3]) for x in a['repairs']) == sorted((x[0], x[1], x[3]) for x in b['repairs'])
                for x, y in zip(sorted(a['repairs']), sorted(b['repairs'])):
                    assert close(x[2], y[2], 1e-9)
                pairs_checked += 1
    assert pairs_checked >= 4
    # the true key is always among the CRC-valid repairs of a W group and is the plausible one
    col, key16, gain, n_valid, start = res.repair[lay.names['B1']]
    assert n_valid >= 1 and gain >= ra.PLAUS


# ----------------------------------------------------------------------------------------------------------------
# TS8: grammar gate, invariance gate, and their effect on a frequency
# ----------------------------------------------------------------------------------------------------------------
KHZ = 6140
INTERP = {'python': '3.11.9', 'numpy': '1.26.4', 'scipy': '1.13.1'}


def mem_block(block_id='b1', measured=True, reasons=(), valid=True, partial=False, date='2026-12-12', in_m=True,
              start='2026-12-12T01:00:00Z', end='2026-12-12T07:00:00Z'):
    return {'block_id': block_id, 'manifest_sha256': 'a' * 64, 'report_sha256': 'b' * 64, 'outputs': {}, 'valid': valid,
            'partial': partial, 'measured': measured, 'reasons': list(reasons), 'b0_utc_date': date,
            'start_ms': ra.utc_ms(start), 'end_ms': ra.utc_ms(end), 'in_m': in_m, 'read': None, 'hashes': None}


def freq_input(table, khz=KHZ, rf_gate='as_built', conformance=None, **kw):
    blocks = kw.pop('blocks', [mem_block()])
    return ra.FreqInput(khz, blocks, 'cap-test', 'c' * 64, dict(ra.EXPECTED_CONSTANTS), None, dict(INTERP), rf_gate,
                        conformance, table=table, **kw)


def evaluate(table, **kw):
    run_codec = kw.pop('run_codec', False)
    return ra.evaluate_frequency(freq_input(table, **kw), model(), None, run_codec)


def test_TS8():
    # grammar gate: crc_ok >= 30 and 10 crc_ok >= 9 parsed
    for ok, fail, want in ((29, 0, False), (30, 0, True), (30, 3, True), (30, 4, False), (90, 10, True), (89, 11, False),
                           (36, 4, True), (35, 4, False), (500, 0, True), (0, 0, False),
                           (9000, 1000, True), (8999, 1001, False), (9001, 1000, True), (30, 3, True), (30, 4, False)):
        got, parsed = ra.grammar_gate(ok, fail)
        assert got is want and parsed == ok + fail, (ok, fail)
    # invariance gate: 10 ids <= 11 texts
    for ids, texts, want in ((11, 10, True), (12, 10, False), (10, 10, True), (110, 100, True), (111, 100, False),
                             (0, 0, True)):
        assert ra.invariance_gate(ids, texts) is want, (ids, texts)
    # through a frequency: 29 records give grammar-unverified, 30 pass
    lay29 = sections_table(29)
    out = evaluate(lay29.table())
    tr = out.truth
    assert tr['reasons'] == ['grammar_unverified'] and tr['measured'] is False and tr['tier'] == 'not measured'
    assert tr['gates']['grammar'] == {'crc_ok': 29, 'parsed': 29, 'pass': False}
    assert out.status_csv is None and tr['status_csv_sha256'] is None
    assert all(v is None for v in tr['bounds'].values()) and tr['control'] is None and tr['coverage']['audit'] is None
    assert tr['rr_result'] == 'RR0' and tr['fb_statement'].startswith('Role-1 key bytes 12-15 were not measured')
    assert 'grammar_unverified' in tr['fb_statement']
    assert out.extras['pairs'] == 0 and out.extras['record_states'] == {'crc_ok': 29, 'crc_fail': 0, 'incomplete': 0}
    # V, D and N group counts are printed; no failure count (localisation is skipped)
    hi = tr['counts']['M8HI']
    assert hi['accepted'] == 58 and hi['V'] == 58 and hi['D'] == 0 and hi['N'] == 0
    assert hi['F_cons'] is None and hi['n_crc'] is None and hi['W'] is None and hi['Uc'] is None
    # the V, D and N counts of a grammar-unverified frequency with D and N groups present
    blocks29, R29, _ = synth_record_blocks(0, 60)
    lay = sections_table(29, extra_groups=[('dd', blocks29[1], JUNK, JUNK, 20.0), ('nn', JUNK, JUNK, JUNK, 20.0),
                                           ('lo', blocks29[1], JUNK, JUNK, 3.0)])
    tr = evaluate(lay.table()).truth
    assert tr['reasons'] == ['grammar_unverified']
    assert (tr['counts']['M8HI']['V'], tr['counts']['M8HI']['D'], tr['counts']['M8HI']['N']) == (58, 1, 1)
    assert (tr['counts']['M8LO']['V'], tr['counts']['M8LO']['D'], tr['counts']['M8LO']['N']) == (0, 1, 0)
    # the 90 percent boundary through the pipeline: 30 ok and 3 failing pass, 30 ok and 4 failing do not
    t3 = evaluate(sections_table(30, 3).table()).truth
    assert t3['gates']['grammar'] == {'crc_ok': 30, 'parsed': 33, 'pass': True} and 'grammar_unverified' not in t3['reasons']
    t4 = evaluate(sections_table(30, 4).table()).truth
    assert t4['gates']['grammar'] == {'crc_ok': 30, 'parsed': 34, 'pass': False} and t4['reasons'] == ['grammar_unverified']
    # invariance: 12 ids for 10 texts (30 records) fails; the cluster-level line only is withdrawn
    texts = [j % 10 for j in range(30)]
    hdr = [0x25 if j in (0, 1) else 0x05 for j in range(30)]
    inv = sections_table(30, texts=texts, variant_b0=hdr, n_junk=160)
    out = evaluate(inv.table())
    tr = out.truth
    assert tr['gates']['invariance'] == {'ids': 12, 'texts': 10, 'pass': False}
    assert tr['gates']['grammar']['pass'] is True
    assert tr['bounds']['H_c'] is None and tr['bounds']['A_c'] is None and tr['bounds']['P_c'] is None
    c = tr['counts']['M8HI']
    assert all(c[k] is None for k in ('N_c', 'x_c', 'N_c_adj', 'x_c_adj', 'N_c_aud', 'groups_per_text'))
    assert tr['correlation_caveat'] is None
    # headline, tier and RR are unchanged by the withdrawal: compare with the same table when the gate passes
    ok = sections_table(30, texts=texts, variant_b0=[0x05] * 30, n_junk=160)
    tr_ok = evaluate(ok.table()).truth
    assert tr_ok['gates']['invariance']['pass'] is True and tr_ok['bounds']['H_c'] is not None
    for k in ('tier', 'rr_result', 'rr_reason', 'measured'):
        assert tr[k] == tr_ok[k], k
    assert tr['bounds']['H_g'] == tr_ok['bounds']['H_g'] and tr['counts']['M8HI']['n_crc'] == tr_ok['counts']['M8HI']['n_crc']
    assert tr['measured'] is True and tr['tier'] == 'partial' and tr['reasons'] == []
    assert tr['rr_result'] in ('RR1', 'RR2')
    # the SENS_withdrawn sentence is printed, with the ids and texts, instead of the correlation caveat and SENS
    parts = ra.headline_parts(tr)
    assert any(p.startswith('Cluster-level sensitivity withdrawn (cluster-id invariance failed: 12 ids for 10 texts)')
               for p in parts)
    assert not any(p.startswith('Cluster-level sensitivity:') or p.startswith('Groups of one carousel text') for p in parts)
    # on the Dec-4 merged pair the stage-1 (unmasked) ids fail the gate, the masked ids pass (1.0 and 1.28 ratios)
    inv_rg = J('regression.json')['sets']['dec4merged']['invariance']
    assert ra.invariance_gate(inv_rg['ids_masked'], inv_rg['texts']) and not ra.invariance_gate(inv_rg['ids_unmasked'],
                                                                                                 inv_rg['texts'])


# ----------------------------------------------------------------------------------------------------------------
# TS9: planted-error control
# ----------------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=None)
def control_of(name):
    t, _, res = audited(name)
    return ra.planted_control(t, model(), res)


def craft_leaves_D(table, X):
    """A table whose planted groups end D: the planted key (deterministic from the table's counters and keys) is applied
    to cipher tails crafted so that the planted plaintext block equals the seed block X."""
    kept, kinds, ks_pl = ra.plant_errors(table)
    tails = table.tails.copy()
    for i in kept:
        tails[i, 0] = np.frombuffer(X, np.uint8) ^ ks_pl[i]
    t2 = ra.Table(table.counters, table.ks, table.margin8, tails, table.modes)
    k2, _, ks2 = ra.plant_errors(t2)
    assert k2 == kept and (ks2 == ks_pl).all()
    return t2


def test_TS9():
    cj = J('control.json')
    assert ra.PLANTED_SEED == 20261205 and ra.PLANTED_N == 60 and ra.PLANTED_MIN == 30 and ra.PLANTED_SPACING_GT == 4
    for name in SETS:
        t, _, res = audited(name)
        c = control_of(name)
        fx = cj[name]
        assert c['status'] == 'passed' and c['planted'] == 60 == fx['planted']
        assert c['planted_counters'] == fx['planted_counters'], name
        assert (c['flagged_adj'], c['flagged_cons'], c['left_VD']) == (fx['flagged_adj'], fx['flagged_cons'], fx['left_VD'])
        assert c['per_kind'] == fx['per_kind'] and c['collateral'] == fx['collateral'], name
        assert close(c['d_hat'], fx['d_hat']) and close(c['d_lo'], fx['d_lo_cons'], 1e-9)
        assert c['collateral'].get('to_W', 0) == 0
        # S-bound: u(F_cons, accepted M8HI) / d_lo
        b = ra.bounds_of(counts_of(name)['M8HI'], c['d_lo'])
        assert b['S_bound']['pct'] == fx['S_bound_pct_up'] and close(b['S_bound']['value'], fx['S_bound'], 1e-9)
        assert b['d_lo']['pct'] == ra.pct_up(fx['d_lo_cons'])
        # the population and the spacing: M8HI only (accepted, not idle, margin8 >= 5.0 on the float32 value)
        kept, kinds, ks = ra.plant_errors(t)
        hi = set(int(i) for i in np.flatnonzero((~np.isposinf(t.margin8)) & (t.margin8.astype(np.float32) >= np.float32(5.0))))
        assert set(kept) <= hi and len(kept) == 60
        cs = sorted(int(t.counters[i]) for i in kept)
        assert all(b2 - a2 > 4 for a2, b2 in zip(cs, cs[1:]))
        # the kinds and the changed key bytes (4.1 step 3)
        changed_rows = set(int(i) for i in np.flatnonzero((ks != t.ks).any(axis=1)))
        assert changed_rows == set(kept)
        for i, kind in zip(kept, kinds):
            d = [int(x) for x in np.flatnonzero(ks[i] != t.ks[i])]
            if kind == 'one_byte':
                assert len(d) == 1 and 12 <= d[0] <= 15
            elif kind == 'one_column':
                assert d in ([12, 13], [14, 15])
            else:
                assert kind == 'both_columns' and d == [12, 13, 14, 15]
        assert Counter(kinds) == Counter({k: v['planted'] for k, v in fx['per_kind'].items()})
        # status of the planted groups before and after planting (control.json)
        assert dict(Counter(str(res.status[i]) for i in kept)) == fx['baseline_status_of_planted']
        after = ra.audit_table(t.with_ks(ks), model())
        assert dict(Counter(str(after.status[i]) for i in kept)) == fx['after']
        assert not any(str(after.status[i]) in ('V', 'D') for i in kept)
        # the planting is deterministic
        assert ra.plant_errors(t)[0] == kept
    # the pooled development row of the fixture (180 planted, 161 flagged, 19 blind)
    assert sum(cj[n]['planted'] for n in SETS) == 180 and sum(cj[n]['flagged_cons'] for n in SETS) == 161
    # FB3 (failed): planted groups that stay D (or V) fail the control; no bound is published
    lay = sections_table(35, 0, n_junk=250, rec_m8=3.0)      # the record groups are M8LO: only junk groups are planted
    base_t = lay.table()
    X = synth_record_blocks(0, 60)[0][1]
    assert len(set(X)) >= 8
    t2 = craft_leaves_D(base_t, X)
    base_res = ra.audit_table(t2, model())
    ctl = ra.planted_control(t2, model(), base_res)
    assert ctl['status'] == 'failed' and 30 <= ctl['planted'] <= 60 and ctl['left_VD'] >= 1
    out = evaluate(t2)
    tr = out.truth
    assert tr['reasons'] == ['planted_control_failed'] and tr['measured'] is False and tr['tier'] == 'not measured'
    assert tr['control']['status'] == 'failed' and tr['control']['left_VD'] == ctl['left_VD']
    assert all(v is None for v in tr['bounds'].values()) and tr['rr_result'] == 'RR0'
    assert tr['fb_statement'] == ('The audit failed its own planted-error control at %d kHz (%d of %d planted groups left '
                                  'CRC-verified or dictionary-confirmed); its output is withheld and role-1 key bytes '
                                  '12-15 were not measured on this capture.' % (KHZ, ctl['left_VD'], ctl['planted']))
    # the negative case: the same table without the crafted tails passes the control
    ok = ra.planted_control(base_t, model(), ra.audit_table(base_t, model()))
    assert ok['status'] == 'passed' and ok['left_VD'] == 0
    # FB3 (incomplete): fewer than 30 groups can be kept
    lay = sections_table(30, 0, n_junk=25, rec_m8=3.0)
    small = lay.table()
    kept, kinds, ks = ra.plant_errors(small)
    assert kinds is None and ks is None and 1 <= len(kept) < 30
    tr = evaluate(small).truth
    assert tr['reasons'] == ['planted_control_incomplete'] and tr['measured'] is False
    assert tr['control']['status'] == 'incomplete' and tr['control']['planted'] == len(kept)
    assert tr['fb_statement'] == ('The planted-error control could not be completed at %d kHz (%d planted groups placed, at '
                                  'least 30 required); its output is withheld and role-1 key bytes 12-15 were not measured '
                                  'on this capture.' % (KHZ, len(kept)))
    assert all(v is None for v in tr['bounds'].values())
    # a planted control that passes publishes the bounds (negative of the two refusals above)
    tr = evaluate(sections_table(35, 0, n_junk=250).table()).truth
    assert tr['control']['status'] == 'passed' and tr['measured'] is True and tr['bounds']['H_g'] is not None
    # the tier-not-measured exit: a passing control but fewer than 59 checked groups
    lay = sections_table(35, 0, n_junk=300, rec_m8=3.0)
    tr = evaluate(lay.table()).truth
    assert tr['control']['status'] == 'passed' and tr['reasons'] == ['tier_not_measured'] and tr['measured'] is False
    assert tr['tier'] == 'not measured' and tr['bounds']['H_g'] is None and tr['coverage']['audit'] is None


# ----------------------------------------------------------------------------------------------------------------
# TS10: regression against the status fixtures and the table of 7.1
# ----------------------------------------------------------------------------------------------------------------
def test_TS10():
    rows = truth_rows()
    for name in SETS:
        t, parsed, res = audited(name)
        text = ra.status_csv_text(res)
        ref = (FIX / ('status_%s.csv' % name)).read_text()
        assert text.splitlines()[0] == ','.join(ra.STATUS_COLUMNS)
        assert text == ref, name                  # all columns, repair_gain after %.3f, byte for byte
        assert len(text.splitlines()) - 1 == len(t)
        cnt = counts_of(name)
        want = rows[name]['counts']
        assert cnt == want, name
        assert ra.tier_of(cnt['M8HI']['n_crc'], cnt['M8HI']['accepted']) == rows[name]['tier']
        # bounds and coverage of the fixture row: printed percentages exactly, values to 1e-12 relative
        b = ra.bounds_of(cnt['M8HI'], control_of(name)['d_lo'])
        for k, v in rows[name]['bounds'].items():
            assert vp_equal(b[k], v), (name, k, b[k], v)
        cov = ra.coverage_of(cnt['M8HI'])
        assert vp_equal(cov['audit'], rows[name]['coverage']['audit'])
        assert vp_equal(cov['dictionary_extended'], rows[name]['coverage']['dictionary_extended'])
        sh = ra.shares_of(cnt['M8HI'])
        assert vp_equal(sh['D'], rows[name]['shares']['D']) and vp_equal(sh['Uc'], rows[name]['shares']['Uc'])
        assert ra.exposure_of(res) == rows[name]['exposure']
    # the numbers of 7.1 and the three regression targets, spelled out
    hi = counts_of('dec4merged')['M8HI']
    lo = counts_of('dec4merged')['M8LO']
    assert hi['accepted'] + lo['accepted'] == 506
    assert (hi['accepted'], hi['V'], hi['D'], hi['Uc'], hi['N'], hi['n_crc'], hi['N_c'], hi['x_c']) == (
        495, 290, 108, 3, 94, 293, 78, 2)
    assert ra.bounds_of(hi, None)['H_g']['pct'] == 2.63 and ra.bounds_of(hi, None)['H_c']['pct'] == 7.86
    assert ra.coverage_of(hi)['audit']['pct'] == 59.2
    assert ra.bounds_of(counts_of('dev0448')['M8HI'], None)['H_g']['pct'] == 1.07
    assert ra.bounds_of(counts_of('dev1246')['M8HI'], None)['H_g']['pct'] == 0.86
    # the self-test of the entry point regenerates the same rows
    st = ra.selftest(FIX, model())
    assert st['ok'] is True and all(all(c.values()) for c in st['sets'].values()), st
    # every printed csv field of a W group follows the column format (gain with three decimals)
    for r in ra.parse_status_csv((FIX / 'status_dev1246.csv').read_text()):
        if r['status'] == 'W':
            assert len(r['repair_gain'].split('.')[1]) == 3


# ----------------------------------------------------------------------------------------------------------------
# TS11: the idle row
# ----------------------------------------------------------------------------------------------------------------
def test_TS11():
    lay, t, res, clusters, RF, RG = ts5_world()
    a1, e2 = lay.names['A1'], lay.names['E2']
    # idle is evaluated first: an idle group owning blocks fully inside a crc_ok record is I, never V; an idle group whose
    # block equals a seed is I, never D
    assert str(res.status[a1]) == 'I' and str(res.status[e2]) == 'I'
    cs = ra.count_strata(res)
    assert cs['I'] == {'accepted': 2}                     # counts only: no bound, no V/F fields
    assert lay.counter('A1') in [int(t.counters[i]) for i in np.flatnonzero(t.idle())]
    # in no stratum: M8HI + M8LO + I = accepted, and the idle groups are in neither M8 stratum
    strata = t.stratum_names()
    assert strata[a1] == 'I' and strata[e2] == 'I'
    assert cs['M8HI']['accepted'] + cs['M8LO']['accepted'] + cs['I']['accepted'] == len(t)
    assert not t.m8hi()[a1] and not t.m8lo()[a1]
    # M8-usable (1.2) = M8HI + I
    usable = t.m8hi() | t.idle()
    assert int(usable.sum()) == cs['M8HI']['accepted'] + cs['I']['accepted']
    # never planted: with the idle groups among 300 M8HI candidates, no idle counter is in the planted list
    lay2 = sections_table(35, 0, n_junk=250, extra_groups=[('idle%d' % i, JUNK, JUNK, JUNK, float('inf')) for i in range(40)])
    t2 = lay2.table()
    kept, kinds, ks = ra.plant_errors(t2)
    assert not any(np.isposinf(t2.margin8[i]) for i in kept) and 30 <= len(kept) <= 60
    assert set(int(t2.counters[i]) for i in kept).isdisjoint(set(lay2.counter('idle%d' % i) for i in range(40)))
    # excluded from every bound: adding idle groups changes none of the M8HI counts or bounds
    base = sections_table(35, 0, n_junk=250).table()
    rb, r2 = ra.audit_table(base, model()), ra.audit_table(t2, model())
    c_base, c_2 = ra.count_strata(rb), ra.count_strata(r2)
    assert c_base['M8HI'] == c_2['M8HI'] and c_2['I']['accepted'] == 40
    # an idle group in a failing record is not a suspect (never W, Uc or U) and does not enter F
    rec = distinct_real_records(1)[0][0]
    L2 = Layout(base=3000)
    rec_groups(rec, 'J', L2, err_group1={12: 0x5A})
    L2.items[L2.names['J0']] = (L2.items[L2.names['J0']][0], float('inf'), {})
    tj = L2.table()
    rj = run_audit_table(tj)
    assert str(rj.status[L2.names['J0']]) == 'I' and str(rj.status[L2.names['J1']]) == 'W'
    assert str(rj.status[L2.names['J2']]) == 'Uc'
    cj_ = ra.count_strata(rj)
    assert cj_['I']['accepted'] == 1 and cj_['M8HI']['W'] == 1 and cj_['M8HI']['Uc'] == 1
    # the idle margin is printed as inf in the status csv, stratum I
    rows = ra.parse_status_csv(ra.status_csv_text(rj))
    j0 = [r for r in rows if r['counter'] == str(L2.counter('J0'))][0]
    assert j0['stratum'] == 'I' and j0['margin8'] == 'inf' and j0['status'] == 'I'
    # a table without idle groups has an empty I row
    assert counts_of('dev1246')['I'] == {'accepted': 0} and truth_rows()['dev1246']['counts']['I'] == {'accepted': 0}


# ----------------------------------------------------------------------------------------------------------------
# block trees in the formats of ANALYSIS-SPEC 6.2 (DRY-1): keys npz, units npz, sidecar, groups csv, report.json, block
# manifest, block.json and session-manifest.json, built under a temporary directory from the Dec-4 merged fixtures
# ----------------------------------------------------------------------------------------------------------------
import group_key_audit as gka  # noqa: E402  (pinned module, imported only by the tests for MODE_POSITIONS)

MP = np.array(gka.MODE_POSITIONS)


@lru_cache(maxsize=None)
def dec4_source():
    keys = list(csv.DictReader(open(FIX / 'keys_dec4merged.csv', newline='')))
    inputs = {int(r['counter']): r for r in csv.DictReader(open(FIX / 'inputs_dec4merged.csv', newline=''))}
    modes = {int(r['counter']): bytes.fromhex(r['modes_hex']) for r in csv.DictReader(open(FIX / 'modes_dec4merged.csv',
                                                                                         newline=''))}
    n = len(keys)
    k = {
        'counters': np.array([int(r['counter']) for r in keys], np.uint32),
        'ks': np.array([np.frombuffer(bytes.fromhex(r['ks_hex']), np.uint8) for r in keys], np.uint8),
        'accepted': np.array([r['accepted'] == '1' for r in keys], bool),
        'margin5': np.array([float(r['margin5']) for r in keys], np.float32),
        'margin8': np.array([float(r['margin8']) for r in keys], np.float32),
        'choice': np.array([int(r['choice']) for r in keys], np.int16),
        'alt_choice': np.array([int(r['alt_choice']) for r in keys], np.int16),
        'rescue': np.array([int(r['rescue']) for r in keys], np.uint8),
        't_complete_ns': np.array([(ra.group_time_ms(int(r['counter']), ra.EXPECTED_CONSTANTS) + 3700) * 1000000
                                   for r in keys], np.int64),
        'prev_used': np.zeros(n, bool),
    }
    mixed = np.array([int(r['mixed_rx']) for r in keys], np.uint8)
    uc, up, ud = [], [], []
    for r in keys:
        c = int(r['counter'])
        if r['accepted'] != '1':
            continue
        inp = inputs[c]
        for p in range(3):
            du = np.zeros(716, np.uint8)
            du[698:714] = np.frombuffer(bytes.fromhex(inp['tail%d_hex' % p]), np.uint8)
            du[MP] = np.frombuffer(modes[c][20 * p:20 * p + 20], np.uint8)
            uc.append(c)
            up.append(p)
            ud.append(du)
    u = {'counters': np.array(uc, np.int64), 'phases': np.array(up, np.uint8), 'du': np.array(ud, np.uint8),
         'held': np.ones(len(uc), bool), 'in_time': np.ones(len(uc), bool)}
    return {'keys': k, 'mixed': mixed, 'units': u}


def copy_part(d):
    return {k: v.copy() for k, v in d.items()}


def sha_of(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def utc_text(ms):
    import datetime as dt
    return dt.datetime.fromtimestamp(ms / 1000.0, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


class BlockSpec:
    """The content of one block (a slice of the Dec-4 source by counter range) and its tamper knobs."""

    def __init__(self, block_id, lo=None, hi=None, freqs=(KHZ,), start=None, end=None, offset=0):
        self.block_id = block_id
        src = dec4_source()
        kc = src['keys']['counters'].astype(np.int64)
        sel = np.ones(len(kc), bool)
        if lo is not None:
            sel &= kc >= lo
        if hi is not None:
            sel &= kc < hi
        self.keys = {k: v[sel].copy() for k, v in src['keys'].items()}
        self.mixed = src['mixed'][sel].copy()
        uc = src['units']['counters']
        usel = np.ones(len(uc), bool)
        if lo is not None:
            usel &= uc >= lo
        if hi is not None:
            usel &= uc < hi
        self.units = {k: v[usel].copy() for k, v in src['units'].items()}
        if offset:
            self.keys['counters'] = (self.keys['counters'].astype(np.int64) + offset).astype(np.uint32)
            self.units['counters'] = self.units['counters'] + offset
        self.freqs = tuple(freqs)
        self.listed = tuple(freqs)
        kmin, kmax = int(self.keys['counters'].min()), int(self.keys['counters'].max())
        self.start_utc = start or utc_text(ra.group_time_ms(kmin, ra.EXPECTED_CONSTANTS) - 120000)
        self.end_utc = end or utc_text(ra.group_time_ms(kmax, ra.EXPECTED_CONSTANTS) + 120000)
        self.report_extra = {}
        self.entry_extra = {}
        self.groups_drop = ()
        self.groups_override = {}
        self.sidecar_override = {}
        self.write_labels = None
        self.group_windows = None               # {counter: (window_ms, edge)}: the groups csv then holds window_ms and edge
        self.constants = dict(ra.EXPECTED_CONSTANTS)
        self.pins = None
        self.spec_sha = SPEC_SHA
        self.drop_keys_fields = ()
        self.units_drop = []

    def freq_files(self, khz, out):
        """Write the files of one frequency under out/<block_id> and return the outputs dict."""
        d = out / self.block_id
        d.mkdir(parents=True, exist_ok=True)
        kd = {k: v for k, v in self.keys.items() if k not in self.drop_keys_fields}
        np.savez(d / ('keys_%d.npz' % khz), **kd)
        u = copy_part(self.units)
        if self.units_drop:
            keep = np.ones(len(u['counters']), bool)
            for c, p in self.units_drop:
                keep &= ~((u['counters'] == c) & (u['phases'] == p))
            u = {k: v[keep] for k, v in u.items()}
        np.savez(d / ('units_%d.npz' % khz), **u)
        side = {'frequency_khz': khz, 'cutoff': {'base': ra.EXPECTED_CONSTANTS['T_REF_MS'], 'D_MS': 4000, 'LAMBDA_MS': 0},
                'npz_sha256': sha_of(d / ('units_%d.npz' % khz)), 'cells': {}, 'manifest_commit': '0' * 40,
                'spec_sha256': self.spec_sha}
        side.update(self.sidecar_override)
        (d / ('units_%d.json' % khz)).write_text(json.dumps(side, sort_keys=True, indent=1) + '\n')
        cols = ['counter', 'prov', 'margin5', 'margin8', 'choice', 'accepted', 'alt_choice', 'rescue', 'mixed_rx']
        if self.group_windows is not None:
            cols += ['window_ms', 'edge']
        cols = [c for c in cols if c not in self.groups_drop]
        with open(d / ('groups_%d.csv' % khz), 'w', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(cols)
            k = self.keys
            for i in range(len(k['counters'])):
                row = {'counter': int(k['counters'][i]), 'prov': 'idle' if np.isposinf(k['margin8'][i]) else 'solver',
                       'margin5': repr(float(k['margin5'][i])), 'margin8': repr(float(k['margin8'][i])),
                       'choice': int(k['choice'][i]), 'accepted': int(k['accepted'][i]),
                       'alt_choice': int(k['alt_choice'][i]), 'rescue': int(k['rescue'][i]),
                       'mixed_rx': int(self.mixed[i])}
                if self.group_windows is not None:
                    wm, edge = self.group_windows.get(int(k['counters'][i]), (0, False))
                    row.update({'window_ms': int(wm), 'edge': int(bool(edge))})
                row.update(self.groups_override.get(int(k['counters'][i]), {}))
                w.writerow([row[c] for c in cols])
        if self.write_labels is not None:
            (d / ('labels_%d.json' % khz)).write_text(json.dumps(self.write_labels))
        names = ['keys_%d.npz' % khz, 'units_%d.npz' % khz, 'units_%d.json' % khz, 'groups_%d.csv' % khz]
        return {n: sha_of(d / n) for n in names}


class Tree:
    """A session: blocks written under out/, committed block manifests under blocks/, the session manifest."""

    def __init__(self, tmp, specs, pins=True):
        self.tmp = Path(tmp)
        self.specs = list(specs)
        self.out = self.tmp / 'out'
        self.blocks_dir = self.tmp / 'blocks'
        self.session = self.tmp / 'session-manifest.json'
        self.results = self.tmp / 'role1'
        self.pins = pins
        self.write()

    def write(self):
        for d in (self.out, self.blocks_dir):
            if d.exists():
                shutil.rmtree(d)
        entries = []
        for sp in self.specs:
            manifest = {'manifest_version': 1, 'block_id': sp.block_id, 'start_utc': sp.start_utc, 'end_utc': sp.end_utc,
                        'frequencies_khz': list(sp.listed), 'cells': []}
            bdir = self.blocks_dir / sp.block_id
            bdir.mkdir(parents=True)
            (bdir / 'manifest.json').write_text(json.dumps(manifest, sort_keys=True, indent=1) + '\n')
            freqs = {}
            for khz in sp.freqs:
                outputs = sp.freq_files(khz, self.out)
                e = {'valid': True, 'reasons': [], 'partial': False, 'stage': 'done', 'outputs': outputs, 'checks': {},
                     'totals': {}}
                e.update(sp.entry_extra.get(khz, {}))
                freqs[str(khz)] = e
            report = {'spec_sha256': sp.spec_sha, 'constants': sp.constants, 'frequencies': freqs, 'canary': {},
                      'pins': sp.pins if sp.pins is not None else {'hard_pins': dict(ra.HARD_PINS), 'info_only': {}}}
            report.update(sp.report_extra)
            (self.out / sp.block_id / 'report.json').write_text(json.dumps(report, sort_keys=True, indent=1) + '\n')
            (self.out / sp.block_id / 'block.json').write_text(json.dumps({'manifest': manifest}, sort_keys=True))
            entries.append({'block_id': sp.block_id, 'manifest_sha256': sha_of(bdir / 'manifest.json'),
                            'report_sha256': sha_of(self.out / sp.block_id / 'report.json')})
        self.manifest = {'version': 1, 'spec_sha256': SPEC_SHA, 'blocks': entries}
        self.session.write_text(json.dumps(self.manifest, sort_keys=True, indent=1) + '\n')

    def rehash_session(self):
        """Recompute the hashes of session-manifest.json after a deliberate edit of a block manifest or report."""
        for e in self.manifest['blocks']:
            e['manifest_sha256'] = sha_of(self.blocks_dir / e['block_id'] / 'manifest.json')
            e['report_sha256'] = sha_of(self.out / e['block_id'] / 'report.json')
        self.session.write_text(json.dumps(self.manifest, sort_keys=True, indent=1) + '\n')

    def run(self, jobs=1, run_codec=False, interpreter=None, root=None, traced_sha=None, **kw):
        if self.results.exists():
            shutil.rmtree(self.results)
        g_root, g_sha = good_root()
        return ra.run_audit(self.session, self.out, self.results, jobs=jobs, root=root if root is not None else g_root,
                            blocks_dir=self.blocks_dir, interpreter=interpreter or dict(PINNED),
                            traced_sha=traced_sha if traced_sha is not None else g_sha, run_codec=run_codec, **kw)

    def truth(self, khz=KHZ):
        return json.loads((self.results / ('role1_truth_%d.json' % khz)).read_text())

    def refusal(self):
        return json.loads((self.results / 'role1_refusal.json').read_text())

    def outputs(self):
        return sorted(p.name for p in self.results.iterdir())


@pytest.fixture(scope='module')
def base_tree(tmp_path_factory):
    tr = Tree(tmp_path_factory.mktemp('dry1'), [BlockSpec('B-20261212-0')])
    rc = tr.run()
    assert rc == 0
    return tr


def test_dry_smoke(base_tree):
    tr = base_tree.truth()
    assert tr['measured'] is True and tr['counts']['M8HI']['accepted'] == 495, tr['counts']['M8HI']


# ----------------------------------------------------------------------------------------------------------------
# TS12: rescue rule LA and the keys fields of D3-1
# ----------------------------------------------------------------------------------------------------------------
def spec_for(block_id='B-20261212-0', **kw):
    return BlockSpec(block_id, **kw)


def set_key_row(spec, counter, **fields):
    i = int(np.flatnonzero(spec.keys['counters'] == counter)[0])
    for k, v in fields.items():
        spec.keys[k][i] = v
    return i


def test_TS12(tmp_path):
    rc = J('rescue_cases.json')
    # the rule on the float32 value of margin5: 4.9999995 gives 0, 5.0 gives 1, the float64 literal 4.9999999 gives 1
    assert np.float32(rc['float32_below_5']) < np.float32(5.0) <= np.float32(rc['float32_above_5'])
    for case in rc['cases']:
        got = int(ra.rescue_rule(case['choice'], case['alt_choice'], np.float32(case['margin5']))[()])
        assert got == case['expected_rescue'], case['name']
    by_name = {c['name']: c for c in rc['cases']}
    assert int(ra.rescue_rule(-1, 3, np.float32(by_name['rescue_float64_literal_rounds_up']['margin5']))) == 1
    assert float(np.float32(4.9999999)) == 5.0 and 4.9999999 < 5.0
    assert int(ra.rescue_rule(-1, 3, np.float32(4.999999523162842))) == 0
    assert int(ra.rescue_rule(-1, 1, np.float32(5.0))) == 1
    # choice 0 is never a rescue even with alt_choice >= 1 and a high margin; alt_choice -1 is not a rescue
    assert int(ra.rescue_rule(0, 2, np.float32(9.0))) == 0 and int(ra.rescue_rule(-1, -1, np.float32(9.5))) == 0
    arr = ra.rescue_rule(np.array([-1, -1, 0, -1], np.int16), np.array([2, 1, 2, 0], np.int16),
                         np.array([7.25, 4.9999999, 9.0, 8.0], np.float64))
    assert arr.tolist() == [1, 1, 0, 0]
    # real Dec-4 rows: 0 rescues, 4 rows with choice -1 (none accepted), alt_choice 3 on one of them with margin5 0.0438
    real = rc['real_dec4merged']
    src = dec4_source()['keys']
    assert int(ra.rescue_rule(src['choice'], src['alt_choice'], src['margin5']).sum()) == real['rescue_count'] == 0
    assert int((src['choice'] == -1).sum()) == 4 and int(src['accepted'][src['choice'] == -1].sum()) == 0
    # ---- through the reader of 3.1: a rescue row goes to `rescue` and to no stratum and is never audited
    sp = spec_for()
    r1 = set_key_row(sp, 44406142, alt_choice=2, margin5=7.25, rescue=1)
    r2 = set_key_row(sp, 44406809, alt_choice=3, margin5=np.float32(4.9999999), rescue=1)
    set_key_row(sp, 44407245, alt_choice=3, margin5=np.float32(4.999999523162842), rescue=0)
    tr = Tree(tmp_path / 'resc', [sp])
    assert tr.run() == 0
    t = tr.truth()
    assert t['measured'] is True and t['rescue']['count'] == 2
    assert [e['counter'] for e in t['rescue']['list']] == [44406142, 44406809]
    assert t['rescue']['list'][0] == {'accepted': False, 'alt_choice': 2, 'choice': -1, 'counter': 44406142,
                                      'margin5': 7.25, 'margin8': t['rescue']['list'][0]['margin8']}
    assert t['rescue']['list'][1]['margin5'] == 5.0 and t['rescue']['list'][1]['alt_choice'] == 3
    assert [e['counter'] for e in t['rescue']['choice_minus1']] == [44406142, 44406809, 44407005, 44407245]
    assert t['anomalies'] == []                                  # the stored field equals the rule
    assert t['counts']['M8HI']['accepted'] + t['counts']['M8LO']['accepted'] == 506     # in no stratum, never audited
    rows = ra.parse_status_csv((tr.results / ('status_%d.csv' % KHZ)).read_text())
    assert not {'44406142', '44406809', '44407005', '44407245'} & set(r['counter'] for r in rows)
    # a stored rescue that differs from the recomputed rule: anomaly rescue_field_mismatch, the stored field is the count
    sp = spec_for()
    set_key_row(sp, 44406093, rescue=1)
    tr = Tree(tmp_path / 'mism', [sp])
    assert tr.run() == 0
    t = tr.truth()
    assert t['measured'] is True and t['anomalies'] == [{'counters': [44406093], 'name': 'rescue_field_mismatch'}]
    assert t['rescue']['count'] == 1 and [e['counter'] for e in t['rescue']['list']] == [44406093]
    assert t['status_csv_sha256'] == base_status_sha()                    # no status changes
    # the groups column rescue disagreeing with the keys field is the same anomaly
    sp = spec_for()
    sp.groups_override[44406094] = {'rescue': 1}
    tr = Tree(tmp_path / 'mism2', [sp])
    assert tr.run() == 0 and tr.truth()['anomalies'] == [{'counters': [44406094], 'name': 'rescue_field_mismatch'}]
    # negative: the unmodified tree has no anomaly and no rescue
    t0 = base_truth_json()
    assert t0['anomalies'] == [] and t0['rescue']['count'] == 0 and t0['rescue']['list'] == []
    # ---- legacy files refuse the frequency-block (legacy_choice) and are counted nowhere
    for lf in rc['legacy_files']:
        sp = spec_for()
        c = 44406093 if lf['accepted'] else 44406142
        if lf['name'] == 'legacy_accepted_choice_minus1':
            c = 44406093
        set_key_row(sp, c, choice=lf['choice'], accepted=lf['accepted'], alt_choice=lf['alt_choice'])
        tr = Tree(tmp_path / ('leg_' + lf['name']), [sp])
        assert tr.run() == 0
        t = tr.truth()
        assert t['measured'] is False and t['reasons'] == ['B-20261212-0:legacy_choice'], lf['name']
        assert t['blocks'][0]['reasons'] == ['legacy_choice'] and t['blocks'][0]['measured'] is False
        assert t['counts']['M8HI']['accepted'] is None and t['blocks_measured'] == {'m': 1, 'n': 0}
        assert t['rescue']['count'] == 0 and lf['expected_refusal'] == 'legacy_choice'
        assert t['fb_statement'].startswith('Role-1 key bytes 12-15 were not measured on this capture at 6140 kHz')
    # a keys file without the rule-LA fields at all (a pre-D3-1 file) is a legacy file too
    sp = spec_for()
    sp.drop_keys_fields = ('choice', 'alt_choice', 'rescue')
    tr = Tree(tmp_path / 'nofields', [sp])
    assert tr.run() == 0 and tr.truth()['reasons'] == ['B-20261212-0:legacy_choice']
    # the real Dec-4 rows give 0 rescues and the frequency is measured (the negative of the three refusals above)
    assert base_truth_json()['measured'] is True


@lru_cache(maxsize=None)
def _base_cached():
    import atexit
    import tempfile
    d = Path(tempfile.mkdtemp(prefix='role1base_'))
    atexit.register(shutil.rmtree, d, True)
    tr = Tree(d, [BlockSpec('B-20261212-0')])
    assert tr.run() == 0
    return json.loads((tr.results / ('role1_truth_%d.json' % KHZ)).read_text())


def base_truth_json():
    return _base_cached()


def base_status_sha():
    return base_truth_json()['status_csv_sha256']


# ----------------------------------------------------------------------------------------------------------------
# TS13: pins, traced decoder, interpreter, constants (3.12)
# ----------------------------------------------------------------------------------------------------------------
HARD_PIN_PATHS = {'scripts/group_text_keys.py', 'scripts/group_key_audit.py', 'models/kcbs-text-keys-v1.npz',
                  'scripts/group_store.py', 'scripts/keyed_listen.py', 'examples/dec05/m1-capture/mode_mix.py'}


def make_root(dst):
    dst = Path(dst)
    g_root, _ = good_root()
    for rel in list(ra.HARD_PINS) + [ra.TRACED_PATH]:
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(g_root / rel, dst / rel)
    return dst


def flip_byte(path, pos=None):
    b = bytearray(Path(path).read_bytes())
    b[len(b) // 2 if pos is None else pos] ^= 0x01
    Path(path).write_bytes(bytes(b))


def tree_bytes(tr):
    """sha256 of every file under the replay output tree and the committed manifests: a refusal must touch none."""
    out = {}
    for base in (tr.out, tr.blocks_dir):
        for p in sorted(base.rglob('*')):
            if p.is_file():
                out[str(p)] = sha_of(p)
    out[str(tr.session)] = sha_of(tr.session)
    return out


def test_TS13(tmp_path):
    g_root, g_sha = good_root()
    # the table of 3.12: six hard pins (files that exist and hash to the table) and the traced decoder sha
    assert set(ra.HARD_PINS) == HARD_PIN_PATHS and len(ra.HARD_PINS) == 6
    assert ra.TRACED_SHA256 == '7d3027dbee47b36ac668b0adadbdf449086929be3055db3a0461df1b06f834ce'
    assert ra.TRACED_PATH == 'work/evs_traced/EVS_dec_traced'
    for rel, want in ra.HARD_PINS.items():
        assert sha_of(REPO / rel) == want, rel
    assert ra.HARD_PINS['models/kcbs-text-keys-v1.npz'] == ra.MODEL_SHA256 == \
        'a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321'
    # positive: nothing changed and the pinned interpreter
    assert ra.check_environment(g_root, None, g_sha, dict(PINNED)) == []
    # any single changed byte of any hard-pin file, the model included
    for i, rel in enumerate(sorted(ra.HARD_PINS)):
        r = make_root(tmp_path / ('root%d' % i))
        flip_byte(r / rel)
        assert ra.check_environment(r, None, g_sha, dict(PINNED)) == ['pin_mismatch'], rel
        flip_byte(r / rel, 0)                       # a second changed byte: still a mismatch
        assert ra.check_environment(r, None, g_sha, dict(PINNED)) == ['pin_mismatch'], rel
    r = make_root(tmp_path / 'rootmiss')
    (r / 'scripts/group_store.py').unlink()
    assert ra.check_environment(r, None, g_sha, dict(PINNED)) == ['pin_mismatch']
    # the pins of one block report: a differing hash gives pin_mismatch, equal ones do not
    good_pins = {'hard_pins': dict(ra.HARD_PINS), 'info_only': {}}
    assert ra.check_environment(g_root, None, g_sha, dict(PINNED), [good_pins, good_pins]) == []
    bad = {'hard_pins': dict(ra.HARD_PINS, **{'scripts/keyed_listen.py': '0' * 64}), 'info_only': {}}
    assert ra.check_environment(g_root, None, g_sha, dict(PINNED), [good_pins, bad]) == ['pin_mismatch']
    # a changed traced decoder: traced_decoder_changed and nothing else
    r = make_root(tmp_path / 'roottr')
    flip_byte(r / ra.TRACED_PATH)
    assert ra.check_environment(r, None, g_sha, dict(PINNED)) == ['traced_decoder_changed']
    (r / ra.TRACED_PATH).unlink()
    assert ra.check_environment(r, None, g_sha, dict(PINNED)) == ['traced_decoder_changed']
    # the interpreter: python 3.11, numpy 1.26.4 and scipy 1.13.1
    for interp in ({'python': '3.13.5', 'numpy': '1.26.4', 'scipy': '1.13.1'},
                   {'python': '3.12.1', 'numpy': '1.26.4', 'scipy': '1.13.1'},
                   {'python': '3.11.9', 'numpy': '2.5.3', 'scipy': '1.13.1'},
                   {'python': '3.11.9', 'numpy': '1.26.4', 'scipy': '1.18.1'},
                   {'python': '2.7.0', 'numpy': '1.26.4', 'scipy': '1.13.1'}):
        assert ra.check_environment(g_root, None, g_sha, interp) == ['interpreter_mismatch'], interp
    for ok in ({'python': '3.11.0', 'numpy': '1.26.4', 'scipy': '1.13.1'}, {'python': '3.11.18', 'numpy': '1.26.4',
                                                                            'scipy': '1.13.1'}):
        assert ra.check_environment(g_root, None, g_sha, ok) == []
    assert ra.interpreter_ok(dict(PINNED)) and not ra.interpreter_ok({'python': 'x', 'numpy': '1', 'scipy': '1'})
    # all three at once, in the order of 3.12
    r = make_root(tmp_path / 'rootall')
    flip_byte(r / 'scripts/group_store.py')
    flip_byte(r / ra.TRACED_PATH)
    assert ra.check_environment(r, None, g_sha, {'python': '3.13.0', 'numpy': '1', 'scipy': '1'}) == [
        'pin_mismatch', 'traced_decoder_changed', 'interpreter_mismatch']
    # this interpreter is not the pinned one (the tests run under whatever pytest runs under)
    cur = ra.current_interpreter()
    assert set(cur) == {'python', 'numpy', 'scipy'} and ra.interpreter_ok(cur) == (
        cur['python'].startswith('3.11.') and cur['numpy'] == '1.26.4' and cur['scipy'] == '1.13.1')
    # ---- the entry point: exit 2 and role1_refusal.json, no other output, no block touched
    spec = BlockSpec('B-20261212-0')
    tr = Tree(tmp_path / 'ep', [spec])
    before = tree_bytes(tr)
    cases = []
    r1 = make_root(tmp_path / 'ep_pin')
    flip_byte(r1 / 'scripts/group_text_keys.py')
    cases.append((dict(root=r1), ['pin_mismatch']))
    r2 = make_root(tmp_path / 'ep_tr')
    flip_byte(r2 / ra.TRACED_PATH)
    cases.append((dict(root=r2, traced_sha=g_sha), ['traced_decoder_changed']))
    cases.append((dict(interpreter={'python': '3.13.5', 'numpy': '2.5.3', 'scipy': '1.18.1'}), ['interpreter_mismatch']))
    cases.append((dict(root=r1, interpreter={'python': '3.13.5', 'numpy': '2.5.3', 'scipy': '1.18.1'}),
                  ['pin_mismatch', 'interpreter_mismatch']))
    for kw, reasons in cases:
        kw.setdefault('traced_sha', g_sha)
        assert tr.run(**kw) == 2, reasons
        assert tr.refusal() == {'reasons': reasons}
        assert tr.outputs() == ['role1_refusal.json']
        assert tree_bytes(tr) == before                  # no report.json touched, no block invalidated
    raw = (tr.results / 'role1_refusal.json').read_bytes()
    assert raw.isascii() and raw.endswith(b'\n') and json.loads(raw) == {'reasons': reasons}
    # the unchanged root and interpreter run (the negative of the four cases above)
    assert tr.run() == 0 and 'role1_refusal.json' not in tr.outputs()
    # a pin of one block report that differs from the table
    spec = BlockSpec('B-20261212-0')
    spec.pins = bad
    tr = Tree(tmp_path / 'ep_reppin', [spec])
    assert tr.run() == 2 and tr.refusal() == {'reasons': ['pin_mismatch']} and tr.outputs() == ['role1_refusal.json']
    # constants: unequal to the values of 3.1, or unequal across blocks
    assert ra.accept_margin_of_module() == 5.0 and ra.EXPECTED_CONSTANTS == {
        'T_REF_MS': 1795934381232, 'C_REF': 44000000, 'W_MS': 300000, 'D_MS': 4000, 'LAMBDA_MS': 0, 'ACCEPT_MARGIN': 5.0}
    for k, v in (('ACCEPT_MARGIN', 4.0), ('T_REF_MS', 1795934381233), ('C_REF', 44000001), ('W_MS', 60000),
                 ('D_MS', 5000), ('LAMBDA_MS', 1)):
        spec = BlockSpec('B-20261212-0')
        spec.constants[k] = v
        tr = Tree(tmp_path / ('const_' + k), [spec])
        assert tr.run() == 2 and tr.refusal() == {'reasons': ['constants_mismatch']}, k
        assert tr.outputs() == ['role1_refusal.json']
    spec = BlockSpec('B-20261212-0')
    del spec.constants['ACCEPT_MARGIN']
    tr = Tree(tmp_path / 'const_missing', [spec])
    assert tr.run() == 2 and tr.refusal() == {'reasons': ['constants_mismatch']}
    a, b = BlockSpec('B-20261212-0', hi=44406700), BlockSpec('B-20261213-0', lo=44406700)
    b.constants['W_MS'] = 600000
    tr = Tree(tmp_path / 'const_blocks', [a, b])
    assert tr.run() == 2 and tr.refusal() == {'reasons': ['constants_mismatch']}
    # the refusal of two blocks whose constants differ names the difference across blocks (the second block is the one that
    # differs from the first, which equals the values of 3.1), not a difference from the values of 3.1
    with pytest.raises(ra.Refusal) as ei:
        ra.load_session(tr.session, tr.out, tr.blocks_dir)
    assert ei.value.reasons == ['constants_mismatch'] and ei.value.run_level is True
    assert ei.value.detail == {'block': 'B-20261213-0', 'what': 'constants differ across blocks'}
    # a single block that differs from the values of 3.1 names its constants instead
    one = BlockSpec('B-20261212-0')
    one.constants['W_MS'] = 600000
    tr1 = Tree(tmp_path / 'const_one', [one])
    with pytest.raises(ra.Refusal) as ei:
        ra.load_session(tr1.session, tr1.out, tr1.blocks_dir)
    assert ei.value.detail['block'] == 'B-20261212-0' and ei.value.detail['constants'] == dict(
        ra.EXPECTED_CONSTANTS, W_MS=600000) and 'what' not in ei.value.detail
    # ACCEPT_MARGIN of the reports must equal the one the pinned module holds (and 5.0): a module that holds another value
    # refuses a report that states the value of 3.1
    ok_tree = Tree(tmp_path / 'const_margin', [BlockSpec('B-20261212-0')])
    saved = ra.accept_margin_of_module
    try:
        ra.accept_margin_of_module = lambda: 4.0
        with pytest.raises(ra.Refusal) as ei:
            ra.load_session(ok_tree.session, ok_tree.out, ok_tree.blocks_dir)
        assert ei.value.reasons == ['constants_mismatch'] and ei.value.detail['what'] == 'ACCEPT_MARGIN'
    finally:
        ra.accept_margin_of_module = saved
    assert ra.load_session(ok_tree.session, ok_tree.out, ok_tree.blocks_dir).constants == ra.EXPECTED_CONSTANTS
    # the same two blocks with equal constants are not refused
    a, b = BlockSpec('B-20261212-0', hi=44406700), BlockSpec('B-20261213-0', lo=44406700)
    tr = Tree(tmp_path / 'const_ok', [a, b])
    assert tr.run() == 0


@need_dev
def test_TS13_real_decoder():
    """With the real repository root the table holds: the six pins and the traced decoder of work/evs_traced (D)."""
    assert ra.check_environment(REPO, None, None, dict(PINNED)) == []
    assert sha_of(TRACED) == ra.TRACED_SHA256


# ----------------------------------------------------------------------------------------------------------------
# TS14: session-manifest.json and per-block validity (D3-3)
# ----------------------------------------------------------------------------------------------------------------
CUT = 44406700


def two_blocks(freqs=(KHZ,)):
    return (BlockSpec('B-20261212-0', hi=CUT, freqs=freqs), BlockSpec('B-20261213-0', lo=CUT, freqs=freqs))


def refused(tr, reasons, **kw):
    assert tr.run(**kw) == 2
    assert tr.refusal() == {'reasons': reasons}
    assert tr.outputs() == ['role1_refusal.json']


def test_TS14(tmp_path):
    # ---- run-level refusals (exit 2)
    # a block directory that is not in session-manifest.json
    tr = Tree(tmp_path / 'ex', [BlockSpec('B-20261212-0')])
    assert tr.run() == 0                                    # the negative: the tree as written is fine
    (tr.out / 'B-20261299-0').mkdir()
    (tr.out / 'B-20261299-0' / 'report.json').write_text('{}')
    refused(tr, ['block_not_in_manifest'])
    shutil.rmtree(tr.out / 'B-20261299-0')
    (tr.out / 'notes.txt').write_text('a plain file is not a block directory')
    assert tr.run() == 0
    # a block manifest that does not hash to manifest_sha256, a block.json that differs, a report that does not hash,
    # a report with another spec sha256
    for what in ('manifest_hash', 'block_json', 'report_hash', 'report_spec', 'manifest_missing', 'report_missing'):
        tr = Tree(tmp_path / ('mm_' + what), [BlockSpec('B-20261212-0')])
        bd = tr.blocks_dir / 'B-20261212-0' / 'manifest.json'
        rd = tr.out / 'B-20261212-0' / 'report.json'
        if what == 'manifest_hash':
            bd.write_text(bd.read_text() + ' ')
        elif what == 'block_json':
            (tr.out / 'B-20261212-0' / 'block.json').write_text(json.dumps({'manifest': {'block_id': 'x'}}))
        elif what == 'report_hash':
            rd.write_text(rd.read_text() + ' ')
        elif what == 'report_spec':
            rep = json.loads(rd.read_text())
            rep['spec_sha256'] = 'f' * 64
            rd.write_text(json.dumps(rep, sort_keys=True, indent=1) + '\n')
            tr.rehash_session()
        elif what == 'manifest_missing':
            bd.unlink()
        else:
            rd.unlink()
        refused(tr, ['manifest_mismatch'])
    # keys, units, sidecar hash checks: a file changed after report.json was written; a units file that does not hash to
    # the npz_sha256 of its sidecar; a sidecar of another frequency or with D_MS or LAMBDA_MS changed
    for what in ('keys', 'units', 'sidecar_sha', 'sidecar_freq', 'sidecar_D', 'sidecar_L', 'sidecar_missing'):
        sp = BlockSpec('B-20261212-0')
        if what == 'sidecar_sha':
            sp.sidecar_override = {'npz_sha256': '0' * 64}
        elif what == 'sidecar_freq':
            sp.sidecar_override = {'frequency_khz': 6155}
        elif what == 'sidecar_D':
            sp.sidecar_override = {'cutoff': {'base': 1, 'D_MS': 5000, 'LAMBDA_MS': 0}}
        elif what == 'sidecar_L':
            sp.sidecar_override = {'cutoff': {'base': 1, 'D_MS': 4000, 'LAMBDA_MS': 100}}
        tr = Tree(tmp_path / ('hash_' + what), [sp])
        d = tr.out / 'B-20261212-0'
        if what == 'keys':
            flip_byte(d / ('keys_%d.npz' % KHZ))
        elif what == 'units':
            flip_byte(d / ('units_%d.npz' % KHZ))
        elif what == 'sidecar_missing':
            (d / ('units_%d.json' % KHZ)).unlink()
        refused(tr, ['manifest_mismatch'])
    # a frequency in report.json that the block manifest does not list
    sp = BlockSpec('B-20261212-0', freqs=(KHZ, 6155))
    sp.listed = (KHZ,)
    tr = Tree(tmp_path / 'notlisted', [sp])
    refused(tr, ['block_not_in_manifest'])
    sp = BlockSpec('B-20261212-0', freqs=(KHZ, 6155))               # the negative: both listed
    tr = Tree(tmp_path / 'listed', [sp])
    assert tr.run() == 0 and set(tr.outputs()) >= {'role1_truth_6140.json', 'role1_truth_6155.json'}
    # session-manifest.json missing or malformed
    tr = Tree(tmp_path / 'sm', [BlockSpec('B-20261212-0')])
    good = tr.session.read_text()
    tr.session.unlink()
    refused(tr, ['session_manifest_missing'])
    good_obj = json.loads(good)
    bad_forms = [b'not json', json.dumps([1]).encode(), json.dumps(dict(good_obj, version=2)).encode(),
                 json.dumps(dict(good_obj, blocks=[])).encode(),
                 json.dumps({k: v for k, v in good_obj.items() if k != 'spec_sha256'}).encode(),
                 json.dumps(dict(good_obj, blocks=good_obj['blocks'] * 2)).encode(),
                 json.dumps(dict(good_obj, blocks=[{'block_id': 'B-20261212-0'}])).encode()]
    for raw in bad_forms:
        tr.session.write_bytes(raw)
        refused(tr, ['session_manifest_malformed'])
    tr.session.write_text(good)
    assert tr.run() == 0
    # a second report of a block is never read: an attempt-2 report in the block directory changes nothing
    sp = BlockSpec('B-20261212-0')
    tr = Tree(tmp_path / 'second', [sp])
    assert tr.run() == 0
    before = tr.truth()
    rep = json.loads((tr.out / 'B-20261212-0' / 'report.json').read_text())
    rep['frequencies'][str(KHZ)]['valid'] = False
    (tr.out / 'B-20261212-0' / 'report-attempt2.json').write_text(json.dumps(rep))
    (tr.out / 'B-20261212-0' / 'report.attempt2.json').write_text(json.dumps(rep))
    assert tr.run() == 0 and tr.truth() == before and before['measured'] is True
    # ---- per-block validity: valid false and partial true make a frequency-block NOT MEASURED
    for field, val, reason in (('valid', False, 'valid_false'), ('partial', True, 'partial')):
        a, b = two_blocks(freqs=(KHZ, 6155))
        a.entry_extra = {KHZ: {field: val, 'reasons': ['spurious reason text of the driver']}}
        tr = Tree(tmp_path / ('val_' + field), [a, b])
        assert tr.run() == 0
        t = tr.truth()
        assert t['measured'] is True
        assert [(e['block_id'], e['measured'], e['reasons']) for e in t['blocks']] == [
            ('B-20261212-0', False, [reason]), ('B-20261213-0', True, [])]
        assert t['blocks_measured'] == {'m': 2, 'n': 1}
        # the other blocks of the frequency are pooled: the counts equal those of block b alone
        solo = Tree(tmp_path / ('solo_' + field), [BlockSpec('B-20261213-0', lo=CUT)])
        assert solo.run() == 0
        assert t['counts'] == solo.truth()['counts'] and t['status_csv_sha256'] == solo.truth()['status_csv_sha256']
        # other frequencies are unaffected: 6155 has both blocks measured
        t2 = tr.truth(6155)
        assert t2['blocks_measured'] == {'m': 2, 'n': 2} and t2['measured'] is True
        # every block is listed, with its reasons
        assert [e['block_id'] for e in t['blocks']] == ['B-20261212-0', 'B-20261213-0']
        # the text report states n of m blocks measured and lists the not measured block with its reason
        txt = (tr.results / ('role1_report_%d.txt' % KHZ)).read_text()
        assert '1 of 2 blocks measured' in txt and reason in txt
    # all blocks of a frequency out gives FB2 with the block table
    a, b = two_blocks()
    a.entry_extra = {KHZ: {'valid': False}}
    b.entry_extra = {KHZ: {'partial': True}}
    tr = Tree(tmp_path / 'allout', [a, b])
    assert tr.run() == 0
    t = tr.truth()
    assert t['measured'] is False and t['tier'] == 'not measured' and t['rr_result'] == 'RR0'
    assert t['reasons'] == ['B-20261212-0:valid_false', 'B-20261213-0:partial']
    assert t['blocks_measured'] == {'m': 2, 'n': 0} and all(e['measured'] is False for e in t['blocks'])
    assert t['fb_statement'].startswith('Role-1 key bytes 12-15 were not measured on this capture at 6140 kHz (reason: ')
    assert t['counts']['M8HI']['accepted'] is None and t['status_csv_sha256'] is None
    assert not (tr.results / ('status_%d.csv' % KHZ)).exists()          # no statuses without a measured block
    assert (tr.results / ('role1_truth_%d.json' % KHZ)).is_file()       # but the frequency is written, never dropped
    # an absent frequency in one block is not a refusal: it is listed as absent, in neither n nor m
    a, b = two_blocks(freqs=(KHZ,))
    a.freqs = a.listed = (KHZ, 6155)
    tr = Tree(tmp_path / 'absent', [a, b])
    assert tr.run() == 0
    t = tr.truth(6155)
    assert t['blocks_measured'] == {'m': 1, 'n': 1}
    assert [(e['block_id'], e['reasons'], e['measured']) for e in t['blocks']] == [
        ('B-20261212-0', [], True), ('B-20261213-0', ['absent'], False)]
    assert tr.truth(6140)['blocks_measured'] == {'m': 2, 'n': 2}
    # a frequency absent from every block has no output
    assert not (tr.results / 'role1_truth_9999.json').exists()
    # the night count is read per frequency over measured frequency-blocks
    a, b = two_blocks()
    b.start_utc, b.end_utc = '2026-12-13T01:00:00Z', '2026-12-13T07:00:00Z'
    tr = Tree(tmp_path / 'nights', [a, b])
    assert tr.run() == 0 and tr.truth()['nights'] == 2
    b.entry_extra = {KHZ: {'valid': False}}
    tr = Tree(tmp_path / 'nights1', [a, b])
    assert tr.run() == 0 and tr.truth()['nights'] == 1


# ----------------------------------------------------------------------------------------------------------------
# TS15: pooling across blocks
# ----------------------------------------------------------------------------------------------------------------
def fake_read(table):
    r = ra.BlockRead()
    r.keys_counters = table.counters
    n = len(table)
    r.table = ra.Table(table.counters, table.ks, table.margin8, table.tails, table.modes, None,
                       np.zeros((n, 3, 716), np.uint8), np.ones((n, 3), bool))
    r.fail_rows = {'counters': np.zeros(0, np.int64), 'ks': np.zeros((0, 16), np.uint8),
                   'du': np.zeros((0, 3, 716), np.uint8), 'present': np.zeros((0, 3), bool)}
    return r


def test_TS15(tmp_path):
    # ---- counters unique and ascending across the measured blocks: counter_overlap (the six counters of DRY-1)
    a = BlockSpec('B-20261212-0', hi=44406839)
    b = BlockSpec('B-20261213-0', lo=44406833)
    tr = Tree(tmp_path / 'ov', [a, b])
    assert tr.run() == 0
    t = tr.truth()
    assert t['measured'] is False and t['reasons'] == ['counter_overlap'] and t['tier'] == 'not measured'
    assert t['anomalies'] == [{'counters': [44406833, 44406834, 44406835, 44406836, 44406837, 44406838],
                               'name': 'counter_overlap'}]
    assert [e['block_id'] for e in t['blocks']] == ['B-20261212-0', 'B-20261213-0']           # every block is listed
    assert t['fb_statement'].startswith('Role-1 key bytes 12-15 were not measured') and 'counter_overlap' in t['fb_statement']
    assert not (tr.results / ('status_%d.csv' % KHZ)).exists()
    # blocks out of order (the second starts below the end of the first) are not ascending either
    tr = Tree(tmp_path / 'order', [BlockSpec('B-20261212-0', lo=CUT), BlockSpec('B-20261213-0', hi=CUT)])
    assert tr.run() == 0 and tr.truth()['reasons'] == ['counter_overlap']
    assert tr.truth()['anomalies'][0]['counters'][0] == 44406093
    # the negative: two disjoint halves give no overlap and the pooled frequency is measured
    tr = Tree(tmp_path / 'halves', [BlockSpec('B-20261212-0', hi=CUT), BlockSpec('B-20261213-0', lo=CUT)])
    assert tr.run() == 0
    t = tr.truth()
    assert t['measured'] is True and t['reasons'] == [] and t['blocks_measured'] == {'m': 2, 'n': 2}
    assert t['counts']['M8HI']['accepted'] + t['counts']['M8LO']['accepted'] == 506
    assert sorted(t['inputs']) == ['B-20261212-0', 'B-20261213-0']
    assert all(set(h) == {'block_manifest', 'groups', 'keys', 'report', 'units', 'units_sidecar'} for h in t['inputs'].values())
    # ---- D seeds and cluster ids pooled over the measured blocks in session order (synthetic blocks, pool_reads)
    rng_text = bytes(np.random.default_rng(3).integers(1, 255, 60, dtype=np.uint8))
    bl, R = make_record(60, rng_text)

    def block_layout(base, extra):
        lay = Layout(base=base)
        lay.group('r0', FILLB, bl[0], bl[1])
        lay.group('r1', bl[2], bl[3], JUNK)
        for name, g in extra:
            lay.group(name, *g)
        return lay
    lay0 = block_layout(1000, [('x0', (JUNK, JUNK, JUNK))])
    # block 1: the same record again (a cluster seen in two blocks is one cluster), a copy of a block-0 seed (D, cluster of
    # block 0), and a record that is split over the two blocks (no record spans blocks)
    lay1 = block_layout(2000, [('copy', (bl[1], JUNK, JUNK)), ('half', (FILLB, bl[0], bl[1]))])
    t0, t1 = lay0.table(), lay1.table()
    table, extra, overlap = ra.pool_reads([fake_read(t0), fake_read(t1)])
    assert overlap is None and table.block.tolist() == [0] * len(t0) + [1] * len(t1)
    assert extra['rescue'] == {'count': 0, 'list': [], 'choice_minus1': []} and extra['mixed_rx'] == 0
    res = ra.audit_table(table, model())
    names = {}
    for tag, lay, off in (('0', lay0, 0), ('1', lay1, len(t0))):
        for nme, g in lay.names.items():
            names[tag + nme] = g + off
    cl = expected_cluster(R)
    assert [str(res.status[names[k]]) for k in ('0r0', '0r1', '1r0', '1r1')] == ['V'] * 4
    assert all(str(res.cluster[names[k]]) == cl for k in ('0r0', '0r1', '1r0', '1r1'))
    assert str(res.status[names['1copy']]) == 'D' and str(res.cluster[names['1copy']]) == cl
    cs = ra.count_strata(res)['M8HI']
    assert cs['N_c'] == 1                                      # one cluster over both blocks, not two
    # a block-1 group whose only block equals a seed of block 0 is D with the cluster of block 0; reversed, a block-0 copy of
    # a block-1 seed is D as well (seeds pooled in session order, the lowest stream index decides the cluster)
    lay0b = block_layout(1000, [('copy', (bl[1], JUNK, JUNK))])
    lay1b = block_layout(2000, [])
    tb, _, _ = ra.pool_reads([fake_read(lay0b.table()), fake_read(lay1b.table())])
    rb = ra.audit_table(tb, model())
    assert str(rb.status[lay0b.names['copy']]) == 'D'
    # a record spanning the block boundary is not parsed: two half records of two blocks stay incomplete
    lay_a, lay_b = Layout(base=1000), Layout(base=2000)
    lay_a.group('a0', FILLB, bl[0], bl[1])
    lay_b.group('b0', bl[2], bl[3], JUNK)
    tt, _, _ = ra.pool_reads([fake_read(lay_a.table()), fake_read(lay_b.table())])
    parsed = ra.parse_table(tt)
    assert parsed[3]['crc_ok'] == 0 and parsed[3]['incomplete'] == 1
    # ---- T10 per night over measured frequency-blocks: two nights, groups binned by T(c) = T_REF_MS + (c - C_REF) x 1200 ms
    assert ra.group_time_ms(44000000, ra.EXPECTED_CONSTANTS) == 1795934381232
    assert ra.group_time_ms(44000010, ra.EXPECTED_CONSTANTS) == 1795934381232 + 12000
    n1 = BlockSpec('B-20261204-0', hi=CUT)
    n2 = BlockSpec('B-20261205-0', lo=CUT, offset=70000)           # 70000 groups = 23.3 h later: the next UTC date
    tr = Tree(tmp_path / 'nights2', [n1, n2])
    assert tr.run() == 0
    t = tr.truth()
    assert t['nights'] == 2 and [e['b0_utc_date'] for e in t['blocks']] == ['2026-12-04', '2026-12-05']
    pn = t['per_night']
    assert [r['night'] for r in pn] == ['2026-12-04', '2026-12-05'] and [r['blocks'] for r in pn] == [1, 1]
    hi = t['counts']['M8HI']
    for k in ('V', 'D', 'W', 'U', 'Uc', 'NF', 'N', 'n_crc'):
        assert sum(r[k] for r in pn) == hi[k], k
    assert sum(r['accepted_M8HI'] for r in pn) == hi['accepted']
    assert pn[0]['clusters_first_seen'] == pn[0]['clusters_seen'] and pn[1]['clusters_first_seen'] <= pn[1]['clusters_seen']
    assert pn[0]['clusters_first_seen'] + pn[1]['clusters_first_seen'] == hi['N_c']
    # T10 from hand-made status rows: V and failures enter n_crc, clusters counted per night, first seen across nights
    consts = dict(ra.EXPECTED_CONSTANTS)
    c0, c1 = 44000000, 44000000 + 80000
    blocks = [mem_block('x', date='2026-12-01', start=utc_text(ra.group_time_ms(c0, consts) - 1000),
                        end=utc_text(ra.group_time_ms(c0, consts) + 100000)),
              mem_block('y', date='2026-12-02', start=utc_text(ra.group_time_ms(c1, consts) - 1000),
                        end=utc_text(ra.group_time_ms(c1, consts) + 100000))]
    rows = [dict(counter=c0, stratum='M8HI', status='V', cluster='A'), dict(counter=c0 + 1, stratum='M8HI', status='V', cluster='B'),
            dict(counter=c0 + 2, stratum='M8HI', status='Uc', cluster='B'), dict(counter=c0 + 3, stratum='M8HI', status='N',
                                                                                  cluster=''),
            dict(counter=c0 + 4, stratum='M8LO', status='V', cluster='Z'),
            dict(counter=c1, stratum='M8HI', status='V', cluster='B'), dict(counter=c1 + 1, stratum='M8HI', status='W',
                                                                             cluster='C'),
            dict(counter=c1 + 2, stratum='M8HI', status='D', cluster='A')]
    got = ra.per_night_rows(rows, blocks, consts)
    assert got[0] == {'night': '2026-12-01', 'blocks': 1, 'accepted_M8HI': 4, 'V': 2, 'D': 0, 'W': 0, 'U': 0, 'Uc': 1,
                      'NF': 0, 'N': 1, 'n_crc': 3, 'clusters_seen': 2, 'clusters_first_seen': 2}
    assert got[1] == {'night': '2026-12-02', 'blocks': 1, 'accepted_M8HI': 3, 'V': 1, 'D': 1, 'W': 1, 'U': 0, 'Uc': 0,
                      'NF': 0, 'N': 0, 'n_crc': 2, 'clusters_seen': 2, 'clusters_first_seen': 1}


# ----------------------------------------------------------------------------------------------------------------
# TS16: units padding rule, units_incomplete, required groups columns, mixed_rx
# ----------------------------------------------------------------------------------------------------------------
def test_TS16(tmp_path):
    base = base_truth_json()
    assert base['mixed_rx'] == {'count': 1}
    # the mixed_rx count of the Dec-4 fixture is 1 (counter 44406706)
    src = dec4_source()
    assert src['mixed'].sum() == 1 and int(src['keys']['counters'][np.flatnonzero(src['mixed'])[0]]) == 44406706
    # padding rule: a counter with units rows and no keys row has accepted false and no table entry
    sp = BlockSpec('B-20261212-0')
    extra = {
        'counters': np.array([44406600, 44406600, 44406600], np.int64) + 0, 'phases': np.array([0, 1, 2], np.uint8),
        'du': np.zeros((3, 716), np.uint8) + 0x42, 'held': np.ones(3, bool), 'in_time': np.ones(3, bool)}
    # that counter must have no keys row: pick a counter absent from the keys file
    present = set(int(c) for c in sp.keys['counters'])
    free = next(c for c in range(44406200, 44406300) if c not in present)
    extra['counters'][:] = free
    sp.units = {k: np.concatenate([sp.units[k], extra[k]]) for k in sp.units}
    tr = Tree(tmp_path / 'pad', [sp])
    assert tr.run() == 0
    t = tr.truth()
    assert t['measured'] is True and t['counts'] == base['counts'] and t['status_csv_sha256'] == base['status_csv_sha256']
    rows = ra.parse_status_csv((tr.results / ('status_%d.csv' % KHZ)).read_text())
    assert str(free) not in set(r['counter'] for r in rows)
    # read-level check of the same rule: the reader reports union and padding
    rd = ra.read_frequency_block(tr.out / 'B-20261212-0', KHZ, json.loads((tr.out / 'B-20261212-0' / 'report.json').read_text()),
                                 json.loads((tr.out / 'B-20261212-0' / 'report.json').read_text())['frequencies'][str(KHZ)],
                                 'a' * 64, 'b' * 64)
    assert rd.padding == {'union_counters': 552 + 1, 'padded': 1}
    # an accepted group missing a phase: units_incomplete, the frequency-block is NOT MEASURED, counters listed
    sp = BlockSpec('B-20261212-0')
    sp.units_drop = [(44406098, 1)]
    tr = Tree(tmp_path / 'inc', [sp])
    assert tr.run() == 0
    t = tr.truth()
    assert t['measured'] is False and t['reasons'] == ['B-20261212-0:units_incomplete']
    assert t['blocks'][0]['reasons'] == ['units_incomplete'] and t['blocks_measured'] == {'m': 1, 'n': 0}
    rep = json.loads((tr.out / 'B-20261212-0' / 'report.json').read_text())
    with pytest.raises(ra.Refusal) as ei:
        ra.read_frequency_block(tr.out / 'B-20261212-0', KHZ, rep, rep['frequencies'][str(KHZ)], 'a' * 64, 'b' * 64)
    assert ei.value.reasons == ['units_incomplete'] and ei.value.detail['counters'] == [44406098]
    assert ei.value.run_level is False
    # a keys row of a group that is not accepted needs no units row: dropping all phases of a non-accepted counter is fine
    sp = BlockSpec('B-20261212-0')
    non_acc = [int(c) for c, a in zip(sp.keys['counters'], sp.keys['accepted']) if not a]
    assert len(non_acc) == 46 and not (set(non_acc) & set(int(c) for c in sp.units['counters']))
    tr = Tree(tmp_path / 'nonacc', [sp])
    assert tr.run() == 0 and tr.truth()['measured'] is True
    # a units row held false or not in time is not used (an accepted group whose phase is not held is incomplete)
    sp = BlockSpec('B-20261212-0')
    j = int(np.flatnonzero((sp.units['counters'] == 44406098) & (sp.units['phases'] == 1))[0])
    sp.units['held'][j] = False
    tr = Tree(tmp_path / 'held', [sp])
    assert tr.run() == 0 and tr.truth()['reasons'] == ['B-20261212-0:units_incomplete']
    sp = BlockSpec('B-20261212-0')
    sp.units['in_time'][j] = False
    tr = Tree(tmp_path / 'intime', [sp])
    assert tr.run() == 0 and tr.truth()['reasons'] == ['B-20261212-0:units_incomplete']
    # required groups columns: counter, prov, rescue, mixed_rx; missing_column_<name> refuses the frequency-block
    for drop, want in ((('mixed_rx',), ['missing_column_mixed_rx']), (('rescue',), ['missing_column_rescue']),
                       (('rescue', 'mixed_rx'), ['missing_column_rescue', 'missing_column_mixed_rx']),
                       (('prov',), ['missing_column_prov']), (('counter',), ['missing_column_counter'])):
        sp = BlockSpec('B-20261212-0')
        sp.groups_drop = drop
        tr = Tree(tmp_path / ('col_' + '_'.join(drop)), [sp])
        assert tr.run() == 0
        t = tr.truth()
        assert t['measured'] is False and t['blocks'][0]['reasons'] == want, drop
        assert t['reasons'] == ['B-20261212-0:%s' % w for w in want]
    # window_ms and edge are required only when labels_<kHz>.json exists (T8)
    sp = BlockSpec('B-20261212-0')
    sp.write_labels = {'windows': [], 'programmes': []}
    tr = Tree(tmp_path / 'labels_nocols', [sp])
    assert tr.run() == 0
    assert tr.truth()['blocks'][0]['reasons'] == ['missing_column_window_ms', 'missing_column_edge']
    # a column that is not required (margin5, choice, accepted, alt_choice of the groups file) may be absent
    sp = BlockSpec('B-20261212-0')
    sp.groups_drop = ('margin5', 'margin8', 'choice', 'accepted', 'alt_choice')
    tr = Tree(tmp_path / 'col_optional', [sp])
    assert tr.run() == 0 and tr.truth()['measured'] is True and tr.truth()['mixed_rx'] == {'count': 1}
    # margin8 missing from the keys file: margin8_missing, NOT MEASURED
    sp = BlockSpec('B-20261212-0')
    sp.drop_keys_fields = ('margin8',)
    tr = Tree(tmp_path / 'm8', [sp])
    assert tr.run() == 0
    t = tr.truth()
    assert t['measured'] is False and t['reasons'] == ['B-20261212-0:margin8_missing']
    assert t['fb_statement'].startswith('Role-1 key bytes 12-15 were not measured on this capture at 6140 kHz (reason: B-20261212-0:margin8_missing)')
    # prov against margin8 (T9): a disagreement is an anomaly, no effect on the statuses
    sp = BlockSpec('B-20261212-0')
    sp.groups_override[44406094] = {'prov': 'idle'}
    tr = Tree(tmp_path / 'prov', [sp])
    assert tr.run() == 0
    t = tr.truth()
    assert t['anomalies'] == [{'counters': [44406094], 'name': 'prov_margin8_inconsistent'}]
    assert t['status_csv_sha256'] == base['status_csv_sha256']
    # the mixed_rx count of a tree is the count of the rows with mixed_rx 1, and the T9 line prints it
    sp = BlockSpec('B-20261212-0')
    sp.mixed[:] = 0
    sp.mixed[:3] = 1
    tr = Tree(tmp_path / 'mix', [sp])
    assert tr.run() == 0 and tr.truth()['mixed_rx'] == {'count': 3}
    assert 'mixed-receiver groups: 3' in (tr.results / ('role1_report_%d.txt' % KHZ)).read_text()


# ----------------------------------------------------------------------------------------------------------------
# TS17: DRY-1, the dry run through the real npz interface (6.11)
# ----------------------------------------------------------------------------------------------------------------
def read_block(tr, block_id='B-20261212-0', khz=KHZ):
    rep = json.loads((tr.out / block_id / 'report.json').read_text())
    return ra.read_frequency_block(tr.out / block_id, khz, rep, rep['frequencies'][str(khz)], 'a' * 64, 'b' * 64)


def test_TS17(base_tree, tmp_path):
    dr = J('interface_dryrun.json')
    d = base_tree.out / 'B-20261212-0'
    # the dtypes of ANALYSIS-SPEC 6.2 round trip through the files the dry run writes
    with np.load(d / ('keys_%d.npz' % KHZ)) as z:
        assert {k: str(z[k].dtype) for k in z.files} == dr['npz_dtypes_keys']
        assert z['counters'].shape == (552,) and z['ks'].shape == (552, 16)
        assert Counter(z['choice'].tolist()) == {0: 548, -1: 4} and int((z['choice'] > 0).sum()) == 0
        assert int(z['rescue'].sum()) == 0
    with np.load(d / ('units_%d.npz' % KHZ)) as z:
        assert {k: str(z[k].dtype) for k in z.files} == dr['npz_dtypes_units']
        assert z['du'].shape == (1518, 716) and z['counters'].shape == (1518,)
    with open(d / ('groups_%d.csv' % KHZ), newline='') as f:
        rd = csv.DictReader(f)
        rows = list(rd)
        assert rd.fieldnames == dr['groups_columns'] and len(rows) == 552
    # the reader of 3.1: casts (counters int64, margin float64 as an exact widening), padding, accepted groups only
    rb = read_block(base_tree)
    assert rb.table.counters.dtype == np.int64 and rb.table.margin8.dtype == np.float64
    with np.load(d / ('keys_%d.npz' % KHZ)) as z:
        acc = z['accepted']
        assert (rb.table.margin8 == z['margin8'][acc].astype(np.float64)).all()
        assert (rb.table.counters == z['counters'][acc].astype(np.int64)).all() and len(rb.table) == 506
        assert (rb.table.ks == z['ks'][acc]).all()
        assert rb.keys_counters.tolist() == z['counters'].astype(np.int64).tolist()
    assert rb.rescue['count'] == 0 and rb.rescue['list'] == [] and rb.anomalies == []
    assert [e['counter'] for e in rb.rescue['choice_minus1']] == [r['counter'] for r in dr['choice_minus1_rows']]
    assert rb.mixed_rx == dr['mixed_rx_counters'] == [44406706] and dr['mixed_rx_count'] == 1
    # the cipher tails and the mode bytes reach the table from the units file as written
    ref = ra.load_fixture_table(FIX, 'dec4merged')
    assert (rb.table.tails == ref.tails).all() and (rb.table.modes == ref.modes).all()
    # the audit through the entry point: the M8HI row of 7.1 for the merged Dec-4 pair
    t = base_truth_json()
    hi = t['counts']['M8HI']
    for k, v in dr['M8HI'].items():
        key = {'Nc_crc': 'N_c', 'x_cons': 'x_c'}.get(k, k)
        assert hi[key] == v, (k, hi[key], v)
    assert hi['accepted'] == 495 and (hi['V'], hi['D'], hi['Uc'], hi['N'], hi['n_crc'], hi['N_c'], hi['x_c']) == (
        290, 108, 3, 94, 293, 78, 2)
    assert t['bounds']['H_g']['pct'] == dr['H_g_pct_up'] == 2.63 and t['bounds']['H_c']['pct'] == dr['H_c_pct_up'] == 7.86
    assert t['coverage']['audit']['pct'] == dr['cov_pct_up'] == 59.2
    assert hi['accepted'] + t['counts']['M8LO']['accepted'] == dr['accepted'] == 506
    # 0 status or cluster differences against status_dec4merged.csv in 506 groups (the file is byte identical)
    got = (base_tree.results / ('status_%d.csv' % KHZ)).read_text()
    ref_csv = (FIX / 'status_dec4merged.csv').read_text()
    assert got == ref_csv and t['status_csv_sha256'] == hashlib.sha256(ref_csv.encode()).hexdigest()
    g, w = ra.parse_status_csv(got), ra.parse_status_csv(ref_csv)
    assert len(g) == 506 and sum(1 for a, b in zip(g, w) if (a['status'], a['cluster']) != (b['status'], b['cluster'])) == 0
    # T3: 7263 M8HI and 161 M8LO role-1 ACELP words from the mode bytes in du
    assert t['exposure']['role1_acelp_words'] == {'M8HI': dr['t3_r1_acelp_words']['M8HI'], 'M8LO': dr['t3_r1_acelp_words']['M8LO'],
                                                   'I': 0, 'all': 7424}
    assert 'T3 Exposure' in (base_tree.results / ('role1_report_%d.txt' % KHZ)).read_text()
    assert t['rescue'] == {'choice_minus1': t['rescue']['choice_minus1'], 'count': 0, 'list': []}
    assert t['anomalies'] == [] and t['mixed_rx'] == {'count': 1}
    # margin test on the float32 value: the float32 just below 5.0 is M8LO, 5.0 is M8HI, the float64 literal 4.9999999 whose
    # float32 value is 5.0 is M8HI
    below, at = np.float32(4.999999523162842), np.float32(5.0)
    assert below < at and float(np.float32(4.9999999)) == 5.0
    m = ra.Table([1, 2, 3, 4], np.zeros((4, 16), np.uint8), [float(below), float(at), 4.9999999, float('inf')],
                 np.zeros((4, 3, 16), np.uint8), np.zeros((4, 60), np.uint8))
    assert m.stratum_names().tolist() == ['M8LO', 'M8HI', 'M8HI', 'I']
    sp = BlockSpec('B-20261212-0')
    set_key_row(sp, 44406094, margin8=below)                 # was 6.708: now the float32 just below 5.0
    set_key_row(sp, 44406095, margin8=at)
    tr = Tree(tmp_path / 'm8test', [sp])
    r8 = read_block(tr)
    names = dict(zip(r8.table.counters.tolist(), r8.table.stratum_names().tolist()))
    assert names[44406094] == 'M8LO' and names[44406095] == 'M8HI'
    # the sidecar hash check: the sidecar names the npz hash that the file has
    side = json.loads((d / ('units_%d.json' % KHZ)).read_text())
    assert side['npz_sha256'] == sha_of(d / ('units_%d.npz' % KHZ)) and side['frequency_khz'] == KHZ
    assert side['cutoff']['D_MS'] == 4000 and side['cutoff']['LAMBDA_MS'] == 0
    # ---- the negative cases of 6.11: the refusals and anomalies, one mutated copy of the block each
    ref_cases = dr['input_refusals_prototype_reader']
    muts = {
        'choice_2_in_an_accepted_row': lambda s: set_key_row(s, 44406093, choice=2),
        'accepted_true_with_choice_minus1': lambda s: set_key_row(s, 44406142, accepted=True),
        'groups_without_mixed_rx': lambda s: setattr(s, 'groups_drop', ('mixed_rx',)),
        'groups_without_rescue_and_mixed_rx': lambda s: setattr(s, 'groups_drop', ('rescue', 'mixed_rx')),
        'keys_without_margin8': lambda s: setattr(s, 'drop_keys_fields', ('margin8',)),
        'report_valid_false': lambda s: s.entry_extra.update({KHZ: {'valid': False}}),
        'report_partial_true': lambda s: s.entry_extra.update({KHZ: {'partial': True}}),
    }
    for name, mut in muts.items():
        assert ref_cases[name][0] == 'NOT MEASURED'
        sp = BlockSpec('B-20261212-0')
        mut(sp)
        tr = Tree(tmp_path / ('neg_' + name), [sp])
        assert tr.run() == 0
        t = tr.truth()
        assert t['measured'] is False and t['blocks'][0]['reasons'] == ref_cases[name][1], name
    # units_incomplete (counter 44406098), the padded counter 99999999 and the stored rescue of 1 on counter 44406093
    sp = BlockSpec('B-20261212-0')
    sp.units_drop = [(44406098, 2)]
    tr = Tree(tmp_path / 'neg_units', [sp])
    with pytest.raises(ra.Refusal) as ei:
        read_block(tr)
    assert ei.value.reasons == [ref_cases['units_missing_phase_of_an_accepted_group']['reason']]
    assert ei.value.detail['counters'] == ref_cases['units_missing_phase_of_an_accepted_group']['counters']
    sp = BlockSpec('B-20261212-0')
    pad = ref_cases['units_row_without_keys_row_padding']
    sp.units = {k: np.concatenate([sp.units[k], v]) for k, v in {
        'counters': np.full(3, pad['padded_counter'], np.int64), 'phases': np.arange(3, dtype=np.uint8),
        'du': np.full((3, 716), 7, np.uint8), 'held': np.ones(3, bool), 'in_time': np.ones(3, bool)}.items()}
    tr = Tree(tmp_path / 'neg_pad', [sp])
    rp = read_block(tr)
    assert rp.padding['union_counters'] == pad['union_counters'] and len(rp.keys_counters) == pad['keys_rows']
    assert pad['padded_counter'] not in rp.table.counters.tolist() and len(rp.table) == 506 and pad['units_incomplete'] == []
    sp = BlockSpec('B-20261212-0')
    set_key_row(sp, 44406093, rescue=1)
    rs = read_block(Tree(tmp_path / 'neg_resc', [sp]))
    assert rs.anomalies == [{'name': 'rescue_field_mismatch',
                             'counters': ref_cases['stored_rescue_1_where_rule_gives_0']['anomaly_rescue_field_mismatch']}]
    assert rs.rescue['count'] == ref_cases['stored_rescue_1_where_rule_gives_0']['stored_count']
    # two blocks: overlapping counters (six) and disjoint halves (none)
    ov, ok = ref_cases['two_blocks_with_overlapping_counters'], ref_cases['two_blocks_counters_ascending_and_unique']
    tr = Tree(tmp_path / 'neg_ov', [BlockSpec('B-20261212-0', hi=44406839), BlockSpec('B-20261213-0', lo=44406833)])
    assert tr.run() == 0
    assert tr.truth()['reasons'] == [ov['reason']] and tr.truth()['anomalies'][0]['counters'] == ov['overlap']
    tr = Tree(tmp_path / 'neg_ok', [BlockSpec('B-20261212-0', hi=CUT), BlockSpec('B-20261213-0', lo=CUT)])
    assert tr.run() == 0 and tr.truth()['reasons'] == [] and ok['overlap'] == [] and ok['reason'] is None


# ----------------------------------------------------------------------------------------------------------------
# development tables with their data units (tests marked D in 6.10)
# ----------------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=None)
def dev_table_du(name):
    """The fixture table of a development set with the real units: devsets/<name>.npz for the two device sets, the merged
    Dec-4 transport for the third; the units are checked against the cipher tails of the fixture."""
    t = ra.load_fixture_table(FIX, name)
    if name.startswith('dev'):
        z = np.load(DEVSETS / ('%s.npz' % name))
        idx = np.flatnonzero(z['accepted'])
        assert (z['counters'][idx] == t.counters).all() and (z['ks'][idx] == t.ks).all()
        du = z['du'][idx]
    else:
        z = np.load(MERGED / 'data_units.npz')
        pos = {(int(c), int(p)): i for i, (c, p) in enumerate(zip(z['counters'], z['phases']))}
        du = np.zeros((len(t), 3, 716), np.uint8)
        for i, c in enumerate(t.counters):
            for p in range(3):
                du[i, p] = z['du'][pos[(int(c), p)]]
    assert (du[:, :, 698:714] == t.tails).all()
    t.du = du
    t.present = np.ones((len(t), 3), bool)
    return t


class CountingDecoder:
    def __init__(self):
        self.calls = []

    def __call__(self, frames, keep):
        self.calls.append((frames.shape, keep.shape, bool(keep[60:].any())))
        return ra._decode_default(frames, keep)


# ----------------------------------------------------------------------------------------------------------------
# TS18: Tier C (D)
# ----------------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=None)
def tier_c_run(name):
    t = dev_table_du(name)
    res = audited(name)[2]
    dec = CountingDecoder()
    summ, detail, rows, calls = ra.tier_c(t, res, dec)
    return summ, detail, rows, calls, dec


@need_dev
def test_TS18():
    ts = J('tierc_summary.json')['summary']
    want_summ = {'dev0448': {'ACELP': (179, 2), 'TCX20': (587, 0)}, 'dev1246': {'ACELP': (295, 0), 'TCX20': (236, 0)},
                 'dec4merged': {'ACELP': (285, 1), 'TCX20': (2, 0)}}
    for name in SETS:
        summ, detail, rows, calls, dec = tier_c_run(name)
        # one decoder call per tested group and family, and none for a group that is not tested (< 3 role-1 words)
        assert calls == len(dec.calls) == sum(1 for r in rows if r[5])
        assert all(shape == (64, 33) and kshape == (64,) and not spacer for shape, kshape, spacer in dec.calls)
        assert all((not r[5]) == (r[2] < ra.TIERC_TESTED_WORDS) for r in rows)
        # the per-group rows of tierc_<set>.csv: role-1 words of the family, flagged frames of the tested ones
        ref = {int(r['counter']): r for r in csv.DictReader(open(FIX / ('tierc_%s.csv' % name), newline=''))}
        for c, fam, words, nfl, flagged, tested in rows:
            key = 'acelp' if fam == 'ACELP' else 'tcx20'
            assert words == int(ref[c][key + '_r1_words']), (name, c, fam)
            if tested:
                assert nfl == int(ref[c][key + '_flagged_frames']), (name, c, fam)
        # tested and flagged by (family, stratum, status) equal tierc_summary.json
        flat = {}
        for (fam, st, status), v in detail.items():
            flat['%s|%s|%s|tested' % (fam, st, status)] = v['tested']
            if v['flagged']:
                flat['%s|%s|%s|flagged' % (fam, st, status)] = v['flagged']
        assert flat == ts[name], name
        # the summary of the tier_c key: n tested V groups and k flagged, per family
        for fam, (n, k) in want_summ[name].items():
            f = summ['families'][fam]
            assert (f['n'], f['k']) == (n, k), (name, fam)
            assert f['p1_status'] == ('not_tested' if n < 100 else 'supported')
        assert summ['fb4'] is None
        # the flag rule: ACELP needs >= 2 flagged role-1 frames, TCX20 >= 1
        for c, fam, words, nfl, flagged, tested in rows:
            if tested:
                assert flagged == (nfl >= (2 if fam == 'ACELP' else 1)), (name, c, fam)
    # withdrawal edge: n = 99 is not tested, n = 100 with k = 2 is supported, k = 3 withdraws (50 k > n)
    assert ra.p1_status(99, 99) == 'not_tested' and ra.p1_status(0, 0) == 'not_tested'
    assert ra.p1_status(100, 2) == 'supported' and ra.p1_status(100, 3) == 'withdrawn'
    assert ra.p1_status(101, 2) == 'supported' and ra.p1_status(150, 3) == 'supported' and ra.p1_status(149, 3) == 'withdrawn'
    s = ra.tier_c_summary({'ACELP': (179, 6), 'TCX20': (99, 50)})
    assert s['fb4'] == {'family': 'ACELP', 'k': 6, 'n': 179, 'rate_pct': 3.36}
    assert s['families']['ACELP']['p1_status'] == 'withdrawn' and s['families']['TCX20']['p1_status'] == 'not_tested'
    assert ra.tier_c_summary({'ACELP': (300, 6), 'TCX20': (300, 0)})['fb4'] is None      # 6 of 300 is exactly 2 %
    assert ra.tier_c_summary({'ACELP': (300, 7)})['fb4']['k'] == 7
    # the diagnostic never changes a count: statuses and counts are those of the audit without the gate
    for name in SETS:
        assert counts_of(name) == truth_rows()[name]['counts']


# ----------------------------------------------------------------------------------------------------------------
# TS19: role-0 transform codec gate (D)
# ----------------------------------------------------------------------------------------------------------------
def fail_rows_dec4():
    """The four keys rows with choice -1 of the merged Dec-4 pair with their units (row audit_failed of T11)."""
    z = np.load(MERGED / 'data_units.npz')
    pos = {(int(c), int(p)): i for i, (c, p) in enumerate(zip(z['counters'], z['phases']))}
    rows = [r for r in csv.DictReader(open(FIX / 'keys_dec4merged.csv', newline='')) if r['choice'] == '-1']
    du = np.zeros((len(rows), 3, 716), np.uint8)
    for j, r in enumerate(rows):
        for p in range(3):
            du[j, p] = z['du'][pos[(int(r['counter']), p)]]
    return {'counters': np.array([int(r['counter']) for r in rows], np.int64),
            'ks': np.array([np.frombuffer(bytes.fromhex(r['ks_hex']), np.uint8) for r in rows]), 'du': du,
            'present': np.ones((len(rows), 3), bool)}


@lru_cache(maxsize=None)
def role0_run(name):
    t = dev_table_du(name)
    dec = CountingDecoder()
    fr = fail_rows_dec4() if name == 'dec4merged' else None
    gate, extras = ra.role0_gate(t, fr, dec)
    return gate, extras, dec


def e8f7_role0_words(t, stratum):
    """Spec 4.5 gate e8f7, spelled independently from the mode bytes: among the groups of the stratum with no TCX20 (0xFC-0xFF)
    or HQ (0xF8-0xFB) word at a present role-0 slot (slot index mod 4 = 0), the number of those role-0 present words whose mode
    byte is in 0xE8-0xF7."""
    total = 0
    strata = t.stratum_names()
    for i in range(len(t)):
        if strata[i] != stratum:
            continue
        slots = [s for s in range(60) if s % 4 == 0 and t.present[i][s // 20]]
        modes = [int(t.modes[i][s]) for s in slots]
        if any(m >= 0xF8 for m in modes):
            continue
        total += sum(1 for m in modes if 0xE8 <= m <= 0xF7)
    return total


@need_dev
def test_TS19():
    rg = J('role0_gate.json')['summary']
    af = J('audit_failures.json')
    for name in SETS:
        gate, extras, dec = role0_run(name)
        t = dev_table_du(name)
        # one decoder call per group (the transform-holding groups of the strata and the audit_failed rows), no spacer slot kept
        n_tested = sum(gate[s]['groups_tested'] for s in ('M8HI', 'M8LO', 'I'))
        n_fail = gate['audit_failed']['groups_tested'] if gate['audit_failed'] else 0
        assert len(dec.calls) == extras['calls'] == n_tested + n_fail
        assert all(shape == (64, 33) and not spacer for shape, _k, spacer in dec.calls)
        for st in ('M8HI', 'M8LO'):
            w = rg[name][st]
            assert gate[st]['groups_tested'] == w['groups_tested'], (name, st)
            assert extras['groups_no_transform_word'][st] == w['groups_no_transform_word'], (name, st)
            assert gate[st]['words'] == {k[len('words_'):]: v for k, v in w.items() if k.startswith('words_')}, (name, st)
            # zero flagged frames in every row: an accepted group passed the same call during acceptance
            assert gate[st]['flagged_frames'] == {} and gate[st]['groups_with_flag'] == 0
            # the untested groups and the role-0 words of modes 0xE8-0xF7 in them (4.5, gate e8f7), written to the row
            assert gate[st]['groups_no_transform_word'] == w['groups_no_transform_word']
            assert gate[st]['no_transform_e8f7_words'] == extras['no_transform_e8f7_words'][st] == e8f7_role0_words(t, st), (name, st)
        assert gate['I'] == {'flagged_frames': {}, 'groups_tested': 0, 'groups_with_flag': 0, 'words': {},
                             'groups_no_transform_word': 0, 'no_transform_e8f7_words': 0}
        assert not [a for a in extras['anomalies'] if a['name'] == 'codec_audit_mismatch']
        # a group is tested iff it holds a TCX20 or HQ role-0 word (role 0 = word index mod 4 = 0)
        modes = t.modes.reshape(len(t), 60)
        holds = ((modes[:, 0::4] >= 0xF8)).any(axis=1)
        assert int(holds.sum()) == n_tested
    # the row audit_failed of the merged Dec-4 pair: 4 groups, 60 ACELP role-0 words, 8 flagged ACELP frames, no transform
    gate, extras, dec = role0_run('dec4merged')
    a = gate['audit_failed']
    assert a == {'groups_tested': 4, 'words': {'ACELP': 60}, 'flagged_frames': {'ACELP': 8}, 'groups_with_flag': 4}
    assert af['failing_groups'] == 4 and af['flagged_frames_in_failing_groups_by_family'] == {'ACELP': 8}
    assert af['role0_words_in_failing_groups'] == {'ACELP': 60} and af['choice0_with_flag'] == 0
    assert not [x for x in extras['anomalies'] if x['name'] == 'audit_failure_not_reproduced']
    # per group: 15 role-0 words and 2 flagged ACELP frames in each of the four failing groups
    fr = fail_rows_dec4()
    assert fr['counters'].tolist() == [g['counter'] for g in af['fail_groups']]
    for j, g in enumerate(af['fail_groups']):
        r = ra.role0_group(fr['du'][j], fr['ks'][j], fr['present'][j])
        assert r['words'] == g['role0_words'] and r['flagged'] == g['flagged_frames'] and r['n_flagged'] == g['frames_flagged']
    # a flagged frame in an accepted group is printed as codec_audit_mismatch (decoder stub that flags one role-0 frame)
    t = dev_table_du('dec4merged')

    def flag_first(frames, keep):
        out = np.zeros((frames.shape[0], 33), np.uint8)
        out[0, 1] = 1                                            # bfi of slot 0 (a role-0 frame)
        return out
    g2, e2 = ra.role0_gate(t, None, flag_first)
    mism = [a_ for a_ in e2['anomalies'] if a_['name'] == 'codec_audit_mismatch']
    assert len(mism) == 1 and len(mism[0]['counters']) == g2['M8HI']['groups_with_flag'] + g2['M8LO']['groups_with_flag'] > 0
    assert g2['M8HI']['groups_tested'] == gate['M8HI']['groups_tested']
    # a choice -1 group with no flagged frame is the anomaly audit_failure_not_reproduced
    g3, e3 = ra.role0_gate(t, fail_rows_dec4(), lambda frames, keep: np.zeros((frames.shape[0], 33), np.uint8))
    nr = [a_ for a_ in e3['anomalies'] if a_['name'] == 'audit_failure_not_reproduced']
    assert nr == [{'name': 'audit_failure_not_reproduced', 'counters': [44406142, 44406809, 44407005, 44407245]}]
    assert g3['audit_failed']['groups_with_flag'] == 0 and g3['audit_failed']['groups_tested'] == 4
    # no choice -1 rows: the audit_failed row is absent (null), not an empty row
    assert ra.role0_gate(t, {'counters': np.zeros(0, np.int64), 'ks': np.zeros((0, 16), np.uint8),
                             'du': np.zeros((0, 3, 716), np.uint8), 'present': np.zeros((0, 3), bool)},
                         lambda frames, keep: np.zeros((frames.shape[0], 33), np.uint8))[0]['audit_failed'] is None
    # the visibility table of 7.5 (merged Dec-4 pair): one wrong byte j of ks[0..10] in the M8HI V groups that hold a transform
    # role-0 word, numpy default_rng([20261207, set_index = 2, counter, j]), one draw per (group, j), redrawn if equal
    res = audited('dec4merged')[2]
    strata = t.stratum_names()
    sel = [i for i in range(len(t)) if strata[i] == 'M8HI' and str(res.status[i]) == 'V'
           and ra.has_transform_role0(t.modes[i], t.present[i])]
    want = J('role0_gate.json')['power']['dec4merged']
    for j in range(11):
        agg = {'n': 0, 'any': 0, 'transform': 0, 'tcx20': 0, 'hq': 0, 'acelp': 0}
        for i in sel:
            rng = np.random.default_rng([20261207, 2, int(t.counters[i]), j])
            v = int(rng.integers(0, 256))
            while v == int(t.ks[i, j]):
                v = int(rng.integers(0, 256))
            ks = t.ks[i].copy()
            ks[j] = v
            r = ra.role0_group(t.du[i], ks, t.present[i])
            agg['n'] += 1
            agg['any'] += int(r['n_flagged'] > 0)
            fl = r['flagged']
            agg['transform'] += int(bool(fl.get('TCX20', 0) or fl.get('HQ', 0)))
            agg['tcx20'] += int(bool(fl.get('TCX20', 0)))
            agg['hq'] += int(bool(fl.get('HQ', 0)))
            agg['acelp'] += int(bool(fl.get('ACELP', 0)))
        assert {k: v for k, v in agg.items() if v or k == 'n'} == want[str(j)], j


# ----------------------------------------------------------------------------------------------------------------
# TS22: shuffled-key unit test
# ----------------------------------------------------------------------------------------------------------------
def test_TS22():
    sj = J('shuffle_test.json')['sets']
    for name in SETS:
        t, _, base = audited(name)
        r = ra.shuffle_test(t, model(), base=base)
        fx = sj[name]
        assert (r['S'], r['pairs'], r['swapped_groups']) == (fx['S'], fx['pairs'], fx['swapped_groups']), name
        assert r['before'] == fx['before'] and r['after'] == fx['after'], name
        # no V and no D among the swapped groups
        assert r['after'].get('V', 0) == 0 and r['after'].get('D', 0) == 0, (name, r['after'])
        assert sum(r['after'].values()) == r['swapped_groups']
    # the pair recipe: keys swapped between order[0], order[1], ... of the permuted M8HI list; equal keys skipped; odd last stays
    t = table_of('dev1246')
    S = [int(i) for i in np.flatnonzero(t.m8hi())]
    order = [int(i) for i in np.random.default_rng(20261205).permutation(S)]
    r = ra.shuffle_test(t, model())
    assert r['S'] == len(S) and r['pairs'] == len(S) // 2 and r['swapped_groups'] == 2 * (len(S) // 2)
    assert order[0] != order[1]
    # a swapped key is wrong in every byte that differs: the swap with equal keys is skipped
    ks = t.ks.copy()
    ks[order[1]] = ks[order[0]]
    t2 = ra.Table(t.counters, ks, t.margin8, t.tails, t.modes)
    r2 = ra.shuffle_test(t2, model())
    assert r2['pairs'] <= r['pairs'] and r2['after'].get('V', 0) == 0 and r2['after'].get('D', 0) == 0


# ----------------------------------------------------------------------------------------------------------------
# TS20: sentences
# ----------------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=None)
def truth_variants():
    return J('role1_truth_dev.json')['variants']


def sentence_text(truth, prefix=''):
    r = ra.render_sentences(truth, prefix)
    return ' '.join([r['headline']] + list(r['fb_sentences'].values()) + [r['rr_sentence']])


def test_TS20():
    sj = J('sentences_dev.json')
    # the templates are the fixture's, verbatim
    assert ra.TEMPLATES == sj['templates']
    prefix = 'Feasibility on development data (not evidence for this capture): '
    assert ra.W7_PREFIX == prefix
    # the three development rows: headline, fb sentences, rr result, reason and sentence from role1_truth_dev.json only
    for name in SETS:
        got = ra.render_sentences(truth_rows()[name], prefix)
        assert got == sj['rows'][name], name
    # the four variants (hand-changed fields); the planted-control variant is FB3 in the truth fixture and in 6.6, while
    # sentences_dev.json shows FB2 for it: the generated sentence follows the spec text
    for v, truth in truth_variants().items():
        got = ra.render_sentences(truth, prefix)
        want = sj['variants'][v]
        if v == 'dev0448_planted_control_failed':
            assert list(got['fb_sentences']) == ['FB3'] and got['fb_sentences']['FB3'] == truth['fb_statement']
            assert got['headline'] == want['headline'] == prefix
            assert got['rr_sentence'] == want['rr_sentence'] and got['rr_result'] == 'RR0'
        else:
            assert got == want, v
    # every field of every template resolves through the field map and through nothing else
    overrides = {'k', 'n', 'reason'}
    for name, tpl in ra.TEMPLATES.items():
        for f in ra.template_fields(tpl):
            assert f in ra.FIELD_MAP or f in overrides, (name, f)
    with pytest.raises(KeyError):
        ra.fill('<not_a_field>', truth_rows()['dev1246'])
    row = dict(truth_rows()['dev1246'])
    # as_built and gated RFS
    h = ra.headline_parts(row)
    assert ra.fill(ra.TEMPLATES['RFS_as_built'], row) in h and not any(p.startswith('The receiver applies role-1 fill') for p in h)
    gated = dict(row, rf_gate='gated', rf_conformance={'id': 'TS-RF-1', 'sha256': 'a' * 64})
    hg = ra.headline_parts(gated)
    assert any(p.startswith('The receiver applies role-1 fill and role-2 and role-3 solved slots only in M8-usable groups '
                            '(M8HI and idle; rule RF; conformance test TS-RF-1, sha256 ' + 'a' * 64 + ');') for p in hg)
    assert not any(p.startswith('The shipped receiver as built') for p in hg)
    # RFS gated needs its conformance fields: without them the sentence cannot be filled
    with pytest.raises(KeyError):
        ra.headline_parts(dict(row, rf_gate='gated', rf_conformance=None))
    # FB2 differs by rf_gate: "does not apply it" (as_built) against "applies it ... only in M8-usable groups" (gated)
    nm = truth_variants()['dev1246_not_measured_margin8_missing']
    assert 'the receiver as built does not apply it to role-1 fill or to role-2 and role-3 solved slots.' in \
        ra.render_fb2(nm)
    assert 'the receiver as built applies it to role-1 fill and to role-2 and role-3 solved slots only in M8-usable groups.' in \
        ra.render_fb2(dict(nm, rf_gate='gated'))
    assert '(reason: dev1246:margin8_missing)' in ra.render_fb2(nm)
    # SENS and SENS_withdrawn; P1S with and without the not-tested clause
    assert any(p.startswith('Cluster-level sensitivity: ') for p in h) and not any('withdrawn' in p for p in h)
    wd = truth_variants()['dev0448_invariance_failed_gated_p1_not_tested']
    hw = ra.headline_parts(wd)
    assert any(p.startswith('Cluster-level sensitivity withdrawn (cluster-id invariance failed: ') for p in hw)
    assert not any(p.startswith('Groups of one carousel text') or p.startswith('Cluster-level sensitivity: ') for p in hw)
    assert ra.TEMPLATES['P1S_untested'] in hw and any(p.startswith('This CRC-verifies the 16-byte key') for p in hw)
    assert ra.TEMPLATES['P1S_untested'] not in h                        # a supported family: no not-tested clause
    # a withdrawn P1 (FB4) drops the P1S sentence: FB4 is printed instead
    f4 = truth_variants()['dev0448_codec_gate_fb4']
    hf = ra.headline_parts(f4)
    assert not any(p.startswith('This CRC-verifies') for p in hf) and ra.TEMPLATES['P1S_untested'] not in hf
    assert ra.render_fb4(f4).startswith('The codec-gate false-alarm rate among CRC-verified groups at 3205 kHz was 6 of 179 (3.36 %)')
    assert 'FB4' in ra.fb_sentences(f4)
    # FB1 only when F_cons > 0; the x_c clause only when the cluster line stands
    assert 'FB1' in ra.fb_sentences(row) and ', in 1 text(s).' in ra.render_fb1(row)
    assert ', in ' not in ra.render_fb1(wd).split('. The bound')[0]
    clean = json.loads(json.dumps(row))
    clean['counts']['M8HI'].update({'F_cons': 0, 'F': 0, 'Uc': 0})
    assert 'FB1' not in ra.fb_sentences(clean)
    # the headline of a frequency that is not measured is empty; HL1 to END only for measured frequencies
    assert ra.headline_parts(nm) == [] and ra.headline_parts(f4)[0].startswith('Role-1 key bytes 12-15, 3205 kHz')
    # forbidden words of W2 absent outside the one negation of FB1; the W9 phrases absent; "verified" only as CRC-verified
    texts = [sentence_text(t, prefix) for t in list(truth_rows().values()) + list(truth_variants().values())]
    for tx in texts:
        low = tx.lower().replace('no reading of it as error-free is permitted', '')
        for w in ra.FORBIDDEN_WORDS:
            assert w not in low, w
        for ph in ra.FORBIDDEN_PHRASES:
            assert ph not in low, ph
        # W1: "verified" only as CRC-verified (or the fixed P1S wording "the <V> verified groups"); D never verified
        import re
        rest = re.sub(r'CRC-verif(?:ied|ies)|\d+ verified groups', '', tx)
        assert 'verified' not in rest and 'dictionary-verified' not in tx and 'dictionary verified' not in tx
    assert ra.FORBIDDEN_WORDS == ('accurate', 'exact', 'error-free', 'zero errors', 'correct keys', 'guaranteed', 'proved')
    # W6: F_cons and F are both printed; W1: D is "dictionary-confirmed"-style wording in DICT
    for t in truth_rows().values():
        hl = ra.headline_parts(t)[0]
        assert '(%d if groups cleared by attribution are not counted)' % t['counts']['M8HI']['F'] in hl
    # the sentences are generated from the JSON only: changing a count changes the sentence, nothing else is consulted
    alt = json.loads(json.dumps(row))
    alt['counts']['M8HI']['V'] += 1
    assert ra.headline_parts(alt)[0] != ra.headline_parts(row)[0]
    # the S-bound is never quoted without its assumption sentence (the report text prints both together)
    assert 'It assumes that real wrong keys are detected at the planted rate d_lo.' in ra.SBOUND_SENTENCE
    # the 0.17 percent bound is only quoted with the batch-harness wording
    for tx in texts:
        if '0.17 percent' in tx:
            assert 'belongs to the batch harness and is not claimed for this gate' in tx


# ----------------------------------------------------------------------------------------------------------------
# TS21: RR
# ----------------------------------------------------------------------------------------------------------------
def test_TS21():
    # RR0: not measured
    assert ra.rr_of(False, 0, None, False) == ('RR0', None) and ra.rr_of(False, 3, 0.5, True) == ('RR0', None)
    # RR1: F = 1; H_g just above 0.02; FB4; the order of the reasons is F_ge_1, Hg_above_2pct, FB4
    assert ra.rr_of(True, 1, 0.001, False) == ('RR1', 'F_ge_1')
    assert ra.rr_of(True, 0, 0.0200001, False) == ('RR1', 'Hg_above_2pct')
    assert ra.rr_of(True, 0, 0.0001, True) == ('RR1', 'FB4')
    assert ra.rr_of(True, 1, 0.03, True) == ('RR1', 'F_ge_1')
    assert ra.rr_of(True, 0, 0.03, True) == ('RR1', 'Hg_above_2pct')
    # RR2: H_g exactly 0.02 unrounded gives RR2 (the rounded 2.00 is not what is tested)
    assert ra.rr_of(True, 0, 0.02, False) == ('RR2', None) and ra.rr_of(True, 0, 0.0, False) == ('RR2', None)
    assert ra.rr_of(True, 0, 0.0199999999, False) == ('RR2', None)
    # zero failures at n_crc 148 give RR1 and at 149 give RR2 (u(0, 148) = 2.0038 %, u(0, 149) = 1.9905 %)
    assert ra.rr_of(True, 0, ra.ub(0, 148), False) == ('RR1', 'Hg_above_2pct')
    assert ra.rr_of(True, 0, ra.ub(0, 149), False) == ('RR2', None)
    bd = J('derived.json')['rr_zero_failure_boundary']
    assert bd['largest_n_crc_for_RR1_at_zero_failures'] == 148
    for r in bd['rows']:
        measured = ra.tier_of(r['n_crc'], r['n_crc']) != 'not measured'
        got = ra.rr_of(measured, r['F'], ra.ub(0, r['n_crc']), False)
        assert got == (r['result'], r['reason']), r
        assert ra.pct_up(ra.ub(0, r['n_crc'])) == r['H_g_pct_up']
    # the three development rows give RR2, RR2, RR1 (Dec-4 merged: H_g 2.63 %, F = 0, Hg_above_2pct)
    want = {'dev0448': ('RR2', None), 'dev1246': ('RR2', None), 'dec4merged': ('RR1', 'Hg_above_2pct')}
    for name in SETS:
        hi = counts_of(name)['M8HI']
        h_g = ra.ub(hi['F_cons'], hi['n_crc'])
        assert ra.rr_of(True, hi['F'], h_g, False) == want[name], name
        assert (truth_rows()[name]['rr_result'], truth_rows()[name]['rr_reason']) == want[name]
    # the sentences: RR0 (also for grammar_unverified and every other not-measured outcome), RR1 with the reason, RR2
    t1246 = truth_rows()['dev1246']
    assert ra.render_rr(t1246) == ('The audit does not contradict default-on role-1 fill from M8HI groups at 6140 kHz: F = 0, '
                                   'H_g = 0.86 % over 554 groups (tier bounded). This is not a bound-based pass.')
    r1 = ra.render_rr(truth_rows()['dec4merged'])
    assert r1.startswith('The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: '
                         'Hg_above_2pct): at least one failure, or the group-level bound above 2.00 percent, which at zero '
                         'failures happens for n_crc <= 148.')
    assert r1.endswith('The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).')
    r0 = ra.render_rr(truth_variants()['dev1246_not_measured_margin8_missing'])
    assert r0 == ('Role-1 accuracy was not measured at 6140 kHz; the policy table for role-1 fill is unchanged and its accuracy is '
                  'reported as not measured.')
    # RR through the pipeline: grammar-unverified is RR0 with the policy unchanged
    tr = evaluate(sections_table(29).table()).truth
    assert tr['reasons'] == ['grammar_unverified'] and tr['rr_result'] == 'RR0' and tr['rr_reason'] is None
    assert tr['rr_sentence'].startswith('Role-1 accuracy was not measured at 6140 kHz')
    # RR is a report sentence only: nothing in the truth file changes with it (no policy key exists)
    assert 'policy' not in ' '.join(tr)
    assert ra.rr_of(True, 0, 0.5, False)[0] == 'RR1' and ra.rr_of(True, 0, None, False) == ('RR2', None)


# ----------------------------------------------------------------------------------------------------------------
# TS23 to TS25 helpers
# ----------------------------------------------------------------------------------------------------------------
def zero_decode(frames, keep):
    return np.zeros((frames.shape[0], 33), np.uint8)


def dev_input(name, table=None):
    row = truth_rows()[name]
    blk = {'block_id': name, 'manifest_sha256': None, 'report_sha256': None, 'outputs': {}, 'valid': True,
           'partial': False, 'measured': True, 'reasons': [], 'b0_utc_date': None, 'start_ms': None, 'end_ms': None,
           'in_m': True, 'read': None, 'hashes': None}
    return ra.FreqInput(row['frequency_khz'], [blk], name, None, None, None, dict(row['interpreter']), 'as_built', None,
                        table=table if table is not None else table_of(name), dev=True)


def same_shape(a, b, path=''):
    """The key sets of the dicts of a and b are equal, recursively, where both sides are dicts."""
    if isinstance(a, dict) and isinstance(b, dict):
        assert set(a) == set(b), (path, sorted(set(a) ^ set(b)))
        for k in a:
            same_shape(a[k], b[k], path + '.' + k)


def values_close(a, b, path=''):
    if isinstance(a, dict) and isinstance(b, dict):
        assert set(a) == set(b), (path, sorted(set(a) ^ set(b)))
        for k in a:
            values_close(a[k], b[k], path + '.' + k)
    elif isinstance(a, list) and isinstance(b, list):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            values_close(x, y, '%s[%d]' % (path, i))
    elif isinstance(a, float) or isinstance(b, float):
        assert a is not None and b is not None and close(a, b, 1e-9), (path, a, b)
    else:
        assert a == b, (path, a, b)


TOP_KEYS_38 = {
    'anomalies', 'blocks', 'blocks_measured', 'bounds', 'capture_id', 'control', 'correlation_caveat', 'counts', 'coverage',
    'exposure', 'fb_statement', 'frequency_khz', 'gates', 'inputs', 'interpreter', 'measured', 'mixed_rx', 'model_sha256',
    'near_fill', 'nights', 'parameters', 'per_night', 'pins', 'reasons', 'rescue', 'rf_conformance', 'rf_gate',
    'role0_audit_wording', 'role0_gate', 'rr_reason', 'rr_result', 'rr_sentence', 'session_manifest_sha256', 'shares',
    'status_csv_sha256', 't8', 'tier', 'tier_c'}


def out_hashes(results):
    return {p.name: sha_of(p) for p in sorted(results.iterdir()) if p.is_file()}


# ----------------------------------------------------------------------------------------------------------------
# TS23: determinism
# ----------------------------------------------------------------------------------------------------------------
def assert_sorted_keys(text):
    """Every JSON object of text lists its keys in ascending order (checked on the order of the file, not on a re-dump)."""
    def hook(pairs):
        keys = [k for k, _v in pairs]
        assert keys == sorted(keys), keys
        return dict(pairs)
    return json.loads(text, object_pairs_hook=hook)


def test_TS23(tmp_path):
    import re
    spec = BlockSpec('B-20261212-0', freqs=(KHZ, 6155))
    tr = Tree(tmp_path / 'det', [spec])
    results = []
    for jobs in (1, 1, 2):
        assert tr.run(jobs=jobs, run_codec=True, decode=zero_decode) == 0
        results.append(out_hashes(tr.results))
    names = sorted(results[0])
    assert names == ['role1_manifest.json', 'role1_report_6140.txt', 'role1_report_6155.txt', 'role1_truth_6140.json',
                     'role1_truth_6155.json', 'runtime.json', 'status_6140.csv', 'status_6155.csv']
    for r in results[1:]:
        assert {k: v for k, v in r.items() if k != 'runtime.json'} == {k: v for k, v in results[0].items()
                                                                       if k != 'runtime.json'}, 'outputs differ between runs'
    # the manifest lists the sha256 of every output but itself and runtime.json, with no timestamp
    man = json.loads((tr.results / 'role1_manifest.json').read_text())
    assert man['files'] == {k: v for k, v in results[0].items() if k not in ('role1_manifest.json', 'runtime.json')}
    assert man['session_manifest_sha256'] == sha_of(tr.session)
    # ASCII only, LF line ends, sorted keys, no timestamp (runtime.json is the one non-deterministic file)
    ts = re.compile(r'\d{4}-\d\d-\d\d[T ]\d\d:\d\d')
    for p in sorted(tr.results.iterdir()):
        raw = p.read_bytes()
        assert raw.isascii() and b'\r' not in raw and b'\t' not in raw, p.name
        if p.name == 'runtime.json':
            assert 'elapsed_s' in json.loads(raw)
            continue
        assert not ts.search(raw.decode()), p.name
        if p.suffix == '.json':
            assert raw == ra.dumps_json(json.loads(raw)).encode(), p.name       # sorted keys, indent 1, final newline
            # the same property spelled without the module: every object of the file lists its keys in sorted order, and the
            # text is the sorted, indented dump of what it holds
            assert_sorted_keys(raw.decode())
            assert raw == (json.dumps(json.loads(raw), sort_keys=True, indent=1, ensure_ascii=True) + '\n').encode(), p.name
    # runtime.json is the only file that may differ: the others do not mention time
    assert 'time' not in ' '.join(json.loads((tr.results / 'role1_truth_6140.json').read_text()))
    # PYTHONHASHSEED and process do not matter: two fresh interpreters with different hash seeds give the same hashes
    prog = ("import sys; sys.path.insert(0, %r); sys.path.insert(0, %r); import role1_audit as ra; "
            "sys.exit(ra.run_audit(%r, %r, %r, root=%r, blocks_dir=%r, interpreter=%r, traced_sha=%r, run_codec=False))")
    g_root, g_sha = good_root()
    got = []
    for seed in ('1', '2'):
        out = tmp_path / ('proc' + seed)
        env = dict(os.environ, PYTHONHASHSEED=seed, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
        cp = subprocess.run([sys.executable, '-c', prog % (str(HERE), str(REPO / 'scripts'), str(tr.session), str(tr.out),
                                                           str(out), str(g_root), str(tr.blocks_dir), dict(PINNED), g_sha)],
                            env=env, capture_output=True, text=True, timeout=300)
        assert cp.returncode == 0, cp.stderr
        got.append({k: v for k, v in out_hashes(out).items() if k != 'runtime.json'})
    assert got[0] == got[1]
    # the module is importable without side effects: no output, no file, no environment change
    cp = subprocess.run([sys.executable, '-c', 'import sys; sys.path.insert(0, %r); import role1_audit; '
                         'print(len(sys.modules.get("scipy.stats", []) or []))' % str(HERE)],
                        capture_output=True, text=True, timeout=120, cwd=str(tmp_path))
    assert cp.returncode == 0 and cp.stdout.strip() == '0' and cp.stderr == '' and list(tmp_path.glob('*.json')) == []
    # a frequency that is run twice in memory gives the same truth
    t = table_of('dev1246')
    a = ra.dumps_json(ra.evaluate_frequency(dev_input('dev1246'), model(), None, False).truth)
    b = ra.dumps_json(ra.evaluate_frequency(dev_input('dev1246', t), model(), None, False).truth)
    assert a == b


# ----------------------------------------------------------------------------------------------------------------
# TS24: entry point
# ----------------------------------------------------------------------------------------------------------------
def test_TS24(tmp_path, capsys):
    g_root, g_sha = good_root()
    # exit 0: a normal run, also when a frequency is not measured
    tr = Tree(tmp_path / 'ep0', [BlockSpec('B-20261212-0', freqs=(KHZ, 6155))])
    tr.specs[0].entry_extra = {6155: {'valid': False}}
    tr.write()
    assert tr.run() == 0
    t_ok, t_no = tr.truth(6140), tr.truth(6155)
    assert t_ok['measured'] is True and t_no['measured'] is False         # a refused frequency writes its file
    assert t_no['reasons'] == ['B-20261212-0:valid_false'] and t_no['fb_statement'].startswith('Role-1 key bytes 12-15')
    assert (tr.results / 'role1_report_6155.txt').is_file() and 'role1_refusal.json' not in tr.outputs()
    # exit 2: a refusal before any frequency ran, the only output is role1_refusal.json {reasons}
    assert tr.run(interpreter={'python': '3.13.0', 'numpy': '1', 'scipy': '1'}) == 2
    assert tr.outputs() == ['role1_refusal.json'] and tr.refusal() == {'reasons': ['interpreter_mismatch']}
    # exit 3: an internal error (a keys file without ks cannot be read as written), nothing is written
    sp = BlockSpec('B-20261212-0')
    sp.drop_keys_fields = ('ks',)
    tr3 = Tree(tmp_path / 'ep3', [sp])
    assert tr3.run() == 3
    assert not (tr3.results / 'role1_refusal.json').exists() and not list(tr3.results.glob('role1_truth_*'))
    # --rf-gate defaults to as_built; gated needs the conformance test id and sha256 and a receiver_m8.py row in the pin table
    tr = Tree(tmp_path / 'rf', [BlockSpec('B-20261212-0')])
    assert tr.run() == 0 and tr.truth()['rf_gate'] == 'as_built' and tr.truth()['rf_conformance'] is None
    assert tr.run(rf_gate='gated') == 2 and tr.refusal() == {'reasons': ['rf_gate_refused']}
    assert tr.run(rf_gate='gated', conformance_id='TS-RF-1') == 2
    assert ra.RECEIVER_M8_SHA256 == sha_of(REPO / ra.RECEIVER_M8_PATH)
    _orig_rm8 = ra.RECEIVER_M8_SHA256
    try:
        ra.RECEIVER_M8_SHA256 = None
        assert tr.run(rf_gate='gated', conformance_id='TS-RF-1', conformance_sha='a' * 64) == 2
    finally:
        ra.RECEIVER_M8_SHA256 = _orig_rm8
    rroot_real = make_root(tmp_path / 'rfroot_real')
    rm8_real = rroot_real / ra.RECEIVER_M8_PATH
    rm8_real.parent.mkdir(parents=True, exist_ok=True)
    rm8_real.write_bytes((REPO / ra.RECEIVER_M8_PATH).read_bytes())
    assert tr.run(rf_gate='gated', conformance_id='TS-RF-1', conformance_sha='a' * 64, root=rroot_real, traced_sha=g_sha) == 0
    rroot = make_root(tmp_path / 'rfroot')
    rm8 = rroot / ra.RECEIVER_M8_PATH
    rm8.parent.mkdir(parents=True, exist_ok=True)
    rm8.write_text('# a stand-in for receiver_m8.py\n')
    m8sha = sha_of(rm8)
    assert tr.run(rf_gate='gated', conformance_id='TS-RF-1', conformance_sha='a' * 64, root=rroot, traced_sha=g_sha,
                  receiver_m8_sha=m8sha) == 0
    t = tr.truth()
    assert t['rf_gate'] == 'gated' and t['rf_conformance'] == {'id': 'TS-RF-1', 'sha256': 'a' * 64}
    assert 'conformance test TS-RF-1, sha256 ' + 'a' * 64 in (tr.results / ('role1_report_%d.txt' % KHZ)).read_text()
    flip_byte(rm8)
    assert tr.run(rf_gate='gated', conformance_id='TS-RF-1', conformance_sha='a' * 64, root=rroot, traced_sha=g_sha,
                  receiver_m8_sha=m8sha) == 2                                 # the file does not match its pin row
    # the command line: required options, --jobs 1|2, no option selects frequencies or blocks
    for argv in ([], ['--session-manifest', 'x'], ['--jobs', '3', '--session-manifest', 'x', '--out-root', 'y', '--out', 'z'],
                 ['--rf-gate', 'maybe', '--session-manifest', 'x', '--out-root', 'y', '--out', 'z'],
                 ['--frequency', '6140', '--session-manifest', 'x', '--out-root', 'y', '--out', 'z'],
                 ['--block', 'b1', '--session-manifest', 'x', '--out-root', 'y', '--out', 'z']):
        with pytest.raises(SystemExit) as ei:
            ra.main(argv)
        assert ei.value.code == 2, argv
    capsys.readouterr()
    # main with the seams of the tests: exit code 0, and --jobs 2 gives the same outputs as --jobs 1
    tr = Tree(tmp_path / 'main', [BlockSpec('B-20261212-0', freqs=(KHZ, 6155))])
    shutil.rmtree(tr.results, ignore_errors=True)
    rc = ra.main(['--session-manifest', str(tr.session), '--out-root', str(tr.out), '--out', str(tr.results), '--jobs', '2'],
                 root=g_root, blocks_dir=tr.blocks_dir, interpreter=dict(PINNED), traced_sha=g_sha, run_codec=False)
    assert rc == 0 and sorted(tr.outputs())[:2] == ['role1_manifest.json', 'role1_report_6140.txt']
    # --selftest FIXTUREDIR writes nothing under results/ and regenerates the fixtures of 7.0
    before = {str(p): sha_of(p) for p in sorted((HERE / 'results').rglob('*')) if p.is_file()}
    rc = ra.main(['--selftest', str(FIX)], root=g_root, interpreter=dict(PINNED), traced_sha=g_sha)
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out['ok'] is True and sorted(out['sets']) == sorted(SETS)
    assert all(all(v.values()) for v in out['sets'].values())
    after = {str(p): sha_of(p) for p in sorted((HERE / 'results').rglob('*')) if p.is_file()}
    assert before == after
    # the self-test is refused under another interpreter, and reports a failure (exit 1) when a fixture does not reproduce
    rc = ra.main(['--selftest', str(FIX)], root=g_root, interpreter={'python': '3.13.0', 'numpy': '1', 'scipy': '1'},
                 traced_sha=g_sha)
    assert rc == 2 and json.loads(capsys.readouterr().out) == {'refusal': ['interpreter_mismatch']}
    fx = tmp_path / 'fixtures'
    shutil.copytree(FIX, fx, ignore=shutil.ignore_patterns('tierc_*', 'loss_sim.json'))
    txt = (fx / 'status_dev1246.csv').read_text().splitlines()
    (fx / 'status_dev1246.csv').write_text('\n'.join(txt[:5] + [txt[5].replace(',V,', ',N,', 1)] + txt[6:]) + '\n')
    rc = ra.main(['--selftest', str(fx)], root=g_root, interpreter=dict(PINNED), traced_sha=g_sha)
    out = json.loads(capsys.readouterr().out)
    assert rc == 1 and out['ok'] is False and out['sets']['dev1246']['status_csv_identical'] is False
    assert out['sets']['dev0448']['status_csv_identical'] is True
    # the command line under this interpreter (no seam): refused as interpreter_mismatch unless this is the pinned stack
    cp = subprocess.run([sys.executable, str(HERE / 'role1_audit.py'), '--selftest', str(FIX)], capture_output=True, text=True,
                        timeout=300)
    if ra.interpreter_ok(ra.current_interpreter()):
        assert cp.returncode in (0, 2)
    else:
        assert cp.returncode == 2 and 'interpreter_mismatch' in cp.stdout
    venv = REPO / 'work' / 'venv311' / 'bin' / 'python'
    if venv.is_file() and TRACED.is_file():
        cp = subprocess.run([str(venv), str(HERE / 'role1_audit.py'), '--selftest', str(FIX)], capture_output=True, text=True,
                            timeout=600)
        assert cp.returncode == 0, cp.stdout + cp.stderr
        assert json.loads(cp.stdout)['ok'] is True


# ----------------------------------------------------------------------------------------------------------------
# TS25: output keys (3.8)
# ----------------------------------------------------------------------------------------------------------------
# 3.8, field by field: where each field of the templates of 6.5, 6.6 and 6.9 comes from (transcribed from the spec)
SPEC_FIELD_MAP = {
    'freq': 'frequency_khz', 'id': 'capture_id', 'nights': 'nights', 'n_meas': 'blocks_measured.n',
    'n_blocks': 'blocks_measured.m', 'n_acc': 'counts.M8HI.accepted', 'V': 'counts.M8HI.V', 'F': 'counts.M8HI.F',
    'F_cons': 'counts.M8HI.F_cons', 'n_crc': 'counts.M8HI.n_crc', 'N_c': 'counts.M8HI.N_c',
    'gpt': 'counts.M8HI.groups_per_text', 'D': 'counts.M8HI.D', 'Uc': 'counts.M8HI.Uc', 'n_aud': 'counts.M8HI.audited',
    'x_c': 'counts.M8HI.x_c', 'cov': 'coverage.audit.pct', 'H_g': 'bounds.H_g.pct', 'A_g': 'bounds.A_g.pct',
    'H_c': 'bounds.H_c.pct', 'A_c': 'bounds.A_c.pct', 'h': 'bounds.H_g.pct', 'Dshare': 'shares.D.pct',
    'Ucshare': 'shares.Uc.pct', 'ids': 'gates.invariance.ids', 'texts': 'gates.invariance.texts',
    'n_lo': 'exposure.role1_acelp_words.M8LO', 'n_all': 'exposure.role1_acelp_words.all', 's_lo': 'exposure.m8lo_share.pct',
    'g_lo': 'counts.M8LO.accepted', 'F_lo': 'counts.M8LO.F_cons', 'n_crc_lo': 'counts.M8LO.n_crc',
    'conf_id': 'rf_conformance.id', 'sha': 'rf_conformance.sha256', 'rate': 'tier_c.fb4.rate_pct',
    'family': 'tier_c.fb4.family', 'tier': 'tier', 'reason': 'rr_reason'}
# the fields that 3.8 defines per template: <k>, <n> (FB3 and FB4) and <reason> (rr_reason in RR1; the entries of `reasons`
# joined by semicolons in FB2)
SPEC_OVERRIDDEN = {'k', 'n', 'reason'}
COUNT_KEYS_38 = {'accepted', 'V', 'D', 'W', 'U', 'Uc', 'NF', 'N', 'audited', 'n_crc', 'n_crc_adj', 'F', 'F_cons', 'F_nospan',
                 'N_c', 'x_c', 'N_c_adj', 'x_c_adj', 'N_c_aud', 'groups_per_text'}
PARAMETER_KEYS = {'M8_MIN', 'PLAUS', 'coverage_min', 'grammar_min_crc_ok', 'grammar_share_min', 'invariance_ratio_max',
                  'model_sha256', 'near_fill_max', 'near_fill_min', 'planted_min', 'planted_n', 'planted_seed',
                  'planted_spacing_gt', 'rr_hg_max', 'shuffle_seed', 'tier_bounded_n_crc', 'tier_partial_n_crc',
                  'tierc_acelp_flags', 'tierc_tcx20_flags', 'tierc_tested_words', 'tierc_withdraw_n',
                  'tierc_withdraw_rate'}


# section 8 (fixed parameters), value by value; the key names are those of the fixture rows of role1_truth_dev.json
SPEC_PARAMETERS = {
    'M8_MIN': 5.0, 'PLAUS': -10.0, 'coverage_min': 0.8, 'grammar_min_crc_ok': 30, 'grammar_share_min': 0.9,
    'invariance_ratio_max': 1.1, 'model_sha256': 'a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321',
    'near_fill_max': 15, 'near_fill_min': 12, 'planted_min': 30, 'planted_n': 60, 'planted_seed': 20261205,
    'planted_spacing_gt': 4, 'rr_hg_max': 0.02, 'shuffle_seed': 20261205, 'tier_bounded_n_crc': 299,
    'tier_partial_n_crc': 59, 'tierc_acelp_flags': 2, 'tierc_tcx20_flags': 1, 'tierc_tested_words': 3,
    'tierc_withdraw_n': 100, 'tierc_withdraw_rate': 0.02}


def sub_keys_38(t):
    """The sub-keys that 3.8 names, checked on one role1_truth json (a measured one in full, a not measured one where its
    values are null)."""
    assert set(t) == TOP_KEYS_38 and len(TOP_KEYS_38) == 38
    assert set(t['blocks_measured']) == {'n', 'm'} and t['blocks_measured']['n'] <= t['blocks_measured']['m']
    assert t['blocks']
    for e in t['blocks']:
        assert set(e) == {'block_id', 'manifest_sha256', 'report_sha256', 'outputs', 'valid', 'partial', 'measured',
                          'reasons', 'b0_utc_date'}
    assert set(t['bounds']) == {'H_g', 'A_g', 'P_g', 'H_c', 'A_c', 'P_c', 'S_bound', 'd_lo'}
    for k, v in t['bounds'].items():
        assert v is None or set(v) == {'value', 'pct'}, k
    assert set(t['counts']) == {'M8HI', 'M8LO', 'I'} and set(t['counts']['I']) == {'accepted'}
    assert set(t['counts']['M8HI']) == COUNT_KEYS_38 and set(t['counts']['M8LO']) == COUNT_KEYS_38
    assert set(t['coverage']) == {'audit', 'dictionary_extended'}
    assert set(t['gates']) == {'valid', 'grammar', 'invariance'}
    assert set(t['gates']['grammar']) == {'crc_ok', 'parsed', 'pass'} and set(t['gates']['invariance']) == {'ids', 'texts', 'pass'}
    assert set(t['interpreter'] or {'python', 'numpy', 'scipy'}) == {'python', 'numpy', 'scipy'}
    assert set(t['mixed_rx']) == {'count'}
    assert set(t['shares']) == {'D', 'Uc'}
    assert set(t['rescue']) == {'count', 'list', 'choice_minus1'}
    for e in t['rescue']['list'] + t['rescue']['choice_minus1']:
        assert {'counter', 'alt_choice', 'margin5'} <= set(e)
    for e in t['near_fill']:
        assert set(e) == {'counter', 'phase', 'fill_bytes', 'differing_positions'}
        assert 0 <= e['phase'] <= 2 and e['fill_bytes'] in (12, 13, 14, 15)
        assert e['differing_positions'] == sorted(e['differing_positions'])
        assert all(0 <= x <= 15 and x != 0xBB for x in e['differing_positions'])
    assert set(t['parameters']) == PARAMETER_KEYS
    assert t['parameters'] == SPEC_PARAMETERS
    assert t['rf_gate'] in ('as_built', 'gated') and t['rr_result'] in ('RR0', 'RR1', 'RR2')
    assert t['rr_reason'] in (None, 'F_ge_1', 'Hg_above_2pct', 'FB4')
    assert t['rf_conformance'] is None or set(t['rf_conformance']) == {'id', 'sha256'}
    assert t['model_sha256'] == 'a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321'
    if t['control'] is not None:
        assert set(t['control']) == {'planted', 'flagged_adj', 'flagged_cons', 'left_VD', 'per_kind', 'collateral', 'd_hat',
                                     'd_lo', 'status'}
    if t['exposure'] is not None:
        ex = t['exposure']
        assert set(ex) == {'role1_acelp_words', 'm8lo_share', 'by_status', 'role2_acelp_words_M8LO',
                           'role3_acelp_words_M8LO'}
        assert set(ex['role1_acelp_words']) == {'M8HI', 'M8LO', 'I', 'all'} and set(ex['m8lo_share']) == {'value', 'pct'}
        assert set(ex['by_status']) == {'M8HI', 'M8LO'}
    if t['gates']['grammar']['pass'] is not None and t['gates']['invariance']['pass'] is False:
        assert t['bounds']['H_c'] is None and t['bounds']['A_c'] is None and t['bounds']['P_c'] is None
    if t['role0_gate'] is not None:
        assert set(t['role0_gate']) == {'M8HI', 'M8LO', 'I', 'audit_failed'}
        for name, e in t['role0_gate'].items():
            if e is None:                                  # no audit_failed group: the row is absent (null), as in the fixtures
                assert name == 'audit_failed'
                continue
            base_keys = {'groups_tested', 'words', 'flagged_frames', 'groups_with_flag'}
            if name == 'audit_failed':
                assert set(e) == base_keys
            else:
                # the stratum rows of the fixtures hold the four keys of 3.8; a row written by the audit also holds the two
                # numbers of 4.5 (the groups not tested for want of a TCX20 or HQ role-0 word, and the role-0 words of
                # modes 0xE8-0xF7 in them), which the report prints beside the gate
                assert base_keys <= set(e) <= base_keys | {'groups_no_transform_word', 'no_transform_e8f7_words'}
                assert ('groups_no_transform_word' in e) == ('no_transform_e8f7_words' in e)
    if t['tier_c'] is not None:
        assert set(t['tier_c']) == {'families', 'fb4'} and set(t['tier_c']['families']) == {'ACELP', 'TCX20'}
        for e in t['tier_c']['families'].values():
            assert set(e) == {'n', 'k', 'p1_status'} and e['p1_status'] in ('supported', 'not_tested', 'withdrawn')
        assert t['tier_c']['fb4'] is None or set(t['tier_c']['fb4']) == {'family', 'k', 'n', 'rate_pct'}
    if t['t8'] is not None:
        assert set(t['t8']) == {'windows', 'programmes'}
        for r in t['t8'].values():
            assert {'n_crc', 'V', 'F_cons', 'H_g', 'A_g', 'P_g', 'tier', 'windows_qualified', 'windows_total'} <= set(r)
    if t['pins'] is not None:
        assert set(t['pins']) == {'result', 'table'} and t['pins']['result'] == 'ok'
        assert 'work/evs_traced/EVS_dec_traced' in t['pins']['table'] and len(t['pins']['table']) == 7
    if t['per_night'] is not None:
        for r in t['per_night']:
            assert set(r) == {'night', 'blocks', 'accepted_M8HI', 'V', 'D', 'W', 'U', 'Uc', 'NF', 'N', 'n_crc',
                              'clusters_seen', 'clusters_first_seen'}
    assert list(t) == sorted(t)                                               # keys sorted


def resolve(t, path):
    cur = t
    for part in path.split('.'):
        assert isinstance(cur, dict) and part in cur, path
        cur = cur[part]
    return cur


def table_rows(text, title, nrows, start=0):
    """The rows (split on blanks) of the table that starts with the line `title`: its header and nrows rows; the line
    after the table is returned too."""
    lines = text.split('\n')
    i = [j for j, ln in enumerate(lines) if j >= start and ln.startswith(title)][0]
    body = [ln.split() for ln in lines[i + 2:i + 2 + nrows]]
    return body, lines[i + 2 + nrows]


def spec_group_ms(c):
    return 1795934381232 + (c - 44000000) * 1200


def ts25_expected_from_status(csv_text, blocks):
    """T2, T4 and T10 derived from the status csv alone with the rules of 6.3 (blocks: [(date, start_ms, end_ms)])."""
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    hi = [r for r in rows if r['stratum'] == 'M8HI']
    t0 = min(b[1] for b in blocks)
    bins = {}
    for r in hi:
        k = (spec_group_ms(int(r['counter'])) - t0) // 1800000
        bins.setdefault(k, [0, 0])[0 if r['status'] in ('V', 'W', 'Uc', 'U', 'NF', 'D') else 1] += 1
    nights, first = {}, set()
    for b in blocks:
        nights.setdefault(b[0], 0)
        nights[b[0]] += 1
    out = {d: dict(night=d, blocks=nights[d], accepted_M8HI=0, V=0, D=0, W=0, U=0, Uc=0, NF=0, N=0, n_crc=0, seen=set())
           for d in sorted(nights)}
    for r in hi:
        T = spec_group_ms(int(r['counter']))
        blk = [b for b in blocks if b[1] <= T < b[2]]
        d = out[(blk[0] if blk else [b for b in blocks if b[1] <= T][-1])[0]]
        d['accepted_M8HI'] += 1
        if r['status'] in d:
            d[r['status']] += 1
        if r['status'] in ('V', 'W', 'U', 'Uc', 'NF'):
            d['n_crc'] += 1
            d['seen'].add(r['cluster'])
    res = []
    for day in sorted(out):
        d = out[day]
        new = d['seen'] - first
        first |= d['seen']
        res.append([d['night'], d['blocks'], d['accepted_M8HI'], d['V'], d['D'], d['W'], d['U'], d['Uc'], d['NF'], d['N'],
                    d['n_crc'], len(d['seen']), len(new)])
    return sorted(bins.items()), res


def test_TS25(tmp_path):
    import hashlib as hl
    # ---- the exact top-level keys of 3.8 and the sub-keys named there: the fixture rows and variants of 7.0 first
    fx = J('role1_truth_dev.json')
    assert len(TOP_KEYS_38) == 38
    for name, row in list(fx['rows'].items()) + list(fx['variants'].items()):
        assert set(row) == TOP_KEYS_38, name
        sub_keys_38(row)
    # a development row: no session, capture_id is the set name, nights 1, one synthetic block, session keys null
    for name in SETS:
        row = fx['rows'][name]
        assert row['capture_id'] == name and row['nights'] == 1 and len(row['blocks']) == 1
        for k in ('session_manifest_sha256', 'pins', 'per_night', 't8', 'rf_conformance'):
            assert row[k] is None, (name, k)
    # the module produces the same key sets for a development row, for the same fixtures
    for name in ('dev1246', 'dev0448'):
        out = ra.evaluate_frequency(dev_input(name), model(), None, False).truth
        assert set(out) == TOP_KEYS_38
        sub_keys_38(json.loads(ra.dumps_json(out)))
    # ---- the template fields resolve through the field map of 3.8 and through nothing else
    assert ra.FIELD_MAP == SPEC_FIELD_MAP
    for name, tpl in ra.TEMPLATES.items():
        for f in ra.template_fields(tpl):
            assert f in SPEC_FIELD_MAP or f in SPEC_OVERRIDDEN, (name, f)
    base = fx['rows']['dev0448']
    for f, path in SPEC_FIELD_MAP.items():
        assert path.split('.')[0] in TOP_KEYS_38, f
        if f in ('conf_id', 'sha', 'rate', 'family', 'reason'):          # conditional fields: tested below
            continue
        leaf = resolve(base, path)
        assert leaf is not None, (f, path)
        assert ra.fill('<%s>' % f, base) == ('%.2f' % leaf if isinstance(leaf, float) else str(leaf)), f
        # the text follows the one key and nothing else: set it to a sentinel and the sentinel appears, nothing else counts
        t2 = json.loads(json.dumps(base))
        parent = resolve(t2, path.rsplit('.', 1)[0]) if '.' in path else t2
        parent[path.rsplit('.', 1)[-1]] = 'SENTINEL-%s' % f
        assert ra.fill('<%s>' % f, t2) == 'SENTINEL-%s' % f
        with pytest.raises(KeyError):
            ra.fill('<%s>' % f, {})
    # the conditional fields: rf_conformance (RFS gated), tier_c.fb4 (FB4)
    gated = dict(base, rf_gate='gated', rf_conformance={'id': 'X-1', 'sha256': 'b' * 64})
    assert ra.fill('<conf_id>:<sha>', gated) == 'X-1:' + 'b' * 64
    f4 = fx['variants']['dev0448_codec_gate_fb4']
    assert ra.fill('<rate>|<family>', f4) == '3.36|ACELP' and ra.render_fb4(f4).startswith(
        'The codec-gate false-alarm rate among CRC-verified groups at 3205 kHz was 6 of 179 (3.36 %) for ACELP')
    # <k> and <n>: FB3 control.left_VD and control.planted, incomplete FB3 control.planted; FB4 tier_c.fb4.k and .n
    fb3 = json.loads(json.dumps(fx['variants']['dev0448_planted_control_failed']))
    fb3['control']['left_VD'], fb3['control']['planted'] = 5, 58
    assert '(5 of 58 planted groups left CRC-verified or dictionary-confirmed)' in ra.render_fb3(fb3)
    inc = json.loads(json.dumps(fb3))
    inc['control'].update(planted=17, status='incomplete')
    inc['reasons'] = ['planted_control_incomplete']
    assert '(17 planted groups placed, at least 30 required)' in ra.render_fb3(inc)
    f4b = json.loads(json.dumps(f4))
    f4b['tier_c']['fb4'].update(k=9, n=200, rate_pct=4.5)
    assert 'was 9 of 200 (4.50 %) for ACELP' in ra.render_fb4(f4b)
    # <reason>: the entries of `reasons` joined by semicolons (FB2); rr_reason (RR1)
    nm = json.loads(json.dumps(fx['variants']['dev1246_not_measured_margin8_missing']))
    nm['reasons'] = ['b1:valid_false', 'b2:partial']
    assert '(reason: b1:valid_false; b2:partial)' in ra.render_fb2(nm)
    r1 = ra.render_rr(fx['rows']['dec4merged'])
    assert 'rule RR1, reason: ' + fx['rows']['dec4merged']['rr_reason'] + ')' in r1
    r1b = json.loads(json.dumps(fx['rows']['dec4merged']))
    r1b['rr_reason'] = 'SENTINEL-reason'
    assert 'rule RR1, reason: SENTINEL-reason)' in ra.render_rr(r1b)
    # ---- capture_id, nights and not measured frequencies through the entry point: two nights, three frequencies
    a = BlockSpec('B-20261204-0', hi=CUT, freqs=(KHZ, 6155, 6175))
    b = BlockSpec('B-20261205-0', lo=CUT, offset=70000, freqs=(KHZ, 6155, 6175))
    b.entry_extra = {6155: {'valid': False}, 6175: {'valid': False}}
    a.entry_extra = {6175: {'partial': True}}
    tr = Tree(tmp_path / 'keys', [a, b])
    assert tr.run(run_codec=True, decode=zero_decode) == 0
    # (a frequency that is not measured has no per-group table: its truth json and its report text are written, no csv)
    assert tr.outputs() == sorted(['role1_manifest.json', 'runtime.json', 'role1_truth_6175.json', 'role1_report_6175.txt'] + [
        '%s_%d.%s' % (stem, k, ext) for k in (KHZ, 6155) for stem, ext in (
            ('role1_truth', 'json'), ('role1_report', 'txt'), ('status', 'csv'))])
    cid = hl.sha256(tr.session.read_bytes()).hexdigest()[:12]
    truths = {k: tr.truth(k) for k in (KHZ, 6155, 6175)}
    for k, t in truths.items():
        assert t['capture_id'] == cid and len(cid) == 12 and set(t) == TOP_KEYS_38 and t['frequency_khz'] == k
        assert t['session_manifest_sha256'] == hl.sha256(tr.session.read_bytes()).hexdigest()
        sub_keys_38(t)
        assert [e['block_id'] for e in t['blocks']] == ['B-20261204-0', 'B-20261205-0']      # one entry per block, in order
    t = truths[KHZ]
    assert t['measured'] is True and t['nights'] == 2 and t['blocks_measured'] == {'n': 2, 'm': 2}
    assert [e['b0_utc_date'] for e in t['blocks']] == ['2026-12-04', '2026-12-05'] and set(t['inputs']) == {
        'B-20261204-0', 'B-20261205-0'} and all(set(h) == {'keys', 'units', 'units_sidecar', 'groups', 'report',
                                                            'block_manifest'} for h in t['inputs'].values())
    # nights counts the distinct UTC dates of B0 over the measured blocks of the frequency
    t = truths[6155]
    assert t['measured'] is True and t['nights'] == 1 and t['blocks_measured'] == {'n': 1, 'm': 2}
    assert [e['measured'] for e in t['blocks']] == [True, False] and t['blocks'][1]['reasons'] == ['valid_false']
    assert set(t['inputs']) == {'B-20261204-0'} and t['reasons'] == []
    # a frequency that is not measured: written with measured false, the reasons and the FB2 sentence in fb_statement
    t = truths[6175]
    assert t['measured'] is False and t['nights'] == 0 and t['blocks_measured'] == {'n': 0, 'm': 2}
    assert t['reasons'] == ['B-20261204-0:partial', 'B-20261205-0:valid_false'] and t['rr_result'] == 'RR0'
    assert t['fb_statement'] == ('Role-1 key bytes 12-15 were not measured on this capture at 6175 kHz (reason: '
                                 'B-20261204-0:partial; B-20261205-0:valid_false). The only protection that protocol '
                                 'section 7 asks for is the full eight-column margin M8 >= 5.0, which is a filter and not a '
                                 'measurement, and the receiver as built does not apply it to role-1 fill or to role-2 '
                                 'and role-3 solved slots. Any claim about role-1 accuracy rests on development data only '
                                 'and cannot bound this capture.')
    assert t['tier'] == 'not measured' and t['bounds']['H_g'] is None and t['control'] is None and t['per_night'] is None
    assert t['inputs'] == {} and t['gates']['valid'] is False and t['tier_c'] is None and t['t8'] is None
    assert t['rr_sentence'] == ra.fill(ra.TEMPLATES['RR0'], t)
    rep6175 = (tr.results / 'role1_report_6175.txt').read_text()
    assert 'measured: false' in rep6175 and t['fb_statement'] in rep6175 and 'reasons: B-20261204-0:partial; ' in rep6175
    assert t['status_csv_sha256'] is None
    # the manifest hashes every output but itself and runtime.json
    man = json.loads((tr.results / 'role1_manifest.json').read_text())
    assert sorted(man['files']) == sorted(p for p in tr.outputs() if p not in ('role1_manifest.json', 'runtime.json'))
    # ---- T2, T4 and T10 are regenerated from status_<kHz>.csv (and the constants and the block manifests of the report)
    csv_text = (tr.results / ('status_%d.csv' % KHZ)).read_text()
    assert hl.sha256(csv_text.encode()).hexdigest() == truths[KHZ]['status_csv_sha256']
    blocks = [(sp.start_utc[:10], ra.utc_ms(sp.start_utc), ra.utc_ms(sp.end_utc)) for sp in (a, b)]
    bins, nights_rows = ts25_expected_from_status(csv_text, blocks)
    text = (tr.results / ('role1_report_%d.txt' % KHZ)).read_text()
    body, after = table_rows(text, 'T4 Representativeness', len(bins))
    assert body == [[str(k), str(v[0]), str(v[1])] for k, v in bins] and after.startswith('T4 by M8 band')
    assert bins[0][0] == 0 and bins[-1][0] > 40                                  # the second night is 23 h later
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    bands = {'[5,10)': [0, 0], '[10,20)': [0, 0], '[20,inf)': [0, 0]}
    for r in rows:
        if r['stratum'] == 'M8HI':
            m8 = float(r['margin8'])
            bands['[5,10)' if m8 < 10 else '[10,20)' if m8 < 20 else '[20,inf)'][
                0 if r['status'] in ('V', 'W', 'Uc', 'U', 'NF', 'D') else 1] += 1
    body, _ = table_rows(text, 'T4 by M8 band', 3)
    assert body == [[k, str(v[0]), str(v[1])] for k, v in bands.items()]
    body, _ = table_rows(text, 'T10 Per-night companion', len(nights_rows))
    assert body == [[str(x) for x in r] for r in nights_rows]
    pn_keys = ('night', 'blocks', 'accepted_M8HI', 'V', 'D', 'W', 'U', 'Uc', 'NF', 'N', 'n_crc', 'clusters_seen',
               'clusters_first_seen')
    assert [[r[k] for k in pn_keys] for r in truths[KHZ]['per_night']] == nights_rows
    assert nights_rows[1][12] < nights_rows[1][11]                               # the same texts are seen again on night 2
    # T2: the W list, the byte histogram and the F_nospan list come from the csv alone: the fixture csv of Dec-4 merged holds
    # two W rows (M8LO); five M8HI rows are edited into W, Uc, U and NF rows
    src = (FIX / 'status_dec4merged.csv').read_text().splitlines()
    ix = {c: i for i, c in enumerate(src[0].split(','))}
    picks = {1: ('W', '7', '12+14', '-2.500', '8', '1'), 4: ('W', '3', '15', '-9.125', '9', '0'),
             7: ('Uc', '', '', '', '', '0'), 9: ('U', '', '', '', '', '0'), 11: ('NF', '', '', '', '', '1')}
    edited, n_edit = [], 0
    for i, ln in enumerate(src[1:]):
        f = ln.split(',')
        if i in picks and f[ix['stratum']] == 'M8HI':
            f[ix['status']], f[ix['repair_col']], f[ix['repair_bytes']], f[ix['repair_gain']], f[ix['crc_valid_repairs']], \
                f[ix['span12_15']] = picks[i]
            n_edit += 1
        edited.append(','.join(f))
    assert n_edit == 5
    for label, lines in (('fixture', src[1:]), ('edited', edited)):
        text_csv = '\n'.join([src[0]] + lines) + '\n'
        rep = ra.render_report_text(fx['rows']['dec4merged'], status_csv=text_csv)
        recs = list(csv.DictReader(io.StringIO(text_csv)))
        ws = [r for r in recs if r['status'] == 'W']
        assert len(ws) == (2 if label == 'fixture' else 4), label
        wrows, _ = table_rows(rep, 'W groups', len(ws))
        assert wrows == [[r['counter'], r['stratum'], r['repair_col'], r['repair_bytes'], r['repair_gain'],
                          r['crc_valid_repairs']] for r in ws], label
        hist = [0] * 16
        for r in ws:
            for part in r['repair_bytes'].split('+'):
                hist[int(part)] += 1
        assert 'byte histogram of W repairs (bytes 0..15): ' + ' '.join(map(str, hist)) in rep, label
        ns = [r['counter'] for r in recs if r['status'] in ('W', 'Uc', 'U') and r['span12_15'] == '0']
        assert ('F_nospan groups: ' + (', '.join(ns) if ns else 'none')) in rep, label
        assert (len(ns) == 3) == (label == 'edited')
    # without a status table the sections are generated from the JSON alone and say so
    assert 'W groups: none' in ra.render_report_text(fx['rows']['dec4merged'], status_csv=None)


# ----------------------------------------------------------------------------------------------------------------
# properties that the first version of this file left to the module's own arithmetic or did not reach (added after the
# independent audit of role1_audit.py; each test states what it keeps from changing)
# ----------------------------------------------------------------------------------------------------------------
def beta_ub(x, n):
    """u(x, n) of section 5, spelled with scipy directly: the exact one-sided 95 percent bound, 1 when x >= n."""
    from scipy.stats import beta
    return 1.0 if x >= n else float(beta.ppf(0.95, x + 1, n - x))


def beta_lb(k, n):
    """Clopper-Pearson one-sided 95 percent lower bound of 4.1 step 5, 0 for k = 0."""
    from scipy.stats import beta
    return 0.0 if k == 0 else float(beta.ppf(0.05, k, n - k + 1))


def up_pct(v):
    """Section 5 rounding: printed percentage UP to two decimals, ceil(v x 10000 - 1e-9) / 100."""
    return math.ceil(v * 10000 - 1e-9) / 100


def same_vp(got, value):
    """got is {value, pct} of the unrounded value (to 1e-12 relative) with the percentage rounded up."""
    assert got is not None and close(got['value'], value, 1e-12) and got['pct'] == up_pct(value), (got, value)


def test_Uc_needs_a_fully_inside_block_and_U_otherwise():
    # a real record of length 58: four blocks, the fourth is not fully inside (16 x 4 > 58 + 4)
    blocks, rec = real_record(58)
    assert rec.nb == 4 and [ra.fully_inside(k, 58) for k in range(4)] == [True, True, True, False]
    cluster = expected_cluster(rec.R)
    # the group of the error owns blocks 0-2 (W); the group that owns only the partial last block is U, not Uc: it is a
    # suspect of the failing record while another group has the unique repair, but none of its blocks is fully inside
    lay = Layout(base=7000)
    lay.group('gA', JUNK, JUNK, FILLB)
    lay.group('gB', blocks[0], blocks[1], blocks[2], err={12: 0x5A})
    lay.group('gC', blocks[3], JUNK, JUNK)
    res = run_audit_table(lay.table())
    assert [str(s) for s in res.status] == ['N', 'W', 'U']
    assert res.span.tolist() == [False, True, False]
    assert str(res.cluster[1]) == str(res.cluster[2]) == cluster          # U takes the cluster of the failing record
    cs = ra.count_strata(res)['M8HI']
    assert (cs['W'], cs['U'], cs['Uc'], cs['F'], cs['F_cons'], cs['F_nospan']) == (1, 1, 0, 2, 2, 1)
    # the same record with the other suspect owning the fully inside block 0: Uc
    lay = Layout(base=7000)
    lay.group('gA', JUNK, FILLB, blocks[0])
    lay.group('gB', blocks[1], blocks[2], blocks[3], err={12: 0x5A})
    res = run_audit_table(lay.table())
    assert [str(s) for s in res.status] == ['Uc', 'W'] and res.span.tolist() == [True, True]
    assert str(res.cluster[0]) == str(res.cluster[1]) == cluster
    cs = ra.count_strata(res)['M8HI']
    assert (cs['W'], cs['U'], cs['Uc'], cs['F'], cs['F_cons'], cs['F_nospan']) == (1, 0, 1, 1, 2, 0)


def test_cluster_level_bounds_use_their_populations():
    # H_c = u(x_c, N_c) over the texts of the CRC population; P_c = u(x_c, N_c_aud) over the texts of the audited groups, which
    # include a text that only a D group of M8HI carries (its seed is a record of M8LO groups)
    recs = distinct_real_records(6)
    lay = Layout(base=8000)
    for j in range(3):                                           # three clean texts in M8HI (V, V, V)
        r = recs[j][0]
        rec_groups(r, 'v%d' % j, lay)
    rec_groups(recs[3][0], 'f', lay, err_group1={12: 0x5A})      # a failing text in M8HI: W, Uc, Uc
    r = recs[4][0]                                               # a clean text whose three groups are all M8LO
    lay.group('lo0', FILLB, r[0], r[1], margin8=3.0)
    lay.group('lo1', r[2], r[3], r[4], margin8=3.0)
    lay.group('lo2', r[5], JUNK, JUNK, margin8=3.0)
    lay.group('dd', r[1], JUNK, JUNK)                            # M8HI group holding a block of that text: D
    res = run_audit_table(lay.table())
    assert str(res.status[lay.names['dd']]) == 'D' and str(res.status[lay.names['f1']]) == 'W'
    assert str(res.cluster[lay.names['dd']]) == recs[4][1].cluster
    hi = ra.count_strata(res)['M8HI']
    assert (hi['N_c'], hi['x_c'], hi['N_c_aud']) == (4, 1, 5)
    assert (hi['N_c_adj'], hi['x_c_adj']) == (4, 1)
    b = ra.bounds_of(hi, 0.9)
    same_vp(b['H_c'], beta_ub(1, 4))
    same_vp(b['P_c'], beta_ub(1, 5))
    same_vp(b['A_c'], beta_ub(1, 4))
    assert b['H_c']['pct'] != b['P_c']['pct']
    # the group-level analogues: H_g over n_crc, P_g over the audited groups
    same_vp(b['H_g'], beta_ub(hi['F_cons'], hi['n_crc']))
    same_vp(b['P_g'], beta_ub(hi['F_cons'], hi['audited']))
    same_vp(b['A_g'], beta_ub(hi['F'], hi['n_crc_adj']))
    assert hi['audited'] == hi['n_crc'] + hi['D'] and hi['D'] == 1
    # hand-made counts with N_c different from N_c_aud
    c = dict(hi, N_c=40, x_c=2, N_c_aud=47, N_c_adj=39, x_c_adj=1)
    b = ra.bounds_of(c, None)
    same_vp(b['H_c'], beta_ub(2, 40))
    same_vp(b['P_c'], beta_ub(2, 47))
    same_vp(b['A_c'], beta_ub(1, 39))


@lru_cache(maxsize=None)
def rr_world():
    """170 clean records of M8HI (340 V groups) and one failing record whose error group is M8LO (W) while its neighbour is
    M8HI (Uc): in M8HI F = 0 and F_cons = 1. The groups carry ACELP role-1 words in du for the codec gate."""
    lay = sections_table(170)
    blocks, rec = real_record(58)
    lay.group('xA', JUNK, FILLB, blocks[0])
    lay.group('xB', blocks[1], blocks[2], blocks[3], margin8=3.0, err={12: 0x5A})
    t = lay.table()
    n = len(t)
    du = np.zeros((n, 3, 716), np.uint8)
    du[:, :, MP] = 0x60
    t.du = du
    t.present = np.ones((n, 3), bool)
    return lay, t


def flag_every_frame(frames, keep):
    out = np.zeros((frames.shape[0], 33), np.uint8)
    out[:, 1] = 1
    return out


def test_RR_reads_F_not_F_cons_and_FB4_alone_gives_RR1():
    lay, t = rr_world()
    out = ra.evaluate_frequency(freq_input(t), model(), None, False)
    tr = out.truth
    hi = tr['counts']['M8HI']
    assert str(out.status_csv).count(',Uc,') == 1 and tr['counts']['M8LO']['W'] == 1
    assert (hi['F'], hi['Uc'], hi['F_cons'], hi['V']) == (0, 1, 1, 340)
    assert tr['measured'] is True and hi['n_crc'] == 341
    # H_g = u(1, 341) is below 2 percent and F = 0: RR2 (the conservative count F_cons = 1 does not decide RR)
    assert 0 < tr['bounds']['H_g']['value'] <= 0.02
    assert tr['rr_result'] == 'RR2' and tr['rr_reason'] is None
    # the codec gate: a decoder that flags every frame withdraws P1 for ACELP (n = 340 tested V groups, k = 340): FB4 alone
    # gives RR1 with the reason FB4
    out = ra.evaluate_frequency(freq_input(t), model(), flag_every_frame, True)
    tr = out.truth
    assert tr['tier_c']['fb4'] == {'family': 'ACELP', 'k': 340, 'n': 340, 'rate_pct': 100.0}
    assert tr['tier_c']['families']['TCX20']['p1_status'] == 'not_tested'
    assert tr['counts']['M8HI']['F'] == 0 and tr['bounds']['H_g']['value'] <= 0.02
    assert tr['rr_result'] == 'RR1' and tr['rr_reason'] == 'FB4'
    assert 'FB4' in ra.fb_sentences(tr) and 'rule RR1, reason: FB4)' in tr['rr_sentence']


def spec_plant(table):
    """4.1 steps 1-3 transcribed from the spec text and nothing else: returns kept indices, kind numbers and the bytes of the
    modified keys."""
    f32 = np.float32
    S = [i for i in range(len(table)) if not math.isinf(float(table.margin8[i])) and f32(table.margin8[i]) >= f32(5.0)]
    rng = np.random.default_rng(20261205)
    order = rng.permutation(S)
    kept = []
    for i in order:
        i = int(i)
        if all(abs(int(table.counters[i]) - int(table.counters[j])) > 4 for j in kept):
            kept.append(i)
            if len(kept) == 60:
                break
    ks = [bytearray(bytes(r)) for r in table.ks]
    kinds = []

    def new(old):
        v = int(rng.integers(0, 256))
        while v == old:
            v = int(rng.integers(0, 256))
        return v
    for i in kept:
        t = int(rng.integers(0, 3))
        kinds.append(t)
        if t == 0:
            j = 12 + int(rng.integers(0, 4))
            ks[i][j] = new(ks[i][j])
        elif t == 1:
            col = 6 + int(rng.integers(0, 2))
            for b in (2 * col, 2 * col + 1):
                ks[i][b] = new(ks[i][b])
        else:
            for b in (12, 13, 14, 15):
                ks[i][b] = new(ks[i][b])
    return kept, kinds, ks


# sha256 of the modified key bytes (16 bytes per planted group, in kept order) of the three development fixtures, computed
# once from spec_plant and pinned here: a different draw order, redraw rule, column choice or seed changes them
PLANTED_KEY_SHA256 = {
    'dev0448': 'd2dee0f0847320130eb6135c15a32fbcdf7003bc490c9a63d8ff93de239ee01e',
    'dev1246': '5be7f8419a8737ea0b919b0e3c337d9ade426b84075dacf127a9e735168d0c9d',
    'dec4merged': 'f3f6136bee8b37bb732ff23c07e30dc707a151bb97fa58e14d8ddc93f8f9c224'}


def test_planted_keys_are_the_spec_draws():
    for name in SETS:
        t = table_of(name)
        kept, kinds, ks = spec_plant(t)
        assert len(kept) == 60
        assert hashlib.sha256(b''.join(bytes(ks[i]) for i in kept)).hexdigest() == PLANTED_KEY_SHA256[name], name
        kept2, kinds2, ks2 = ra.plant_errors(t)
        assert kept2 == kept and [ra.KINDS.index(k) for k in kinds2] == kinds, name
        assert hashlib.sha256(b''.join(bytes(ks2[i]) for i in kept2)).hexdigest() == PLANTED_KEY_SHA256[name], name
        assert all(bytes(ks2[i]) == bytes(ks[i]) for i in range(len(t))), name           # the unplanted keys are unchanged too
        # both_columns changes the four bytes in the order 12, 13, 14, 15: each differs from the original
        for i, k in zip(kept, kinds):
            if k == 2:
                assert all(ks[i][b] != t.ks[i][b] for b in (12, 13, 14, 15))


class FakeAudit:
    """A stand-in for an AuditResult: statuses only (what planted_control reads for a group that does not end W)."""

    def __init__(self, status):
        self.status = np.array(status, dtype=object)
        self.repair = [None] * len(status)


def test_planted_control_counts_Uc_as_flagged_conservative(monkeypatch):
    t = sections_table(0, 0, n_junk=800).table()                 # contiguous counters: spacing > 4 keeps about one in seven
    kept, kinds, ks = ra.plant_errors(t)
    assert len(kept) == 60 and kinds is not None
    unplanted = [i for i in range(len(t)) if i not in set(kept)]
    # planted groups end: 10 U, 4 NF (flagged adjudicated), 5 Uc (false clear), 3 D, 2 V (stayed), 36 N (blind)
    after = ['N'] * len(t)
    plan = ['U'] * 10 + ['NF'] * 4 + ['Uc'] * 5 + ['D'] * 3 + ['V'] * 2 + ['N'] * 36
    for i, st in zip(kept, plan):
        after[i] = st
    base = ['N'] * len(t)
    for i in unplanted[:6]:                                      # six unplanted groups that were V
        base[i] = 'V'
    for i, st in zip(unplanted[:6], ['Uc', 'Uc', 'U', 'V', 'V', 'V']):
        after[i] = st
    monkeypatch.setattr(ra, 'audit_table', lambda table, model_, plaus=ra.PLAUS, **kw: FakeAudit(after))
    c = ra.planted_control(t, None, FakeAudit(base))
    assert c['planted'] == 60 and c['status'] == 'failed' and c['left_VD'] == 5
    assert (c['flagged_adj'], c['flagged_cons']) == (14, 19)
    assert c['d_hat'] == 19 / 60 and c['d_hat'] != 14 / 60
    assert close(c['d_lo'], beta_lb(19, 60), 1e-12) and not close(c['d_lo'], beta_lb(14, 60), 1e-6)
    assert sum(v['planted'] for v in c['per_kind'].values()) == 60
    assert sum(v['flagged_adj'] for v in c['per_kind'].values()) == 14
    assert sum(v['flagged_cons'] for v in c['per_kind'].values()) == 19
    assert sum(v['N'] for v in c['per_kind'].values()) == 36
    assert c['collateral'] == {'n_unplanted_VD': 6, 'to_Uc': 2, 'to_U': 1}
    # nothing left V or D: the control passes, and the S-bound divides by d_lo of the conservative count
    plan = ['U'] * 10 + ['NF'] * 4 + ['Uc'] * 5 + ['N'] * 41
    for i, st in zip(kept, plan):
        after[i] = st
    c = ra.planted_control(t, None, FakeAudit(base))
    assert c['status'] == 'passed' and c['left_VD'] == 0 and (c['flagged_adj'], c['flagged_cons']) == (14, 19)
    assert c['d_hat'] == 19 / 60 and close(c['d_lo'], beta_lb(19, 60), 1e-12)
    counts = dict(accepted=100, F_cons=2, F=2, n_crc=70, n_crc_adj=70, audited=70, N_c=None, x_c=None, N_c_adj=None,
                  x_c_adj=None, N_c_aud=None)
    b = ra.bounds_of(counts, c['d_lo'])
    same_vp(b['S_bound'], beta_ub(2, 100) / beta_lb(19, 60))
    same_vp(b['d_lo'], beta_lb(19, 60))


def role1_slots():
    return [s for s in range(60) if s % 4 == 1]


def du_of(modes):
    """The (3, 716) units of a group whose 60 mode bytes are `modes` (the positions of group_key_audit.MODE_POSITIONS)."""
    du = np.zeros((3, 716), np.uint8)
    du[:, MP] = np.asarray(modes, np.uint8).reshape(3, 20)
    return du


def flagging(slots):
    def decode(frames, keep):
        out = np.zeros((frames.shape[0], 33), np.uint8)
        for s in slots:
            out[s, 1] = 1
        return out
    return decode


def test_tier_c_flag_thresholds():
    # ACELP needs two flagged role-1 frames and TCX20 one; both need three role-1 words of the family
    ks16, present = np.zeros(16, np.uint8), np.ones(3, bool)
    r1 = role1_slots()
    acelp = np.full(60, 0x60, np.uint8)
    tcx = acelp.copy()
    tcx[r1] = 0xFC
    w, nfl, flagged, tested = ra.tier_c_group(du_of(tcx), ks16, present, 'TCX20', flagging([1]))
    assert (w, nfl, flagged, tested) == (15, 1, True, True)
    w, nfl, flagged, tested = ra.tier_c_group(du_of(tcx), ks16, present, 'TCX20', flagging([]))
    assert (w, nfl, flagged, tested) == (15, 0, False, True)
    w, nfl, flagged, tested = ra.tier_c_group(du_of(acelp), ks16, present, 'ACELP', flagging([1]))
    assert (w, nfl, flagged, tested) == (15, 1, False, True)
    w, nfl, flagged, tested = ra.tier_c_group(du_of(acelp), ks16, present, 'ACELP', flagging([1, 5]))
    assert (w, nfl, flagged, tested) == (15, 2, True, True)
    # a flagged role-0 frame is not a role-1 frame: it does not count
    assert ra.tier_c_group(du_of(acelp), ks16, present, 'ACELP', flagging([0, 4, 8]))[1:] == (0, False, True)
    # the family of the group decides: ACELP words are not TCX20 words
    assert ra.tier_c_group(du_of(acelp), ks16, present, 'TCX20', flagging([1]))[0] == 0
    # three role-1 words are tested (and the decoder is called), two are not (no decoder call)
    calls = []

    def counting(frames, keep):
        calls.append(1)
        return flagging([1, 5, 9])(frames, keep)
    three = np.zeros(60, np.uint8)
    three[[1, 5, 9]] = 0x60
    assert ra.tier_c_group(du_of(three), ks16, present, 'ACELP', counting) == (3, 3, True, True) and len(calls) == 1
    two = np.zeros(60, np.uint8)
    two[[1, 5]] = 0x60
    assert ra.tier_c_group(du_of(two), ks16, present, 'ACELP', counting) == (2, 0, False, False) and len(calls) == 1
    assert (ra.TIERC_ACELP_FLAGS, ra.TIERC_TCX20_FLAGS, ra.TIERC_TESTED_WORDS) == (2, 1, 3)


def test_parameter_table_every_value():
    assert ra.PARAMS == SPEC_PARAMETERS
    for name, row in J('role1_truth_dev.json')['rows'].items():
        assert row['parameters'] == SPEC_PARAMETERS, name
    tr = evaluate(sections_table(30).table()).truth
    assert tr['parameters'] == SPEC_PARAMETERS
    assert json.loads(ra.dumps_json(tr))['parameters'] == SPEC_PARAMETERS


def test_dumps_json_sorted_keys_and_layout():
    obj = {'b': 1, 'a': {'d': 1, 'c': [2, {'z': 1, 'y': 2}]}, 'A': None}
    want = ('{\n "A": null,\n "a": {\n  "c": [\n   2,\n   {\n    "y": 2,\n    "z": 1\n   }\n  ],\n  "d": 1\n },\n'
            ' "b": 1\n}\n')
    assert ra.dumps_json(obj) == want
    assert_sorted_keys(ra.dumps_json(truth_rows()['dev1246']))
    assert ra.dumps_json({'k': 'caf\u00e9'}) == '{\n "k": "caf\\u00e9"\n}\n'        # ASCII only


# ---- T8 and T8b (6.3, ANALYSIS-SPEC 4.4)
E0 = 1800000000
LABEL_CAVEAT_SPEC = ('Music figures cover well-received music only: windows with at least 2,000 received words, in programmes '
                     'with at least two such windows. Music heard through weaker reception is not in this row; %d of %d music '
                     'windows qualified.')


def t8_window(k, label, words, hq, tcx20, edge=False):
    return {'start_epoch': E0 + 300 * k, 'label': label, 'words': words, 'hq': hq, 'tcx20': tcx20, 'edge': edge}


def t8_labels():
    """Nine windows of 300 s and two programmes. M (windows_total: non-edge, words >= 1, 2 (hq + tcx20) >= words) is the
    windows 0, 1, 2, 3, 5; the music windows (the three music labels, non-edge) are 0, 1, 2, 5; the programmes cover the
    windows 1, 2 and 4, 5, of which 4 is an edge window: N (windows_qualified) is the windows 1, 2, 5."""
    wins = [t8_window(0, 'music-TCX-heavy', 3000, 100, 1400),             # transform share exactly 0.50: in M
            t8_window(1, 'music-HQ-heavy', 2000, 1500, 0),
            t8_window(2, 'music-mixed', 2400, 700, 600),
            t8_window(3, 'speech', 100, 40, 20),                           # share 0.60, not a music label: in M only
            t8_window(4, 'music-HQ-heavy', 3000, 3000, 0, edge=True),      # an edge window is in no row and no programme
            t8_window(5, 'music-TCX-heavy', 1000, 0, 600),
            t8_window(6, 'speech', 4000, 1000, 0),                         # share 0.25: not in M
            t8_window(7, 'too-few-words', 0, 0, 0),                        # no words: not in M
            t8_window(8, 'speech', 1001, 500, 0)]                          # 2 x 500 < 1001: not in M
    progs = [{'start_utc': utc_text((E0 + 300) * 1000), 'windows': 2},
             {'start_utc': utc_text((E0 + 1200) * 1000), 'windows': 2}]
    return {'windows': wins, 'programmes': progs}


def t8_expected(statuses):
    """The counts of a T8 row from the list of statuses of its M8HI groups, by plain counting."""
    V = statuses.count('V')
    F = sum(statuses.count(s) for s in ('W', 'U', 'NF'))
    Uc = statuses.count('Uc')
    D = statuses.count('D')
    return {'accepted': len(statuses), 'V': V, 'F': F, 'F_cons': F + Uc, 'n_crc': V + F + Uc, 'D': D}


def check_t8_row(row, exp, n, m):
    assert (row['accepted'], row['V'], row['F'], row['F_cons'], row['n_crc']) == (
        exp['accepted'], exp['V'], exp['F'], exp['F_cons'], exp['n_crc'])
    same_vp(row['coverage'], exp['n_crc'] / exp['accepted'])
    same_vp(row['H_g'], beta_ub(exp['F_cons'], exp['n_crc']))
    same_vp(row['A_g'], beta_ub(exp['F'], exp['V'] + exp['F']))
    same_vp(row['P_g'], beta_ub(exp['F_cons'], exp['n_crc'] + exp['D']))
    want_tier = ('not measured' if exp['n_crc'] < 59 else 'bounded' if exp['n_crc'] >= 299 and 5 * exp['n_crc'] >= 4 *
                 exp['accepted'] else 'partial')
    assert row['tier'] == want_tier
    assert (row['windows_qualified'], row['windows_total']) == (n, m)
    assert row['label_caveat'] == LABEL_CAVEAT_SPEC % (n, m)


def test_T8_rows_and_windows_counts():
    lay, t, res, clusters, RF, RG = ts5_world()
    st = lambda name: str(res.status[lay.names[name]])  # noqa: E731
    assert [st(n) for n in ('A0', 'A2', 'E1', 'G0', 'B0', 'B1', 'C0', 'D0', 'F0')] == [
        'V', 'V', 'D', 'V', 'Uc', 'W', 'U', 'Uc', 'V']
    win = lambda k: (E0 + 300 * k) * 1000  # noqa: E731
    meta = {}
    for name, k, edge in (('A0', 0, False), ('A2', 0, False), ('E1', 0, False), ('G0', 0, True), ('B0', 1, False),
                          ('B1', 1, False), ('C0', 2, False), ('D0', 5, False), ('F0', 3, False)):
        meta[lay.counter(name)] = (win(k), edge)
    labels = t8_labels()
    out = ra.t8_rows(t, res, meta, [labels])
    # music windows 0, 1, 2, 5 (window 3 is speech, window 4 is edge); the group G0 carries the edge flag and is out
    music = [st(n) for n in ('A0', 'A2', 'E1', 'B0', 'B1', 'C0', 'D0')]
    assert t8_expected(music) == {'accepted': 7, 'V': 2, 'F': 2, 'F_cons': 4, 'n_crc': 6, 'D': 1}
    check_t8_row(out['windows'], t8_expected(music), 3, 5)
    # T8b: the windows inside programmes (1, 2 and 5; window 4 of the second programme is an edge window)
    prog = [st(n) for n in ('B0', 'B1', 'C0', 'D0')]
    check_t8_row(out['programmes'], t8_expected(prog), 3, 5)
    assert out['programmes']['accepted'] == 4 and out['programmes']['V'] == 0
    # windows_total is independent of the music labels and of the programmes; the edge window is in neither count
    solo = {'windows': [t8_window(0, 'speech', 100, 40, 20), t8_window(1, 'too-few-words', 5, 3, 0),
                        t8_window(2, 'music-mixed', 9, 9, 0, edge=True)], 'programmes': []}
    r = ra.t8_rows(t, res, meta, [solo])
    assert (r['windows']['windows_total'], r['windows']['windows_qualified'], r['windows']['accepted']) == (2, 0, 0)
    assert r['windows']['coverage'] is None and r['windows']['label_caveat'] == LABEL_CAVEAT_SPEC % (0, 2)
    # two measured blocks add: every labels file is read
    both = ra.t8_rows(t, res, meta, [labels, solo])
    assert (both['windows']['windows_qualified'], both['windows']['windows_total']) == (3, 7)


def test_T8_through_evaluate_and_the_report():
    lay = sections_table(35, 0, n_junk=250)
    t = lay.table()
    meta = {}
    for j, k, edge in ((0, 0, False), (1, 1, False), (2, 3, False), (3, 0, True)):
        for p in (0, 1):
            meta[lay.counter('r%d_%d' % (j, p))] = ((E0 + 300 * k) * 1000, edge)
    out = ra.evaluate_frequency(freq_input(t, group_meta=meta, labels=[t8_labels()]), model(), None, False)
    tr = out.truth
    assert tr['measured'] is True and tr['t8'] is not None
    # music windows: records 0 and 1 (four V groups); record 2 is in the speech window, record 3 is flagged edge
    check_t8_row(tr['t8']['windows'], {'accepted': 4, 'V': 4, 'F': 0, 'F_cons': 0, 'n_crc': 4, 'D': 0}, 3, 5)
    check_t8_row(tr['t8']['programmes'], {'accepted': 2, 'V': 2, 'F': 0, 'F_cons': 0, 'n_crc': 2, 'D': 0}, 3, 5)
    text = ra.render_report_text(tr, out.status_csv, out.extras)
    assert 'T8 (music windows): accepted 4, V 4, F_cons 0, n_crc 4, H_g %.2f %%, A_g %.2f %%, P_g %.2f %%, tier not measured' % (
        up_pct(beta_ub(0, 4)), up_pct(beta_ub(0, 4)), up_pct(beta_ub(0, 4))) in text
    assert 'T8b (windows inside programmes): accepted 2, V 2, F_cons 0, n_crc 2, ' in text
    assert '  windows_qualified 3 of windows_total 5' in text
    assert '  ' + LABEL_CAVEAT_SPEC % (3, 5) in text
    # without labels the subset is not measured
    out2 = ra.evaluate_frequency(freq_input(t, group_meta=meta), model(), None, False)
    assert out2.truth['t8'] is None
    assert 'T8 Music-programme subset: not measured (labels file absent)' in ra.render_report_text(out2.truth, out2.status_csv)


# ---- T9 conflicts, T10 block boundary, T4 bands, T3 idle row, the near-fill note, zero_accepted
def test_zero_accepted_frequency_is_not_measured():
    empty = ra.Table(np.zeros(0, np.int64), np.zeros((0, 16), np.uint8), np.zeros(0), np.zeros((0, 3, 16), np.uint8),
                     np.zeros((0, 60), np.uint8))
    tr = evaluate(empty).truth
    assert tr['reasons'] == ['zero_accepted'] and tr['measured'] is False and tr['tier'] == 'not measured'
    assert tr['rr_result'] == 'RR0' and tr['counts']['M8HI']['accepted'] is None and tr['control'] is None
    assert all(v is None for v in tr['bounds'].values())
    assert tr['fb_statement'].startswith('Role-1 key bytes 12-15 were not measured on this capture at 6140 kHz (reason: '
                                         'zero_accepted).')
    # and a table with one accepted group is a frequency that is audited (grammar-unverified here), not zero_accepted
    one = sections_table(0, 0, n_junk=1).table()
    assert evaluate(one).truth['reasons'] == ['grammar_unverified']


def test_block_for_time_and_per_night_boundaries():
    blocks = [{'block_id': 'a', 'b0_utc_date': '2026-12-04', 'start_ms': 1000, 'end_ms': 2000},
              {'block_id': 'b', 'b0_utc_date': '2026-12-05', 'start_ms': 2000, 'end_ms': 3000}]
    assert [ra.block_for_time(blocks, t) for t in (1000, 1999, 2000, 2999, 3000, 5000, 999, 0)] == [0, 0, 1, 1, 1, 1, 0, 0]
    c = ra.EXPECTED_CONSTANTS
    t0 = c['T_REF_MS']
    blocks = [{'block_id': 'a', 'b0_utc_date': '2026-12-04', 'start_ms': t0, 'end_ms': t0 + 100 * 1200},
              {'block_id': 'b', 'b0_utc_date': '2026-12-05', 'start_ms': t0 + 100 * 1200, 'end_ms': t0 + 200 * 1200}]
    rows = [{'stratum': 'M8HI', 'counter': str(c['C_REF'] + k), 'status': 'V', 'cluster': 'c%d' % k}
            for k in (0, 99, 100, 101)]
    rows.append({'stratum': 'M8LO', 'counter': str(c['C_REF'] + 5), 'status': 'V', 'cluster': 'lo'})
    out = ra.per_night_rows(rows, blocks, c)
    assert [(r['night'], r['accepted_M8HI'], r['n_crc'], r['clusters_seen'], r['clusters_first_seen']) for r in out] == [
        ('2026-12-04', 2, 2, 2, 2), ('2026-12-05', 2, 2, 2, 2)]
    # the group time 100 groups after the start of block a is exactly the start of block b: it belongs to block b
    assert ra.group_time_ms(c['C_REF'] + 100, c) == blocks[1]['start_ms']


def test_T4_bands_and_the_idle_row_of_T3():
    lay = sections_table(1, 0, extra_groups=[('m5', JUNK, JUNK, JUNK, 5.0), ('m9', JUNK, JUNK, JUNK, 9.999),
                                             ('m10', JUNK, JUNK, JUNK, 10.0), ('m19', JUNK, JUNK, JUNK, 19.999),
                                             ('m20', JUNK, JUNK, JUNK, 20.0), ('m50', JUNK, JUNK, JUNK, 50.0)])
    t = lay.table()
    res = run_audit_table(t)
    row = truth_rows()['dev1246']
    blocks = [{'start_ms': ra.utc_ms('2026-12-12T00:00:00Z')}]
    text = ra.render_report_text(row, status_csv=ra.status_csv_text(res), blocks=blocks, constants=dict(ra.EXPECTED_CONSTANTS))
    body, _ = table_rows(text, 'T4 by M8 band', 3)
    # [5,10): 5.0 and 9.999; [10,20): 10.0 and 19.999; [20,inf): 20.0 and 50.0 and the two V groups of the record (margin 20.0)
    assert body == [['[5,10)', '0', '2'], ['[10,20)', '0', '2'], ['[20,inf)', '2', '2']]
    # T3: the idle row counts the role-1 ACELP words of the idle groups
    lay = Layout(base=9000)
    lay.group('hi', JUNK, JUNK, JUNK, margin8=20.0)
    lay.group('lo', JUNK, JUNK, JUNK, margin8=3.0)
    lay.group('idle', JUNK, JUNK, JUNK, margin8=float('inf'))
    t = lay.table()
    t.modes[0, :] = 0x60                                          # every word ACELP: 15 role-1, 15 role-2, 15 role-3 words
    t.modes[1, [1, 5, 9, 13, 17, 21, 25, 29]] = 0x60              # 8 role-1 words
    t.modes[1, [2, 6, 10]] = 0x61                                 # 3 role-2 words
    t.modes[1, 3] = 0x62                                          # 1 role-3 word
    t.modes[2, [1, 5, 9]] = 0x63                                  # 3 role-1 words of the idle group
    t.modes[2, 2] = 0x63                                          # and a role-2 word (counted nowhere in the idle row)
    res = run_audit_table(t)
    ex = ra.exposure_of(res)
    assert ex['role1_acelp_words'] == {'M8HI': 15, 'M8LO': 8, 'I': 3, 'all': 26}
    assert (ex['role2_acelp_words_M8LO'], ex['role3_acelp_words_M8LO']) == (3, 1)
    same_vp(ex['m8lo_share'], 8 / 26)
    truth = json.loads(json.dumps(row))
    truth['exposure'] = json.loads(json.dumps(ex))
    text = ra.render_report_text(truth)
    body, _ = table_rows(text, 'T3 Exposure', 4)
    assert body == [['M8HI', '15'], ['M8LO', '8'], ['I', '3'], ['all', '26']]
    assert 'M8LO share of all role-1 fill words: %.2f %%' % up_pct(8 / 26) in text


def fake_status_csv(items):
    """A status csv of (counter, stratum, margin8, status) rows: the columns T4 reads, the others empty."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(ra.STATUS_COLUMNS)
    for c, st, m8, status in items:
        row = {k: '' for k in ra.STATUS_COLUMNS}
        row.update(counter=str(c), stratum=st, margin8=repr(float(m8)), status=status, span12_15='1')
        w.writerow([row[k] for k in ra.STATUS_COLUMNS])
    return buf.getvalue()


def test_T4_blocks_of_30_minutes_are_anchored_at_the_capture_start():
    c = ra.EXPECTED_CONSTANTS
    items = [(c['C_REF'] + n, 'M8HI', 12.0, 'V' if n != 3000 else 'N') for n in (0, 1000, 2000, 3000)]
    items.append((c['C_REF'] + 1000, 'M8LO', 3.0, 'V'))                 # M8LO is not in T4
    # the capture starts 700 s before the group of counter C_REF (the earliest block start of the frequency, listed second):
    # group offsets 700 s, 1900 s, 3100 s and 4300 s fall in the 30-minute blocks 0, 1, 1 and 2
    t0 = c['T_REF_MS'] - 700000
    blocks = [{'start_ms': t0 + 9000000}, {'start_ms': t0}]
    text = ra.render_report_text(truth_rows()['dev1246'], status_csv=fake_status_csv(items), blocks=blocks,
                                 constants=dict(c))
    body, after = table_rows(text, 'T4 Representativeness', 3)
    assert body == [['0', '1', '0'], ['1', '2', '0'], ['2', '0', '1']] and after.startswith('T4 by M8 band')
    # a width of 30 minutes: offsets 1799 s and 1801 s are in the blocks 0 and 1
    items = [(c['C_REF'] + n, 'M8HI', 12.0, 'V') for n in (1, 1500)]       # 1.2 s and 1800 s after the start of the capture
    text = ra.render_report_text(truth_rows()['dev1246'], status_csv=fake_status_csv(items),
                                 blocks=[{'start_ms': c['T_REF_MS']}], constants=dict(c))
    body, _ = table_rows(text, 'T4 Representativeness', 2)
    assert body == [['0', '1', '0'], ['1', '1', '0']]


def test_near_fill_note_marks_role0_key_suspects():
    row = json.loads(json.dumps(truth_rows()['dev1246']))
    row['near_fill'] = [
        {'counter': 111, 'phase': 0, 'fill_bytes': 12, 'differing_positions': [11, 13, 14, 15]},
        {'counter': 222, 'phase': 1, 'fill_bytes': 12, 'differing_positions': [12, 13, 14, 15]},
        {'counter': 333, 'phase': 2, 'fill_bytes': 13, 'differing_positions': [10, 13, 15]},
        {'counter': 444, 'phase': 0, 'fill_bytes': 15, 'differing_positions': [15]},
        {'counter': 555, 'phase': 1, 'fill_bytes': 13, 'differing_positions': [0, 14, 15]}]
    lines = ra.render_report_text(row).split('\n')
    i = [j for j, ln in enumerate(lines) if ln.startswith('near-fill list')][0]
    got = {int(ln.split()[0]): ln.endswith('role-0 key suspect') for ln in lines[i + 2:i + 7]}
    assert got == {111: True, 222: False, 333: True, 444: False, 555: True}


def test_unit_conflicts_are_counted_and_reported(tmp_path):
    sp = BlockSpec('B-20261212-0')
    acc = [int(c) for c in sp.keys['counters'][sp.keys['accepted']]]
    c1, c2, c3 = acc[10], acc[200], acc[300]
    u = sp.units

    def dup(counter, held, in_time):
        j = int(np.flatnonzero((u['counters'] == counter) & (u['phases'] == 0))[0])
        for k in u:
            u[k] = np.concatenate([u[k], u[k][j:j + 1]])
        u['held'][-1], u['in_time'][-1] = held, in_time
    dup(c1, False, True)                  # in time and not held: a conflict
    dup(c2, False, True)
    dup(c2, False, True)                  # a second row of the same counter: still one conflicting counter
    dup(c3, False, False)                 # not in time: not a conflict
    sp.group_windows = {c: ((E0 + 300 * (i // 60)) * 1000, False) for i, c in enumerate(sorted(int(x) for x in sp.keys['counters']))}
    sp.write_labels = t8_labels()
    tr = Tree(tmp_path / 'conf', [sp])
    assert tr.run() == 0
    t = tr.truth()
    assert [a for a in t['anomalies'] if a['name'] == 'unit_conflicts'] == [
        {'counters': sorted([c1, c2]), 'name': 'unit_conflicts'}]
    assert t['measured'] is True and t['counts']['M8HI']['accepted'] == 495        # the held duplicates change no count
    text = (tr.results / ('role1_report_%d.txt' % KHZ)).read_text()
    assert 'conflicts (units with in_time true and held false): 2' in text
    assert 'anomaly unit_conflicts: %d, %d' % tuple(sorted([c1, c2])) in text
    # the base tree has none
    assert 'conflicts (units with in_time true and held false): 0' in ra.render_report_text(
        base_truth_json(), extras={'conflicts': 0})
    # T8 through the files of the tree: groups_<kHz>.csv gives window_ms and edge, labels_<kHz>.json the windows; the row is
    # regenerated from status_<kHz>.csv and the mapping alone
    rows = ra.parse_status_csv((tr.results / ('status_%d.csv' % KHZ)).read_text())
    order = {c: i for i, c in enumerate(sorted(int(x) for x in sp.keys['counters']))}
    kwin = {c: i // 60 for c, i in order.items()}
    # the music windows of the labels are 0, 1, 2 and 5 (window 3 is speech, window 4 an edge window of the labels, whose groups
    # are in no row); the programmes cover the windows 1, 2 and 5
    music_k, prog_k = {0, 1, 2, 5}, {1, 2, 5}
    for key, ks_ in (('windows', music_k), ('programmes', prog_k)):
        sel = [r['status'] for r in rows if r['stratum'] == 'M8HI' and kwin[int(r['counter'])] in ks_]
        exp = t8_expected(sel)
        assert exp['accepted'] > 100
        check_t8_row(t['t8'][key], exp, 3, 5)


def test_role0_gate_counts_e8f7_words_of_the_untested_groups():
    n = 5
    modes = np.zeros((n, 60), np.uint8) + 0x60
    modes[0, [0, 4, 8]] = [0xF0, 0xE8, 0xF7]                      # three role-0 words of modes 0xE8-0xF7 (both ends)
    modes[0, [12, 16]] = 0xE7                                     # one below the range: not counted
    modes[0, [1, 5, 9]] = 0xF0                                    # role-1 words of those modes are not counted
    modes[1, 0] = 0xFC                                            # a TCX20 role-0 word: the group is tested
    modes[1, [4, 8]] = 0xF0                                       # not counted: the group is tested
    modes[2, [0, 24, 44]] = 0xF0                                  # present = phases 0 and 2: slot 24 is in phase 1, absent
    modes[3, [0, 4]] = [0xF1, 0xF2]                               # the idle group
    du = np.zeros((n, 3, 716), np.uint8)
    for g in range(n):
        du[g] = du_of(modes[g])
    present = np.ones((n, 3), bool)
    present[2] = [True, False, True]
    t = ra.Table(np.arange(100, 100 + n), np.zeros((n, 16), np.uint8), [20.0, 3.0, 20.0, float('inf'), 20.0],
                 np.zeros((n, 3, 16), np.uint8), modes, du=du, present=present)
    gate, extras = ra.role0_gate(t, None, zero_decode)
    assert gate['M8HI']['groups_tested'] == 0 and gate['M8LO']['groups_tested'] == 1 and gate['I']['groups_tested'] == 0
    assert (gate['M8HI']['groups_no_transform_word'], gate['M8HI']['no_transform_e8f7_words']) == (3, 5)
    assert (gate['M8LO']['groups_no_transform_word'], gate['M8LO']['no_transform_e8f7_words']) == (0, 0)
    assert (gate['I']['groups_no_transform_word'], gate['I']['no_transform_e8f7_words']) == (1, 2)
    assert extras['no_transform_e8f7_words'] == {'M8HI': 5, 'M8LO': 0, 'I': 2}
    assert gate['audit_failed'] is None
    # the number is written to the JSON row and printed with groups_no_transform_word in T11
    row = json.loads(ra.dumps_json(dict(truth_rows()['dev1246'], role0_gate=gate)))
    assert row['role0_gate']['M8HI']['no_transform_e8f7_words'] == 5 and row['role0_gate']['I']['no_transform_e8f7_words'] == 2
    text = ra.render_report_text(row)
    assert ('groups_no_transform_word (not tested; role-0 words of modes 0xE8-0xF7 in brackets): '
            'M8HI 3 [5], M8LO 0 [0], I 1 [2]') in text
    # the fixture rows of the three development sets carry no such key: the report prints nothing for them
    assert 'groups_no_transform_word' not in ra.render_report_text(truth_rows()['dev1246'])


# ---- the wording rules and the fixed sentences hold for the whole report, not only for the sentences of 6.5 to 6.9
W2_WORDS = ('accurate', 'exact', 'error-free', 'zero errors', 'correct keys', 'guaranteed', 'proved')
W9_PHRASES = ('of all accepted groups', 'of all groups')
W2_NEGATION = 'no reading of it as error-free is permitted'          # the one use of a forbidden word: FB1 forbids the reading
CAV_SPEC = ('Groups of one carousel text are not independent evidence: the %d checked groups hold %d distinct texts (%.2f '
            'groups per text), so this bound counts repeats of a text as separate trials.')
SBOUND_SPEC_FRAGMENTS = (
    'u(F_cons, accepted M8HI) / d_lo', 'joint confidence at least 90 % (two 95 % one-sided pieces)',
    'It covers wrong keys of the planted kinds that fell into N.',
    'It assumes that real wrong keys are detected at the planted rate d_lo.',
    'Planted keys are random in bytes 12-15 and drawn uniformly over M8HI', 'baseline-N groups')


def check_whole_report(text, truth):
    """W2 and W9 over every line of the report text, CAV beside the bounds, the S-bound with its assumption sentence."""
    low = text.lower().replace(W2_NEGATION, '')
    for w in W2_WORDS:
        assert w not in low, w
    for ph in W9_PHRASES:
        assert ph not in low, ph
    if not truth['measured']:
        return                                   # nothing is bounded: no bound line, no CAV, no S-bound
    b, hi = truth['bounds'], truth['counts']['M8HI']
    assert 'H_g (headline) %.2f %%' % b['H_g']['pct'] in text
    t1 = text[text.index('T1 Population'):text.index('T2 Localisation')]           # the table of the bounds and what follows
    assert 'H_g (headline)' in t1
    if truth['gates']['invariance']['pass']:
        assert truth['correlation_caveat'] == CAV_SPEC % (hi['n_crc'], hi['N_c'], hi['groups_per_text'])
        assert truth['correlation_caveat'] in text
        assert truth['correlation_caveat'] in t1                                        # CAV beside the bounds (W3)
    else:
        assert truth['correlation_caveat'] is None and CAV_SPEC[:40] not in text
    if b['S_bound'] is not None:
        assert 'S-bound %.2f %% (d_lo %.2f %%)' % (b['S_bound']['pct'], b['d_lo']['pct']) in text
        for frag in SBOUND_SPEC_FRAGMENTS:
            assert frag in t1, frag                                                     # the S-bound with its assumption sentence


def test_whole_report_wording(base_tree):
    assert ra.FORBIDDEN_WORDS == W2_WORDS and ra.FORBIDDEN_PHRASES == W9_PHRASES
    rows = list(truth_rows().values()) + list(truth_variants().values())
    n_cav = n_sb = 0
    for tr in rows:
        text = ra.render_report_text(tr)
        check_whole_report(text, tr)
        n_cav += bool(tr['correlation_caveat'] and tr['measured'])
        n_sb += tr['bounds']['S_bound'] is not None and tr['measured']
    assert n_cav >= 3 and n_sb >= 3                                # the checks above looked at real sentences
    t = base_tree.truth()
    text = (base_tree.results / ('role1_report_%d.txt' % KHZ)).read_text()
    check_whole_report(text, t)
    assert t['bounds']['S_bound'] is not None and t['correlation_caveat'] == CAV_SPEC % (
        t['counts']['M8HI']['n_crc'], t['counts']['M8HI']['N_c'], t['counts']['M8HI']['groups_per_text'])
    # the checks do see a violation: a forbidden word in a table title, a dropped CAV or a dropped assumption sentence
    cav = t['correlation_caveat']
    i = text.index(cav, text.index('T1 Population'))                  # the copy of CAV beside the bounds (the other is in HL)
    for bad in (text.replace('anomalies: none', 'anomalies: none; all keys exact'),
                text.replace('T1 Population and bounds (', 'T1 Population and bounds of all accepted groups ('),
                text.replace(cav, ''), text[:i] + text[i + len(cav):], text.replace(ra.SBOUND_SENTENCE, '')):
        assert bad != text
        with pytest.raises(AssertionError):
            check_whole_report(bad, t)


# ----------------------------------------------------------------------------------------------------------------
# hygiene (10) and the inventory of the gate
# ----------------------------------------------------------------------------------------------------------------
def test_inventory_TS1_to_TS25():
    names = {n for n in globals() if n.startswith('test_TS')}
    for n in range(1, 26):
        assert 'test_TS%d' % n in names, n
    assert 'test_dry_smoke' in globals()


def test_hygiene_files():
    marker = 'TO' + 'DO'
    for p in (HERE / 'role1_audit.py', HERE / 'test_role1_audit.py'):
        raw = p.read_bytes()
        assert raw.isascii(), p.name                      # ASCII only: no emoji, no typographic characters
        assert b'\t' not in raw and b'\r' not in raw, p.name
        assert marker.encode() not in raw, p.name
        assert raw.endswith(b'\n') and not raw.endswith(b'\n\n'), p.name
    src = (HERE / 'role1_audit.py').read_text()
    for banned in ('import socket', 'import urllib', 'import requests', 'http.client', 'import ftplib', 'import smtplib'):
        assert banned not in src, banned                  # no network
    assert 'contrib' not in src and 'quarantine' not in src                # sealed data is never named (10)
    assert 'rglob' not in src and 'os.walk' not in src and "glob('**" not in src       # no recursion over the repository


def test_hygiene_import(tmp_path):
    # importing the module neither prints, writes, changes the environment nor loads the pinned modules or the model
    before = sorted(p.name for p in HERE.iterdir() if p.name != '__pycache__')
    prog = ("import os, sys; env = dict(os.environ); cwd = os.getcwd(); sys.path.insert(0, %r); import role1_audit as r; "
            "assert dict(os.environ) == env and os.getcwd() == cwd; "
            "assert 'group_text_keys' not in sys.modules and 'group_key_audit' not in sys.modules, 'pinned import'; "
            "assert callable(r.main) and callable(r.run_audit) and callable(r.selftest); print('ok')" % str(HERE))
    cp = subprocess.run([sys.executable, '-c', prog], capture_output=True, text=True, timeout=120, cwd=str(tmp_path))
    assert cp.returncode == 0 and cp.stdout == 'ok\n' and cp.stderr == '', cp.stderr
    assert list(tmp_path.iterdir()) == []
    assert before == sorted(p.name for p in HERE.iterdir() if p.name != '__pycache__')
    # --help does not need the pinned stack or the model, and exits 0
    cp = subprocess.run([sys.executable, str(HERE / 'role1_audit.py'), '--help'], capture_output=True, text=True, timeout=120,
                        cwd=str(tmp_path))
    assert cp.returncode == 0 and '--session-manifest' in cp.stdout and '--rf-gate' in cp.stdout and '--selftest' in cp.stdout
    assert list(tmp_path.iterdir()) == []
