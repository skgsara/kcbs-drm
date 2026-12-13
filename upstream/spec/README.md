<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# KCBS-2 decoder specification: entry page

Status: layer-L1 specification reviewed and confirmed by the owner on 2026-12-13 (rounds 29 and 30); layer-L2
additions accepted by the independent verifier (L2 rounds 1 and 2), awaiting owner review. Written by agent A, the
spec side of the two-person clean room, in the sessions of 2026-12-11 and 2026-12-13. No file or layer revision is
final until an independent verifier accepts it and the owner has reviewed it.

This folder specifies `libkcbs-core` (layer L1), `libkcbs-keys` (layer L2, behind `KCBS_ENABLE_KEYS`), a C library pair
that turns the KCBS-2 data stream of a DRM (Digital Radio Mondiale) receiver into data units, decrypted keys, scrolling
text records, and EVS (Enhanced Voice Services) frames, and the programs and formats around them. KCBS-2 is the DRM
shortwave service of North Korea's Korean Central Broadcasting Station (KCBS). The test vectors are in
[`../vectors/`](../vectors/). An implementer needs these two folders and nothing else.

KCBS-2 is a data service of a shortwave DRM broadcast. Each 400 ms DRM frame carries one 728-byte record; three records
form a group of 1.2 s, which holds 60 EVS frames, and 11 of the 33 bytes of each frame are masked (`L1-FORMAT.md`
section 9). Layer L1 needs no key and no codec: it recovers the records, units and groups and hands out the 60 words of
each group with a state per word. Layer L2 (`L2-FORMAT.md`, `KCBS-KEYS-ABI.md`) specifies key recovery from the 16-byte
text tails, role-0 EVS syntax audit, key acceptance, unmasking and scrolling text records. Audio synthesis (layer L3)
belongs to a later spec.

## 1. Files

| File | Specifies | Licence | Status | Verifier's verdict |
|---|---|---|---|---|
| [`L1-FORMAT.md`](L1-FORMAT.md) | the cyclic redundancy check (CRC), packets, records, units, the dump container, detection, salvage, pooling, quarantine, groups, the report, the 60 words, G.192 and MIME (Multipurpose Internet Mail Extensions) output, L1 counters | GPL-2.0-or-later | confirmed | accepted (rounds 29 and 30) |
| [`KCBS-ABI.md`](KCBS-ABI.md) | the C interface of `libkcbs-core`, or application binary interface (ABI): platform model, live input, finality, late data, events, counters | GPL-2.0-or-later | confirmed | accepted (rounds 29 and 30) |
| [`kcbs.h`](kcbs.h) | the declarations of `KCBS-ABI.md` | GPL-2.0-or-later | confirmed | accepted (rounds 29 and 30) |
| [`L2-FORMAT.md`](L2-FORMAT.md) | text tails, idle message, `KMTK` model container, Viterbi key solver, rule LA/RF acceptance, unmasking, scrolling text grammar, L2 counters | GPL-2.0-or-later | awaiting owner review | accepted (L2 rounds 1 and 2) |
| [`KCBS-KEYS-ABI.md`](KCBS-KEYS-ABI.md) | the C interface of `libkcbs-keys` behind `KCBS_ENABLE_KEYS`: model lifecycle, two-step audit flow, text polling, stateless helpers | GPL-2.0-or-later | awaiting owner review | accepted (L2 rounds 1 and 2) |
| [`kcbs_keys.h`](kcbs_keys.h) | the declarations of `KCBS-KEYS-ABI.md` | GPL-2.0-or-later | awaiting owner review | accepted (L2 rounds 1 and 2) |
| [`KCBX.md`](KCBX.md) | KCBX, a wire format for records, units, signalling, groups (L2 flags) and L2 `TEXT` records | MIT | L1 confirmed; L2 awaiting owner review | L1 accepted (rounds 29 and 30); L2 accepted (L2 rounds 1 and 2) |
| [`kcbx.h`](kcbx.h) | KCBX offsets and constants | MIT | L1 confirmed; L2 awaiting owner review | L1 accepted (rounds 29 and 30); L2 accepted (L2 rounds 1 and 2) |
| [`STATUS-JSON.md`](STATUS-JSON.md) | the status output of `kcbsd` and `kcbs-receiver` in JSON (`kcbs-status-1` for L1; `kcbs-status-2` for L2) | GPL-2.0-or-later | L1 confirmed; L2 awaiting owner review | L1 accepted (rounds 29 and 30); L2 accepted (L2 rounds 1 and 2) |
| [`KCBSD-CLI.md`](KCBSD-CLI.md) | the command line of `kcbsd` (L1 and L2 behind `KCBS_ENABLE_KEYS`) | GPL-2.0-or-later | L1 confirmed; L2 awaiting owner review | L1 accepted (rounds 29 and 30); L2 accepted (L2 rounds 1 and 2) |
| [`KCBS-RECEIVER.md`](KCBS-RECEIVER.md) | `kcbs-receiver`, which runs in Dream's place under OpenWebRX+ | GPL-2.0-or-later | L1 confirmed; L2 awaiting owner review | L1 accepted (rounds 29 and 30); L2 accepted (L2 rounds 1 and 2) |
| [`EVS-PLUGIN.md`](EVS-PLUGIN.md) | the EVS plug-in ABI, version 1, including the optional `kcbs_evs_audit` entry | MIT | L1 confirmed; L2 awaiting owner review | L1 accepted (rounds 29 and 30); L2 accepted (L2 rounds 1 and 2) |
| [`kcbs_evs.h`](kcbs_evs.h) | the declarations of `EVS-PLUGIN.md` | MIT | L1 confirmed; L2 awaiting owner review | L1 accepted (rounds 29 and 30); L2 accepted (L2 rounds 1 and 2) |
| [`HARNESS.md`](HARNESS.md) | the output of an implementation's test harness, the vector files and digests, and the implementer's provenance file | GPL-2.0-or-later | confirmed | accepted (rounds 29 and 30) |
| [`PROVENANCE.md`](PROVENANCE.md) | what agent A read and ran to write this spec | GPL-2.0-or-later | L1 confirmed; L2 awaiting owner review | L1 accepted (rounds 29 and 30); L2 accepted (L2 rounds 1 and 2) |
| `README.md` | this page | GPL-2.0-or-later | L1 confirmed; L2 awaiting owner review | L1 accepted (rounds 29 and 30); L2 accepted (L2 rounds 1 and 2) |

