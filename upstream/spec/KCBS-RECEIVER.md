<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# kcbs-receiver: the process contract

Status: layer-L1 contract reviewed and confirmed by the owner on 2026-12-13 (rounds 29 and 30); layer-L2 option
additions (`KCBS_ENABLE_KEYS`) accepted by the independent verifier (L2 rounds 1 and 2); awaiting owner review.

`kcbs-receiver` is `kcbsd` ([`KCBSD-CLI.md`](KCBSD-CLI.md)) under another name, with a DRM (Digital Radio Mondiale)
demodulator inside. It takes the command line, the input and the output that OpenWebRX+ gives the Dream receiver, so
that OpenWebRX+ can run it in place of Dream for KCBS-2, the DRM shortwave service of North Korea's Korean Central
Broadcasting Station (KCBS). This file fixes that contract: how it is installed and named, the command line, the sample
streams, the status socket, help and version, signals and the network.

Evidence labels are as in [`README.md`](README.md) section 2. Facts from this repository's record of host projects are
[documented: docs/upstream-hosts-2026-12-05.md]. Facts from OpenWebRX+ (`github.com/luarvique/openwebrx` at
commit `9bfc9212`: `csdr/module/drm.py`, `csdr/chain/drm.py`, `owrx/feature.py`, `owrx/monitor.py`) and from the
Dream 2.2.4 fork (`github.com/wwek/dream` at commit `fddf0cc6`: the help text of `src/util/Settings.cpp`,
`src/util/StatusBroadcast.cpp`) come from reading that the owner has not confirmed; they are
[documented beyond permission], and [`README.md`](README.md) section 5.1, item 14, asks the owner about them. The rest
is [design].

## 1. How OpenWebRX+ runs Dream

- For each user who picks DRM, OpenWebRX+ starts one process with the command line
  `dream -c 6 --sigsrate 48000 --audsrate 48000 -I - -O -`, and adds `--status-socket PATH` when it has a socket path.
  Standard input carries I/Q (in-phase and quadrature) samples as signed 16-bit pairs at 48,000 pairs per second,
  centred on 0 Hz. [documented: docs/upstream-hosts-2026-12-05.md] Dream's help text gives `-c 6` as I/Q input with
  a 0 Hz IF (intermediate frequency). [documented beyond permission]
