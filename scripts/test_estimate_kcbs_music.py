"""Native timing, silent gaps and context-independent WAV file splitting for music estimates."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

import numpy as np

import estimate_kcbs_music as music
from project_evs_group import DIRECT_COLUMNS


class MusicPlayback(unittest.TestCase):
    def test_observed_runs_keep_context_across_wav_and_chunk_cuts(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            words = np.full((2, 20, 33), 91, np.uint8)
            words[:, :, ~DIRECT_COLUMNS] = 255
            masks = np.zeros_like(words, dtype=bool)
            masks[0, 2:12] = DIRECT_COLUMNS
            masks[0, 6, 2] = False
            masks[1, 1:2] = DIRECT_COLUMNS
            path = root / "direct.npz"
            np.savez(path, ticks=np.array([10, 4000]), direct_octets=words, direct_octet_mask=masks)
            calls = []

            def chunks(w, coords, model):
                self.assertTrue((w[:, ~DIRECT_COLUMNS] == 0).all())
                self.assertTrue((w[:, DIRECT_COLUMNS] == 91).all())
                calls.append(coords.tolist())
                for q in range(0, len(w), 3):
                    values = (coords[q:q+3] % 30000).astype("<i2")
                    yield np.repeat(values[:, None], 640, axis=1)

            with patch.object(music, "MAX_FILE_WORDS", 5):
                info = music.render(path, root / "out", {}, chunks, "sample")
            self.assertEqual(calls, [[202, 203, 204, 205], [207, 208, 209, 210, 211], [80001]])
            self.assertEqual(info["received_slots"], 10)
            self.assertEqual(len(info["files"]), 3)
            for item, expected in zip(info["files"], [[202,203,204,205],[207,208,209,210,211],[20001]], strict=True):
                with wave.open(str(root / "out" / item["file"])) as dest:
                    pcm = np.frombuffer(dest.readframes(dest.getnframes()), "<i2").reshape(-1, 640)
                np.testing.assert_array_equal(pcm[:, 0], expected)
                self.assertEqual(item["timeline_slots"], len(expected))
            self.assertEqual(info["silence_samples"], 0)

    def test_gaps_and_file_boundary_do_not_reset_a_continuous_run(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "direct.npz"
            grid = np.zeros((1, 20, 33), dtype=np.uint8)
            mask = np.zeros_like(grid, dtype=bool)
            mask[0, 1:12] = DIRECT_COLUMNS
            mask[0, 3, 0] = False
            np.savez(path, ticks=[2], direct_octets=grid, direct_octet_mask=mask)
            starts = []

            def chunks(words, coords, model):
                starts.append(int(coords[0]))
                yield np.full((len(words), 640), 32767, dtype="<i2")

            with patch.object(music, "MAX_FILE_WORDS", 6):
                info = music.render(path, root / "out", {}, chunks, "sample")
            self.assertEqual(starts, [41, 44])
            self.assertEqual(info["estimated_samples"], 10 * 640)
            self.assertEqual(info["silence_samples"], 640)
            self.assertEqual(info["pcm_rail_samples"], 10 * 640)
            one, two = info["files"]
            self.assertEqual(one["received_ranges"], [[0,2],[3,3]])
            self.assertEqual(two["received_ranges"], [[0,5]])
            with wave.open(str(root / "out" / one["file"])) as src:
                self.assertEqual(src.getframerate(), 32000)
                pcm = np.frombuffer(src.readframes(src.getnframes()), "<i2").reshape(6,640)
                self.assertTrue(np.all(pcm[2] == 0))
                self.assertTrue(np.all(pcm[[0,1,3,4,5]] == 32767))

    def test_empty_projection(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "direct.npz"
            grid = np.empty((0, 20, 33), dtype=np.uint8)
            np.savez(path, ticks=np.empty(0, np.int64), direct_octets=grid, direct_octet_mask=grid.astype(bool))
            info = music.render(path, root / "out", None, None, "sample")
            self.assertEqual(info["files"], [])
            self.assertEqual(info["status"], "no_complete_direct_projections")


if __name__ == "__main__":
    unittest.main()