The licences are named by their SPDX (Software Package Data Exchange) identifiers: GPL-2.0-or-later is the GNU General
Public License, version 2 or later, and MIT the MIT licence. Their texts are in the repository's `LICENSES` folder,
which an implementer does not need. `KCBX.md`, `kcbx.h`, `EVS-PLUGIN.md` and `kcbs_evs.h` are MIT so that hosts under
any licence can implement them; the two MIT headers include only `<stdint.h>` and `<stddef.h>`. Where a GPL file and
an MIT file describe the same layout, the GPL file refers to the MIT one.

Reading order: this page, `L1-FORMAT.md`, `KCBS-ABI.md` with `kcbs.h`, `L2-FORMAT.md`, `KCBS-KEYS-ABI.md` with
`kcbs_keys.h`, `HARNESS.md`, then the rest as needed.

## 2. Evidence labels

Every rule carries one or more labels that say where it comes from:

- [documented: where]: stated in a document of this repository or in a public standard, named in the label.
  `PROVENANCE.md` lists each source with its version or hash.
- [documented beyond permission: where]: taken from a public source, or a part of one, that the owner's permission
  for outside reading did not cover (`PROVENANCE.md`, section "Outside sources"). Section 5.1, item 14, asks the owner
  to confirm that reading or to have these facts found again from permitted sources. Until then the rule stands as
  written.
- [observed behaviour: run]: known from runs of the project's oracle, a batch tool, as a black box (runs B1 to B8: B2 on
  a bundled dump, the others on inputs built for the purpose), from B9, a run of agent A's own model on set `pool`
  compared with the oracle's results, from agent A's reading of the bundled dumps (`R1`, `R1-idle`), or from black-box
  runs `T1` to `T6` on `scripts/parse_text_records.py` (default base mode, without `--extended`). Runs are defined in
  `PROVENANCE.md`, section "Black-box runs"; a vector id names the vector that pins the rule.
- [design]: a choice made in this spec. No design rule of layer L2 is confirmed by the owner yet. Sections 5.1 and 5.4
  list the choices that have real alternatives; section 5.3 lists the other L1 design rules by topic, so that the owner
  can review each.

An implementer never needs a source named in a label: the rule itself is stated in full where it stands.

## 3. Ideas from the PWxDev review

The review note `docs/review-pwxdev-kcbs2-drm-player-2026-12-11.md` of this repository lists, in its section 2, ideas
from another KCBS-2 player and, in its section 4, points to keep in mind. Only the ideas were weighed; no code or text
of that project was read for this spec. What was taken and what was left:

| Idea or point | Taken or left | Where |
|---|---|---|
| An input interface with a source id, a receive time, sequence and gap reporting, and end of stream versus disconnect | taken, as metadata per record | `KCBS-ABI.md` section 3; `KCBX.md` sections 2 and 3.6 |
| A dynamic loader with local symbol binding, typed function pointers and clean degradation when the library is missing | taken, with `RTLD_NOW` instead of `RTLD_LAZY`, and a path the user gives instead of candidate names per operating system | `EVS-PLUGIN.md` section 1; `kcbs_evs.h` |
| A `--list-backends` report of what the loader found | left: the `--version` line carries the same facts for a host | none |
| A `--version` line `keys: yes/no; evs: yes/no` for host feature probes | taken, with a third field `demod`, and with `evs` meaning that a configured plug-in loads | `KCBSD-CLI.md` section 8; `KCBS-RECEIVER.md` section 7 |
| EVS build hygiene: `-ffp-contract=off`, local binding, hidden symbols, an export list | taken | `EVS-PLUGIN.md` section 7 |
| Renaming EVS global tables to avoid clashes | left: the plug-in links the decoder in and exports only its own functions | `EVS-PLUGIN.md` section 7 |
| Headless replay with blocking backpressure and one summary line; a pass criterion of golden-vector equality | taken | `KCBSD-CLI.md` sections 5, 7 and 8 |
| Stopping a replay after a set time | left: a replay runs to the end of its inputs, and a signal ends it early | `KCBSD-CLI.md` section 8 |
| A CI (continuous integration) smoke test after each build | left for the implementation's build work | none |
| Two queue policies: replay blocks, live input drops the oldest and counts drops | taken; the policy follows the mode (replay or real time), not the input type, and drops are counted per source | `KCBSD-CLI.md` section 5; `STATUS-JSON.md` section 4.4 |
| Network I/Q (in-phase and quadrature) clients for UberSDR, KiwiSDR and `rtl_tcp` | left for later input adapters; the desk study `docs/upstream-onair-2026-12-11.md` recommends an UberSDR adapter | none in v1 |
| A channel filter before Dream for wideband I/Q | left: `kcbs-receiver` takes OpenWebRX+'s channel at 48 kS/s | none |
| A telemetry set, with the lesson that one "decoded" bit mixes exact, estimated and concealed frames | taken: separate word states (`L1-FORMAT.md` 9.1), plus L2 keyed counts, margins, decision statuses and stage latency | `STATUS-JSON.md` section 4 |
| Run-time switches per stage, with status saying which are active | taken for stages (`salvage`, `pool`, `keys`, `text`) and L2 switches (`--no-prev-unit`, `--no-text-charset-gate`) | `STATUS-JSON.md` section 4.1; `KCBSD-CLI.md` section 10 |
| Latency p50, p95 and max per stage and end to end | taken for L1 (`group_final`, `end_to_end`) and L2 (`keys`, `evs_audit`) | `STATUS-JSON.md` section 4.3 |
| A deadline per stage with fallback to concealment | L1 has horizon and stall deadline; bounded Viterbi solver in L2 avoids unbounded searches | `KCBS-ABI.md` section 4.3; `L2-FORMAT.md` section 4.2 |
| Build provenance from `git describe` | taken | `STATUS-JSON.md` section 4 (`build`) |
| CI on three systems, DLL (dynamic-link library) closure packaging, a SHA-256 (Secure Hash Algorithm, 256 bits) digest per artifact | left for the implementation's build work | none |
| A unit entry point that carries timing | taken, with a packet-OK mask and a source id | `KCBS-ABI.md` section 9 |
| No EVS in distributed binaries | kept: no EVS source or binary in anything distributed or proposed upstream | `EVS-PLUGIN.md` |
| No FDK-AAC (the Fraunhofer decoder of AAC, Advanced Audio Coding) | kept: the Dream inside `kcbs-receiver` is built without FDK-AAC and EVS | `KCBS-RECEIVER.md` section 5 |
| Licence lineage and the clean room | kept: this spec is written under the clean-room rules; `PROVENANCE.md` lists everything read | `PROVENANCE.md` |
| Third-party notices in release packages | left for packaging; not part of the spec | none |
| Models shipped separately with their data licences | kept: `KMTK` binary containers load from outside the binary (`KCBS-KEYS-ABI.md` section 2) | `L2-FORMAT.md` section 4.1 |
| The other project's results on this project's registered blocks are not independent | not applicable to the spec | none |
| Verify TLS (Transport Layer Security) and reconnect with backoff in network clients | reconnect taken with a fixed 2 s retry, not a growing backoff, where `kcbsd` connects; TLS left for later adapters | `KCBSD-CLI.md` section 4.2 |

