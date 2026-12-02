import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np
from scipy.io import wavfile

import listen_kcbs_iq as listener


class ListeningCommandTest(unittest.TestCase):
    def args(self, tmp, **overrides):
        options = dict(iq=tmp / "raw.cf32", output=tmp / "result", released_speech=True, graph=None,
                       dream=None, decoder=None, sample_rate=12000, offset_hz=1500, diversity=True, reacquire=True)
        options.update(overrides)
        return argparse.Namespace(**options)

    def test_no_projection_reuses_one_normal_receiver_with_all_rf_options(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            args = self.args(root)
            args.iq.write_bytes(bytes(8))

            def receive(argv, **kwargs):
                directory = Path(argv[4])
                directory.mkdir()
                record = dict(status="no_msc_output", services=[], consumed_sample_pairs=1, sample_rate_hz=12000,
                              estimated_speech={"status": "no_kcbs_projection", "files": []},
                              audio={"supplied_words": 0, "runs": []})
                (directory / "report.json").write_text(json.dumps(record))
                return subprocess.CompletedProcess(argv, 0)

            with patch.object(listener, "prepare_speech", side_effect=AssertionError("unexpected graph load")), \
                    patch.object(listener.subprocess, "run", side_effect=receive) as demod:
                result = listener.listen(args)
            demod.assert_called_once()
            command = demod.call_args.args[0]
            self.assertEqual(Path(command[2]).name, "receive_drm_iq.py")
            self.assertEqual(command[5:], ["--waveform-speech",
                                          "--sample-rate", "12000", "--offset-hz", "1500", "--diversity", "--reacquire"])
            self.assertEqual(result["speech"]["files"] + result["music"]["files"], [])
            self.assertTrue((args.output / result["receiver_report"]).is_file())

    def check_delivered_witness(self, recover_fades):
        with TemporaryDirectory() as d:
            root = Path(d)
            args = self.args(root, recover_fades=recover_fades)
            args.iq.write_bytes(bytes(8))

            def receive(argv, **kwargs):
                directory = Path(argv[4])
                wire = directory / "rf/msc.bin"
                wire.parent.mkdir(parents=True)
                wire.write_bytes(b"native witness")
                transport = directory / "transport"
                transport.mkdir()
                ledger = transport / "provenance.json"
                ledger.write_text(json.dumps({"1,0,0": [[str(wire), 3]]}))
                packets = transport / "packets.npz"
                packets.write_bytes(b"received slots")
                (transport / "assembled-text.json").write_text(json.dumps(dict(
                    packets_sha256=listener.digest(packets), provenance_sha256=listener.digest(ledger), records=[])))
                record = dict(status="no_msc_output", services=[], consumed_sample_pairs=1, sample_rate_hz=12000,
                              estimated_speech={"status": "no_kcbs_projection", "files": []},
                              audio={"supplied_words": 0, "runs": []})
                (directory / "report.json").write_text(json.dumps(record))
                return subprocess.CompletedProcess(argv, 0)

            with patch.object(listener.subprocess, "run", side_effect=receive) as demod:
                listener.listen(args)
            self.assertEqual("--recover-fades" in demod.call_args.args[0], recover_fades)
            path = args.output / "radio/transport/provenance.json"
            [[filename, index]] = json.loads(path.read_bytes())["1,0,0"]
            self.assertEqual(index, 3)
            self.assertEqual(Path(filename), args.output / "radio/rf/msc.bin")
            self.assertEqual(Path(filename).read_bytes(), b"native witness")
            cert = json.loads((path.parent / "assembled-text.json").read_bytes())
            self.assertEqual(cert["provenance_sha256"], listener.digest(path))
            self.assertEqual(cert["packets_sha256"], listener.digest(path.parent / "packets.npz"))

    def test_default_and_fade_deliver_native_witnesses_and_verified_text_receipts(self):
        for recover in (False, True):
            with self.subTest(recover_fades=recover):
                self.check_delivered_witness(recover)

    def test_stale_ledger_certificate_fails_before_relocation(self):
        with TemporaryDirectory() as d:
            stage = Path(d) / "stage"
            radio = stage / "radio"
            transport = radio / "transport"
            transport.mkdir(parents=True)
            ledger = transport / "provenance.json"
            ledger.write_text("{}")
            packets = transport / "packets.npz"
            packets.write_bytes(b"source")
            (transport / "assembled-text.json").write_text(json.dumps(dict(
                packets_sha256=listener.digest(packets), provenance_sha256="obsolete")))
            with self.assertRaisesRegex(ValueError, "certificate differs"):
                listener.relocate_witnesses(radio, stage, Path(d) / "result")
            self.assertEqual(ledger.read_text(), "{}")

    def test_ephemeral_rf_manifest_names_original_and_transform(self):
        with TemporaryDirectory() as d:
            stage = Path(d) / "stage"
            radio = stage / "radio"
            iq = Path(d) / "original.cs8"
            rf = radio / "diversity/fade-wiener/rf"
            rf.mkdir(parents=True)
            (radio / "channel.json").write_text("{}")
            manifest = rf / "manifest.json"
            source = radio / "temporary/pilot-centered.wav"
            manifest.write_text(json.dumps({"source": str(source)}))
            data = dict(diversity=dict(fade_recovery=dict(centered_iq_sha256="processed",
                                                           subtracted_carrier_offset_hz=-12.5)))
            listener.describe_temporary_inputs(radio, stage, data, iq)
            record = json.loads(manifest.read_bytes())
            self.assertEqual(record["source"], str(source))
            self.assertEqual(record["temporary_source"], dict(
                retained=False, original_iq=str(iq), input_filename="pilot-centered.wav",
                channel_metadata="channel.json", transform="DRM pilot carrier centering",
                sha256="processed", subtracted_carrier_offset_hz=-12.5))

    def test_missing_graph_fails_before_demodulation_or_delivery(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            args = self.args(root, released_speech=False, graph=root / "missing.onnx")
            args.iq.write_bytes(bytes(8))
            with patch.object(listener.subprocess, "run") as demod:
                with self.assertRaisesRegex(ValueError, "prepare_model.py"):
                    listener.listen(args)
                demod.assert_not_called()
            self.assertFalse(args.output.exists())

    def check_bundled_pitch(self, station):
        with TemporaryDirectory() as d:
            root = Path(d)
            args = self.args(root, released_speech=False, bundled_pitch=True, stable_music=True, station_speech=station)
            args.iq.write_bytes(bytes(8))
            tone = np.rint(800 * np.sin(np.arange(640) * .131)).astype(np.int16)
            bare = np.concatenate((tone, np.zeros_like(tone), tone))
            projection = "native projection"

            def receive(argv, **kwargs):
                native = Path(argv[4])
                source = native / "speech" / "native.wav"
                source.parent.mkdir(parents=True)
                wavfile.write(source, 32000, bare)
                row = dict(file=source.name, sha256=listener.digest(source), timeline_slots=3, saturated_samples=0,
                           first_native_tick=99, first_slot=0, received_ranges=[[0, 1], [2, 1]])
                (source.parent / "report.json").write_text(json.dumps(dict(files=[row], saturated_samples=0,
                                                                           projection_sha256=projection)))
                # An observed pitch at the unreceived middle word must have no effect.
                np.savez(native / "voiced.npz", ticks=[99, 99, 99], slots=[0, 1, 2],
                         estimated_pitch_hz=np.full((3, 4), 175.))
                np.savez(native / "generic.npz", ticks=np.array([], dtype=int), slots=np.array([], dtype=int),
                         lag_samples=np.empty((0, 2, 2)))
                record = dict(status="received", services=[], consumed_sample_pairs=1, sample_rate_hz=12000,
                              estimated_speech=dict(report_file="speech/report.json"),
                              estimated_voiced_pitch=dict(file="voiced.npz"), direct_generic_pitch=dict(file="generic.npz"),
                              audio=dict(supplied_words=0, runs=[]))
                (native / "report.json").write_text(json.dumps(record))
                return subprocess.CompletedProcess(argv, 0)

            music = Mock()
            music.render_received.return_value = dict(files=[], projection_sha256=projection)
            # The station filter's native field and signed-waveform behaviour have independent
            # tests. Here verify which waveform and provenance the command passes to it.
            def station_filter(radio_dir, directory, rows):
                self.assertTrue((radio_dir / "report.json").is_file())
                row, = rows
                self.assertEqual(listener.digest(directory / row["file"]), row["sha256"])
                self.assertNotEqual(row["sha256"], row["bundled_sha256"])
                row["station_source_sha256"] = row["sha256"]

            with patch.object(listener, "prepare_speech", side_effect=AssertionError("unexpected graph load")), \
                    patch.object(listener, "playback_module", return_value=music), \
                    patch("kcbs_station_speech.apply_received", side_effect=station_filter) as adapted, \
                    patch.object(listener.subprocess, "run", side_effect=receive):
                result = listener.listen(args)
            self.assertEqual(adapted.call_count, int(station))
            self.assertTrue(music.render_received.call_args.kwargs["stable_phase"])
            profile = "station_adapted_bundled_pitch_speech" if station else "pitch_synchronous_bundled_speech"
            self.assertEqual(result["speech"]["profile"], profile)
            row, = result["speech"]["files"]
            source = args.output / "radio/speech/native.wav"
            self.assertEqual(row["bundled_sha256"], listener.digest(source))
            np.testing.assert_array_equal(wavfile.read(source)[1], bare)
            final = args.output / row["file"]
            self.assertEqual(row["sha256"], listener.digest(final))
            self.assertNotEqual(row["sha256"], row["bundled_sha256"])
            self.assertEqual(row["harmonic_words"], 2)
            self.assertEqual(row["received_ranges"], [[0, 1], [2, 1]])
            self.assertFalse(wavfile.read(final)[1][640:1280].any())

    def test_bundled_pitch_renders_from_native_fields_and_preserves_bare_wave(self):
        for station in (False, True):
            with self.subTest(station_speech=station):
                self.check_bundled_pitch(station)


if __name__ == "__main__":
    unittest.main()
