from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

import numpy as np

from evs_direct_gsc_inactive_band6 import _candidate_ranks, _magnitudes, export_gsc_inactive_band6, gsc_inactive_band6


class InactiveBandSixTest(unittest.TestCase):
    def test_stock_codebook_magnitudes(self):
        # Both lead signs of the complete, independently enumerated TS 26.443 codebook.
        for k, digest in ((2, '24ce3d125ff16fc5522f6b67b6c357cd1265ab91a986c6c915203b9785b203bd'),
                          (3, '004b57d3f2b1ddfe626b3a454a76e0509e938f97efc5378ab8302c5698f023f3')):
            self.assertEqual(sha256(_magnitudes(16, k).tobytes()).hexdigest(), digest)

    def test_range_boundaries_and_error_rank(self):
        # Last admissible second symbol, its successor, first cell overflow, and
        # first rank overflow. These exact stock outcomes need both error paths.
        for start, step, high, size, raw in ((74, 1560671, 170, 2736, 4), (98, 1048575, 255, 256, 0)):
            codes = np.array([step * high, step * (high+1), 16 * 268435455 - 1, 16 * 268435455])
            bits = np.zeros((len(codes), 264), np.uint8)
            bits[:, start:start+32] = (codes[:, None] >> np.arange(31, -1, -1)) & 1
            words = np.packbits(bits, axis=1)
            words[:, 28] = 255
            ranks = _candidate_ranks(words, np.ones_like(words, bool), start)
            self.assertEqual([r.tolist() for r in ranks], [[size-1], [0], [0], [0]])

    def test_direct_only_empty_and_masked(self):
        words = np.zeros((5, 33), np.uint8)
        words[:, 0] = 0x74
        words[:, 5] = [0, 3, 3, 16+4, 0]
        known = np.tile(np.arange(33)%3 != 1, (len(words), 1))
        known[2, 0] = False
        known[4] = False
        known[4, [0, 5]] = True
        fields = gsc_inactive_band6(words, known)
        self.assertEqual(fields["row"].tolist(), [0, 1, 4])
        self.assertEqual(fields["k"].tolist(), [3, 2, 3])
        self.assertEqual(fields["rank_count"].tolist(), [688, 64, 2736])
        np.testing.assert_array_equal(fields["first_bounds"], [[0, 1], [0, 2], [0, 15]])
        np.testing.assert_array_equal(fields["occupied_interval"], [[0, 2], [0, 3], [0, 16]])
        np.testing.assert_allclose(fields["profile"].sum(axis=1), 1, rtol=1e-6)
        np.testing.assert_allclose(fields["profile"][-1], 1/16)
        words[~known] ^= 255
        for key, result in gsc_inactive_band6(words, known).items():
            np.testing.assert_array_equal(result, fields[key])
        with self.assertRaises(ValueError):
            gsc_inactive_band6(words, np.ones_like(known))

    def test_sparse_archive_timing_and_empty_shape(self):
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder)/'direct.npz'
            dest = Path(folder)/'group.npz'
            w = np.zeros((2, 20, 33), np.uint8)
            k = np.zeros_like(w, bool)
            w[1, 2, 0] = 0x74
            k[1, 2, [0, 5]] = True
            np.savez(src, ticks=[10, 12], direct_octets=w, direct_octet_mask=k)
            report = export_gsc_inactive_band6(src, dest)
            self.assertEqual(report["layout_slots"], 1)
            self.assertEqual(report["slots_with_nonuniform_profile"], 0)
            with np.load(dest, allow_pickle=False) as z:
                self.assertEqual(z['ticks'].tolist(), [12])
                self.assertEqual(z['slots'].tolist(), [2])
                self.assertEqual(z['bin_centers_hz'][[0, -1]].tolist(), [2412.5, 2787.5])
            with self.assertRaises(FileExistsError):
                export_gsc_inactive_band6(src, dest)
            np.savez(src, ticks=[], direct_octets=w[:0], direct_octet_mask=k[:0])
            dest = Path(folder)/'empty.npz'
            self.assertEqual(export_gsc_inactive_band6(src, dest)["layout_slots"], 0)
            with np.load(dest) as z:
                self.assertEqual(z['profile'].shape, (0, 16))
                self.assertEqual(z['occupied_interval'].shape, (0, 2))
