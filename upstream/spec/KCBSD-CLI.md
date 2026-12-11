<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# kcbsd: the command-line contract

Status: WIP (unreviewed).

`kcbsd` is the command-line receiver built on `libkcbs-core`. It reads KCBS-2 records from dump files or from KCBX
streams, runs them through the library ([`KCBS-ABI.md`](KCBS-ABI.md)), and writes frames, KCBX groups and the status
JSON. This file fixes its options, its modes, its outputs and its exit codes, so that a host such as OpenWebRX+ or a
script can run it without reading its code. `kcbs-receiver` is the same program under another name with a fixed
command line for OpenWebRX+ ([`KCBS-RECEIVER.md`](KCBS-RECEIVER.md)).

Everything in this file is [design]. Evidence labels are as in [`README.md`](README.md), section "Evidence labels".
Terms are as in [`L1-FORMAT.md`](L1-FORMAT.md) section 1.2.

## 1. Scope

Specified here: the inputs (dumps and KCBX), the outputs (G.192, MIME, KCBX groups, status JSON, the test-harness
result), replay and real-time mode, finality and the deadline, `--verify`, `--help`, `--version`, signals and exit
codes.

Not specified here, and kept for later specs: text output (layer L2), audio output (PCM, pulse-code modulation) and the
EVS plug-in options (layer L3), RSCI input (the DRM receiver status and control interface) and any other input adapter.
A build that lacks a later layer does not accept its options.

## 2. Command line

```
kcbsd [INPUT ...] [OUTPUT ...] [MODE ...]
kcbsd --verify VECTOR [--dumps DIR]
kcbsd --help
kcbsd --version
```

Options are long options only. A value follows its option as the next argument (`--g192 out.g192`) or after `=`
(`--g192=out.g192`). An option that can repeat says so. An unknown option, a missing value, a value out of range or a
combination this file forbids is a usage error (section 9).

## 3. Inputs

At least one input is needed. Inputs are opened in the order given.

| Option | Repeats | Meaning |
|---|---|---|
| `--dump FILE` | yes | a dump file (L1-FORMAT section 3); `-` is standard input |
| `--kcbx SPEC` | yes | KCBX records ([`KCBX.md`](KCBX.md)) from SPEC (section 3.2) |
| `--allow-truncated-tail` | no | a dump that ends in a truncated header or record is used up to that point (L1-FORMAT section 3) |

### 3.1 Dumps

Each `--dump` is one source. `kcbsd` reads it with the rules of L1-FORMAT section 3 and pushes each record with
`kcbs_push_msc()` and this metadata:

| Field | Value |
|---|---|
| `source_id` | `kcbs_source_id()` of the UTF-8 name `file:` followed by the file's base name (the part after the last `/`); `file:-` for standard input |
| `seq` | the record's index in the file, from 0 |
| `rx_time_us` | 0 |
| `freq_hz` | 0 |
| `snr_cdb` | `INT16_MIN` |
| `robustness` | 255 |
| `flags` | `KCBS_META_FROM_FILE` |

At the end of the file `kcbsd` calls `kcbs_end_source()`. Two dumps whose names give the same `source_id` are a usage
error: rename one of the files. A bad record length, and a truncated tail without `--allow-truncated-tail`, are input
errors (section 9).

### 3.2 KCBX inputs

SPEC is one of:

| SPEC | Transport | Meaning |
|---|---|---|
| `FILE` or `-` | byte stream | a file, or standard input |
| `tcp:ADDR:PORT` | byte stream | listen on ADDR and PORT; each accepted connection is one byte stream |
| `unix:PATH` | byte stream | listen on a Unix-domain stream socket at PATH; each accepted connection is one byte stream |
| `udp:ADDR:PORT` | datagrams | bind ADDR and PORT and read one KCBX record per datagram |

ADDR may be left out (`tcp::7373`); it is then `127.0.0.1`. `kcbsd` listens on another address only when the command
line names it. A name that is neither a transport prefix nor an existing file is a usage error.

