import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from kcbs_harmonic_speech import apply_received, synthesize


class HarmonicSpeechTest(unittest.TestCase):
    def test_long_pitch_run_matches_whole_file_and_preserves_gap_silence(self):
        # Independent whole-file overlap-add, spanning two internal phase checkpoints.
        rng = np.random.default_rng(24199)
        x = rng.integers(-7500, 7501, 640 * 149, dtype=np.int16)
        x[136*640:138*640] = 0
        hz = 145 + np.arange(149) % 17 / 2
        hz[134:136] = np.nan
        with TemporaryDirectory() as directory, threadpool_limits(1):
            folder = Path(directory)
            wavfile.write(folder/"input.wav", 32000, x)
            health = synthesize(folder/"input.wav", folder/"result.wav", hz, 3200000009, folder/"temp.raw")
            rate, y = wavfile.read(folder/"result.wav")
            self.assertEqual(rate, 32000)
            self.assertEqual(health["harmonic_words"], 145)
            self.assertEqual(health["gain"], 1.0)
            self.assertEqual(hashlib.sha256(y.tobytes()).hexdigest(),
                             "ec2ecec7546666772c5b736ee1bcc0201ec4d9b15c559af83591d6a94e1c299f")
            np.testing.assert_array_equal(x[134*640:138*640], y[134*640:138*640])
            self.assertFalse((folder/"temp.raw").exists())

    def test_empty_service_needs_no_pitch_archives(self):
        with TemporaryDirectory() as directory:
            apply_received(Path(directory), Path(directory), [])


if __name__ == "__main__":
    unittest.main()
