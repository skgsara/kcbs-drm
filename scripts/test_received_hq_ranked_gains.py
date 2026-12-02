"""Verify ordinary HQ rank gains and sparse transport prerequisites."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from received_hq_ranked_gains import export_hq_ranked_gains


def exported(directory, name, ticks, words, known):
    source = directory / (name+"-slots.npz")
    out = directory / (name+".npz")
    np.savez(source, ticks=np.asarray(ticks,dtype=np.int64), direct_octets=words, direct_octet_mask=known)
    report = export_hq_ranked_gains(source, out)
    with np.load(out,allow_pickle=False) as data:
        return report, {k:data[k] for k in data.files}


class RankedGainsTest(unittest.TestCase):
    def test_harmonic_and_ambiguous_normal_transient(self):
        words = np.zeros((1,20,33),np.uint8)
        known = np.zeros_like(words,bool)
        words[0,:5,0] = (0xf9,0xf8,0xf8,0xf8,0xf8)
        words[0,:5,32] = (0x90,0xaa,0xff,0x00,0xff)
        known[0,:5,0] = True
        known[0,:4,32] = True
        with TemporaryDirectory() as temp:
            root=Path(temp)
            report,a=exported(root,"original",[123],words,known)
            changed=np.where(known,words,~words).astype(np.uint8)
            _,b=exported(root,"filler",[123],changed,known)
        for k in a:
            np.testing.assert_array_equal(a[k],b[k])
        np.testing.assert_array_equal(a["ticks"],[123]*4)
        np.testing.assert_array_equal(a["slots"],range(4))
        np.testing.assert_array_equal(a["allocation_rank_selector"],
                                     [[1,0,0,1],[-1]*4,[1,1,-1,-1],[0,0,-1,-1]])
        np.testing.assert_array_equal(a["positive_selector_count_bounds"],[[2,2],[1,3],[2,4],[0,2]])
        a0=a["allocation_rank_amplitude_bounds"]*16384
        np.testing.assert_array_equal(a0[0,:,0],[17259,15555,15555,17259])
        np.testing.assert_array_equal(a0[0,:,0],a0[0,:,1])
        np.testing.assert_array_equal(a0[1],[[12634,17259],[15555,21247],[12634,17259],[15555,21247]])
        self.assertEqual(report["observed_hq_modes"],5)
        self.assertEqual(report["certified_positive_band_instances"],5)
        self.assertEqual(report["words_certifying_positive_energy"],3)
        self.assertEqual(report["exact_selectors_by_rank"],[3,3,1,1])

    def test_empty_unknown_foreign_and_unordered_clock(self):
        with TemporaryDirectory() as temp:
            for ticks in ([],[7,20]):
                words=np.full((len(ticks),20,33),255,np.uint8)
                mask=np.ones_like(words,bool)
                words[:,0,0]=0xf8
                mask[:,0,0]=False
                words[:,1,0]=0xf9
                mask[:,1,32]=False
                report,z=exported(Path(temp),str(len(ticks)),ticks,words,mask)
                self.assertEqual(report["words_with_mode_and_tail"],0)
                self.assertEqual(z["allocation_rank_amplitude_bounds"].shape,(0,4,2))
                self.assertEqual(z["positive_selector_count_bounds"].shape,(0,2))
            with self.assertRaises(ValueError):
                exported(Path(temp),"reverse",[7,6],words,mask)

    def test_no_foreign_service_export(self):
        from test_receive_drm_iq import CLEAR, KCBS, DiversityTests
        harness=DiversityTests()
        for service in ([CLEAR], [], [CLEAR,KCBS]):
            with self.subTest(service=service):
                report,_,_=harness.receive([service],diversity=False)
                self.assertNotIn("direct_hq_ranked_gains",report)
        report,_,_=harness.receive([[KCBS]],diversity=False)
        self.assertEqual(report["direct_hq_ranked_gains"]["file"],"transport/direct-hq-ranked-gains.npz")


if __name__ == "__main__":
    unittest.main()