- Standard output carries interleaved signed 16-bit samples in pairs (OpenWebRX+'s `COMPLEX_SHORT` format), two audio
  channels at 48,000 pairs per second. [documented beyond permission] The process contract sketched in
  `docs/upstream-hosts-2026-12-05.md` gives mono output instead; this page follows OpenWebRX+'s chain, which reads
  pairs.
- OpenWebRX+ asks for a status socket only when the receiver passes its feature test: it runs `dream --help`, reads
  standard error line by line, and passes when a line contains `--status-socket`. Dream's line is
  `--status-socket <s>  Unix domain socket path for status broadcast`. [documented beyond permission]
- The socket path is a new name in OpenWebRX+'s temporary folder, and OpenWebRX+ deletes any old file at it first.
  OpenWebRX+ is the client: it connects with a 5 s timeout and reconnects after 1 s, then 1.5 times longer each try,
  up to 10 s. When the DRM module stops, OpenWebRX+ removes the socket path. [documented beyond permission]

## 2. Name and install

The one program has two contracts and picks one from the base name of its `argv[0]` (the part after the last `/`):
`kcbs-receiver` and `dream` give this page's contract; any other name, `kcbsd` included, gives `KCBSD-CLI.md`. The two
differ: this page writes `--help` to standard error, takes the short options of section 3, and reads I/Q, where
`kcbsd` reads records. [design]

A build without the demodulator (section 5) cannot keep this contract. Called as `kcbs-receiver` or `dream`, it answers
`--version` as section 7 says, with `demod: no`, and exits 0; any other command line, `--help` included, writes to
standard error one line that says the build has no DRM demodulator; that line does not contain `--status-socket`. It
exits with status 2. [design] OpenWebRX+'s feature test (section 1) then fails, so OpenWebRX+ asks such a build for no
status socket. [documented beyond permission: the test] Whether OpenWebRX+ still starts it for DRM is not known from the
sources of this spec; if it does, the program exits with status 2 at once. A host's own check can require `demod: yes`
in the `--version` line. [design]

A host can run it in two ways (an open question for the owner, [`README.md`](README.md) section 5.1, item 18):

- A new OpenWebRX+ mode that starts `kcbs-receiver` with this page's command line. This is the integration that
  `docs/upstream-hosts-2026-12-05.md` proposes; it needs a change to OpenWebRX+ (its feature test, a mode and a chain).
  [documented: docs/upstream-hosts-2026-12-05.md] [design]
- For a test, with no change to OpenWebRX+: a link named `dream` to the program, earlier in OpenWebRX+'s search path
  than the real Dream. OpenWebRX+ then runs `kcbs-receiver` for every DRM user, so the install can decode KCBS-2 only.
  [design]

## 3. Command line

`kcbs-receiver` accepts these options, in any order:

| Option | Value |
|---|---|
| `-c` | `6` |
| `--sigsrate` | `48000` |
| `--audsrate` | `48000` |
| `-I` | `-` |
| `-O` | `-` |
| `--status-socket` | a path; optional |

For testing and layer L2 it also accepts these options of `KCBSD-CLI.md` sections 4, 6 and 10: `--g192`, `--mime`,
`--kcbx-out`, `--kcbx-name` (default `kcbs-receiver`), `--status-file`, `--overwrite`, `--finality horizon`,
`--horizon-groups`, `--max-held-groups`, `--deadline-ms`, and (when built with `KCBS_ENABLE_KEYS`) `--model`,
`--evs-lib`, `--text-out`, `--no-prev-unit` and `--no-text-charset-gate`. None of its outputs (`--text-out` included)
may be `-`, because standard output carries the audio. It takes no input option other than standard input. Any other
option or value, `-` for an output, or an L2 option in a build without `KCBS_ENABLE_KEYS`, is a usage error
(exit status 2) with a message on standard error that names the option. [design]

## 4. Input and output

- Standard input: signed 16-bit little-endian integers, I then Q, 48,000 pairs per second, centred on 0 Hz. A
  trailing odd byte or a lone I value at the end of input is ignored. [documented: the format,
  docs/upstream-hosts-2026-12-05.md] [design: little-endian, and the trailing bytes]
- Standard output: signed 16-bit little-endian integers, left then right, 48,000 pairs per second. For every pair read
  from standard input, one pair is written, after a fixed delay of at most 1 s; the delay is the same for the whole
  run. So OpenWebRX+'s audio chain never starves and never builds up a backlog. [design]
- Until layer L3 specifies audio synthesis from the EVS (Enhanced Voice Services) plug-in, every output sample pair is
  silence (0, 0). Layer L2 produces exact role-0 frames (`KCBS_WORD_EXACT`) for `--g192`, `--mime`, `--kcbx-out` and
  text output (`--text-out`), without synthesising audio. [design]
- When standard input ends, `kcbs-receiver` writes the output still owed, ends the run as `kcbsd` does at the end of
  input in real-time mode (`KCBSD-CLI.md` sections 5 and 6), and exits 0. [design]

## 5. The demodulator and the KCBS-2 service

- The demodulator inside `kcbs-receiver` is a Dream build without FDK-AAC (the Fraunhofer decoder of AAC, Advanced
  Audio Coding) and without EVS. It decodes no audio service: `kcbs-receiver` is for KCBS-2 only, and a host keeps the
  ordinary Dream for other DRM stations. [design, following the work plan's rule that the Dream which `kcbs-receiver`
  runs is built without FDK-AAC and EVS]
- From the demodulator's FAC (fast access channel) and SDC (service description channel), `kcbs-receiver` fills a
  `kcbs_sdc_info` for each data service and calls `kcbs_is_kcbs2()` ([`KCBS-ABI.md`](KCBS-ABI.md) section 10). The MSC
  (main service channel) records of the matching service go to the library with `kcbs_push_msc()`. How the records are
  taken from Dream is up to the implementation. [design]
- Metadata of each record: `source_id` is `kcbs_source_id()` of `"kcbs-receiver"`, and the status names the source
  `kcbs-receiver` (`STATUS-JSON.md` section 4.4); `seq` counts the demodulator's DRM frames, including frames it could
  not decode; `rx_time_us` is the host's time in UTC (Coordinated Universal Time) when the frame was demodulated;
  `freq_hz` is 0 (OpenWebRX+ does not pass the frequency); `snr_cdb` and `robustness` come from the demodulator; `flags`
  is 0. [design]
- When the demodulator loses frame synchronisation, `kcbs-receiver` calls `kcbs_end_source()`. The next record after
  synchronisation returns starts the source again, so no salvage window spans the loss. [design]
- Finality is horizon mode with the stall deadline of `KCBSD-CLI.md` section 6, as in `kcbsd --realtime`. [design]

## 6. Status socket

With `--status-socket PATH`, `kcbs-receiver` serves the status JSON (JavaScript Object Notation) of
[`STATUS-JSON.md`](STATUS-JSON.md) on PATH, by the rules of its section 1, every 500 ms. The Dream keys carry the
demodulator's values, as `STATUS-JSON.md` section 3 says. Without the option, it opens no status socket: unlike
Dream 2.2.4, it has no default path. [documented beyond permission: Dream's default path] [design: no default]

## 7. Help, version and signals

- `--help` writes the usage to standard error and exits 0. It holds a line that contains `--status-socket <s>`, so
  that OpenWebRX+'s feature test passes. [documented beyond permission: the test] [design]
- `--version` writes, to standard output, the line `kcbs-receiver X.Y.Z; keys: yes|no; evs: yes|no; demod: yes|no`, with
  the meaning of `KCBSD-CLI.md` section 8, then the output of `kcbs_version()`, `kcbs_keys_version()` (when built with
  `KCBS_ENABLE_KEYS`), and the version of the Dream build inside (`none` in a build without it). It exits 0.
  `evs: yes` means that a configured EVS plug-in loads, which is what the check `has_kcbs` asks, the check that
  `docs/upstream-hosts-2026-12-05.md` proposes for OpenWebRX+'s `owrx/feature.py`: whether a user EVS build is present.
  It is not the existing feature test of section 1. [documented: docs/upstream-hosts-2026-12-05.md, the first line and
  the OpenWebRX+ entry] [design: the `demod` field]
- SIGTERM and SIGINT end the run within 1 s: `kcbs-receiver` stops reading, flushes the context, removes its status
  socket and exits 0. A second SIGINT or SIGTERM exits at once with status 130 or 143, as in `kcbsd`. A write to a
  closed standard output (SIGPIPE) also ends the run, with exit status 0. [design]

## 8. Network and files

- `kcbs-receiver` opens no network socket except a KCBX output to a loopback address when `--kcbx-out` asks for one:
  a `tcp:` or `udp:` output only to `127.0.0.1` or `::1`; a `unix:PATH` output and a file are allowed. Any other address
  is a usage error. [design, following the loopback rule of docs/upstream-hosts-2026-12-05.md]
- It writes no file except its outputs and its status socket. [design]

## 9. Exit codes

As in `KCBSD-CLI.md` section 9: 0 normal end, 2 usage error or a build without the demodulator
(section 2), 3 input error, 4 output error, 5 library error, 130 a second SIGINT, 143 a second SIGTERM. [design]
