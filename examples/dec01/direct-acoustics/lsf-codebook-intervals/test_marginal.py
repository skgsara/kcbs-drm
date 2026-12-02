import unittest
import numpy as np
from marginal import BoundaryRanks,circular_statistics


class MarginalTests(unittest.TestCase):
    def test_uniform_distributions_of_synthetic_codebook(self):
        rng = np.random.default_rng(443)
        width = 9
        domain = np.arange(1 << width)
        for divisor in (7, 16, 27):
            rows = rng.uniform(-5, 10,(divisor,3)).astype(np.float32)
            count = (len(domain)+divisor-1)//divisor
            for mask in (0, 1, 170, 257, 333, 506, 511):
                ranks = BoundaryRanks(count,divisor,width,mask)
                table = circular_statistics(rows,width,mask)
                for fixed in np.unique(domain & mask):
                    allowed = domain[(domain & mask)==fixed]
                    q, r = allowed//divisor, allowed%divisor
                    np.testing.assert_array_equal(ranks.counts(0,count-1,fixed),np.bincount(q,minlength=count))
                    sample = rows[r]
                    np.testing.assert_allclose(table[fixed%divisor], [sample.min(axis=0),sample.mean(axis=0,dtype=float),
                                                                      sample.max(axis=0)],rtol=1e-10,atol=1e-12)


if __name__=='__main__':
    unittest.main()
