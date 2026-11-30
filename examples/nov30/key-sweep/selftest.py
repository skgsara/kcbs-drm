"""Check seedscan's generators against independent implementations on this machine.

    python selftest.py SEEDSCAN_BINARY

glibc random/rand_r/mrand48 come from the C library through ctypes, Python's MT from `random`, NumPy's
legacy MT seeding from `numpy.random.RandomState`, and the published first outputs of the other generators.
Exits nonzero on any mismatch.
"""
import ctypes
import random
import subprocess
import sys

import numpy as np

KNOWN = {  # independent published first outputs
    ('msvc_rand', 1): [41, 18467, 6334],
    ('ansi_rand', 1): [16838, 5758, 10113],
    ('borland_rand', 1): [346, 130, 10982],
    ('minstd16807', 1): [16807, 282475249, 1622650073],
    ('minstd48271', 1): [48271, 182605794, 1291394886],
    ('mt19937_genrand', 5489): [3499211612, 581869302, 3890346734],
    ('java_random', 42): [(-1170105035) & 0xffffffff],
    ('dotnet_random', 0): [1559595546],
    ('dotnet_random', 1): [534011718],
    ('xorshift32', 0): [723471715],
    ('splitmix64', 0): [0xE220A8397B1DCDAF],
    # std::mt19937(std::seed_seq{s}) from libstdc++ (g++ 13) on this machine
    ('mt19937_seedseq', 1): [853323747, 2396352728, 3025954838],
    ('mt19937_seedseq', 42): [2614276261, 2440701700, 3212928052],
    ('mt19937_seedseq', 0): [1529278401, 1377812627, 18815962],
}


def main(binary):
    rows = {}
    for line in subprocess.run([binary, '--selftest'], capture_output=True, text=True, check=True).stdout.split('\n'):
        if line:
            g, s, *v = line.split()
            rows[(g, int(s))] = [int(x) for x in v]
    libc = ctypes.CDLL('libc.so.6')
    libc.random.restype = ctypes.c_long
    libc.mrand48.restype = ctypes.c_long
    libc.rand_r.restype = ctypes.c_int
    bad = 0
    for s in (1, 42, 5489, 0):
        libc.srandom(ctypes.c_uint(s))
        ref = {'glibc_random': [libc.random() for _ in range(3)]}
        st = ctypes.c_uint(s)
        ref['glibc_rand_r'] = [libc.rand_r(ctypes.byref(st)) for _ in range(3)]
        libc.srand48(ctypes.c_long(s))
        ref['drand48_mrand'] = [libc.mrand48() & 0xffffffff for _ in range(3)]
        r = random.Random(s)
        ref['mt19937_python'] = [r.getrandbits(32) for _ in range(3)]
        ref['mt19937_genrand'] = [int(x) for x in np.random.RandomState(s).randint(0, 2**32, 3, dtype=np.uint64)]
        for g, v in ref.items():
            ok = rows[(g, s)] == v
            bad += not ok
            print(('ok  ' if ok else 'BAD ') + g, s, rows[(g, s)], v)
    for (g, s), v in KNOWN.items():
        ok = rows[(g, s)][:len(v)] == v
        bad += not ok
        print(('ok  ' if ok else 'BAD ') + g, s, rows[(g, s)][:len(v)], v)
    print('mismatches', bad)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main(sys.argv[1])
