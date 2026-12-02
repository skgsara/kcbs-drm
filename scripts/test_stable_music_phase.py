"""Compare bounded quadrature with the independent full-array oscillator."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
import unittest

import numpy as np

# The original full-array experiment is a separate implementation and is
# deliberately outside the installed receiver's runtime manifest.
SOURCE = Path(__file__).resolve().parents[1] / (
    "examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/"
    "half-hop/bass-phase-origin/anchor.py"
)
spec = spec_from_file_location("stable_music_full_array_control", SOURCE)
reference = module_from_spec(spec)
original_path = sys.path[:]
try:
    spec.loader.exec_module(reference)
finally:
    sys.path[:] = original_path
RATE, HOP, anchored, bass = reference.RATE, reference.HOP, reference.anchored, reference.bass


class StableBassTests(unittest.TestCase):
    def test_run_edges_and_block_boundaries(self):
        rng = np.random.default_rng(20261202)
        for n in (1, 6, bass.BATCH - 1, bass.BATCH, bass.BATCH + 1, 2*bass.BATCH + 3):
            with self.subTest(words=n):
                t = np.arange(n*HOP)
                f = 60 + 22*np.sin(np.arange(n)*.13)
                signal = (1500*np.cos(2*np.pi*78.5*t/RATE) + 50*rng.normal(size=len(t))).astype(np.int16)
                targets = rng.random((n,44))
                expected = anchored(signal, f, targets)[1]
                got = np.empty(len(t))
                bass.write_stable_carrier(got,signal,f,targets)
                np.testing.assert_array_equal(got,expected)
                old = np.concatenate([a for _,a,_ in bass.chunks(signal,f,targets)])
                explicit = np.concatenate([a for _,a,_ in bass.chunks(signal,f,targets,stable_phase=False)])
                np.testing.assert_array_equal(old,explicit)

    def test_silent_broadband(self):
        n=11
        samples=np.zeros(n*HOP)
        result=np.empty_like(samples)
        bass.write_stable_carrier(result,samples,np.full(n,70.),np.ones((n,44)))
        np.testing.assert_array_equal(result,samples)


if __name__=='__main__':
    unittest.main()
