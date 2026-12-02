"""Test RF line selection and check the whole-file research method across block boundaries."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

from drm_narrow_lines import subtract, survey
from track_drm_pilots import derotate, pilot_offsets


ROOT = Path(__file__).resolve().parents[1]


class NarrowLineTests(unittest.TestCase):
    def test_whole_wave_48k_subtraction_on_uneven_final_block(self):
        rate = 48000
        frames = 32 * rate + 47
        time = np.arange(frames) / rate
        rng = np.random.default_rng(1742)
        signal = .02 * (rng.normal(size=frames) + 1j * rng.normal(size=frames))
        for hz in (750, 1500, 1428.875, -903.25):
            signal += .075 * np.exp(2j * np.pi * hz * time)
        # A one-window transient should leave the persistent line list unchanged.
        signal[:8 * rate] += .1 * np.exp(2j * np.pi * 1711.375 * time[:8 * rate])
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            source, result = folder / "iq.wav", folder / "filtered.wav"
            sf.write(source, np.column_stack((signal.real, signal.imag)), rate, subtype="PCM_16")
            observations = survey(source, folder)
            self.assertEqual(observations["windows"], 4)
            self.assertEqual(sorted(line["hz"] for line in observations["lines"]), [-903.25, 1428.875])
            receipt = subtract(source, result, observations["lines"])
            self.assertEqual(receipt["source_samples"], frames)
            original, _ = sf.read(source)
            signal = original[:, 0] + 1j * original[:, 1]
            expected = signal.copy()
            sos = butter(2, 2, fs=rate, output="sos")
            for line in observations["lines"]:
                osc = np.exp(2j * np.pi * line["hz"] * time)
                removed = osc * sosfiltfilt(sos, signal * osc.conj())
                expected -= removed
                ratio = (np.vdot(removed, removed) / np.vdot(signal, signal)).real
                self.assertAlmostEqual(ratio, receipt["removed_power_fractions"][str(line["hz"])], places=11)
            real_imag = np.column_stack((expected.real, expected.imag))
            self.assertEqual(receipt["clipped_components"], ((real_imag < -1) | (real_imag > 32767/32768)).sum())
            wanted = np.clip(np.rint(real_imag * 32768), -32768, 32767).astype(np.int16)
            actual, actual_rate = sf.read(result, dtype="int16")
            self.assertEqual(actual_rate, rate)
            np.testing.assert_array_equal(actual, wanted)

    def test_reproduce_jl1edu_research_hash(self):
        source = ROOT / "examples/nov27/jl1edu-3205-43897717-iq12.wav"
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            centered = folder / "centered.wav"
            hz, _ = pilot_offsets(source)
            self.assertEqual(derotate(source, centered, hz), 0)
            observations = survey(centered, folder)
            self.assertEqual(observations["windows"], 3)
            self.assertEqual([line["hz"] for line in observations["lines"]], [1597.625, 3097.625])
            np.testing.assert_allclose([line["median_excess_db"] for line in observations["lines"]],
                                       [16.683657146951454, 16.055353679003257], atol=1e-10, rtol=0)
            self.assertEqual([line["fraction_excess_12db"] for line in observations["lines"]], [2/3, 1])
            receipt = subtract(centered, folder / "radio.wav", observations["lines"])
            self.assertEqual(receipt["source_samples"], 288000)
            self.assertEqual(receipt["clipped_components"], 0)
            self.assertEqual(receipt["filtered_sha256"],
                             "9f37aef6b21cdf8a9037f44ee70e278343e47a08501ab6a9dbdd701a2021ef49")

    def test_short_source_and_complex_silence(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder / "quiet.wav"
            for frames, windows in ((7 * 12000, 0), (8 * 12000, 1)):
                sf.write(source, np.zeros((frames, 2), dtype=np.int16), 12000)
                self.assertEqual(survey(source, folder), dict(windows=windows, lines=[]))
                self.assertEqual(set(folder.iterdir()), {source})


if __name__ == "__main__":
    unittest.main()
