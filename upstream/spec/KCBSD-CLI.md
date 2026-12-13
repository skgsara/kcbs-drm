<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# kcbsd: the command-line contract

Status: WIP (work in progress, unreviewed).

`kcbsd` is the command-line receiver built on `libkcbs-core`. It reads records of KCBS-2, the DRM
(Digital Radio Mondiale) shortwave service of North Korea's Korean Central Broadcasting Station (KCBS), from dump files
or from KCBX streams, runs them through the library ([`KCBS-ABI.md`](KCBS-ABI.md)), and writes frames, KCBX groups and
the status in JSON (JavaScript Object Notation). This file fixes its options, its modes, its outputs and its exit codes,
so that a host such as OpenWebRX+ or a script can run it without reading its code. `kcbs-receiver` is the same program
under another name, with the fixed command line that OpenWebRX+ gives the Dream receiver
([`KCBS-RECEIVER.md`](KCBS-RECEIVER.md)). The program picks its contract from the name it is called by
(`KCBS-RECEIVER.md` section 2).

Everything in this file is [design]. Evidence labels are as in [`README.md`](README.md) section 2.
Terms are as in [`L1-FORMAT.md`](L1-FORMAT.md) section 1.2.

## 1. Scope

Specified here: the inputs (dumps and KCBX), the outputs (G.192, storage frames for MIME
(Multipurpose Internet Mail Extensions) type `audio/evs`, KCBX groups, status JSON, the test-harness result), replay and
real-time mode, finality and the stall deadline, `--verify`, `--help`, `--version`, signals and exit codes.

Not specified here, and kept for later specs: text output (layer L2); audio output as PCM (pulse-code modulation) and
the options of the EVS (Enhanced Voice Services) plug-in (layer L3); RSCI input (the receiver status and control
interface of DRM) and any other input adapter. A build that lacks a later layer does not accept its options.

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
| `--dump FILE` | yes | a dump file (`L1-FORMAT.md` section 3); `-` is standard input |
| `--kcbx SPEC` | yes | KCBX records ([`KCBX.md`](KCBX.md)) from SPEC (section 3.2) |
| `--allow-truncated-tail` | no | a dump that ends in a truncated header or record is used up to that point (`L1-FORMAT.md` section 3) |

An input file that cannot be opened is an input error (section 9), for `--dump` and `--kcbx` alike.

### 3.1 Dumps

Each `--dump` is one source. `kcbsd` reads it with the rules of `L1-FORMAT.md` section 3 and pushes each record with
`kcbs_push_msc()` and this metadata:

| Field | Value |
|---|---|
| `source_id` | `kcbs_source_id()` of the UTF-8 (8-bit Unicode Transformation Format) name `file:` followed by the file's base name (the part after the last `/`); `file:-` for standard input |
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

A SPEC that starts with `tcp:`, `unix:` or `udp:` names a socket; any other SPEC is a file name, and `-` is standard
input:

| SPEC | Transport | Meaning |
|---|---|---|
| `FILE` or `-` | byte stream | a file, or standard input |
| `tcp:ADDR:PORT` | byte stream | listen on ADDR and PORT over TCP (the Transmission Control Protocol); each accepted connection is one byte stream |
| `unix:PATH` | byte stream | listen on a Unix-domain stream socket at PATH; each accepted connection is one byte stream |
| `udp:ADDR:PORT` | datagrams | bind ADDR and PORT over UDP (the User Datagram Protocol) and read one KCBX record per datagram |

PORT is the text after the last colon and ADDR the text before it, so an IPv6 (Internet Protocol version 6) address
needs no brackets (`tcp:::1:7373`); brackets are also accepted (`tcp:[::1]:7373`). ADDR may be left out (`tcp::7373`);
it is then `127.0.0.1`. `kcbsd` listens on another address only when the command line names it.

KCBX senders are trusted for finality. Any sender can build an intact record for any counter, which confirms that
counter, moves the horizon and can start an epoch (`KCBS-ABI.md` sections 4.2 to 4.4); `kcbsd` does not check that a
sender is a receiver. An operator who names an address other than a loopback one trusts every host that can reach it.

