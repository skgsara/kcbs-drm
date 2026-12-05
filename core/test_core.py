#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Tests of the clean-room KCBS-2 L1 core (core/kcbs_core.[ch], core/kcbs_salvage).

Clean-room, derived from core/SPEC.md.

  python3 core/test_core.py -v            all tests (build first: make -C core)
  python3 core/test_core.py fuzz A B [W]  run fuzz seeds A..B-1 with W worker processes (default 2)

Layers:
  HandVectors      hand-built inputs whose expected outputs follow from SPEC rules alone
  Container        container-level errors and the truncated-tail switch (compared with the oracle)
  Cli              the command-line contract of kcbs_salvage: exit codes, --force, -o once (SPEC 8.3)
  MergeReport      what --unit-merge reports (dropped conflicts, every counter; SPEC 6.2, 8.2)
  Words / Merge    60-word extraction against the layout in scripts/group_key_audit.py (a clean,
                   readable file) and the unit merge against the rule of scripts/merge_transports.py
  Differential     the core against scripts/salvage_msc_packets.py run as a black box (only its
                   command line and its output files are used): every dumps/*.msc.bin, the Dec-4
                   dumps when present, an exhaustive small-sequence set and a fuzz corpus
Environment:
  KCBS_SALVAGE=path     CLI to test (default core/kcbs_salvage; the sanitizer target sets it)
  KCBS_NO_ORACLE=1      skip every comparison with the original tool
  KCBS_FUZZ_CASES=N     fuzz cases in the default run (120), KCBS_FUZZ_SEED=S first seed (1)
  KCBS_EXHAUSTIVE=full  also run the larger exhaustive sets (several minutes)
"""
import binascii
import ctypes
import importlib.util
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import exhaustive  # noqa: E402
import fuzzgen  # noqa: E402
import transport_to_npz as T  # noqa: E402

CLI = Path(os.environ.get('KCBS_SALVAGE', HERE / 'kcbs_salvage')).resolve()
LIB = HERE / 'libkcbs_core.so'
ORACLE = ROOT / 'scripts' / 'salvage_msc_packets.py'
HAVE_ORACLE = ORACLE.exists() and not os.environ.get('KCBS_NO_ORACLE')
HDR = fuzzgen.HDR
KEYS = ('assigned_record_observations', 'original_complete_groups', 'salvaged_complete_groups',
        'extra_groups', 'missing_baseline_groups', 'crc_good_data_units', 'conflicting_data_units',
        'reassembly_crc_failures')


# ------------------------------------------------------------------ helpers

def run_core(paths, flags=(), keep=None):
    """Run kcbs_salvage; returns (returncode, stderr, report dict or None, transport dict or None)."""
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / 'o.kct'
        p = subprocess.run([str(CLI), *flags, '-o', str(out), *map(str, paths)], capture_output=True, text=True)
        if p.returncode:
            return p.returncode, p.stderr, None, None
        t = T.read_kct(out.read_bytes())
        du, pk, gr = T.to_arrays(t)
        if keep:
            shutil.copy(out, keep)
        return 0, p.stderr, json.loads(p.stdout), dict(t=t, du=du, pk=pk, gr=gr)


def run_oracle(paths, flags=()):
    """Run the original tool (black box); returns (returncode, report, arrays) with arrays = dict name -> npz."""
    td = tempfile.mkdtemp()
    try:
        out = Path(td) / 'o'
        p = subprocess.run([sys.executable, str(ORACLE), *map(str, paths), '--out', str(out), '--transport-only',
                            '--save-packets', *flags], cwd=ROOT, capture_output=True, text=True)
        if p.returncode:
            return p.returncode, None, None
        arrays = {n: dict(np.load(out / (n + '.npz'))) for n in ('data_units', 'packets', 'groups')}
        arrays['_bytes'] = {n: (out / (n + '.npz')).read_bytes() for n in ('data_units', 'packets', 'groups')}
        return 0, json.loads((out / 'report.json').read_text()), arrays
    finally:
        shutil.rmtree(td, ignore_errors=True)


GROUP_KEYS = exhaustive.GROUP_KEYS


def compare(core, oracle):
    """List the differences between the core's and the oracle's transport and report."""
    rc_c, _, rep_c, tr = core
    rc_o, rep_o, arr = oracle
    if (rc_c != 0) != (rc_o != 0):
        return ['exit status: core %d oracle %d' % (rc_c, rc_o)]
    if rc_c:
        return []
    diffs = []
    for name, mine, keys in (('data_units', tr['du'], ('counters', 'phases', 'du')),
                             ('packets', tr['pk'], ('ticks', 'packets', 'packet_ok')),
                             ('groups', tr['gr'], GROUP_KEYS)):
        if list(arr[name]) != list(keys):                # same members, same order
            diffs.append('%s members oracle=%r' % (name, list(arr[name])))
        for k in keys:
            if k not in arr[name]:
                continue
            a = arr[name][k]
            if a.dtype != mine[k].dtype or a.shape != mine[k].shape or not np.array_equal(a, mine[k]):
                diffs.append('%s.%s' % (name, k))
    for k in KEYS:
        if rep_o[k] != rep_c[k]:
            diffs.append('report.%s oracle=%r core=%r' % (k, rep_o[k], rep_c[k]))
    if rep_c.get('rejected_record_observations', {}) != rep_o.get('rejected_record_observations', {}):
        diffs.append('report.rejected_record_observations oracle=%r core=%r' % (
            rep_o.get('rejected_record_observations'), rep_c.get('rejected_record_observations')))
    if rep_c.get('truncated_tails_ignored') != rep_o.get('truncated_tails_ignored', []):
        diffs.append('report.truncated_tails_ignored oracle=%r core=%r' % (
            rep_o.get('truncated_tails_ignored'), rep_c.get('truncated_tails_ignored')))
    diffs += exhaustive.npz_file_differences(tr['t'], arr['_bytes'])
    diffs += exhaustive.report_json_differences(tr['t'], rep_o)
    return diffs


def write_dump(path, recs, tail=b''):
    Path(path).write_bytes(fuzzgen.dump_bytes(recs, tail))


def units(tr):
    return {(int(c), int(p)): bytes(d) for c, p, d in zip(tr['du']['counters'], tr['du']['phases'], tr['du']['du'])}


def rows(tr):
    return {int(t): ok for t, ok in zip(tr['pk']['ticks'], map(tuple, tr['pk']['packet_ok']))}


class Case(unittest.TestCase):
    """Base class: temp dir, record builders, core run (plus oracle comparison when available)."""

    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.td, True)
        self.n = 0

    def f(self, recs, tail=b''):
        self.n += 1
        p = self.td / ('in%d.msc.bin' % self.n)
        write_dump(p, recs, tail)
        return p

    def check(self, paths, flags=(), oracle=True):
        """Run the core, and the oracle when available; fail on any difference. Returns the core result."""
        core = run_core(paths, flags)
        if HAVE_ORACLE and oracle:
            oflags = [x for x in flags if x == '--allow-truncated-tail']
            diffs = compare(core, run_oracle(paths, oflags))
            self.assertEqual(diffs, [], 'differs from the oracle')
        return core

    @staticmethod
    def du(rng_seed, counter, phase):
        import random
        return fuzzgen.make_du(random.Random(rng_seed), counter, phase)

    @staticmethod
    def rec(du, bad=(), hdrs=HDR):
        r = fuzzgen.pack(du, hdrs)
        for k in bad:
            r = r[:182 * k + 8] + bytes([r[182 * k + 8] ^ 0x10]) + r[182 * k + 9:]
        return r


# ------------------------------------------------------------- hand vectors

class HandVectors(Case):
    """Expected outputs written from the SPEC rules; each is also compared with the oracle."""

    def test_v01_clean_stream(self):                       # SPEC 4.4 (rule B), 5
        recs = [self.rec(self.du(10 * c + p, 1000 + c, p)) for c in range(3) for p in range(3)]
        rc, _, rep, tr = self.check([self.f(recs)])
        self.assertEqual(sorted(units(tr)), [(1000 + c, p) for c in range(3) for p in range(3)])
        self.assertEqual(rep['salvaged_complete_groups'], 3)
        self.assertEqual(rep['original_complete_groups'], 3)
        self.assertEqual(rep['assigned_record_observations'], 9)
        self.assertEqual(units(tr)[(1001, 2)], self.du(12, 1001, 2))

    def test_v02_standalone_phase0(self):                  # SPEC 4.3 (rule A)
        d = self.du(1, 777, 0)
        _, _, rep, tr = self.check([self.f([self.rec(d)])])
        self.assertEqual(list(units(tr)), [(777, 0)])
        self.assertEqual(rep['original_complete_groups'], 0)        # not an intact 0/1/2 run

    def test_v03_standalone_partial_needs_packets_0_and_3(self):
        d = self.du(2, 778, 0)
        _, _, _, tr = self.check([self.f([self.rec(d, bad=(1, 2))])])
        self.assertEqual(units(tr), {})
        self.assertEqual(list(rows(tr).items()), [(778 * 3, (True, False, False, True))])
        for bad in ((3,), (0, 3), (0,), (1, 2, 3)):
            _, _, _, tr = self.check([self.f([self.rec(d, bad=bad)])])
            self.assertEqual(len(rows(tr)), 0, 'bad=%r must not be assigned' % (bad,))

    def test_v04_intact_with_bad_unit_crc_is_unusable(self):  # SPEC 4.2
        d = bytearray(self.du(3, 779, 0))
        d[100] ^= 1                                          # unit CRC now wrong, packet CRCs recomputed
        _, _, _, tr = self.check([self.f([self.rec(bytes(d))])])
        self.assertEqual(len(rows(tr)), 0)

    def test_v05_wrong_header_on_good_packet_is_unusable(self):  # SPEC 4.2
        d = self.du(4, 780, 0)
        for k in range(4):
            h = list(HDR)
            h[k] = 0x55
            _, _, _, tr = self.check([self.f([self.rec(d, hdrs=h)])])
            self.assertEqual(len(rows(tr)), 0, 'header %d' % k)
        # a damaged packet's header is irrelevant
        r = bytearray(self.rec(d, bad=(1,)))
        r[182] = 0x55
        _, _, _, tr = self.check([self.f([bytes(r)])])
        self.assertEqual(list(rows(tr).items()), [(780 * 3, (True, False, True, True))])

    def test_v06_rule_c_partial_run(self):                 # SPEC 4.5
        a = self.rec(self.du(5, 900, 0), bad=(1, 2))
        b = self.rec(self.du(6, 0, 1), bad=(1, 2, 3))
        c = self.rec(self.du(7, 0, 2), bad=(1, 2, 3))
        d = self.rec(self.du(8, 901, 0), bad=(1, 2))
        _, _, rep, tr = self.check([self.f([a, b, c, d])])
        self.assertEqual(sorted(rows(tr)), [900 * 3, 900 * 3 + 1, 900 * 3 + 2, 901 * 3])
        self.assertEqual(rep['assigned_record_observations'], 4)
        self.assertEqual(rows(tr)[900 * 3 + 1], (True, False, False, False))

    def test_v07_rule_c_counter_delta_must_be_one(self):   # SPEC 4.5
        for delta in (0, 2, 3, -1, -2):
            a = self.rec(self.du(5, 900, 0), bad=(1, 2))
            b = self.rec(self.du(6, 0, 1), bad=(1, 2, 3))
            c = self.rec(self.du(7, 0, 2), bad=(1, 2, 3))
            d = self.rec(self.du(8, 900 + delta, 0), bad=(1, 2))
            _, _, _, tr = self.check([self.f([a, b, c, d])])
            self.assertNotIn(900 * 3 + 1, rows(tr), 'delta %d' % delta)

    def test_v08_rule_c_counter_wraps(self):               # SPEC 4.5
        a = self.rec(self.du(5, 0xFFFFFFFF, 0), bad=(1, 2))
        b = self.rec(self.du(6, 0, 1), bad=(1, 2, 3))
        c = self.rec(self.du(7, 0, 2), bad=(1, 2, 3))
        d = self.rec(self.du(8, 0, 0), bad=(1, 2))
        _, _, _, tr = self.check([self.f([a, b, c, d])])
        self.assertEqual(sorted(rows(tr)), [0, 3 * 0xFFFFFFFF, 3 * 0xFFFFFFFF + 1, 3 * 0xFFFFFFFF + 2])

    def test_v09_rule_c_needs_every_record_usable_and_packet0(self):  # SPEC 4.5
        a = self.rec(self.du(5, 900, 0), bad=(1, 2))
        b = self.rec(self.du(6, 0, 1), bad=(1, 2, 3))
        c = self.rec(self.du(7, 0, 2), bad=(1, 2, 3))
        d = self.rec(self.du(8, 901, 0), bad=(1, 2))
        # packet 0 of the second record bad: phase unknown
        _, _, _, tr = self.check([self.f([a, self.rec(self.du(6, 0, 1), bad=(0, 1)), c, d])])
        self.assertEqual(sorted(rows(tr)), [900 * 3, 901 * 3])
        # unusable record inside the run (wrong header on a good packet)
        h = list(HDR)
        h[3] = 0x55
        _, _, _, tr = self.check([self.f([a, self.rec(self.du(6, 0, 1), bad=(1, 2), hdrs=h), c, d])])
        self.assertEqual(sorted(rows(tr)), [900 * 3, 901 * 3])
        # a record of another length inside the run
        _, _, _, tr = self.check([self.f([a, b, bytes(727), c, d])])
        self.assertEqual(sorted(rows(tr)), [900 * 3, 901 * 3])

    def test_v10_phase_nibble_must_be_exact(self):          # SPEC 4.1
        for nib in (3, 4, 15):
            d = bytearray(self.du(9, 950, 0))
            d[1] = (nib << 4) | (d[1] & 15)
            cr = fuzzgen.crc16(bytes(d[:714]))
            d[714], d[715] = cr >> 8, cr & 255
            _, _, _, tr = self.check([self.f([self.rec(bytes(d))])])
            self.assertEqual(len(rows(tr)), 0)

    def test_v11_run_of_intact_records_longer_than_a_group(self):   # SPEC 4.4: windows slide
        recs = [self.rec(self.du(100 + 3 * c + p, 300 + c, p)) for c in range(6) for p in range(3)]
        recs[5] = self.rec(self.du(100 + 5, 300, 2), bad=(2,))     # (300,2) damaged
        _, _, rep, tr = self.check([self.f(recs)])
        # (300,2) is partial but sits in a 0/1/2/0 run, so it is assigned and leaves a packet row
        self.assertEqual(rep['assigned_record_observations'], 18)
        self.assertEqual(len(rows(tr)), 18)
        self.assertEqual(len(units(tr)), 17)
        self.assertEqual(rep['original_complete_groups'], 5)

    def test_v12_odd_length_record_breaks_the_run(self):    # SPEC 4.2
        r = [self.rec(self.du(20 + p, 960, p)) for p in range(3)]
        _, _, _, tr = self.check([self.f([r[0], bytes(100), r[1], r[2]])])
        self.assertEqual(sorted(rows(tr)), [960 * 3])       # only the standalone phase-0 record
        _, _, _, tr = self.check([self.f([r[0], r[1], r[2]])])
        self.assertEqual(len(rows(tr)), 3)

    def test_v13_conflicting_copies_are_quarantined(self):  # SPEC 5.2
        base = [self.rec(self.du(30 + p, 970, p)) for p in range(3)]
        other = [self.rec(self.du(40 + p, 970, p)) for p in range(3)]       # same coordinates, other content
        _, _, rep, tr = self.check([self.f(base), self.f(other)])
        self.assertEqual(units(tr), {})
        self.assertEqual(rep['conflicting_data_units'], [[970, 0], [970, 1], [970, 2]])
        self.assertEqual(rep['missing_baseline_groups'], [970])
        self.assertEqual(len(rows(tr)), 0)                  # quarantined coordinates leave no packet row
        # identical copies are not a conflict
        _, _, rep, tr = self.check([self.f(base), self.f(base)])
        self.assertEqual(len(units(tr)), 3)
        self.assertEqual(rep['assigned_record_observations'], 6)

    def test_v14_single_packet_conflict_withholds_whole_unit(self):   # SPEC 5.2
        a = [self.rec(self.du(50, 971, 0), bad=(1, 2)), self.rec(self.du(51, 0, 1), bad=(1, 2, 3)),
             self.rec(self.du(52, 0, 2), bad=(1, 2, 3)), self.rec(self.du(53, 972, 0), bad=(1, 2))]
        b = [self.rec(self.du(50, 971, 0), bad=(1, 2)), self.rec(self.du(99, 0, 1), bad=(1, 2, 3)),
             self.rec(self.du(52, 0, 2), bad=(1, 2, 3)), self.rec(self.du(53, 972, 0), bad=(1, 2))]
        _, _, rep, tr = self.check([self.f(a), self.f(b)])
        self.assertEqual(rep['conflicting_data_units'], [[971, 1]])
        self.assertNotIn(971 * 3 + 1, rows(tr))
        self.assertIn(971 * 3, rows(tr))

    def test_v15_complementary_packets_assemble_a_unit(self):  # SPEC 5.1
        d0, d1, d2 = self.du(60, 980, 0), self.du(61, 0, 1), self.du(62, 0, 2)
        n = self.du(63, 981, 0)
        fa = [self.rec(d0, bad=(1,)), self.rec(d1, bad=(1, 3)), self.rec(d2, bad=(2, 3)), self.rec(n, bad=(1, 2))]
        fb = [self.rec(d0, bad=(2,)), self.rec(d1, bad=(2,)), self.rec(d2, bad=(1, 3)), self.rec(n, bad=(1, 2))]
        _, _, rep, tr = self.check([self.f(fa), self.f(fb)])
        u = units(tr)
        self.assertEqual(u[(980, 0)], d0)
        self.assertEqual(u[(980, 1)], d1)
        self.assertNotIn((980, 2), u)                        # packet 3 of phase 2 never received
        self.assertEqual(rows(tr)[980 * 3 + 2], (True, True, True, False))

    def test_v16_reassembly_crc_failure_withholds_unit(self):  # SPEC 5.3
        x = bytearray(self.du(70, 985, 0))
        y = bytearray(x)
        y[200] ^= 0xFF                                       # packet 1
        y[400] ^= 0xFF                                       # packet 2 (stale unit CRC: Y is not a valid unit)
        # file A: packets 0, 1 of X (and 3); file B: packets 0, 2 of Y (and 3)
        a = self.rec(bytes(x), bad=(2,))
        b = self.rec(bytes(y), bad=(1,))
        _, _, rep, tr = self.check([self.f([a]), self.f([b])])
        self.assertEqual(rep['reassembly_crc_failures'], 1)
        self.assertEqual(units(tr), {})
        self.assertEqual(len(rows(tr)), 0)

    def test_v17_phase_one_two_counter_field_is_ignored(self):  # SPEC 4.1
        recs = []
        for p in range(3):
            d = bytearray(self.du(80 + p, 990, p))
            if p:
                d[664:668] = b'\xde\xad\xbe\xef'
                cr = fuzzgen.crc16(bytes(d[:714]))
                d[714], d[715] = cr >> 8, cr & 255
            recs.append(self.rec(bytes(d)))
        _, _, _, tr = self.check([self.f(recs)])
        self.assertEqual(sorted(units(tr)), [(990, 0), (990, 1), (990, 2)])

    def test_v18_empty_input(self):
        _, _, rep, tr = self.check([self.f([])])
        self.assertEqual((len(units(tr)), rep['assigned_record_observations']), (0, 0))

    def test_v20_rejected_record_counts(self):               # SPEC 4.2, 8.2
        bad_du = bytearray(self.du(3, 783, 0))
        bad_du[100] ^= 1                                     # unit CRC wrong, packet CRCs recomputed
        h = list(HDR)
        h[2] = 0x55
        both = bytearray(self.du(4, 784, 0))
        both[100] ^= 1                                       # wrong header AND wrong unit CRC: counted as header
        recs = [self.rec(bytes(bad_du)), self.rec(self.du(4, 785, 0), hdrs=h), self.rec(bytes(both), hdrs=h),
                bytes(100), self.rec(self.du(5, 786, 0), bad=(1, 2))]
        _, _, rep, tr = self.check([self.f(recs), self.f(recs[:1])])
        self.assertEqual(rep['rejected_record_observations'], {'complete_du_crc': 2, 'unexpected_packet_header': 2})
        self.assertEqual(list(units(tr)), [])
        _, _, rep, _ = self.check([self.f([self.rec(self.du(5, 787, 0))])])
        self.assertNotIn('rejected_record_observations', rep)   # present only when something was rejected

    def test_v19_output_is_sorted_and_typed(self):
        recs = [self.rec(self.du(5, 4000, 0)), self.rec(self.du(6, 7, 0)), self.rec(self.du(7, 4000000000, 0))]
        _, _, _, tr = self.check([self.f(recs)])
        self.assertEqual(list(tr['du']['counters']), [7, 4000, 4000000000])
        self.assertEqual(tr['du']['counters'].dtype, np.uint32)
        self.assertEqual(tr['du']['phases'].dtype, np.uint8)
        self.assertEqual(tr['pk']['ticks'].dtype, np.int64)
        self.assertEqual(list(tr['pk']['ticks']), [21, 12000, 12000000000])


# ---------------------------------------------------------------- container

class Container(Case):
    def test_truncated_payload(self):
        recs = [self.rec(self.du(p, 5, p)) for p in range(3)]
        tail = struct.pack('<I', 728) + bytes(100)
        p = self.f(recs, tail)
        rc, err, _, _ = run_core([p])
        self.assertEqual(rc, 1)
        self.assertIn('truncated record', err)
        if HAVE_ORACLE:
            self.assertNotEqual(run_oracle([p])[0], 0)
        _, _, rep, tr = self.check([p], ['--allow-truncated-tail'])
        self.assertEqual(len(units(tr)), 3)
        self.assertEqual(rep['truncated_tails_ignored'][0]['kind'], 'payload')
        self.assertEqual(rep['truncated_tails_ignored'][0]['declared'], 728)
        self.assertEqual(rep['truncated_tails_ignored'][0]['bytes'], 100)

    def test_truncated_header(self):
        recs = [self.rec(self.du(p, 5, p)) for p in range(3)]
        p = self.f(recs, b'\x01\x02')
        self.assertEqual(run_core([p])[0], 1)
        _, _, rep, _ = self.check([p], ['--allow-truncated-tail'])
        self.assertEqual(rep['truncated_tails_ignored'][0]['kind'], 'header')
        self.assertEqual(rep['truncated_tails_ignored'][0]['bytes'], 2)

    def test_bad_lengths(self):
        recs = [self.rec(self.du(p, 5, p)) for p in range(3)]
        for L in (0, 1048577, 1 << 24, 0xFFFFFFFF):
            p = self.td / ('bad%d.bin' % L)
            p.write_bytes(fuzzgen.dump_bytes(recs) + struct.pack('<I', L) + bytes(10))
            rc, err, _, _ = run_core([p], ['--allow-truncated-tail'])
            self.assertEqual(rc, 1, 'length %d' % L)
            self.assertIn('bad record length', err)
            if HAVE_ORACLE:
                self.assertNotEqual(run_oracle([p], ['--allow-truncated-tail'])[0], 0)

    def test_max_length_record_is_accepted(self):
        recs = [self.rec(self.du(p, 5, p)) for p in range(3)]
        big = bytes(1048576)
        p = self.f(recs + [big])
        _, _, rep, tr = self.check([p])
        self.assertEqual(len(units(tr)), 3)
        self.assertEqual(rep['assigned_record_observations'], 3)

    def test_missing_file(self):
        self.assertEqual(run_core([self.td / 'absent.bin'])[0], 1)

    def test_directory_input_is_refused(self):             # SPEC 3: the oracle fails with IsADirectoryError
        d = self.td / 'adir'
        d.mkdir()
        good = self.f([self.rec(self.du(p, 5, p)) for p in range(3)])
        for flags in ((), ('--unit-merge',), ('--allow-truncated-tail',)):
            for paths in ([d], [good, d], [d, good]):
                rc, err, _, _ = run_core(paths, flags)
                self.assertEqual(rc, 1, '%r %r' % (flags, [p.name for p in paths]))
                self.assertIn('not a regular file', err)
                self.assertIn(str(d), err)
        if HAVE_ORACLE:
            for paths in ([d], [good, d]):
                self.assertNotEqual(run_oracle(paths)[0], 0)

    def test_other_non_regular_inputs_are_refused(self):    # device and FIFO: refused without being opened
        rc, err, _, _ = run_core(['/dev/null'])
        self.assertEqual(rc, 1)
        self.assertIn('not a regular file', err)
        fifo = self.td / 'fifo.bin'
        os.mkfifo(fifo)
        p = subprocess.run([str(CLI), '-o', str(self.td / 'o.kct'), str(fifo)], capture_output=True, text=True,
                           timeout=60)                   # must not block waiting for a writer
        self.assertEqual(p.returncode, 1)
        self.assertIn('not a regular file', p.stderr)
        if HAVE_ORACLE:                                     # deliberate difference: the oracle reads /dev/null as empty
            self.assertEqual(run_oracle(['/dev/null'])[0], 0)

    def test_symlink_to_a_regular_file_is_an_input(self):
        good = self.f([self.rec(self.du(p, 5, p)) for p in range(3)])
        link = self.td / 'link.msc.bin'
        os.symlink(good, link)
        _, _, rep, tr = self.check([link])
        self.assertEqual(len(units(tr)), 3)


# --------------------------------------------------------------- command line

POOLED_JSON_KEYS = ['files', 'records', 'assigned_record_observations', 'original_complete_groups',
                    'salvaged_complete_groups', 'extra_groups', 'missing_baseline_groups',
                    'crc_good_data_units', 'conflicting_data_units', 'reassembly_crc_failures',
                    'truncated_tails_ignored']
MERGE_JSON_KEYS = POOLED_JSON_KEYS + ['unit_merge', 'input_quarantined_data_units']


class Cli(Case):
    """The command-line contract (SPEC 8.3): exit 0 success; 1 I/O or format error, no report and no output;
    2 usage error. OUT must not exist unless --force is given; -o may be given once."""

    def cli(self, *args):
        p = subprocess.run([str(CLI), *map(str, args)], capture_output=True, text=True, timeout=120)
        return p.returncode, p.stdout, p.stderr

    def good(self):
        return self.f([self.rec(self.du(10 * c + p, 200 + c, p)) for c in range(2) for p in range(3)])

    def test_success_exit_0_report_on_stdout(self):
        out = self.td / 'o.kct'
        rc, so, se = self.cli('-o', out, self.good())
        self.assertEqual(rc, 0, se)
        rep = json.loads(so)
        self.assertEqual(list(rep), POOLED_JSON_KEYS)         # the pooled-mode report format (SPEC 8.2)
        self.assertEqual(rep['crc_good_data_units'], 6)
        self.assertEqual(T.read_kct(out.read_bytes())['crc_good_data_units'], 6)

    def test_usage_errors_exit_2_and_write_nothing(self):
        g, out, out2 = self.good(), self.td / 'u.kct', self.td / 'v.kct'
        cases = {'no arguments': [], 'no -o': [g], 'no input': ['-o', out], 'unknown option': ['--bogus', '-o', out, g],
                 '-o without a name': [g, '-o'], 'repeated -o': ['-o', out, '-o', out2, g],
                 'repeated -o, same name': ['-o', out, '-o', out, g], '-h': ['-h', '-o', out, g],
                 '-o repeated after the inputs': ['-o', out, g, '-o', out2]}
        for name, args in cases.items():
            rc, so, se = self.cli(*args)
            self.assertEqual(rc, 2, '%s: %s' % (name, se))
            self.assertEqual(so, '', name)
            self.assertIn('usage', se, name)
            self.assertFalse(out.exists() or out2.exists(), name)
        rc, _, se = self.cli('-o', out, '-o', out2, g)
        self.assertIn('more than once', se)
        if HAVE_ORACLE:                                       # the oracle's own usage errors are exit 2 as well
            p = subprocess.run([sys.executable, str(ORACLE)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(p.returncode, 2)

    def test_io_and_format_errors_exit_1_without_report_or_output(self):
        out = self.td / 'e.kct'
        d = self.td / 'adir'
        d.mkdir()
        zero = self.td / 'zero.bin'
        zero.write_bytes(struct.pack('<I', 0))
        trunc = self.f([], struct.pack('<I', 728) + bytes(5))
        short = self.f([], b'\x01\x02')
        good = self.good()
        for name, args, msg in (('missing', [self.td / 'absent.bin'], 'cannot open'),
                                ('directory', [d], 'not a regular file'),
                                ('good then missing', [good, self.td / 'absent.bin'], 'cannot open'),
                                ('bad length', [zero], 'bad record length'),
                                ('truncated record', [trunc], 'truncated record'),
                                ('truncated header', [short], 'truncated record header'),
                                ('merge mode too', ['--unit-merge', good, d], 'not a regular file')):
            rc, so, se = self.cli('-o', out, *args)
            self.assertEqual(rc, 1, name)
            self.assertEqual(so, '', name)
            self.assertIn(msg, se, name)
            self.assertFalse(out.exists(), name)

    def test_existing_output_is_refused_unless_force(self):
        g, out = self.good(), self.td / 'x.kct'
        out.write_bytes(b'precious')
        for flags in ((), ('--unit-merge',), ('--allow-truncated-tail',)):
            rc, so, se = self.cli(*flags, '-o', out, g)
            self.assertEqual(rc, 1, flags)
            self.assertEqual(so, '')
            self.assertIn('exists', se)
            self.assertIn('--force', se)
            self.assertEqual(out.read_bytes(), b'precious')
        # refused before any input is read
        rc, _, se = self.cli('-o', out, self.td / 'absent.bin')
        self.assertEqual(rc, 1)
        self.assertIn('exists', se)
        rc, so, se = self.cli('--force', '-o', out, g)
        self.assertEqual(rc, 0, se)
        self.assertEqual(T.read_kct(out.read_bytes())['crc_good_data_units'], 6)
        self.assertEqual(json.loads(so)['crc_good_data_units'], 6)
        # --force on a name that does not exist, given twice, after the inputs
        new = self.td / 'new.kct'
        rc, _, se = self.cli(g, '--force', '--force', '-o', new)
        self.assertEqual(rc, 0, se)
        self.assertEqual(new.read_bytes(), out.read_bytes())
        # a failed run with --force leaves the existing file alone
        rc, _, _ = self.cli('--force', '-o', out, self.td / 'absent.bin')
        self.assertEqual(rc, 1)
        self.assertEqual(T.read_kct(out.read_bytes())['crc_good_data_units'], 6)
        if HAVE_ORACLE:                                       # the oracle refuses an existing --out too
            os.mkdir(self.td / 'existing_out')
            p = subprocess.run([sys.executable, str(ORACLE), str(g), '--transport-only', '--out',
                                str(self.td / 'existing_out')], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(p.returncode, 1)

    def test_output_that_is_not_a_regular_file_is_refused(self):
        g, d = self.good(), self.td / 'dout'
        d.mkdir()
        for flags in ((), ('--force',)):
            rc, _, se = self.cli(*flags, '-o', d, g)
            self.assertEqual(rc, 1)
            self.assertTrue('exists' in se or 'not a regular file' in se, se)
        rc, _, se = self.cli('--force', '-o', '/dev/null', g)
        self.assertEqual(rc, 1)
        self.assertIn('not a regular file', se)
        rc, _, se = self.cli('-o', self.td / 'no_such_dir' / 'x.kct', g)
        self.assertEqual(rc, 1)
        self.assertIn('cannot write', se)

    def test_output_may_not_be_an_input(self):
        g = self.good()
        before = g.read_bytes()
        alias = {'same name': g, 'symlink': self.td / 'sym.kct', 'hard link': self.td / 'hard.kct'}
        os.symlink(g, alias['symlink'])
        os.link(g, alias['hard link'])
        for name, o in alias.items():
            rc, so, se = self.cli('--force', '-o', o, g)
            self.assertEqual(rc, 1, name)
            self.assertEqual(so, '')
            self.assertIn('also the output', se, name)
            self.assertEqual(g.read_bytes(), before, name)


# ---------------------------------------------------------- words and merge

class Words(unittest.TestCase):
    @unittest.skipUnless(LIB.exists(), 'libkcbs_core.so not built')
    def test_crc_and_words_via_ctypes(self):
        lib = ctypes.CDLL(str(LIB))
        lib.kcbs_crc16.restype = ctypes.c_uint16
        lib.kcbs_crc16.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
        self.assertEqual(lib.kcbs_crc16(b'123456789', 9), 0xD64E)
        self.assertEqual(lib.kcbs_crc16(b'', 0), 0)
        self.assertEqual(lib.kcbs_crc16(b'\x00' * 10, 10), fuzzgen.crc16(b'\x00' * 10))
        # words against the layout of scripts/group_key_audit.py
        spec = importlib.util.spec_from_file_location('gka', ROOT / 'scripts' / 'group_key_audit.py')
        gka = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gka)
        rng = np.random.default_rng(5)
        du = rng.integers(0, 256, (3, 716), dtype=np.uint8)
        modes, payload = gka.group_words(du)
        out = (ctypes.c_uint8 * (60 * 33))()
        lib.kcbs_extract_words.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        lib.kcbs_extract_words(du.ctypes.data, ctypes.addressof(out))
        got = np.frombuffer(out, np.uint8).reshape(60, 33)
        np.testing.assert_array_equal(got[:, 0], modes)
        np.testing.assert_array_equal(got[:, 1:], payload)

    def test_layout_constants(self):
        # SPEC 7: payloads at 7/40/73/106 + 131 c; the last payload ends at du[662], where the trailer begins
        self.assertEqual([7 + 33 * r for r in range(4)], [7, 40, 73, 106])
        self.assertEqual(106 + 131 * 4 + 32, 662)


class MergeRule(Case):
    """Unit-level merge (--unit-merge) against the rule of merge_transports.py, written out here."""

    @staticmethod
    def reference(inputs):
        """inputs: list of dicts (counter, phase) -> du. First copy wins within an input; differing copies drop."""
        units, conflicts = {}, set()
        for mine in inputs:
            for k, d in mine.items():
                if k in units and units[k] != d:
                    conflicts.add(k)
                units.setdefault(k, d)
        for k in conflicts:
            units.pop(k, None)
        return units, conflicts

    def merged(self, paths):
        rc, err, rep, tr = run_core(paths, ['--unit-merge'])
        self.assertEqual(rc, 0, err)
        return units(tr), err

    def test_hand_vector_conflict_and_union(self):
        g = [self.rec(self.du(10 + p, 1100, p)) for p in range(3)]
        h = [self.rec(self.du(20 + p, 1100, p)) for p in range(3)]       # same coordinates, other content
        k = [self.rec(self.du(30 + p, 1101, p)) for p in range(3)]
        a = self.f(g[:2] + k)            # (1100,0), (1100,1) + group 1101
        b = self.f(g + [h[0]])           # (1100,0) seen with two contents in this input: quarantined there
        c = self.f(h[:1] + [self.rec(self.du(99, 0, 1))])      # (1100,0) with the other content
        got, err = self.merged([a, b])
        self.assertEqual(sorted(got), [(1100, 0), (1100, 1), (1100, 2), (1101, 0), (1101, 1), (1101, 2)])
        self.assertEqual(got[(1100, 0)], self.du(10, 1100, 0))
        got, err = self.merged([a, b, c])
        self.assertNotIn((1100, 0), got)                       # c's copy differs: dropped everywhere
        self.assertIn('dropped 1 conflicting', err)
        self.assertEqual(len(got), 5)
        self.assertEqual(self.merged([c, b, a])[0], got)       # order independent

    @unittest.skipUnless(HAVE_ORACLE, 'oracle not available')
    def test_fuzz_inputs_against_reference_rule(self):
        for seed in range(500, 540):
            files, trunc, desc = fuzzgen.make_case(seed)
            if len(files) < 2:
                continue
            paths = []
            for i, b in enumerate(files):
                p = self.td / ('m%d_%d.msc.bin' % (seed, i))
                p.write_bytes(b)
                paths.append(p)
            flags = ['--allow-truncated-tail'] if trunc else []
            per = []
            for p in paths:
                rc, rep, arr = run_oracle([p], flags)
                self.assertEqual(rc, 0)
                per.append({(int(c), int(ph)): bytes(d) for c, ph, d in
                            zip(arr['data_units']['counters'], arr['data_units']['phases'], arr['data_units']['du'])})
            want, conflicts = self.reference(per)
            rc, err, rep, tr = run_core(paths, ['--unit-merge', *flags])
            self.assertEqual(rc, 0, err)
            self.assertEqual(units(tr), want, 'seed %d (%s)' % (seed, desc))

    @unittest.skipUnless(HAVE_ORACLE, 'oracle not available')
    def test_against_merge_transports_script(self):
        """The repository's merge_transports.py on the oracle's per-input transports (skipped if it cannot run)."""
        script = ROOT / 'scripts' / 'merge_transports.py'
        dumps = sorted((ROOT / 'dumps').glob('*.msc.bin'))
        if not script.exists() or len(dumps) < 2:
            self.skipTest('merge_transports.py or dumps missing')
        dirs = []
        for i, p in enumerate(dumps):
            out = self.td / ('t%d' % i)
            r = subprocess.run([sys.executable, str(ORACLE), str(p), '--out', str(out), '--transport-only'],
                               cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            dirs.append(out)
        out = self.td / 'merged'
        r = subprocess.run([sys.executable, str(script), str(out), *map(str, dirs)], cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            self.skipTest('merge_transports.py could not run here: ' + (r.stderr.strip().splitlines() or [''])[-1])
        ref = np.load(out / 'data_units.npz')
        got, err = self.merged(dumps)
        want = {(int(c), int(p)): bytes(d) for c, p, d in zip(ref['counters'], ref['phases'], ref['du'])}
        self.assertEqual(got, want)


def fast_crc(b):
    return binascii.crc_hqx(b, 0xFFFF) ^ 0xFFFF


def parse_records(data):
    """Complete records of a dump (a truncated tail and anything after a bad length is dropped)."""
    recs, off = [], 0
    while off + 4 <= len(data):
        n = struct.unpack_from('<I', data, off)[0]
        if n == 0 or n > 1048576 or off + 4 + n > len(data):
            break
        recs.append(data[off + 4:off + 4 + n])
        off += 4 + n
    return recs


def intact_phase_counter(rec):
    """(phase, counter) of a SPEC 4.2 intact record (728 octets, four good packets with the expected headers,
    good data-unit CRC); None otherwise."""
    if len(rec) != 728:
        return None
    du = b''
    for k in range(4):
        pk = rec[182 * k:182 * k + 182]
        if fast_crc(pk[:180]) != (pk[180] << 8 | pk[181]) or pk[0] != HDR[k]:
            return None
        du += pk[1:180]
    if fast_crc(du[:714]) != (du[714] << 8 | du[715]):
        return None
    return du[1] >> 4, int.from_bytes(du[664:668], 'big')


def baseline_counters(data):
    """Counters of the SPEC 4.4 (rule B) hits of one dump: three consecutive intact records, phases 0, 1, 2."""
    recs = [intact_phase_counter(r) for r in parse_records(data)]
    return {a[1] for a, b, c in zip(recs, recs[1:], recs[2:]) if a and b and c and (a[0], b[0], c[0]) == (0, 1, 2)}


class MergeReport(Case):
    """--unit-merge: what the machine-readable output says (SPEC 6.2, 8.2). A coordinate the merge drops because
    its copies differ is listed in conflicting_data_units (JSON, and the KCT1 conflict list and n_conflicts)."""

    def merged(self, paths, flags=()):
        rc, err, rep, tr = run_core(paths, ['--unit-merge', *flags])
        self.assertEqual(rc, 0, err)
        return err, rep, tr

    def vectors(self):
        g = [self.rec(self.du(10 + p, 1100, p)) for p in range(3)]
        h = [self.rec(self.du(20 + p, 1100, p)) for p in range(3)]       # same coordinates, other content
        k = [self.rec(self.du(30 + p, 1101, p)) for p in range(3)]
        a = self.f(g[:2] + k)            # (1100,0) alone, (1100,1) unassigned; group 1101 is a rule-B hit
        b = self.f(g + [h[0]])           # group 1100 is a rule-B hit, then (1100,0) seen with other content:
        #                                  quarantined inside this input (so b holds only (1100,1), (1100,2))
        c = self.f(h[:1] + [self.rec(self.du(99, 0, 1))])      # (1100,0) with the other content
        return a, b, c

    def test_hand_vector_dropped_conflict_is_reported(self):
        a, b, c = self.vectors()
        err, rep, tr = self.merged([a, b])           # nothing dropped by the merge; b's own quarantine is listed apart
        self.assertEqual(list(rep), MERGE_JSON_KEYS)
        self.assertEqual((rep['files'], rep['records'], rep['assigned_record_observations']), (2, 9, 8))
        self.assertEqual((rep['crc_good_data_units'], rep['salvaged_complete_groups']), (6, 2))
        self.assertEqual((rep['original_complete_groups'], rep['extra_groups'], rep['missing_baseline_groups']), (2, 0, []))
        self.assertEqual(rep['conflicting_data_units'], [])
        self.assertEqual(rep['input_quarantined_data_units'], [[1100, 0]])
        self.assertIs(rep['unit_merge'], True)
        self.assertIn('dropped 0 conflicting', err)
        err, rep, tr = self.merged([a, b, c])        # c's copy of (1100,0) differs from a's: the merge drops it
        self.assertEqual(rep['conflicting_data_units'], [[1100, 0]])
        self.assertEqual(tr['t']['conflicting_data_units'], [[1100, 0]])          # the KCT1 conflict list
        self.assertEqual((rep['crc_good_data_units'], rep['salvaged_complete_groups']), (5, 1))
        self.assertEqual((rep['original_complete_groups'], rep['extra_groups'], rep['missing_baseline_groups']),
                         (2, 0, [1100]))
        self.assertEqual(rep['input_quarantined_data_units'], [[1100, 0]])
        self.assertIn('dropped 1 conflicting', err)
        self.assertNotIn((1100, 0), units(tr))
        self.assertEqual(len(rows(tr)), 5)                                          # a packet row per unit, nothing else
        kct = self.td / 'kept.kct'
        run_core([a, b, c], ['--unit-merge'], keep=kct)
        self.assertEqual(struct.unpack_from('<I', kct.read_bytes(), 16)[0], 1)    # header n_conflicts
        # the same inputs in another order give the same report
        err2, rep2, tr2 = self.merged([c, b, a])
        self.assertEqual(rep2['conflicting_data_units'], [[1100, 0]])
        self.assertEqual({k: v for k, v in rep2.items() if k != 'files'}, {k: v for k, v in rep.items() if k != 'files'})

    def test_conflicts_are_sorted_and_each_listed_once(self):
        # three inputs disagree about two coordinates; the list is sorted whatever the order of discovery
        a = self.f([self.rec(self.du(1, 2000, 0)), self.rec(self.du(2, 1990, 0))])
        b = self.f([self.rec(self.du(3, 2000, 0)), self.rec(self.du(4, 1990, 0))])
        c = self.f([self.rec(self.du(5, 2000, 0))])
        for order in ([a, b, c], [c, b, a], [b, c, a]):
            _, rep, tr = self.merged(order)
            self.assertEqual(rep['conflicting_data_units'], [[1990, 0], [2000, 0]])
            self.assertEqual(tr['t']['conflicting_data_units'], [[1990, 0], [2000, 0]])
            self.assertEqual(rep['crc_good_data_units'], 0)
            self.assertEqual(rep['missing_baseline_groups'], [])     # no rule-B hit: nothing baseline

    def test_pooled_mode_format_is_unchanged(self):
        a, b, c = self.vectors()
        rc, err, rep, tr = run_core([a, b, c])
        self.assertEqual(rc, 0, err)
        self.assertEqual(list(rep), POOLED_JSON_KEYS)
        self.assertEqual(rep['conflicting_data_units'], [[1100, 0]])           # pooled: quarantined, whatever the input

    def test_single_input_merge_equals_pooled(self):
        """With one input the merge changes nothing: every counter and every array equals pooled mode's, and the
        coordinates the input quarantined are listed apart (they are not conflicts the merge dropped)."""
        seen_quarantine = 0
        for seed in range(1, 61):
            files, trunc, desc = fuzzgen.make_case(seed)
            p = self.td / ('s%d.msc.bin' % seed)
            p.write_bytes(files[0])
            flags = ['--allow-truncated-tail'] if trunc else []
            rc, err, rep_p, tr_p = run_core([p], flags)
            self.assertEqual(rc, 0, err)
            rc, err, rep_m, tr_m = run_core([p], ['--unit-merge', *flags])
            self.assertEqual(rc, 0, err)
            self.assertEqual(rep_m['conflicting_data_units'], [], 'seed %d' % seed)
            self.assertEqual(rep_m['input_quarantined_data_units'], rep_p['conflicting_data_units'], 'seed %d' % seed)
            seen_quarantine += bool(rep_p['conflicting_data_units'])
            for k in POOLED_JSON_KEYS:
                if k != 'conflicting_data_units':
                    self.assertEqual(rep_m[k], rep_p[k], 'seed %d (%s) %s' % (seed, desc, k))
            self.assertEqual(rep_m.get('rejected_record_observations'), rep_p.get('rejected_record_observations'))
            self.assertEqual(units(tr_m), units(tr_p), 'seed %d' % seed)
        self.assertGreater(seen_quarantine, 0, 'the corpus never exercised an input-internal conflict')

    def expected_counters(self, paths, flags, per_input):
        """Every merge-mode counter from first principles (SPEC 6.2): per_input[i] = (units, reassembly failures,
        quarantined coordinates, assigned records, rejected-record counts) of input i salvaged on its own."""
        want, conflicts = MergeRule.reference([x[0] for x in per_input])
        complete = {c for (c, _) in want if all((c, q) in want for q in range(3))}
        base = set()
        records = 0
        for pth in paths:
            data = Path(pth).read_bytes()
            base |= baseline_counters(data)
            records += len(parse_records(data))
        quar = sorted({tuple(c) for x in per_input for c in x[2]})
        rejected = {}
        for x in per_input:
            for k, v in x[4].items():
                rejected[k] = rejected.get(k, 0) + v
        return dict(files=len(paths), records=records,
                    assigned_record_observations=sum(x[3] for x in per_input),
                    original_complete_groups=len(base), salvaged_complete_groups=len(complete),
                    extra_groups=len(complete - base), missing_baseline_groups=sorted(base - complete),
                    crc_good_data_units=len(want), conflicting_data_units=[list(k) for k in sorted(conflicts)],
                    reassembly_crc_failures=sum(x[1] for x in per_input),
                    input_quarantined_data_units=[list(x) for x in quar],
                    rejected_record_observations=rejected), want

    def check_merge_counters(self, seed, paths, flags, per_input):
        want_counters, want = self.expected_counters(paths, flags, per_input)
        rc, err, rep, tr = run_core(paths, ['--unit-merge', *flags])
        self.assertEqual(rc, 0, err)
        label = 'seed %d' % seed
        self.assertEqual(units(tr), want, label)
        for k, v in want_counters.items():
            self.assertEqual(rep.get(k, {}) if k == 'rejected_record_observations' else rep[k], v, '%s %s' % (label, k))
        # the KCT1 file carries the same numbers as the JSON
        t = tr['t']
        for k in ('records', 'assigned_record_observations', 'original_complete_groups', 'salvaged_complete_groups',
                  'extra_groups', 'crc_good_data_units', 'reassembly_crc_failures', 'conflicting_data_units',
                  'missing_baseline_groups'):
            self.assertEqual(t[k], rep[k], '%s KCT %s' % (label, k))
        self.assertEqual(t['n_files'], rep['files'])
        # arithmetic that every mode must satisfy: baseline groups that are complete = complete - extra
        self.assertEqual(rep['salvaged_complete_groups'] - rep['extra_groups'],
                         rep['original_complete_groups'] - len(rep['missing_baseline_groups']), label)
        self.assertEqual(len(rows(tr)), len(want), label)
        return len(rep['conflicting_data_units'])

    def per_input_from_core(self, paths, flags):
        out = []
        for pth in paths:
            rc, err, rep, tr = run_core([pth], flags)
            self.assertEqual(rc, 0, err)
            out.append((units(tr), rep['reassembly_crc_failures'], rep['conflicting_data_units'],
                        rep['assigned_record_observations'], rep.get('rejected_record_observations', {})))
        return out

    def test_fuzz_merge_counters_from_core_single_runs(self):
        """No oracle needed: the per-input salvages come from the core's own pooled runs (which the differential
        tests check against the oracle); the merge-mode numbers are derived independently of the merge code."""
        dropped = quarantined = 0
        for seed in range(500, 560):
            files, trunc, desc = fuzzgen.make_case(seed)
            if len(files) < 2:
                continue
            paths = []
            for i, b in enumerate(files):
                p = self.td / ('c%d_%d.msc.bin' % (seed, i))
                p.write_bytes(b)
                paths.append(p)
            flags = ['--allow-truncated-tail'] if trunc else []
            per = self.per_input_from_core(paths, flags)
            dropped += self.check_merge_counters(seed, paths, flags, per)
            quarantined += sum(bool(x[2]) for x in per)
        self.assertGreater(dropped, 0, 'the corpus never made the merge drop a coordinate')
        self.assertGreater(quarantined, 0, 'the corpus never exercised an input-internal conflict')

    @unittest.skipUnless(HAVE_ORACLE, 'oracle not available')
    def test_fuzz_merge_counters_from_oracle_single_runs(self):
        """The same, with the per-input salvages taken from the oracle, and the baseline-group count checked
        against the oracle's pooled original_complete_groups (the number of distinct rule-B counters)."""
        dropped = 0
        for seed in range(500, 540):
            files, trunc, desc = fuzzgen.make_case(seed)
            if len(files) < 2:
                continue
            paths = []
            for i, b in enumerate(files):
                p = self.td / ('m%d_%d.msc.bin' % (seed, i))
                p.write_bytes(b)
                paths.append(p)
            flags = ['--allow-truncated-tail'] if trunc else []
            per = []
            for p in paths:
                rc, rep, arr = run_oracle([p], flags)
                self.assertEqual(rc, 0)
                per.append(({(int(c), int(ph)): bytes(d) for c, ph, d in
                             zip(arr['data_units']['counters'], arr['data_units']['phases'], arr['data_units']['du'])},
                            rep['reassembly_crc_failures'], rep['conflicting_data_units'],
                            rep['assigned_record_observations'], rep.get('rejected_record_observations', {})))
            want_counters, _ = self.expected_counters(paths, flags, per)
            rc, rep_pooled, _ = run_oracle(paths, flags)
            self.assertEqual(rc, 0)
            self.assertEqual(rep_pooled['original_complete_groups'], want_counters['original_complete_groups'],
                             'seed %d (%s): rule-B counters' % (seed, desc))
            dropped += self.check_merge_counters(seed, paths, flags, per)
        self.assertGreater(dropped, 0, 'the corpus never made the merge drop a coordinate')


# ------------------------------------------------------------- differential

REAL = sorted((ROOT / 'dumps').glob('*.msc.bin'))
DEC4 = sorted((ROOT / 'work' / 'soft').glob('*/msc.bin'))
RX = sorted((ROOT / 'work' / 'reflabel' / 'keyed').glob('*/rx/rf/msc.bin'))


