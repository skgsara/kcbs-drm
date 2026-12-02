"""Check sparse innovation coordinates, raw track values and receipt flags."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

from received_innovation import export_innovation


class ReceivedInnovationTests(unittest.TestCase):
    def test_sparse_slot_coordinates_and_known_zero_values(self):
        # Only the mode and the conservative direct payload columns arrive.
        words = np.zeros((2, 20, 33), np.uint8)
        known = np.zeros_like(words, dtype=bool)
        for i, slot in ((0, 17), (1, 2)):
            words[i, slot, 0] = 0x50
            known[i, slot, 0] = True
            known[i, slot, 2::3] = True
            known[i, slot, 3::3] = True
        words[0, 10, 0] = 0x50  # absent mode
        known[0, 11, 0] = True  # received but unsupported mode
        with tempfile.TemporaryDirectory() as temp:
            projection = Path(temp) / "direct-slots.npz"
            output = Path(temp) / "direct-innovation.npz"
            np.savez(projection, ticks=[302, 1254], direct_octets=words, direct_octet_mask=known)
            report = export_innovation(projection, output)
            with np.load(output, allow_pickle=False) as result:
                np.testing.assert_array_equal(result["ticks"], [302, 1254])
                np.testing.assert_array_equal(result["slots"], [17, 2])
                tracks, pulses = result["known_tracks"], result["pulses"]
                self.assertEqual((tracks.shape, tracks.dtype), ((2, 4, 4), np.bool_))
                self.assertEqual((pulses.shape, pulses.dtype), ((2, 4, 64), np.int8))
                self.assertTrue(tracks[:, 1, 2:4].all())
                for track in (2, 3):
                    np.testing.assert_array_equal(pulses[0, 1, track::4], [1] + [0] * 15)
                self.assertFalse(tracks.all())
                self.assertEqual(report["known_tracks"], int(tracks.sum()))
            self.assertEqual((report["slots_with_tracks"], report["slots_with_observed_mode"]), (2, 3))

    def test_no_direct_tracks_has_well_formed_empty_arrays(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            words = np.full((1, 20, 33), 0x50, dtype=np.uint8)
            np.savez(folder / "input.npz", ticks=[1], direct_octets=words,
                     direct_octet_mask=np.zeros_like(words, dtype=bool))
            summary = export_innovation(folder / "input.npz", folder / "out.npz")
            self.assertEqual(summary["known_tracks"], 0)
            with np.load(folder / "out.npz", allow_pickle=False) as archive:
                self.assertEqual(archive["pulses"].shape, (0, 4, 64))
                self.assertEqual(archive["known_tracks"].shape, (0, 4, 4))


if __name__ == "__main__":
    unittest.main()