## 4. For the implementer (agent B) and the layer-L2 porter

### 4.1 For `libkcbs-core` and `kcbsd` (agent B)

- Reading. You read `upstream/spec/` and `upstream/vectors/` at the commit your prompt names, and nothing else: no
  other file of this repository, no git history, no web page or code about KCBS-2 or a DRM receiver, and no one's
  advice. Your questions go to section 3, "Questions", of your provenance file (`HARNESS.md` section 5); the spec side
  answers by revising the spec. Evidence labels and `PROVENANCE.md` name files outside these two folders; you do not
  open them.
- Running. You run your own code and tests, any compiler and tool of your system, and the generators of
  `upstream/vectors/` in their synthetic modes only (`../vectors/README.md` section 2.1). You never run a differential
  mode, the oracle, or any other program of this repository outside your own output folder and `upstream/vectors/`.
- Target. C99 (ISO/IEC 9899:1999) with no dependency beyond the C standard library. It must build without warnings with
  GCC (the GNU Compiler Collection) and Clang at `-std=c99 -Wall -Wextra -pedantic`; the public headers also compile as
  C++11 with `-std=c++11 -Wall -Wextra -pedantic`. All public headers of this folder pass both checks, alone and
  together (`PROVENANCE.md`, section "Checks").
- Platform model. `KCBS-ABI.md` section 1: no threads, atomics, signals, dynamic loading, files, sockets or clocks
  in the library; bounded work per call; no global state.
- SPDX line. The first line of every file you write is `SPDX-License-Identifier: GPL-2.0-or-later` in the file's
  comment syntax.
- Output folder. `upstream/libkcbs-core/` for the library, its tests and its harness; `upstream/kcbsd/` for
  `kcbsd` and `kcbs-receiver` when a later prompt asks for them.
- Test harness. Its output format and the vector files are in `HARNESS.md`. For `libkcbs-core`, every vector in
  `../vectors/l1/`, `../vectors/l1/sets/`, `../vectors/detect/` and `../vectors/words/` must pass, except a run of a set
  that the test reports as a changed input (`HARNESS.md` section 4.2), and recorded vectors pass or skip. For `kcbsd`,
  when it is written, the vectors of `../vectors/g192/`, `../vectors/mime/` and `../vectors/kcbx/` must pass as well.
- Provenance file. `upstream/libkcbs-core/PROVENANCE.md`, with the sections of `HARNESS.md` section 5.
- Recorders. Heavy builds and test runs pause while a recorder runs: a program of this project that records a
  broadcast; your prompt says how to tell whether one runs. For you, heavy means your full test suite, a build of Dream
  or EVS, and a run of the generated sets of `../vectors/l1/sets/` (the work plan's definition, item 25 below, applied
  to your work). When you cannot tell whether a recorder runs, ask the owner first. Never open
  `/home/user/quarantine` or the sealed folders your prompt names.

### 4.2 For `libkcbs-keys` (step 5 porter)

- Reading. Under the GPL-2.0-or-later sidecar grant of `scripts/group_text_keys.py.license`, the porter reads
  `scripts/group_text_keys.py`, `upstream/spec/`, `upstream/vectors/` and `upstream/libkcbs-core/include/kcbs.h`. The
  porter does NOT read `scripts/group_key_audit.py` beyond `write_g192`, any of the nine clean-room scripts (including
  `scripts/parse_text_records.py`), any code in `core/`, PWxDev's data headers, or anything under `contrib/kcbsdrm/`.
  `KMTK` model loading, scrolling text parsing, rule LA/RF acceptance, and unmasking are implemented strictly from
  `L2-FORMAT.md` and `KCBS-KEYS-ABI.md`.
- Output folder and build switch. `upstream/libkcbs-keys/`, built only when `KCBS_ENABLE_KEYS` is enabled. Include
  `kcbs_keys.h` (matching [`kcbs_keys.h`](kcbs_keys.h) byte for byte) and follow the C99/C++11 and platform rules of
  `KCBS-KEYS-ABI.md` section 1.
- Vectors and parity. Every synthetic vector in `../vectors/text/` and `../vectors/l2/` must pass (`gen_l2_vectors.py
  check` and `inputs`), plus development-group parity against `scripts/group_text_keys.py` via `blackbox.sh` (using no
  sealed data). Record reading, commands, vectors and accidental exposures in `upstream/libkcbs-keys/PROVENANCE.md` and
  `upstream/libkcbs-keys/PARITY-PROVENANCE.md`.

## 5. Open questions for the owner

This section holds the decisions the owner reviewed on 2026-12-13 for layer L1 (sections 5.1 to 5.3) and the open
design choices of the layer-L2 batch (section 5.4). On 2026-12-13 the owner confirmed the L1 specification and every
default in sections 5.1 to 5.3 as written, including item 14 (`[documented beyond permission]`), stereo output and
`demod: yes|no` in item 18, the current rules in item 23, GPL-2.0-or-later vector tools in item 26, synthetic generator
access in item 29, the item 31 waiver, `IN7-4`, `IN8-1` and per-offer `max_held_groups`; item 17 remains deferred to
layers L2 and L3 and the pending D1b (i) amendments
([`owner-decisions-2026-12-13.md`](../../docs/owner-decisions-2026-12-13.md)).
Later on 2026-12-13, the owner approved clarifications to [`KCBS-ABI.md`](KCBS-ABI.md) answering agent B's questions
Q1 to Q6 (Q1-A, Q2-A, Q3-A, Q4-A, Q5-A, and Q6-A); `kcbs.h`, `L1-FORMAT.md`, and `../vectors/` stayed unchanged from
commit `4339b80`.

