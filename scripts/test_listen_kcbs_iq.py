import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
