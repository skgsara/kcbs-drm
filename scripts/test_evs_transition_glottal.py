from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from evs_transition_glottal import transition_glottal
from received_transition_glottal import export_transition_glottal


class GlottalOnset(unittest.TestCase):
    def test_masks_modes_edge_and_sign(self):
        words = np.zeros((7, 33), dtype=np.uint8)
        words[:, 0] = [0x62, 0x63, 0x60, 0x61, 0x62, 0x62, 0x62]
        words[1, 8:10] = [31, 0xc0]  # Shape 0, position 63, positive, gain 0
        mask = np.zeros_like(words, dtype=bool)
        mask[:, [0, 8, 9]] = True
        mask[4, 0] = mask[5, 8] = mask[6, 9] = False
        observed = transition_glottal(words, mask)
        np.testing.assert_array_equal(observed['source_row'], [0, 1])
        np.testing.assert_array_equal(observed['position'], [0, 63])
        np.testing.assert_array_equal(observed['sign_bit'], [0, 1])
        samples = observed['prototype']
        self.assertEqual(samples.dtype, np.float32)
        self.assertEqual(samples.shape, (2, 64))
        self.assertEqual(samples[0, 0], np.float32(-35.8449))
        self.assertEqual(samples[1, -1], np.float32(35.8449))
        self.assertTrue((samples[0, 9:] == 0).all())
        self.assertTrue((samples[1, :55] == 0).all())
        for name, array in transition_glottal(np.where(mask, words, np.uint8(255)), mask).items():
            np.testing.assert_array_equal(array, observed[name])

    def test_all_8192_field_combinations(self):
        values = np.arange(8192, dtype=np.uint16)
        words = np.zeros((len(values), 33), np.uint8)
        words[:, 0] = 0x62
        words[:, 8] = values >> 5
        words[:, 9] = (values << 3) & 255
        fields = transition_glottal(words, np.ones_like(words, dtype=bool))
        reconstructed = ((fields['shape_index'].astype(np.uint16) << 10)
                         | (fields['position'].astype(np.uint16) << 4)
                         | (fields['sign_bit'] << 3) | fields['gain_index'])
        np.testing.assert_array_equal(reconstructed, values)
        counts = np.count_nonzero(fields['prototype'], axis=1)
        pos = fields['position'].astype(int)
        np.testing.assert_array_equal(counts, 1 + np.minimum(8, pos) + np.minimum(8, 63-pos))

    def test_archive_coordinates_gaps_and_exclusive_create(self):
        words = np.zeros((2, 20, 33), dtype=np.uint8)
        mask = np.zeros_like(words, dtype=bool)
        words[:, 17, 0] = 0x62
        mask[:, 17, [0, 8, 9]] = True
        mask[0, 17, 8] = False
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'projection.npz'
            archive = Path(tmp) / 'onset.npz'
            np.savez(source, ticks=np.array([17, 21]), direct_octets=words, direct_octet_mask=mask)
            report = export_transition_glottal(source, archive)
            self.assertEqual(report['slots_with_supported_onset_mode'], 2)
            self.assertEqual(report['slots_with_prototype'], 1)
            with np.load(archive) as arrays:
                np.testing.assert_array_equal(arrays['ticks'], [21])
                np.testing.assert_array_equal(arrays['slots'], [17])
                np.testing.assert_array_equal(arrays['mode_octets'], [0x62])
                self.assertEqual(arrays['prototype'].shape, (1, 64))
            with self.assertRaises(FileExistsError):
                export_transition_glottal(source, archive)
            empty = Path(tmp) / 'empty.npz'
            np.savez(source, ticks=np.array([17, 21]), direct_octets=words, direct_octet_mask=mask & False)
            self.assertEqual(export_transition_glottal(source, empty)['prototype_samples'], 0)
            with np.load(empty) as arrays:
                self.assertEqual(arrays['prototype'].shape, (0, 64))

    def test_empty_and_invalid(self):
        words = np.zeros((0, 33), np.uint8)
        mask = np.zeros_like(words, bool)
        actual = transition_glottal(words, mask)
        self.assertEqual(actual['prototype'].shape, (0, 64))
        with self.assertRaises(ValueError):
            transition_glottal(words.astype(int), mask)
        with self.assertRaises(ValueError):
            transition_glottal(np.zeros(33, np.uint8), np.zeros(33, bool))


if __name__ == '__main__':
    unittest.main()
