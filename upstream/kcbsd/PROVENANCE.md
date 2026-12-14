<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Receiver implementation provenance

Status: [Independent verification](PARITY-PROVENANCE.md) passed.
The [owner confirmed step 6](../../docs/owner-decisions-step6-2026-12-14.md) on 2026-12-14 UTC.

Agent B implemented the receiver and its tests on 2026-12-13 in the
isolated directory `/tmp/kcbs-step6-B`. The output directory was
`upstream/kcbsd/`. All builds and generated test data went under
`/tmp/kcbsd-build`.

## 1. Files read

The specification and vectors were frozen at `d639b0f`. The following
paths are relative to `upstream/`. A range includes every matching
numbered file in that directory.

- `spec/` contained `README.md`, `HARNESS.md`, `KCBSD-CLI.md`,
  `KCBS-RECEIVER.md`, `KCBX.md`, `STATUS-JSON.md`, `EVS-PLUGIN.md`,
  `L1-FORMAT.md`, `L2-FORMAT.md`, `KCBS-ABI.md`, `KCBS-KEYS-ABI.md`,
  `kcbx.h` and `kcbs_evs.h`. I read these files or selected sections.
- `vectors/README.md`, `vectors/l1/S01-*.json` through `S33-*.json`,
  and `vectors/recorded/R01-*.json` through `R07-*.json`.
- `vectors/g192/G01-*.json` through `G11-*.json` and
  `vectors/mime/M01-*.json` through `M11-*.json`.
- `vectors/kcbx/K01-*.json` through `K09-*.json`, `R01-*.json` through
  `R22-*.json`, `S01-source-ids.json` and `C01-crc32-check.json`.
- `vectors/l2/L201-idle-message.json`,
  `vectors/l2/L204-kmtk-container-checks.json` and
  `vectors/l2/L205-tiny-model-solve-and-prev-unit.json`.

The two additional public headers were
`libkcbs-core/include/kcbs.h` at `eaf1daf` and
`libkcbs-keys/include/kcbs_keys.h` at `9484ed6`. I built and linked
static archives through Make. I did not inspect their source or build
files. The recorded vector descriptions were available. Their broadcast
dumps were absent. No differential or reference-program runs took place.

I read my own working files under `upstream/kcbsd/`, including
`Makefile`, `formats.[ch]`, `host.h`, `input.c`, `json.c`, `keys.c`,
`main.c`, `output.c`, `receiver.c`, `report.c`, `sha.c`, `status.c`,
`util.[ch]`, `tests/check.py`, `tests/probe.c`, `tests/stub.c`,
`tests/stub.map`, `tests/test_stub.c`, `README.md` and this file.

## 2. Programs run

I used Bash with `export PYTHONDONTWRITEBYTECODE=1` and
`grep -vE 'kcbsdrm/(reference|keys)/'` on command output. I used
`ps aux` with an `awk` filter before builds and heavy runs. I checked
matches by process number and executable. I saw no project recorder.
For Clang I ran `source /tmp/kcbs-clang/env`.

I used `ls` to list the permitted specification and vector directories,
my output and my temporary builds. I read the listed files with `cat`,
`sed -n`, `grep -nE`, `head` and `tail`. I used `mkdir -p` for the test
directory, `cat > FILE` to write files and `python3 -I -B -` with inline
edits to my own files. I checked line counts with `wc -l` and license
lines with `head -n 1`. I checked time with `date -u`. Version checks
used `gcc --version`, `g++ --version`, `clang --version`,
`clang++ --version`, `make --version` and `python3 -I -B --version`.
The system had GNU Compiler Collection (GCC) 14.2.0, Clang 19.1.7,
GNU Make 4.4.1 and Python 3.12.14.

The following shell variables abbreviate repeated commands.

```sh
cd /tmp/kcbs-step6-B
U=/workspace/dprk-drm/upstream
D=/tmp/kcbsd-build
B=/tmp/kcbs-step6-B/upstream/kcbsd
make -s -C "$U/libkcbs-core" BUILD_DIR="$D/core"
make -s -C "$U/libkcbs-keys" BUILD_DIR="$D/keys" KCBS_ENABLE_KEYS=1
make -s -C "$B" UPSTREAM="$U" CC=gcc
make -s -C "$B" UPSTREAM="$U" CC=gcc KCBS_ENABLE_KEYS=1 BUILD_DIR="$D/b"
"$D/b/kcbsd" --version
"$D/kcbsd" --version
for v in upstream/vectors/l1/S*.json upstream/vectors/recorded/R*.json
do
    "$D/kcbsd" --verify "$v"
done
```