### 5.1 Design choices with alternatives

1. Merge rule. Packet-level pooling (`L1-FORMAT.md` section 6.1) is normative in ABI v1, because it is what the
   oracle does. Unit-level merge (section 8) is an option with no report fields, counters or vectors. Options: keep
   this; make unit merge normative; specify both with a switch.
2. Service id and packet id in detection. The match rule (`L1-FORMAT.md` section 4.2) does not require the observed
   service id, and it requires packet id 0 because L1 takes only the headers of packet id 0. Open: whether the service
   id should be required, and whether L1 should take other packet ids.
3. Defaults of W, E, T and N (`KCBS-ABI.md` section 2): horizon 4 groups, epoch 512, tombstones 512, resync
   after 4 backward records. A consult on 2026-12-11 suggested 16 groups for the epoch threshold; this spec takes 512
   because every bundled dump steps back 66 to 243 counters, which 16 would treat as restarts, and then
   repeats 54 to 81 earlier groups, in which every packet that is good in both copies is equal
   (`KCBS-ABI.md` section 4.4). E must be at least 2W, so that L, E / 2 rounded down, is
   at least W (`KCBS-ABI.md` sections 2 and 4.4); `kcbsd` keeps E at 512, so its `--horizon-groups` is at most 256
   (`KCBSD-CLI.md` section 6).
4. The stall deadline of `kcbsd`. Default 4000 ms, applied on the host's monotonic clock in real-time mode, and not at
   all in replay (`KCBSD-CLI.md` section 6). The consult suggested running a deadline from the receive times in the
   metadata instead; this spec keeps replay free of any deadline so that it equals the batch result.
5. Names. `KCBS_FINAL_HORIZON` and `KCBS_FINAL_AT_FLUSH` (`KCBS-ABI.md` section 4.1).
6. MIME storage details. The line feed in the file header, the F bit 0 in stored frames, and SPEECH_LOST with no
   payload bytes (`L1-FORMAT.md` section 10.3) are this spec's reading of 3GPP TS 26.445, a technical specification of
   the 3rd Generation Partnership Project; none is stated outright there. Checking them against a decoder is open.
7. Gap fill limit. Up to 64 missing groups (about 77 s) are filled with bad frames; a larger jump inserts nothing
   (`L1-FORMAT.md` section 10.1). Each group is compared with the group written just before it. A group with the same
   counter as that one is written like any other group and inserts nothing; the alternative is to skip it. A group
   handed out a second time is that case when it follows its first copy directly. It can when
   T (`tombstone_groups`) is 0, and when T is 1 or more only when the limit of held groups made the first copy final,
   and T or more groups that became final after it were handed out before it (`KCBS-ABI.md` sections 4, 5.2 and 7.2).
   The group after the second copy is compared with it, so it can fill groups already written; the alternative is to
   compare each group with the counter furthest ahead written so far. After a `KCBS_EV_EPOCH` event `kcbsd` inserts
   nothing before the next group, since the new count does not continue the old one (`KCBSD-CLI.md` section 4.1).
8. `status.msc` for KCBS-2 (`STATUS-JSON.md` section 3), by the first rule that holds: -1 when no group is final yet,
   or, in real-time mode, when no record came in the last 2.4 s; 0 when the last final group has a unit; 1 otherwise.
   Dream uses the key for an audio service.
9. Status cadence. 500 ms of host time in real-time mode, one object per final group in replay mode
   (`STATUS-JSON.md` section 2). The work plan named cadence in stream time as one option, and the hosts record sketched
   one object per second.
10. Late conflicts are reported as events and counted, and the unit already handed out is never changed
    (`KCBS-ABI.md` section 5).
11. Unit-merge vectors and live call-script vectors are not written yet (`../vectors/README.md` section 4). A live
    vector would be one ordered script of calls (push, finalize, poll, end) with the events it must give.
12. `kcbs-receiver` internals. How the records are taken from Dream is left to the implementation
    (`KCBS-RECEIVER.md` section 5). An implementer who reads no host code cannot build it; who builds it is open.
13. EVS plug-in threading. Version 1 allows one open handle per process (`EVS-PLUGIN.md` section 4).
14. Outside reading beyond the permission. The owner allowed the ETSI (European Telecommunications Standards Institute)
    DRM specification, ITU-T G.192 (a recommendation of the standardization sector of the International
    Telecommunication Union), the 3GPP TS 26.445 text and one Dream status-socket source, read for its JSON key names.
    The outside-facts workflow read more: the whole of that source and its header, part of Dream's `src/main.cpp`, the
    option and help lines of `src/util/Settings.cpp`, `src/Version.cpp`, the first 80 lines of the Dream README and the
    first 12 lines of `debian/changelog`; six OpenWebRX+ files, its change log, its licence header and its package
    index; and ETSI TS 101 756 (the registered tables of DAB, Digital Audio Broadcasting). The OnAir desk study read
    ETSI TS 101 968 (DRM data applications directory). `PROVENANCE.md`, section "Outside sources", lists each file and
    part. The facts this spec takes from that reading carry the label [documented beyond permission] (section 2): in
    `STATUS-JSON.md`, the types and presence of the Dream keys, the line framing, the socket roles, the 500 ms cadence
    and OpenWebRX+'s renaming and panel reads; in `KCBS-RECEIVER.md`, Dream's help text, OpenWebRX+'s output format (two
    channels, where the hosts record's sketch has one), its feature test and its socket handling; in `L1-FORMAT.md`
    section 4.1, the two ETSI TS tables, which only confirm what this repository's records say. Options: confirm the
    reading; or have the facts found again from permitted sources (for example `docs/upstream-hosts-2026-12-05.md`,
    which holds the Dream command line and the stream formats) and mark the rest open.
