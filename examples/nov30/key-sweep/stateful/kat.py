"""Known-answer tests for every primitive the stateful family implements or calls.

    python kat.py            -> work/key-sweep/stateful/kat.json (exit 1 if any KAT fails)

Independent published vectors (downloaded into work/key-sweep/stateful/kat-src by fetch_kat_sources.sh):
  MT19937     mt19937ar.out, M. Matsumoto & T. Nishimura reference code output, init_by_array({0x123,0x234,0x345,0x456})
              http://www.math.sci.hiroshima-u.ac.jp/m-mat/MT/MT2002/CODES/mt19937ar.out
              ISO C++ [rand.predef] p3: 10000th output of default-constructed mt19937 is 4123659995 (eel.is/c++draft/rand.predef)
              CPython Lib/test/test_random.py test_referenceImplementation / test_strong_reference_implementation
              (values produced by the original MT C code with init_by_array({61731,24903,614,42143}))
  MT19937-64  mt19937-64.out.txt, reference code output, init_by_array64({0x12345,0x23456,0x34567,0x45678})
              https://www.math.sci.hiroshima-u.ac.jp/m-mat/MT/mt19937-64.out.txt
              ISO C++ [rand.predef] p4: 10000th output of default mt19937_64 is 9981545732273789042;
              first output for seed 5489 = 14514284786278117030 (task statement; also libstdc++)
  SeedSequence numpy/random/tests/test_seed_sequence.py test_reference_data (values from M. O'Neill's C++ reference,
              https://gist.github.com/imneme/540829265469e673d045)
  PCG64       pcg-cpp test-high/expected/check-pcg64.out (reference implementation, pcg64 rng(42u, 54u))
  java.util.Random  outputs of the installed OpenJDK (the reference implementation of the Java SE spec, whose
              algorithm text is in kat-src/java_util_Random.html); new Random(42).nextInt() = -1170105035 is the
              widely published value.
  drand48     POSIX drand48 spec (a = 0x5DEECE66D, c = 0xB, srand48 low 16 bits 0x330E) and glibc's lrand48/mrand48
              through ctypes (independent implementation).
Library conformance (the generator being modelled is the library itself): CPython random, numpy PCG64/MT19937 and
Generator byte idioms, libstdc++ std::mt19937_64 and uniform_int_distribution<int>(0,255).
"""
import ctypes
import json
import re
import subprocess
import sys

import numpy as np

from common import OUT, ROOT, dump, run

SRC = OUT / 'kat-src'
TSCAN = OUT / 'tscan'
JKAT = OUT / 'jkat'
STDREF = OUT / 'stdref'

results = []


def record(primitive, source, passed, vectors):
    results.append(dict(primitive=primitive, source=source, passed=bool(passed), vectors=vectors))
    print(('PASS' if passed else 'FAIL'), primitive, '|', source[:90], flush=True)


def ints_after(text, header):
    i = text.index(header) + len(header)
    return [int(x) for x in re.findall(r'\d+', text[i:])]


def kat_lines():
    out = run([TSCAN, 'kat'])
    d = {}
    for line in out.splitlines():
        p = line.split()
        if p[0] == 'gen':
            d[('gen', p[1], int(p[2]))] = [int(x) for x in p[3:]]
        else:
            d[p[0]] = p[1:]
    return d