`kcbsd` reads KCBX by the reader steps of `KCBX.md` section 2 and maps each record as `KCBX.md` section 6 says: `MSC`
to `kcbs_push_msc()`, `UNIT` to `kcbs_push_unit()`, `END` to `kcbs_end_source()`. A `SERVICE` record is passed to
`kcbs_is_kcbs2()`, and its result sets `kcbs.service` in the status (`STATUS-JSON.md` section 4). A `HELLO` record sets
the source's name in the status; `kcbsd` keeps the names of at most 1,024 ids per input, dropping the one named longest
ago. A `GROUP` record on input, which the reader delivers, is skipped by `kcbsd` and counted in the input's
`skipped_unknown` (`STATUS-JSON.md` section 4.5). When a byte stream ends, every source seen on it that has not sent
`END` is ended (`KCBX.md` section 3.6).

In real-time mode, a KCBX source that has sent no `MSC` or `UNIT` record for `--idle-ms` milliseconds of host monotonic
time (section 6) is ended as for a lost connection: `kcbsd` calls `kcbs_end_source()`, and the status shows `ended`
`"disconnect"`. A datagram input has no connection whose end could end its sources, so without this rule a sender
that stops without `END` would keep its slot, and after `max_sources` such senders every new source would be refused.
A source that sends again after its end starts again (`KCBS-ABI.md` section 3.1).

Records from a remote sender must not stop the run:

- Before a push, `kcbsd` clears bits 3 to 31 of the metadata's `flags`, which a KCBX reader ignores
  (`KCBX.md` section 3.1) and the library refuses (`KCBS-ABI.md` section 3.3). It also clears bits 4 to 7 of the
  `ok_mask` of a `UNIT` record, which must be 0 (`KCBX.md` section 3.3) and which the library refuses
  (`KCBS-ABI.md` section 9).
- A record that the library refuses with `KCBS_E_ARG`, `KCBS_E_UNSUPPORTED` or `KCBS_E_LIMIT`
  (`KCBS-ABI.md` section 11), for example one with `source_id` 0 or one from a source beyond `max_sources`, is dropped.
  It is counted in the total `kcbs.rejected_input` of the status, and also in the `rejected_input` of its source when
  the status lists that source (`STATUS-JSON.md` sections 4 and 4.4). A line on standard error names the last source and
  error and the number of records refused since the previous such line, at most once per second.
- When the reader stops a byte stream from a connection (`KCBX.md` section 2), `kcbsd` closes that connection, ends
  the sources seen on it as for a lost connection, and writes a line to standard error; the run goes on. A file or
  standard input that the reader stops is an input error (section 9).
- Only `KCBS_E_NOMEM` and `KCBS_E_STATE` end the run, with exit status 5.

The same rules apply to records from dumps.

### 3.3 Several inputs

All inputs feed one context, so their records are pooled (`L1-FORMAT.md` section 6).

In replay mode (section 5) the inputs are read one after another, in the order of the command line: all records of the
first input, then all of the second, and so on. With at-flush finality, the default in replay (section 6), no group is
final before the end, so the result equals the batch result over the same inputs (`L1-FORMAT.md` sections 6 and 7),
which does not depend on their order, except for the container error reported and the source index of a truncated tail
(`L1-FORMAT.md` section 3). An input is an exception in three cases:

- Its records set flag bit 2. Rule B then does not assign them (`KCBS-ABI.md` section 3.3). The result can lack the
  units, packet rows and conflicts that only records assigned by rule B give. It can hold a unit, a packet row or a
  reassembly failure where the batch result has a conflict (`KCBS-ABI.md` section 5.2). Its report counts other than
  `files`, `records_read` and the two `rejected` counts can then differ from the batch report (`L1-FORMAT.md`
  sections 5.6 and 6.5).
