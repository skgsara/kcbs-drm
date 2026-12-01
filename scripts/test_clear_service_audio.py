"""Regress clear-service identity and EVS decoder state at native run breaks."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import wave

from clear_service_audio import decode_clear_service


class ClearServiceAudioTests(unittest.TestCase):
    def test_broadcast_service_rejected_before_reading_msc(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            signals = {"fac_services": [dict(service_id="A00002", short_id=0, service="data", data_ca=0)]}
            with self.assertRaisesRegex(ValueError, "EF0201"):
                decode_clear_service(root / "missing.msc", signals, root / "missing-decoder", root / "audio")
            self.assertFalse((root / "audio").exists())

    def test_decoder_resets_per_run_and_skips_guards(self):
        signals = dict(fac_services=[dict(service_id="EF0201", short_id=0, service="data", data_ca=0)],
                       sdc_entities=[dict(type=1, short_id=0, label="DRM IQ TEST"),
                                     dict(type=0, streams=[dict(stream_id=0, part_a_bytes=0, part_b_bytes=728)]),
                                     dict(type=5, short_id=0, packet_mode=True, stream_id=0, packet_id=0,
                                          data_unit_indicator=1, packet_data_bytes=179)])
        calls = []

        def catalog(msc, out):
            out.mkdir()
            entries = []
            for i, (run, counter, kind) in enumerate([(0, 9, "guard"), (1, 10, "declared_clear"),
                                                     (1, 11, "declared_clear"), (2, 33, "declared_clear")]):
                name = str(i) + ".192"
                entries.append(dict(run=run, counter=counter, kind=kind, phase0_row=i*3, g192=name))
                (out / name).write_bytes(bytes([counter]))
            return dict(groups=entries, declared_clear_groups=3, guard_groups=1, mixed_guard_groups=0,
                        supplied_words=180)

        def decoder(command, **kwargs):
            supplied = Path(command[-2]).read_bytes()
            calls.append(list(supplied))
            Path(command[-1]).write_bytes(bytes(len(supplied) * 60 * 320 * 2))

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch("clear_service_audio.discover", side_effect=catalog), \
                 patch("clear_service_audio.linux_command", side_effect=lambda *args: args), \
                 patch("clear_service_audio.subprocess.run", side_effect=decoder):
                audio = root / "audio"
                result = decode_clear_service(root / "native.msc", signals, __file__, audio)
            self.assertEqual(calls, [[10, 11], [33]])
            self.assertEqual(result["pcm_samples"], 57600)
            for row in result["runs"]:
                with wave.open(str(audio / row["wav"])) as wav:
                    self.assertEqual(wav.getnframes(), row["pcm_samples"])
                    self.assertEqual(wav.getframerate(), 16000)
