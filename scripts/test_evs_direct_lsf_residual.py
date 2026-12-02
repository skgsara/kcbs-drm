import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from evs_direct_lsf_residual import export_lsf_residual, lsf_residual


class LsfResidualTests(unittest.TestCase):
    def test_partial_mask_and_original_mode(self):
        words = np.zeros((3,2,33),np.uint8)
        words[...,0] = np.array([[0x50,0x99],[0x50,0x99],[0x58,0x60]])
        words[...,3] = 216
        words[...,5] = 58
        mask = np.zeros_like(words,bool)
        mask[...,[0,3,5]] = True
        mask[1,0,3] = False  # no usable prefix
        mask[1,1,0] = False  # missing header
        fields = lsf_residual(words,mask)
        self.assertEqual(fields['leader'][0].tolist(),[22,22])
        self.assertEqual(fields['scale'][0,0],np.float32(.712))
        self.assertAlmostEqual(fields['squared_norm'][0,0],6.083328211853029)
        self.assertEqual(fields['coordinate_sign'][0,0].tolist(),[0,0,0,0,-1,1,1,0])
        self.assertTrue(np.isnan(fields['scale'][1]).all())
        self.assertFalse(fields['coordinate_sign_mask'][1].any())
        self.assertFalse(fields['leader_mask'][2,1])
        words[~mask] ^= np.uint8(255)
        poisoned = lsf_residual(words,mask)
        for name in fields:
            np.testing.assert_array_equal(poisoned[name],fields[name])

    def test_zero_leader_full_word_and_outside_codebook(self):
        for mode in (0x50,0x98,0x58,0x5a):
            word = np.zeros(33,np.uint8)
            word[0] = mode
            mask = np.ones(33,bool)
            result = lsf_residual(word,mask)
            self.assertTrue(result['leader_mask'])
            self.assertEqual((result['leader'],result['scale'],result['squared_norm']),(-1,0,0))
            self.assertFalse(result['coordinate_sign_mask'].any())
            word[1:] = 255
            result = lsf_residual(word,mask)
            self.assertFalse(result['scale_mask'] or result['leader_mask'] or result['squared_norm_mask'])

    def test_empty_and_sparse_archives(self):
        for ticks,expected in (([],0),([300],0),([301,305],1)):
            words = np.zeros((len(ticks),20,33),np.uint8)
            mask = np.zeros_like(words,bool)
            if expected:
                # A dropout leaves only these three octets in this 20 ms slot.
                words[1,18,[0,3,5]] = [0x99,216,58]
                mask[1,18,[0,3,5]] = True
                words[0,0] = words[1,18]  # unreceived duplicate
            with TemporaryDirectory() as tmp:
                source,out = Path(tmp)/'slots.npz',Path(tmp)/'direct-lsf-residual.npz'
                np.savez(source,ticks=np.array(ticks,dtype=np.int64),direct_octets=words,direct_octet_mask=mask)
                report = export_lsf_residual(source,out)
                with np.load(out,allow_pickle=False) as saved:
                    self.assertEqual(saved['ticks'].tolist(),[305] if expected else [])
                    self.assertEqual(saved['slots'].tolist(),[18] if expected else [])
                    self.assertEqual(saved['mode_octets'].tolist(),[0x99] if expected else [])
                    self.assertEqual(saved['coordinate_sign'].shape,(expected,8))
                    for key in ('squared_norm','scale'):
                        np.testing.assert_array_equal(saved[key+'_mask'],np.isfinite(saved[key]))
                    np.testing.assert_array_equal(saved['leader_mask'],saved['leader'] != -2)
                    np.testing.assert_array_equal(saved['coordinate_sign_mask'],saved['coordinate_sign'] != 0)
                    self.assertEqual(json.loads(str(saved['field_definitions'])),report['fields'])
            self.assertEqual(report['slots_with_fields'],expected)
            self.assertEqual(report['coordinate_signs'],3*expected)
            self.assertEqual(report['by_coordinate_sign'],[0,0,0,0,expected,expected,expected,0])


if __name__ == '__main__':
    unittest.main()
