from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from evs_direct_gain_bounds import export_gain_bounds, joint_gain_bounds
from evs_direct_gains import _GAIN_TABLE


class DirectGainBoundsTests(unittest.TestCase):
    def test_exact_public_table_and_poisoned_partial_field(self):
        words = np.zeros((64,33),np.uint8)
        words[:,0] = 0x9b
        words[:,16] = np.arange(64) >> 4
        words[:,17] = (np.arange(64) & 15) << 4
        known = np.ones(words.shape,bool)
        exact = joint_gain_bounds(words,known)
        np.testing.assert_array_equal(exact.pitch_mean[:,1],_GAIN_TABLE[:,0])
        np.testing.assert_array_equal(exact.correction_min[:,1],_GAIN_TABLE[:,1])
        known[:,16] = False
        partial = joint_gain_bounds(words,known)
        for actual,poison in zip(partial,joint_gain_bounds(np.where(known,words,words^255),known),strict=True):
            np.testing.assert_equal(actual,poison)
        for i in range(16):
            rows = _GAIN_TABLE[i::16].astype(float)
            self.assertEqual(partial.visible_bits[i,1],4)
            self.assertEqual(partial.pitch_min[i,1],rows[:,0].min())
            self.assertEqual(partial.pitch_max[i,1],rows[:,0].max())
            self.assertEqual(partial.correction_mean[i,1],rows[:,1].mean())

    def test_archive_excludes_full_and_unobserved_and_keeps_subframe_coordinates(self):
        words = np.zeros((2,20,33),np.uint8)
        known = np.zeros_like(words,bool)
        words[0,0,0] = 0x50              # entirely observed, excluded
        known[0,0] = True
        words[0,1,0] = 0x60              # unsupported mode, excluded
        known[0,1] = True
        words[1,11,[0,17,29]] = [0x9b,0xa0,0x80]
        known[1,11,[0,17,29]] = True      # four bits of sf1 and one bit of sf3
        words[1,12] = words[1,11]
        known[1,12,17] = True            # missing header
        with TemporaryDirectory() as temp:
            source,archive = Path(temp)/'projection.npz', Path(temp)/'bounds.npz'
            np.savez(source,ticks=[300,304],direct_octets=words,direct_octet_mask=known)
            result = export_gain_bounds(source,archive)
            self.assertEqual((result['slots_with_fields'],result['bounded_subframes']),(1,2))
            self.assertEqual(result['by_subframe'],[0,1,0,1])
            self.assertEqual(result['by_visible_bits'],{'1':1,'2':0,'3':0,'4':1,'5':0})
            with np.load(archive,allow_pickle=False) as saved:
                self.assertEqual(saved['ticks'].tolist(),[304,304])
                self.assertEqual(saved['slots'].tolist(),[11,11])
                self.assertEqual(saved['subframes'].tolist(),[1,3])
                self.assertEqual(saved['mode_octets'].tolist(),[0x9b,0x9b])
                self.assertEqual(saved['visible_bits'].tolist(),[4,1])
                for i,rows in enumerate((_GAIN_TABLE[10::16],_GAIN_TABLE[1::2])):
                    for column,name in ((0,'pitch_gain'),(1,'innovation_factor')):
                        self.assertEqual(saved[name+'_min'][i],rows[:,column].min())
                        self.assertEqual(saved[name+'_max'][i],rows[:,column].max())
                        self.assertEqual(saved[name+'_uniform_mean_estimate'][i],rows[:,column].astype(float).mean())
            with self.assertRaises(FileExistsError):
                export_gain_bounds(source,archive)

    def test_empty_reception(self):
        for count in (0,1):
            words = np.full((count,20,33),0x50,np.uint8)
            with TemporaryDirectory() as temp:
                source,archive = Path(temp)/'in.npz',Path(temp)/'out.npz'
                np.savez(source,ticks=np.arange(count),direct_octets=words,direct_octet_mask=np.zeros_like(words,bool))
                report = export_gain_bounds(source,archive)
                self.assertEqual(report['bounded_subframes'],0)
                with np.load(archive,allow_pickle=False) as saved:
                    self.assertEqual(saved['visible_bits'].shape,(0,))
                    self.assertEqual(saved['pitch_gain_uniform_mean_estimate'].shape,(0,))


if __name__=='__main__':
    unittest.main()
