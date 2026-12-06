"""Unit tests of the December-4 soft-combining driver on synthetic data (no recordings, no decoder binary).

    work/venv311/bin/python examples/dec05/soft-combining/test_soft_dec04.py
"""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import soft_dec04 as sd  # noqa: E402  (puts scripts/ on the path)
from drm_msc_cells import Block  # noqa: E402
from salvage_msc_packets import PACKET_HEADERS, crc  # noqa: E402


def with_crc(body):
    return body + crc(body).to_bytes(2, "big")


def make_du(counter, phase, fill=0):
    body = bytearray((i * 7 + fill + phase) % 256 for i in range(714))
    body[1] = phase << 4
    body[664:668] = counter.to_bytes(4, "big")
    return with_crc(bytes(body))


def row_of(du):
    return b"".join(with_crc(bytes([h]) + du[q * 179:(q + 1) * 179]) for q, h in enumerate(PACKET_HEADERS))


def alter(row, ordinal, byte_index):
    start = 182 * ordinal
    packet = bytearray(row[start:start + 180])
    packet[byte_index] ^= 1
    return row[:start] + with_crc(bytes(packet)) + row[start + 182:]


def lose(row, *ordinals):
    changed = bytearray(row)
    for ordinal in ordinals:
        changed[182 * ordinal + 181] ^= 1
    return bytes(changed)


def block(index, row, snr=10000):
    header = [0] * 28
    header[0:6] = [index, 2, 5824, 1, 3, 1]
    header[12] = 2
    header[19] = 728
    header[26] = 2
    header[27] = snr
    return Block(tuple(header), np.array([[0, 1, 1], [1, 0, 1]], dtype=float), row)


class CounterClockTests(unittest.TestCase):
    def test_counter_clock_and_receipt_span(self):
        self.assertEqual(sd.counter_time(44_000_000), sd.T_REF)
        self.assertAlmostEqual(sd.counter_time(44_000_010) - sd.T_REF, 12.0)
        start, end = sd.receipt_span(dict(started_utc="2026-12-04T22:00:59.216500+00:00", sample_pairs=57_600_000,
                                          sample_rate_hz=48000))
        self.assertAlmostEqual(end - start, 1200.0)
        self.assertAlmostEqual(start, 1796421659.2165, places=3)

    def test_window_logic_is_closed_and_needs_both_recordings(self):
        t = sd.T_REF
        # exactly the 3 s window of counter 44,000,000: included; one millisecond short on either side: excluded
        self.assertEqual(sd.covered_counters([(t + 2.0, t + 5.0)]), [44_000_000])
        self.assertEqual(sd.covered_counters([(t + 2.001, t + 5.0)]), [])
        self.assertEqual(sd.covered_counters([(t + 2.0, t + 4.999)]), [])
        # a long span: every counter returned fits, its neighbours do not
        got = sd.covered_counters([(t - 100.0, t + 100.0)])
        self.assertTrue(all(t - 100.0 <= sd.counter_time(c) + 2.0 and sd.counter_time(c) + 5.0 <= t + 100.0 for c in got))
        self.assertEqual(got, list(range(got[0], got[-1] + 1)))
        for outside in (got[0] - 1, got[-1] + 1):
            self.assertFalse(t - 100.0 <= sd.counter_time(outside) + 2.0
                             and sd.counter_time(outside) + 5.0 <= t + 100.0)
        # the intersection of two recordings decides
        both = sd.covered_counters([(t - 100.0, t + 50.0), (t - 20.0, t + 100.0)])
        self.assertEqual(both, sd.covered_counters([(t - 20.0, t + 50.0)]))
        self.assertEqual(sd.covered_counters([(t, t + 10.0), (t + 20.0, t + 40.0)]), [])
        self.assertEqual(sd.covered_counters([(t, t + 2.5), (t, t + 2.5)]), [])

    def test_receipts_give_the_planned_four_pairs(self):
        if not sd.IQ_RECEIPTS.exists():
            self.skipTest("the restored Dec-4 receipts are not present")
        receipts = sd.load_receipts()
        spans, covered = sd.pair_geometry(receipts)
        self.assertEqual(set(covered), {"p1", "p2", "p3", "p4"})
        self.assertTrue(all(covered[p] for p in covered))
        counters = [c for p in covered for c in covered[p]]
        self.assertEqual(len(counters), len(set(counters)))   # every counter in one pair only


