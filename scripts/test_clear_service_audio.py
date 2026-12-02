"""Regress clear-service identity and EVS decoder state at native run breaks."""
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import wave

from compare_evs_group import read_words
from test_discover_ef0201 import add_crc, row
from test_text_records import make_record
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

        # The first text spans a group boundary inside a run. The second has
        # the same bits, but its two halves straddle a counter discontinuity.
        text = make_record("hello world".encode("utf-16le"), final=True)
        damaged = bytearray(make_record("bad".encode("utf-16le"), final=True))
        damaged[2] ^= 1
        tails = {(10, 2): text[:16], (11, 0): text[16:], (11, 2): text[:16],
                 (33, 0): text[16:], (33, 1): damaged}
        records = bytearray()
        for counter in (9, 10, 11, 33):
            for phase in range(3):
                wire = row(counter, phase, guard=counter == 9, fill=counter)
                if (counter, phase) in tails:
                    unit = bytearray(b"".join(wire[q*182+1:q*182+180] for q in range(4)))
                    unit[698:714] = tails[counter, phase]
                    unit = add_crc(unit[:-2])
                    wire = b"".join(add_crc(bytes([h]) + unit[179*q:179*(q+1)])
                                    for q, h in enumerate((128, 1, 2, 67)))
                records.extend(struct.pack("<I", len(wire)) + wire)

        def decoder(command, **kwargs):
            supplied = list(read_words(command[-2]))
            calls.append([word[0] for word in supplied[::60]])
            Path(command[-1]).write_bytes(bytes(len(supplied) * 320 * 2))

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            msc = root / "native.msc"
            msc.write_bytes(records)
            with patch("clear_service_audio.linux_command", side_effect=lambda *args: args), \
                 patch("clear_service_audio.subprocess.run", side_effect=decoder):
                audio = root / "audio"
                result = decode_clear_service(msc, signals, __file__, audio)
            self.assertEqual(result["text_records"], 1)
            recovered = json.loads((audio / result["records_file"]).read_text())
            self.assertEqual([(r["text"], r["counter"], r["phase"]) for r in recovered],
                             [("hello world", 10, 2)])
            self.assertEqual(calls, [[10, 11], [33]])
            self.assertEqual(result["pcm_samples"], 57600)
            for run in result["runs"]:
                with wave.open(str(audio / run["wav"])) as wav:
                    self.assertEqual(wav.getnframes(), run["pcm_samples"])
                    self.assertEqual(wav.getframerate(), 16000)
