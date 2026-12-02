import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from evs_direct_fd_bwe import fd_bwe_fields, load_levels
from received_acoustic_fields import export_acoustic_fields


class FrequencyExtensionTests(unittest.TestCase):
    def test_class_and_independent_five_ms_regions(self):
        words = np.zeros((1,20,33), np.uint8)
        mask = np.zeros_like(words,bool)
        for slot in range(4):
            words[0,slot,[0,29,30]] = [0x76,0xa7,0xb3]
            mask[0,slot,[0,29,30]] = True
        mask[0,1,30] = False
        mask[0,2,29] = False
        mask[0,3,0] = False
        f = fd_bwe_fields(words,mask)
        np.testing.assert_array_equal(f["bwe_class"][0,:4],[1,1,-1,-1])
        np.testing.assert_array_equal(f["time_indices"][0,:4],[[3,13,9],[3,-1,-1],[-1,-1,-1],[-1,-1,-1]])
        self.assertTrue(np.all(f["spectral_levels_q1"] == -1))
        self.assertTrue(np.all(f["codebook0"] == -1))

    def test_linear_levels_and_public_harmonic_suffix_csv(self):
        words = np.zeros((1,20,33), np.uint8)
        mask = np.zeros_like(words,bool)
        words[0,:4,0] = [0x6d,0xf9,0xf9,0x68]
        words[0,0,[29,30]] = [0x47,0xfc]
        words[0,1,32] = 0x0b
        mask[0,0,[0,29,30]] = True
        mask[0,1,[0,32]] = True
        mask[0,2,0] = True
        mask[0,3,[0,29,30]] = True
        with TemporaryDirectory() as tmp:
            archive, dest = Path(tmp)/"slots.npz", Path(tmp)/"fields.csv"
            np.savez(archive,ticks=[2],direct_octets=words,direct_octet_mask=mask)
            report = export_acoustic_fields(archive,dest)
            with dest.open() as stream:
                bwe, hq, header = list(csv.DictReader(stream))
        self.assertEqual(report["by_field"]["fd_bwe_class"],1)
        self.assertEqual((bwe["branch"],bwe["fd_bwe_class"]),("swb_audio_bwe","normal"))
        self.assertEqual(float(bwe["fd_bwe_level_8150_8550_hz"]),load_levels()[7,126,2]*.5)
        self.assertEqual(bwe["fd_bwe_transient_gain_sf0"],"")
        self.assertEqual((hq["hq_harmonic_lag_0"],hq["hq_harmonic_lag_1"],hq["hq_harmonic_gain_index"]),("1","0","3"))
        self.assertEqual(float(hq["hq_harmonic_noise_amplitude_gain"]),12.589254379272461)
        self.assertEqual(header["hq_class_high_bit"],"1")
        self.assertEqual(header["hq_harmonic_lag_0"],"")
