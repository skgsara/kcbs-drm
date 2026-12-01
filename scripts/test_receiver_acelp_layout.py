"""Receiver-only equivalence for unsharpened GENERIC field allocation."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from received_acoustic_fields import export_acoustic_fields
from received_innovation import export_innovation
from receiver_acelp_layout import core_field_words


class UnsharpenedGeneric(unittest.TestCase):
    def test_adapter_is_for_observed_modes_only_and_preserves_source(self):
        words = np.arange(256*33, dtype=np.uint8).reshape(256,33)
        words[:,0] = np.arange(256)
        original = words.copy()
        mask = np.ones_like(words,bool)
        mask[0x99,0] = False
        actual = core_field_words(words,mask)
        expected = original.copy()
        expected[[0x98,0x9a,0x9b],0] = [0x50,0x52,0x53]
        np.testing.assert_array_equal(actual,expected)
        np.testing.assert_array_equal(words,original)

    def test_receiver_keeps_mode_and_field_masks(self):
        words = np.zeros((1,20,33),np.uint8)
        known = np.zeros_like(words,bool)
        for shape in range(4):
            rng = np.random.default_rng(shape)
            same = rng.integers(0,256,33,dtype=np.uint8)
            for offset, selector in ((0,0x50),(4,0x98)):
                slot = shape+offset
                words[0,slot] = same
                words[0,slot,0] = selector+shape
                known[0,slot, :] = True
                known[0,slot,1::3] = False
        words[0,8] = words[0,4]
        known[0,8] = known[0,4]
        known[0,8,0] = False
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            p = d/'source.npz'
            np.savez(p,ticks=[3],direct_octets=words,direct_octet_mask=known)
            export_acoustic_fields(p,d/'fields.csv')
            export_innovation(p,d/'pulse.npz')
            with (d/'fields.csv').open() as stream:
                rows = list(csv.DictReader(stream))
            with np.load(d/'pulse.npz') as pulse:
                np.testing.assert_array_equal(pulse['slots'],np.arange(8))
                np.testing.assert_array_equal(pulse['mode_octets'],words[0,:8,0])
                for name in ('pulses','known_tracks'):
                    np.testing.assert_array_equal(pulse[name][:4],pulse[name][4:])
        self.assertEqual(len(rows),8)
        for i in range(4):
            sharpened, plain = rows[i], rows[i+4]
            self.assertEqual(plain['mode_hex'],f'{0x98+i:02X}')
            self.assertEqual(plain['branch'],'swb_generic_tbe_unsharpened')
            self.assertTrue(plain['midframe_pitch_index'] and plain['joint_gain_index_sf0'])
            for key in set(sharpened)-{'mode_hex','branch','cycle'}:
                self.assertEqual(plain[key],sharpened[key],key)


if __name__=='__main__':
    unittest.main()