@unittest.skipUnless(HAVE_ORACLE, 'oracle not available')
class DifferentialReal(Case):
    def test_each_bundled_dump(self):
        self.assertTrue(REAL, 'no dumps/*.msc.bin')
        for p in REAL:
            self.check([p])

    def test_all_bundled_dumps_in_one_call(self):
        self.check(REAL)

    @unittest.skipUnless(DEC4, 'Dec-4 dumps not restored')
    def test_dec4_each_dump(self):
        for p in DEC4:
            self.check([p])

    @unittest.skipUnless(DEC4, 'Dec-4 dumps not restored')
    def test_dec4_all_receivers_in_one_call(self):
        self.check(DEC4)
        self.check(REAL + DEC4)

    @unittest.skipUnless(RX, 'receiver dumps not restored')
    def test_receiver_dumps(self):
        for p in RX:
            self.check([p])
        if DEC4:
            self.check(RX + DEC4)                              # the same recordings seen twice


@unittest.skipUnless(HAVE_ORACLE, 'oracle not available')
class DifferentialExhaustive(Case):
    def test_all_three_record_sequences(self):
        syms = ['1111', '1001', '1000', '0001', '1011', 'D', 'H1', 'Hp', 'N3', 'O', None]
        n, bad = exhaustive.run(3, syms, batch=400)
        self.assertEqual(bad, [])
        self.assertEqual(n, 3 * len(syms) ** 3)

    def test_four_record_sequences(self):
        syms = ['1111', '1001', '1000', 'D', 'Hp', None]
        n, bad = exhaustive.run(4, syms, batch=400)
        self.assertEqual(bad, [])
        self.assertEqual(n, 3 * len(syms) ** 4)

    @unittest.skipUnless(os.environ.get('KCBS_EXHAUSTIVE') == 'full', 'set KCBS_EXHAUSTIVE=full')
    def test_full_four_record_sequences(self):
        n, bad = exhaustive.run(4, list(exhaustive.MASKS) + [None], batch=400)
        self.assertEqual(bad, [])
        n, bad = exhaustive.run(4, ['1111', '1001', '1000', 'D', 'H1', 'Hp', 'Hq', 'N3', 'N3p', 'O', None], batch=400)
        self.assertEqual(bad, [])


