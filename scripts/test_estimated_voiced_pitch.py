"""Native-coordinate and acoustic-invariance checks on the sparse estimated pitch output."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from estimated_voiced_pitch import export_estimated_voiced_pitch
from evs_pitch_trajectory import estimate_trajectory
from evs_voiced_pitch_bounds import voiced_pitch_bounds


def bounds(ticks, slots):
    n = len(ticks)
    centers = 100 + np.arange(n)[:, None] * 8 + np.array([[0, 1, -.5, 2]])
    return dict(ticks=np.asarray(ticks, np.int64), slots=np.asarray(slots, np.uint8),
                mode_octets=np.full(n, 0x59, np.uint8),
                lag_low=(centers - 6).astype(np.float32), lag_high=(centers + 6).astype(np.float32))


def continuous_voiced_bounds(n):
    """Seeded overlapping pitch windows with exact anchors from the stock syntax."""
    rng = np.random.default_rng(20261202)
    words = rng.integers(0, 256, size=(n, 33), dtype=np.uint8)
    words[:, 0] = 0x59
    first = np.clip(400 + np.cumsum(rng.integers(-12, 13, n)), 100, 700).astype(np.uint16)
    words[:, 6] = (words[:, 6] & 0xf0) | (first >> 6)
    words[:, 7] = (words[:, 7] & 3) | ((first & 63) << 2)
    mask = np.broadcast_to(np.arange(33) % 3 != 1, words.shape).copy()
    mask[::11, 7] = True
    low, high, _ = voiced_pitch_bounds(words, mask)
    return low, high


class EstimatedPitchTests(unittest.TestCase):
    def test_runs_gap_between_ticks_incomplete_word_and_isolated_midpoint(self):
        with TemporaryDirectory() as tmp:
            src, dest = Path(tmp) / "bounds.npz", Path(tmp) / "estimate.npz"
            data = bounds([4, 5, 5, 5, 7], [19, 0, 1, 2, 6])
            data["lag_low"][2, 2:] = np.nan
            data["lag_high"][2, 2:] = np.nan
            np.savez(src, **data)
            summary = export_estimated_voiced_pitch(src, dest)
            self.assertEqual((summary["estimated_frames"], summary["estimated_subframes"]), (4, 16))
            self.assertEqual((summary["runs"], summary["singleton_runs"], summary["longest_run_frames"]), (3, 2, 2))
            keep = [0, 1, 3, 4]
            center = (data["lag_low"][keep] + data["lag_high"][keep]) / 2
            with np.load(dest, allow_pickle=False) as archive:
                lag = archive["estimated_lag_samples"]
                np.testing.assert_array_equal(archive["ticks"], [4, 5, 5, 7])
                np.testing.assert_array_equal(archive["slots"], [19, 0, 2, 6])
                np.testing.assert_array_equal(archive["run_first_coordinate"], [99, 99, 102, 146])
                np.testing.assert_array_equal(archive["run_last_coordinate"], [100, 100, 102, 146])
                self.assertEqual(lag.dtype, np.float64)
                self.assertGreater(lag[0, 0], center[0, 0])
                self.assertLess(lag[1, 0], center[1, 0])
                np.testing.assert_array_equal(lag[2:], center[2:])
                np.testing.assert_allclose(np.diff(lag, axis=1), np.diff(center, axis=1), atol=1e-12)
                np.testing.assert_array_equal(archive["estimated_pitch_hz"], 12800. / lag)

    def test_empty_archive_and_exclusive_output(self):
        with TemporaryDirectory() as tmp:
            src, dest = Path(tmp) / "bounds.npz", Path(tmp) / "estimate"
            np.savez(src, **bounds([], []))
            summary = export_estimated_voiced_pitch(src, dest)
            self.assertEqual((summary["runs"], summary["estimated_frames"], summary["longest_run_frames"]), (0, 0, 0))
            with np.load(dest, allow_pickle=False) as archive:
                self.assertEqual(archive["estimated_lag_samples"].shape, (0, 4))
                self.assertEqual(archive["run_first_coordinate"].shape, (0,))
            before = dest.read_bytes()
            with self.assertRaises(FileExistsError):
                export_estimated_voiced_pitch(src, dest)
            self.assertEqual(dest.read_bytes(), before)

    def test_rejects_invalid_coordinates_bounds_and_mode(self):
        base = bounds([4, 4], [1, 2])
        invalid = [dict(slots=np.array([1, 20])), dict(ticks=np.array([5, 4])),
                   dict(slots=np.array([1, 1])), dict(ticks=np.array([[-1], [4]])),
                   dict(mode_octets=np.array([0x50, 0x59], np.uint8)),
                   dict(lag_high=-base["lag_high"]), dict(lag_low=np.full((2, 4), np.inf))]
        with TemporaryDirectory() as tmp:
            src, dest = Path(tmp) / "bounds.npz", Path(tmp) / "estimate.npz"
            for overrides in invalid:
                with self.subTest(field=list(overrides)):
                    np.savez(src, **(base | overrides))
                    with self.assertRaises(ValueError):
                        export_estimated_voiced_pitch(src, dest)
                    self.assertFalse(dest.exists())

    def test_run_on_other_side_of_gap_has_no_numerical_influence(self):
        data = bounds([0] * 4, [1, 2, 5, 6])
        low, high = data["lag_low"].astype(float), data["lag_high"].astype(float)
        together = estimate_trajectory(data["slots"], low, high)
        low[2:] += 80
        high[2:] += 80
        changed = estimate_trajectory(data["slots"], low, high)
        np.testing.assert_array_equal(together[:2], changed[:2])

    def test_linear_storage_solver_matches_dense_near_cutoff(self):
        low, high = continuous_voiced_bounds(160)
        for n in (127, 128, 129, 160):
            with self.subTest(n=n):
                with patch("evs_pitch_trajectory._DENSE_LIMIT", 161):
                    dense = estimate_trajectory(np.arange(n), low[:n], high[:n])
                with patch("evs_pitch_trajectory._DENSE_LIMIT", 1):
                    sparse = estimate_trajectory(np.arange(n), low[:n], high[:n])
                np.testing.assert_allclose(sparse, dense, rtol=0, atol=1e-8)
                np.testing.assert_array_equal(sparse[::11], low[:n:11])

    def test_sustained_ten_thousand_word_run_uses_no_dense_design(self):
        n = 10_000
        low, high = continuous_voiced_bounds(n)
        with patch("evs_pitch_trajectory.np.eye", side_effect=AssertionError("dense pitch design")):
            fitted = estimate_trajectory(np.arange(n), low, high)
        center = (low + high) / 2
        self.assertTrue(np.all((fitted >= low) & (fitted <= high)))
        self.assertGreater(np.max(abs(fitted - center)), 0.1)
        np.testing.assert_allclose(np.diff(fitted, axis=1), np.diff(center, axis=1), rtol=0, atol=1e-12)
        np.testing.assert_array_equal(fitted[::11], low[::11])


if __name__ == "__main__":
    unittest.main()
