import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from evs_direct_hq_switch import export_hq_switch_tracks


class HQSwitchExportTests(unittest.TestCase):
    def test_partial_packets_keep_independent_tracks_and_native_coordinates(self):
        words = np.zeros((2, 20, 33), dtype=np.uint8)
        words[:, :, 0] = 0xfa
        words[0, 5, 0] = 0xf8
        observed = np.zeros_like(words, bool)
        for row, slot in ((0, 2), (0, 5), (1, 9), (1, 15), (1, 16)):
            observed[row, slot, [0, 26, 27, 29, 30]] = True
        observed[0, 2, 27] = False
        observed[1, 9, 29] = False
        observed[1, 16, 30] = False
        words[~observed] = 255
        with TemporaryDirectory() as tmp:
            projection, result = Path(tmp) / "input.npz", Path(tmp) / "switch.npz"
            np.savez(projection, ticks=[70, 80], direct_octets=words, direct_octet_mask=observed)
            report = export_hq_switch_tracks(projection, result)
            with np.load(result, allow_pickle=False) as data:
                np.testing.assert_array_equal(data["ticks"], [70, 80, 80])
                np.testing.assert_array_equal(data["slots"], [2, 9, 15])
                tracks = data["known_tracks"]
                np.testing.assert_array_equal(tracks, [[0, 0, 0, 1], [1, 0, 0, 0], [1, 0, 0, 1]])
                masked = data["pulses"].reshape(3, 16, 4) * ~tracks[:, None, :]
                self.assertFalse(masked.any())
        self.assertEqual((report["fa_slots"], report["slots_with_tracks"], report["known_samples"]), (4, 3, 64))


if __name__ == "__main__":
    unittest.main()
