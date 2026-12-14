<!-- SPDX-License-Identifier: MIT -->
# Enhanced Voice Services plug-in provenance

Status: [Independent verification](PARITY-PROVENANCE.md) passed with a mock decoder.
The [owner confirmed step 6](../../docs/owner-decisions-step6-2026-12-14.md) on 2026-12-14 UTC.

Date of work: 2026-12-13

## Files read

The only project inputs were the two frozen files supplied at `d639b0f`.

- `upstream/spec/EVS-PLUGIN.md`
- `upstream/spec/kcbs_evs.h`

I copied the header unchanged. I wrote the wrapper, adapter, export list,
build rules, tests and notes in this directory. I read back my own files,
mock build outputs and logs. The Clang environment came from
`/tmp/kcbs-clang/env`. Compilers used their system headers and runtimes.

## Programs run (commands)

I used a Bash shell in `/tmp/kcbs-step6-MIT`. I used `ps aux` with
`grep` and `awk` to check for active recorders before each build batch.
No project recorder was running. I used `pwd`, `test`, `command -v`, `cat`,
`cp`, `mkdir`, `sed`, `mv`, `wc`, `head`, `tail` and `grep` for setup,
writing and inspection.

```sh
source /tmp/kcbs-clang/env
gcc --version
clang --version
cmp upstream/spec/kcbs_evs.h upstream/evs-plugin/include/kcbs_evs.h
cd upstream/evs-plugin
make check
```

I also exercised the external source build using copies of my mock. I
changed its include name and made a second header with a conflicting
return type for one negative test.

```sh
mock=/tmp/kcbs-step6-MIT/external-mock
mkdir -p "$mock/lib_com" "$mock/lib_dec"
cp tests/mock.h "$mock/lib_com/prot.h"
sed 's/#include "mock.h"/#include "prot.h"/' tests/mock.c > "$mock/lib_dec/mock.c"
sed 's/void init_decoder/int init_decoder/' tests/mock.h > "$mock/lib_com/broken.h"
make
make CC=gcc EVS_ROOT="$mock" EVS_HEADER=broken.h
make CC=gcc EVS_ROOT="$mock" smoke
make CC=clang EVS_ROOT="$mock" AUDIT=1 smoke
nm -D --defined-only -j /tmp/kcbs-evs-plugin-build/{mock,local}-{0,1}/kcbs-evs.so
```

The first two make commands above were expected to fail. After testing
I moved the local mock builds to directories labelled `external-mock-*`
under the same build root. The make recipes record the compiler, linker,
`sort`, `diff`, symbol checks and test commands. I used Git to stage and
commit only the named files I supplied under `upstream/evs-plugin/`.

## Questions

The application binary interface (ABI) leaves decoder selection to the
builder. I confirmed with the coordinator that the local build can check
my declarations against the builder's external header in a separate
compilation unit. The compiler determines the state size and member
offsets. Decoder compatibility and independent state require local
verification with the selected release.

## Accidental exposures

None. I read no other project sources, external codec material or online
references. I used no third-party decoder in any build or test.

## Results

The header matched byte for byte. The GNU Compiler Collection 14.2 and
Clang 19.1.7 passed the standalone C99 and C++11 header checks with
`-Wall -Wextra -pedantic -Werror`. Both mock builds loaded and reported
ABI version 1. The playback build exported four names. The audit build
exported five. Both compilers passed the frame, erasure, validation,
allocation failure, decoder error and isolation tests, including runs
with AddressSanitizer and UndefinedBehaviorSanitizer.

A missing source root and a conflicting decoder declaration each stopped
the build as expected. The external mock tree built and loaded in both
modes. These checks establish mock behaviour only. Real decoder startup,
audio, syntax flags and isolation remain unverified.