`kcbsd` reads KCBX by the reader rules of `KCBX.md` and maps each record as `KCBX.md` section 6 says: `MSC` to
`kcbs_push_msc()`, `UNIT` to `kcbs_push_unit()`, `END` to `kcbs_end_source()`. A `SERVICE` record is passed to
`kcbs_is_kcbs2()`, and its result sets `kcbs.service` in the status (`STATUS-JSON.md` section 4). A `HELLO` record sets
the source's name in the status. A `GROUP` record on input is skipped and counted as an unknown kind. When a byte
stream ends, every source seen on it that has not sent `END` is ended (`KCBX.md` section 3.6).

### 3.3 Several inputs

All inputs feed one context, so their records are pooled (L1-FORMAT section 6). In replay mode (section 5) the
records of the inputs are pushed in the order of the command line: all records of the first input, then all of the
second, and so on, so the result is the batch result over the inputs in that order. In real-time mode they are pushed
in the order they arrive.

## 4. Outputs

| Option | Repeats | Meaning |
|---|---|---|
| `--g192 FILE` | no | G.192 frames (L1-FORMAT sections 10.1 and 10.2) |
| `--mime FILE` | no | MIME (Multipurpose Internet Mail Extensions) storage frames (L1-FORMAT sections 10.1 and 10.3) |
| `--kcbx-out SPEC` | no | KCBX `GROUP` records (section 4.2) |
| `--status-socket PATH` | no | status JSON on a Unix-domain socket server (`STATUS-JSON.md` section 1) |
| `--status-file FILE` | no | status JSON lines to FILE, `-` for standard output |
| `--result FILE` | no | the test-harness result of [`HARNESS.md`](HARNESS.md) section 2, `-` for standard output |
| `--overwrite` | no | replace output files that exist |

A run with no output is valid: it reads the input and reports the counters at exit (section 8). At most one output
may be standard output. An output file that exists is a usage error unless `--overwrite` is given; `kcbsd` never
writes to an input file.

### 4.1 Frames

`--g192` and `--mime` write the 60 words of each `KCBS_EV_GROUP` event, in the order the events come out, by the
rules of L1-FORMAT section 10, including the filling of missing groups. The first group of a run is preceded by
nothing. A new epoch (`KCBS_EV_EPOCH`) is a step backward, so it inserts nothing. The files are flushed after every
group in real-time mode.

### 4.2 KCBX output

`--kcbx-out SPEC` takes `FILE`, `-`, `tcp:ADDR:PORT` (connect to a listener), `unix:PATH` (connect to a listener) or
`udp:ADDR:PORT` (send one datagram per record). `kcbsd` sends:

1. a `HELLO` record at the start, with `name` `"kcbsd"`, `host` set to the program and version (for example
   `"kcbsd 1.0.0"`), `freq_hz` 0 and `clock` `"none"`;
2. one `GROUP` record per `KCBS_EV_GROUP` event, in event order: `counter`, `group_flags`, and the 60 words with their
   states and known masks; `seq` is the number of `GROUP` records sent before it; `rx_time_us` is 0; `source_id` is the
   id of the only source when the run has had exactly one source, and 0 otherwise;
3. an `END` record with reason 0 when the run ends normally, or 2 when it ends with an error.

The `HELLO` and `END` records carry the `source_id` of `kcbs_source_id("kcbsd")`. When a connection fails, `kcbsd`
retries every 2 s in real-time mode and stops with an output error (section 9) in replay mode. Records produced while a
connection is down are dropped; the summary line on standard error (section 8) counts them.

### 4.3 Status JSON

`--status-socket` and `--status-file` write the objects of [`STATUS-JSON.md`](STATUS-JSON.md), at the cadence of its
section 2: every 500 ms of host time in real-time mode, once per final group and once at the end in replay mode.

### 4.4 Test-harness result

`--result` writes, when the run ends, the result object of `HARNESS.md` section 2 for all dump inputs together. It
needs at-flush finality (section 6), and every input must be a `--dump`. With `--result`, finality is at-flush unless
`--finality` says otherwise, and `--finality horizon` with `--result` is a usage error. On a container error the
result is `{"error": CODE}` and the exit status is 3.

## 5. Replay and real-time mode

| Option | Meaning |
|---|---|
| `--replay` | read every input to its end as fast as the outputs take it; never drop a record |
| `--realtime` | read inputs as they arrive; drop the oldest queued records when a queue is full |