class A1Tests(unittest.TestCase):
    def test_constant_offset_only_when_both_spans_match(self):
        extra, stats = sd.a1_pairs([(0, 10), (4, 14)])
        self.assertEqual(extra, [(1, 11), (2, 12), (3, 13)])
        self.assertEqual(stats["filled"], 1)
        extra, stats = sd.a1_pairs([(0, 10), (4, 15)])      # the right receiver gained a row in between
        self.assertEqual(extra, [])
        self.assertEqual((stats["rejected"], stats["rejected_gap_rows"]), (1, 3))
        extra, stats = sd.a1_pairs([(0, 10), (1, 11), (2, 12)])
        self.assertEqual((extra, stats["adjacent"]), ([], 2))

    def test_no_extrapolation_beyond_the_anchors(self):
        anchors = [(5, 7), (8, 10), (9, 11), (15, 17)]
        extra, stats = sd.a1_pairs(anchors)
        self.assertEqual(extra, [(6, 8), (7, 9), (10, 12), (11, 13), (12, 14), (13, 15), (14, 16)])
        self.assertTrue(all(5 < i < 15 and 7 < j < 17 for i, j in extra))
        self.assertEqual(stats["extra_rows"], 7)
        self.assertEqual(sd.a1_pairs([])[0], [])
        self.assertEqual(sd.a1_pairs([(3, 4)])[0], [])

    def test_mixed_chain_fills_only_the_matching_interval(self):
        extra, stats = sd.a1_pairs([(0, 0), (3, 3), (7, 9), (10, 12)])
        self.assertEqual(extra, [(1, 1), (2, 2), (8, 10), (9, 11)])
        self.assertEqual((stats["filled"], stats["rejected"], stats["rejected_gap_rows"]), (2, 1, 3))

    def test_leave_one_out_hits_misses_and_unpredictable(self):
        self.assertEqual(sd.leave_one_out([(0, 10), (2, 12), (5, 15), (9, 19)]),
                         dict(interior=2, predictable=2, hits=2, misses=0, unpredictable=0, hit_rate=1.0))
        miss = sd.leave_one_out([(0, 10), (2, 13), (4, 14)])        # neighbours agree, the middle pair does not
        self.assertEqual((miss["predictable"], miss["hits"], miss["misses"]), (1, 0, 1))
        skip = sd.leave_one_out([(0, 10), (2, 12), (4, 15)])        # neighbours' spans differ: no prediction
        self.assertEqual((skip["predictable"], skip["unpredictable"], skip["hit_rate"]), (0, 1, None))
        self.assertEqual(sd.leave_one_out([(0, 1), (1, 2)])["interior"], 0)


