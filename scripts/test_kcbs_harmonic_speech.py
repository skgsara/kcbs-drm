import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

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

    def test_unpitched_source_needs_no_scratch_even_in_place(self):
        samples = np.tile(np.array([-32768, -1, 0, 1, 32767], dtype=np.int16), 128)
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "native.wav"
            wavfile.write(source, 32000, samples)
            # No scratch stream may be opened for this all-unpitched case.
            missing_parent = folder / "does-not-exist" / "unused.raw"
            health = synthesize(source, source, np.array([np.nan]), 1, missing_parent)
            _, actual = wavfile.read(source)
        self.assertEqual(health, dict(harmonic_words=0, gain=31456 / 32768,
                                      maximum_signed_magnitude=31456))
        np.testing.assert_array_equal(actual, np.rint(samples * health["gain"]).astype(np.int16))

    def test_scratch_contains_only_eligible_words_and_is_removed_on_write_failure(self):
        with TemporaryDirectory() as directory, threadpool_limits(1):
            folder = Path(directory)
            source, dest, scratch = (folder / n for n in ["source.wav", "dest.wav", "pitch.raw"])
            samples = np.arange(6 * 640, dtype=np.int16)
            samples[2*640:3*640] = 0
            wavfile.write(source, 32000, samples)
            pitch = np.array([np.nan, 125., 126., 127., np.nan, 128.])
            real_open = wave.open
            def check_scratch(*args, **kwargs):
                self.assertEqual(scratch.stat().st_size, 3 * 640 * 8)
                return real_open(*args, **kwargs)
            with patch("kcbs_harmonic_speech.wave.open", side_effect=check_scratch):
                health = synthesize(source, dest, pitch, 5, scratch)
            self.assertEqual(health["harmonic_words"], 3)
            self.assertFalse(scratch.exists())
            with patch("kcbs_harmonic_speech.wave.open", side_effect=OSError("output unavailable")):
                with self.assertRaisesRegex(OSError, "output unavailable"):
                    synthesize(source, dest, pitch, 5, scratch)
            self.assertFalse(scratch.exists())

    def test_empty_service_needs_no_pitch_archives(self):
        with TemporaryDirectory() as directory:
            apply_received(Path(directory), Path(directory), [])


if __name__ == "__main__":
    unittest.main()
