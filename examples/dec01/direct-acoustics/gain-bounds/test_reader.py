from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'scripts'))
from evs_direct_gain_bounds import joint_gain_bounds
from evs_direct_gains import _GAIN_TABLE


class GainBoundsTests(unittest.TestCase):
    def test_all_public_rows_and_all_relevant_octet_masks(self):
        for mode,starts in ((0x51,(93,134,178,227)),(0x9b,(93,134,178,227)),(0x5a,(91,139,179,227))):
            for sf,start in enumerate(starts):
                bits=np.zeros((64,264),np.uint8)
                bits[:,start:start+6]=(np.arange(64)[:,None] >> np.arange(5,-1,-1)) & 1
                words=np.packbits(bits,axis=1)
                words[:,0]=mode
                octets=np.unique(np.arange(start,start+6)//8)
                for pattern in range(1<<len(octets)):
                    mask=np.zeros_like(words,bool)
                    mask[:,0]=True
                    mask[:,octets]=((pattern>>np.arange(len(octets)))&1).astype(bool)
                    result=joint_gain_bounds(words,mask)
                    for actual,poisoned in zip(result,joint_gain_bounds(np.where(mask,words,words^255),mask),strict=True):
                        np.testing.assert_equal(actual,poisoned)
                    visible=mask[0,np.arange(start,start+6)//8]
                    self.assertTrue(np.all(result.visible_bits[:,sf]==visible.sum()))
                    if not visible.any():
                        self.assertTrue(np.isnan(result.pitch_min[:,sf]).all())
                        continue
                    signature=bits[:,start:start+6][:,visible]
                    for i,row in enumerate(signature):
                        control=_GAIN_TABLE[(signature==row).all(axis=1)].astype(float)
                        for values,expect in zip(result[1:],(
                                control[:,0].min(),control[:,0].max(),control[:,0].mean(),
                                control[:,1].min(),control[:,1].max(),control[:,1].mean()),strict=True):
                            self.assertEqual(values[i,sf],expect)

    def test_unknown_mode_and_empty(self):
        word=np.full(33,255,np.uint8)
        known=np.ones(33,bool)
        self.assertFalse(joint_gain_bounds(word,known).visible_bits.any())
        word[0]=0x50
        known[0]=False
        self.assertTrue(np.isnan(joint_gain_bounds(word,known).pitch_min).all())
        self.assertEqual(joint_gain_bounds(np.zeros((0,20,33),np.uint8),np.zeros((0,20,33),bool)).pitch_min.shape,(0,20,4))


if __name__=='__main__':
    unittest.main()
