"""Verify independent native coordinates, exact zeros and signed sample masks in transition exports."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from evs_transition_innovation import transition_innovation
from project_evs_group import DIRECT_COLUMNS
from received_transition_innovation import export_transition_innovation


class TransitionArchive(unittest.TestCase):
    def test_sparse_mask_and_positions(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            rng = np.random.default_rng(278)
            words = rng.integers(0, 256, (2,20,33), dtype=np.uint8)
            words[:,:,0] = 0x62
            mask = np.zeros_like(words, dtype=bool)
            mask[0,3] = mask[1,17] = mask[1,18] = DIRECT_COLUMNS
            mask[1,17,8:11] = False
            words[1,17,0] = 0x61
            words[1,18,0] = 0x50
            path = folder / 'slots.npz'
            np.savez(path, ticks=[7,25], direct_octets=words, direct_octet_mask=mask)
            out = folder / 'transitions.npz'
            result = export_transition_innovation(path, out)
            self.assertEqual(result['observed_transition_words'], 2)
            selected = words[[0,1], [3,17]].copy()
            full_mask = mask[[0,1], [3,17]]
            selected[~full_mask] = 0
            samples, known = transition_innovation(selected, full_mask)
            with np.load(out, allow_pickle=False) as z:
                np.testing.assert_array_equal(z['ticks'], [7,25])
                np.testing.assert_array_equal(z['slots'], [3,17])
                np.testing.assert_array_equal(z['mode_octets'], [0x62,0x61])
                np.testing.assert_array_equal(z['samples'], samples)
                np.testing.assert_array_equal(np.unpackbits(z['known_samples_packed'], axis=-1, bitorder='big'), known)
            self.assertGreater(result['exact_nonzero_samples'], 0)
            self.assertGreater(result['exact_samples'], result['exact_nonzero_samples'])
            self.assertFalse(samples[~known].any())

    def test_empty_projection(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            w = np.zeros((0,20,33), dtype=np.uint8)
            np.savez(folder / 'p.npz', ticks=np.empty(0,np.int64), direct_octets=w, direct_octet_mask=w.astype(bool))
            r = export_transition_innovation(folder / 'p.npz', folder / 'out.npz')
            self.assertEqual((r['observed_transition_words'], r['exact_samples']), (0, 0))
            with np.load(folder / 'out.npz', allow_pickle=False) as z:
                self.assertEqual(z['samples'].shape, (0,4,64))
                self.assertEqual(z['known_samples_packed'].shape, (0,4,8))
