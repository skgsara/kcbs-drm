"""Code checks for B0 (protocol.md section 8).  They read no DEV capture, key or corpus file.

    TMPDIR=<scratch> PYTHONDONTWRITEBYTECODE=1 nice -n 19 python3 -m unittest examples/dec01/b0-carousel/tests/test_b0.py -v

Everything runs on synthetic byte arrays and synthetic carousels (counters 5000-9999, far from DEV and from the
sealed TEST window; one synthetic key archive carries a made-up row at counter 43,750,000 to exercise the
sealed-window halt) in temporary directories; the synthetic phrase corpus is committed to a throwaway git repository
in the temporary directory so that the driver's blob check runs for real.  The end-to-end checks run the frozen tool
and salvage scripts as subprocesses on synthetic dumps through run_b0.execute with a synthetic configuration, including
interrupted runs that are resumed; the driver refuses any repository path in such a configuration.  The frozen tool's
own test module is imported only for its synthetic Carousel fixture; it is not run (one of its tests globs contrib/).
The failure-streak and disk halts are exercised through run_b0.execute with run_tool replaced by a replay of the
finished synthetic run's tool outputs (named runs fail instead), so retry, records, halts and resume run for real.
The E1 guard is exercised with the process lookup and the receipt check replaced, and on synthetic process tables and
synthetic receipt paths in a temporary directory; the real lookup is called on a short-lived stand-in process named
e1_adapter.py in a temporary directory (and on an ancestor so named), never acted on.  No test stats or opens E1's
real completion receipt.
"""
import contextlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

STUDY = Path(__file__).resolve().parents[1]
ROOT = STUDY.parents[2]
sys.path.insert(0, str(STUDY/'scripts'))
sys.path.insert(0, str(ROOT/'scripts'))
sys.dont_write_bytecode = True

import b0lib as B  # noqa: E402
import run_b0  # noqa: E402
import summarize_b0 as S  # noqa: E402
import recover_carousel_keys as R  # noqa: E402
import test_recover_carousel_keys as T  # noqa: E402  (synthetic Carousel fixture only)

PACKET_HEADERS = (0x80, 0x01, 0x02, 0x43)


def periodic_stream(P0, n_ticks, first_tick, seed=1):
    """Random carousel content repeating exactly every P0 blocks, with a few fill blocks."""
    rng = np.random.default_rng(seed)
    content = rng.integers(0, 256, (P0, 16), dtype=np.uint8)
    content[::17] = 0xBB
    return {first_tick + i: content[i % P0].copy() for i in range(n_ticks)}