class UnitCountingTests(unittest.TestCase):
    def setUp(self):
        self.units = {(10, 0): b"a", (10, 1): b"b", (10, 2): b"c", (11, 0): b"d", (12, 2): b"e", (99, 0): b"z"}

    def test_units_restricted_to_the_window_counters(self):
        self.assertEqual(set(sd.restrict(self.units, {10, 11})), {(10, 0), (10, 1), (10, 2), (11, 0)})
        self.assertEqual(sd.restrict(self.units, set()), {})
        self.assertEqual(sd.complete_groups(self.units), {10})
        self.assertEqual(sd.complete_groups(sd.restrict(self.units, {11, 12})), set())

    def test_union_keeps_the_first_bytes_and_lists_conflicts(self):
        union, conflicts = sd.union_units({(1, 0): b"x", (1, 1): b"y"}, {(1, 0): b"x", (1, 2): b"w"}, {(1, 1): b"OTHER"})
        self.assertEqual(union, {(1, 0): b"x", (1, 1): b"y", (1, 2): b"w"})
        self.assertEqual(conflicts, [(1, 1)])
        self.assertEqual(sd.complete_groups(union), {1})

    def test_gained_counts_new_coordinates_and_flags_conflicts(self):
        base = {(1, 0): b"x", (1, 1): b"y"}
        other = {(1, 0): b"x", (1, 1): b"DIFFERENT", (1, 2): b"w", (2, 0): b"v"}
        new, conflict = sd.gained(base, other)
        self.assertEqual(new, [(1, 2), (2, 0)])
        self.assertEqual(conflict, [(1, 1)])

    def test_block_sums_use_the_counter_clock(self):
        c0 = 44_000_000
        in_same_block = [(c0, 0), (c0 + 1, 0)]
        far = (c0 + 100, 1)                                   # 120 s later
        sums = sd.block_sums({*in_same_block, far}, [far])
        self.assertEqual(sorted(sums.values()), [[1, 1], [2, 0]])
        merged = sd.merge_block_sums(sums, sums)
        self.assertEqual(sorted(merged.values()), [[2, 2], [4, 0]])


class StatisticsTests(unittest.TestCase):
    def test_ratio(self):
        self.assertEqual(sd.ratio(1, 4), 0.25)
        self.assertIsNone(sd.ratio(3, 0))

    def test_bootstrap_is_a_ratio_of_block_sums_with_a_fixed_seed(self):
        sums = {0: [100, 10], 1: [1, 1], 2: [50, 0], 3: [20, 4]}
        got = sd.bootstrap_ratio(sums)
        self.assertAlmostEqual(got["point"], 15 / 171)        # ratio of sums, not mean of block ratios
        self.assertEqual(got, sd.bootstrap_ratio(sums))        # deterministic
        self.assertEqual((got["blocks"], got["resamples"], got["seed"]), (4, 2000, sd.SEED))
        many = {i: [100 + i, (i * 7) % 13] for i in range(30)}
        a, b = sd.bootstrap_ratio(many), sd.bootstrap_ratio(many, seed=1)
        self.assertEqual(a, sd.bootstrap_ratio(many))
        self.assertNotEqual((a["lo"], a["hi"]), (b["lo"], b["hi"]))
        self.assertLessEqual(got["lo"], got["hi"])
        self.assertGreaterEqual(got["lo"], 0.0)
        self.assertLessEqual(got["hi"], 1.0)

    def test_bootstrap_of_identical_blocks_collapses_and_handles_empty(self):
        got = sd.bootstrap_ratio({i: [10, 1] for i in range(8)})
        self.assertAlmostEqual(got["lo"], 0.1)
        self.assertAlmostEqual(got["hi"], 0.1)
        self.assertEqual(got["usable"], 2000)
        self.assertIsNone(sd.bootstrap_ratio({})["point"])
        self.assertIsNone(sd.bootstrap_ratio({0: [0, 0]})["point"])

    def test_bootstrap_resamples_whole_blocks(self):
        # a block with zero baseline and zero gain never changes the numerator or the denominator
        a = sd.bootstrap_ratio({0: [10, 2], 1: [10, 0]})
        self.assertLess(a["lo"], a["hi"])
        self.assertTrue(set(np.round([a["lo"], a["hi"]], 6)) <= {0.0, 0.1, 0.2})

    def test_kill_statement_reads_the_threshold(self):
        met = sd.kill_statement(0.05, 0.03, 0.08)
        self.assertIn("MET", met)
        self.assertNotIn("NOT met", met)
        self.assertIn("NOT met", sd.kill_statement(0.12, 0.09, 0.15))
        self.assertIn("reaches the bar", sd.kill_statement(0.05, 0.03, 0.12))
        self.assertIn("reaches below the bar", sd.kill_statement(0.12, 0.08, 0.15))
        self.assertIn("not measurable", sd.kill_statement(None, None, None))


