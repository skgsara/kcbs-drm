<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# kcbsd

The [owner confirmed step 6](../../docs/owner-decisions-step6-2026-12-14.md) on 2026-12-14 UTC.
See the [independent checks](PARITY-PROVENANCE.md) for results and limits.

`kcbsd` reads records from the KCBS-2 data service of the Korean Central
Broadcasting Station (KCBS). It uses [libkcbs-core](../spec/KCBS-ABI.md) for
layer 1 (L1). Layer 2 (L2) adds [libkcbs-keys](../spec/KCBS-KEYS-ABI.md) for
key recovery, optional syntax checks and scrolling text.

This build has no Digital Radio Mondiale (DRM) demodulator. The
`kcbs-receiver` and `dream` links report `demod: no` with `--version`.
Other invocations of those names exit 2. The program does not synthesize
audio.

## Build and check

Run these commands from `upstream/kcbsd` on Linux. The build uses a C99
compiler, Make and the system libraries. Tests use Python 3 and, for the
L2 header check, a C++11 compiler. The L2 host uses the dynamic loader and
POSIX (Portable Operating System Interface) threads.

```sh
make
/tmp/kcbsd-build/kcbsd --version
make check
make check KCBS_ENABLE_KEYS=1 BUILD_DIR=/tmp/kcbsd-with-keys
```

Use a fresh build directory when changing compilers or sanitizer flags.
The default directory is `/tmp/kcbsd-build`. Use a private build directory
on a shared machine. Neither build installs files. The two test libraries
under the L2 build directory simulate the plug-in interface. They have no
decoder and cannot validate real frames.

## Replay a dump

A dump holds length-prefixed main service channel records. Pass `--dump`
once per file. The default replay pools all inputs before it finalizes
groups. It preserves input order for error reporting.

```sh
app=/tmp/kcbsd-build/kcbsd
"$app" --dump capture.bin --result report.json --status-file status.jsonl
"$app" --dump capture.bin --g192 frames.g192 --mime frames.evs
"$app" --verify ../vectors/l1/S01-rule-b-intact-group.json
```

`--result` writes the [test harness result](../spec/HARNESS.md). The status
file has one JavaScript Object Notation (JSON) object per final group and a
last object at exit. Use `-` for standard input or for one output on standard
output. A summary goes to standard error. Existing files require
`--overwrite`. Use distinct input and output files.

G.192 and Multipurpose Internet Mail Extensions (MIME) output follow
[the frame rules](../spec/L1-FORMAT.md#10-g192-and-mime-output). Only exact
words produce good frames. With L1 alone every frame is marked bad.

## Receive KCBX records

[KCBX](../spec/KCBX.md) is the record transport. File input defaults to
replay. Socket input selects real-time operation. This example listens on
the loopback address over Transmission Control Protocol (TCP) and publishes
status on a Unix-domain socket.

```sh
"$app" --kcbx tcp::7373 --status-socket ./status.sock --kcbx-out groups.kcbx
```

The other socket forms are `unix:PATH` and `udp:ADDR:PORT` for User Datagram
Protocol (UDP). Inputs listen. Outputs connect. Only expose a listener to
trusted senders. A sender can change which groups become final.

Real-time mode keeps 64 records per input. A full queue loses the oldest
record. The host counts those losses and reports library refusals separately.
It emits a [status object](../spec/STATUS-JSON.md) every 500 milliseconds.
The default horizon is four groups. A four-second stall flushes held groups.
An idle KCBX source ends after ten seconds. Use an interrupt or termination
signal to stop a listener and flush the remaining groups.

## Use the key layer

Supply a KMTK version 1 [model file](../spec/L2-FORMAT.md) to activate L2.
To accept keys, provide a trusted, locally built Enhanced Voice Services
(EVS) plug-in with the [optional audit function](../spec/EVS-PLUGIN.md).
The host loads it into the receiver process. Without an audit function,
status still reports key candidates and margins.

```sh
app=/tmp/kcbsd-with-keys/kcbsd
"$app" --version --evs-lib ./local-evs.so
"$app" --dump capture.bin --model model.kmtk --evs-lib ./local-evs.so \
    --text-out text.jsonl --status-file keys.jsonl --kcbx-out decoded.kcbx
```

See [the command-line contract](../spec/KCBSD-CLI.md) for option ranges,
combinations and exit codes.