def units_from_plain(plain, keys, seed=2):
    rng = np.random.default_rng(seed)
    units = {}
    for t, m in plain.items():
        row = rng.integers(0, 256, 716, dtype=np.uint8)
        row[1] = (t % 3) << 4 | (row[1] & 15)
        row[664:668] = list((t // 3).to_bytes(4, 'big'))
        units[t] = B.with_tail(row, m ^ keys[t // 3])
    return units


class SourceMapTest(unittest.TestCase):
    def test_identity_before_the_edit_and_without_an_edit(self):
        for op in ('del', 'ins'):
            for t in range(100, 200):
                self.assertEqual(B.source_of(t, 200, 70, op, 3), t)
        for t in range(100, 400):
            self.assertEqual(B.source_of(t, 200, 70, None, 0), t)

    def test_delete_skips_k_blocks_in_every_pass_and_gives_period_P0_minus_k(self):
        E, P0 = 1000, 97
        for k in B.KS:
            src = [B.source_of(t, E, P0, 'del', k) for t in range(E, E + 6 * P0)]
            self.assertTrue(all(b > a for a, b in zip(src, src[1:])))
            skipped = sorted(set(range(E, src[-1])) - set(src))
            want = sorted(E + n * P0 + i for n in range(8) for i in range(k) if E + n * P0 + i < src[-1])
            self.assertEqual(skipped, want)
            for j in range(4 * P0):
                self.assertEqual(src[j + P0 - k], src[j] + P0)

    def test_insert_adds_k_fill_slots_per_pass_and_gives_period_P0_plus_k(self):
        E, P0 = 1000, 97
        for k in B.KS:
            src = [B.source_of(t, E, P0, 'ins', k) for t in range(E, E + 6 * (P0 + k))]
            inserted = [j for j, s in enumerate(src) if s is None]
            self.assertEqual(inserted, [n * (P0 + k) + i for n in range(6) for i in range(k)])
            used = [s for s in src if s is not None]
            self.assertEqual(used, list(range(E, E + 6 * P0)))           # every source once, in order
            for j in range(4 * (P0 + k)):
                if src[j] is not None:
                    self.assertEqual(src[j + P0 + k], src[j] + P0)

    def test_bad_arguments(self):
        with self.assertRaises(ValueError):
            B.source_of(5000, 10, 70, 'swap', 1)
        with self.assertRaises(ValueError):
            B.source_of(5000, 10, 3, 'del', 3)


class BuildCellTest(unittest.TestCase):
    def setUp(self):
        self.P0, self.first = 131, 3 * 6000
        n = 3 * 260
        self.plain = periodic_stream(self.P0, n, self.first)
        rng = np.random.default_rng(4)
        groups = sorted({t // 3 for t in self.plain})
        self.keys = {g: rng.integers(0, 256, 16, dtype=np.uint8) for g in groups}
        self.units = units_from_plain(self.plain, self.keys)
        for t in list(self.units)[::29]:                      # some ticks not received
            del self.units[t]
        self.labels = {g: k for g, k in self.keys.items() if rng.random() < 0.85}

    def test_null_is_the_labelled_capture_unchanged(self):
        edited, null, eplain, n = B.build_cell(self.units, self.labels, 0, 0, None, 0)
        self.assertEqual(set(edited), {t for t in self.units if t // 3 in self.labels})
        for t in edited:
            np.testing.assert_array_equal(edited[t], self.units[t])
            np.testing.assert_array_equal(null[t], self.units[t])
        self.assertEqual(B.period_from_plaintext(eplain)[0], self.P0)

    def test_edited_cells_are_reencrypted_with_their_own_key_and_carry_the_planted_period(self):
        E = B.edit_point(sorted(self.units), 0.5)
        plain = B.plaintexts(self.units, self.labels)
        for op in B.OPS:
            for k in B.KS:
                with self.subTest(op=op, k=k):
                    edited, null, eplain, n = B.build_cell(self.units, self.labels, E, self.P0, op, k)
                    self.assertEqual(set(edited), set(null))
                    self.assertEqual(sorted(edited), B.cell_ticks(self.units, set(self.labels), set(plain), E,
                                                                  self.P0, op, k))
                    for t, row in edited.items():
                        g = t // 3
                        self.assertIn(g, self.labels)
                        self.assertTrue(B.du_crc_ok(row) and B.du_crc_ok(null[t]))
                        self.assertEqual(row[1] >> 4, t % 3)
                        np.testing.assert_array_equal(row[:698], self.units[t][:698])
                        s = B.source_of(t, E, self.P0, op, k)
                        want = B.FILL if s is None else plain[s]
                        np.testing.assert_array_equal(row[B.TAIL] ^ self.labels[g], want)
                        np.testing.assert_array_equal(null[t], self.units[t])
                    for t in self.units:                          # absent ticks are absent for a reason
                        if t in edited:
                            continue
                        s = B.source_of(t, E, self.P0, op, k)
                        self.assertTrue(t // 3 not in self.labels or (s is not None and s not in plain))
                    p_new = self.P0 - k if op == 'del' else self.P0 + k
                    for t in edited:
                        if t >= E and t + p_new in edited:
                            np.testing.assert_array_equal(eplain[t], eplain[t + p_new])
                    check = B.construction_check(eplain, E, self.P0, op, k)
                    self.assertEqual((check['status'], check['post_period']), ('ok', p_new))

    def test_written_units_load_in_the_frozen_tool(self):
        E = B.edit_point(sorted(self.units), 0.25)
        edited, null, _, _ = B.build_cell(self.units, self.labels, E, self.P0, 'ins', 5)
        with tempfile.TemporaryDirectory() as td:
            info = B.write_units(Path(td)/'edited.npz', edited)
            tails, units, conflicts = R.load_data_units([Path(td)/'edited.npz'])
            self.assertEqual((len(tails), conflicts, info['ticks']), (len(edited), [], len(edited)))
            for t in edited:
                np.testing.assert_array_equal(units[t], edited[t])
            bad = dict(edited)
            t0 = next(iter(bad))
            bad[t0] = bad[t0].copy()
            bad[t0][700] ^= 1
            with self.assertRaises(ValueError):
                B.write_units(Path(td)/'bad.npz', bad)

    def test_construction_check_flags_a_wrong_P0(self):
        E = B.edit_point(sorted(self.units), 0.25)
        for wrong in (self.P0 + 7, self.P0 - 7, 2 * self.P0):
            with self.subTest(P0=wrong):
                edited, _, eplain, _ = B.build_cell(self.units, self.labels, E, wrong, 'del', 3)
                self.assertEqual(B.construction_check(eplain, E, wrong, 'del', 3)['status'], 'failed')

    def test_construction_check_on_a_short_post_edit_region(self):
        """Design review finding 2: about one pass after E and within-pass repeats >= 60 blocks apart."""
        P0 = 200
        rng = np.random.default_rng(21)
        content = rng.integers(0, 256, (P0, 16), dtype=np.uint8)
        content[100:115] = content[25:40]                  # within-pass repeats at distance 75
        plain = {3 * 7000 + i: content[i % P0].copy() for i in range(int(2.6 * P0))}
        keys = {g: rng.integers(0, 256, 16, dtype=np.uint8) for g in {t // 3 for t in plain}}
        units = units_from_plain(plain, keys)
        E = B.edit_point(sorted(units), 0.75)              # about 0.65 pass after E
        for op in B.OPS:
            for k in B.KS:
                with self.subTest(op=op, k=k):
                    _, _, eplain, _ = B.build_cell(units, keys, E, P0, op, k)
                    self.assertEqual(B.period_from_plaintext(eplain, lo=E)[0], 75)     # the old check's artefact
                    check = B.construction_check(eplain, E, P0, op, k)
                    self.assertEqual((check['status'], check['post_period']), ('ok', B.planted_period(P0, op, k)))

    def test_sides(self):
        self.assertEqual([B.side_of(c, 300) for c in (98, 99, 100, 101)], ['pre', 'pre', 'post', 'post'])
        self.assertEqual([B.side_of(c, 298) for c in (98, 99, 100)], ['pre', 'straddle', 'post'])
        self.assertEqual([B.side_of(c, 299) for c in (98, 99, 100)], ['pre', 'straddle', 'post'])
        self.assertEqual(B.side_of(99, 297), 'post')


class PredictTest(unittest.TestCase):
    """The registered mechanical prediction on idealised captures (every tick present)."""

    @staticmethod
    def pred(passes, f, op, k, P0=500):
        lo = 3 * 9000
        ticks = list(range(lo, lo + int(passes * P0)))
        E = B.edit_point(ticks, f)
        return B.predict_cell(B.cell_ticks(ticks, {t // 3 for t in ticks}, set(ticks), E, P0, op, k), E, P0, op, k)

    def test_two_passes_each_side_small_k_is_the_session_m_signature(self):
        for op in B.OPS:
            for k in (1, 2, 3):
                p = self.pred(4.2, 0.5, op, k)
                self.assertEqual((p['predicted_class'], p['predicted_signature_m'], p['decisive']),
                                 ('FAILED', True, True), (op, k))

    def test_k5_confirms_the_planted_period_and_keeps_only_the_last_pre_pass(self):
        p = self.pred(5.8, 0.5, 'ins', 5)
        self.assertEqual((p['predicted_class'], p['predicted_period'], p['decisive']), ('ONE_SIDED', 505, True))
        self.assertAlmostEqual(p['mechanical_pre_ratio_if_planted'], 1 / 2.9, delta=0.02)
        self.assertEqual(self.pred(4.2, 0.5, 'del', 5)['predicted_class'], 'UNCERTAIN')    # 1/2.1 is in the band
        p = self.pred(4.2, 0.75, 'del', 5)
        self.assertEqual((p['predicted_class'], p['predicted_period']), ('ONE_SIDED', 500))

    def test_short_sides(self):
        # a short pre side is absorbed (also when both sides are short): HANDLED, not decisive
        for op, k in (('ins', 5), ('del', 1), ('ins', 2)):
            p = self.pred(4.2, 0.25, op, k)
            self.assertEqual((p['predicted_class'], p['decisive']), ('HANDLED', False), (op, k))
        self.assertEqual(self.pred(2.1, 0.5, 'del', 2)['predicted_class'], 'HANDLED')
        # a short post side is FAILED with the signature (k <= 3) or ONE_SIDED (k = 5), not decisive either
        for op in B.OPS:
            for k in (1, 2, 3):
                p = self.pred(4.2, 0.75, op, k)
                self.assertEqual((p['predicted_class'], p['predicted_signature_m'], p['decisive']),
                                 ('FAILED', True, False), (op, k))
            p = self.pred(4.2, 0.75, op, 5)
            self.assertEqual((p['predicted_class'], p['decisive']), ('ONE_SIDED', False), op)

    def test_decisive_needs_two_passes_on_each_side(self):
        self.assertFalse(self.pred(3.9, 0.5, 'del', 1)['decisive'])
        self.assertTrue(self.pred(4.2, 0.5, 'del', 1)['decisive'])
        self.assertFalse(self.pred(5.8, 0.25, 'del', 1)['decisive'])

    def test_beyond_design(self):
        self.assertTrue(B.beyond_design(dict(ratio_pre=0.8, ratio_post=0.75)))
        self.assertFalse(B.beyond_design(dict(ratio_pre=0.74, ratio_post=1.0)))


def write_keys_npz(path, counters, ks, kinds):
    counters = np.array(counters, np.uint32)
    ks = np.array(ks, np.uint8).reshape(-1, 16)
    np.savez_compressed(path, format='kcbs-carousel-keys/1', counters=counters, ks=ks,
                        provenance=np.array(kinds, dtype='<U7'), round=np.zeros(len(counters), np.int16),
                        period=np.int32(0), content_sha256=B.keys_content_sha256(counters, ks))


class ScoreTest(unittest.TestCase):
    def test_wrong_keys_sides_and_outside(self):
        rng = np.random.default_rng(8)
        truth = {c: rng.integers(0, 256, 16, dtype=np.uint8) for c in range(5000, 5010)}
        counters = [5000, 5001, 5004, 5007, 5020]
        ks = [truth[5000], truth[5001] ^ np.eye(16, dtype=np.uint8)[3], truth[5004], truth[5007],
              np.zeros(16, np.uint8)]
        with tempfile.TemporaryDirectory() as td:
            write_keys_npz(Path(td)/'k.npz', counters, ks, ['fill', 'phrase', 'xorlink', 'fill', 'phrase'])
            sc = B.score_keys(Path(td)/'k.npz', truth, E=3 * 5004 + 1, suspect={5001})
            self.assertEqual((sc['keys'], sc['in_truth'], sc['agree'], sc['wrong'], sc['outside_truth']),
                             (5, 4, 3, 1, 1))
            self.assertEqual(sc['wrong_list'], [dict(counter=5001, provenance='phrase', bytes_differing=1,
                                                     suspect=True)])
            self.assertEqual(sc['by_side'], dict(pre=dict(keys=2, agree=1, wrong=1),
                                                 straddle=dict(keys=1, agree=1, wrong=0),
                                                 post=dict(keys=1, agree=1, wrong=0)))
            ref = {5020: dict(key=np.zeros(16, np.uint8), supported=np.ones(16, bool), dropped=True, full=True)}
            self.assertEqual(B.compare_outside(Path(td)/'k.npz', truth, ref),
                             {'dropped_agree_on_supported_bytes': 1})
            np.savez_compressed(Path(td)/'bad.npz', counters=np.array(counters, np.uint32),
                                ks=np.array(ks, np.uint8), provenance=np.array(['x'] * 5),
                                content_sha256='0' * 64)
            with self.assertRaises(ValueError):
                B.score_keys(Path(td)/'bad.npz', truth)

    def test_classify_cell(self):
        def sc(pre, post, wrong=0):
            return dict(wrong=wrong, by_side=dict(pre=dict(agree=pre), post=dict(agree=post)))
        self.assertEqual(B.classify_cell(sc(50, 50), sc(60, 60))[0], 'HANDLED')
        self.assertEqual(B.classify_cell(sc(30, 29), sc(60, 60))[0], 'ONE_SIDED')
        self.assertEqual(B.classify_cell(sc(0, 0), sc(60, 60))[0], 'FAILED')
        self.assertEqual(B.classify_cell(sc(50, 50, 1), sc(60, 60))[0], 'WRONG')
        self.assertEqual(B.classify_cell(sc(50, 50), sc(60, 60, 1))[0], 'WRONG')
        self.assertEqual(B.classify_cell(sc(5, 50), sc(9, 60))[0], 'NOT_EVALUABLE')
        self.assertEqual(B.classify_cell(sc(50, 50), sc(60, 60), construction='failed')[0], 'NOT_EVALUABLE')

    def test_tool_summary_signature(self):
        rep = dict(status='no_confirmed_period', period=dict(period=601, confirmed=False,
                                                             gate_a_recurring_records={'601': 541},
                                                             gate_a_controls={'-3': 381, '+1': 2}))
        self.assertTrue(B.tool_summary(rep)['signature_m'])
        rep['period']['gate_a_controls'] = {'-3': 200}
        self.assertFalse(B.tool_summary(rep)['signature_m'])


class StreakRuleTest(unittest.TestCase):
    """run_b0.next_streak on fabricated records (protocol section 3.4)."""

    @staticmethod
    def p(rid, arm, cell=None):
        return dict(run_id=rid, arm=arm, short='A', **({'cell': cell} if cell else {}))

    @staticmethod
    def failed(path, content):
        return dict(run=dict(failed_reproducibly=True), input=dict(path=path, content_sha256=content))

    def ids(self, streak):
        return [x['run_id'] for x in streak]

    def test_a_not_built_record_neither_counts_nor_ends_a_streak(self):
        nb = dict(status='not_built', reason='P0 too short')
        st = run_b0.next_streak([], self.p('N-A', 'null'), self.failed('w/N-A.npz', 'n'), [])
        st = run_b0.next_streak(st, self.p('E-A-del-k5-f25', 'edit', 'C-A-del-k5-f25'), dict(self.p(
            'E-A-del-k5-f25', 'edit', 'C-A-del-k5-f25'), **nb), [])
        self.assertEqual(self.ids(st), ['N-A'])                       # not counted, and the streak goes on
        st = run_b0.next_streak(st, self.p('S-pre-A-f50', 'split_pre'), self.failed('w/S-pre-A-f50.npz', 's'), [])
        st = run_b0.next_streak(st, self.p('M-A-del-k5-f25', 'mnull', 'C-A-del-k5-f25'), dict(nb), [])
        self.assertEqual(self.ids(st), ['N-A', 'S-pre-A-f50'])
        st = run_b0.next_streak(st, self.p('E-A-ins-k1-f25', 'edit', 'C-A-ins-k1-f25'),
                                self.failed('w/E-A-ins-k1-f25.npz', 'e'), [])
        self.assertEqual(len(st), B.MAX_FAILED_STREAK)                 # three distinct inputs: the driver halts
        done = dict(run=dict(failed_reproducibly=False), input=dict(path='w/M.npz', content_sha256='m'), score={})
        self.assertEqual(run_b0.next_streak(st, self.p('M-A-ins-k1-f25', 'mnull', 'C-A-ins-k1-f25'), done, []), [])

    def test_an_input_shared_by_group_path_or_content_counts_once(self):
        st = run_b0.next_streak([], self.p('E-A-del-k3-f50', 'edit', 'C-A-del-k3-f50'),
                                self.failed('w/E-A-del-k3-f50.npz', 'e'), [])
        cases = [  # (planned run, its record): each shares an input with the counted run, so it is not counted
            (self.p('M-A-del-k3-f50', 'mnull', 'C-A-del-k3-f50'), self.failed('w/M-A-del-k3-f50.npz', 'm')),  # cell
            (self.p('N-A', 'null'), self.failed('w/N-A.npz', 'e')),                    # same content, other group
            (self.p('S-pre-A-f50', 'split_pre'), self.failed('w/E-A-del-k3-f50.npz', 's')),  # same path
        ]
        for p, rec in cases:
            self.assertEqual(self.ids(run_b0.next_streak(st, p, rec, [])), ['E-A-del-k3-f50'], p['run_id'])
        r = [self.p(f'{a}-A', a, None) for a in ('R1', 'R1b', 'R2')]                  # R1, R1b, R2: one arm input
        st = []
        for i, p in enumerate(r):
            st = run_b0.next_streak(st, p, self.failed(f'w/salvage/A/data_units-{i}.npz', f'du{i}'), [])
        self.assertEqual(self.ids(st), ['R1-A'])

    def test_a_halted_input_never_counts_again(self):
        halted = [run_b0.input_identity(self.p('S-pre-A-f50', 'split_pre'),
                                        self.failed('w/S-pre-A-f50.npz', 's'))]
        rerun = run_b0.next_streak([], self.p('S-pre-A-f50', 'split_pre'), self.failed('w/S-pre-A-f50.npz', 's'),
                                   halted)
        self.assertEqual(rerun, [])
        same_content = run_b0.next_streak([], self.p('N-A', 'null'), self.failed('w/N-A.npz', 's'), halted)
        self.assertEqual(same_content, [])
        new = run_b0.next_streak([], self.p('N-A', 'null'), self.failed('w/N-A.npz', 'n'), halted)
        self.assertEqual(self.ids(new), ['N-A'])


class LabelsTest(unittest.TestCase):
    def test_registered_checks_in_order(self):
        rng = np.random.default_rng(9)
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            counters = np.arange(5000, 5020, dtype=np.uint32)
            ks = rng.integers(0, 256, (20, 16), dtype=np.uint8)
            sup = np.ones((20, 16), bool)
            sup[3, 5] = False
            np.savez_compressed(td/'keys.npz', counters=counters, ks=ks, crc_supported=sup)
            sha, content = B.sha256_file(td/'keys.npz'), B.npz_content_sha256(td/'keys.npz')
            groups = set(range(5000, 5018))                   # rows 5018, 5019 are not in the capture
            L, ref, info = B.load_labels(td/'keys.npz', sha, content, dropped=[5007, 5003, 5019], groups=groups)
            self.assertEqual((len(L), info['candidates'], info['dropped_applied'], info['rows_not_in_capture_groups']),
                             (16, 17, 1, 2))
            self.assertEqual(sorted(ref), [5003, 5007])
            self.assertTrue(ref[5007]['dropped'] and not ref[5003]['full'])
            self.assertEqual(info['dropped_not_candidates'], [5003, 5019])
            self.assertFalse({5018, 5019} & (set(L) | set(ref)))
            self.assertEqual(B.labels_sha256(L), B.labels_sha256(dict(sorted(L.items(), reverse=True))))
            with self.assertRaisesRegex(SystemExit, 'refusing to open'):
                B.load_labels(td/'keys.npz', '0' * 64, content, dropped=[], groups=groups)
            with self.assertRaisesRegex(SystemExit, 'content'):
                B.load_labels(td/'keys.npz', sha, '0' * 64, dropped=[], groups=groups)
            # counters in the sealed window: refused before the key bytes are read (here there are none)
            np.savez_compressed(td/'sealed.npz', counters=np.array([5000, 43_757_000], np.uint32))
            with self.assertRaisesRegex(SystemExit, 'sealed TEST window') as cm:
                B.load_labels(td/'sealed.npz', B.sha256_file(td/'sealed.npz'), '0' * 64, dropped=[], groups=[5000])
            self.assertIsInstance(cm.exception, B.SealedWindowHalt)
            self.assertEqual(cm.exception.rows, 1)
            # a non-npz file with the wrong hash is refused before np.load ever sees it
            (td/'garbage.npz').write_bytes(b'not a zip')
            with self.assertRaisesRegex(SystemExit, 'refusing to open'):
                B.load_labels(td/'garbage.npz', '0' * 64, '0' * 64, dropped=[], groups=[])


@contextlib.contextmanager
def e1_state(pids, receipt):
    """The E1 guard's two lookups replaced: e1_processes returns pids and e1_receipt_exists returns receipt (no test
    stats or opens E1's real completion receipt)."""
    with mock.patch.object(run_b0, 'e1_processes', return_value=pids), \
            mock.patch.object(run_b0, 'e1_receipt_exists', return_value=receipt):
        yield


class FrozenCodeAndRefusalTest(unittest.TestCase):
    def test_frozen_tool_and_dependencies_equal_their_commits(self):
        ok, rows = B.check_frozen_code()
        self.assertTrue(ok, rows)
        self.assertEqual({r['path'] for r in rows}, set(B.FROZEN_CODE))

    def test_registered_run_is_refused_before_any_data_is_read(self):
        with e1_state([], False), contextlib.redirect_stdout(io.StringIO()):          # E1 not finished
            with self.assertRaisesRegex(SystemExit, 'refusing the registered run: E1.s completion receipt'):
                run_b0.main(['--registered'])
        if B.committed_unmodified(run_b0.PROTOCOL) and B.committed_unmodified(run_b0.MANIFEST):
            self.skipTest('protocol and manifest are committed; refusal path not reachable')
        with e1_state([], True), contextlib.redirect_stdout(io.StringIO()):           # E1 finished
            with self.assertRaisesRegex(SystemExit, 'refusing the registered run: examples/dec01/b0-carousel/'):
                run_b0.main(['--registered'])

    def test_e1_guard(self):
        with e1_state([4242], True):
            with self.assertRaisesRegex(SystemExit, 'e1_adapter.py process is running'):
                run_b0.check_e1(False)
            rec = run_b0.check_e1(True)
            self.assertEqual((rec['allow_beside_e1'], rec['ran_beside_e1'], rec['e1_pids']), (True, True, [4242]))
            if not (B.committed_unmodified(run_b0.PROTOCOL) and B.committed_unmodified(run_b0.MANIFEST)):
                with self.assertRaisesRegex(SystemExit, 'refusing the registered run: examples'):
                    run_b0.main(['--registered', '--allow-beside-e1'])      # the flag passes the E1 check only
        with e1_state([], True):                    # E1 finished: no process, and its receipt exists
            rec = run_b0.check_e1(False)
            self.assertEqual((rec['allow_beside_e1'], rec['ran_beside_e1'], rec['e1_receipt_exists']),
                             (False, False, True))
            self.assertEqual(rec['e1_receipt'], 'examples/dec01/a3t-v2-e1/results/dev_summary.json')
        with e1_state(None, True):                  # /proc not readable, or it does not list this process
            with self.assertRaisesRegex(SystemExit, 'cannot check for a running E1'):
                run_b0.check_e1(False)
        with e1_state([], False):                   # no E1 process, but no receipt: E1 has not finished
            with self.assertRaisesRegex(SystemExit, 'completion receipt .* does not exist'):
                run_b0.check_e1(False)
        with e1_state([], None):                    # the receipt cannot be checked
            with self.assertRaisesRegex(SystemExit, 'cannot check for E1.s completion receipt'):
                run_b0.check_e1(False)
        with e1_state([4242], False):               # both reasons are given
            with self.assertRaisesRegex(SystemExit, 'process is running .*; E1.s completion receipt'):
                run_b0.check_e1(False)
        for pids, receipt in ((None, None), ([], False), ([7], False)):     # --allow-beside-e1 bypasses both
            with e1_state(pids, receipt):
                rec = run_b0.check_e1(True)
                self.assertEqual((rec['allow_beside_e1'], rec['e1_pids'], rec['e1_receipt_exists']),
                                 (True, pids, receipt))
                rc = dict(halts=[], starts=[dict(at='t0', e1=rec)])
                dep = S.departures(rc)
                self.assertEqual([(d['departure'], d['e1_receipt_exists']) for d in dep],
                                 [('--allow-beside-e1 given', receipt)])
        pids = run_b0.e1_processes()                     # the real lookup: a list of ints, never this process
        self.assertTrue(all(isinstance(p, int) for p in pids))
        self.assertNotIn(os.getpid(), pids)
        with self.assertRaisesRegex(SystemExit, 'needs --registered'):
            with contextlib.redirect_stdout(io.StringIO()):
                run_b0.main(['--plan', '--resume'])

    def test_e1_lookup_counts_python_e1_only_and_never_an_ancestor(self):
        self.assertTrue(run_b0.is_e1_argv(['python3', 'examples/dec01/a3t-v2-e1/scripts/e1_adapter.py', '--arm',
                                           'dev', '--workers', '3']))
        self.assertTrue(run_b0.is_e1_argv(['/usr/bin/python3.13', 'e1_adapter.py']))
        for argv in (['bash', '-c', 'pgrep -f e1_adapter || python3 run_b0.py --registered'],
                     ['python3-config', 'e1_adapter.py'], ['python3', 'e1_adapter.py.bak'],
                     ['/bin/sh', '-c', 'while pgrep -f e1_adapter.py; do sleep 60; done; python3 run_b0.py'],
                     ['python3', 'examples/dec01/b0-carousel/scripts/run_b0.py', '--registered'],
                     ['pgrep', '-f', 'e1_adapter.py'], ['grep', 'e1_adapter.py', 'protocol.md'], []):
            self.assertFalse(run_b0.is_e1_argv(argv), argv)
        self.assertTrue({os.getpid(), os.getppid()} <= run_b0.ancestors())
        probe = ('import json, os, sys; sys.dont_write_bytecode = True; sys.path.insert(0, %r); import run_b0; '
                 'print(json.dumps([run_b0.e1_processes(), os.getppid()]))' % str(STUDY/'scripts'))
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td)/'e1_adapter.py'              # a stand-in: python, argv names e1_adapter.py
            fake.write_text('import subprocess, sys, time\n'
                            'if sys.argv[1:] == ["parent"]:\n'
                            '    subprocess.run([sys.executable, "-c", %r], check=True)\n'
                            'else:\n'
                            '    time.sleep(60)\n' % probe, encoding='utf-8')
            sibling = subprocess.Popen([sys.executable, str(fake)], env=env)
            try:
                for _ in range(100):                     # until the stand-in has exec'd
                    if sibling.pid in (run_b0.e1_processes() or []):
                        break
                    time.sleep(0.05)
                self.assertIn(sibling.pid, run_b0.e1_processes())
                # the probe's parent is a python process running e1_adapter.py: an ancestor, so never counted
                r = subprocess.run([sys.executable, str(fake), 'parent'], env=env, capture_output=True, text=True,
                                   timeout=60)
                pids, parent = json.loads(r.stdout)
                self.assertNotIn(parent, pids)
                self.assertIn(sibling.pid, pids)
            finally:
                sibling.kill()
                sibling.wait()

    def test_e1_lookup_and_receipt_on_synthetic_paths(self):
        """The process lookup on synthetic process tables (protocol section 3.1 step 0): it refuses (None) when the
        table cannot be listed or does not list this process, as a /proc of another PID namespace would not; it
        counts python e1_adapter.py processes only and never this process.  The receipt check on synthetic paths:
        existence of a regular file only."""
        def table(root, rows):
            for pid, argv in rows.items():
                (root/str(pid)).mkdir(parents=True)
                (root/str(pid)/'cmdline').write_bytes(b''.join(a.encode() + b'\0' for a in argv))
            return root
        e1 = ['python3', 'examples/dec01/a3t-v2-e1/scripts/e1_adapter.py', '--arm', 'dev', '--workers', '3']
        free = [n for n in range(4_000_000, 4_000_100) if n not in run_b0.ancestors()][:3]
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            self.assertIsNone(run_b0.e1_processes(td/'no-such-proc'))
            other_ns = table(td/'ns', {free[0]: e1, free[1]: ['bash']})      # this process is not listed
            self.assertIsNone(run_b0.e1_processes(other_ns))
            ours = table(td/'ours', {os.getpid(): e1, free[0]: e1, free[1]: ['/bin/sh', '-c', ' '.join(e1)],
                                     free[2]: ['/usr/bin/python3.13', 'e1_summarize.py']})
            (ours/'self').mkdir()                                             # non-numeric entries are ignored
            self.assertEqual(run_b0.e1_processes(ours), [free[0]])            # never this process
            ours_clean = table(td/'clean', {os.getpid(): ['python3', 'run_b0.py', '--registered']})
            self.assertEqual(run_b0.e1_processes(ours_clean), [])
            receipt = td/'a3t-v2-e1'/'results'/'dev_summary.json'
            self.assertIs(run_b0.e1_receipt_exists(receipt), False)             # absent: E1 has not finished
            receipt.parent.mkdir(parents=True)
            self.assertIs(run_b0.e1_receipt_exists(receipt), False)
            receipt.mkdir()
            self.assertIs(run_b0.e1_receipt_exists(receipt), False)             # a directory is not the receipt
            receipt.rmdir()
            receipt.write_text('{}', encoding='utf-8')
            self.assertIs(run_b0.e1_receipt_exists(receipt), True)
            self.assertIs(run_b0.e1_receipt_exists(receipt/'below-a-file'), False)
            with mock.patch.object(run_b0.os, 'stat', side_effect=PermissionError('denied')):
                self.assertIsNone(run_b0.e1_receipt_exists(receipt))           # cannot be checked: refuses
        self.assertEqual(Path(B.ROOT)/run_b0.E1_RECEIPT,
                         ROOT/'examples'/'dec01'/'a3t-v2-e1'/'results'/'dev_summary.json')   # path only, never stat'd

    def test_plan_mode(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(run_b0.main(['--plan']), 0)
        d = json.loads(out.getvalue())
        self.assertTrue(d['frozen_code_ok'] and d['split_sha256_ok'])
        self.assertEqual(d['planned_runs'], 2 * (4 + len(B.FRACTIONS) * len(B.OPS) * len(B.KS) * 2
                                                 + 1 + len(B.OPS) * len(B.KS) * 2))
        self.assertEqual(d['planned_runs'], 138)
        self.assertEqual(d['runs_by_arm'], dict(R1=2, R1b=2, R2=2, edit=48, mnull=48, null=2, split_edit=16,
                                                split_mnull=16, split_pre=2))
        self.assertEqual(d['first_runs'][:7], ['R1-3205', 'R1b-3205', 'R2-3205', 'R1-6140', 'R1b-6140', 'R2-6140',
                                               'N-3205'])
        self.assertEqual(d['salvage_flags'], ['--transport-only', '--save-packets'])
        self.assertEqual(d['corpus']['3205']['I1'], [B.CORPUS_6140])
        self.assertEqual(d['corpus']['6140']['I1'], [B.CORPUS_3205])

    def test_registered_constants_are_consistent(self):
        own = {'3205': B.CORPUS_3205, '6140': B.CORPUS_6140}
        fake = Path('/nonexistent-b0-root')           # path-pattern check only: nothing under it exists or is read
        for c in B.CAPTURES:
            self.assertIn(c['short'], c['id'])
            self.assertEqual(c['corpus_i1'], tuple(p for p in (B.CORPUS_3205, B.CORPUS_6140) if p != own[c['short']]))
            self.assertEqual(set(c['corpus_i2']), {B.CORPUS_3205, B.CORPUS_6140})
            for p in list(c['corpus_i1']) + list(c['corpus_i2']) + [d[0] for d in c['dumps']] + [c['keys'][0]]:
                self.assertIsNone(R.excluded_reason(fake/p), p)
        for f in B.FRACTIONS:
            self.assertIsNone(R.excluded_reason(f'/x/E-3205-del-k5-{B.frac_tag(f)}.npz'))
        cfg = run_b0.registered_config()
        for r in run_b0.plan(cfg):                    # every registered tool input/output name passes the guard
            for p in (Path(cfg['work'])/'edits'/f"{r['run_id']}.npz", Path(cfg['results'])/'runs'/r['run_id'],
                      Path(cfg['work'])/'resume-1'/'edits'/f"{r['run_id']}.npz",
                      Path(cfg['results'])/'resume'/'1'/'runs'/r['run_id']):
                self.assertIsNone(R.excluded_reason(p), p)
        for c in cfg['captures']:
            self.assertIsNone(R.excluded_reason(Path(cfg['work'])/'salvage'/c['short']/'data_units.npz'))
        self.assertEqual(B.SEALED_WINDOWS[0][:2], R.SEALED_COUNTER_WINDOWS[0][:2])
        self.assertTrue(set(B.FORBIDDEN_FLAGS).isdisjoint(B.TOOL_FLAGS))
        self.assertIn(f"'--holdout-salt', default='{B.HOLDOUT_SALT}'", (ROOT/B.TOOL).read_text(encoding='utf-8'))
        # the predictor restates the tool's period rule
        self.assertEqual((B.TOOL_MIN_CONFIRM, B.TOOL_CONTROL_SPAN), (R.MIN_CONFIRM_RECORDS, max(R.CONTROL_OFFSETS)))
        self.assertEqual(sorted(R.CONTROL_OFFSETS), [-3, -2, -1, 1, 2, 3])
        # corpus pins: HEAD's tree entry (metadata only; the files are not read) equals the pinned blob id
        for rel_path, blob in B.CORPUS_BLOB.items():
            self.assertEqual(B.git('rev-parse', f'HEAD:{rel_path}').stdout.strip(), blob, rel_path)
            self.assertEqual(Path(rel_path).name, f'items_{B.CORPUS_TAG[rel_path]}.json')
        self.assertEqual({c['short']: c['groups'] - c['candidates'] >= 0 for c in B.CAPTURES},
                         {'3205': True, '6140': True})


class ArgumentPlumbingTest(unittest.TestCase):
    """Every flag the driver passes exists in the frozen scripts' --help, and every forbidden flag is real."""

    @staticmethod
    def help_text(script):
        r = subprocess.run([sys.executable, str(ROOT/script), '--help'], capture_output=True, text=True,
                           cwd=str(ROOT), env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'), timeout=120)
        assert r.returncode == 0, r.stderr
        return r.stdout

    def test_tool_flags(self):
        h = self.help_text(B.TOOL)
        for flag in ('--data-units', '--phrase-corpus', '--out') + B.TOOL_FLAGS[:1] + B.FORBIDDEN_FLAGS:
            self.assertIn(flag, h)

    def test_salvage_flags(self):
        h = self.help_text(B.SALVAGE)
        for flag in ('--out',) + B.SALVAGE_FLAGS:
            self.assertIn(flag, h)

    def test_holdout_half_matches_the_tool(self):
        rng = np.random.default_rng(3)
        labels = {c: rng.integers(0, 256, 16, dtype=np.uint8) for c in range(5000, 6200)}
        received = set(range(5000, 6200, 1)) - set(range(5000, 6200, 7))
        seeds = {c: k for c, k in labels.items() if c in received}
        kept, held = R.holdout_split(seeds, B.HOLDOUT_FRACTION, B.HOLDOUT_SALT)
        self.assertEqual(B.holdout_half(labels, received), set(held))
        self.assertTrue(400 < len(held) < 640)

    def test_planted_control(self):
        summary = dict(period=700, controls={'-3': 40, '+3': 2})
        self.assertEqual(B.planted_control(summary, 697),
                         dict(chose_planted=False, offset_to_planted=-3, control_at_planted=40))
        self.assertEqual(B.planted_control(dict(period=697, controls={}), 697)['chose_planted'], True)
        self.assertIsNone(B.planted_control(dict(period=None), 697)['chose_planted'])


def dump_bytes(rows):
    out = bytearray()
    for du in rows:
        raw = bytearray()
        for q in range(4):
            pkt = bytes([PACKET_HEADERS[q]]) + bytes(du[q * 179:(q + 1) * 179])
            raw += pkt + B.crc16(pkt).to_bytes(2, 'big')
        out += struct.pack('<I', len(raw)) + raw
    return bytes(out)


def synthetic_capture(td, name, first, seed, n_dumps, rng):
    """Synthetic dumps, key archive, items corpus (in td/corpusrepo) and split entry for one capture (all in td)."""
    car = T.Carousel(seed=seed, items=6, passes=4.3, first=first)
    groups = sorted(car.keys)
    lost = {g for g in groups if rng.random() < 0.05}
    rows = []
    for t in sorted(car.tails):
        if t // 3 in lost:
            continue
        row = rng.integers(0, 256, 716, dtype=np.uint8)
        row[1] = (t % 3) << 4 | (row[1] & 15)
        row[664:668] = list((t // 3).to_bytes(4, 'big'))
        rows.append(B.with_tail(row, car.tails[t]))
    cut = (len(rows) // 3 // 2) * 3
    parts = [rows[:cut], rows[cut:]] if n_dumps == 2 else [rows]
    dumps = []
    for i, part in enumerate(parts):
        p = td/'sf'/f'sf_{name}_{i}.bin'
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(dump_bytes(part))
        dumps.append((str(p), p.stat().st_size, B.sha256_file(p)))
    received = set(groups) - lost
    keyed = [g for g in groups if rng.random() < 0.85]          # some keyed groups were not received
    sup = np.ones((len(keyed), 16), bool)
    sup[rng.random(len(keyed)) < 0.06, 2] = False
    kp = td/'keys'/f'keys_{name}.npz'
    kp.parent.mkdir(exist_ok=True)
    np.savez_compressed(kp, counters=np.array(keyed, np.uint32), ks=np.stack([car.keys[g] for g in keyed]),
                        crc_supported=sup)
    full = [g for g, s in zip(keyed, sup) if s.all() and g in received]
    dropped = full[5:8]
    rel_corpus = f'corpus/items_syn-{name}.json'
    corpus = td/'corpusrepo'/rel_corpus
    corpus.parent.mkdir(parents=True, exist_ok=True)
    corpus.write_text(json.dumps(dict(tag=f'syn-{name}', items=[[dict(text=t, ok=True) for t in it['texts']]
                                                                for it in car.items]), ensure_ascii=False),
                      encoding='utf-8')
    entry = dict(id=f'syn-{name}', inputs=[dict(path=p, bytes=n, sha256=h) for p, n, h in dumps],
                 keys=dict(path=str(kp), sha256=B.sha256_file(kp), content_sha256=B.npz_content_sha256(kp)),
                 groups=len(received), labelled=len(full) - len(dropped),
                 label_check=dict(candidates=len(full), dropped_counters=dropped))
    return car, dumps, rel_corpus, entry, full, dropped


def commit_corpus(repo):
    """git init + commit of the synthetic corpus in a throwaway repository; returns {rel path: blob id}."""
    def g(*a):
        r = subprocess.run(['git', '-C', str(repo)] + list(a), capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return r.stdout.strip()
    g('init', '-q')
    g('add', 'corpus')
    g('-c', 'user.name=b0-test', '-c', 'user.email=b0-test@example.invalid', 'commit', '-q', '-m', 'synthetic')
    return {line.split('\t')[1]: line.split()[2] for line in g('ls-tree', '-r', 'HEAD', 'corpus').splitlines()}


def read_records(path):
    return [json.loads(x) for x in Path(path).read_text(encoding='utf-8').splitlines() if x.strip()]


class EndToEndSyntheticTest(unittest.TestCase):
    """The whole driver on synthetic dumps: salvage, labels, predictions, arms R, E and S, records, the summarizer,
    and interrupted runs that are resumed."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        td = Path(cls.tmp.name)
        rng = np.random.default_rng(12)
        caps, entries = [], []
        built = {}
        for name, first, nd in (('A', 5000, 2), ('B', 8000, 1)):
            car, dumps, rel_corpus, entry, full, dropped = synthetic_capture(td, name, first, 31, nd, rng)
            built[name] = (car, rel_corpus, entry, full, dropped)
            entries.append(entry)
        blobs = commit_corpus(td/'corpusrepo')
        for name, other in (('A', 'B'), ('B', 'A')):
            car, rel_corpus, entry, full, dropped = built[name]
            caps.append(dict(id=entry['id'], short=name, dumps=[(i['path'], i['bytes'], i['sha256'])
                                                                for i in entry['inputs']],
                             keys=(entry['keys']['path'], entry['keys']['sha256'], entry['keys']['content_sha256']),
                             groups=entry['groups'], candidates=entry['label_check']['candidates'],
                             labelled=entry['labelled'],
                             corpus_i1=[built[other][1]], corpus_i2=[built['A'][1], built['B'][1]]))
        split = td/'split.json'
        split.write_text(json.dumps(dict(splits=dict(dev=dict(captures=entries)))), encoding='utf-8')
        suspect_label = built['A'][3][10]
        receipt = td/'wrong_key_check.json'
        receipt.write_text(json.dumps(dict(groups={str(suspect_label): dict(capture='syn-A')})), encoding='utf-8')
        cls.suspect = suspect_label
        cls.cfg = dict(registered=False, root=ROOT, corpus_root=td/'corpusrepo', split=str(split),
                       split_sha256=B.sha256_file(split), captures=caps, corpus_blob=blobs,
                       corpus_tag={built[n][1]: f'syn-{n}' for n in ('A', 'B')},
                       suspect_receipt=(str(receipt), B.sha256_file(receipt)),
                       expected_overlap={'A': -1, 'B': -1}, expected_holdout={'A': -1, 'B': -1},
                       ks=[3], ops=['del', 'ins'], fractions=[0.5], split_fraction=0.5,
                       results=td/'results', work=td/'work')
        cls.built, cls.entries = built, entries
        e1 = dict(checked='synthetic', method='mock', e1_pids=[4242], allow_beside_e1=True, ran_beside_e1=True)
        with contextlib.redirect_stdout(io.StringIO()):
            cls.receipt = run_b0.execute(cls.cfg, {}, e1=e1)
        cls.plan, cls.records, cls.run_receipt = S.load(td/'results')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_planned_run_has_one_record_and_ran(self):
        ids = [r['run_id'] for r in self.records]
        self.assertEqual(ids, [p['run_id'] for p in self.plan['runs']])          # records follow plan order
        self.assertEqual(len(ids), 2 * (4 + 1 * 2 * 1 * 2 + 1 + 2 * 1 * 2))
        for r in self.records:
            self.assertEqual(r['run']['returncode'], 0, r['run_id'])
            self.assertEqual(r['run']['attempts'][0]['failure'], None)
            self.assertFalse(r['run']['failed_reproducibly'])
            self.assertEqual(r['score']['wrong'], 0, r['run_id'])
            self.assertEqual(r['tool']['seeds'], 0)                      # the tool reports the seed count
            self.assertFalse(r['tool']['holdout_block'])                 # --holdout is a no-op without seeds
            argv = r['run']['argv']
            self.assertIn('--holdout', argv)
            self.assertTrue(set(B.FORBIDDEN_FLAGS).isdisjoint(argv))
            self.assertEqual(len(r['input']['content_sha256']), 64)

    def test_inputs_labels_salvage_and_predictions(self):
        for name in ('A', 'B'):
            car, corpus, entry, full, dropped = self.built[name]
            info = self.receipt['labels'][name]
            self.assertEqual((info['candidates'], info['labels']), (len(full), len(full) - len(dropped)))
            self.assertGreater(info['rows_not_in_capture_groups'], 0)
            self.assertEqual(len(info['labels_sha256']), 64)
            self.assertGreaterEqual(info['held_out_half_candidates'], 0)
            self.assertEqual(self.receipt['salvage'][name]['benchmark_groups'], entry['groups'])
            self.assertIn('--save-packets', self.receipt['salvage'][name]['argv'])
            self.assertEqual(self.receipt['salvage'][name]['du_conflicts'], 0)
            self.assertEqual(len(self.receipt['salvage'][name]['packets']['content_sha256']), 64)
            self.assertEqual(self.receipt['edit_setup'][name]['P0'], car.period)
        self.assertEqual(self.receipt['edit_setup']['A']['suspects_excluded'], [self.suspect])
        static = [r for r in self.receipt['inputs']['static'] if 'tag' in r]
        self.assertTrue(static and all(r['tag_matches_name'] for r in static))
        # every cell's prediction is in the receipt before any tool run, and each edit record carries it
        recs = {r['run_id']: r for r in self.records}
        for name in ('A', 'B'):
            preds = self.run_receipt['edit_setup'][name]['predictions']
            self.assertEqual(len(preds), 2)
            for cid, pr in preds.items():
                self.assertIn(pr['predicted_class'], ('HANDLED', 'ONE_SIDED', 'FAILED', 'UNCERTAIN'))
                self.assertEqual(recs[cid.replace('C-', 'E-', 1)]['prediction'], pr)
        self.assertTrue(self.run_receipt['predictions_recorded'])
        self.assertEqual(len(self.run_receipt['starts']), 1)
        self.assertTrue(self.run_receipt['starts'][0]['e1']['allow_beside_e1'])

    def test_reproduction_arm_uses_the_other_capture_corpus_and_is_deterministic(self):
        recs = {r['run_id']: r for r in self.records}
        self.assertEqual(recs['R1-A']['corpus'], self.cfg['captures'][0]['corpus_i1'])
        self.assertEqual(recs['R1-A']['score']['content_sha256'], recs['R1b-A']['score']['content_sha256'])
        self.assertGreater(recs['R1-A']['score']['agree'], 0)
        self.assertGreaterEqual(recs['R1-A']['score_candidates']['in_truth'], recs['R1-A']['score']['in_truth'])

    def test_summarizer_verdicts_on_the_synthetic_run(self):
        recs = {r['run_id']: r for r in self.records}
        expected = {s: recs[f'R1-{s}']['score']['in_truth'] for s in ('A', 'B')}
        s = S.summarize(self.plan, self.records, expected_overlap=expected, ks=[3], receipt=self.run_receipt)
        self.assertEqual((s['overall'], s['reproduction']), ('PASS', 'REPRODUCED_I1'))
        self.assertTrue(all(s['determinism'].values()))
        self.assertEqual(s['edit_cells'], 4)
        self.assertIn(s['edit'], ('EDIT_HANDLED', 'EDIT_NOT_HANDLED', 'EDIT_NOT_EVALUABLE'))
        self.assertEqual(len(s['departures_needing_owner_ok']), 1)              # --allow-beside-e1 is listed
        s2 = S.summarize(self.plan, self.records, expected_overlap={'A': expected['A'] + 1, 'B': expected['B']},
                         ks=[3])
        self.assertEqual(s2['overall'], 'FAIL_REPRO')

    def test_no_overwrite_and_no_repository_paths(self):
        with self.assertRaisesRegex(SystemExit, 'exists'):
            run_b0.execute(self.cfg, {})
        bad = dict(self.cfg, results=STUDY/'results'/'should-not-exist')
        with self.assertRaisesRegex(SystemExit, 'repository paths'):
            run_b0.execute(bad, {})
        self.assertFalse((STUDY/'results'/'should-not-exist').exists())
        with self.assertRaisesRegex(SystemExit, 'preflight'):
            run_b0.execute(dict(self.cfg, registered=True), {})

    def test_corpus_blob_mismatch_is_refused_before_salvage(self):
        td = Path(self.tmp.name)
        blobs = {p: '0' * 40 for p in self.cfg['corpus_blob']}
        cfg = dict(self.cfg, corpus_blob=blobs, results=td/'r-blob', work=td/'w-blob')
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'pinned committed'):
            run_b0.execute(cfg, {})
        self.assertFalse((td/'w-blob'/'salvage').exists())
        self.assertFalse((td/'r-blob'/'runs').exists())

    def test_label_count_mismatch_stops_before_any_tool_run(self):
        td = Path(self.tmp.name)
        split = json.loads(Path(self.cfg['split']).read_text(encoding='utf-8'))
        e = split['splits']['dev']['captures'][0]
        e['label_check']['candidates'] += 1
        e['labelled'] += 1
        sp = td/'split-mismatch.json'
        sp.write_text(json.dumps(split), encoding='utf-8')
        caps = [dict(c) for c in self.cfg['captures']]
        caps[0]['candidates'] += 1
        caps[0]['labelled'] += 1
        cfg = dict(self.cfg, split=str(sp), split_sha256=B.sha256_file(sp), captures=caps,
                   results=td/'r-lab', work=td/'w-lab')
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'differ from the registered'):
            run_b0.execute(cfg, {})
        self.assertTrue((td/'w-lab'/'salvage'/'A'/'packets.npz').exists())
        self.assertFalse((td/'r-lab'/'runs').exists())
        self.assertFalse((td/'r-lab'/'b0_records.jsonl').exists())
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'stopped before'):
            run_b0.execute(cfg, {}, resume=True)

    def test_sealed_window_halt_is_recorded_and_final(self):
        td = Path(self.tmp.name)
        kp = Path(self.cfg['captures'][0]['keys'][0])
        with np.load(kp) as z:
            counters, ks, sup = z['counters'], z['ks'], z['crc_supported']
        bad = td/'keys'/'keys_A_window.npz'
        np.savez_compressed(bad, counters=np.append(counters, np.uint32(43_750_000)),       # a made-up row
                            ks=np.vstack([ks, ks[:1]]), crc_supported=np.vstack([sup, sup[:1]]))
        split = json.loads(Path(self.cfg['split']).read_text(encoding='utf-8'))
        e = split['splits']['dev']['captures'][0]
        e['keys'] = dict(path=str(bad), sha256=B.sha256_file(bad), content_sha256=B.npz_content_sha256(bad))
        sp = td/'split-window.json'
        sp.write_text(json.dumps(split), encoding='utf-8')
        caps = [dict(c) for c in self.cfg['captures']]
        caps[0]['keys'] = (e['keys']['path'], e['keys']['sha256'], e['keys']['content_sha256'])
        cfg = dict(self.cfg, split=str(sp), split_sha256=B.sha256_file(sp), captures=caps,
                   results=td/'r-win', work=td/'w-win')
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'HALT_SEALED_WINDOW'):
            run_b0.execute(cfg, {})
        rec = json.loads((td/'r-win'/'b0_run.json').read_text(encoding='utf-8'))
        self.assertEqual([(h['kind'], h['rows_in_window']) for h in rec['halts']], [('sealed_window', 1)])
        self.assertFalse((td/'r-win'/'runs').exists())
        self.assertNotIn('A', rec['labels'])
        s = S.summarize(*S.load(td/'r-win')[:2], receipt=rec)
        self.assertEqual((s['overall'], s['edit']), ('HALT_SEALED_WINDOW', 'EDIT_NONE'))
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'final'):
            run_b0.execute(cfg, {}, resume=True)

    def test_failed_run_is_retried_once_and_recorded(self):
        td = Path(self.tmp.name)
        meta, report, out = run_b0.run_tool_retry(self.cfg, R, 'X-missing-input', td/'no-such-units.npz',
                                                  self.cfg['captures'][0]['corpus_i1'], 0, out_root=td/'fx',
                                                  log_root=td/'fx-logs')
        self.assertIsNone(report)
        self.assertEqual((meta['failed_reproducibly'], meta['failure_kind'], len(meta['attempts'])), (True, 'exit', 2))
        self.assertTrue((td/'fx-logs'/'X-missing-input.stderr.txt').exists())
        self.assertTrue((td/'fx-logs'/'X-missing-input.attempt2.stderr.txt').exists())
        self.assertFalse((td/'fx'/'X-missing-input').exists())

    def replay(self, fail=()):
        """A stand-in for run_b0.run_tool: replays the finished synthetic run's tool output for each run id, and fails
        (exit 1, no output) for the run ids in fail.  Inputs, retry, records, the failure streak, halts and resume
        all run for real through run_b0.execute."""
        src, fail = Path(self.cfg['results'])/'runs', set(fail)

        def fake(cfg, R_, run_id, data_units, corpus, hashseed, out_root=None, log_root=None, attempt=1):
            out = Path(out_root or Path(cfg['results'])/'runs')/run_id
            assert not out.exists(), out
            report = None
            if run_id not in fail:
                shutil.copytree(src/run_id, out)
                report = json.loads((out/'report.json').read_text(encoding='utf-8'))
            return (dict(argv=['replay', run_id], hashseed=hashseed, returncode=0 if report else 1, seconds=0.0,
                         out=str(out), attempt=attempt, stderr_tail='' if report else 'replayed failure'),
                    report, out)
        return mock.patch.object(run_b0, 'run_tool', fake)

    def expected_overlap(self):
        return {r['run_id'][3:]: r['score']['in_truth'] for r in self.records if r['arm'] == 'R1'}

    def test_failures_on_one_input_never_halt(self):
        """Adjacent runs on one input that fail reproducibly (R1, R1b and R2 of one capture; E, M, SE and SM of one
        cell) are recorded and the run reaches its registered outcome (protocol sections 3.4 and 5.2)."""
        td = Path(self.tmp.name)
        fail = ['R1-A', 'R1b-A', 'R2-A', 'R1-B', 'E-A-del-k3-f50', 'M-A-del-k3-f50', 'SE-A-del-k3-f50',
                'SM-A-del-k3-f50']
        cfg = dict(self.cfg, results=td/'r-same', work=td/'w-same')
        with self.replay(fail), contextlib.redirect_stdout(io.StringIO()):
            receipt = run_b0.execute(cfg, {})
        self.assertTrue(receipt['finished'])
        self.assertEqual(receipt['halts'], [])
        got = read_records(td/'r-same'/'b0_records.jsonl')
        self.assertEqual([r['run_id'] for r in got], [p['run_id'] for p in self.plan['runs']])
        failed = [r for r in got if r['run']['failed_reproducibly']]
        self.assertEqual([r['run_id'] for r in failed], fail)
        for r in failed:
            self.assertEqual((r['run']['failure_kind'], len(r['run']['attempts'])), ('exit', 2), r['run_id'])
        s = S.summarize(*S.load(td/'r-same')[:2], ks=[3], receipt=receipt, expected_overlap=self.expected_overlap())
        self.assertEqual(s['overall'], 'FAIL_REPRO')
        self.assertTrue(s['fail_repro_reasons'][0].startswith('R1/R1b failed twice'))
        row = {r['cell']: r for r in s['edit_table']}['C-A-del-k3-f50']
        self.assertEqual((row['class'], row['reason']), ('NOT_EVALUABLE', 'tool run failed twice (exit, exit)'))
        self.assertEqual({r['cell']: r for r in s['split_table']}['C-A-del-k3-f50']['class'], 'NOT_EVALUABLE')
        self.assertNotIn('failed twice', str({r['cell']: r for r in s['edit_table']}['C-A-ins-k3-f50'].get('reason')))

    def test_failures_on_distinct_inputs_halt_and_a_resume_cannot_halt_on_them_again(self):
        """Three runs in a row on distinct inputs that fail reproducibly halt the run.  A resume reruns them; when they
        fail again they stay failed reproducibly and do not count, so only new inputs can halt again, and the run
        completes (protocol sections 3.4 and 3.5)."""
        td = Path(self.tmp.name)
        first = ['N-A', 'S-pre-A-f50', 'E-A-del-k3-f50']
        second = ['N-B', 'S-pre-B-f50', 'E-B-del-k3-f50']
        ids = [p['run_id'] for p in self.plan['runs']]
        cfg = dict(self.cfg, results=td/'r-streak', work=td/'w-streak')
        runjson = td/'r-streak'/'b0_run.json'
        with self.replay(first + second):
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'distinct inputs'):
                run_b0.execute(cfg, {})
            rr = json.loads(runjson.read_text(encoding='utf-8'))
            self.assertEqual([h['failed_streak'] for h in rr['halts']], [first])
            self.assertEqual([x['group'] for x in rr['halts'][0]['streak_inputs']],
                             ['N-A', 'S-pre-A-f50', 'C-A-del-k3-f50'])
            self.assertEqual([r['run_id'] for r in read_records(td/'r-streak'/'b0_records.jsonl')],
                             ids[:ids.index(first[-1]) + 1])
            # the failures persist (no environmental cause): the halted inputs fail again and do not count
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'distinct inputs'):
                run_b0.execute(cfg, {}, resume=True)
            rr = json.loads(runjson.read_text(encoding='utf-8'))
            self.assertEqual([h['failed_streak'] for h in rr['halts']], [first, second])
            res = rr['starts'][1]['resume']
            self.assertEqual([d['run_id'] for d in res['dropped']], first[::-1])
            self.assertTrue(res['determinism']['identical'])
            with contextlib.redirect_stdout(io.StringIO()):
                receipt = run_b0.execute(cfg, {}, resume=True)
        self.assertTrue(receipt['finished'])
        self.assertEqual((len(receipt['halts']), len(receipt['starts'])), (2, 3))
        got = read_records(td/'r-streak'/'b0_records.jsonl')
        self.assertEqual([r['run_id'] for r in got], ids)
        self.assertEqual([r['run_id'] for r in got if r['run']['failed_reproducibly']],
                         [i for i in ids if i in first + second])
        s = S.summarize(*S.load(td/'r-streak')[:2], ks=[3], receipt=receipt,
                        expected_overlap=self.expected_overlap())
        self.assertEqual((s['overall'], s['reproduction']), ('PASS', 'REPRODUCED_I1'))
        self.assertNotEqual(s['edit'], 'EDIT_INCOMPLETE')
        cls = {r['cell']: r['class'] for r in s['edit_table']}
        self.assertEqual((cls['C-A-del-k3-f50'], cls['C-B-del-k3-f50']), ('NOT_EVALUABLE', 'NOT_EVALUABLE'))
        self.assertEqual(set(s['split_classes']), {'NOT_EVALUABLE'})          # S-pre failed on both captures
        self.assertIsNone(s['null_runs']['A'])

    def test_low_disk_halts_before_a_run_and_resumes(self):
        td = Path(self.tmp.name)
        ids = [p['run_id'] for p in self.plan['runs']]
        cfg = dict(self.cfg, results=td/'r-disk', work=td/'w-disk')
        calls = []

        def disk(path):                                  # low only before the sixth planned run
            calls.append(path)
            return SimpleNamespace(total=10 ** 12, used=0, free=1 if len(calls) == 6 else 10 ** 12)
        with self.replay():
            with mock.patch.object(run_b0.shutil, 'disk_usage', disk), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(SystemExit, f'environment halt before {ids[5]}'):
                    run_b0.execute(cfg, {})
            rr = json.loads((td/'r-disk'/'b0_run.json').read_text(encoding='utf-8'))
            self.assertEqual([(h['kind'], h['reason'], h['next']) for h in rr['halts']],
                             [('environment', 'free disk 1 bytes', ids[5])])
            self.assertEqual(len(read_records(td/'r-disk'/'b0_records.jsonl')), 5)
            with contextlib.redirect_stdout(io.StringIO()):
                receipt = run_b0.execute(cfg, {}, resume=True)
        self.assert_complete_and_equal(cfg)
        res = receipt['starts'][-1]['resume']
        self.assertEqual((res['kept'], res['determinism']['run_id'], res['determinism']['identical']),
                         (5, ids[4], True))
        self.assertTrue(receipt['finished'])

    def resume_copy(self, tag, keep_lines, keep_work=True, partial_line=False, fail_last=False):
        """Copy the finished synthetic run, cut its records back as an interruption would, resume it."""
        td = Path(self.tmp.name)
        res, work = td/f'r-{tag}', td/f'w-{tag}'
        shutil.copytree(self.cfg['results'], res)
        if keep_work:
            shutil.copytree(self.cfg['work'], work)
        lines = (res/'b0_records.jsonl').read_text(encoding='utf-8').splitlines()
        kept = lines[:keep_lines]
        if fail_last:
            r = json.loads(kept[-1])
            r['run'].update(returncode=1, failed_reproducibly=True, failure_kind='exit')
            r.pop('score', None)
            kept[-1] = json.dumps(r)
        text = '\n'.join(kept) + '\n' + (lines[keep_lines][:40] if partial_line else '')
        (res/'b0_records.jsonl').write_text(text, encoding='utf-8')
        rr = json.loads((res/'b0_run.json').read_text(encoding='utf-8'))
        rr.pop('finished', None)
        (res/'b0_run.json').write_text(json.dumps(rr), encoding='utf-8')
        cfg = dict(self.cfg, results=res, work=work)
        with contextlib.redirect_stdout(io.StringIO()):
            receipt = run_b0.execute(cfg, {}, resume=True)
        return cfg, receipt

    def assert_complete_and_equal(self, cfg):
        got = read_records(Path(cfg['results'])/'b0_records.jsonl')
        self.assertEqual([r['run_id'] for r in got], [p['run_id'] for p in self.plan['runs']])
        want = {r['run_id']: r['score']['content_sha256'] for r in self.records}
        self.assertEqual({r['run_id']: r['score']['content_sha256'] for r in got}, want)
        self.assertEqual({r['run_id']: r['input']['content_sha256'] for r in got},
                         {r['run_id']: r['input']['content_sha256'] for r in self.records})

    def test_resume_after_a_partial_write(self):
        cfg, receipt = self.resume_copy('partial', keep_lines=9, partial_line=True)
        self.assert_complete_and_equal(cfg)
        st = receipt['starts'][-1]
        self.assertEqual((len(receipt['starts']), st['mode'], st['resume']['kept']), (2, 'resume', 9))
        self.assertTrue(st['resume']['determinism']['identical'])
        self.assertEqual(st['resume']['determinism']['run_id'], self.records[8]['run_id'])
        self.assertIn('unparsable (partial write)', [d['reason'] for d in st['resume']['dropped']])
        self.assertIn(self.records[9]['run_id'], st['resume']['removed_partial_run_folders'])
        self.assertTrue((Path(cfg['results'])/'resume'/'1'/'b0_records.before.jsonl').exists())
        self.assertTrue(receipt['finished'])
        s = S.summarize(*S.load(Path(cfg['results']))[:2], ks=[3], receipt=receipt,
                        expected_overlap={r['run_id'][3:]: r['score']['in_truth'] for r in self.records
                                          if r['arm'] == 'R1'})
        self.assertEqual((s['overall'], s['starts']), ('PASS', 2))

    def test_resume_without_work_and_after_a_trailing_failure(self):
        cfg, receipt = self.resume_copy('nowork', keep_lines=15, keep_work=False, fail_last=True)
        self.assert_complete_and_equal(cfg)
        res = receipt['starts'][-1]['resume']
        self.assertEqual(res['kept'], 14)
        self.assertIn('trailing failed run: rerun after the interruption', [d['reason'] for d in res['dropped']])
        self.assertTrue(res['determinism']['identical'])
        self.assertTrue(all(receipt['salvage'][s].get('resalvaged') for s in ('A', 'B')))

    def test_resume_refusals(self):
        td = Path(self.tmp.name)
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'no earlier start'):
            run_b0.execute(dict(self.cfg, results=td/'r-none', work=td/'w-none'), {}, resume=True)
        res = td/'r-plan'
        shutil.copytree(self.cfg['results'], res)
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'plan differs'):
            run_b0.execute(dict(self.cfg, results=res, work=td/'w-plan', ks=[2]), {}, resume=True)

    def test_a_resume_rebuilds_a_non_empty_streak_across_not_built_records(self):
        """A not-built record inside a streak neither counts nor ends it, and a resume rebuilds the streak from the kept
        records.  Two runs on distinct inputs fail, the four runs of one cell are not built, and the run is
        interrupted (here by a disk halt).  The resume keeps the failures (they are not trailing), so the rebuilt
        streak holds two runs, and one more failure on a distinct input halts (protocol sections 3.4 and 3.5)."""
        td = Path(self.tmp.name)
        ids = [p['run_id'] for p in self.plan['runs']]
        cfg = dict(self.cfg, results=td/'r-rebuild', work=td/'w-rebuild')
        fail = ['N-A', 'S-pre-A-f50', 'E-A-ins-k3-f50']
        orig = run_b0.Runner.prepare

        def prepare(runner, p, edits):                  # the cell C-A-del-k3-f50 is not built
            if p.get('cell') == 'C-A-del-k3-f50':
                return dict(not_built=dict(p, status='not_built', P0=None, E=None, reason='test: not built'))
            return orig(runner, p, edits)
        stop = ids.index('E-A-ins-k3-f50')
        self.assertEqual(ids[stop - 6:stop], ['N-A', 'S-pre-A-f50', 'E-A-del-k3-f50', 'M-A-del-k3-f50',
                                              'SE-A-del-k3-f50', 'SM-A-del-k3-f50'])
        calls = []

        def disk(path):                                  # low only before E-A-ins-k3-f50 at the first start
            calls.append(path)
            return SimpleNamespace(total=10 ** 12, used=0, free=1 if len(calls) == stop + 1 else 10 ** 12)
        with self.replay(fail), mock.patch.object(run_b0.Runner, 'prepare', prepare):
            with mock.patch.object(run_b0.shutil, 'disk_usage', disk), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(SystemExit, 'environment halt before E-A-ins-k3-f50'):
                    run_b0.execute(cfg, {})
            got = read_records(td/'r-rebuild'/'b0_records.jsonl')
            self.assertEqual([r['run_id'] for r in got], ids[:stop])
            self.assertEqual([r.get('status') for r in got[-4:]], ['not_built'] * 4)
            self.assertEqual([r['run_id'] for r in got if (r.get('run') or {}).get('failed_reproducibly')],
                             fail[:2])
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, 'distinct inputs'):
                run_b0.execute(cfg, {}, resume=True)
        rr = json.loads((td/'r-rebuild'/'b0_run.json').read_text(encoding='utf-8'))
        res = rr['starts'][1]['resume']
        self.assertEqual((res['kept'], res['dropped']), (stop, []))            # the two failures were kept
        self.assertEqual(res['determinism']['run_id'], 'R2-B')
        self.assertTrue(res['determinism']['identical'])
        self.assertEqual([(h['kind'], h.get('failed_streak')) for h in rr['halts']],
                         [('environment', None), ('environment', fail)])   # the rebuilt streak held N-A, S-pre-A
        self.assertEqual([r['run_id'] for r in read_records(td/'r-rebuild'/'b0_records.jsonl')], ids[:stop + 1])

    def test_split_arm_records(self):
        recs = {r['run_id']: r for r in self.records}
        pre = recs['S-pre-A-f50']
        self.assertEqual(pre['run']['returncode'], 0)
        self.assertLess(max(pre['input']['ticks'], 0), recs['N-A']['input']['ticks'])
        for op in ('del', 'ins'):
            se, sm = recs[f'SE-A-{op}-k3-f50'], recs[f'SM-A-{op}-k3-f50']
            self.assertEqual(se['planted_period'], recs[f'E-A-{op}-k3-f50']['planted_period'])
            self.assertEqual(se['input']['ticks'], sm['input']['ticks'])
            self.assertEqual(se['input']['ticks'] + pre['input']['ticks'], recs[f'E-A-{op}-k3-f50']['input']['ticks'])
            self.assertIn('planted_control', se)


class SummarizerLogicTest(unittest.TestCase):
    """Every overall, edit, signature and split branch on fabricated records (no tool runs)."""

    def make(self, overlap=(623, 365), wrong=0, edit=(50, 50, 60, 60), edit_wrong=0, det=True, fail=None,
             twice=None, not_built=False, split=False, split_wrong=0, i2_overlap=None, null_wrong=0,
             decisive=True, half=(553, 294), cand_agree=None, suspect=False):
        cfg = dict(captures=[dict(id='c3205', short='3205'), dict(id='c6140', short='6140')],
                   fractions=[0.5], ops=['del'], ks=[1, 2, 3, 5])
        if split:
            cfg['split_fraction'] = 0.5
        plan = run_b0.plan(cfg)
        recs = []
        for p in plan:
            r = dict(p, run=dict(returncode=0, attempts=[dict(attempt=1, failure=None)], failed_reproducibly=False))
            tool = dict(period=700, confirmed=True, recurring_at_period=100, controls={}, xorlink_blocked=False,
                        holdout_block=False, corpus_files=[], seeds=None, signature_m=False, best_control=0,
                        best_control_offset=None)
            if p['arm'] in ('R1', 'R1b', 'R2', 'null'):
                ov = i2_overlap if (p['arm'] == 'R2' and i2_overlap) else overlap
                i = 0 if p['short'] == '3205' else 1
                n = ov[i]
                sha = 'a' if (det or p['arm'] != 'R1b') else 'b'
                w = null_wrong if p['arm'] == 'null' else wrong
                ca = cand_agree[i] if cand_agree else n
                r.update(tool=tool, score=dict(in_truth=n, agree=n - w, wrong=w, keys=n, outside_truth=0,
                                               by_provenance={}, content_sha256=sha + p['short'],
                                               wrong_list=[dict(suspect=suspect)] * w,
                                               subset=dict(groups=half[i], recovered=n // 3, agree=n // 3, wrong=0)),
                         score_candidates=dict(in_truth=ca, agree=ca, wrong=0, subset=dict(groups=half[i] + 2)),
                         expected_holdout_groups=half[i])
            elif p['arm'] in ('edit', 'mnull'):
                pre, post = (edit[0], edit[1]) if p['arm'] == 'edit' else (edit[2], edit[3])
                w = edit_wrong if p['arm'] == 'edit' else 0
                r.update(tool=dict(tool, signature_m=(p['arm'] == 'edit' and edit[0] == 0)),
                         score=dict(in_truth=pre + post, agree=pre + post, wrong=w, keys=pre + post,
                                    outside_truth=0, content_sha256='x', wrong_list=[{}] * w,
                                    by_side=dict(pre=dict(agree=pre), straddle=dict(agree=0),
                                                 post=dict(agree=post))),
                         P0=700, E=1000, planted_period=699, post_passes=2.0, pre_passes=2.0,
                         construction=dict(status='ok'), planted_control=dict(chose_planted=False,
                                                                              control_at_planted=40),
                         prediction=dict(predicted_class='FAILED', predicted_signature_m=True, decisive=decisive,
                                         pre_passes=2.1, post_passes=2.1, mechanical_pre_ratio_if_planted=0.45))
                if not_built:
                    r = dict(p, status='not_built', reason='no label-derived period')
            else:                                   # split arms
                w = split_wrong if p['arm'] == 'split_edit' else 0
                r.update(tool=tool, score=dict(in_truth=55, agree=55 - w, wrong=w, keys=55, outside_truth=0,
                                               content_sha256='y', wrong_list=[{}] * w))
            if fail == p['run_id']:
                r['run'] = dict(returncode=1)
                r.pop('score', None)
            if twice == p['run_id']:
                r['run'] = dict(returncode=1, failed_reproducibly=True, failure_kind='exit',
                                attempts=[dict(attempt=1, failure='exit'), dict(attempt=2, failure='exit')])
                r.pop('score', None)
            recs.append(r)
        return dict(runs=plan), recs

    def test_branches(self):
        cases = [
            (dict(), 'PASS', 'EDIT_HANDLED'),
            (dict(edit=(0, 0, 60, 60)), 'PASS', 'EDIT_NOT_HANDLED'),
            (dict(edit=(60, 0, 60, 60)), 'PASS', 'EDIT_NOT_HANDLED'),
            (dict(edit=(40, 40, 60, 60)), 'PASS', 'EDIT_NOT_HANDLED'),          # HANDLED at 0.5, not beyond design
            (dict(edit=(50, 50, 5, 60)), 'PASS', 'EDIT_NOT_EVALUABLE'),
            (dict(decisive=False), 'PASS', 'EDIT_NOT_EVALUABLE'),                 # no decisive cell
            (dict(not_built=True), 'PASS', 'EDIT_NOT_EVALUABLE'),
            (dict(overlap=(622, 365)), 'FAIL_REPRO', 'EDIT_HANDLED'),
            (dict(overlap=(365, 623)), 'FAIL_REPRO', 'EDIT_HANDLED'),            # no capture-order rescue
            (dict(overlap=(622, 365), i2_overlap=(623, 365)), 'FAIL_REPRO', 'EDIT_HANDLED'),   # I2 only
            (dict(det=False), 'FAIL_REPRO', 'EDIT_HANDLED'),
            (dict(wrong=1), 'STOP', 'EDIT_HANDLED'),
            (dict(wrong=1, suspect=True), 'STOP', 'EDIT_HANDLED'),               # suspect groups never rescue
            (dict(edit_wrong=1), 'STOP', 'EDIT_WRONG'),
            (dict(null_wrong=1), 'STOP', 'EDIT_WRONG'),
            (dict(fail='R2-6140'), 'INCOMPLETE', 'EDIT_HANDLED'),               # failed without the retry
            (dict(twice='R2-6140'), 'PASS', 'EDIT_HANDLED'),                    # I2 not assessed, reported
            (dict(twice='R1-3205'), 'FAIL_REPRO', 'EDIT_HANDLED'),              # tool error on DEV input
            (dict(twice='R1b-6140'), 'FAIL_REPRO', 'EDIT_HANDLED'),
            (dict(fail='E-3205-del-k3-f50'), 'INCOMPLETE', 'EDIT_INCOMPLETE'),
            (dict(twice='E-3205-del-k3-f50'), 'PASS', 'EDIT_HANDLED'),          # that cell is NOT_EVALUABLE
            (dict(twice='N-3205'), 'PASS', 'EDIT_HANDLED'),                     # the null run is descriptive
            (dict(split=True), 'PASS', 'EDIT_HANDLED'),
            (dict(split=True, split_wrong=1), 'STOP', 'EDIT_WRONG'),
            (dict(split=True, fail='SM-6140-del-k5-f50'), 'INCOMPLETE', 'EDIT_INCOMPLETE'),
            (dict(split=True, fail='S-pre-3205-f50'), 'INCOMPLETE', 'EDIT_INCOMPLETE'),
            (dict(split=True, twice='SM-6140-del-k5-f50'), 'PASS', 'EDIT_HANDLED'),
        ]
        for kwargs, overall, edit in cases:
            with self.subTest(**{k: str(v) for k, v in kwargs.items()}):
                plan, recs = self.make(**kwargs)
                s = S.summarize(plan, recs)
                self.assertEqual((s['overall'], s['edit']), (overall, edit))
                self.assertEqual(s['edit_binding_for_v2_decision'], overall == 'PASS')
                self.assertIn(s['overall'], S.CONSEQUENCES)
                self.assertIn(s['edit'], S.EDIT_CONSEQUENCES)
        s = S.summarize(*self.make(overlap=(622, 365), i2_overlap=(623, 365)))
        self.assertEqual((s['reproduction'], s['fail_repro_reasons']), ('REPRODUCED_I2_ONLY', ['REPRODUCED_I2_ONLY']))
        s = S.summarize(*self.make(twice='E-3205-del-k3-f50'))
        row = next(r for r in s['edit_table'] if r['cell'] == 'C-3205-del-k3-f50')
        self.assertEqual((row['class'], row['reason']), ('NOT_EVALUABLE', 'tool run failed twice (exit)'))
        self.assertEqual(s['failed_twice_runs'], ['E-3205-del-k3-f50'])
        s = S.summarize(*self.make(wrong=1, suspect=True))
        self.assertEqual((s['wrong_key_count'], s['wrong_keys_on_suspect_groups']), (6, 6))
        plan, recs = self.make()
        self.assertEqual(S.summarize(plan, recs[:-1])['overall'], 'INCOMPLETE')   # a missing record
        plan, recs = self.make()
        self.assertEqual(S.summarize(plan, recs + recs[:1])['overall'], 'INCOMPLETE')   # a duplicated record

    def test_signature_status_and_predictions(self):
        s = S.summarize(*self.make(edit=(0, 0, 60, 60)))
        self.assertEqual((s['signature_m_status'], s['signature_m_decisive_k_le_3']),
                         ('REPRODUCED', dict(cells=6, with_signature=6)))
        self.assertEqual(len(s['edit_signature_m_cells']), 8)
        self.assertEqual(s['prediction_agreement'], dict(definite_and_evaluable=8, agreeing=8))
        s = S.summarize(*self.make(edit=(60, 0, 60, 60)))
        self.assertEqual(s['signature_m_status'], 'ABSENT')
        self.assertEqual(s['prediction_agreement'], dict(definite_and_evaluable=8, agreeing=0))
        self.assertEqual(S.summarize(*self.make(decisive=False))['signature_m_status'], 'NOT_TESTABLE')
        row = S.summarize(*self.make(edit=(30, 60, 60, 60)))['edit_table'][0]
        self.assertAlmostEqual(row['ratio_pre_minus_mechanical'], 0.5 - 0.45)

    def test_repro_diagnosis(self):
        d = S.summarize(*self.make(overlap=(622, 365)))['reproduction_diagnosis']
        self.assertEqual((d['3205']['label_set'], d['3205']['count']), ('L_confirmed', 'lower_zero_wrong'))
        d = S.summarize(*self.make(overlap=(630, 365), half=(552, 294)))['reproduction_diagnosis']
        self.assertEqual((d['3205']['label_set'], d['3205']['count']), ('label_set_difference', 'higher_zero_wrong'))
        d = S.summarize(*self.make(overlap=(630, 365), half=(551, 294)))['reproduction_diagnosis']
        self.assertEqual(d['3205']['label_set'], 'label_set_difference_candidates_half_matches')
        d = S.summarize(*self.make(overlap=(620, 365), cand_agree=(623, 365)))['reproduction_diagnosis']
        self.assertEqual(d['3205']['count'], 'candidate_set_count_matches')
        d = S.summarize(*self.make(twice='R1-3205'))['reproduction_diagnosis']
        self.assertEqual(d['3205'], dict(run='failed twice (exit)'))

    def test_halt_and_departures(self):
        plan, _ = self.make()
        rc = dict(halts=[dict(kind='sealed_window', rows_in_window=3)], starts=[dict(e1=dict(allow_beside_e1=False))])
        s = S.summarize(plan, [], receipt=rc)
        self.assertEqual((s['overall'], s['edit']), ('HALT_SEALED_WINDOW', 'EDIT_NONE'))
        rc = dict(halts=[], starts=[dict(at='t0', e1=dict(allow_beside_e1=False)),
                                    dict(at='t1', e1=dict(allow_beside_e1=True, e1_pids=[7], ran_beside_e1=True))])
        s = S.summarize(*self.make(), receipt=rc)
        self.assertEqual([(d['start'], d['departure']) for d in s['departures_needing_owner_ok']],
                         [(1, '--allow-beside-e1 given')])
        self.assertEqual(s['overall'], 'PASS')

    def test_split_classes(self):
        plan, recs = self.make(split=True)
        s = S.summarize(plan, recs)
        self.assertEqual(s['split_classes'], {'SPLIT_HANDLED': 8})
        plan, recs = self.make(split=True, edit=(50, 50, 200, 60))
        self.assertEqual(S.summarize(plan, recs)['split_classes'], {'SPLIT_ONE_SIDED': 8})
        s = S.summarize(*self.make(split=True, twice='SM-6140-del-k5-f50'))
        self.assertEqual(s['split_classes'], {'SPLIT_HANDLED': 7, 'NOT_EVALUABLE': 1})
        held = S.summarize(*self.make())['reproduction_detail']['I1']['per_capture']['3205']['held_out_half']
        self.assertEqual((held['groups'], held['expected_groups'], held['size_matches']), (553, 553, True))


if __name__ == '__main__':
    unittest.main()