I ran a short `python3 -I -B -` smoke test of both binaries with
`--dump - --status-file -` and the first synthetic dump in S01. The
development builds repeated the following commands as the tests grew.

```sh
source /tmp/kcbs-clang/env
make -s -C "$B" UPSTREAM="$U" CC=clang KCBS_ENABLE_KEYS=1 BUILD_DIR="$D/clang"
make -s -C "$B" UPSTREAM="$U" CC=gcc KCBS_ENABLE_KEYS=0 check
make -s -C "$B" UPSTREAM="$U" CC=gcc CXX=g++ KCBS_ENABLE_KEYS=1 BUILD_DIR="$D/b" check
make -s -C "$B" UPSTREAM="$U" CC=clang CXX=clang++ KCBS_ENABLE_KEYS=1 BUILD_DIR="$D/clang" check
flags='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer'
for k in 0 1
do
    make -s -C "$B" UPSTREAM="$U" CC=clang KCBS_ENABLE_KEYS="$k" \
        BUILD_DIR="$D/san$k" CFLAGS="$flags" check
done
make -s -C "$B" UPSTREAM="$U" CC=gcc KCBS_ENABLE_KEYS=1 \
    BUILD_DIR="$D/gsan1" CFLAGS="$flags" LDFLAGS=-no-pie check
```

Final checks used separate build directories. Each Make invocation
checks the receiver as C99 with `-Wall -Wextra -pedantic -Werror`.
The sanitized runs enable AddressSanitizer and UndefinedBehaviorSanitizer.

```sh
export ASAN_OPTIONS=detect_leaks=1:abort_on_error=1
export UBSAN_OPTIONS=halt_on_error=1
for cc in gcc clang
do
    cxx=g++
    if test "$cc" = clang
    then
        cxx=clang++
    fi
    for mode in plain sanitized
    do
        flags='-O2 -g'
        link=''
        if test "$mode" = sanitized
        then
            flags='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer'
            link='-no-pie'
        fi
        for k in 0 1
        do
            make -s -C "$B" UPSTREAM="$U" BUILD_DIR="$D/matrix-$cc-$mode-$k" \
                KCBS_ENABLE_KEYS="$k" CC="$cc" CXX="$cxx" \
                CFLAGS="$flags" LDFLAGS="$link" check
        done
    done
done
```

The `check` target in `Makefile` records the build and test commands.
It runs `python3 -I -B tests/check.py BUILD_DIR VECTORS KEYS`.
That script records the exact receiver, alias and format probe arguments
for each case. Tests use private temporary directories. With keys enabled,
Make also checks the Enhanced Voice Services (EVS) header alone in C99 and
C++11, builds the four-symbol and five-symbol stubs and runs `test0` and
`test1`. It never invokes an EVS decoder.

For staging I used `git -C /workspace/dprk-drm add -- PATHS` and
`git -C /workspace/dprk-drm commit --only -m MESSAGE -- PATHS`.
The implementation paths are the working files in section 1 except this
file. The provenance commit contains this file alone.

## 3. Questions

None. I received build and test failure reports through the coordinator.
I corrected the Clang string-offset warning, rejected mixed synthetic and
recorded source fields and made the host service timers during live solves.

## 4. Accidental exposures

None.

## 5. Results

Implementation commit `ff99da5`. All eight combinations of compiler, key
layer and sanitizer settings passed. Neither sanitizer reported an error.

The 33 synthetic layer 1 (L1) vectors passed both `--verify` and `--result`.
Recorded vectors R01 through R07 skipped because the clean room contained
no recorded dumps. A synthetic recorded-path test passed with its own
digest and skipped after the synthetic file changed. No generated set was
run or reported as changed.

All 55 format cases passed. They cover G01 through G11, M01 through M11,
K01 through K09, KCBX reader R01 through R22, source identifiers S01 and
the cyclic redundancy check C01. No final vector failed.

The integration tests cover option combinations, exit codes, aliases,
status schemas, input and output protection, queue loss, metadata,
source limits, frames, sockets, deadlines, signals and reconnects.
They use L201, L204 and L205 as synthetic inputs for layer 2 key and text tests.
During development one assertion expected 15 flagged slots in a group
that marked only three. I corrected that assertion and repeated the suite.
