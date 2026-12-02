"""Counter placement, unknown-octet isolation and PCM delivery of IQ-only estimates."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

import numpy as np

from estimate_kcbs_speech import DIRECT, observed, render, write_run


class EstimatedSpeech(unittest.TestCase):
    def test_missing_slots_stay_silent_and_counter_jump_starts_a_new_file(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            words = np.full((3, 20, 33), 7, dtype=np.uint8)
            mask = np.zeros_like(words, dtype=bool)
            mask[0, 18:] = DIRECT
            mask[1, 1:3] = DIRECT
            mask[2, :1] = DIRECT
            mask[1, 0] = DIRECT
            mask[1, 0, 2] = False
            path = root / 'p.npz'
            np.savez(path, ticks=np.array([10, 11, 4000]), direct_octets=words, direct_octet_mask=mask)
            def predict(rows, model):
                self.assertTrue((rows[:, ~DIRECT] == 0).all())
                self.assertTrue((rows[:, DIRECT] == 7).all())
                return np.full(len(rows) * 640, 16384.), {'gain': 2.}
            out = root / 'estimate'
            info = render(path, out, predict)
            self.assertEqual((info['received_slots'], info['silence_samples'], info['saturated_samples']), (5, 640, 3200))
            a, b = info['files']
            self.assertEqual((a['first_native_tick'], a['first_slot'], a['received_ranges']), (10, 18, [[0, 2], [3, 2]]))
            self.assertEqual((b['first_native_tick'], b['first_slot'], b['received_ranges']), (4000, 0, [[0, 1]]))
            with wave.open(str(out / a['file'])) as reader:
                samples = np.frombuffer(reader.readframes(3200), dtype='<i2')
                self.assertEqual(reader.getframerate(), 32000)
            np.testing.assert_array_equal(samples.reshape(5, 640)[:, 0], [32767, 32767, 0, 32767, 32767])

    def test_empty_projection_and_unexpected_direct_column(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            w = np.zeros((1, 20, 33), dtype=np.uint8)
            path = root / 'p.npz'
            np.savez(path, ticks=[2], direct_octets=w, direct_octet_mask=w.astype(bool))
            self.assertEqual(render(path, root / 'out', None)['files'], [])
            w[0, 0, 1] = 1
            np.savez(path, ticks=[2], direct_octets=w, direct_octet_mask=w.astype(bool))
            with self.assertRaises(ValueError):
                observed(path)

    def test_long_run_chunk_overlap_preserves_every_output_sample(self):
        class Counts:
            size = 0
            def writeframesraw(self, data):
                self.size += len(data)
        counter = Counts()
        sizes = []
        def predict(words, model):
            sizes.append(len(words))
            n = len(words) * 640
            return np.zeros(n, dtype=np.float32), {'gain': 1}
        write_run(counter, np.zeros((6101, 33), np.uint8), predict)
        self.assertEqual(sizes, [6050, 151])
        self.assertEqual(counter.size, 2 * 640 * 6101)
