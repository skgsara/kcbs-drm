import importlib.util
from pathlib import Path
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location('registered_band_fusion', Path(__file__).with_name('score.py'))
fusion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fusion)
HOP, STUDIED, spectral, synthesize = fusion.HOP, fusion.STUDIED, fusion.spectral, fusion.synthesize


class FusionTests(unittest.TestCase):
    def test_missing_carrier_replays_original(self):
        rng = np.random.default_rng(443)
        bands = rng.uniform(2,4,(133,32)).astype(np.float32)
        for wave,eligible in [(np.zeros(len(bands)*HOP),np.ones(len(bands),bool)),
                              (rng.normal(size=len(bands)*HOP),np.zeros(len(bands),bool))]:
            output, audit = synthesize(bands,wave,eligible,0)
            baseline = spectral.synthesize(bands,0)
            for k in ('noise','phase','normalized'):
                np.testing.assert_array_equal(output[k],baseline)
            self.assertEqual(audit['substituted_fft_bins'],0)

    def test_active_spectral_rows_preserve_power(self):
        rng = np.random.default_rng(443)
        bands = rng.uniform(2,4,(17,32)).astype(np.float32)
        use = np.arange(len(bands)) % 2 == 0
        result,audit = synthesize(bands,rng.normal(size=HOP*len(use)),use,2)
        self.assertEqual(audit['substituted_fft_bins'],int(use.sum())*sum(map(len,STUDIED)))
        self.assertLess(audit['maximum_relative_band_power_error'],1e-12)
        self.assertTrue(np.any(result['normalized']!=result['phase']))


if __name__=='__main__':
    unittest.main()
