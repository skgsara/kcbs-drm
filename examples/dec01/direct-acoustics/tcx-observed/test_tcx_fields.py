"""Focused receipt, branch and fixed-field checks for the direct TCX20 projection."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
from evs_direct_tcx import tcx_envelope_fields


class DirectTcxTest(unittest.TestCase):
    def setUp(self):
        self.word = bytearray(33)
        self.word[0], self.word[5], self.word[6] = 0xfe, 0xff, 0xff
        self.mask = [i in (0, 5, 6) for i in range(33)]

    def test_equal_windows_in_every_mode(self):
        for mode in range(0xfc, 0x100):
            self.word[0] = mode
            result = tcx_envelope_fields(self.word, self.mask)
            self.assertEqual((result["gain_index"], result["gain_index_known_mask"]), (127, 127))
            self.assertEqual(result["noise_filling_factor"], 7 * .75 / 8)
            self.assertEqual(result["ltp_enabled"], 1)
        self.word[5] = self.word[6] = 0
        result = tcx_envelope_fields(self.word, self.mask)
        self.assertEqual((result["gain_index"], result["noise_index"], result["ltp_enabled"]), (0, 0, 0))

    def test_incomplete_and_inaccessible(self):
        original = tcx_envelope_fields(self.word, self.mask)
        poisoned = bytearray(v if self.mask[i] else 255 for i,v in enumerate(self.word))
        self.assertEqual(tcx_envelope_fields(poisoned, self.mask), original)
        self.mask[5] = False
        self.assertIn("noise_index", tcx_envelope_fields(poisoned, self.mask))
        self.assertNotIn("gain_index_low", tcx_envelope_fields(poisoned, self.mask))
        self.mask[6] = False
        self.assertEqual(tcx_envelope_fields(poisoned, self.mask), {})

    def test_opposing_windows_and_wrong_mode(self):
        self.word[5], self.word[6] = 0x55, 0x50
        result = tcx_envelope_fields(self.word, self.mask)
        self.assertNotIn("gain_index_known_mask", result)
        self.assertEqual((result["gain_index_low"], result["gain_index_high"]), (42, 85))
        self.assertNotIn("noise_index", result)
        self.assertNotIn("ltp_enabled", result)
        self.word[0] = 0xfa
        self.assertEqual(tcx_envelope_fields(self.word, self.mask), {})
        self.word[0] = 0xff
        self.mask[0] = False
        self.assertEqual(tcx_envelope_fields(self.word, self.mask), {})


if __name__ == "__main__":
    unittest.main()
