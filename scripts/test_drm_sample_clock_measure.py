"""Exercise RF-only clock decisions including large offsets without guard drift."""
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import soundfile as sf

from drm_sample_clock_measure import PILOTS, RATE, _Boundary, _pair_summary, _qualify, survey


def signal(path, ppm, common):
    # Independent B-mode guard structure stays on the nominal clock. Only
    # the three continuous reference lines carry the injected slope.
    rng = np.random.default_rng(6140)
    count = 16*RATE
    t = np.arange(count)/RATE
    with sf.SoundFile(path,'w',samplerate=RATE,channels=2,subtype='FLOAT') as dest:
        for i in range(8):
            symbols = rng.normal(size=(count//320,256)) + 1j*rng.normal(size=(count//320,256))
            iq = np.column_stack((symbols[:,-64:],symbols)).ravel()*.13
            for hz in PILOTS:
                iq += .035*np.exp(2j*np.pi*(hz*(1+ppm/1e6)+common)*(16*i+t))
            dest.write(np.column_stack((iq.real,iq.imag)))


class SurveyTests(unittest.TestCase):
    def test_frequency_only_and_common_shift(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)/'iq.wav'
            for ppm in (-450,0):
                signal(path,ppm,11)
                r = survey(path)
                self.assertEqual(r['windows'],8)
                self.assertEqual(r['mode'],'B')
                self.assertGreaterEqual(r['guard_support'],.6)
                self.assertFalse(all(r['gates'].values()))
                self.assertEqual(r['qualification'],'pilot_spacing' if ppm else None)
                if ppm:
                    self.assertAlmostEqual(r['discovery_ppm'],ppm,delta=1)
                    ratio = Fraction(1+r['discovery_ppm']/1e6).limit_denominator(100000)
                    self.assertEqual(r['correction_ratio'],[ratio.numerator,ratio.denominator])
                else:
                    self.assertIsNone(r['correction_ratio'])

    def test_short_input_and_silence(self):
        with TemporaryDirectory() as directory:
            for rate,frames in ((11998,1500),(48000,48000*16)):
                path = Path(directory)/'silent.flac'
                sf.write(path,np.zeros((frames,2),np.int16),rate,format='FLAC')
                r = survey(path)
                self.assertEqual(r['windows'],frames//(16*rate))
                self.assertIsNone(r['qualification'])
                self.assertIsNone(r['correction_ratio'])
                self.assertEqual(r['guard_support'],0.)

    def test_unwrapping_and_loss_of_guard(self):
        history = _Boundary()
        for sec in range(0,72,2):
            history.update(sec,(3-sec//2)%320)
        first = history.summary()
        self.assertEqual(first['ppm'],1e6/(2*RATE))
        history.update(72,None)
        for sec in range(74,98,2):
            history.update(sec,19)
        self.assertEqual(history.summary(),first)

    def test_rank_summaries(self):
        sample = np.array([np.nan,8.,-20.,3.,1.,np.nan,5.,8.,-2.])
        expected = np.nanquantile(sample,[.1,.5,.9])
        result = _pair_summary(sample)
        np.testing.assert_allclose([result['p10_p90'][0],result['median'],result['p10_p90'][1]],expected)
        self.assertEqual(result['n'],7)

    def test_limited_pilot_support_cannot_qualify(self):
        rates = {'early':dict(ppm=None,pairs=0),'late':dict(ppm=None,pairs=0)}
        pairs = {t:{k:dict(n=4,median=300.) for k in ('750-3000','750-2250','2250-3000')}
                 for t in rates}
        self.assertIsNone(_qualify(.59,rates,pairs)['qualification'])
        pairs['late']['750-3000']['median']=325.
        self.assertIsNone(_qualify(1.,rates,pairs)['qualification'])
        pairs['late']['750-3000']['median']=300.
        pairs['early']['2250-3000']['n']=3
        self.assertIsNone(_qualify(1.,rates,pairs)['qualification'])


if __name__=='__main__':
    unittest.main()
