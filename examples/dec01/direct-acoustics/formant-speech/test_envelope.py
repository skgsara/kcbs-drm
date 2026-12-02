"""Synthetic receiver-side tests for subframe timing, absence of hidden inputs and band gain."""
import unittest
import numpy as np

from envelope import CENTERS, DIRECT, GAIN_BASIS, RATE, acoustic_features, framed, render, spectrum


class TestAcousticCorrection(unittest.TestCase):
    def test_identity_and_clock(self):
        for words in (1,2,19):
            x = np.random.default_rng(words).integers(-12000,12000,words*640,dtype=np.int16)
            frames = framed(x)
            # Within each analysis frame, sample 320 is its center, 2.5 ms
            # after the start of the matching subframe at 32 kHz.
            np.testing.assert_array_equal(frames[:,320],x[80::160])
            got,n = render(x,np.zeros((4*words,len(CENTERS))))
            np.testing.assert_array_equal(got,x)
            self.assertEqual(n,0)

    def test_known_passband_tone(self):
        t = np.arange(120*640)/RATE
        low = np.rint(6000*np.cos(2*np.pi*1000*t)).astype('<i2')
        high = np.rint(6000*np.cos(2*np.pi*8000*t)).astype('<i2')
        gain = np.full((len(low)//160,len(CENTERS)),np.log(1.25))
        y,clipped = render(low,gain)
        sl = slice(640,-640)
        np.testing.assert_allclose(y[sl],1.25*low[sl],atol=2)
        self.assertEqual(clipped,0)
        z,_ = render(high,gain)
        np.testing.assert_allclose(z[sl],high[sl],atol=1)
        self.assertEqual(float(GAIN_BASIS[:,0].max()),0.)

    def test_received_only(self):
        words = np.zeros((12,33),np.uint8)
        words[:,0] = np.repeat([0x50,0x58,0x98,0x74],3)
        bands=spectrum(np.zeros(12*640,dtype='<i2'))
        x,take=acoustic_features(words,bands)
        self.assertTrue(np.isfinite(x).all())
        np.testing.assert_array_equal(take,np.repeat([True,False],[36,12]))
        words[:,~DIRECT]=255
        with self.assertRaises(ValueError):
            acoustic_features(words,bands)


if __name__=='__main__':
    unittest.main()
