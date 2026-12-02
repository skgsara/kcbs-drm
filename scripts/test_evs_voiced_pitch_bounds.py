import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from evs_direct_subframe_pitch import subframe_pitch
from evs_voiced_pitch_bounds import export_voiced_pitch, voiced_pitch_bounds


class VoicedPitchBoundsTests(unittest.TestCase):
    def test_every_legal_first_prefix_and_all_suffixes(self):
        # The actual stock-compatible 10-bit field splits 4+6 across two bytes.
        first = np.arange(1024, dtype=np.uint16)
        bits = np.zeros((len(first), 264), dtype=np.uint8)
        for offset, width, value in ((52, 10, first), (97, 5, 3), (145, 5, 29), (185, 5, 17)):
            for i in range(width):
                bits[:, offset + i] = (value >> (width - 1 - i)) & 1
        words = np.packbits(bits, axis=1)
        words[:, 0] = 0x59
        observed = np.ones_like(words, bool)
        observed[:, 1::3] = False
        low, high, delta = voiced_pitch_bounds(words, observed)
        stock = subframe_pitch(words, np.ones_like(words, bool))[1]
        for prefix in range(13):
            sl = slice(64 * prefix, 64 * (prefix + 1))
            np.testing.assert_array_equal(low[sl.start], stock[sl].min(axis=0))
            np.testing.assert_array_equal(high[sl.start], stock[sl].max(axis=0))
            change = np.diff(stock[sl], axis=1)
            for i in (1, 2):
                if np.ptp(change[:, i]) == 0:
                    np.testing.assert_array_equal(delta[sl, i+1], change[:, i])
                else:
                    self.assertTrue(np.isnan(delta[sl, i+1]).all())
        self.assertTrue(np.isnan(low[first >= 832]).all())
        for actual, expected in zip(voiced_pitch_bounds(words ^ (~observed * np.uint8(255)), observed),
                                    (low, high, delta), strict=True):
            np.testing.assert_array_equal(actual, expected)

    def test_missing_relative_index_stops_later_subframes(self):
        words = np.zeros((3, 33), np.uint8)
        words[:, 0] = [0x5b, 0x5b, 0x50]
        mask = np.ones_like(words, bool)
        mask[0, 18] = False
        mask[1, 0] = False
        low, high, change = voiced_pitch_bounds(words, mask)
        np.testing.assert_equal(low[0], [17, 17, np.nan, np.nan])
        np.testing.assert_equal(low, high)
        np.testing.assert_equal(change[0], [np.nan, 0., np.nan, np.nan])
        self.assertTrue(np.isnan(low[1:]).all())

    def test_sparse_archive_coordinates_and_exclusive_creation(self):
        with TemporaryDirectory() as scratch:
            projection = Path(scratch) / "direct.npz"
            output = Path(scratch) / "pitch.npz"
            words = np.zeros((2, 20, 33), np.uint8)
            words[1, 7, 0] = 0x59
            mask = np.ones_like(words, bool)
            mask[..., 1::3] = False
            fields = dict(direct_octets=words, direct_octet_mask=mask)
            np.savez(projection, ticks=np.array([[40], [43]]), **fields)
            with self.assertRaises(ValueError):
                export_voiced_pitch(projection, output)
            np.savez(projection, ticks=np.array([40, 43]), **fields)
            result = export_voiced_pitch(projection, output)
            self.assertEqual(result["bounded_subframes"], 4)
            with np.load(output, allow_pickle=False) as cover:
                np.testing.assert_array_equal(cover["ticks"], [43])
                np.testing.assert_array_equal(cover["slots"], [7])
                np.testing.assert_array_equal(cover["mode_octets"], [0x59])
                self.assertEqual(cover["lag_high"].shape, (1, 4))
            with self.assertRaises(FileExistsError):
                export_voiced_pitch(projection, output)


if __name__ == "__main__":
    unittest.main()
