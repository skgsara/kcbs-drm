"""Test native CF32 rate declaration, sample-clock preservation and wideband channel extraction."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

import extract_iq_channel as channel
import receive_drm_iq as receiver


class CF32Reception(unittest.TestCase):
    def test_receives_same_samples_as_float_wav(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            rng=np.random.default_rng(913)
            data=rng.uniform(-2,2,(1003,2)).astype("<f4")
            data[0]=[-0.,np.finfo(np.float32).tiny]
            raw,wav=root/"capture.CF32",root/"input.wav"
            data.tofile(raw)
            sf.write(wav,data,12000,subtype="FLOAT")
            inputs=[]
            def observe(iq,out,dream,profile,iterations):
                x,rate=sf.read(iq,dtype="float32",always_2d=True)
                inputs.append((x,rate))
                return None,dict(services=[],service_labels=[],native_rows=0,rows_728_bytes=0,crc_valid_packets=0)
            with patch.object(receiver,"offline_dream",return_value=Path("dream")), \
                 patch.object(receiver,"native_pass",side_effect=observe), patch.object(channel,"BLOCK_FRAMES",97):
                r=receiver.receive(raw,root/"raw",None,None,sample_rate=12000)
                w=receiver.receive(wav,root/"wrapped",None,None)
            self.assertEqual((r["source_format"],r["sample_pairs"],r["source_bytes"]),("CF32",1003,8024))
            self.assertEqual(r["consumed_sample_pairs"],w["consumed_sample_pairs"])
            self.assertEqual([rate for _,rate in inputs],[12000,12000])
            np.testing.assert_array_equal(inputs[0][0].view("u4"),inputs[1][0].view("u4"))
            np.testing.assert_array_equal(inputs[0][0].view("u4"),data.view("u4"))
            info=json.loads((root/"raw/channel.json").read_bytes())
            self.assertEqual(info["source_sample_range"],[0,len(data)])
            self.assertEqual(info["output_sample_rate_hz"],12000)
            self.assertEqual(info["output_subtype"],"FLOAT")

    def test_offset_sign_and_block_phase_on_native_rates(self):
        with TemporaryDirectory() as tmp, patch.object(channel,"BLOCK_FRAMES",73):
            root=Path(tmp)
            for rate,offset in [(12000,-425.),(48000,11000.),(12001,300.)]:
                with self.subTest(rate=rate):
                    t=np.arange(2193)/rate
                    wanted=offset+453
                    z=.7*np.exp(2j*np.pi*wanted*t)
                    raw=root/f"tone-{rate}.cf32"
                    np.column_stack((z.real,z.imag)).astype("<f4").tofile(raw)
                    out=raw.with_suffix(".wav")
                    channel.extract(raw,out,offset,cf32_rate=rate)
                    pairs,hz=sf.read(out,dtype="float32")
                    self.assertEqual(hz,rate)
                    np.testing.assert_allclose(pairs[:,0]+1j*pairs[:,1],.7*np.exp(2j*np.pi*453*t),atol=9e-8)

    def test_wide_input_matches_same_channel_extracted_from_a_wrapped_wav(self):
        rng=np.random.default_rng(951)
        with TemporaryDirectory() as tmp, patch.object(channel,"BLOCK_FRAMES",1920):
            root=Path(tmp); raw=root/"source.cf32"; wav=root/"source.wav"
            samples=rng.normal(0,.2,(27121,2)).astype("<f4")
            samples.tofile(raw); sf.write(wav,samples,96000,subtype="FLOAT")
            a,b=root/"from-raw.wav",root/"from-wav.wav"
            channel.extract(raw,a,20114.5,cf32_rate=96000)
            channel.extract(wav,b,20114.5)
            x,rate=sf.read(a,dtype="float32")
            self.assertEqual((rate,len(x)),(12000,(len(samples)+7)//8))
            np.testing.assert_array_equal(x,sf.read(b,dtype="float32")[0])

    def test_rejects_invalid_raw_declared_extent_before_demodulation(self):
        with TemporaryDirectory() as tmp, patch.object(receiver,"offline_dream",return_value=Path("dream")), \
             patch.object(receiver,"native_pass") as native:
            root=Path(tmp); raw=root/"radio.cf32"
            for n in (0,1,4,7,9,15):
                raw.write_bytes(bytes(n))
                with self.subTest(size=n),self.assertRaisesRegex(ValueError,"complete .*I,Q pairs"):
                    receiver.receive(raw,root/"out",None,None,sample_rate=12000)
            raw.write_bytes(bytes(8))
            for rate,offset in [(None,0),(-1,0),(12000.1,0),(12000,np.nan),(12000,1001)]:
                with self.subTest(rate=rate,offset=offset),self.assertRaises(ValueError):
                    receiver.receive(raw,root/"out",None,None,sample_rate=rate,offset_hz=offset)
            self.assertFalse((root/"out").exists())
            native.assert_not_called()

    def test_nonfinite_late_sample_fails_without_publishing_channel(self):
        with TemporaryDirectory() as tmp, patch.object(channel,"BLOCK_FRAMES",193):
            root=Path(tmp)
            for rate in (12000,48000,96000):
                for bad in (np.nan,np.inf,-np.inf):
                    raw=root/"bad.cf32"; out=root/"channel.wav"
                    x=np.zeros((701,2),"<f4");x[-2,1]=bad;x.tofile(raw)
                    with self.subTest(rate=rate,bad=bad),self.assertRaisesRegex(ValueError,"non-finite"):
                        channel.extract(raw,out,0.,cf32_rate=rate)
                    self.assertFalse(out.exists())


if __name__=="__main__":
    unittest.main()
