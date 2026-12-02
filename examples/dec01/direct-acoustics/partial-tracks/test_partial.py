"""Verify partial pulse observations against the complete public 1- and 2-pulse codebooks."""
from itertools import product
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_partial_pulses import _CONSENSUS, _UNKNOWN, partial_fixed_codebook_pulses
from evs_direct_pulses import fixed_codebook_pulses


def stock_track(rank, pulses):
    """TS 26.443 D_ACELP_decode_arithtrack, specialized to track length 16."""
    values = np.zeros(16, np.int8)
    for sample in reversed(range(16)):
        while pulses:
            # Entries of the stock pulsestostates table for one or two pulses.
            threshold = 2 * sample if pulses == 1 else 2 * sample * sample
            if rank < threshold:
                break
            rank -= threshold
            if values[sample] != 0:
                values[sample] += np.sign(values[sample])
            else:
                values[sample] = -1 if rank & 1 else 1
                rank >>= 1
            pulses -= 1
    assert rank == 0 and pulses == 0
    return values


PUBLIC = {width: np.stack([stock_track(i, pulses) for i in range(1 << width)])
          for width, pulses in ((5, 1), (9, 2))}
RANKS = {width: np.arange(1 << width) for width in PUBLIC}


def public_observations(width, rank_bits, bit_mask):
    compatible = PUBLIC[width][(RANKS[width] & bit_mask) == (rank_bits & bit_mask)]
    known = np.all(compatible == compatible[0], axis=0)
    return compatible[0], known


def track_fields(word, start, length):
    """Unpack transmitted 16-bit chunks of the public subframe codebook field."""
    bits = np.unpackbits(word)[start:start + length]
    chunks = [int("".join(map(str, bits[i:i + 16])), 2) for i in range(0, length, 16)]
    if length == 28:
        index = chunks[0] | (chunks[1] << 16)
        return (index >> 19, (index >> 10) & 511, (index >> 5) & 31, index & 31)
    low = (chunks[0] >> 8, chunks[0] & 255, chunks[1] >> 8, chunks[1] & 255)
    return tuple(v | (((chunks[2] >> (3 - track)) & 1) << 8) for track, v in enumerate(low))


def reference_word(word, mask):
    values = np.zeros((4, 64), np.int8)
    known = np.zeros((4, 64), bool)
    if not mask[0]:
        return values, known
    header = int(word[0]) & 0xfc
    if header == 0x50:
        layouts = ((65, 28), (106, 28), (150, 28), (191, 36))
    elif header == 0x58:
        layouts = ((63, 28), (103, 36), (151, 28), (191, 36))
    else:
        return values, known
    for sf, (start, size) in enumerate(layouts):
        ranks = track_fields(word, start, size)
        observed_bits = track_fields(mask.astype(np.uint8) * 255, start, size)
        for track, (rank, observed) in enumerate(zip(ranks, observed_bits)):
            width = 9 if size == 36 or track < 2 else 5
            sample, available = public_observations(width, rank, observed)
            values[sf, track::4] = np.where(available, sample, 0)
            known[sf, track::4] = available
    return values, known


class PartialPulseTests(unittest.TestCase):
    def test_every_partial_public_rank(self):
        self.assertEqual(int(_UNKNOWN), -128)
        for width in (5, 9):
            expected = np.full((3 ** width, 16), -128, dtype=np.int8)
            for code, digits in enumerate(product((0, 1, 2), repeat=width)):
                rank = 0
                mask = 0
                for d in digits:
                    rank = (rank << 1) | int(d == 1)
                    mask = (mask << 1) | int(d != 2)
                samples, known = public_observations(width, rank, mask)
                expected[code, known] = samples[known]
            self.assertEqual(_CONSENSUS[width].dtype, np.int8)
            np.testing.assert_array_equal(_CONSENSUS[width], expected)

    def test_word_dispatch_and_withheld_octets(self):
        rng = np.random.default_rng(12943)
        words = rng.integers(256, size=(2, 6, 33), dtype=np.uint8)
        words[..., 0] = np.array([[0x50, 0x51, 0x52, 0x53, 0x45, 0xf8],
                                 [0x58, 0x59, 0x5a, 0x5b, 0x60, 0x4f]])
        mask = rng.integers(2, size=words.shape).astype(bool)
        mask[..., 0] = True
        mask[0, 0, :] = True
        mask[1, 0, :] = True
        mask[1, 1, 0] = False
        mask[0, 1, :] = np.arange(33) % 3 != 1
        mask[0, 2, :] = False
        mask[0, 2, 0] = True
        samples, known = partial_fixed_codebook_pulses(words, mask)
        self.assertEqual(samples.shape, (2, 6, 4, 64))
        self.assertEqual(known.shape, samples.shape)
        self.assertEqual(samples.dtype, np.int8)
        self.assertEqual(known.dtype, np.bool_)
        for coord in np.ndindex(words.shape[:-1]):
            expected, observed = reference_word(words[coord], mask[coord])
            np.testing.assert_array_equal(samples[coord], expected)
            np.testing.assert_array_equal(known[coord], observed)
        old_samples, full_tracks = fixed_codebook_pulses(words, mask)
        previous = np.tile(full_tracks, (1, 1, 1, 16))
        self.assertTrue(np.all(known[previous]))
        np.testing.assert_array_equal(samples[previous], old_samples[previous])
        self.assertTrue(np.any(known & ~previous))
        other = words.copy()
        other[~mask] ^= np.uint8(255)
        other_samples, other_known = partial_fixed_codebook_pulses(other, mask)
        np.testing.assert_array_equal(other_samples, samples)
        np.testing.assert_array_equal(other_known, known)

    def test_scalar_and_empty_shapes(self):
        for shape in ((33,), (0, 33), (2, 0, 33)):
            words = np.zeros(shape, np.uint8)
            samples, known = partial_fixed_codebook_pulses(words, np.zeros(shape, bool))
            self.assertEqual(samples.shape, (*shape[:-1], 4, 64))
            self.assertEqual(known.shape, samples.shape)
            self.assertFalse(samples.any() or known.any())

    def test_withholding_one_more_octet_preserves_shared_values(self):
        rng = np.random.default_rng(4428)
        words = rng.integers(256, size=(32, 33), dtype=np.uint8)
        words[:, 0] = np.resize([0x50, 0x51, 0x5a, 0x5b], len(words))
        received = np.broadcast_to(np.arange(33) % 3 != 1, words.shape).copy()
        baseline, available = partial_fixed_codebook_pulses(words, received)
        for octet in np.flatnonzero(received[0]):
            narrower = received.copy()
            narrower[:, octet] = False
            values, known = partial_fixed_codebook_pulses(words, narrower)
            self.assertFalse((known & ~available).any())
            np.testing.assert_array_equal(values[known], baseline[known])

    def test_invalid_observation_shape_and_dtype(self):
        for words, mask in ((np.zeros(32, np.uint8), np.ones(32, bool)),
                            (np.zeros(33, float), np.ones(33, bool)),
                            (np.zeros(33, np.uint8), np.ones((1, 33), bool)),
                            (np.zeros(33, np.uint8), np.ones(33, np.uint8))):
            with self.assertRaises(ValueError):
                partial_fixed_codebook_pulses(words, mask)


if __name__ == "__main__":
    unittest.main()
