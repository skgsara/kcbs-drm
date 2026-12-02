"""Check the experimental direct music profile on made-up native words."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import wave

import numpy as np

import estimate_kcbs_music as playback
import kcbs_music_refinement as refine
import kcbs_music_waveform as baseline


class RefinedMusic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = baseline.load_model(), refine.load_model()

    def test_feature_blocks_keep_whole_run_history_and_missing_fields(self):
        n = 189
        rng = np.random.default_rng(33)
        words = rng.integers(0, 256, (n, 33), dtype=np.uint8)
        words[:, 0] = np.resize([0x60, 0x98, 0xff, 0xf9, 0x18, 0x41, 0xfe], n)
        def collect(width):
            batches = list(refine.feature_blocks(words, width))
            return np.concatenate([c.toarray() for c, _ in batches]), np.concatenate([d for _, d in batches])
        categories, dense = collect(1000)
        other_categories, other_dense = collect(31)
        np.testing.assert_array_equal(categories, other_categories)
        np.testing.assert_array_equal(dense, other_dense)

    def test_hidden_filler_and_chunk_partition(self):
        rng = np.random.default_rng(917)
        n = 90
        data = rng.integers(0, 256, (n, 33), dtype=np.uint8)
        coords = np.arange(2631293400, 2631293400 + n, dtype=np.int64)
        a = np.concatenate(list(refine.iter_run(data, coords, self.models)))
        data[:, ~refine.VISIBLE] ^= 255
        b = np.concatenate(list(refine.iter_run(data, coords, self.models, max_block_frames=19)))
        np.testing.assert_array_equal(a, b)
        self.assertEqual(a.shape, (90, 640))
        self.assertGreater(np.count_nonzero(a), 0)
        self.assertFalse(np.array_equal(a, baseline.estimate_run(data, coords, self.models[0])))

    def test_short_silence_long_gap_and_finite_edges(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            grid = np.random.default_rng(177).integers(0, 256, (2, 20, 33), dtype=np.uint8)
            mask = np.zeros_like(grid, dtype=bool)
            for tick, start, stop in ((0, 2, 5), (0, 7, 9), (1, 1, 2)):
                mask[tick, start:stop] = refine.VISIBLE
            projection = root / "direct.npz"
            np.savez(projection, ticks=[10, 4000], direct_octets=grid, direct_octet_mask=mask)
            report = playback.render(projection, root / "out", self.models, refine.iter_run,
                                     baseline.MODEL_SHA256, refinement_sha256=refine.MODEL_SHA256)
            self.assertEqual(report["silence_samples"], 2 * 640)
            self.assertEqual(report["estimated_samples"], 6 * 640)
            one, two = report["files"]
            self.assertEqual(one["received_ranges"], [[0, 3], [5, 2]])
            self.assertEqual(two["received_ranges"], [[0, 1]])
            for item, segments in ((one, [(0, 2, 5, 202), (0, 7, 9, 207)]), (two, [(1, 1, 2, 80001)])):
                start_word = item["first_native_tick"] * 20 + item["first_slot"]
                expected = np.zeros((item["timeline_slots"], 640), dtype="<i2")
                for i, lo, hi, word in segments:
                    coords = np.arange(word, word + hi - lo, dtype=np.int64)
                    expected[coords - start_word] = np.concatenate(list(refine.iter_run(grid[i, lo:hi], coords, self.models)))
                with wave.open(str(root / "out" / item["file"])) as wav:
                    self.assertEqual(wav.readframes(wav.getnframes()), expected.tobytes())

    def test_empty_singleton_and_native_gap(self):
        words = np.zeros((2, 33), dtype=np.uint8)
        coords = np.array([11, 13], dtype=np.int64)
        self.assertEqual(list(refine.iter_run(words[:0], coords[:0], self.models)), [])
        self.assertEqual(next(refine.iter_run(words[:1], coords[:1], self.models)).shape, (1, 640))
        with self.assertRaisesRegex(ValueError, "contiguous"):
            list(refine.iter_run(words, coords, self.models))


if __name__ == "__main__":
    unittest.main()