def fuzz_case(seed):
    """Run one fuzz seed; returns (seed, description, list of differences)."""
    files, trunc, desc = fuzzgen.make_case(seed)
    with tempfile.TemporaryDirectory() as td:
        paths = []
        for i, b in enumerate(files):
            p = Path(td) / ('f%d.msc.bin' % i)
            p.write_bytes(b)
            paths.append(p)
        flags = ['--allow-truncated-tail'] if trunc else []
        diffs = compare(run_core(paths, flags), run_oracle(paths, flags))
    return seed, desc, diffs


@unittest.skipUnless(HAVE_ORACLE, 'oracle not available')
class DifferentialFuzz(unittest.TestCase):
    def test_fuzz_corpus(self):
        n = int(os.environ.get('KCBS_FUZZ_CASES', '120'))
        s0 = int(os.environ.get('KCBS_FUZZ_SEED', '1'))
        with multiprocessing.Pool(2) as pool:
            bad = [r for r in pool.imap_unordered(fuzz_case, range(s0, s0 + n)) if r[2]]
        self.assertEqual(bad, [], '%d of %d fuzz cases differ from the oracle' % (len(bad), n))


# ------------------------------------------------------------- C unit tests

class CUnit(unittest.TestCase):
    def test_c_vectors(self):
        exe = Path(os.environ.get('KCBS_TEST_C', HERE / 'test_core_c')).resolve()
        if not exe.exists():
            self.skipTest('test_core_c not built')
        p = subprocess.run([str(exe)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == '__main__':
    if len(sys.argv) >= 4 and sys.argv[1] == 'fuzz':
        a, b = int(sys.argv[2]), int(sys.argv[3])
        w = int(sys.argv[4]) if len(sys.argv) > 4 else 2
        bad = 0
        with multiprocessing.Pool(w) as pool:
            for seed, desc, diffs in pool.imap_unordered(fuzz_case, range(a, b)):
                if diffs:
                    bad += 1
                    print('MISMATCH seed', seed, desc, diffs, flush=True)
        print('fuzz seeds %d..%d: %d cases, %d mismatches' % (a, b - 1, b - a, bad))
        sys.exit(1 if bad else 0)
    unittest.main()
