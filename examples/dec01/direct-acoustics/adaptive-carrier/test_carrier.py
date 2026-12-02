"""Check the acoustic recurrence, cross-frame memory and direct observation boundary."""
import unittest

import numpy as np

from score_adaptive import Feedback, observed_inputs, previous, resynthesize, shuffle_feedback


class CarrierTest(unittest.TestCase):
    def test_fractional_delay_across_frame_and_centered_filter(self):
        samples = np.zeros((2, 256))
        samples[0, 240] = 2.
        base = previous.Carrier(samples, np.ones(2, bool), np.array([0x50, 0x50]))
        enabled = np.zeros((2, 4), bool)
        enabled[1, 0] = True
        f = Feedback(np.full((2, 4), 32.5), np.ones((2, 4)), np.ones((2, 4), np.int8),
                     np.zeros((2, 4), int), enabled)
        wave = resynthesize(base, f).pulses.ravel()
        np.testing.assert_array_equal(wave[270:276], [0., 0., 1., 1., 0., 0.])
        f.selector[1, 0] = 0
        filt = resynthesize(base, f).pulses.ravel()
        np.testing.assert_allclose(filt[270:276], [0., .18, .82, .82, .18, 0.], atol=1e-14)

    def test_opaque_octets_cannot_affect_feedback_or_pulses(self):
        rng = np.random.default_rng(342)
        words = rng.integers(0, 256, (100, 33), dtype=np.uint8)
        words[:, 0] = np.resize([0x50, 0x53, 0x58, 0x5a, 0x75, 0xff], 100)
        mask = np.broadcast_to(np.arange(33) % 3 != 1, words.shape)
        changed = np.where(mask, words, words ^ 255).astype(np.uint8)
        a, ap = observed_inputs(words, mask)
        b, bp = observed_inputs(changed, mask)
        for name in ("lag", "selector", "gain", "gain_source", "enabled"):
            np.testing.assert_equal(getattr(ap, name), getattr(bp, name))
        np.testing.assert_array_equal(a.pulses, b.pulses)
        np.testing.assert_array_equal(resynthesize(a, ap).pulses, resynthesize(b, bp).pulses)

    def test_shuffled_tuple_preserves_stratum_and_missingness(self):
        n = 40
        mode = np.repeat((0x50, 0x51), n // 2)
        source = np.broadcast_to([0, 0, 2, 2], (n,4)).copy()
        f = Feedback(np.arange(n*4).reshape(n,4) + 20., np.arange(n*4).reshape(n,4)/100.,
                     np.resize([0, 1, 0], (n,4)), source, np.ones((n,4), bool))
        f.enabled[3::7] = False
        control, changed = shuffle_feedback(f, mode, 0)
        self.assertGreater(changed, 0)
        np.testing.assert_array_equal(control.enabled, f.enabled)
        for m in np.unique(mode):
            for s in range(4):
                rows = (mode == m) & f.enabled[:, s]
                for field in ("lag", "gain", "selector"):
                    np.testing.assert_array_equal(np.sort(getattr(f, field)[rows, s]),
                                                  np.sort(getattr(control, field)[rows, s]))


if __name__ == "__main__":
    unittest.main()