class DriverTests(unittest.TestCase):
    def setUp(self):
        self.du = [make_du(500, 0), make_du(500, 1), make_du(500, 2), make_du(501, 0), make_du(501, 1)]

    def test_grade_row_matches_the_nov28_grading(self):
        full = row_of(self.du[0])
        counts = sd.grade_row(lose(full, 0, 1), lose(full, 0, 2), full)
        self.assertEqual((counts["left_packets"], counts["right_packets"], counts["union_packets"]), (2, 2, 3))
        self.assertEqual((counts["combined_packets"], counts["added_packets"], counts["matching_packets"]), (4, 1, 3))
        self.assertEqual((counts["union_dus"], counts["combined_dus"], counts["added_dus"]), (0, 1, 1))
        wrong = row_of(make_du(500, 0, fill=3))
        with self.assertRaises(ValueError):
            sd.grade_row(full, lose(wrong, 3), full)

    def test_tested_pairs_drop_barrier_rows(self):
        good, bad = row_of(self.du[0]), b"too short"
        self.assertEqual(sd.tested_pairs([good, bad], [good, good], [(0, 0), (1, 1)]), [(0, 0)])

    def test_build_output_pools_and_never_alters_left_packets(self):
        rows = [row_of(d) for d in self.du]
        left = [lose(rows[0], 1), lose(rows[1], 0, 3), rows[2]]
        right = [lose(rows[0], 2), lose(rows[1], 0, 1), rows[2]]
        out, ledger = sd.build_output(left, right, [(0, 0), (1, 1)], None)
        self.assertEqual(out[0], rows[0])                                   # q1 from the right, q2 from the left
        self.assertEqual(set(sd.ra.valid_packets(out[1])), {1, 2, 3})       # q3 from the right; q0 lost at both
        self.assertEqual(out[2], rows[2])                                   # not listed: copied unchanged
        self.assertEqual([e["status"] for e in ledger], ["hard_pool", "hard_pool"])
        with mock.patch.object(sd.dd, "resolve_row", return_value=(rows[1], dict(status="x"))):
            with self.assertRaises(ValueError):                             # a valid left packet would change
                sd.build_output([rows[0]], [rows[0]], [(0, 0)], None)
        with mock.patch.object(sd.dd, "resolve_row", return_value=(rows[0], dict(status="x"))):
            out, _ = sd.build_output([lose(rows[0], 0)], [rows[0]], [(0, 0)], None)   # only an invalid packet replaced
            self.assertEqual(out, [rows[0]])

    def test_soft_candidate_enters_only_through_a_valid_whole_unit(self):
        rows = [row_of(d) for d in self.du]
        left, right = [lose(rows[0], 0, 1)], [lose(rows[0], 0, 2)]
        out, ledger = sd.build_output(left, right, [(0, 0)], {0: rows[0]})
        self.assertEqual((out[0], ledger[0]["status"], ledger[0]["soft_added"]), (rows[0], "soft_gain", [0]))
        wrong = alter(lose(rows[0], 1), 0, 55)          # a CRC-valid q0 with other content: the unit CRC refuses it
        out, ledger = sd.build_output(left, right, [(0, 0)], {0: wrong})
        self.assertEqual(ledger[0]["status"], "unconfirmed_soft_packets")
        self.assertEqual(set(sd.ra.valid_packets(out[0])), {1, 2, 3})
        out, ledger = sd.build_output(left, right, [(0, 0)], {0: lose(rows[0], 3)})   # q0 plus the pooled q3 complete it
        self.assertEqual((out[0], ledger[0]["status"]), (rows[0], "soft_gain"))

    def test_parser_assigns_coordinates_to_a_pooled_unit(self):
        rows = [row_of(d) for d in self.du]
        left = [rows[0], lose(rows[1], 0), rows[2], rows[3], rows[4]]
        right = [rows[0], rows[1], rows[2], rows[3], rows[4]]
        with TemporaryDirectory() as directory:
            cold, _ = sd.salvage_dump(left, Path(directory) / "cold")
            self.assertNotIn((500, 1), cold)
            pooled, _ = sd.build_output(left, right, [(i, i) for i in range(5)], None)
            hard, report = sd.salvage_dump(pooled, Path(directory) / "hard")
            self.assertEqual(hard[500, 1], self.du[1])
            self.assertEqual({k for k in hard if k[0] == 500}, {(500, 0), (500, 1), (500, 2)})
            self.assertEqual(report["conflicting_data_units"], [])
            again, _ = sd.salvage_dump(pooled, Path(directory) / "hard")    # a re-run replaces its own output
            self.assertEqual(again, hard)

    def test_shifted_candidates_look_up_the_shifted_peer_and_pass_the_cell_shift(self):
        rows = [row_of(d) for d in self.du]
        a, b0, b1 = block(0, rows[0]), block(1, rows[1]), block(2, rows[2])
        calls = []

        def fake_combine(x, y, shift):
            calls.append((x is a, y is b1, shift))
            return np.array([[0, 1, 1], [1, 0, 1]], dtype=float)

        def fake_decode(decoder, items):
            return [blk.hard for blk, _ in items]

        with mock.patch.object(sd.mc, "decode", fake_decode), mock.patch.object(sd.mc, "combine", fake_combine), \
                mock.patch.object(sd.dd, "unsupported", return_value=None):
            result, failures = sd.shifted_candidates([(0, 4)], {0: a}, {5: b1, 4: b0}, "unused", block_shift=1, cell_shift=-1)
            self.assertEqual(calls, [(True, True, -1)])
            self.assertEqual(result, {0: a.hard[:728]})
            self.assertEqual(failures, {})
            result, failures = sd.shifted_candidates([(0, 4)], {0: a}, {4: b0}, "unused", block_shift=1)
            self.assertEqual((result, failures), ({}, {0: "no_unique_native_to_soft_binding"}))
            mismatch = block(3, rows[3])
            mismatch.header = tuple(mismatch.header[:1]) + (3,) + tuple(mismatch.header[2:])
            result, failures = sd.shifted_candidates([(0, 4)], {0: a}, {4: mismatch}, "unused")
            self.assertEqual(failures, {0: "incompatible_cell_geometry"})

    def test_a_decode_that_differs_from_the_original_hard_bits_is_skipped(self):
        rows = [row_of(d) for d in self.du]
        a, b = block(0, rows[0]), block(1, rows[1])
        with mock.patch.object(sd.mc, "decode", lambda decoder, items: [bytes(len(blk.hard)) for blk, _ in items]), \
                mock.patch.object(sd.dd, "unsupported", return_value=None):
            result, failures = sd.shifted_candidates([(0, 0)], {0: a}, {0: b}, "unused")
        self.assertEqual((result, failures), ({}, {0: "standalone_hard_decision_mismatch"}))


