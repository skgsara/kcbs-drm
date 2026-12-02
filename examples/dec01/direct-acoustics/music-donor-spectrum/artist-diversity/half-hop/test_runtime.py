"""Regression checks for bounded native-clock agreement with the sealed research renderer."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from threadpoolctl import threadpool_limits

import half_hop_runtime as runtime
import halfhop as research


class HalfHopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = runtime.load_models()

    def setUp(self):
        self.rng = np.random.default_rng(2026120307)

    def words(self,n):
        words = self.rng.integers(0,256,size=(n,33),dtype=np.uint8)
        words[:,~research.refine.VISIBLE] = 0
        return words

    def test_overlap_extents_and_phase_margins(self):
        weights = self.models[-1]
        for n in (1,2,511,512,513,1047):
            with self.subTest(words=n),threadpool_limits(limits=1):
                words = self.words(n)
                pcm = self.rng.integers(-4500,4500,(n,640),dtype=np.int16)
                prior = self.rng.normal(0,1,(n,26))
                modes,fields = research.refine.frames(words)
                direct = np.column_stack((np.nan_to_num(modes),np.nan_to_num(fields),np.isfinite(fields)))
                adjustment = research.corrections(pcm,prior,direct,weights)["corrected"]
                expected = research.project(pcm,adjustment,float(weights["strength"]))
                blocks = list(runtime.correct_signed(words,pcm,prior,weights))
                self.assertLessEqual(max(map(len,blocks)),512)
                np.testing.assert_array_equal(expected,np.concatenate(blocks))

    def test_visible_words_and_input_checks(self):
        native = np.arange(4218330090,4218330111,dtype="int64")
        words = self.words(len(native))
        filled = words.copy()
        filled[:,~research.refine.VISIBLE] = 173
        clean = np.concatenate(list(runtime.synthesize(words,native,self.models)))
        self.assertEqual(clean.shape,(len(words),640))
        self.assertEqual(clean.dtype,np.int16)
        with self.assertRaises(ValueError):
            list(runtime.synthesize(filled,native,self.models))
        with self.assertRaises(ValueError):
            list(runtime.synthesize(words,native[::-1],self.models))
        self.assertEqual(list(runtime.synthesize(words[:0],native[:0],self.models)),[])

    def test_absent_projection(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path/"report.json").write_text(json.dumps({"services":[]}))
            self.assertEqual(runtime.render_received(path,path/"audio")["status"],"no_kcbs_projection")
            self.assertFalse((path/"audio").exists())


if __name__=="__main__":
    unittest.main()
