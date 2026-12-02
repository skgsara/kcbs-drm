"""Check sample continuity and the full-file demodulation entry point."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

from resample_iq import convert_stereo, pcm16_container
import demod_iq_window


ROOT = Path(__file__).resolve().parents[1]
CLEAR = ROOT / "examples/receiver-control/counter-discovery"


class LongInputTests(unittest.TestCase):
    def test_native_pcm48_source_is_preserved(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder / "recording.wav"
            sf.write(source, np.zeros((1234, 2), dtype=np.int16), 48000)
            before = hashlib.sha256(source.read_bytes()).hexdigest()
            out = folder / "received"
            argv = ["demod", str(source), str(out), "--whole-file"]
            with patch.object(sys, "argv", argv), patch.object(demod_iq_window, "linux_command", side_effect=lambda *c: c), \
                 patch.object(demod_iq_window.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as native, \
                 patch("builtins.print"):
                demod_iq_window.main()
            cmd = native.call_args.args[0]
            self.assertEqual(cmd[cmd.index("-f") + 1], demod_iq_window.linux(source))
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), before)
            self.assertFalse((out / "iq48.wav").exists())

    def test_streaming_resample_matches_single_filter_at_block_boundaries(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            original = folder / "original.wav"
            actual = folder / "actual.wav"
            expected = folder / "expected.wav"
            count = 278531
            data = np.random.default_rng(784).normal(0, 0.1, (count + 51, 2)).astype(np.float32)
            for rate in (12000, 11998, 48000):
                with self.subTest(rate=rate):
                    sf.write(original, data, rate, subtype="FLOAT")
                    output_count = convert_stereo(original, actual, rate, 48000, 43, count)
                    sf.write(expected, resample_poly(data[43:43 + count], 48000, rate, axis=0), 48000, subtype="PCM_16")
                    self.assertEqual(output_count, (count * 48000 + rate - 1) // rate)
                    self.assertEqual(hashlib.sha256(actual.read_bytes()).digest(), hashlib.sha256(expected.read_bytes()).digest())

    def test_invalid_float_and_wav_size_boundary(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            data = np.zeros((262150, 2), dtype=np.float32)
            data[-1, 0] = np.nan
            source = folder / "invalid.wav"
            sf.write(source, data, 48000, subtype="FLOAT")
            with self.assertRaisesRegex(ValueError, "non-finite"):
                convert_stereo(source, folder / "converted.wav", 48000, 48000, 0, len(data))
        self.assertEqual(pcm16_container(48000 * 1350), "WAV")
        self.assertEqual(pcm16_container(2 ** 30), "RF64")

    @unittest.skipUnless(os.getenv("KCBS_LONG_IQ_TEST") == "1", "opt-in 22.5-minute native receiver test")
    def test_clear_service_only_after_1315_seconds(self):
        # Leading zeros put all CRC-valid content beyond the former ten-minute limit.
        dream = os.environ.get("KCBS_DREAM", ROOT / "build/dream-src/dream")
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            long_iq = folder / "late-clear.flac"
            with sf.SoundFile(CLEAR / "iq48.flac") as fixture, sf.SoundFile(
                    long_iq, "w", samplerate=48000, channels=2, subtype="PCM_16") as dst:
                expected = 48000 * 1350
                self.assertEqual((fixture.samplerate, len(fixture)), (48000, 1670400))
                leading = expected - len(fixture)
                silence = np.zeros((192000, 2), dtype=np.int16)
                for pos in range(0, leading, len(silence)):
                    dst.write(silence[:min(len(silence), leading - pos)])
                for block in fixture.blocks(blocksize=len(silence), dtype="int16"):
                    dst.write(block)
            out = folder / "received"
            subprocess.run([sys.executable, "-B", str(ROOT / "scripts/receive_drm_iq.py"),
                            str(long_iq), str(out), "--dream", str(dream)], capture_output=True, check=True)
            report = json.loads((out / "report.json").read_bytes())
            self.assertEqual(report["consumed_sample_pairs"], expected)
            self.assertEqual(report["status"], "clear_audio")
            self.assertEqual({s["service_id"] for s in report["services"]}, {"EF0201"})
            self.assertEqual(report["audio"]["supplied_words"], 600)
            self.assertEqual(report["text"]["records"], 10)
            truth = json.loads((CLEAR / "sender.json").read_bytes())["sequence"]
            expected_words = [(x["counter"], x["g192_sha256"]) for x in truth if x["valid"]]
            groups = out / "audio/groups"
            catalog = json.loads((groups / "catalog.json").read_bytes())
            actual_words = [(x["counter"], hashlib.sha256((groups / x["g192"]).read_bytes()).hexdigest())
                            for x in catalog["groups"] if x["kind"] == "declared_clear"]
            self.assertEqual(actual_words, expected_words)
            rf = json.loads((out / "rf/manifest.json").read_bytes())
            self.assertEqual((rf["start_sample"], rf["sample_count"], rf["dream_input_frames_48k"]),
                             (0, expected, expected))


if __name__ == "__main__":
    unittest.main()
