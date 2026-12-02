from pathlib import Path
import tempfile
import unittest

import numpy as np

from evs_direct_gsc_inactive import export_gsc_inactive_pulses, gsc_inactive_pulses


class GscInactivePulsesTest(unittest.TestCase):
    def fixtures(self):
        # Visible octets on stock Hyun frames 3, 4, 12 and 43.
        w = np.zeros((4, 33), np.uint8)
        w[:, [0, 5, 6, 8, 9, 11, 12, 14, 15, 29]] = [
            [118, 192, 219, 232, 173, 95, 196, 82, 12, 82],
            [116, 192, 217, 116, 151, 0, 184, 220, 42, 82],
            [118, 192, 217, 176, 135, 237, 101, 61, 208, 210],
            [118, 202, 0, 176, 219, 116, 135, 217, 226, 221],
        ]
        k = np.ones(w.shape, bool)
        k[:, 1::3] = False
        return w, k

    def test_stock_mapped_bin_direction_and_interval(self):
        w, k = self.fixtures()
        f = gsc_inactive_pulses(w, k)
        np.testing.assert_array_equal(f['physical_bin'], [11, 117, 129, 113])
        np.testing.assert_array_equal(f['pulse'], [1, 1, -1, -1])
        np.testing.assert_array_equal(f['difference_bound_mask'], [False, True, True, True])
        np.testing.assert_array_equal(f['final_core_bound_mask'], [False, True, True, False])
        self.assertTrue(np.isnan(f['difference_bounds'][0]).all())
        native = np.array([float.fromhex(x) for x in ('0x1.37b816p+0', '-0x1.066488p+0', '-0x1.28ac12p+0')])
        self.assertTrue((f['difference_bounds'][1:, 0] <= native).all())
        self.assertTrue((f['difference_bounds'][1:, 1] >= native).all())

    def test_each_unavailable_piece_and_unsupported_layout(self):
        w, k = self.fixtures()
        k[0, 29] = False  # trailing sign
        k[1, 6] = False   # mean used for physical band
        k[2, 9] = False   # dominant range bits and a shape bit
        w[3, 5] |= 16     # other positive-pitch layout
        result = gsc_inactive_pulses(w, k)
        self.assertEqual(result['row'].tolist(), [0, 1, 2])
        self.assertFalse(result['pulse'].any())
        self.assertFalse(result['difference_bound_mask'].any())
        changed = w.copy()
        changed[~k] ^= 255
        for key, value in gsc_inactive_pulses(changed, k).items():
            np.testing.assert_array_equal(value, result[key])
        with self.assertRaises(ValueError):
            gsc_inactive_pulses(w, np.ones_like(k))

    def test_sparse_export_with_gaps_and_empty_input(self):
        w, k = self.fixtures()
        words = np.zeros((2, 20, 33), np.uint8)
        known = np.zeros_like(words, bool)
        words[1, 7], known[1, 7] = w[2], k[2]
        with tempfile.TemporaryDirectory() as tmp:
            input_path = Path(tmp) / 'input.npz'
            for populated in (True, False):
                if not populated:
                    known[:] = False
                np.savez(input_path, ticks=[91, 94], direct_octets=words, direct_octet_mask=known)
                output = Path(tmp) / f'{populated}.npz'
                summary = export_gsc_inactive_pulses(input_path, output)
                self.assertEqual(summary['signed_pulses'], int(populated))
                with np.load(output, allow_pickle=False) as z:
                    self.assertEqual(z['ticks'].tolist(), [94] if populated else [])
                    self.assertEqual(z['slots'].tolist(), [7] if populated else [])
                    self.assertEqual(z['center_hz'].tolist(), [3237.5] if populated else [])
                    self.assertEqual(z['difference_bounds'].shape, (int(populated), 2))
                    self.assertIn('DCT-IV', str(z['bounds_units']))