15. Unconfirmed counters wait in the normal pool and count toward `max_held_groups` (`KCBS-ABI.md`
    sections 4.3 and 4.6). The consult suggested a separate small side pool for them. Options: keep this; add a side
    pool.
16. Other departures from the consult's advice (`PROVENANCE.md`, "Design advice weighed"): `kcbs_end_source()` leaves
    the window's unassigned records uncounted, where the consult counted them as lost (`KCBS-ABI.md` section 4.7);
    `kcbsd` has no unit-level merge, where the consult kept it in the daemon (item 1); a source counts for `n_sources`
    and `units_contributed` when it offered any pooled packet at the coordinate, copies included, where the consult
    offered the lowest source id or no comparison (`KCBS-ABI.md` section 7.1); no counter of unconfirmed counters, where
    the consult counted an "unconfirmed outlier"; the batch vectors are not checked under permutation of their sources,
    which the consult advised, because the batch result depends on source order for the container error and the index of
    a truncated tail (`L1-FORMAT.md` section 3).
17. Role-1 fill and treatment inside music. This spec does not choose the default for role-1 fill or for treatment
    inside music: L1 defines no fill policy (`L1-FORMAT.md` section 10.1), and the L2 and L3 specs will take it up. It
    is an open owner decision, tied to D2 and to the pending D1b (i) amendments. The two sentences of RR1, the audit
    rule on role-1 fill of the M1 Registered Report:

    > The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

    > The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

18. How `kcbs-receiver` takes Dream's place (`KCBS-RECEIVER.md` section 2). The spec gives it Dream's command line,
    streams and status, picks its behaviour from the name it is called by, and allows two installs: a new OpenWebRX+
    mode that starts `kcbs-receiver` (the integration that `docs/upstream-hosts-2026-12-05.md` proposes), or, for a
    test, a link named `dream`. Which install to propose is open. The `--version` line has a third field,
    `demod: yes|no`, beyond the two of the plan and of `docs/upstream-hosts-2026-12-05.md`, so that a host can tell a
    build without the demodulator; a host parser written for two fields must allow it. Options: keep the field; drop it
    and have a build without the demodulator fail `--version` too.
19. The EVS audit entry. A plug-in may export the optional entry `kcbs_evs_audit` once a later spec defines it,
    without a new ABI version; a version-1 host does not look it up (`EVS-PLUGIN.md` section 6). The alternative is a
    new ABI version for it.
20. Replay finality. `kcbsd` replay is at-flush by default, so that several dumps give the batch result; real time
    is horizon mode (`KCBSD-CLI.md` section 6).
21. KCBX reader leniency. A byte stream that ends inside a record ends without an error, and a bad datagram is
    dropped and counted instead of stopping the reader (`KCBX.md` section 2).
22. Records the library refuses. `kcbsd` clears flag bits 3 to 31 and bits 4 to 7 of a `UNIT` record's `ok_mask` before
    a push, and drops and counts a record that the library refuses with `KCBS_E_ARG`, `KCBS_E_UNSUPPORTED` or
    `KCBS_E_LIMIT`, so that one bad sender cannot stop it (`KCBSD-CLI.md` section 3.2). The alternative for `ok_mask` is
    to drop and count such a record; the result then lacks what that record gives.