def main():
    k = kat_lines()
    # ---- MT19937 (32-bit)
    ref = (SRC / 'mt19937ar.out').read_text()
    exp = ints_after(ref, '1000 outputs of genrand_int32()')[:1000]
    first = [int(x) for x in k['mt19937ar_init_by_array_first112']]
    block = [int(x) for x in k['mt19937ar_init_by_array_block1000']]
    record('MT19937 tempering/twist + init_by_array (scan path, first 112 outputs)', 'mt19937ar.out (Matsumoto-Nishimura)',
           first == exp[:112], dict(key=[0x123, 0x234, 0x345, 0x456], first5=exp[:5], got5=first[:5]))
    record('MT19937 full block generator (1000 outputs)', 'mt19937ar.out (Matsumoto-Nishimura)', block == exp,
           dict(out_996_1000=exp[995:], got=block[995:]))
    record('MT19937 init_genrand(5489), 10000th output', 'ISO C++ [rand.predef] p3 (eel.is/c++draft/rand.predef)',
           int(k['mt19937_default_10000th'][0]) == 4123659995 and '4123659995' in (SRC / 'cxx_rand_predef.html').read_text(),
           dict(expected=4123659995, got=int(k['mt19937_default_10000th'][0])))
    t = (SRC / 'cpython_test_random.py').read_text()
    i = t.index('def test_strong_reference_implementation')
    strong = [int(h, 16) for h in re.findall(r"0x[0-9a-f]{14}", t[i:i + 1500])[:10]]
    j = t.index('def test_referenceImplementation')
    dec = [float(x) for x in re.findall(r"0\.\d{15,}", t[j:j + 2500])[:10]]
    got = [float.fromhex(h) for h in k['cpython_reference_last10_hex']]
    from math import ldexp
    record('MT19937 init_by_array (CPython seeding) + genrand_res53, last 10 of 2000',
           'CPython Lib/test/test_random.py test_referenceImplementation + test_strong_reference_implementation',
           len(strong) == 10 and [int(ldexp(a, 53)) for a in got] == strong and got == dec,
           dict(seed='init_by_array({61731,24903,614,42143})', expected_ldexp53=[hex(x) for x in strong], expected_decimal=dec,
                got=k['cpython_reference_last10']))
    # ---- MT19937-64
    ref = (SRC / 'mt19937-64.out.txt').read_text()
    exp = ints_after(ref, '1000 outputs of genrand64_int64()')[:1000]
    first = [int(x) for x in k['mt19937_64_init_by_array_first112']]
    block = [int(x) for x in k['mt19937_64_init_by_array_block1000']]
    record('MT19937-64 tempering/twist + init_by_array64 (scan path, first 112)', 'mt19937-64.out.txt (Matsumoto-Nishimura)',
           first == exp[:112], dict(key=[0x12345, 0x23456, 0x34567, 0x45678], first3=exp[:3], got3=first[:3]))
    record('MT19937-64 full block generator (1000 outputs)', 'mt19937-64.out.txt (Matsumoto-Nishimura)', block == exp,
           dict(out_998_1000=exp[997:], got=block[997:]))
    f3 = [int(x) for x in k['mt19937_64_seed5489_first3']]
    record('std::mt19937_64 seeding (seed 5489) first output', 'task statement reference 14514284786278117030; libstdc++',
           f3[0] == 14514284786278117030, dict(expected=14514284786278117030, got=f3[0]))
    record('std::mt19937_64 default, 10000th output', 'ISO C++ [rand.predef] p4 (eel.is/c++draft/rand.predef)',
           int(k['mt19937_64_default_10000th'][0]) == 9981545732273789042
           and '9981545732273789042' in (SRC / 'cxx_rand_predef.html').read_text(),
           dict(expected=9981545732273789042, got=int(k['mt19937_64_default_10000th'][0])))
    # ---- SeedSequence (all 10 reference rows)
    t = (SRC / 'numpy_test_seed_sequence.py').read_text()
    blk = t[t.index('inputs = ['):t.index('for seed, expected')]
    nums = [[int(x) for x in re.findall(r'\d+', row)] for row in re.findall(r'\[([\d,\s]+)\]', blk)]
    inputs, outputs, outputs64 = nums[:10], nums[10:20], nums[20:30]
    ok = True
    rows = []
    for a, e, e64 in zip(inputs, outputs, outputs64):
        g = [int(x) for x in run([TSCAN, 'ss', 4] + a).split()]
        g64w = [int(x) for x in run([TSCAN, 'ss', 4] + a).split()]
        g64 = [g64w[0] | g64w[1] << 32, g64w[2] | g64w[3] << 32]
        ok &= g == e and g64 == e64
        rows.append(dict(entropy=a, expected=e, got=g, expected64=e64, got64=g64))
    record('numpy SeedSequence mix_entropy + generate_state (uint32 and uint64)',
           "numpy test_seed_sequence.py reference data (O'Neill C++ gist 540829265469e673d045)", ok, rows[:3])
    # ---- PCG64
    t = (SRC / 'pcg_check-pcg64.out').read_text()
    i = t.index('Round 1:')
    exp = [int(h, 16) for h in re.findall(r'0x[0-9a-f]{16}', t[i:i + 300])[:6]]
    got = [int(x) for x in k['pcg64_42_54']]
    record('PCG64 XSL-RR 128/64 (srandom state=42, stream=54)', 'pcg-cpp test-high/expected/check-pcg64.out', got == exp,
           dict(expected=[hex(x) for x in exp], got=[hex(x) for x in got]))
    seeds = [0, 1, 42, 5489, 1773690583123, 3982679383, 1773690583123456, 4294967296]
    # ---- Java (JDK)
    jout = subprocess.run(['java', '-cp', str(JKAT), 'JavaRandomKat'] + [str(s) for s in seeds],
                          capture_output=True, text=True, check=True).stdout
    ok = True
    jrows = []
    for line in jout.splitlines():
        p = line.split()
        s = int(p[1])
        ni = [int(x) for x in p[3:11]]
        nb = p[12]
        nl = [int(p[14]), int(p[15])]
        n256 = [int(x) for x in p[17:33]]
        mine = k[('gen', 'java_random', s)]
        le = run([TSCAN, 'plant', 'java_random', s, 'le32', 0, 1]).strip()
        jl = run([TSCAN, 'plant', 'java_random', s, 'jlong_be', 0, 1]).strip()
        top = run([TSCAN, 'plant', 'java_random', s, 'top8', 0, 1]).strip()
        nl_be = ''.join(f'{v:016x}' for v in nl)
        ok &= ni == mine and nb == le and nl_be == jl and bytes(n256).hex() == top
        jrows.append(dict(seed=s, nextInt=ni[:4], nextBytes=nb, nextLong=nl, nextInt256=n256[:6]))
    ok &= jrows[2]['nextInt'][0] == (-1170105035) % 2**32  # seed 42, the published value
    record('java.util.Random(long) next(32), nextBytes (=le32), nextLong (=jlong), nextInt(256) (=top8)',
           'OpenJDK reference implementation (installed JDK) + published new Random(42).nextInt() = -1170105035', ok, jrows)
    # ---- CPython conformance (python_mt) and extraction idioms
    import random
    ok = True
    prow = []
    for s in seeds:
        r = random.Random(s)
        g = [r.getrandbits(32) for _ in range(8)]
        r = random.Random(s); rb = r.randbytes(16).hex()
        r = random.Random(s); rr = bytes(r.randrange(256) for _ in range(16)).hex()
        r = random.Random(s); g8 = bytes(r.getrandbits(8) for _ in range(16)).hex()
        ok &= g == k[('gen', 'python_mt', s)]
        ok &= rb == run([TSCAN, 'plant', 'python_mt', s, 'le32', 0, 1]).strip()
        ok &= rr == run([TSCAN, 'plant', 'python_mt', s, 'py_randrange', 0, 1]).strip()
        ok &= g8 == run([TSCAN, 'plant', 'python_mt', s, 'top8', 0, 1]).strip()
        prow.append(dict(seed=s, getrandbits32=g[:3], randbytes=rb))
    rr2 = random.Random(1773690583123)
    fl = bytes(int(rr2.random() * 256) for _ in range(16)).hex()
    ok &= fl == run([TSCAN, 'plant', 'python_mt', 1773690583123, 'top8', 0, 2]).strip()
    record('CPython random.seed(int) / getrandbits / randbytes (=le32) / randrange(256) / int(random()*256) (=top8 s2)',
           f'CPython {sys.version.split()[0]} (library being modelled); core MT checked against published vectors above', ok, prow[:3])
    # ---- numpy conformance
    from numpy.random import MT19937, PCG64, Generator
    ok = True
    nrow = []
    for s in seeds:
        a = [int(x) for x in PCG64(s).random_raw(8)]
        b = [int(x) for x in MT19937(s).random_raw(8)]
        ok &= a == k[('gen', 'numpy_pcg64', s)] and b == k[('gen', 'numpy_mt19937', s)]
        u8 = Generator(PCG64(s)).integers(0, 256, 16, dtype=np.uint8).tobytes().hex()
        i64 = bytes(Generator(PCG64(s)).integers(0, 256, 16).astype(np.uint8)).hex()
        fl = bytes((Generator(PCG64(s)).random(16) * 256).astype(np.uint8)).hex()
        m8 = Generator(MT19937(s)).integers(0, 256, 16, dtype=np.uint8).tobytes().hex()
        mi = bytes(Generator(MT19937(s)).integers(0, 256, 16).astype(np.uint8)).hex()
        mf = bytes((Generator(MT19937(s)).random(16) * 256).astype(np.uint8)).hex()
        ok &= u8 == run([TSCAN, 'plant', 'numpy_pcg64', s, 'le64', 0, 1]).strip()
        ok &= i64 == run([TSCAN, 'plant', 'numpy_pcg64', s, 'h_top8', 0, 1]).strip()
        ok &= fl == run([TSCAN, 'plant', 'numpy_pcg64', s, 'top8_64', 0, 1]).strip()
        ok &= m8 == run([TSCAN, 'plant', 'numpy_mt19937', s, 'le32', 0, 1]).strip()
        ok &= mi == run([TSCAN, 'plant', 'numpy_mt19937', s, 'top8', 0, 1]).strip()
        ok &= mf == run([TSCAN, 'plant', 'numpy_mt19937', s, 'top8', 0, 2]).strip()
        nrow.append(dict(seed=s, pcg64=a[:2], mt19937=b[:2]))
    record('numpy PCG64(seed) and MT19937(seed) via SeedSequence; Generator.integers uint8/int64 and random()*256',
           f'numpy {np.__version__} (library being modelled); SeedSequence and PCG64 cores checked against published vectors above',
           ok, nrow[:3])
    # ---- libstdc++ mt19937_64 and uniform_int_distribution
    sout = run([STDREF] + seeds)
    ok = True
    for line in sout.splitlines():
        p = line.split()
        s = int(p[1])
        raw = [int(x) for x in p[3:11]]
        uid = [int(x) for x in p[12:28]]
        ok &= raw == k[('gen', 'mt19937_64', s)]
        ok &= bytes(uid).hex() == run([TSCAN, 'plant', 'mt19937_64', s, 'top8_64', 0, 1]).strip()
    record('std::mt19937_64(seed) raw outputs and uniform_int_distribution<int>(0,255) (=top8_64)',
           'libstdc++ (g++ 13) reference build of stdref.cpp', ok, dict(seeds=seeds))
    # ---- 48-bit LCG (drand48 / Java) used by lcg.py
    libc = ctypes.CDLL('libc.so.6')
    libc.lrand48.restype = ctypes.c_long
    libc.mrand48.restype = ctypes.c_long
    sys.path.insert(0, str(OUT.parent.parent.parent / 'examples/nov30/key-sweep/stateful'))
    import lcg
    ok = True
    drows = []
    for s in [0, 1, 42, 123456789, 2**31 - 1]:
        libc.srand48(ctypes.c_long(s))
        a = [libc.lrand48() for _ in range(6)]
        libc.srand48(ctypes.c_long(s))
        b = [libc.mrand48() & 0xffffffff for _ in range(6)]
        st = lcg.srand48_state(s)
        mine_a, mine_b = [], []
        x = st
        for _ in range(6):
            x = lcg.step(x)
            mine_a.append(x >> 17)
            mine_b.append(x >> 16)
        ok &= a == mine_a and b == mine_b
        drows.append(dict(seed=s, lrand48=a[:3], mrand48=b[:3]))
    posix = (SRC / 'posix_drand48.html').read_text()
    ok &= '5DEECE66D' in posix.replace(' ', '') and '330E' in posix
    # Java continuous: the LCG step / output used by lcg.py equals JDK next(32)
    jd = jrows[0]
    x = lcg.java_scramble(0)
    mine = []
    for _ in range(4):
        x = lcg.step(x)
        mine.append(x >> 16)
    ok &= mine == jd['nextInt'][:4]
    # lcg.py renderers against the JDK and glibc idioms
    libc.drand48.restype = ctypes.c_double
    for line in jout.splitlines():
        p = line.split()
        sd = int(p[1])
        s1 = lcg.step(lcg.java_scramble(sd))
        ok &= bytes(lcg.render_words(np.array([s1], np.uint64), 'o32_le', 4)[0]).hex() == p[12]
        nl_be = ''.join(f'{int(v):016x}' for v in p[14:16])
        ok &= bytes(lcg.render_words(np.array([s1], np.uint64), 'jlong_be', 4)[0]).hex() == nl_be
        nl_le = b''.join(int(v).to_bytes(8, 'little') for v in p[14:16]).hex()
        ok &= bytes(lcg.render_words(np.array([s1], np.uint64), 'jlong_le', 4)[0]).hex() == nl_le
        ok &= lcg.render_bytes(s1, 40, 1, 16) == [int(x) for x in p[17:33]]          # nextInt(256)
        ok &= lcg.render_bytes(s1, 40, 2, 4) == [int(x) for x in p[34:38]]           # (int)(nextDouble()*256)
    for sd in [0, 1, 42, 123456789]:
        libc.srand48(ctypes.c_long(sd))
        lo = [libc.lrand48() & 0xff for _ in range(16)]
        libc.srand48(ctypes.c_long(sd))
        mo = [libc.mrand48() & 0xff for _ in range(16)]
        libc.srand48(ctypes.c_long(sd))
        dd = [int(libc.drand48() * 256) for _ in range(16)]
        s1 = lcg.step(lcg.srand48_state(sd))
        ok &= lcg.render_bytes(s1, 17, 1, 16) == lo and lcg.render_bytes(s1, 16, 1, 16) == mo and lcg.render_bytes(s1, 40, 1, 16) == dd
    record('48-bit LCG a=0x5DEECE66D c=0xB (drand48 lrand48/mrand48, Java next(32)) and lcg.py renderers '
           '(nextBytes=o32_le, nextLong=jlong_le/be, nextInt(256)=top8, nextDouble*256=top8/s2, lrand48&0xff=o31_low8, '
           'mrand48&0xff=o32_low8, drand48*256=top8)',
           'POSIX drand48 spec constants + glibc lrand48/mrand48 + OpenJDK', ok, drows[:3])
    # ---- numeric MT19937 / MT19937-64 continuous streams used by mt.py (prediction and planting)
    import mt as mtmod
    st = [5489]
    for i in range(1, 624):
        st.append((1812433253 * (st[-1] ^ (st[-1] >> 30)) + i) & 0xffffffff)
    x = mtmod.mt_stream('mt32', np.array(st, np.uint64), 624 + 10000)
    v32 = int(mtmod.temper32(x[624 + 9999:624 + 10000])[0])
    ref = (SRC / 'mt19937ar.out').read_text()
    exp = ints_after(ref, '1000 outputs of genrand_int32()')[:1000]
    # the published outputs: untempered outputs 0..623 are the state after the first twist, so the numeric
    # recurrence must reproduce outputs 624..999 from them
    u = mtmod.untemper32(np.array(exp[:624], np.uint64))
    y = mtmod.temper32(mtmod.mt_stream('mt32', u, 1000))
    ok32 = v32 == 4123659995 and [int(a) for a in y] == exp
    st = [5489]
    for i in range(1, 312):
        st.append((6364136223846793005 * (st[-1] ^ (st[-1] >> 62)) + i) & (2**64 - 1))
    x = mtmod.mt_stream('mt64', np.array(st, np.uint64), 312 + 10000)
    v64 = int(mtmod.temper64(x[312 + 9999:312 + 10000])[0])
    ref = (SRC / 'mt19937-64.out.txt').read_text()
    exp64 = ints_after(ref, '1000 outputs of genrand64_int64()')[:1000]
    u = mtmod.untemper64(np.array(exp64[:312], np.uint64))
    y = mtmod.temper64(mtmod.mt_stream('mt64', u, 1000))
    ok64 = v64 == 9981545732273789042 and [int(a) for a in y] == exp64
    record('mt.py numeric MT19937 / MT19937-64 recurrence, temper and untemper (continuous stream)',
           'ISO C++ [rand.predef] 10000th values; mt19937ar.out / mt19937-64.out.txt outputs 624..999 / 312..999 '
           'reproduced from the untempered first block', ok32 and ok64,
           dict(mt19937_10000th=v32, mt19937_64_10000th=v64))
    passed = all(r['passed'] for r in results)
    dump('kat.json', dict(passed=passed, results=results))
    return passed


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
