import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from scipy.io import wavfile

from estimated_voiced_pitch import export_estimated_voiced_pitch
from evs_lsf_endpoint_bounds import export_endpoint_bounds
from evs_voiced_pitch_bounds import export_voiced_pitch
import kcbs_station_speech as station


def fixture(directory):
    radio = directory/"radio"
    radio.mkdir()
    rng = np.random.default_rng(8771)
    w = rng.integers(0,256,(80,33),dtype=np.uint8)
    w[:,0] = np.resize(np.array([0x50,0x50,0x58,0x5a,0x58,0x74,0x68],np.uint8),len(w))
    w[4:18,0] = 0x58
    m = np.broadcast_to(np.arange(33)%3 != 1,w.shape).copy()
    m[24:29] = False
    m[51:56,8:] = False
    direct = radio/"slots.npz"
    np.savez_compressed(direct,ticks=100+np.arange(4), direct_octets=w.reshape(-1,20,33),
                        direct_octet_mask=m.reshape(-1,20,33))
    export_endpoint_bounds(direct,radio/"lsf.npz")
    export_voiced_pitch(direct,radio/"bounds.npz")
    export_estimated_voiced_pitch(radio/"bounds.npz",radio/"pitch.npz")
    fields = {k:{"file":v} for k,v in (("direct_slots","slots.npz"),("direct_lsf_endpoint_bounds","lsf.npz"),
                                       ("estimated_voiced_pitch","pitch.npz"))}
    (radio/"report.json").write_text(json.dumps(dict(diversity=dict(status="combined",**fields))))
    waves = rng.integers(-9000,9000,(80,640),dtype=np.int16)
    waves[24:29] = 0
    waves[51:56] = 0
    rows = []
    for index,(a,b) in enumerate(((8,14),(17,60),(69,70))):
        name = f"harmonic-{index}.wav"
        wavfile.write(directory/name,32000,waves[a:b].ravel())
        rows.append(dict(file=name,sha256=station.digest(directory/name),samples=(b-a)*640,
                         first_native_tick=(2000+a)//20,first_slot=(2000+a)%20,
                         gain=.8,maximum_signed_magnitude=int(abs(waves[a:b]).max())))
    return radio,rows


class StationSpeechTests(unittest.TestCase):
    def test_segment_edges_gaps_and_chunking(self):
        with TemporaryDirectory() as scratch:
            directory = Path(scratch)
            radio,rows = fixture(directory)
            before = [r.copy() for r in rows]
            with patch.object(station,"BLOCK",7):
                station.apply_received(radio,directory,rows)
            expected = (
                "3ee313ad0f8cd1f27d067b9df6c25624ab10f003c9e4776f980a71b6a3ea1008",
                "4c57432f1ce8e7f8757f55aff5c88c79e04f90f4a837d1de43ade3ee1d66509a",
                "5234c76ae9f7ec9348d2b6c911a510fd000d98686dca5bd740f0ce8e1810a253",
            )
            for row,original,digest in zip(rows,before,expected,strict=True):
                prior = wavfile.read(directory/original["file"])[1]
                rate,observed = wavfile.read(directory/row["file"])
                self.assertEqual(rate,32000)
                self.assertEqual(station.digest(directory/row["file"]),digest)
                self.assertEqual(row["sha256"],digest)
                self.assertEqual(row["station_source_sha256"],original["sha256"])
                self.assertEqual(row["harmonic_gain"],.8)
                self.assertEqual(row["harmonic_peak"],original["maximum_signed_magnitude"])
                self.assertEqual(row["maximum_signed_magnitude"],int(abs(observed.astype(int)).max()))
                self.assertFalse(observed.reshape(-1,640)[~prior.reshape(-1,640).any(1)].any())
                self.assertEqual(prior.shape,observed.shape)
                self.assertLessEqual(row["maximum_signed_magnitude"],31456)

    def test_empty_and_failed_row(self):
        with TemporaryDirectory() as scratch:
            directory = Path(scratch)
            station.apply_received(directory/"absent",directory,[])
            radio,rows = fixture(directory)
            rows[1]["sha256"] = "wrong"
            before = [r.copy() for r in rows]
            with self.assertRaisesRegex(ValueError,"receipt"):
                station.apply_received(radio,directory,rows)
            self.assertEqual(rows,before)
            self.assertEqual(list(directory.glob("station-*.wav")),[])