class ConflictAndCrosscheckTests(unittest.TestCase):
    def test_conflicts_are_found_before_the_union(self):
        u1 = {(1, 0): b"y", (1, 1): b"p"}
        runs = {"left-jl": {(1, 0): b"OTHER", (2, 0): b"n"}, "left-edo": {(1, 0): b"y", (1, 1): b"p"}}
        per_run, union = sd.unmerged_conflicts(u1, runs)
        self.assertEqual(per_run, {"left-jl": [(1, 0)], "left-edo": []})
        self.assertEqual(union, [(1, 0)])
        # the merged route cannot see it: U1 wins in union_units, so gained(u1, merged) has no conflict by construction
        merged, listed = sd.union_units(u1, *runs.values())
        self.assertEqual(sd.gained(u1, merged)[1], [])
        self.assertEqual(listed, [(1, 0)])             # only the union's own conflict list is live
        self.assertEqual(sd.unmerged_conflicts(u1, {}), ({}, []))

    def test_crosscheck_compares_each_chronology_with_u1_and_with_each_other(self):
        u1 = {(10, 0): b"y", (10, 1): b"p", (10, 2): b"q"}
        agree = {(10, 0): b"y", (11, 0): b"a"}
        clean = sd.crosscheck_counts(u1, {"left-jl": agree, "left-edo": dict(agree)}, {"left-jl": {}, "left-edo": {}})
        self.assertEqual((clean["byte_disagreements_with_u1"], clean["byte_disagreements_between_chronologies"]), (0, 0))
        self.assertEqual((clean["covered_units_u1"], clean["soft"], clean["gained_over_u1"]), (3, 4, 1))
        self.assertEqual((clean["complete_groups_u1"], clean["complete_groups_soft"]), (1, 1))
        # the first chronology disagrees with U1, the second one agrees: dict.update would have let the second overwrite
        first_wrong = sd.crosscheck_counts(u1, {"left-jl": {(10, 0): b"OTHER"}, "left-edo": {(10, 0): b"y"}}, {})
        self.assertEqual(first_wrong["byte_disagreements_with_u1"], 1)
        self.assertEqual(first_wrong["byte_disagreements_between_chronologies"], 1)
        # the two chronologies disagree on a coordinate U1 does not have
        between = sd.crosscheck_counts(u1, {"left-jl": {(12, 0): b"a"}, "left-edo": {(12, 0): b"b"}}, {})
        self.assertEqual((between["byte_disagreements_with_u1"], between["byte_disagreements_between_chronologies"]), (0, 1))
        hard = sd.crosscheck_counts(u1, {"left-jl": {(13, 0): b"a"}, "left-edo": {}}, {"left-jl": {(13, 0): b"a"}, "left-edo": {}})
        self.assertEqual((hard["gained_over_u1"], hard["gained_over_u2"]), (1, 0))

    def test_false_accept_bound_is_four_packet_slots(self):
        self.assertEqual(sd.FALSE_ACCEPT, 4 * 2.0 ** -32)
        self.assertAlmostEqual(8182 * sd.FALSE_ACCEPT, 7.62e-6, places=8)


