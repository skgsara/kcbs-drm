<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# KCBS-2 decoder specification: entry page

Status: WIP (unreviewed). Written by agent A, the spec side of the two-person clean room, in the session of
2026-12-11. No file here is final until an independent verifier accepts it and the owner has reviewed the spec.

This folder specifies `libkcbs-core`, a C library that turns the KCBS-2 data stream of a DRM (Digital Radio Mondiale)
receiver into data units and EVS (Enhanced Voice Services) frames, and the programs and formats around it. The test
vectors are in [`../vectors/`](../vectors/). An implementer needs these two folders and nothing else.

KCBS-2 is a data service of a shortwave DRM broadcast. Each 400 ms DRM frame carries one 728-byte record; three
records form a group of 1.2 s, which holds 60 EVS frames whose bytes are masked. This spec covers layer L1, which needs
no key and no codec: it recovers the records, units and groups and hands out the 60 words of each group with a state
per word. Keys (layer L2) and audio (layer L3) are later specs.

## 1. Files

| File | Specifies | Licence | Status | Verifier's verdict |
|---|---|---|---|---|
| [`L1-FORMAT.md`](L1-FORMAT.md) | CRC, packets, records, units, the dump container, detection, salvage, pooling, quarantine, groups, the report, the 60 words, G.192 and MIME output, L1 counters | GPL-2.0-or-later | WIP | pending |
| [`KCBS-ABI.md`](KCBS-ABI.md) | the C interface: platform model, live input, finality, late data, events, counters | GPL-2.0-or-later | WIP | pending |
| [`kcbs.h`](kcbs.h) | the declarations of `KCBS-ABI.md` | GPL-2.0-or-later | WIP | pending |
| [`KCBX.md`](KCBX.md) | KCBX, a wire format for records, units, signalling and groups | MIT | WIP | pending |
| [`kcbx.h`](kcbx.h) | KCBX offsets and constants | MIT | WIP | pending |
| [`STATUS-JSON.md`](STATUS-JSON.md) | the status JSON of `kcbsd` and `kcbs-receiver` | GPL-2.0-or-later | WIP | pending |
| [`KCBSD-CLI.md`](KCBSD-CLI.md) | the command line of `kcbsd` | GPL-2.0-or-later | WIP | pending |
| [`KCBS-RECEIVER.md`](KCBS-RECEIVER.md) | `kcbs-receiver`, which runs in Dream's place under OpenWebRX+ | GPL-2.0-or-later | WIP | pending |
| [`EVS-PLUGIN.md`](EVS-PLUGIN.md) | the EVS plug-in ABI, version 1 | MIT | WIP | pending |
| [`kcbs_evs.h`](kcbs_evs.h) | the declarations of `EVS-PLUGIN.md` | MIT | WIP | pending |
| [`HARNESS.md`](HARNESS.md) | the output of an implementation's test harness, the vector digests and the implementer's provenance file | GPL-2.0-or-later | WIP | pending |
| [`PROVENANCE.md`](PROVENANCE.md) | what agent A read and ran to write this spec | GPL-2.0-or-later | WIP | pending |
| `README.md` | this page | GPL-2.0-or-later | WIP | pending |

The licence texts are in [`../../LICENSES/`](../../LICENSES/). `KCBX.md`, `kcbx.h`, `EVS-PLUGIN.md` and `kcbs_evs.h` are
MIT so that hosts under any licence can implement them; the two MIT headers include only `<stdint.h>` and
`<stddef.h>`. Where a GPL file and an MIT file describe the same layout, the GPL file refers to the MIT one.

Reading order: this page, `L1-FORMAT.md`, `KCBS-ABI.md` with `kcbs.h`, `HARNESS.md`, then the rest as needed.

## 2. Evidence labels

Every rule carries one or more labels that say where it comes from:

- [documented: where]: stated in a document of this repository or in a public standard, named in the label.
  `PROVENANCE.md` lists each source with its version or hash.
- [observed behaviour: run]: known from runs of the project's oracle, a batch tool, as a black box on inputs built
  for the purpose (runs B1 to B7), or from agent A's own reading of the bundled dumps (R1). Both are defined in
  `PROVENANCE.md`, section "Black-box runs"; a vector id names the vector that pins the rule.
- [design]: a choice made in this spec. Each design choice that the owner has not confirmed is listed in section 5.

An implementer never needs a source named in a label: the rule itself is stated in full where it stands.

## 3. Ideas from the PWxDev review

The review note `docs/review-pwxdev-kcbs2-drm-player-2026-12-11.md` of this repository lists, in its section 2, ideas
from another KCBS-2 player and, in its section 4, points to keep in mind. Only the ideas were weighed; no code or text
of that project was read for this spec. What was taken and what was left:

| Idea or point | Taken or left | Where |
|---|---|---|
| An input interface with a source id, a receive time, sequence and gap reporting, and end of stream versus disconnect | taken, as metadata per record | `KCBS-ABI.md` section 3; `KCBX.md` sections 2 and 3.6 |
| A dynamic loader with local symbol binding, typed function pointers and clean degradation when the library is missing | taken | `EVS-PLUGIN.md` section 1; `kcbs_evs.h` |
| A `--version` line `keys: yes/no; evs: yes/no` for host feature probes | taken | `KCBSD-CLI.md` section 8; `KCBS-RECEIVER.md` section 6 |
| EVS build hygiene: `-ffp-contract=off`, local binding, hidden symbols, an export list | taken | `EVS-PLUGIN.md` section 7 |
| Renaming EVS global tables to avoid clashes | left: the plug-in links the decoder in and exports only its four functions | `EVS-PLUGIN.md` section 7 |
| Headless replay with blocking backpressure and one summary line; a pass criterion of golden-vector equality | taken | `KCBSD-CLI.md` sections 5, 7 and 8 |
| Two queue policies: replay blocks, live input drops the oldest and counts drops | taken; the policy follows the mode, and drops are counted per source | `KCBSD-CLI.md` section 5; `STATUS-JSON.md` section 4.4 |
| Network IQ clients for UberSDR, KiwiSDR and `rtl_tcp` | left for later input adapters; the desk study `docs/upstream-onair-2026-12-11.md` recommends an UberSDR adapter | none in v1 |
| A channel filter before Dream for wideband IQ | left: `kcbs-receiver` takes OpenWebRX+'s channel at 48 kS/s | none |
| A telemetry set, with the lesson that one "decoded" bit mixes exact, estimated and concealed frames | taken: separate word states, never shown as one bit | `L1-FORMAT.md` section 9.1; `STATUS-JSON.md` section 4 |
| Run-time switches per stage, with status saying which are active | taken for the status (stages listed with `active` and `default`); the switches belong to later layers | `STATUS-JSON.md` section 4.1 |
| Latency p50, p95 and max per stage and end to end | taken for L1 (group finality and end to end) | `STATUS-JSON.md` section 4.3 |
| Build provenance from `git describe` | taken | `STATUS-JSON.md` section 4 (`build`) |
| CI on three systems, DLL-closure packaging, a SHA-256 per artifact | left for the implementation's build work | none |
| A unit entry point that carries timing | taken, with a packet-OK mask and a source id | `KCBS-ABI.md` section 9 |
| No EVS in distributed binaries | kept: no EVS source or binary in anything distributed or proposed upstream | `EVS-PLUGIN.md` |
| No FDK-AAC | kept: the Dream inside `kcbs-receiver` is built without FDK-AAC and EVS | `KCBS-RECEIVER.md` section 4 |
| Licence lineage and the clean room | kept: this spec is written under the clean-room rules; `PROVENANCE.md` lists everything read | `PROVENANCE.md` |
| Third-party notices in release packages | left for packaging; not part of the spec | none |
| Models shipped separately with their data licences | not applicable to L1 | none |
| The other project's results on this project's registered blocks are not independent | not applicable to the spec | none |
| Verify TLS and reconnect with backoff in network clients | taken where `kcbsd` connects (KCBX output retries every 2 s); TLS belongs to later adapters | `KCBSD-CLI.md` section 4.2 |

## 4. For the implementer (agent B)

- Reading. You read `upstream/spec/` and `upstream/vectors/` at the commit your prompt names, and nothing else: no
  other file of this repository, no git history, no web page or code about KCBS-2 or a DRM receiver, and no one's
  advice. Questions go to a log file (`HARNESS.md` section 5); the spec side answers by revising the spec.
  Evidence labels and `PROVENANCE.md` name files outside these two folders; you do not open them.
- Running. You run your own code and tests, and the generators of `upstream/vectors/` in their synthetic modes
  only (`../vectors/README.md` section 2.1). You never run a differential mode, the oracle, or any program outside your
  own output folder and `upstream/vectors/`.
- Target. C99 (ISO/IEC 9899:1999) with no dependency beyond the C standard library. It must build without warnings
  with GCC and Clang at `-std=c99 -Wall -Wextra -pedantic`; the public headers also compile as C++11.
- Platform model. `KCBS-ABI.md` section 1: no threads, atomics, signals, dynamic loading, files, sockets or clocks
  in the library; bounded work per call; no global state.
- SPDX line. The first line of every file you write is `SPDX-License-Identifier: GPL-2.0-or-later` in the file's
  comment syntax.
- Output folder. `upstream/libkcbs-core/` for the library, its tests and its harness; `upstream/kcbsd/` for
  `kcbsd` and `kcbs-receiver` when a later prompt asks for them.