23. Closed counters and the old band (`KCBS-ABI.md` sections 2, 4, 4.3, 4.4, 4.5, 4.7 and 7.2). The context knows that a
    counter is closed only by four rules: W to 2^31 behind the horizon H; at or before the counter F that the context
    keeps from `kcbs_finalize_through()` (in horizon mode with H set, `kcbs_flush()` calls it with H); a kept tombstone;
    or the old band. The context forgets F once H has moved W or more counters beyond it, when H is first set, or at an
    epoch. A group made final by the limit of held groups while at H or less than W behind it, or by the limit or a
    flush while ahead of H, a group that became final while H was unset, a group whose tombstone an epoch keeps, and a
    group that H has left more than 2^31 behind, are known only by their tombstones until H is W or more ahead of them,
    while neither the old band nor F closes them. A packet for such a group that comes after T more groups have become
    final (about 10 min at T = 512) starts a new group, which is handed out a second time; the library cannot count
    that, and a host sees two `KCBS_EV_GROUP` events with one counter. In at-flush mode a push after `kcbs_flush()`
    returns `KCBS_E_STATE`. An epoch, or a move of H ahead by more than L counters, sets an old band of 2L counters
    around H_old, the H before the push that starts the epoch or makes the move, where L is E / 2 rounded down, and the
    band loses its first counter for each counter that H moves. An epoch drops every tombstone except those of the
    counters less than W behind the new H that were ahead of H_old, which exist only after a step back by
    nearly 2^31 counters; and E is at least 2W, so L is at least W. Without these two rules a rare group of the
    broadcast would be handed out a second time with a `KCBS_EV_EPOCH` event between its two `KCBS_EV_GROUP` events,
    which a host cannot tell from a counter that the new count uses again. With them, and while the lag conditions of
    `KCBS-ABI.md` section 4.4 hold, that needs either such a step back and a small T, such as 0, or a record that comes
    again after the epoch and reads a false counter (the two exceptions to the host rule of `KCBS-ABI.md` section 4).
    Dropping the other tombstones near the new H lets a lagging receiver's copies of the new count's first groups be
    pooled. The groups made final by one call come out oldest first, measured from H as it was before the call made any
    of them final (or from the H that the call sets, when H was unset). While the three lag conditions of `KCBS-ABI.md`
    section 4.4 hold, a lagging receiver cannot move H back to the count before the last restart. The conditions are:

    - the largest lag of any push, rounded up to whole groups, is below L (256 groups, about 5 min, at the defaults);
    - restarts after the context's first push, and false counters that a push confirms, come more than the largest lag
      apart, and the context's first push comes more than the largest lag after the last restart at or before it;
    - H was set before each such restart and false counter. At each such restart whose push starts an epoch, the last
      group of the old count is at H before the time of the restart (H after every push whose time is before it), or
      ahead of it by at most E - W + 1 counters less the largest lag. At the push of each such restart, that group is
      at H_old or ahead of it by fewer than L counters, and, when the push sets no band, it is not ahead of the H that
      the push sets. At the push of a false counter, the group that the broadcast sends then is at H_old or ahead of it
      by fewer than L - 1 counters less the largest lag.

    Neither the library nor a host checks them as it runs. Restarts show afterwards in a recording's counters, though a
    source that delivers its recording again looks the same; the largest lag follows from the receivers' buffering; and
    false counters cannot be seen, so their part can only be judged as a likelihood. A rule-C window over records that a
    host dropped without a gap in `seq` is outside them (`KCBS-ABI.md` sections 3.3 and 4.4). A source that delivers the
    start of its recording again, as each bundled dump does, adds that delay to the largest lag: up to 249 groups in the
    dumps.

    A lagging receiver can still start the epoch of a restart, or the epoch back to the true count after a false
    counter. The new count meets the band of its restart's epoch only after a run of at least L groups, each of which
    every receiver loses or whose records confirm no counter. The run must start before H has moved 2L counters
    (about 10 min) since the epoch. The new count then loses at most 2L groups (about 10 min). A band set by a move of H
    can also hold a new count. When every receiver loses reception of at least L groups of the old count in a row, the
    first copy after them can move H ahead by more than L counters and set a band around the H that it left. The band is
    kept until H is 2L counters past that copy's counter. The new count can land in it when that copy comes before the
    restart and H has not moved 2L counters past it by then, or when that copy comes after the restart from a lagging
    receiver. A band set by another move of H ahead by more than L counters, such as the push of a restart forward or of
    a confirmed false counter, can hold a new count in the same way. A push of the new count in that band starts no
    epoch, though a lagging receiver's copy behind the band can start one. The new count loses its groups until it
    passes H, or until a push of it starts an epoch. Let d be the distance from the H that the move left to the furthest
    counter of the old count that H reaches; the lag conditions do not limit it. The loss is counted from the first
    counter of the new count whose records would confirm it outside a band, and it is at most about d + E groups. When a
    later move sets another band in place of the one that holds that first counter, d still counts from the earlier
    move. The loss is smaller when a push of the new count confirms a counter whenever the new count is outside the band
    and more than E behind H: the first such push starts an epoch. The loss is then up to about d + L groups, and up to
    the largest lag more when that copy comes after the restart. Over all d, that is at most about E + 2L groups plus
    the largest lag, so at most about E + 3L groups (1,280 at the defaults, about 26 min). For example, with d = 768 at
    the defaults and that copy after the restart, the bound is about 1,034 groups (about 21 min) with a largest lag
    of 10 groups. With a largest lag of 255 groups it is about 1,279 groups (about 26 min). Runs by the independent
    verifiers of this specification reached 1,035 and 1,280 groups there, 1 more than these bounds. In these bounds,
    "about" allows a group or two more. When the new count's groups outside the band and more than E behind H are each
    lost by every receiver or have records that confirm no counter, no epoch starts. The loss can then reach
    about d + E groups, with no limit from the lag conditions. Groups before that first counter can be lost as well. The
    bound of about d + E groups follows from the rules. The smaller bounds of a band set by a move of H, from
    about d + L groups up to about E + 3L groups, come from those verifiers' simulations of `KCBS-ABI.md` section 4, not
    from a proof (`PROVENANCE.md`, section "Design advice weighed"). A confirmed false counter can cost
    about E + L groups (768 at the defaults; `KCBS-ABI.md` section 4.4 gives the bounds for one receiver), and when
    packet 3 of the phase-0 record of the true count's group with that counter is changed in every copy, that group is
    handed out with another group's units and no `KCBS_EV_CONFLICT` or `KCBS_EV_LATE` event.

    Options:

    - keep this;
    - (a) a band of G groups on each side (G at least W), from a new configuration field in `reserved[0]` of
      `kcbs_config` (0 means E / 2), for example G = 64 (about 77 s). It lowers the loss in the band of a
      restart's epoch to at most 2G groups and the lags it holds back to fewer than G groups. It leaves the band set by
      a move of H at L counters on each side. If G also set the size of that band and how far a move must take H to set
      one, the loss in such a band would fall to about E + 2G groups plus the largest lag by the same reasoning and
      under the same condition on pushes. No simulation has tested that;
    - (b) track per source whether it has confirmed a counter of the new count since the epoch, and treat the old count
      of a source that has not as late, instead of a band of counters: any lag is covered, for one bit per source slot
      and a rule for a source that never confirms one;
    - (c) in at-flush mode, take pushes after `kcbs_flush()` and keep the tombstone of every final group until
      `kcbs_close()`, so that data for a group already final is always late; that memory grows with the input, as the
      pool's does;
    - (d) a `kcbs_stats` counter of tombstones dropped while no other rule of `KCBS-ABI.md` section 4 closes their
      counter (a header change), so that the library reports the risk that a group is handed out a second time, though
      not each such group.
24. KCBX senders and limits (`KCBSD-CLI.md` sections 3.2, 4.2 and 6). Senders are trusted for finality, since any sender
    can build an intact record that confirms any counter. `kcbsd` listens on loopback unless the command line names
    another address, ends a KCBX source after 10 s without an `MSC` or `UNIT` record (`--idle-ms`), takes
    `--max-sources` (default 16), keeps at most 1,024 source names per input, lists at most 64 ended sources in the
    status, names its own KCBX output with `--kcbx-name` (default `kcbsd`), and sends `HELLO` again every 10 s on a
    `udp:` output in real-time mode. Options: keep this; authenticate senders, which KCBX version 1 cannot do; other
    limits.

### 5.2 Points the work plan marks as the session's reading or leaves open for the owner

25. Heavy runs. The definition of heavy for the recorder rule: the full test suite, a build of Dream or EVS, and
    an exhaustive or fuzz differential run.
26. Licence of the vector tools. The generator, the converter and the black-box run script are GPL-2.0-or-later;
    whether the part that makes MIT vectors should itself be MIT is open.
27. PWxDev reading list. The files never read are those the review note left unread; whether to widen this to
    nothing from that project's tree is open.
28. Agent A's black-box runs. Agent A runs only the oracle (and, for the later L2 batch, the text-record parser),
    which is narrower than the brief. No item of this spec needed another clean-room script.
29. The generator in agent B's checkout. Agent B may read and run the generators in their synthetic modes; the
    work plan treats this as outside the rule that agent B runs no in-tree tool.
30. Traceback checks by verifiers. A verifier prints each traceback frame header (file, line number and function
    name) and their count, which is more than the earlier fixer printed (line numbers and counts), and declares each
    printed line.
