"""Check the bit and frame scope of the lattice acoustic predictors."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from filter_model import TOKENS, design, shift_within_mode
from syntax_bounds import public_lattice, norm_bounds


class ScopeTests(unittest.TestCase):
    def test_spectral_predictor_uses_only_lsf_region(self):
        self.assertEqual(set().union(*(set(v) for v in TOKENS)), set(range(16, 32)) | {40})
        rng = np.random.default_rng(1338)
        words = rng.integers(0, 256, (20, 33), np.uint8)
        words[::2, 0] = 0xff
        changed = rng.integers(0, 256, words.shape, np.uint8)
        changed[:, [0, 2, 3]] = words[:, [0, 2, 3]]
        changed[:, 5] = (changed[:, 5] & 127) | (words[:, 5] & 128)
        self.assertEqual((design(words) != design(changed)).nnz, 0)
        change = np.arange(20).reshape(-1, 1)
        order = shift_within_mode(change, words[:, 0]).ravel()
        np.testing.assert_array_equal(words[order, 0], words[:, 0])

    def test_norm_evidence_mask_and_poisoned_placeholders(self):
        root = Path(__file__).resolve().parents[4]
        tables = public_lattice(root / "work/ref/evs/src/c-code/lib_com/rom_com.c")
        rng = np.random.default_rng(685)
        words = rng.integers(0, 256, (50, 33), np.uint8)
        words[:, 0] |= 0xfc
        received = np.broadcast_to(np.arange(33) % 3 != 1, words.shape).copy()
        visible = norm_bounds(words, received, tables)
        changed = np.where(received, words, words ^ 255)
        np.testing.assert_array_equal(visible, norm_bounds(changed, received, tables))
        for j in (2, 3, 5):
            mask = received.copy()
            mask[:, j] = False
            broader = norm_bounds(words, mask, tables)
            self.assertTrue((broader[..., 0] <= visible[..., 0]).all())
            self.assertTrue((broader[..., 1] >= visible[..., 1]).all())
        received[:, 0] = False
        self.assertTrue(np.isnan(norm_bounds(words, received, tables)).all())


if __name__ == "__main__":
    unittest.main()
