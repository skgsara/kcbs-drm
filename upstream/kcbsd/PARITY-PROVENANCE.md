<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Independent verification of kcbsd and kcbs-receiver

Verdict: accepted (0 must, 0 should).

I checked the command-line receiver for Korean Central Broadcasting
Station (KCBS) at `ff99da5` on 2026-12-13. I reviewed the author
record at `41d6f32`.

## Files and boundaries

The author lists the specification and vectors at `d639b0f`,
the public `libkcbs-core/include/kcbs.h` at `eaf1daf` and
`libkcbs-keys/include/kcbs_keys.h` at `9484ed6` as project inputs.
I inspected the author's files under `upstream/kcbsd/`.

- `Makefile`, `README.md` and `PROVENANCE.md`
- `formats.c`, `formats.h`, `host.h`, `input.c`, `json.c`, `keys.c`,
  `main.c`, `output.c`, `receiver.c`, `report.c`, `sha.c`, `status.c`,
  `util.c` and `util.h`
- `tests/check.py`, `tests/probe.c`, `tests/stub.c`, `tests/stub.map`
  and `tests/test_stub.c`

All 22 files have the Software Package Data Exchange (SPDX) identifier for the
GNU General Public License, version 2 or later, on line 1. I found no
included codec, bundled binary, host decoder code or evidence of an
unapproved source in the author's provenance record or files.

I also used the two public headers and these inputs.

- In `docs/`, the step 6 brief `next-session-kcbsd-2026-12-13.md` and
  the writing rules in `next-session-readability-2026-12-11.md`.
- In `upstream/spec/`, `README.md`, `KCBSD-CLI.md`, `KCBS-RECEIVER.md`,
  `STATUS-JSON.md`, `KCBX.md`, `kcbx.h`, `EVS-PLUGIN.md`, `kcbs_evs.h`,
  `HARNESS.md`, `KCBS-ABI.md`, `KCBS-KEYS-ABI.md`, `L1-FORMAT.md` and
  `L2-FORMAT.md`.
- In `upstream/vectors/`, `README.md` and the cases below. I supplied
  one file from `l1/sets/` as a negative test. The author tests also
  used synthetic layer 2 cases L201, L204 and L205.
- The six development dumps in `dumps/*.msc.bin` through the receiver
  and the model `models/kcbs-text-keys-v1.npz` through the converter.
  I used `make` to build the libraries without reading their source code.
- The mock Enhanced Voice Services (EVS) plug-in and tests listed in the
  [separate plug-in audit](../evs-plugin/PARITY-PROVENANCE.md).

## Build and test commands

The filtered `ps aux` checks found no project recorder before the builds
and heavy tests. I used GNU Compiler Collection (GCC) 14.2.0 and Clang
19.1.7 with separate output directories. All eight receiver builds used
`-std=c99 -Wall -Wextra -pedantic -Werror`. Here `D` is a temporary directory.

```sh
source /tmp/kcbs-clang/env
export PYTHONDONTWRITEBYTECODE=1
python3 -I -B upstream/libkcbs-keys/tools/npz_to_kmtk.py \
    models/kcbs-text-keys-v1.npz "$D/dev.kmtk"
san="-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all"
for cc in gcc clang
do
    for k in 0 1
    do
        make -C upstream/kcbsd CC="$cc" KCBS_ENABLE_KEYS="$k" \
            BUILD_DIR="$D/$cc-base-$k" CFLAGS="-O2 -g"
        make -C upstream/kcbsd CC="$cc" KCBS_ENABLE_KEYS="$k" \
            BUILD_DIR="$D/$cc-san-$k" CFLAGS="$san"
    done
done
```

I used independent temporary C and Python probes for both compilers.
I repeated the receiver checks with AddressSanitizer and
UndefinedBehaviorSanitizer. No sanitizer reported an error. I kept
the probes, binaries and generated files under `/tmp`. The extra probes
were local test programs and are outside this repository.

## Frozen vectors

All 95 cases passed in the independent checks. None failed or skipped.
I also ran the author tests with `make -C upstream/kcbsd check` for
each compiler and both settings of `KCBS_ENABLE_KEYS`. These tests
deliberately point `--dumps` at an empty directory to check the skip
path on R01 to R07. I supplied the actual dumps separately.