- A source sends records after its `END` record. Or a later input, KCBX or dump, carries the `source_id` of a source of
  an earlier input, and that earlier input has ended. `kcbsd` has then already ended the source (section 3.1 for a dump;
  `KCBX.md` sections 3.6 and 6 for an `END` record or a KCBX input that has ended). The end clears the source's window
  and forgets its sequence state (`KCBS-ABI.md` section 4.7). Records that a window would have assigned across the end
  stay unassigned. The records after the end pass the checks of `KCBS-ABI.md` section 3.2 afresh. `kcbsd` can then
  accept records that a batch run drops as duplicate or backward records, and drop records that a batch run accepts,
  such as the record that completes a resync of the batch run. The result can then differ from the batch result in the
  ways of `KCBS-ABI.md` section 5.2.
- More of the input's sources are open at once than `--max-sources`. The library refuses the records of each further
  source with `KCBS_E_LIMIT`, and `kcbsd` drops them (section 3.2). The batch result over the same inputs includes the
  refused records; that of `KCBS-ABI.md` section 5.2, over the pushes that returned `KCBS_OK`, does not. The result can
  lack what the refused records give, also where a window of the batch run holds a refused record and assigns a record
  that the library accepted. It can hold a unit or a packet row where the batch result has a conflict, a packet row
  where the batch result has a reassembly failure, or a reassembly failure where the batch result has a conflict. A
  refused source can later take the slot of a source that has ended. The library then accepts the record with which it
  takes the slot, whatever its `seq` (`KCBS-ABI.md` sections 3.1 and 3.2). As after an end, `kcbsd` can then accept
  records that the batch run over the same inputs drops as duplicate or backward records, and drop records that the
  batch run accepts. The result can then also hold what that batch result lacks.

With `--finality horizon` in replay, the horizon passes the counters of the first input before the second is read. Let
the first counter that the second input confirms be x counters before the first input's first counter (x is 0 when they
are the same, and negative when the second input starts later), and let the first input span n counters, from its first
counter to the horizon. When n + x is from 2 - 2^31 to 0, that counter is ahead of the horizon, its push moves the
horizon to it (`KCBS-ABI.md` section 4.3), and no epoch starts. When n + x is
from 1 to 513 (513 groups are about 10 min), that counter is at the horizon or 512 counters or fewer behind it
(`kcbsd` keeps `epoch_backward` at 512), and its push starts no epoch. The second input's packets for the counters
behind the horizon are then late (`KCBS-ABI.md` section 5). The exception is the counters at the horizon or
less than W (`--horizon-groups`) behind it where the first input left no final group, either because its group there is
still held or because it had none. There the second input's packets are pooled, unless the limit of held groups makes
that group final before the second input reaches it. When `--max-held-groups` is not 0, a group that the second input
starts where the first input had none counts towards that limit. When that group would make more than
`--max-held-groups` groups held, the held group furthest behind the horizon other than that group, else the one at the
horizon, else the one nearest ahead of it, becomes final (`KCBS-ABI.md` section 4.6). When n + x is
from 514 to 2^31 + 1, that counter is more than 512 counters behind the horizon, and the push that confirms it starts an
epoch (`KCBS-ABI.md` section 4.4). The second input's groups are then pooled and handed out after the `KCBS_EV_EPOCH`
event, a second time where the first input had them. When n + x is 1 - 2^31 or less, that counter is behind the horizon,
and when n + x is more than 2^31 + 1, it is ahead of the horizon (`KCBS-ABI.md` section 3.4). Horizon replay is for
testing the live rules on one input.

