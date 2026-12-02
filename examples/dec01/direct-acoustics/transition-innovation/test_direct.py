"""Targeted receipt and coordinate tests for direct transition excitation."""
from pathlib import Path
import sys
import unittest
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "scripts"))
from evs_transition_innovation import transition_innovation
from impulses import first_subframe


class TransitionInnovation(unittest.TestCase):
    def test_public_arithmetic_tracks(self):
        w = np.zeros((3,33), np.uint8)
        w[:,0] = [0x60, 0x61, 0x62]
        m = np.broadcast_to(np.arange(33) % 3 != 1, w.shape)
        s, k = transition_innovation(w, m)
        # Zero rank on a one-pulse track => +1 at its first position;
        # zero rank on a two-pulse track => coincident +2 at its first.
        self.assertTrue(k[0,0,2] and k[1,0,0])
        self.assertEqual((s[0,0,2], s[1,0,0]), (1,2))
        self.assertTrue(k[2,0,0::4].all() and k[2,0,3::4].all())
        self.assertEqual((s[2,0,0], s[2,0,3]), (2,1))
        self.assertEqual(np.count_nonzero(s[2,0,0::4]), 1)
        m = m.copy()
        m[2,11] = False
        _, incomplete = transition_innovation(w, m)
        self.assertFalse(incomplete[2,0,0] or incomplete[2,0,3])

    def test_hidden_values_and_unknown_rows(self):
        data = np.random.default_rng(18)
        w = data.integers(0,256,(64,33),np.uint8)
        w[:,0] = np.tile([0x60,0x61,0x62,0x63],16)
        physical = np.broadcast_to(np.arange(33)%3 != 1, w.shape)
        m = physical & (data.random(w.shape) > .15)
        m[0] = False
        w[1,0] = 0x66
        changed = np.where(m,w,w ^ 255)
        for a,b in zip(transition_innovation(w,m), transition_innovation(changed,m)):
            np.testing.assert_array_equal(a,b)
            self.assertFalse(a[:2].any())
        s, k = transition_innovation(w,m)
        full_s, full_k = transition_innovation(w,physical)
        self.assertTrue(np.all(full_k[k]))
        np.testing.assert_array_equal(s[k], full_s[k])
        for a,b in zip(transition_innovation(w,physical),
                       transition_innovation(np.where(physical,w,w^255),np.ones_like(w,bool))):
            np.testing.assert_array_equal(a,b)

    def test_impulse_uncertainty(self):
        w = np.zeros((4,33),np.uint8)
        w[:,0] = [0x61,0x61,0x62,0x63]
        w[1,8] = 0x87
        w[3,8:10] = [20,128]  # center 41
        m = np.broadcast_to(np.arange(33)%3 != 1,w.shape).copy()
        facts = first_subframe(w,m)
        self.assertEqual(facts["source_row_61"].tolist(), [0,1])
        self.assertEqual(np.flatnonzero(facts["center_mask"][0]).tolist(), [0,32])
        self.assertEqual(np.flatnonzero(facts["center_mask"][1]).tolist(), [16,33,48])
        self.assertEqual(facts["sign_bit"].tolist(),[0,1])
        self.assertEqual(facts["gain_index"].tolist(),[0,-1])
        self.assertEqual(facts["post_exact"].sum(axis=1).tolist(),[33,64])
        m[1,8] = False
        m[3,9] = False
        partial = first_subframe(w,m)
        self.assertEqual(partial["source_row_61"].tolist(), [0])
        self.assertEqual(partial["source_row_00"].tolist(), [2])


if __name__ == "__main__":
    unittest.main()
