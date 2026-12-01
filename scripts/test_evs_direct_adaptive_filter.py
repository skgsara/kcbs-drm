import unittest

import numpy as np

from evs_direct_adaptive_filter import adaptive_excitation_filter


class AdaptiveFilterTests(unittest.TestCase):
    def test_all_selectors_and_word_layouts(self):
        for family, positions, expected_direct in (
            (0x50, (64, 105, 149, 190), (True, False, True, True)),
            (0x98, (64, 105, 149, 190), (True, False, True, True)),
            (0x58, (62, 102, 150, 190), (False, True, True, True)),
        ):
            words = np.zeros((4, 16, 33), np.uint8)
            words[..., 0] = (family + np.arange(4))[:, None]
            expected = ((np.arange(16)[:, None] >> np.arange(4)) & 1).astype('i1')
            for i, bit in enumerate(positions):
                words[..., bit // 8] |= (expected[:, i] << (7-bit%8)).astype('u1')
            mask = np.ones(words.shape, bool)
            np.testing.assert_array_equal(adaptive_excitation_filter(words, mask),
                                          np.broadcast_to(expected, (4, 16, 4)))
            for i, bit in enumerate(positions):
                independent = mask.copy()
                independent[..., bit//8] = False
                want = expected.copy()
                want[:, i] = -1
                np.testing.assert_array_equal(adaptive_excitation_filter(words, independent),
                                              np.broadcast_to(want, (4, 16, 4)))
            mask[..., 1::3] = False
            direct = adaptive_excitation_filter(words, mask)
            words[~mask] ^= np.uint8(255)
            np.testing.assert_array_equal(direct, adaptive_excitation_filter(words, mask))
            expected[:, np.logical_not(expected_direct)] = -1
            np.testing.assert_array_equal(direct, np.broadcast_to(expected, (4, 16, 4)))

    def test_mode_required_including_scalar_word(self):
        word = np.full(33, 255, np.uint8)
        mask = np.ones(33, bool)
        no_fields = np.full(4, -1)
        np.testing.assert_array_equal(adaptive_excitation_filter(word, mask), no_fields)
        word[0] = 0x58
        np.testing.assert_array_equal(adaptive_excitation_filter(word, mask), np.ones(4))
        mask[0] = False
        np.testing.assert_array_equal(adaptive_excitation_filter(word, mask), no_fields)


if __name__ == '__main__':
    unittest.main()
