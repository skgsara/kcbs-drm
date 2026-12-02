from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from evs_generic_pitch import exact_pair_change, export_generic_pitch, generic_pitch_pairs


class GenericPitchTests(unittest.TestCase):
    def test_all_first_two_indices_and_reception_patterns(self):
        first, second = np.indices((1024, 64)).reshape(2, -1)
        words = np.zeros((len(first), 33), np.uint8)
        words[:, 0] = 0x53
        words[:, 6], words[:, 7] = first >> 8, first & 255
        words[:, 12], words[:, 13] = second >> 1, (second & 1) << 7
        words[:, 17], words[:, 18] = 3, 8
        # Integer quarter samples, with the stock reset at indices 847..1023.
        q0 = np.where(first <= 846, 4 * 20 + first, 4 * 64)
        origin = np.clip((q0 + 2) // 4 - 8, 18, 216)
        branch = (4 * origin + second) >= 4 * 50
        for flags in range(16):
            mask = np.ones_like(words, bool)
            mask[:, [6, 7, 12, 13]] = [bool(flags & (1 << i)) for i in range(4)]
            # Map every partial observation to its stock branch(es) across
            # all 65,536 legal input representations, including BER resets.
            first_mask = (768 if flags & 1 else 0) | (255 if flags & 2 else 0)
            second_mask = (62 if flags & 4 else 0) | (1 if flags & 8 else 0)
            group = 64 * (first & first_mask) + (second & second_mask)
            truth = np.zeros((65536, 2), bool)
            truth[group, branch.astype(np.uint8)] = True
            actual = np.isfinite(generic_pitch_pairs(words, mask)[..., 0])
            np.testing.assert_array_equal(actual, truth[group])

    def test_pair_changes_and_missing_late_octets(self):
        words = np.zeros((6, 33), np.uint8)
        words[:, 0] = (0x50, 0x9b, 0x52, 0x51, 0x58, 0x50)
        words[:, 17] = 4  # index 128, periods 52 and 66.
        words[:, 23] = 20 << 2  # sf3 = previous − 8 + 5.
        mask = np.ones_like(words, bool)
        mask[:, 1::3] = False
        mask[2, 23] = mask[3, 18] = mask[5, 0] = False
        pairs = generic_pitch_pairs(words, mask)
        expected = [[52, 49], [66, 63]]
        np.testing.assert_array_equal(pairs[0], expected)
        np.testing.assert_array_equal(pairs[1], expected)
        np.testing.assert_array_equal(pairs[2, :, 0], [52, 66])
        self.assertTrue(np.isnan(pairs[2, :, 1]).all() and np.isnan(pairs[3:]).all())
        np.testing.assert_array_equal(exact_pair_change(pairs), [-3, -3, np.nan, np.nan, np.nan, np.nan])
        np.testing.assert_array_equal(generic_pitch_pairs(np.where(mask, words, np.uint8(255)), mask), pairs)

    def test_sparse_and_empty_outputs(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            words = np.zeros((2, 20, 33), np.uint8)
            mask = np.ones_like(words, bool)
            mask[..., 1::3] = False
            for active in (False, True):
                words[1, 19, 0] = 0x98 if active else 0
                projection, output = root / 'input.npz', root / f'pitch-{active}.npz'
                np.savez(projection, ticks=np.array([90, 94]), direct_octets=words, direct_octet_mask=mask)
                report = export_generic_pitch(projection, output)
                self.assertEqual(report['frames'], int(active))
                with np.load(output, allow_pickle=False) as src:
                    self.assertEqual(src['lag_samples'].shape, (int(active), 2, 2))
                    if active:
                        self.assertEqual((src['ticks'][0], src['slots'][0], src['mode_octets'][0]), (94, 19, 0x98))
                with self.assertRaises(FileExistsError):
                    export_generic_pitch(projection, output)


if __name__ == '__main__':
    unittest.main()
