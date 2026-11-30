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


M32, M64 = 0xffffffff, (1 << 64) - 1


def xoshiro256ss_core(s, n):
    s, out = list(s), []
    for _ in range(n):
        r = (s[1] * 5) & M64
        out.append((((r << 7) | (r >> 57)) & M64) * 9 & M64)
        t = (s[1] << 17) & M64
        s[2] ^= s[0]; s[3] ^= s[1]; s[1] ^= s[2]; s[0] ^= s[3]; s[2] ^= t
        s[3] = ((s[3] << 45) | (s[3] >> 19)) & M64
    return out


def splitmix64_stream(seed, n):
    sm, out = seed, []
    for _ in range(n):
        sm = (sm + 0x9e3779b97f4a7c15) & M64
        z = sm
        z = ((z ^ (z >> 30)) * 0xbf58476d1ce4e5b9) & M64
        z = ((z ^ (z >> 27)) * 0x94d049bb133111eb) & M64
        out.append(z ^ (z >> 31))
    return out


def xor128(x, y=362436069, z=521288629, w=88675123, n=3):
    out = []
    for _ in range(n):
        t = (x ^ (x << 11)) & M32
        x, y, z = y, z, w
        w = (w ^ (w >> 19) ^ (t ^ (t >> 8))) & M32
        out.append(w)
    return out


def delphi(seed, n=3):
    """Delphi System.Random: RandSeed := RandSeed * $08088405 + 1 (documented constants); output = new RandSeed."""
    s, out = seed, []
    for _ in range(n):
        s = (s * 134775813 + 1) & M32
        out.append(s)
    return out


# Core known answers for the generators that have no library on this machine. The Python cores above are written
# from the published recurrences; these published outputs confirm them before they are used as references.
CORE_KAT = [
    # xoshiro256** reference implementation (Blackman & Vigna), state [1, 2, 3, 4]: the test vector used by the
    # rand_xoshiro crate
    ('xoshiro256ss core, state [1,2,3,4]', lambda: xoshiro256ss_core([1, 2, 3, 4], 4), [11520, 0, 1509978240, 1215971899390074240]),
    # Marsaglia's xor128 (J. Stat. Softw. 8(14), 2003) with its default state
    ('xorshift128 core, default state', lambda: xor128(123456789, n=4), [3701687786, 458299110, 2500872618, 3633119408]),
]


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
    for name, f, v in CORE_KAT:
        ok = f() == v
        bad += not ok
        print(('ok  ' if ok else 'BAD ') + name, f(), v)
    # seeded streams of seedscan against the KAT-confirmed Python cores (xoshiro256** seeded by splitmix64, as the
    # authors recommend; xorshift128 with the seed in x and Marsaglia's defaults in y, z, w; Delphi from the documented
    # constants only, as no published output sequence exists)
    for s in (1, 42, 5489, 0):
        ref = {'xoshiro256ss': xoshiro256ss_core(splitmix64_stream(s, 4), 3), 'xorshift128': xor128(s),
               'delphi_random': delphi(s)}
        for g, v in ref.items():
            ok = rows[(g, s)] == v
            bad += not ok
            print(('ok  ' if ok else 'BAD ') + g, s, rows[(g, s)], v)
    print('mismatches', bad)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main(sys.argv[1])