31. Programmatic transcript audit in the continuation session. The Antigravity remote runtime does not write
    `.system_generated/logs/transcript.jsonl` to disk, so the writing verifier could not audit agent A's transcript by
    program in rounds 29 and 30 (`PROVENANCE.md`, section "Verification of the spec batch"). The owner waived the
    transcript audit for this continuation session on 2026-12-13 (option A).

### 5.3 The other design rules, by topic

Every rule labelled [design] is open for review. The rules below have no alternative named in this spec; the owner
may still change any of them.

| Topic | Rule in brief | Where |
|---|---|---|
| Header bytes | L1 compares a packet's header byte with the expected one and uses it for nothing else | `L1-FORMAT.md` 2.2 |
| Container errors | the names `bad_record_length`, `truncated_header`, `truncated_record` | `L1-FORMAT.md` 3 |
| Detection from bytes | a source is KCBS-2 by its bytes once it gives a unit with a right CRC; before that it is "unconfirmed" | `L1-FORMAT.md` 4.3 |
| Report | field names, the numeric order of units and rows, and the vector converter's `records_read` and words digest | `L1-FORMAT.md` 7 |
| Word states | values 0 to 4, value 4 reserved; unknown bytes handed out as 0; states of a packet row's words from its known mask | `L1-FORMAT.md` 9.1 |
| Good frames | only exact words are good, so with L1 alone every G.192 and MIME frame is bad | `L1-FORMAT.md` 10.1 |
| L1 counters | `records_odd_length`, `packets_good`, `packets_bad` and the `words_*` counters added to the report's; the groups that the `words_*` counters run over: every counter at which the pool holds a body, quarantined or not, so that a coordinate with no unit and no row gives 20 lost words | `L1-FORMAT.md` 11 |
| Platform model | plain C99, no threads, clocks, files, sockets or global state; memory fixed at open when a limit is set, with `kcbs_poll()` drained between mutating calls; bounded work per call; event pointers valid until the next call | `KCBS-ABI.md` 1 |
| Configuration | defaults and ranges; at-flush needs `max_held_groups` 0; `struct_size` rules; `kcbs_close(NULL)` | `KCBS-ABI.md` 2 |
| Source slots | `max_sources` slots; the slot of the source that ended longest ago is reused; a source reopens with its counters | `KCBS-ABI.md` 3.1 |
| Windows and sequence numbers | `seq` = record index for dumps; a gap clears the window; duplicates and backward records are dropped and not counted in `records_read`; the cases are tried in order; resync after N backward records, a duplicate not ending the run; a first record is accepted whatever its `seq` | `KCBS-ABI.md` 3.2 |
| Source flags | bit 2 suppresses rule B for any window that holds a flagged record; `reserved0` and `reserved1` must be 0; `robustness` passes through | `KCBS-ABI.md` 3.1 and 3.3 |
| Counter comparison | unsigned, with "ahead" meaning a difference from 1 to 2^31 - 1 | `KCBS-ABI.md` 3.4 |
| Finality modes | horizon and at-flush | `KCBS-ABI.md` 4.1 |
| Confirmation | four conditions; only confirmed counters move H or start an epoch | `KCBS-ABI.md` 4.2 |
| Horizon | counters W or more behind H close; W = 4 matches the registered playout deadline of 4 s; a move of H by nearly 2^31 also makes final the held groups it leaves more than 2^31 behind | `KCBS-ABI.md` 4.3 |
| New epoch | every held group final; F and every tombstone dropped, except the tombstones of the counters less than W behind the new H that were ahead of H_old; one `KCBS_EV_EPOCH` event; H set to the new counter; E at least 2W; a move of H ahead by more than L keeps the tombstones, forgets F only by the rule of `KCBS-ABI.md` section 4.5 and emits no event; both set the old band of item 23 of 5.1 | `KCBS-ABI.md` 2, 4.3, 4.4 and 4.5 |
| Host-driven finality | `kcbs_finalize_through()` closes counters at or behind c in the order of `KCBS-ABI.md` section 7.2; the context forgets its counter F once H has moved W or more counters beyond it, when H is first set, or at an epoch | `KCBS-ABI.md` 4.5 |
| Limit of held groups | at each offer that would hold one group too many, the held group first in the order of `KCBS-ABI.md` section 7.2 becomes final, with B from H as it stands then (0 while H is unset): the one furthest behind H, else the one at H, else the one nearest ahead of H; the group being added is not a candidate | `KCBS-ABI.md` 4.6 |
| End of a source, flush | the window's unassigned records stay unassigned; ending an unknown or ended id does nothing, and id 0 is an error; flush makes every held group final and, in horizon mode with H set, closes the counters at or behind H; in at-flush mode a push after the flush returns `KCBS_E_STATE` | `KCBS-ABI.md` 4.7 |
| Order of work in a push | sequence checks, epoch check, window rules and offers (records oldest first, packets 0 to 3 within a record), confirmation | `KCBS-ABI.md` 4.8 |
| Late data | tombstones with 64-bit FNV-1a (Fowler-Noll-Vo, variant 1a) digests of the bodies, kept for the last T groups by order of finality, which within one call can differ from the order of their events; four late classes; a packet that two windows offer is classified, counted and reported at each offer; a late rule-B window does not mark `baseline_groups` | `KCBS-ABI.md` 5 |
| Parity | the three invariants, and which counters invariant 1 compares | `KCBS-ABI.md` 6 |
| Events | six types, their contents, the rule bits, `n_sources` bitset and `departed_sources` tracking, and their order | `KCBS-ABI.md` 7 |
| Counters | the live and per-source counters; assembly-derived finality counters and `units_contributed` update in `kcbs_poll()` | `KCBS-ABI.md` 8 |
| Units instead of records | `kcbs_push_unit()` equals a push of the record built from the unit | `KCBS-ABI.md` 9 |
| Helpers and return values | `kcbs_is_kcbs2()`, `kcbs_crc16()`, `kcbs_source_id()`, `kcbs_version()`, `kcbs_strerror()`; the error codes and validation precedence | `KCBS-ABI.md` 10 and 11 |
| Versioning | what a later ABI may add; a frame clock is not in v1 | `KCBS-ABI.md` 12 |
| KCBX | byte order, header, kinds and payloads, reader steps (a datagram under 32 bytes is dropped), source id hash, CRC-32, the mapping to `kcbs.h`, versions | `KCBX.md` |
| Status JSON | the `kcbs` object, the rules for `kcbsd`'s Dream keys, the cadence in each mode, latency, sources (the open ones and the 64 that ended last), the counters of each KCBX input | `STATUS-JSON.md` |
| `kcbsd` | options, modes, the source name `file:` plus the base name of a dump, two dumps with one source id as a usage error, the rule against overwriting files, a queue of 64 records per input in real-time mode that drops the oldest, refused records dropped and counted, KCBX output with a 2 s retry, a `HELLO` at every connection and a `GROUP` `seq` that counts dropped records, verify mode, the `--version` line with its `demod` field, the summary line, signals, exit codes | `KCBSD-CLI.md` |
| `kcbs-receiver` | the contract picked by the program's name, a build without the demodulator exiting with status 2, accepted options, silent stereo output with a fixed delay of at most 1 s, a Dream build without FDK-AAC and EVS, the record metadata (source name `kcbs-receiver`, `seq` counting DRM frames, `freq_hz` 0, `flags` 0), the end of the source at loss of synchronisation, no default status socket, `--help` on standard error, the `--version` line, signals and SIGPIPE, exit codes, KCBX output only to loopback, a Unix-domain socket or a file, no file written except its outputs | `KCBS-RECEIVER.md` |
| EVS plug-in | loading (local binding, the ABI check, at most one plug-in per process), frames in MIME bit order, the four required functions plus optional `kcbs_evs_audit`, return values, build rules | `EVS-PLUGIN.md` |
| Harness | the result form, the digests, the equality rule, the vector file formats, the implementer's provenance file | `HARNESS.md` |

