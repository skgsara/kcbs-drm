import unittest

import numpy as np

from estimate import lattice_statistics, regular_statistics, stabilize


class IntervalTests(unittest.TestCase):
    def test_block_ranges_and_reserved_boundary(self):
        rng = np.random.default_rng(443)
        book = rng.integers(-9, 20, (1127, 8)).astype(np.float32)
        pairs = [(0, 0), (0, 255), (5, 254), (123, 954), (256, 768),
                 (790, 1126), (790, 1166), (1127, 3000), (229, 256)]
        low, high = np.array(pairs).T
        actual = lattice_statistics(book, low, high)
        for j, (l, h) in enumerate(pairs):
            allowed = book[l:h + 1]
            if not len(allowed):
                np.testing.assert_array_equal(actual[j], 0)
                continue
            lo, hi = allowed.min(axis=0), allowed.max(axis=0)
            if h >= len(book):
                lo, hi = np.minimum(lo, 0), np.maximum(hi, 0)
            np.testing.assert_allclose(actual[j], [lo, allowed.mean(axis=0, dtype=float), hi])

    def test_partially_carried_regular_prefix(self):
        book = np.arange(32*16).reshape(32, 16)
        words = np.zeros((4, 33), np.uint8)
        words[:, 0] = range(4)
        words[:, 1] = 255
        mask = np.zeros_like(words, bool)
        mask[:, 0] = True
        actual = regular_statistics(words, mask, 6, book)
        for j in range(4):
            allowed = book[8*j:8*j+8]
            np.testing.assert_equal(actual[j], [allowed[0], allowed.mean(axis=0), allowed[-1]])
        words[:, 1] = 0
        np.testing.assert_equal(regular_statistics(words, mask, 6, book), actual)

    def test_minimum_separation_preserves_componentwise_bounds(self):
        rng = np.random.default_rng(443)
        low = rng.uniform(-500, 7200, (4096,16))
        high = low + rng.uniform(0, 1500, low.shape)
        middle = low + rng.random(low.shape)*(high-low)
        a, b, c = map(stabilize, (low, middle, high))
        self.assertTrue(np.all((a <= b) & (b <= c)))
        self.assertTrue(np.all(np.diff(b,axis=1) >= 70-1.e-9))
        self.assertTrue(np.all((b >= 70) & (b <= 6330)))


if __name__ == '__main__':
    unittest.main()
