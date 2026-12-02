from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from evs_gsc_excitation import gsc_excitation
from received_gsc_excitation import export_gsc_excitation


class NoisyAudioExcitation(unittest.TestCase):
    def test_noisy_header_and_fields(self):
        words = np.zeros((6, 33), dtype=np.uint8)
        words[:, 0] = [0x68, 0x6b, 0x64, 0x68, 0x68, 0x68]
        words[:, 5] = [0x88, 0xd0, 0x88, 0x80, 0xd8, 0x08]
        mask = np.ones_like(words, bool)
        mask[:, 1::3] = False
        values = gsc_excitation(words, mask)
        np.testing.assert_array_equal(values['source_row'], [0, 1])
        np.testing.assert_array_equal(values['gain_indices'], np.zeros((2,3),int))
        np.testing.assert_array_equal(values['pulse_positions'][0], [1, 2, 3])
        np.testing.assert_array_equal(values['pulse_signs'][0], [1, 1, 1])
        np.testing.assert_array_equal(values['lag_bounds'][0, 0], [34,34.5])
        for name, result in gsc_excitation(np.where(mask, words, np.uint8(0xff)), mask).items():
            np.testing.assert_array_equal(result, values[name])

    def test_missing_subframe_and_known_low_bit(self):
        rng = np.random.default_rng(421)
        words = rng.integers(0, 256, (128,33), dtype=np.uint8)
        words[:, 0] = 0x68
        words[:, 5] = 0x88
        full = np.ones_like(words, bool)
        known = gsc_excitation(words, full)
        np.testing.assert_array_equal(known['lag_bounds'][:,:,0],known['lag_bounds'][:,:,1])
        mask = full.copy()
        mask[:, 6] = mask[:,14] = mask[:,17] = False
        limited = gsc_excitation(words, mask)
        self.assertTrue(np.isnan(limited['lag_bounds'][:,:2]).all())
        np.testing.assert_array_equal(limited['lag_bounds'][:,2:], known['lag_bounds'][:,2:])
        self.assertTrue((limited['gain_indices'][:,2] == -1).all())
        self.assertTrue(np.isnan(limited['innovation_factors'][:,2]).all())
        self.assertTrue((limited['pulse_positions'] == -1).all())
        self.assertTrue((limited['pulse_signs'] == 0).all())
        mask[:,5] = False
        self.assertEqual(gsc_excitation(words, mask)['lag_bounds'].shape, (0,4,2))

    def test_archive_coordinates_gaps_and_empty(self):
        words = np.zeros((2,20,33),np.uint8)
        mask = np.zeros_like(words,bool)
        words[1,19,[0,5]] = [0x69,0x88]
        mask[1,19,[0,5,14]] = True  # Only the sf2 odd signed pulse survives.
        with TemporaryDirectory() as temp:
            root = Path(temp)
            projection, out = root/'input.npz', root/'output.npz'
            np.savez(projection, ticks=np.array([15,79]), direct_octets=words, direct_octet_mask=mask)
            report = export_gsc_excitation(projection,out)
            self.assertEqual(report['slots_with_fields'],1)
            with np.load(out) as data:
                np.testing.assert_array_equal(data['ticks'], [79])
                np.testing.assert_array_equal(data['slots'], [19])
                np.testing.assert_array_equal(data['mode_octets'], [0x69])
                np.testing.assert_array_equal(data['pulse_signs'], [[1,0,0]])
            with self.assertRaises(FileExistsError):
                export_gsc_excitation(projection,out)
            np.savez(projection,ticks=np.array([15,79]),direct_octets=words,direct_octet_mask=mask & False)
            empty = root/'empty.npz'
            self.assertEqual(export_gsc_excitation(projection,empty)['slots_with_fields'],0)
            with np.load(empty) as data:
                self.assertEqual(data['lag_bounds'].shape,(0,4,2))
                self.assertEqual(data['pulse_positions'].shape,(0,3))


if __name__ == '__main__':
    unittest.main()
