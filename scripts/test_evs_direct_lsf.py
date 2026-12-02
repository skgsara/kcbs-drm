import unittest

import numpy as np

from evs_direct_lsf import midpoint_lsf_weights


class MidpointLsfTests(unittest.TestCase):
    def test_observed_modes_and_complete_indices(self):
        words = np.zeros((3, 32, 33), dtype=np.uint8)
        words[:, :, 0] = np.array([0x53, 0x99, 0x58])[:, None]
        words[:, :, 5] = np.arange(32, dtype=np.uint8) | 0xe0
        mask = np.zeros_like(words, bool)
        mask[..., [0, 5]] = True
        index, weights = midpoint_lsf_weights(words, mask)
        np.testing.assert_array_equal(index[0], np.arange(32))
        np.testing.assert_array_equal(index[0], index[1])
        np.testing.assert_array_equal(weights[0], weights[1])
        np.testing.assert_array_equal(index[2], np.arange(32)//2)
        self.assertEqual(weights.shape, (3, 32, 16))
        self.assertEqual(weights.dtype, np.float32)
        self.assertTrue(np.isfinite(weights).all())
        # An extrapolating coefficient must survive unchanged.
        self.assertEqual(weights[0, 1, -1], np.float32(-0.5701))
        self.assertEqual(weights[2, 0, -1], np.float32(1.4353))

    def test_unknown_index_or_selector_and_other_modes(self):
        words = np.zeros((5, 33), np.uint8)
        words[:, 0] = [0x50, 0x58, 0x68, 0x74, 0xff]
        known = np.ones_like(words, bool)
        known[0, 0] = False
        known[1, 5] = False
        index, weights = midpoint_lsf_weights(words, known)
        self.assertTrue((index == -1).all())
        self.assertTrue(np.isnan(weights).all())
