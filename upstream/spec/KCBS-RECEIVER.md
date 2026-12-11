<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# kcbs-receiver: the process contract

Status: WIP (unreviewed).

`kcbs-receiver` is `kcbsd` ([`KCBSD-CLI.md`](KCBSD-CLI.md)) under another name, with a DRM (Digital Radio Mondiale)
demodulator inside. It takes the command line, the input and the output that OpenWebRX+ gives the Dream receiver, so
that OpenWebRX+ can run it in Dream's place for KCBS-2 without a change to its process handling. This file fixes that
contract: the command line, the sample streams, the status socket, help and version, signals and the network.

Evidence labels are as in [`README.md`](README.md), section "Evidence labels". The OpenWebRX+ facts are [documented:
OpenWebRX+ `github.com/luarvique/openwebrx` at commit `9bfc9212`, `csdr/module/drm.py`, `csdr/chain/drm.py`,
`owrx/feature.py` and `owrx/monitor.py`; the Dream 2.2.4 fork `github.com/wwek/dream` at commit `fddf0cc6`,
`src/util/Settings.cpp` help text and `src/util/StatusBroadcast.cpp`], read for interface facts only. The rest is
[design].

## 1. How OpenWebRX+ runs Dream

- OpenWebRX+ starts the receiver with the fixed arguments `-c 6 --sigsrate 48000 --audsrate 48000 -I - -O -`, and adds
  `--status-socket PATH` when it has a socket path. Dream's help text gives `-c 6` as I/Q (in-phase and quadrature)
  input with a 0 Hz IF (intermediate frequency). [documented]
- Standard input and standard output both carry interleaved 16-bit samples in pairs (OpenWebRX+'s `COMPLEX_SHORT`
  format): I and Q on input, two audio channels on output, at 48,000 pairs per second. [documented]
- OpenWebRX+ asks for a status socket only when the receiver passes its feature test: it runs the receiver with
  `--help`, reads standard error line by line, and passes when a line contains `--status-socket`. Dream's line is
  `--status-socket <s>  Unix domain socket path for status broadcast`. [documented]
- The socket path is a new name in OpenWebRX+'s temporary folder, and OpenWebRX+ deletes any old file at it first.
  OpenWebRX+ is the client: it connects with a 5 s timeout and reconnects after 1 s, then 1.5 times longer each try,
  up to 10 s. When the DRM module stops, OpenWebRX+ removes the socket path. [documented]

## 2. Command line

`kcbs-receiver` accepts exactly these options, in any order:

| Option | Value |
|---|---|
| `-c` | `6` |
| `--sigsrate` | `48000` |
| `--audsrate` | `48000` |
| `-I` | `-` |
| `-O` | `-` |
| `--status-socket` | a path; optional |

It also accepts the output and finality options of `KCBSD-CLI.md` sections 4 and 6 (`--g192`, `--mime`,
`--kcbx-out`, `--status-file`, `--overwrite`, `--finality horizon`, `--horizon-groups`, `--max-held-groups`,
`--deadline-ms`), for testing. It takes no input option: its only input is standard input. Any other option, or any
other value for the options in the table, is a usage error (exit status 2) with a message on standard error that
names the option. [design]

## 3. Input and output

- Standard input: signed 16-bit little-endian integers, I then Q, 48,000 pairs per second, centred on 0 Hz. A
  trailing odd byte or a lone I value at the end of input is ignored. [documented: the format] [design: little-endian,
  as on every host OpenWebRX+ ships for, and the trailing bytes]
- Standard output: signed 16-bit little-endian integers, left then right, 48,000 pairs per second. For every pair read
  from standard input, one pair is written, after a fixed delay of at most 1 s; the delay is the same for the whole
  run. So OpenWebRX+'s audio chain never starves and never builds up a backlog. [design]
- Until a later spec defines audio (the EVS plug-in, layer L3), every output pair is silence (0, 0). With L1 alone no
  word is exact (L1-FORMAT section 10.1), so there is nothing to play. [design]
- When standard input ends, `kcbs-receiver` writes the output still owed, finishes the run as `kcbsd` does in
  real-time mode at the end of input (`KCBSD-CLI.md` section 6), and exits 0. [design]

## 4. The demodulator and the KCBS-2 service

- The demodulator inside `kcbs-receiver` is a Dream build without FDK-AAC and without EVS. It decodes no audio service:
  `kcbs-receiver` is for KCBS-2 only, and a host keeps the ordinary Dream for other DRM stations. [design, following
  the plan's rule that the Dream which `kcbs-receiver` runs is built without FDK-AAC and EVS]
- From the demodulator's FAC (fast access channel) and SDC (service description channel), `kcbs-receiver` fills a
  `kcbs_sdc_info` for each data service and calls `kcbs_is_kcbs2()` ([`KCBS-ABI.md`](KCBS-ABI.md) section 10). The MSC
  (main service channel) records of the matching service go to the library with `kcbs_push_msc()`. How the records are
  taken from Dream is up to the implementation. [design]
- Metadata of each record: `source_id` is `kcbs_source_id()` of `"kcbs-receiver"`; `seq` counts the demodulator's DRM
  frames, including frames it could not decode; `rx_time_us` is the host's UTC time when the frame was demodulated;
  `freq_hz` is 0 (OpenWebRX+ does not pass the frequency); `snr_cdb` and `robustness` come from the demodulator; `flags`
  is 0. [design]
- When the demodulator loses frame synchronisation, `kcbs-receiver` calls `kcbs_end_source()`. The next record after
  synchronisation returns starts the source again, so no salvage window spans the loss. [design]
- Finality is horizon mode with the stall deadline of `KCBSD-CLI.md` section 6, as in `kcbsd --realtime`. [design]

## 5. Status socket

With `--status-socket PATH`, `kcbs-receiver` serves the status JSON of [`STATUS-JSON.md`](STATUS-JSON.md) on PATH, by
the rules of its section 1, every 500 ms. The Dream keys carry the demodulator's values, as `STATUS-JSON.md` section 3
says. Without the option, it opens no status socket: unlike Dream 2.2.4, it has no default path. [documented: Dream's
default path] [design: no default]

## 6. Help, version and signals

- `--help` writes the usage to standard error and exits 0. It holds a line that contains
  `--status-socket <s>`, so that OpenWebRX+'s feature test passes. [documented: the test] [design]
- `--version` writes, to standard output, the line `kcbs-receiver X.Y.Z; keys: yes|no; evs: yes|no`, then the output
  of `kcbs_version()`, then the version of the Dream build inside. It exits 0. [design]
- SIGTERM and SIGINT end the run within 1 s: `kcbs-receiver` stops reading, flushes the context, removes its status
  socket and exits 0. A write to a closed standard output (SIGPIPE) also ends the run, with exit status 0. [design]

## 7. Network and files

- `kcbs-receiver` opens no network socket except a KCBX output to a loopback address (`127.0.0.1` or `::1`) when
  `--kcbx-out` asks for one. Any other address is a usage error. [design]
- It writes no file except its outputs and its status socket. [design]

## 8. Exit codes

As in `KCBSD-CLI.md` section 9: 0 normal end, 2 usage error, 3 input error, 4 output error, 5 library error.
