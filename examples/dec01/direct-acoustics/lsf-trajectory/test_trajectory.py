import unittest

import numpy as np

from model import lsp_to_lpc, smooth, poles


class TrajectoryTests(unittest.TestCase):
    def test_smoothing_matches_known_linear_trajectory_and_keeps_gap(self):
        rows=np.arange(7)
        coords=np.array([40,41,42,60,61,62,90])
        target=np.array([2,3,4,21,18,15,17],float)[:,None]
        delta=np.r_[0,np.diff(target[:,0])][:,None]
        delta[[0,3,6]]=999
        got=smooth(target,delta,coords,rows)
        np.testing.assert_allclose(got,target,rtol=1e-14,atol=1e-14)
        perturbed=target.copy()
        perturbed[3:6]+=50
        changed=smooth(perturbed,delta,coords,rows)
        np.testing.assert_allclose(changed[:3],got[:3])
        np.testing.assert_equal(changed[-1],got[-1])

    def test_lsfs_of_identity_polynomial(self):
        lsf=np.arange(1,17)*6400/17
        actual=lsp_to_lpc(np.cos(np.pi*lsf/6400))
        self.assertAlmostEqual(actual[0],1.)
        np.testing.assert_allclose(actual[1:],0,rtol=0,atol=1e-12)

    def test_known_two_resonances_and_bandwidth_rejection(self):
        freqs=np.array([500,1450,1800,3700])
        widths=np.array([80,120,850,60])
        r=np.exp(-np.pi*widths/12800+2j*np.pi*freqs/12800)
        poly=np.poly(np.r_[r,r.conj()]).real
        np.testing.assert_allclose(poles(poly[None,:]),[[500,1450]],atol=1e-7)


if __name__=='__main__':
    unittest.main()
