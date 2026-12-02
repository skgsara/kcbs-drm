"""Check TCX music estimates, continuity and abstention on incomplete receiver evidence."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from tcx_music_level import COEFFICIENTS_DB, DIRECT_COLUMNS, export_tcx_music_level


class MusicLevelTests(unittest.TestCase):
    def export(self, ticks, words, mask):
        with TemporaryDirectory() as temp:
            projection = Path(temp) / "slots.npz"
            output = Path(temp) / "level.csv"
            np.savez(projection, ticks=np.asarray(ticks, dtype="<i8"), direct_octets=words, direct_octet_mask=mask)
            summary = export_tcx_music_level(projection, output)
            if not output.exists():
                return summary, []
            with output.open(newline="") as stream:
                return summary, list(csv.DictReader(stream))

    def test_centered_window_includes_only_tcx_neighbors_and_preserves_mode_time(self):
        words = np.zeros((1, 20, 33), np.uint8)
        mask = np.zeros_like(words, bool)
        mask[0, :7] = DIRECT_COLUMNS
        slots = [0, 2, 5]
        words[0, slots, 0] = [0xfc, 0xfe, 0xff]
        words[0, slots, 5] = [2, 8, 20]
        summary, rows = self.export([17], words, mask)
        self.assertEqual(summary["complete_projection_slots"], 7)
        self.assertEqual([int(row["slot"]) for row in rows], slots)
        self.assertTrue(all((int(r["run_first_coordinate"]), int(r["run_last_coordinate"])) == (340, 346)
                            for r in rows))
        # The two earlier windows include each other. Three slots separate the final TCX frame.
        features = np.array([[3, 2, 7.5, 5], [12, 8, 7.5, 5], [30, 20, 30, 20]])
        expected = ((features - features.mean(axis=0)) / np.maximum(features.std(axis=0), 1.)) @ COEFFICIENTS_DB
        np.testing.assert_allclose([float(r["predicted_relative_level_db"]) for r in rows], expected, atol=1e-14)
        # Unavailable column values must have no effect.
        words[:, :, ~DIRECT_COLUMNS] = 255
        self.assertEqual((summary, rows), self.export([17], words, mask))

    def test_native_tick_gap_and_missing_universal_octet_split_normalization_runs(self):
        words = np.full((3, 20, 33), 255, dtype=np.uint8)
        mask = np.zeros_like(words, bool)
        mask[0, 18:] = DIRECT_COLUMNS
        mask[1, :3] = DIRECT_COLUMNS
        mask[2, :2] = DIRECT_COLUMNS
        mask[1, 1, 32] = False  # TCX gain bytes still exist, but this frame breaks the complete projection.
        words[0, 18:, 5] = [10, 20]
        words[1, :3, 5] = [60, 75, 83]
        words[2, :2, 5] = 101
        summary, rows = self.export([10, 11, 13], words, mask)
        self.assertEqual((summary["estimated_slots"], summary["runs_with_estimates"]), (6, 3))
        self.assertEqual([(int(r["run_first_coordinate"]), int(r["run_last_coordinate"])) for r in rows],
                         [(218, 220)] * 3 + [(222, 222)] + [(260, 261)] * 2)
        levels = [float(row["predicted_relative_level_db"]) for row in rows]
        self.assertGreater(np.ptp(levels[:3]), .01)
        self.assertAlmostEqual(sum(levels[:3]), 0)
        self.assertEqual(levels[3:], [0., 0., 0.])

    def test_no_tcx_estimates_without_complete_universal_projection(self):
        words = np.zeros((1, 20, 33), np.uint8)
        words[0, 0, 0] = 0xfc
        mask = np.zeros_like(words, bool)
        mask[0, 0, [0, 5, 6]] = True
        mask[0, 1] = DIRECT_COLUMNS
        summary, rows = self.export([0], words, mask)
        self.assertEqual(rows, [])
        self.assertEqual((summary["estimated_slots"], summary["complete_projection_slots"]), (0, 1))
        self.assertNotIn("file", summary)
        self.assertEqual(self.export([], words[:0], mask[:0])[0]["estimated_slots"], 0)


if __name__ == "__main__":
    unittest.main()