| Input | Cases | Independent comparison |
|---|---:|---|
| G.192, G01 to G11 | 11 | Frame count, good frames, file length, digest and available bytes |
| Multipurpose Internet Mail Extensions (MIME), M01 to M11 | 11 | Same checks, including the storage header |
| KCBX wire records, K01 to K09 | 9 | Encoded bytes, decoded header and payload for streams and datagrams |
| KCBX readers, R01 to R22 | 22 | Delivered records, error and all five counters |
| KCBX, S01 and C01 | 2 | All five source names and the 32-bit cyclic redundancy check |
| Layer 1 (L1), S01 to S33 | 33 | `--verify` and a separate `--result` run |
| Recorded, R01 to R07 | 7 | `--verify` with the actual dumps and a separate `--result` run |

I linked a probe to `formats.c` and `util.c`. It tested each KCBX stream
case in chunks of 1, 31 and 65,535 bytes. For the five source names I
compared the identifiers on the receiver's wire output. I used the
[harness equality rule](../spec/HARNESS.md#2-the-result) for each result.
This loop runs the 40 cases against the GCC build with keys enabled.

```sh
for vector in upstream/vectors/l1/S*.json upstream/vectors/recorded/R*.json
do
    "$D/gcc-base-1/kcbsd" --verify "$vector" --dumps .
done
```

A separate altered result produced `fail` and exit 1. A missing dump and
a changed digest each produced `skipped` and exit 0. Reversing the six
dump inputs preserved R07's report and digests.

## Receiver behaviour

- Both `kcbs-receiver` and `dream` answered `--version` with the receiver
  name, library versions, `demod: no` and final line `none`. Help, a normal
  Dream command and other arguments each gave one error line without
  `--status-socket` and exit 2. A third name used the `kcbsd` contract.
- I checked the Dream fields and both JavaScript Object Notation (JSON)
  schemas. `kcbs-status-1` had disabled keys. `kcbs-status-2` matched the
  build, model and audit settings. I checked all 29 core counters, all
  16 key counters and the 16 most recent complete groups. Replay emitted
  one line per final group and one at the end. Replay latency was null.
- Duplicate dump names, incompatible modes and input aliases were
  rejected. An existing file needed `--overwrite`. The receiver preserved
  an input when an output was a hard or symbolic link to it. I checked exit 3 on input errors, 4 on
  output errors and 5 with a linker wrapper returning `KCBS_E_NOMEM`
  from `kcbs_push_unit`. That run ended with KCBX reason 2.
- I checked the 64-record queue with 90 records in one read. The oldest
  26 were dropped and counted for the source and the run. I also checked
  the 1,024-name limit, 64 ended sources, refused records, reserved bits,
  service detection and unknown input kinds.

## Transport and timing

I used local Transmission Control Protocol (TCP), User Datagram Protocol
(UDP) and Unix-domain sockets. All three passed replay output and real-time
input and output. I checked both accepted loopback address forms for
Internet Protocol version 6. Malformed datagrams were dropped. A stream
with a bad checksum closed without stopping its listener.

I subscribed two clients to the status socket. Both received the same
complete lines as the file writer. A stall deadline of 180 milliseconds
released the held group before the first status. The source was open on
the first line and had timed out on the second with `--idle-ms=630`.
The main service channel status returned to -1 after 2.4 seconds
without input. I also checked source restart after a shared connection
ended, stale socket removal and preservation of replacement files.

A delayed TCP listener received a fresh `HELLO` after 1.992 seconds. The
next group had sequence 1 because the first group was dropped while
disconnected. The UDP output repeated its `HELLO` after 10.000 seconds.

A first interrupt or termination signal flushed output, sent `END`,
removed the status socket and exited 0. A second signal during a blocked
write produced 130 or 143. A broken output pipe gave exit 4 in replay.
Real-time mode reported the error and continued.

## Layer 2 replay

The converted portable text-key model (`KMTK`) had 1,830,384 bytes.
Its 256-bit Secure Hash Algorithm (SHA-256) digest was
`1783a9515808f72392fe22de271cad2463e2391c285953804af35f3ee950211a`.
Both the model header and status gave the dense matrix digest from
[section 4.1](../spec/L2-FORMAT.md#41-portable-binary-model-container-kmtk-v1).

I replayed each development dump and all six together with `--model`,
`--status-file`, `--kcbx-out` and `--text-out`. I loaded both
[mock libraries](../evs-plugin/PARITY-PROVENANCE.md#checks) through
`--evs-lib`. These commands run R07 in recorded source order.

```sh
python3 -I -B -c 'import json, sys
for s in json.load(open(sys.argv[1]))["sources"]: print(s["path"])' \
    upstream/vectors/recorded/R07-*.json > "$D/files"
set --
while IFS= read -r file
do
    set -- "$@" --dump "$file"
done < "$D/files"
for a in 0 1
do
    "$D/gcc-base-1/kcbsd" "$@" --model "$D/dev.kmtk" \
        --evs-lib "$D/gcc-plugin/mock-$a/kcbs-evs.so" \
        --status-file "$D/status-$a" --text-out "$D/text-$a" \
        --kcbx-out "$D/wire-$a"
done
```

| Case | Final groups | Complete idle groups |
|---|---:|---:|
| R01 | 71 | 69 |
| R02 | 90 | 88 |
| R03 | 245 | 240 |
| R04 | 247 | 241 |
| R05 | 236 | 215 |
| R06 | 81 | 80 |
| R07, pooled | 902 | 865 |

R07 read 4,267 records and yielded 2,646 units. Both runs emitted
903 status lines. Neither mock accepted a key or emitted scrolling text.
The four-symbol mock gave `no_audit` for all 865 complete groups.
The five-symbol mock gave `audit_failed` for all 865. Each flag count
matched an independent count using the mock's two high input bits
on the 15 present slots. No audit returned an error.

For a positive control I used a separate stub that checked the slot layout
and returned zero flags. R07 then had 865 accepted idle groups and 12,975
exact words. I rebuilt the full frame streams from the KCBX output.
The 485,551 MIME bytes and 7,080,240 G.192 bytes matched.

I also supplied two synthetic complete groups with a controlled model
and the five-symbol mock. Both text records decoded to `서울`. I checked
the status, text output, KCBX kind 8 payloads, sequence numbers and
receive times. I repeated the test with previous-unit context and the
character-set gate disabled.

## Findings and retests

Clang rejected pointer arithmetic on a string literal in the first build.
The corrected JSON escape handling passed both strict compiler builds.
A recorded source with an extra synthetic `hex` field initially bypassed
the recorded dump check. Both configurations now reject it with exit 2.

A burst of 20 complete non-idle groups in one Unix-domain socket write
delayed the first status until 872 milliseconds in one run.
The receiver now publishes status during a solve. In six retests the
first update arrived after 491 to 500 milliseconds, rounded to the
nearest millisecond.

I inspected the worker in `keys.c`. It owns the active solve and audit.
The main thread reads cached key counters and joins the worker before
finishing the group. I rebuilt with both compilers, using
`CFLAGS="-O1 -g -fsanitize=thread -fno-omit-frame-pointer -fno-pie"`
and `LDFLAGS=-no-pie`. ThreadSanitizer reported no race during the
20-group run. A test stub delayed each call by 75 milliseconds.
A lock checked for overlapping calls. No calls overlapped.
After an interrupt during the burst, reads and queue drops accounted
for all 60 input records. The final group, word counts, candidates and
text counts agreed on each status line.

## Accidental exposures

None. I used no sealed inputs, project oracle, outside decoder or host
source. I did not read any excluded scripts or external sources.

## Limits

Timing measurements describe this Linux host. In a separate run under
ThreadSanitizer, the client finished parsing and checking the first
line after 504 milliseconds. These measurements cannot guarantee
scheduling under arbitrary load.

The receiver has no demodulator. This audit did not test a live radio
capture, a host adapter or decoded audio. Mock flags and forced acceptance
measure software behaviour only. They provide no estimate of broadcast
key accuracy.
