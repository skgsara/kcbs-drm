"""Check format selection, source timing and shared raw input conversion in the whole-file receiver."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

import receive_drm_iq as receiver

KCBS = dict(service_id="A00002", short_id=0, service="data", audio_ca=0, data_ca=0, count=4)
COUNTS = dict(services=[KCBS], service_labels=[], native_rows=0, rows_728_bytes=0, crc_valid_packets=0)


class CS8Reception(unittest.TestCase):
    def test_offset_frequency_direction_and_one_conversion_for_three_passes(self):
        for direction in (-1, 1):
            with self.subTest(offset_sign=direction), TemporaryDirectory() as temp:
                root = Path(temp)
                raw = root / "wide.CS8"
                samples = 4001
                quarter_turns = np.array([1, direction * 1j, -1, -direction * 1j])
                signal = 64 * quarter_turns[np.arange(samples) % 4]
                np.column_stack((signal.real, signal.imag)).astype(np.int8).tofile(raw)
                converted = []

                def native_pass(iq, out, dream, profile, iterations):
                    pairs, rate = sf.read(iq)
                    self.assertEqual(rate, 48000)
                    self.assertEqual(pairs.shape, ((samples + 1) // 2, 2))
                    np.testing.assert_allclose(pairs[32:-32, 0], .5, atol=.001)
                    np.testing.assert_allclose(pairs[32:-32, 1], 0, atol=.001)
                    converted.append((iq, profile))
                    return dict(fac_services=[KCBS]), COUNTS

                dest = root / "receiver"
                with patch.object(receiver, "offline_dream", return_value=root / "dream"), \
                     patch.object(receiver, "native_pass", side_effect=native_pass), \
                     patch.object(receiver, "convert_cs8", wraps=receiver.convert_cs8) as conversion:
                    result = receiver.receive(raw, dest, None, None, sample_rate=96000, offset_hz=direction * 24000,
                                              diversity=True)
                self.assertEqual(conversion.call_count, 1)
                self.assertEqual([p for _, p in converted], ["wiener", "linear-time", "linear-time-modmetric"])
                self.assertEqual(len({path for path, _ in converted}), 1)
                self.assertEqual(result["consumed_sample_pairs"], samples)
                self.assertEqual(result["source_bytes"], 2 * samples)
                self.assertEqual(result["sample_rate_hz"], 96000)
                self.assertEqual(result["source_format"], "CS8")
                channel = json.loads((dest / "channel.json").read_bytes())
                self.assertEqual(channel["source_sample_range"], [0, samples])
                self.assertEqual(channel["output_frames"], (samples + 1) // 2)
                self.assertEqual(channel["offset_hz"], direction * 24000)
                self.assertFalse(converted[0][0].exists())

    def test_invalid_rate_offset_or_extent_prevents_reception(self):
        with TemporaryDirectory() as temp, patch.object(receiver, "offline_dream", return_value=Path("dream")):
            root = Path(temp)
            raw, out = root / "input.cs8", root / "receiver"
            raw.write_bytes(bytes(8))
            for rate, offset in ((None, 0), (0, 0), (-1, 0), (12000.5, 0), (12000, float("nan")),
                                 (12000, float("inf")), (12000, -1001), (9999, 0)):
                with self.subTest(rate=rate, offset=offset), self.assertRaises(ValueError):
                    receiver.receive(raw, out, None, None, sample_rate=rate, offset_hz=offset)
            for contents in (b"", b"odd"):
                raw.write_bytes(contents)
                with self.assertRaisesRegex(ValueError, "complete signed I,Q pairs"):
                    receiver.receive(raw, out, None, None, sample_rate=12000)
            self.assertFalse(out.exists())

    def test_raw_metadata_cannot_override_stereo_container(self):
        with TemporaryDirectory() as temp, patch.object(receiver, "offline_dream", return_value=Path("dream")):
            root = Path(temp)
            wav = root / "capture.wav"
            sf.write(wav, np.zeros((16, 2)), 12000)
            for metadata in (dict(sample_rate=48000), dict(offset_hz=100)):
                with self.subTest(metadata=metadata), self.assertRaisesRegex(ValueError, "raw .cs8"):
                    receiver.receive(wav, root / "out", None, None, **metadata)

    def test_original_raw_mutation_detected_after_receiver_pass(self):
        with TemporaryDirectory() as temp, patch.object(receiver, "offline_dream", return_value=Path("dream")):
            root = Path(temp)
            raw = root / "input.cs8"
            raw.write_bytes(bytes(16))

            def mutate(iq, out, dream, profile, iterations):
                self.assertNotEqual(iq, raw)
                raw.write_bytes(bytes(20))
                return None, dict(COUNTS, services=[])
            with patch.object(receiver, "native_pass", side_effect=mutate), \
                 self.assertRaisesRegex(ValueError, "source IQ recording changed"):
                receiver.receive(raw, root / "out", None, None, sample_rate=12000)


if __name__ == "__main__":
    unittest.main()