Which groups the first input leaves held depends on the limit of held groups. The rest of this paragraph, with a limit
or without one, is about a first input in which no epoch starts and all its groups lie within one run of 2^31
consecutive counters (`KCBS-ABI.md` sections 3.4, 4.3 and 4.4). Such a run can cross the counter wrap. When no push of
the first input confirms a counter, the horizon stays unset, and without a limit every group of the first input stays
held. Without a limit (`--max-held-groups` 0), a first input that sets the horizon leaves held its groups at the horizon
and at the W - 1 counters behind it, and any of its groups ahead of the horizon, such as one at an unconfirmed last
counter (`KCBS-ABI.md` sections 4.2 and 4.3). If the first input started its groups in counter order and did not cross
the counter wrap while the horizon was unset, a limit at least as large as the number of these groups leaves the same
groups held at its end. A smaller `--max-held-groups` then leaves the last `--max-held-groups` of them held. When the
horizon was unset while the first input crossed the wrap, a limit that is reached before the horizon is set makes final
the group with the smallest counter (`KCBS-ABI.md` section 4.6). That can be a group after the wrap while older groups
from before the wrap are still held. While the first input is read, more groups can be held at once than at its end. A
push that starts a group holds it before its step 4 moves the horizon (`KCBS-ABI.md` section 4.8). A receiver that lags,
a false counter that no push confirms (`KCBS-ABI.md` sections 4.2 and 4.4) or a step back of the counter can hold more.
The limit can then make a group final earlier than the horizon would, and packets that come for it later are late, not
pooled, while its counter is closed (`KCBS-ABI.md` section 4). Count the groups held just after each offer of a packet
while the first input is read without a limit (`KCBS-ABI.md` sections 4.6 and 4.8). A limit at least as large as the
largest such count makes no group final before the second input is read. That count can be larger than the largest
`groups_held` after a push (`KCBS-ABI.md` section 8), by at most 2, since one push offers packets to at most two
counters (`KCBS-ABI.md` section 4.8 and `L1-FORMAT.md` sections 5.3 to 5.5).

In real-time mode the records are pushed in the order they arrive.

## 4. Outputs

| Option | Repeats | Meaning |
|---|---|---|
| `--g192 FILE` | no | G.192 frames (`L1-FORMAT.md` sections 10.1 and 10.2) |
| `--mime FILE` | no | frames in the storage format for MIME type `audio/evs` (`L1-FORMAT.md` sections 10.1 and 10.3) |
| `--kcbx-out SPEC` | no | KCBX `GROUP` records (section 4.2) |
| `--kcbx-name NAME` | no | the source name of the KCBX output (section 4.2); default `kcbsd`; a usage error without `--kcbx-out` |
| `--status-socket PATH` | no | status JSON on a Unix-domain socket server (`STATUS-JSON.md` section 1) |
| `--status-file FILE` | no | status JSON lines to FILE, `-` for standard output |
| `--result FILE` | no | the test-harness result of [`HARNESS.md`](HARNESS.md) section 2, `-` for standard output |
| `--overwrite` | no | replace output files that exist |

A run with no output is valid: it reads the input and prints the summary line at exit (section 8). At most one
output may be standard output. An output file that exists is a usage error unless `--overwrite` is given; `kcbsd` never
writes to an input file.

### 4.1 Frames

`--g192` and `--mime` write the 60 words of each `KCBS_EV_GROUP` event, in the order the events come out, by the rules
of `L1-FORMAT.md` section 10, including the filling of missing groups. No bad frames are inserted before the first group
of a run. After a `KCBS_EV_EPOCH` event none are inserted before the next group either, since the counters of a new
count do not continue those of the old one (`L1-FORMAT.md` section 10.1). A `--mime` file has its header once, at its
start (`L1-FORMAT.md` section 10.3), and not again after an epoch. The files are flushed after every group in real-time
mode.

### 4.2 KCBX output

`--kcbx-out SPEC` takes `FILE`, `-`, `tcp:ADDR:PORT` (connect to a listener), `unix:PATH` (connect to a listener) or
`udp:ADDR:PORT` (send one datagram per record); SPEC is read as in section 3.2 (so ADDR left out is `127.0.0.1`), except
that `-` is standard output. Every record `kcbsd` sends carries the `source_id` of `kcbs_source_id(NAME)`, where NAME is
the value of `--kcbx-name` (default `kcbsd`), because `kcbsd` forms the groups from all its sources
(`KCBX.md` section 3.7). Two instances that send to one reader need different names: a reader takes records with the
same name as one source (`KCBX.md` section 4). It sends:

