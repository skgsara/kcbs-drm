import unittest
from unittest.mock import patch

import numpy as np

from render import voiced_carrier


class KnownTrackCarrier(unittest.TestCase):
    def test_exact_pre_gain_tracks_and_noise_repeat(self):
        lags = np.full((1,4,2),64.)
        gains = np.zeros((1,3))
        corrections = np.ones_like(gains)
        positions, signs = np.array([[7,10,55]]), np.array([[-1,+1,-1]])
        with patch('render.resample_poly',lambda data,up,down:data):
            wave=voiced_carrier(lags,gains,corrections,positions,signs,33).reshape(4,64)
            repeat=voiced_carrier(lags,gains,corrections,positions,signs,33).reshape(4,64)
        np.testing.assert_array_equal(wave,repeat)
        for sf,track,stride,col in [(2,1,2,0),(3,2,4,1),(3,3,4,2)]:
            target=np.zeros(64)
            target[positions[0,col]]=signs[0,col]
            np.testing.assert_array_equal(wave[sf,track::stride],target[track::stride])
        self.assertEqual(np.count_nonzero(wave[2,::2]),32)
        self.assertEqual(np.count_nonzero(wave[3,::4]),16)


if __name__=='__main__':
    unittest.main()
