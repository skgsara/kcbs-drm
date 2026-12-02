"""Check physical pilot qualification, carrier correction, and fail-closed transport union."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from receive_drm_iq import assemble_fade_union, fade_passes
from test_salvage_msc_packets import row
from track_drm_pilots import derotate, pilot_offsets


class FadeRecoveryTests(unittest.TestCase):
    def test_known_carrier_offset_is_removed_on_unchanged_iq_clock(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            rate=12000
            t=np.arange(12*rate+37)/rate
            noise=np.random.default_rng(1984).normal(0,.005,(len(t),2))
            pilots=np.array([750.,2250.,3000.])
            authored=np.exp(2j*np.pi*(pilots+11.375)*t[:,None]).sum(axis=1)*.1
            x=np.column_stack((authored.real,authored.imag))+noise
            path=root/"radio.wav"
            sf.write(path,x,rate,subtype="PCM_16")
            hz,report=pilot_offsets(path)
            self.assertAlmostEqual(hz,11.375,places=2)
            self.assertEqual(report["qualified_pilot_windows"],6)
            target=root/"centered.wav"
            self.assertEqual(derotate(path,target,hz),0)
            self.assertEqual(sf.info(target).frames,len(t))
            y,_=sf.read(target)
            original,_=sf.read(path)
            w=(original[:,0]+1j*original[:,1])*np.exp(-2j*np.pi*t*hz)
            np.testing.assert_allclose(y[:,0]+1j*y[:,1],w,atol=2.3e-5,rtol=0)
            after,_=pilot_offsets(target)
            self.assertLess(abs(after),.01)

    def test_one_pilot_or_too_few_windows_skips_native_passes(self):
        with TemporaryDirectory() as temp:
            out=Path(temp)
            path=out/"weak.wav"
            t=np.arange(14*12000)/12000
            noise=np.random.default_rng(9).normal(0,.03,(len(t),2))
            z=.15*np.exp(2j*np.pi*750*t)
            sf.write(path,noise+np.column_stack((z.real,z.imag)),12000)
            with patch("receive_drm_iq.native_pass") as demod:
                survey,dumps=fade_passes(path,out,None)
                self.assertEqual(survey["status"],"insufficient_pilots")
                self.assertEqual(dumps,{})
                demod.assert_not_called()
            sf.write(path,np.zeros((24000,2)),12000)
            self.assertIsNone(pilot_offsets(path)[0])

    def test_line_option_keeps_pilot_evidence_when_the_channel_is_too_narrow(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            def corrected(source, dest, hz):
                dest.write_bytes(b"centered")
                return 0
            witness = {out/"pilot-msc.bin": []}
            with patch("track_drm_pilots.pilot_offsets", return_value=(1., {"sample_rate":8000})), \
                 patch("track_drm_pilots.derotate", side_effect=corrected), \
                 patch("receive_drm_iq.corrected_passes", return_value=([],witness)), \
                 patch("drm_narrow_lines.survey") as search:
                result, accepted = fade_passes(None,out,None,recover_narrow_lines=True)
            self.assertEqual(result["narrow_lines"]["status"], "insufficient_channel_bandwidth")
            self.assertEqual(accepted, witness)
            search.assert_not_called()

    def test_foreign_fade_pass_never_contributes(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            (root/"diversity").mkdir()
            info=dict(services=[dict(service_id="000099",short_id=0,service="data")],native_rows=2)
            def corrected(_input,path,_offset):
                path.write_bytes(b"test")
                return 0
            with patch("track_drm_pilots.pilot_offsets",return_value=(2.,{})), \
                 patch("track_drm_pilots.derotate",side_effect=corrected), \
                 patch("receive_drm_iq.native_pass",return_value=(None,info)):
                report,extra=fade_passes(None,root,None)
            self.assertEqual(report["status"],"no_matching_msc")
            self.assertEqual(extra,{})
            self.assertEqual(len(report["passes"]),2)

    def test_conflict_falls_back_to_original_packets_and_witnesses(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            old,new=root/"old.msc",root/"new.msc"
            old.write_bytes(row(0,100)+row(1,100)+row(2,100))
            new.write_bytes(row(0,100,variant=1)+row(0,101))
            report={}
            assembly,witnesses=assemble_fade_union(root,{old:[]},{new:[]},report)
            self.assertEqual(report["status"],"quarantined")
            self.assertEqual(report["conflicting_data_units"],[[100,0]])
            self.assertEqual(assembly["unique_complete_counters"],1)
            self.assertEqual(assembly["crc_valid_assigned_units"],3)
            self.assertEqual(set(witnesses),{old})
            provenance=json.loads((root/"transport/provenance.json").read_text())
            self.assertEqual({n for sources in provenance.values() for n,i in sources},{str(old)})
