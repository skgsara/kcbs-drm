<!-- SPDX-License-Identifier: MIT -->
# Enhanced Voice Services plug-in verification

Verdict: accepted (0 must, 0 should).

The independent review covered the Enhanced Voice Services (EVS) wrapper
at `42c8af5` on 2026-12-13. Its application binary interface (ABI) is
[version 1](../spec/EVS-PLUGIN.md). The wrapper stays in this repository
under the Massachusetts Institute of Technology (MIT) licence. Owner
decision D7 rules out an upstream proposal.

## Files and boundaries

I read the author's `README.md`, `PROVENANCE.md`, `Makefile`, `exports.map`,
`include/kcbs_evs.h`, `src/decoder.c`, `src/decoder.h`, `src/plugin.c`,
`tests/check.c`, `tests/load.c`, `tests/mock.c` and `tests/mock.h`.
All 12 files are text. Each has the Software Package Data Exchange
(SPDX) identifier for MIT on line 1.

The author lists only `upstream/spec/EVS-PLUGIN.md` and
`upstream/spec/kcbs_evs.h` at `d639b0f` as project inputs. I compared those
files with the implementation. The wrapper header matches the specification
byte for byte. Both have the 256-bit Secure Hash Algorithm (SHA-256) digest
`d7981773c3df6f2b188d9c0062de603e421774d6c3e6fbbb0c1a4294ebab3aac`.
The header includes only `stddef.h` and `stdint.h`.

I checked every include and build rule. No GNU General Public License (GPL)
file enters this build. The decoder adapter declares its five external
functions directly. The mock supplies their definitions and the state type.
I found no bundled codec, binary or evidence of other source use.
The author's reading record and the contents of the files are the basis
of this check.

## Checks

I used GNU Compiler Collection (GCC) 14.2.0 and Clang 19.1.7 on Linux.
No project recorder appeared in the filtered `ps aux` check before the
builds. I used separate temporary directories for each compiler.
Here `D` is the verifier's temporary directory.

```sh
source /tmp/kcbs-clang/env
cmp upstream/spec/kcbs_evs.h upstream/evs-plugin/include/kcbs_evs.h
make -C upstream/evs-plugin CC=gcc CXX=g++ BUILD="$D/gcc-plugin" test
make -C upstream/evs-plugin CC=clang CXX=clang++ BUILD="$D/clang-plugin" test
nm -D --defined-only "$D"/{gcc,clang}-plugin/mock-{0,1}/kcbs-evs.so
```

- Both C99 and C++11 compiler pairs accepted the header by itself with
  `-Wall -Wextra -pedantic -Werror`. The build commands set
  `-ffp-contract=off` and `-fvisibility=hidden` for the wrapper and mock.
  `nm` showed no mutable data symbol in either wrapper object.
- The four playback exports are `kcbs_evs_abi`, `kcbs_evs_open`,
  `kcbs_evs_frame` and `kcbs_evs_close`. Only `kcbs_evs_audit` was added
  with `AUDIT=1`. Both builds reported ABI version 1.
- I repeated the external build with the mock copied to a temporary
  source tree. The command was `make -C upstream/evs-plugin CC="$cc"
  BUILD="$D/$cc-plugin" EVS_ROOT="$D/synthetic-decoder" AUDIT="$a" smoke`.
  Both compilers passed with `a=0` and `a=1`. An intentionally invalid
  standalone driver stayed out of the build.
- I linked an independent C probe with each shared library. It checked
  8,000, 16,000, 32,000 and 48,000 samples per second. It matched each
  sample against the mock's most-significant-bit-first input pattern.
  Invalid arguments and a short output buffer left the playback state
  unchanged. Erasures ignored input bytes.
- With an open playback handle at each rate, I checked invalid audit
  inputs, 255 erased slots, and 11 repetitions of the same 256-slot
  sequence. The first repetition omitted the flag buffer. Each count
  matched the mock's flag rules. All returned flag bytes matched, and
  playback resumed at its second frame.
- The probe also passed with AddressSanitizer and UndefinedBehaviorSanitizer
  for both values of `AUDIT` and both compilers. The author's fault injection
  tests covered failed allocation, an unavailable rate, and decoder errors
  during creation, decoding and release. No sanitizer reported an error.

## Host integration

I loaded all four compiler and audit combinations through the layer 2
receiver at `ff99da5`. Each gave `evs: yes` when queried with
`kcbsd --version --evs-lib PATH`. I then used the same path during
replay of the six development dumps, separately and together. See the
[commands and counts](../kcbsd/PARITY-PROVENANCE.md#layer-2-replay).

The pooled run gave 865 complete groups. The playback-only library
left all 865 unaudited. The five-symbol version flagged all 865, with
each count matching the mock rules. A separate synthetic run with that
library accepted two groups and produced two Korean text records.

## Accidental exposures

None. I used the permitted verifier inputs listed in the
[receiver audit](../kcbsd/PARITY-PROVENANCE.md) for the host tests. No
third-party decoder, sealed material or online source entered these checks.

## Limits

All decoder results come from the synthetic mock. No 3rd Generation
Partnership Project (3GPP) decoder was obtained or built. Prototype
compatibility, sample quality, syntax flags and state isolation for a
particular 3GPP release remain untested.
