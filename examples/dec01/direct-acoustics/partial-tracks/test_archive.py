"""Verify receiver archive compatibility and standalone partial-sample evidence."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_partial_pulses import partial_fixed_codebook_pulses
from evs_direct_pulses import fixed_codebook_pulses
from received_innovation import export_innovation
from receiver_acelp_layout import core_field_words


class InnovationArchive(unittest.TestCase):
    def check_export(self, words, mask, ticks):
        direct = core_field_words(words, mask)
        old, tracks = fixed_codebook_pulses(direct, mask)
        values, exact = partial_fixed_codebook_pulses(direct, mask)
        r, s = np.nonzero(tracks.any(axis=(-2, -1)))
        extra = exact & ~np.tile(tracks, (1, 1, 1, 16))
        er, es = np.nonzero(extra.any(axis=(-2, -1)))
        with TemporaryDirectory() as tmp:
            inputs, out = Path(tmp) / "projection.npz", Path(tmp) / "innovation.npz"
            np.savez(inputs, ticks=ticks, direct_octets=words, direct_octet_mask=mask)
            report = export_innovation(inputs, out)
            with np.load(out, allow_pickle=False) as z:
                expected = {
                    "ticks": ticks[r], "slots": s.astype(np.uint8), "mode_octets": words[r, s, 0],
                    "pulses": old[r, s], "known_tracks": tracks[r, s], "partial_ticks": ticks[er],
                    "partial_slots": es.astype(np.uint8), "partial_mode_octets": words[er, es, 0],
                    "partial_known_samples_packed": np.packbits(extra[er, es], axis=-1, bitorder="big"),
                }
                physical = np.where(extra[er, es], values[er, es], 0)
                nz = np.flatnonzero(physical)
                expected["partial_nonzero_flat_indices"] = nz.astype(np.uint64)
                expected["partial_nonzero_values"] = physical.ravel()[nz]
                for name, array in expected.items():
                    observed = z[name]
                    self.assertEqual(observed.dtype, array.dtype, name)
                    self.assertEqual(observed.shape, array.shape, name)
                    self.assertEqual(observed.tobytes(), array.tobytes(), name)
        self.assertEqual(report["partial_nonzero_samples"], len(nz))
        self.assertEqual(report["partial_exact_samples"], int(extra.sum()))
        return tracks, extra, physical

    def test_mixed_evidence_and_partial_only_slot(self):
        rng = np.random.default_rng(3915)
        words = rng.integers(256, size=(3, 20, 33), dtype=np.uint8)
        words[..., 0] = np.resize([0x50, 0x58, 0x98, 0x20], (3, 20))
        mask = np.ones(words.shape, bool)
        mask[..., 1::3] = False
        mask[1, 1, 0] = False
        words[0, 0] = 0
        words[0, 0, 0] = 0x98
        mask[0, 0] = False
        mask[0, 0, [0, 9]] = True
        tracks, extra, physical = self.check_export(words, mask, np.array([3, 7, 12], np.int64))
        self.assertFalse(tracks[0, 0].any())
        self.assertEqual(extra[0, 0].sum(), 29)
        self.assertFalse(extra[0, 3].any())
        self.assertFalse(extra[1, 1].any())
        self.assertTrue(np.any(physical < 0))
        self.assertTrue(np.any(physical > 0))

    def test_empty_and_no_evidence(self):
        for n in (0, 2):
            words = np.zeros((n, 20, 33), np.uint8)
            self.check_export(words, np.zeros(words.shape, bool), np.arange(n, dtype=np.int64))


if __name__ == "__main__":
    unittest.main()
