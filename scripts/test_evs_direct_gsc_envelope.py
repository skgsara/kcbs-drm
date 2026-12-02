"""GSC index provenance and regression against a clear-word stock decoder trace."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

from evs_direct_gsc_envelope import BAND_EDGES_HZ, export_gsc_envelope, gsc_envelope


class GscEnvelopeTests(unittest.TestCase):
    def test_noisy_audio_reports_independent_low_shape_without_mean(self):
        # Stock VDQ/old_y_gain on frame 4617 of the authored noisy control.
        word = np.zeros(33, np.uint8)
        word[[0, 5, 20, 21]] = [0x6b, 158, 130, 226]
        known = np.zeros(33, bool)
        known[[0, 5, 20, 21]] = True
        rel, absolute = gsc_envelope(word, known)
        self.assertTrue(np.isnan(absolute).all() and np.isnan(rel[8:]).all())
        np.testing.assert_allclose(rel[:8], [-.2916, -.1622, .065, .0262, -.0678, .0071, .0889, .0557],
                                   atol=3e-8, rtol=0)
        known[20] = False
        rel, _ = gsc_envelope(word, known)
        self.assertTrue(np.isnan(rel[:4]).all() and np.isfinite(rel[4:8]).all())
        poisoned = word.copy()
        poisoned[~known] ^= 255
        np.testing.assert_equal(gsc_envelope(poisoned, known)[0], rel)

    def test_inactive_layouts_require_mean_only_for_absolute_and_final_byte_only_for_last_vector(self):
        for pitch, first, octets, expected in (
            (192, 6, [206, 0, 5], [3.94010019, 3.90976286, 3.91522527, 3.91478777,
                                    3.88815045, 3.87871265, 3.88377523, 3.91203785]),
            (193, 9, [204, 126, 126], [4.03220034, 3.96746278, 3.78532529, 3.81378794,
                                       3.91315031, 3.93151259, 3.71697521, 3.89333773]),
        ):
            word = np.zeros(33, np.uint8)
            use = [0, 5, first, first+2, first+3]
            word[use] = [0x76, pitch, *octets]
            known = np.zeros(33, bool)
            known[use] = True
            ref, absolute = gsc_envelope(word, known)
            self.assertTrue(np.isnan(ref[:8]).all() and np.isnan(absolute[:8]).all())
            np.testing.assert_array_equal(absolute[8:], np.asarray(expected, np.float32))
            known[first] = False
            shape, absolute = gsc_envelope(word, known)
            np.testing.assert_equal(ref, shape)
            self.assertTrue(np.isnan(absolute).all())
            known[first+3] = False
            poisoned = word.copy()
            poisoned[~known] ^= 255
            shape, absolute = gsc_envelope(poisoned, known)
            self.assertTrue(np.isfinite(shape[8:12]).all() and np.isnan(shape[12:]).all())

    def test_wrong_branch_and_absent_header(self):
        words = np.zeros((6, 33), np.uint8)
        words[:, 0] = [0x68, 0x68, 0x68, 0x74, 0x74, 0x74]
        words[:, 5] = [0, 128, 248, 17, 15, 0]
        known = np.ones_like(words, bool)
        known[-1, 0] = False
        relative, absolute = gsc_envelope(words, known)
        self.assertTrue(np.isnan(relative).all() and np.isnan(absolute).all())

    def test_export_slot_coordinates_band_edges_and_missing_values(self):
        words = np.zeros((1, 20, 33), np.uint8)
        known = np.zeros_like(words, bool)
        words[0, 11, [0, 5]] = [0x68, 0x88]
        known[0, 11, [0, 5, 21]] = True
        with tempfile.TemporaryDirectory() as temp:
            source, output = Path(temp) / "in.npz", Path(temp) / "out.npz"
            np.savez(source, direct_octets=words, direct_octet_mask=known, ticks=[302])
            report = export_gsc_envelope(source, output)
            with np.load(output, allow_pickle=False) as z:
                self.assertEqual((z["ticks"].tolist(), z["slots"].tolist()), ([302], [11]))
                np.testing.assert_array_equal(z["relative_mask"], np.isfinite(z["relative_log10"]))
                np.testing.assert_array_equal(z["absolute_mask"], np.isfinite(z["absolute_log10"]))
                self.assertEqual(np.flatnonzero(z["relative_mask"]).tolist(), [4, 5, 6, 7])
                np.testing.assert_equal(z["band_edges_hz"], BAND_EDGES_HZ)
        self.assertEqual(BAND_EDGES_HZ[[0,4,8,16]].tolist(), [0, 1200, 2800, 6400])
        self.assertEqual(report["slots_with_all_low_relative"], 0)


if __name__ == "__main__":
    unittest.main()
