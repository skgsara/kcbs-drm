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