class AlignmentControlTests(unittest.TestCase):
    def setUp(self):
        # distinct bodies in every packet, so that a wrong peer row can never agree with the true one by accident
        self.du = [make_du(500 + i // 3, i % 3, fill=29 * i + 3) for i in range(6)]
        self.rows = [row_of(d) for d in self.du]

    def test_random_peer_pairs_never_keep_the_true_partner_and_are_seeded(self):
        pairs = [(i, i + 100) for i in range(60)]
        got = sd.random_peer_pairs(pairs, range(100, 160), 7)
        self.assertEqual([li for li, _ in got], [li for li, _ in pairs])
        self.assertTrue(all(ri != true and 100 <= ri < 160 for (_, ri), (_, true) in zip(got, pairs)))
        self.assertEqual(got, sd.random_peer_pairs(pairs, range(100, 160), 7))
        self.assertNotEqual(got, sd.random_peer_pairs(pairs, range(100, 160), 8))
        self.assertEqual(sd.random_peer_pairs([(0, 5)], {4, 5}, 1), [(0, 4)])
        with self.assertRaises(ValueError):
            sd.random_peer_pairs(pairs, [100], 1)

    def test_offset_pairs_shift_the_whole_alignment_and_drop_the_edge(self):
        self.assertEqual(sd.offset_pairs([(0, 0), (1, 3), (2, 4)], 1, 5), [(0, 1), (1, 4)])
        self.assertEqual(sd.offset_pairs([(0, 0), (1, 3)], -1, 5), [(1, 2)])
        variants = sd.alignment_variants([(0, 1), (1, 2), (2, 3)], {1, 2, 3, 4}, 5, [1, 2, 3])
        self.assertEqual(set(variants), set(sd.CONTROL_MODES))
        self.assertEqual((variants["true"], variants["offset_plus1"]), ([(0, 1), (1, 2), (2, 3)], [(0, 2), (1, 3), (2, 4)]))

    def test_a_broken_alignment_credits_nothing_and_trips_the_conflict_counter(self):
        left = [lose(r, 0, 1) for r in self.rows]          # packets 2, 3 only
        right = [lose(r, 3) for r in self.rows]            # packets 0, 1, 2
        n = len(self.rows)
        true_pairs = [(i, i) for i in range(n)]
        broken = {"offset_plus1": [(i, (i + 1) % n) for i in range(n)],
                  "random_peer": sd.random_peer_pairs(true_pairs, range(n), 11)}
        with TemporaryDirectory() as directory:
            good = sd.control_outputs(left, right, true_pairs, None, Path(directory) / "true")
            for name in ("hard", "soft"):
                self.assertEqual(good[name][1]["refused_rows"], 0)
                self.assertEqual(sd.credit_over_u1({}, [good[name][0]])["credited"], n)   # the pooled rows complete 6 units
            self.assertEqual(set(good["hard"][0]), {(500, p) for p in range(3)} | {(501, p) for p in range(3)})
            for mode, pairs in broken.items():
                self.assertTrue(all(ri != li for li, ri in pairs))
                outputs = sd.control_outputs(left, right, pairs, None, Path(directory) / mode)
                for name in ("hard", "soft"):
                    units, summary = outputs[name]
                    self.assertEqual(sd.credit_over_u1({}, [units])["credited"], 0, mode)
                    self.assertEqual(summary["statuses"], {"independent_packet_conflict": n}, mode)
                    self.assertEqual(summary["refused_rows"], n, mode)
                    self.assertEqual(summary["rows_changed_vs_left"], 0, mode)         # a refused row keeps the left bytes

    def test_wrong_soft_candidates_conflict_where_the_true_ones_gain(self):
        left = [lose(r, 0, 1) for r in self.rows]           # packets 2, 3
        right = [lose(r, 0, 1, 2, 3) for r in self.rows]    # nothing: only the soft path can complete a row
        pairs = [(i, i) for i in range(len(self.rows))]
        n = len(pairs)
        shifted = {i: self.rows[(i + 1) % n] for i in range(n)}      # a whole-DU candidate of the next row
        with TemporaryDirectory() as directory:
            right_candidates = sd.control_outputs(left, right, pairs, dict(enumerate(self.rows)), Path(directory) / "a")
            wrong_candidates = sd.control_outputs(left, right, pairs, shifted, Path(directory) / "b")
        units, summary = right_candidates["soft"]
        self.assertEqual((summary["statuses"], sd.credit_over_u1({}, [units])["credited"]), ({"soft_gain": n}, n))
        units, summary = wrong_candidates["soft"]
        self.assertEqual((summary["statuses"], summary["refused_rows"]), ({"soft_packet_conflict": n}, n))
        self.assertEqual(sd.credit_over_u1({}, [units])["credited"], 0)

    def test_credit_counts_only_what_u1_lacks_and_lists_conflicts_before_merging(self):
        u1 = {(1, 0): b"a", (1, 1): b"b"}
        got = sd.credit_over_u1(u1, [{(1, 0): b"OTHER", (2, 0): b"c"}, {(2, 0): b"c", (3, 0): b"d"}], own_bytes={b"d"})
        self.assertEqual({k: v for k, v in got.items() if k != "coordinates"},
                         dict(credited=2, credited_with_new_bytes=1, conflicts=1))
        self.assertEqual(got["coordinates"], [[2, 0, False], [3, 0, True]])
        self.assertEqual(sd.credit_over_u1(u1, [{}, dict(u1)])["credited"], 0)


class A1EvidenceTests(unittest.TestCase):
    def test_phase_minus_row_class_is_constant_until_a_row_is_dropped(self):
        rows = [row_of(make_du(500 + i // 3, i % 3)) for i in range(9)]
        summary, mode = sd.phase_row_classes(rows)
        self.assertEqual((summary["classes"], summary["change_points"], mode), ({"0": 9}, 0, 0))
        dropped = rows[:4] + rows[5:]                          # one row lost inside the recording
        summary, _ = sd.phase_row_classes(dropped)
        self.assertEqual(sorted(summary["classes"]), ["0", "1"])
        self.assertEqual((summary["change_points"], summary["first_change_rows"]), (1, [4]))
        late = [b"short"] + rows[:3]                           # a row of another size still counts as a row
        self.assertEqual(sd.phase_row_classes(late)[0]["classes"], {"2": 3})   # phases 0, 1, 2 at rows 1, 2, 3
        self.assertEqual(sd.phase_row_classes([b"x"])[1], None)

    def test_provenance_constant_is_one_value_unless_a_row_is_dropped(self):
        prov = {"500,0,0": [["f", 0]], "500,1,3": [["f", 1]], "500,2,2": [["f", 2], ["f", 2]], "501,0,0": [["f", 3]]}
        summary, value = sd.provenance_constants(prov)
        self.assertEqual((summary["entries"], summary["distinct_values"], value), (5, 1, 1500))
        self.assertEqual((summary["phase0_entries"], summary["phase0_distinct_values"]), (2, 1))
        prov["501,0,0"] = [["f", 2]]
        summary, _ = sd.provenance_constants(prov)
        self.assertEqual((summary["distinct_values"], summary["phase0_distinct_values"]), (2, 2))

    def test_anchor_gaps_and_a1_row_evidence(self):
        self.assertEqual(sd.anchor_gaps([(10, 1), (0, 0), (4, 5)]), [4, 6])
        self.assertEqual(sd.anchor_gaps([(1, 1)]), [])
        rows = [row_of(d) for d in (make_du(500, 0), make_du(500, 1), make_du(500, 2))]
        left = [lose(rows[0], 0, 1), lose(rows[1], 0, 1), lose(rows[2], 0, 1)]     # packets 2, 3
        right = [lose(rows[0], 2, 3), rows[1], lose(rows[0], 0, 1)]                # 0 1 | all four | 2 3 of DU 0
        got = sd.a1_row_evidence(left, right, [(0, 0), (1, 1), (2, 2)])
        self.assertEqual(got["rows"], 3)
        self.assertEqual(got["rows_with_a_valid_packet_at_both_receivers"], 3)
        self.assertEqual(got["rows_with_the_same_ordinal_valid_at_both_receivers"], 2)
        self.assertEqual((got["same_ordinal_bytes_equal"], got["same_ordinal_bytes_differ"]), (1, 1))

    def test_shuffled_tail_fill_mixes_three_different_groups_and_is_seeded(self):
        counters = list(range(20))
        units = {(c, q): bytes(698) + bytes([c, q]) * 8 + bytes(2) for c in counters for q in range(3)}
        seen = []

        def stub(tails):
            seen.append(tuple(int(t[0]) for t in np.asarray(tails).reshape(3, 16)))
            return []

        with mock.patch.object(sd.tf, "fill_candidates", stub):
            self.assertEqual(sd.tail_fill_unique(units, counters), (0, 20))
            self.assertEqual(seen[0], (0, 0, 0))                 # a real group has one counter in all three tails
            seen.clear()
            self.assertEqual(sd.shuffled_tail_fill_unique(units, counters, 5), (0, 20))
            first = list(seen)
            seen.clear()
            sd.shuffled_tail_fill_unique(units, counters, 5)
            self.assertEqual(seen, first)
            seen.clear()
            sd.shuffled_tail_fill_unique(units, counters, 6)
            self.assertNotEqual(seen, first)
        self.assertEqual(len(first), 20)
        self.assertTrue(all(len(set(t)) == 3 for t in first))    # three different groups, none of them a true group
        self.assertEqual(sd.shuffled_tail_fill_unique(units, [0, 1], 5), (0, 0))   # too few groups to mix
        self.assertEqual(sd.tail_fill_unique({}, [1, 2]), (0, 0))


if __name__ == "__main__":
    unittest.main()