1. a `HELLO` record at the start of the output and at the start of every new connection, and on a `udp:` output also
   every 10 s in real-time mode (a replay sends it only at the start), with `name` NAME, `host` set to the program and
   version (for example `"kcbsd 1.0.0"`), `freq_hz` 0 and `clock` `"none"`;
2. one `GROUP` record per `KCBS_EV_GROUP` event, in event order: `counter`, `group_flags`, and the 60 words with their
   states and known masks; `seq` is the number of `GROUP` records produced before it, sent or dropped, from 0, so that a
   reader sees a gap where records were dropped; `rx_time_us` is 0;
3. an `END` record with reason 0 when the run ends normally, or 2 when it ends with an error.

When a connection fails, `kcbsd` tries again every 2 s in real-time mode, and stops with an output error (section 9)
in replay mode. Records produced while a connection is down are dropped; the summary line (section 8) counts them.

### 4.3 Status JSON

`--status-socket` and `--status-file` write the objects of [`STATUS-JSON.md`](STATUS-JSON.md), at the cadence of its
section 2: every 500 ms of host time in real-time mode, once per final group and once at the end in replay mode.

### 4.4 Test-harness result

`--result` writes, when the run ends, the result object of `HARNESS.md` section 2 for all dump inputs together. It
needs at-flush finality (section 6) and replay mode, and every input must be a `--dump`; `--finality horizon` or
`--realtime` with `--result` is a usage error. On a container error the result is `{"error": CODE}` and the exit
status is 3.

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

The end of input: in replay mode, every input has reached its end (end of file, or `END` and the end of the stream).
In real-time mode, every input that can end has ended: a file or standard input at its end. A socket listener does not
end by itself, so a run with a socket input ends only by a signal (section 8).

## 6. Finality and the stall deadline

| Option | Default | Meaning |
|---|---|---|
| `--finality MODE` | `at-flush` in replay mode, `horizon` in real-time mode | `at-flush` gives `KCBS_FINAL_AT_FLUSH` and `horizon` gives `KCBS_FINAL_HORIZON` (`KCBS-ABI.md` section 4.1); `at-flush` with real-time mode is a usage error |
| `--horizon-groups W` | 4 | `horizon_groups` of the context, 1 to 256, since `kcbsd` keeps `epoch_backward` at 512 and `KCBS-ABI.md` section 2 requires it to be at least 2W; horizon mode only |
| `--max-held-groups M` | 64 in horizon mode, 0 in at-flush mode | `max_held_groups` of the context, 0 (no limit) or 1 to 1,048,576 (`KCBS-ABI.md` section 2); a value other than 0 with at-flush is a usage error |
| `--deadline-ms MS` | 4000 | the stall deadline in milliseconds; real-time mode only; 0 turns it off |
| `--max-sources N` | 16 | `max_sources` of the context, 1 to 1024 |
| `--idle-ms MS` | 10000 | a KCBX source with no `MSC` or `UNIT` record for MS milliseconds is ended (section 3.2); real-time mode only; a usage error without a `--kcbx` input; 0 turns it off |

An option given for a mode it does not apply to is a usage error. `kcbsd` opens one context with
`kcbs_config_default()` and these changes; the other fields keep their defaults.

At-flush is the default in replay so that several dumps give the batch result (section 3.3). Real-time input has no
end to flush at, and at-flush would hold every group in memory, so real-time mode uses the horizon.

In real-time mode, when MS milliseconds of host monotonic time pass without a push that confirmed a counter
(`counters_confirmed` did not grow), `kcbsd` calls `kcbs_flush()`, so held groups do not wait for input that has
stopped. The deadline also runs out while records still come in but all fall in an old band, since a push confirms no
counter there (`KCBS-ABI.md` sections 4.2 and 4.4). After a false counter that a push confirms by chance and that moves
the horizon far enough ahead to set such a band, that flush closes the false counter and the counters behind it. When
the true count, the broadcast's own counters, then starts no epoch, its records up to the false counter are late. While
the input moves, the horizon makes groups final: with W = 4, about 4.0 s after the last unit of a group reaches the
first receiver (`KCBS-ABI.md` section 4.3), which matches the playout deadline D = 4 s of the registered live receiver.
The default of the stall deadline is an open question for the owner ([`README.md`](README.md) section 5.1, item 4).