- Test harness. Its output format and the vector files are in `HARNESS.md`. Every vector in `../vectors/l1/` and
  `../vectors/l1/sets/` must pass; recorded vectors pass or skip.
- Provenance file. `upstream/libkcbs-core/PROVENANCE.md`, with the sections of `HARNESS.md` section 5.
- Recorders. Heavy builds and test runs pause while a recorder runs. For you, heavy means your full test suite,
  a build of Dream or EVS, and a run of the generated sets of `../vectors/l1/sets/` (the work plan's definition, item
  14 below, applied to your work). When you cannot tell
  whether a recorder runs, ask the owner first. Never open `/home/user/quarantine` or the sealed folders your prompt
  names.

## 5. Open questions for the owner

This section holds the design choices of this spec that the owner has not confirmed, and every point of the work plan
(`docs/upstream-prep-plan-draft-2026-12-11.md`) marked as the session's reading. Until the owner decides, the spec
follows the choice given here.

### 5.1 Design choices in the spec

1. Merge rule. Packet-level pooling (`L1-FORMAT.md` section 6.1) is normative in ABI v1, because it is what the
   oracle does. Unit-level merge (section 8) is an option with no vectors. Options: keep this; make unit merge
   normative; specify both with a switch.
2. Service id in detection. The match rule (`L1-FORMAT.md` section 4.2) does not require the observed service id;
   whether it should is open.
3. Defaults of W, E, T and N (`KCBS-ABI.md` section 2): horizon 4 groups, epoch 512, tombstones 512, resync after 4
   backward records. A consult on 2026-12-11 suggested 16 groups for the epoch threshold; this spec takes 512 because
   every bundled dump steps back 66 to 243 counters and then repeats 54 to 81 earlier groups byte for byte, which 16
   would treat as restarts (`KCBS-ABI.md` section 4.4).
4. The deadline D of `kcbsd`. Default 4000 ms, applied as a stall deadline on the host's monotonic clock in
   real-time mode, and not at all in replay (`KCBSD-CLI.md` section 6). The consult suggested running it from the
   receive times in the metadata instead; this spec keeps replay free of any deadline so that it equals the batch
   result.
5. Names. `KCBS_FINAL_HORIZON` and `KCBS_FINAL_AT_FLUSH` (`KCBS-ABI.md` section 4.1).
6. MIME storage details. The line feed in the file header, the F bit 0 in stored frames, and SPEECH_LOST with no
   payload bytes (`L1-FORMAT.md` section 10.3) are this spec's reading of TS 26.445; none is stated outright there.
   Checking them against a decoder is open.
7. Gap fill limit. Up to 64 missing groups (about 77 s) are filled with bad frames; a larger jump inserts nothing
   (`L1-FORMAT.md` section 10.1).
8. `status.msc` for KCBS-2 (`STATUS-JSON.md` section 3): 0 when the last final group gave a unit, 1 when it gave
   packets but no unit, -1 otherwise. Dream uses the key for an audio service.
9. Status cadence. 500 ms of host time live, one object per final group in replay (`STATUS-JSON.md` section 2).
   The work plan named cadence in stream time as one option.
10. Late conflicts are reported as events and counted, and the unit already handed out is never changed
    (`KCBS-ABI.md` section 5).
11. Unit-merge vectors and live call-script vectors are not written yet (`../vectors/README.md` section 4). A live
    vector would be one ordered script of calls (push, finalize, poll, end) with the events it must give.
12. `kcbs-receiver` internals. How the records are taken from Dream is left to the implementation
    (`KCBS-RECEIVER.md` section 4). An implementer who reads no host code cannot build it; who builds it is open.
13. EVS plug-in threading. Version 1 allows one open handle per process (`EVS-PLUGIN.md` section 4).

### 5.2 Points of the work plan marked as the session's reading

14. Heavy runs. The definition of heavy for the recorder rule: the full test suite, a build of Dream or EVS, and
    an exhaustive or fuzz differential run.
15. Licence of the vector tools. The generator, the converter and the black-box run script are GPL-2.0-or-later;
    whether the part that makes MIT vectors should itself be MIT is open.
16. PWxDev reading list. The files never read are those the review note left unread; whether to widen this to
    nothing from that project's tree is open.
17. Agent A's black-box runs. Agent A runs only the oracle (and, for the later L2 batch, the text-record parser),
    which is narrower than the brief. No item of this spec needed another clean-room script.
18. The generator in agent B's checkout. Agent B may read and run the generators in their synthetic modes; the
    work plan treats this as outside the rule that agent B runs no in-tree tool.
19. Traceback checks by verifiers. A verifier prints each traceback frame header (file, line number and function
    name) and their count, which is more than the earlier fixer printed (line numbers and counts), and declares each
    printed line.
