"""Check native word addressing against the original serial 641-value phase stream."""
import numpy as np

N_BINS = 641
seed = [20261202, 0]
full = np.random.Generator(np.random.PCG64(seed)).uniform(-np.pi,np.pi,(83,N_BINS))
for start,stop in ((0,1),(7,23),(25,50),(64,83),(81,83)):
    rng = np.random.PCG64(seed)
    rng.advance(N_BINS*start)
    actual = np.random.Generator(rng).uniform(-np.pi,np.pi,(stop-start,N_BINS))
    np.testing.assert_array_equal(actual, full[start:stop])
# Cross a 32-bit word-coordinate boundary without generating the intervening stream.
first = 2**32 - 5
rng_a, rng_b = np.random.PCG64(seed), np.random.PCG64(seed)
rng_a.advance(N_BINS*first)
rng_b.advance(N_BINS*(first+12))
a = np.random.Generator(rng_a).uniform(-np.pi,np.pi,(22,N_BINS))
b = np.random.Generator(rng_b).uniform(-np.pi,np.pi,(10,N_BINS))
np.testing.assert_array_equal(a[12:], b)
print("Serial and jumped phases match exactly on all six checks.")