In replay mode there is no stall deadline. At the end of input (section 5) `kcbsd` calls `kcbs_flush()`, polls the
last events and ends the run. In real-time mode it does the same at the end of input or at a signal.

## 7. Verify mode

`kcbsd --verify VECTOR` runs one vector file of [`../vectors/`](../vectors/) and compares the result with the vector's
`expected` value by the equality rule of `HARNESS.md` section 2: every key present in `expected` must be equal. It runs
in replay mode with at-flush finality, and with `--allow-truncated-tail` when the vector's `allow_truncated_tail`
is true. It takes the synthetic case vectors (`../vectors/l1/S*.json`), whose sources are inside the file, and the
recorded vectors (`../vectors/recorded/R*.json`), whose dumps are looked up under `--dumps DIR`
(default: the current directory) by their paths and read as the inputs of one run, in the order of the vector's
`sources` list (`HARNESS.md` section 4.3). Any other file, a set file of `../vectors/l1/sets/` included, is a usage
error (status 2). A recorded vector any of whose dumps is missing or has another SHA-256 digest (Secure Hash
Algorithm, 256 bits) is skipped with exit status 0 and the word `skipped` on standard error. The output on standard
output is one line: `pass`, `fail` or `skipped`, a space and the vector id.

## 8. Help, version, signals and standard error

- `--help` prints the usage to standard output and exits 0.
- `--version` prints, as its first line, `kcbsd X.Y.Z; keys: yes|no; evs: yes|no; demod: yes|no`, where X.Y.Z is the
  program's version. `keys` says whether the build has the key layer. `evs` says whether an EVS plug-in is configured
  and loads, with a `kcbs_evs_abi()` the program accepts ([`EVS-PLUGIN.md`](EVS-PLUGIN.md) section 1); the options that
  configure one belong to layer L3, so in v1 it is always `no`. `demod` says whether the build has the DRM demodulator
  of `kcbs-receiver` (`KCBS-RECEIVER.md` section 2). The second line is the output of `kcbs_version()`. It exits 0.
- At the end of a run, `kcbsd` prints one summary line to standard error: the number of records read, units, complete
  groups, records dropped from input queues, records the library refused, KCBX records dropped on output, and the five
  KCBX reader counters (`KCBX.md` section 2) summed over the KCBX inputs.
- SIGINT and SIGTERM end the run as at the end of input (section 6): `kcbsd` stops reading its inputs and pushes nothing
  more; in real-time mode the records still in an input queue are dropped and counted in the source's `drops` and in the
  total `drops`. It then flushes the context, writes the last frames, groups and status, sends `END`, removes its status
  socket and exits with status 0. A second signal exits at once with status 130 for SIGINT and 143 for SIGTERM.
- SIGPIPE on an output is an output error (section 9) for that output in replay mode. In real-time mode the output is
  closed, a message goes to standard error, and the run goes on.

## 9. Exit codes

| Status | Meaning |
|---|---|
| 0 | the run ended normally, or `--verify` passed or skipped |
| 1 | `--verify` found a mismatch |
| 2 | usage error: an unknown option, a bad value or a forbidden combination; also a build without the demodulator called as `kcbs-receiver` or `dream`, except with `--version` (`KCBS-RECEIVER.md` section 2) |
| 3 | input error: an input file that cannot be opened, a dump with a bad record length or an unallowed truncated tail, or a KCBX file or standard input that its reader stops (`KCBX.md` section 2) |
| 4 | output error: an output that cannot be opened, or one that cannot be written in replay mode |
| 5 | library error: a call returned `KCBS_E_NOMEM` or `KCBS_E_STATE` |
| 130 | a second SIGINT |
| 143 | a second SIGTERM |

A message on standard error names the cause of every status other than 0. [design]