The default is `--replay` when every input is a file or standard input, and `--realtime` when any input is a socket.
`--replay` with a socket input is a usage error.

In replay mode `kcbsd` uses no clock for any decision: the outputs depend only on the inputs and the options. Each
input is read in turn, and a slow output blocks the reading.

In real-time mode each input has a queue of 64 records between its reader and the library. When a queue is full, the
oldest record in it is dropped and counted in the source's `drops` and in the total `drops` of the status. The library
sees a dropped record as a gap in `seq` (`KCBS-ABI.md` section 3.2), so no salvage rule spans it.

## 6. Finality and the deadline

| Option | Default | Meaning |
|---|---|---|
| `--finality MODE` | `horizon`, or `at-flush` with `--result` | `horizon` gives `KCBS_FINAL_HORIZON`, `at-flush` gives `KCBS_FINAL_AT_FLUSH` (`KCBS-ABI.md` section 4.1) |
| `--horizon-groups W` | 4 | `horizon_groups` of the context |
| `--max-held-groups M` | 64 in horizon mode, 0 in at-flush mode | `max_held_groups` of the context; at-flush mode needs 0 |
| `--deadline-ms D` | 4000 | the stall deadline in real-time mode; 0 turns it off |

`kcbsd` opens one context with `kcbs_config_default()` and these changes. The other fields keep their defaults.

In real-time mode, when D milliseconds of host monotonic time pass without a push that confirmed a counter
(`counters_confirmed` did not grow), `kcbsd` calls `kcbs_flush()`, so held groups do not wait for input that has
stopped. While the input moves, the horizon makes groups final: with W = 4, about 4.0 s after the last unit of a group
reaches the first receiver (`KCBS-ABI.md` section 4.3), which is the playout deadline D = 4 s of the registered live
receiver. The default of D is an open question for the owner ([`README.md`](README.md)).

In replay mode there is no deadline. When every input has ended, `kcbsd` calls `kcbs_flush()`, polls the last events
and ends the run.

## 7. Verify mode

`kcbsd --verify VECTOR` runs one vector file of [`../vectors/`](../vectors/) and compares the result with the
vector's `expected` value by the equality rule of `HARNESS.md` section 2. It takes the synthetic case vectors
(`../vectors/l1/S*.json`), whose sources are inside the file, and the recorded vectors (`../vectors/recorded/R*.json`),
whose dumps are looked up under `--dumps DIR` (default: the current directory) by the path the vector names. A recorded
vector whose dump is missing or has another SHA-256 is skipped with exit status 0 and the word `skipped` on standard
error. The output on standard output is one line: `pass`, `fail` or `skipped`, a space and the vector id.

## 8. Help, version, signals and standard error

- `--help` prints the usage to standard output and exits 0.
- `--version` prints, as its first line, `kcbsd X.Y.Z; keys: yes|no; evs: yes|no`, where X.Y.Z is the program's
  version and the two words say whether the build has the key layer and the EVS plug-in loader. The second line is the
  output of `kcbs_version()`. It exits 0.
- At the end of a run, `kcbsd` prints one summary line to standard error: the number of records read, units, complete
  groups, records dropped from input queues and KCBX records dropped on output.
- SIGINT and SIGTERM end the run as if every input had ended: in real-time mode `kcbsd` flushes the context, writes the
  last frames, groups and status, sends `END`, removes its status socket and exits 0. A second signal exits at once with
  status 130 for SIGINT and 143 for SIGTERM.
- SIGPIPE on an output is an output error (section 9) for that output in replay mode. In real-time mode the output is
  closed, a message goes to standard error, and the run goes on.

## 9. Exit codes

| Status | Meaning |
|---|---|
| 0 | the run ended normally, or `--verify` passed or skipped |
| 1 | `--verify` found a mismatch |
| 2 | usage error: an unknown option, a bad value or a forbidden combination |
| 3 | input error: a dump with a bad record length or an unallowed truncated tail, a KCBX stream that stops by its reader rules, or an input that cannot be opened |
| 4 | output error: an output that cannot be opened or written in replay mode |
| 5 | library error: a call returned `KCBS_E_NOMEM` or another error that `kcbsd` cannot handle |

A message on standard error names the cause of every status other than 0. [design]
