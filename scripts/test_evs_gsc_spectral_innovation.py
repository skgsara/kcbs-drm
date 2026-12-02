import tempfile
import unittest
from pathlib import Path

import numpy as np

from evs_gsc_spectral_innovation import (
    _admissible_ranks, _range_ranks, _shared_second_projection, export_gsc_spectral_innovation, gsc_spectral_innovation, two_pulse_tables,
)


class GscSpectralInnovationTest(unittest.TestCase):
    def test_two_pulses_and_signed_projection_for_every_native_rank(self):
        code, unit, common = two_pulse_tables()
        np.testing.assert_array_equal(np.abs(code).sum(axis=-1), np.full((2, 256), 2))
        different = code[0] != code[1]
        self.assertTrue((different.sum(axis=1) == 1).all())
        np.testing.assert_array_equal(different.argmax(axis=1), (code[0] != 0).argmax(axis=1))
        self.assertEqual(int(((code[0] != 0) & ~different).any(axis=1).sum()), 240)
        self.assertEqual((code[1, 71, 2], code[1, 71, 8]), (-1, 1))
        for lead in range(2):
            for rank in range(256):
                p = common[lead, rank % 64]
                self.assertAlmostEqual(p @ unit[lead, rank], p @ p, places=12)

    def test_interval_certificate_against_complete_authored_range_streams(self):
        rng = np.random.default_rng(1531)
        words = rng.integers(256, size=(10000, 33), dtype=np.uint8)
        bit = np.unpackbits(words, axis=1)[:, 182:222]
        digits = np.packbits(bit, axis=1).astype(np.int64)
        value = digits[:, :4] @ np.array([1 << 24, 1 << 16, 1 << 8, 1])
        rank0, rem = divmod(value, (1 << 24) - 1)
        rank1 = ((rem << 8) + digits[:, 4]) // ((1 << 24) - 2)
        valid = (rank0 < 256) & (rank1 < 256)
        known = rng.random(words.shape) > 0.15
        known[:, 1::3] = False
        residue, rank, bounds = _range_ranks(words, known)
        k0, k1 = valid & (residue >= 0), valid & (rank >= 0)
        self.assertGreater(k0.sum(), 5000)
        self.assertGreater(k1.sum(), 4000)
        np.testing.assert_array_equal(residue[k0], rank0[k0] % 64)
        np.testing.assert_array_equal(rank[k1], rank1[k1])
        ambiguous = np.flatnonzero(valid & ~k1)
        for i in ambiguous[:1000]:
            candidates = _admissible_ranks(*(int(b[i]) for b in bounds))
            self.assertIn(rank1[i], candidates)
        poisoned = words.copy()
        poisoned[~known] ^= 255
        for a, b in zip((residue, rank), _range_ranks(poisoned, known)):
            np.testing.assert_array_equal(a, b)

    def test_adjacent_rank_projections_vs_every_signed_stock_codeword(self):
        unit = two_pulse_tables()[1]
        for k in range(256):
            candidates = (k, (k + 1) % 256)
            shared = _shared_second_projection(candidates)
            vectors = unit[:, list(candidates)].reshape(-1, 16)
            differences = vectors[1:] - vectors[0]
            expected = vectors[0] - np.linalg.pinv(differences) @ (differences @ vectors[0])
            np.testing.assert_allclose(shared, expected, atol=1e-12)
        words = np.zeros((1, 33), np.uint8)
        known = np.zeros_like(words, bool)
        columns = [0, 5, 23, 24, 26, 27]
        words[0, columns] = [0x68, 0x88, 0, 11, 252, 0]
        known[0, columns] = True
        result = gsc_spectral_innovation(words, known)
        self.assertFalse(result['band1_shape_mask'][0])
        self.assertFalse(result['band1_signed_mask'][0].any())
        self.assertEqual(result['band1_admissible_rank_count'][0], 2)
        self.assertTrue(result['band1_common_mask'][0])
        shared = result['band1_common_unit'][0]
        self.assertAlmostEqual(float(shared @ shared), .25, places=6)
        np.testing.assert_array_equal(np.flatnonzero(shared), [1, 2])

    def test_stock_korean_speech_word_triages_missing_lower_sign_and_allocation(self):
        # Native stock frame 1459 of the public Hyun recording. This fixture contains
        # just the received fields, with a different known sign for each potential lead.
        words = np.zeros((1, 33), np.uint8)
        known = np.zeros_like(words, bool)
        columns = [0, 5, 20, 21, 23, 24, 26, 27, 29]
        words[0, columns] = [105, 140, 209, 187, 30, 220, 149, 232, 217]
        known[0, columns] = True
        full = gsc_spectral_innovation(words, known)
        self.assertEqual(full['first_rank_mod64'][0], 7)
        self.assertTrue(full['band0_signed_mask'][0])
        self.assertEqual(full['band1_rank'][0], 183)
        self.assertEqual(full['band1_signed_pulses'][0, 11], -1)
        self.assertFalse(full['band1_signed_mask'][0, 7])
        expected = np.zeros(16)
        expected[[0, 2, 4, 5, 12]] = [-2**0.5/12, -2**0.5/6, 2**0.5/12, -1/6, 2**0.5/6]
        np.testing.assert_allclose(full['band0_common_unit'][0], expected, atol=1e-7)
        for lost in (20, 21, 29):
            partial = known.copy()
            partial[0, lost] = False
            updated = gsc_spectral_innovation(words, partial)
            self.assertFalse(updated['band0_signed_mask'][0])
            np.testing.assert_array_equal(updated['band1_signed_pulses'], full['band1_signed_pulses'])

    def test_missing_fields_and_sparse_coordinates(self):
        words = np.zeros((2, 20, 33), np.uint8)
        known = np.zeros_like(words, bool)
        # B=71 with a complete interval that certifies the second rank.
        words[1, 11, [0, 5, 23, 24]] = [0x68, 0x88, 1, 29]
        known[1, 11, [0, 5, 23, 24]] = True
        data = gsc_spectral_innovation(words.reshape(-1, 33), known.reshape(-1, 33))
        self.assertEqual(data['band1_rank'].tolist(), [71])
        self.assertEqual(data['band0_signed_mask'].tolist(), [False])
        self.assertFalse(data['band1_signed_mask'][0, 2])
        self.assertEqual(data['band1_signed_pulses'][0, 8], 1)
        self.assertEqual(data['band1_magnitudes'][0, 2], 1)
        with tempfile.TemporaryDirectory() as folder:
            src, dst = Path(folder)/'direct.npz', Path(folder)/'spectral.npz'
            np.savez(src, ticks=[44, 47], direct_octets=words, direct_octet_mask=known)
            summary = export_gsc_spectral_innovation(src, dst)
            self.assertEqual(summary['signed_later_pulses'], 1)
            with np.load(dst) as result:
                self.assertEqual(result['ticks'].tolist(), [47])
                self.assertEqual(result['slots'].tolist(), [11])
                self.assertEqual(result['bin_centers_hz'][24], 612.5)
        known[1, 11, 23] = False
        data = gsc_spectral_innovation(words.reshape(-1, 33), known.reshape(-1, 33))
        self.assertFalse(data['band1_shape_mask'].any())
        self.assertFalse(data['band1_signed_mask'].any())
        known[1, 11, 0] = False
        self.assertEqual(len(gsc_spectral_innovation(words.reshape(-1, 33), known.reshape(-1, 33))['row']), 0)