### 5.4 Open questions for the owner (layer-L2 batch)

The design choices below have real alternatives for layer L2 and wait for the owner's review:

1. Portable binary model format (`L2-FORMAT.md` section 4.1). `libkcbs-keys` loads the `KMTK` version-1 little-endian
   sparse CSR (compressed sparse row) binary container (1,830,384 bytes for `models/kcbs-text-keys-v1.npz` vs 144 MB
   dense PMI) so C99 needs no zlib/ZIP reader or large allocation. Alternatives: read `.npz` directly via an external
   unzip/zlib dependency, or store an uncompressed dense 144 MB array.
2. Deterministic C99 charset gate (`L2-FORMAT.md` section 7.4). A small sorted BMP table (27 allowed ranges and 17
   alphanumeric ranges verified as strict subsets of Python 3.12's `str.isprintable()` and `str.isalnum()`, avoiding
   `U+3000`, `U+00A0` and `U+321F`) keeps parsing deterministic across platforms and locales, disabling supplementary
   planes unless `--no-text-charset-gate` is given. Alternatives: bundle full Unicode character tables (~100 KB), or
   leave charset gating off by default.
3. Callback-free two-step API (`KCBS-KEYS-ABI.md` sections 1 and 4). `kcbs_keys_begin_group()` solves the key and sets
   `needs_audit`, the host runs `kcbs_evs_audit()` if loaded, and `kcbs_keys_finish_group()` evaluates acceptance,
   unmasks, and pushes text blocks. `libkcbs-keys` never loads dynamic libraries or invokes callbacks. Alternative: pass
   an audit function pointer into `kcbs_keys_config`.
4. `kcbs_evs_audit()` isolation (`EVS-PLUGIN.md` sections 4, 6 and 7). A plug-in exporting `kcbs_evs_audit()` keeps
   `kcbs_evs_abi() == 1` and isolates its fresh temporary decoder instance from any open playback handle and from
   earlier audit calls, while the host serialises all calls into the plug-in. Alternatives: bump
   `KCBS_EVS_ABI_VERSION` to 2, or run the audit plug-in in a separate helper process whenever a 3GPP build has
   non-isolated process-global state.
5. KCBX kind `8` for `TEXT` (`KCBX.md` section 3 and 3.8). Assigning kind `8` keeps kind `7` reserved so version-1
   reader vector `R08-unknown-kind` stays valid and unknown to both L1 and L2 readers. Alternative: use kind `7` and
   move `R08` to another kind.
6. Additive `kcbs-status-2` schema (`STATUS-JSON.md` section 4). Builds without `KCBS_ENABLE_KEYS` keep
   `"kcbs-status-1"` unchanged with no `accepted` field; L2 builds emit `"kcbs-status-2"` adding `evs_audit`,
   `model_sha256`, `text`, L2 stages/latency, and bounded recent `candidates` (`null` for non-finite idle margins).
   Alternative: keep `"kcbs-status-1"` with optional keys.
7. Causal `R_complete` `prev_unit` context by default (`L2-FORMAT.md` section 4.3). Pass-1 of consecutive complete
   group `c - 1` supplies `prev_unit` to pass-2 of `c` in finality order without any wall-clock `150 ms` check inside
   clock-free `libkcbs-keys`; switchable off with `--no-prev-unit`. Alternative: single-pass solving by default.
8. Opt-in partial role-1 unmasking and unchanged role-1 fill policy (`L2-FORMAT.md` sections 1, 5.2 and 6.2).
   `KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL` is off by default and never enabled by `kcbsd` (`role1_partial: false`),
   gating `ks[11..15]` on rule RF (`M8-usable`) while leaving role-1 states `KCBS_WORD_MASKED_UNKNOWN`. Role-1 fill is
   not called supported, and both RR1 sentences appear verbatim in `L2-FORMAT.md` section 1 until the owner amends
   M1 protocol section 1 (D2).
9. Explicit exclusion of KoryoFront `--extended` grammar rules (`L2-FORMAT.md` sections 1, 7.3 and 7.4). Base grammar
   only is specified (`U+3000`, trailing fill after final records, and `0x45 0xFC` metadata remain excluded under D6).
10. Extending `--version` and `--evs-lib` probing (`KCBSD-CLI.md` sections 8 and 10). Adding `--evs-lib PATH` alongside
    `--version` keeps the 3-field first line intact and adds `kcbs_keys_version()` on a third line when `keys: yes`.
    Alternative: report L2 build details only in `STATUS-JSON.md`.
