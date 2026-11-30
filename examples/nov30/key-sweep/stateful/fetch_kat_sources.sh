#!/bin/bash
# Download the independent published test-vector sources used by kat.py into work/key-sweep/stateful/kat-src.
# These are untrusted data: kat.py only parses them as text.
set -e
D=${1:-work/key-sweep/stateful/kat-src}
mkdir -p "$D"; cd "$D"
H=https://www.math.sci.hiroshima-u.ac.jp/m-mat/MT
curl -sfL -o mt19937ar.out http://www.math.sci.hiroshima-u.ac.jp/m-mat/MT/MT2002/CODES/mt19937ar.out
curl -sfL -o mt19937ar.c   http://www.math.sci.hiroshima-u.ac.jp/m-mat/MT/MT2002/CODES/mt19937ar.c
curl -sfL -o mt19937-64.out.txt $H/mt19937-64.out.txt
curl -sfL -o mt19937-64.c http://www.math.sci.hiroshima-u.ac.jp/m-mat/MT/VERSIONS/C-LANG/mt19937-64.c
curl -sfL -o cpython_test_random.py https://raw.githubusercontent.com/python/cpython/3.13/Lib/test/test_random.py
curl -sfL -o numpy_test_seed_sequence.py https://raw.githubusercontent.com/numpy/numpy/v2.3.0/numpy/random/tests/test_seed_sequence.py
curl -sfL -o pcg_check-pcg64.out https://raw.githubusercontent.com/imneme/pcg-cpp/master/test-high/expected/check-pcg64.out
curl -sfL -o pcg_check-base.cpp https://raw.githubusercontent.com/imneme/pcg-cpp/master/test-high/pcg-test.cpp
curl -sfL -o cxx_rand_predef.html https://eel.is/c++draft/rand.predef
curl -sfL -o posix_drand48.html https://pubs.opengroup.org/onlinepubs/9699919799/functions/drand48.html
curl -sfL -o java_util_Random.html https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Random.html
sha256sum * > SHA256SUMS
