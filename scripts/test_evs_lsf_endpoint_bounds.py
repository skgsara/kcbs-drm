import tempfile
import unittest
from pathlib import Path

import numpy as np

from evs_lsf_endpoint_bounds import endpoint_bounds, export_endpoint_bounds


class EndpointBoundsTests(unittest.TestCase):
    def test_origins_and_native_coordinate_gaps(self):
        words = np.zeros((10,33),np.uint8)
        words[:,0] = [0x5a,0x59,0x58,0x50,0x98,0x58,0x74,0x58,0x5b,0x58]
        mask = np.broadcast_to(np.arange(33)%3!=1,words.shape).copy()
        coords = np.array([80,81,83,84,85,86,87,88,89,90])
        low,high,origin = endpoint_bounds(words,mask,coords)
        np.testing.assert_array_equal(origin,[1,3,0,0,2,3,0,0,1,3])
        present = origin!=0
        self.assertTrue(np.all((70<=low[present]) & (low[present]<=high[present]) & (high[present]<=6330)))
        self.assertTrue(np.all(np.diff(low[present],axis=-1)>=70))
        self.assertTrue(np.all(np.diff(high[present],axis=-1)>=70))
        self.assertTrue(np.isnan(low[~present]).all())
        for actual, expected in zip(endpoint_bounds(np.where(mask,words,np.uint8(255)),mask,coords),
                                    (low,high,origin),strict=True):
            np.testing.assert_array_equal(actual,expected)

    def test_unknown_lattice_or_mode_breaks_prediction(self):
        words=np.zeros((5,33),np.uint8)
        words[:,0]=[0x5a,0x5a,0x58,0x5b,0x58]
        mask=np.ones(words.shape,bool)
        mask[1,1:]=False
        mask[3,0]=False
        np.testing.assert_array_equal(endpoint_bounds(words,mask,np.arange(5))[2],[1,0,0,0,0])
        for bad in (np.ones(5,int),np.arange(5)[::-1],np.arange(4),np.arange(5,dtype=float)):
            with self.assertRaises(ValueError):
                endpoint_bounds(words,mask,bad)

    def test_empty_projection_and_exclusive_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            proj=root/'direct.npz'
            out=root/'output.npz'
            np.savez(proj,ticks=np.empty(0,np.int64),direct_octets=np.empty((0,20,33),np.uint8),
                     direct_octet_mask=np.zeros((0,20,33),bool))
            meta=export_endpoint_bounds(proj,out)
            self.assertEqual(meta['frames_with_bounds'],0)
            with np.load(out,allow_pickle=False) as z:
                self.assertEqual(z['lower_hz'].shape,(0,16))
                self.assertEqual(z['upper_hz'].dtype,np.uint16)
            with self.assertRaises(FileExistsError):
                export_endpoint_bounds(proj,out)

    def test_native_coordinates_survive_narrow_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            projection = Path(directory) / 'direct.npz'
            output = Path(directory) / 'bounds.npz'
            words = np.zeros((2, 20, 33), np.uint8)
            words[..., 0] = 0x50
            mask = np.broadcast_to(np.arange(33) % 3 != 1, words.shape)
            for invalid in ([13, 12], [-1, 0], [0, 3 * 0xffffffff + 3]):
                np.savez(projection, ticks=invalid, direct_octets=words, direct_octet_mask=mask)
                with self.assertRaises(ValueError):
                    export_endpoint_bounds(projection, output)
            np.savez(projection, ticks=np.array([12, 13], np.uint8), direct_octets=words, direct_octet_mask=mask)
            self.assertEqual(export_endpoint_bounds(projection, output)['frames_with_bounds'], 39)
            with np.load(output, allow_pickle=False) as saved:
                self.assertEqual(list(saved['ticks'][18:21]), [12, 13, 13])


if __name__=='__main__':
    unittest.main()
