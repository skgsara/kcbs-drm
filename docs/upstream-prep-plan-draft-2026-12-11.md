# Upstream preparation: work plan (2026-12-11)

Status: reviewed by the upstream-preparation session and decided by the owner on 2026-12-11. The draft that this review
started from, written at the end of the session that produced the M1 Registered Report, is in git history at commit
`b393e53`. The session reviewed it with four reviewers, each checked by an adversarial verifier, and put the changes to
the owner, who took all of them ([section "Owner decisions on this plan"](#owner-decisions-on-this-plan-2026-12-11)).
Verifiers then checked the revised text in four rounds: two per round in rounds 1 to 3 (one for fidelity to the owner's
words and the brief, one for writing, links and rules), and one for both in round 4, which accepted it. A summary of the
review's findings and verdicts, and each round's verdict, is in agent A's provenance file,
[`../upstream/spec/PROVENANCE.md`](../upstream/spec/PROVENANCE.md), section "Review of the work plan". Where this plan
goes beyond the owner's words, it says so where the rule stands ("the session's reading"), and `upstream/spec/README.md`
lists each such point among its open questions. The file name keeps the word "draft" because other records cite it by
path.

The plan follows owner decisions D6 to D8 (M1 report section 10;
[`owner-decisions-2026-12-11.md`](owner-decisions-2026-12-11.md)), the brief
[`next-session-upstream-prep-2026-12-11.md`](next-session-upstream-prep-2026-12-11.md), the architecture in
[`upstream-hosts-2026-12-05.md`](upstream-hosts-2026-12-05.md), and the licence desk study
[`upstream-koryofront-licence-2026-12-05.md`](upstream-koryofront-licence-2026-12-05.md). Codec-free and key-free work
comes first (D7).

## Terms

- Project terms are in the [glossary](glossary.md): [DRM](glossary.md#drm) (Digital Radio Mondiale), the
  [layers L0 to L4](glossary.md#layers-l0-to-l4) (L1 is `libkcbs-core`, L2 is `libkcbs-keys`),
  [`kcbsd`](glossary.md#kcbsd), [KCBX](glossary.md#kcbx), the
  [two-person clean room](glossary.md#two-person-clean-room), [role-1 fill](glossary.md#role-1-fill),
  [RR1](glossary.md#rr1) and the [playout deadline D](glossary.md#playout-deadline-d).
- KCBS is the Korean Central Broadcasting Station ([KCBS-2](glossary.md#kcbs-2)). EVS is Enhanced Voice Services,
  the speech and audio codec of 3GPP (the 3rd Generation Partnership Project). The 3GPP technical specification
  TS 26.445 describes it, and with it the MIME (Multipurpose Internet Mail Extensions) file storage format for EVS
  frames.
- ETSI is the European Telecommunications Standards Institute. ITU-T is the standardization sector of the
  International Telecommunication Union; its G.192 defines a bitstream file format.
- ABI is application binary interface. CLI is command-line interface. CRC is cyclic redundancy check. JSON is
  JavaScript Object Notation. RSCI is the DRM receiver status and control interface. SDC is the DRM service
  description channel. SPDX is the Software Package Data Exchange standard for licence lines. FDK-AAC is the
  Fraunhofer codec library for AAC (Advanced Audio Coding). GPL is the GNU General Public License and AGPL the GNU
  Affero General Public License; licences are named by their SPDX identifiers. URL is uniform resource locator. WIP
  is work in progress.
- Agent A (the spec side) and agent B (the implementer side) are the two sides of the clean room (M1 report D6).
  Agent C is the parity checker of the brief's road map (step 3 below). This plan calls them agent A, agent B and
  agent C throughout.
- The oracle is three in-tree tools run as black boxes: `scripts/salvage_msc_packets.py`, and
  `scripts/merge_transports.py` with `scripts/group_store.py`. The nine clean-room scripts are the never-read sources
  listed below; `salvage_msc_packets.py` is one of them. The text-record parser is one of the nine:
  `parse_text_records.py` or `native_text_records.py`, named in the prompt of the L2 batch.

## Owner decisions on this plan (2026-12-11)

The session asked the owner five questions. The first was asked in chat before the review; the other four were asked
after it. The owner confirmed the session's proposal for the first and chose the recommended option for each of the
other four.

| Question | Owner's answer |
|---|---|
| Which project is "onair"? The session proposed OnAir, `https://github.com/adswill/OnAir`. | "Yes, I confirm it's this one" |
| Apply the review's fixes to this plan: the full never-read list, a stop after the spec (agent B in a later session, in a checkout of `upstream/spec/` and `upstream/vectors/` only, running no in-tree tool; agent C passing agent B only a vector id and the expected and actual bytes), D8 in full, the licence split, facts-only use of GPL-3.0-only sources, verifiers and an entry page, the restated rules, and a dated record for the onair and UberSDR study? The question's full text is in the provenance file. | "Apply all (Recommended)" |
| May agent A read public standards and one host source for interface facts that no permitted file holds? | "Standards + Dream keys (Recommended)": the ETSI DRM specification, ITU-T G.192 and the 3GPP TS 26.445 specification text (never the EVS reference code), and one public Dream status-socket source, read for its JSON key names only. Never the KCBS-specific code of any project. |
| Which items, beyond the brief's list, go into this session's spec? | "kcbsd CLI contract (Recommended), Detection and counters (Recommended), Live-pool rules (Recommended), Platform model (Recommended)" |
| What does EVS plug-in ABI v1 do about the role-0 audit that key acceptance needs? | "Reserve audit, L2 later (Recommended)": the ABI reserves an optional audit entry; its behaviour, the text-record grammar and unmasking go into a separate L2 spec batch before `libkcbs-keys`, written from documents and black-box runs; until then status reports key candidates and margins and never says "accepted". |

## Rules for every step

- No maintainer is contacted, and no external issue or pull request is opened, until `libkcbs-core` and `kcbsd` exist
  and are tested in this repository and a short proposal per host is drafted. Then each contact (KiwiSDR forum,
  OpenWebRX Telegram chat, a DecDRM issue, a Dream issue) is approved by the owner one by one (D8). Nothing is pushed
  outside this repository without the owner's approval.
- No EVS source or binary goes into anything the project distributes or proposes upstream (D7; section 3 of the
  owner decisions of 2026-12-11). `upstream/evs-plugin/` stays in this repository and is never proposed upstream. No
  FDK-AAC: the Dream that `kcbs-receiver` runs is built without FDK-AAC and without EVS.
- The key layer goes upstream only as the build switch `KCBS_ENABLE_KEYS`, and only after a maintainer agrees (D7).
- A connection to a receiver (an UberSDR site or any KiwiSDR), including a live RSCI test, needs a block or scout the
  owner has approved.
- Heavy build and test runs pause while a recorder runs (the owner's rule beside owner decision A7; see [Owner decisions
  of 2026-12-06](glossary.md#owner-decisions-of-2026-12-06)). This session's working definition of heavy (the session's
  reading; the entry page lists it among the open questions): the full test suite, a build of Dream or EVS, and an
  exhaustive or fuzz differential run. An agent that cannot tell whether a recorder runs asks the owner first. The
  prompts of agents B and C carry this rule, and so does the section for agent B in `upstream/spec/README.md`.
- A page that describes role-1 fill (the policy, a switch for it or its default) prints both RR1 sentences and never
  calls role-1 fill "supported" (D2). They are line 15 of `role1_report_3205.txt` and of `role1_report_6140.txt` in
  [`../examples/dec05/m1-capture/results/role1/`](../examples/dec05/m1-capture/results/role1/):

  > The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

  > The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

  A music figure carries the frozen music caveat (report section 5.3). A sentence about the listening result carries
  "single listener, aware of the hypotheses". The spec does not choose the default for role-1 fill or for treatment
  inside music; it lists that choice as an open owner decision, tied to D2 and to the pending D1b (i) amendments.
- Pages follow the writing rules of
  [`next-session-readability-2026-12-11.md`](next-session-readability-2026-12-11.md), section "Writing".

## Where the new files go, and their licences

Every new file under `upstream/` carries an SPDX licence line, or a `<file>.license` sidecar (as
`scripts/group_text_keys.py.license`) when its format cannot hold one. `LICENSES/MIT.txt` is added with the first MIT
file. Agent A writes `upstream/README.md`, a short folder note under GPL-2.0-or-later, in step 2.

| Folder | Written by | Licence |
|---|---|---|
| `upstream/spec/` | agent A | GPL-2.0-or-later, except `KCBX.md`, `kcbx.h`, `EVS-PLUGIN.md` and `kcbs_evs.h`, which are MIT |
| `upstream/vectors/` | agent A | vectors: the licence of the spec a vector tests, so MIT for KCBX and EVS plug-in ABI vectors and GPL-2.0-or-later for the rest; the generator, the converter and the black-box run script: GPL-2.0-or-later (the session's reading; whether the part that makes MIT vectors should itself be MIT is an open question; the entry page lists both) |
| `upstream/libkcbs-core/` | agent B | GPL-2.0-or-later; C99, no dependencies |
| `upstream/libkcbs-keys/` | the porter (see "Later components") | GPL-2.0-or-later; behind `KCBS_ENABLE_KEYS`; the character model stays an external file |
| `upstream/kcbsd/` | agent B | GPL-2.0-or-later; command-line receiver first (dumps and KCBX in; G.192/MIME, text, status JSON and KCBX out); RSCI input next. `kcbs-receiver` is the same program under another name and lives here too; the Dream it runs is built without FDK-AAC and EVS |
| `upstream/evs-plugin/` | see "Later components" | MIT; the EVS plug-in wrapper that the user builds with the 3GPP EVS decoder; no 3GPP file in the tree |
| `upstream/adapters/<host>/` | see "Later components" | proposed: the host's licence, by its SPDX identifier (for example AGPL-3.0-only or AGPL-3.0-or-later for OpenWebRX+ glue, as that project states). The owner decides each host's licence before its draft is written; KiwiSDR's DRM glue files carry no licence header. Kept here until the owner approves each contact |

- `kcbs_evs.h` stands alone: it includes only `<stdint.h>` and `<stddef.h>`, and neither `kcbs.h` nor any 3GPP
  header. GPL code may include it; it never includes GPL code.
- KCBX is self-contained: `KCBX.md` and `kcbx.h` define their own record kinds and payloads. Where `kcbs.h` shares a
  layout with KCBX, `kcbs.h` refers to KCBX, not the other way round.
- Vectors come in two classes. Synthetic vectors are made by the generator in `upstream/vectors/` and may be proposed
  upstream. Recorded vectors hold expected outputs only: they name their inputs, the bundled `dumps/*.msc.bin`, by path
  and sha256, skip when the inputs are absent, and are never proposed upstream. Vectors describe KCBS behaviour (units,
  packet rows, counters, conflict lists) in neutral hex or JSON, not the oracle's own artefacts (npz member layouts,
  placeholder members, report strings).
- `core/` stays frozen under GPL-3.0-only; nothing is copied from it.

## Two-person clean room (D6)

### What no agent reads

This list binds every agent of this plan: agents A, B and C, the porter, the authors of the EVS plug-in wrapper and of
the adapters, and every verifier of a batch. It also covers web copies (GitHub pages, raw files, forks) of the same
files.

- The source of the nine clean-room scripts: `salvage_msc_packets.py`, `tail_fill_audit.py`, `kcbs_decode_fast.py`,
  `parse_text_records.py`, `native_text_records.py`, `recover_carousel_keys.py`, `render_supported_nonidle.py`,
  `drm_row_alignment.py` and `drm_diversity.py`, and their tests. Hashing and black-box runs are allowed where a role
  says so.
- `contrib/kcbsdrm`, any part of it. The sealed folders under it are never opened, listed, hashed or searched, and no
  path under them is printed.
- Anything from KoryoFront, and martynw's code.
- PWxDev's decoder sources and embedded data headers: their `core/*.cpp`, `core/kcbs_text_keys_data.h`,
  `core/dprk_acelp_tables.h`, `third_party/evs` and `third_party/dream/src`, the files that the review note
  [`review-pwxdev-kcbs2-drm-player-2026-12-11.md`](review-pwxdev-kcbs2-drm-player-2026-12-11.md) left unread. This
  project knows them only through that note. Whether to widen this to nothing from PWxDev's tree is an open question,
  listed in the entry page for the owner.
- Any code in this repository's `core/`: its C sources, its header, its Makefile, its Python files and its tests.
  Only `core/SPEC.md` and `core/PROVENANCE.md` are read.
- The KCBS-specific code of any other project: code that parses KCBS framing, solves keys, parses text records or wraps
  EVS (for example DecDRM's `kcbs.rs`, or a KCBS module of OnAir or UberSDR), because its lineage is unknown.

How every agent searches and reads:

- No agent greps recursively over `scripts/` or the repository. Tracked files are searched only with `git grep`, limited
  by pathspec to the files the agent may read in full. For agent A, agent C and the verifiers of batches these are the
  Markdown documents (`*.md`) and three permitted scripts: `scripts/group_text_keys.py`, `scripts/merge_transports.py`
  and `scripts/group_store.py`. A data file (`*.json`, `*.txt`, `*.csv`) is read only at a path that a step names and is
  never searched as a class, because some embed script source (for example
  `examples/dec05/m1-capture/results/spec-evidence/listen/sources.json`). `scripts/group_key_audit.py` is never
  searched: its `write_g192` function is shown by its line range, and no other line of it is shown. The excludes cover
  the nine scripts and their tests, the code in `core/`, `contrib/kcbsdrm` and `examples/dec05/live-map/prototypes/`.
- Every file is read with the lines that match `kcbsdrm/(reference|keys)/` filtered out before any output. The brief
  counts 205 tracked files that quote such paths, among them `README.md`, `contrib/README.md`, documents under
  `examples/` and eight documents under `docs/`. They are reported by name and count only (brief, "Other standing
  rules").
- No module of the nine clean-room scripts is imported interactively, and `help()`, `inspect`, `dis`, `pdb`,
  `trace`, a profiler or a coverage tool is never used on one.
- Every provenance file (agents A, B and C, the porter, the authors of the EVS plug-in wrapper and of the adapters, and
  each verifier of a batch) has an "Accidental exposures" section,
  as [`../core/PROVENANCE.md`](../core/PROVENANCE.md#accidental-exposures-declared) does, and records, for each script
  it ran through the black-box run script, its sha256, the command and the exit status.

### Agent A (spec side)

- Reads this repository's documents, `core/SPEC.md` and `core/PROVENANCE.md`, `scripts/group_text_keys.py`,
  `scripts/merge_transports.py`, `scripts/group_store.py` and the `write_g192` function of
  `scripts/group_key_audit.py`, and nothing else in this repository: no other script, test, example code or
  prototype (for example `examples/dec05/live-map/prototypes/`).
- Takes no rule from a document that paraphrases one of the nine clean-room scripts (for example section S3 of
  [`../examples/dec05/live-map/README.md`](../examples/dec05/live-map/README.md)), nor from the comment at lines 29-30
  of `scripts/merge_transports.py`. The layout of `data_units.npz` comes from a black-box run.
- Uses GPL-3.0-only sources (`core/SPEC.md`, the documents, `merge_transports.py`, `group_store.py` and the
  `write_g192` function) for facts only, in its own words. Restating a constant, an offset or a field layout is not
  copying; copying a sentence, a table or code is. `core/SPEC.md`'s own design choices (the KCT1 file format, the
  `kcbs_salvage` command line and its overwrite rule, the stricter input checks, the streaming design) are not
  inherited; agent A decides each afresh. Each observed behaviour that agent A adopts is confirmed again by its own
  black-box run.
- May read, for interface facts only (owner decision above): the public ETSI DRM specification, ITU-T G.192, the 3GPP
  TS 26.445 specification text (never the EVS reference code), and one public Dream status-socket source for its JSON
  key names. Each source is recorded with its URL and version or commit.
- For the desk study only, it may read a host's public documentation, licence files and integration points, never
  KCBS-specific code. Nothing from that reading enters the spec unless it is one of the sources above.
- Runs the oracle through the black-box run script below. For the later L2 batch only, it also runs the text-record
  parser through the same script. It does not run `recover_carousel_keys.py`, the tests of the nine clean-room scripts
  or the full test suite (`scripts/test_recover_carousel_keys.py` points at `/home/user/quarantine`). This is narrower
  than the brief, which lets the spec side run every clean-room script as a black box. The limit is the session's
  reading, from the review, and not yet decided by the owner; the entry page (`upstream/spec/README.md`, step 2) lists
  it among the open questions, and a spec item that would need another clean-room script is marked there until the owner
  decides.
- Writes the spec, the vectors and their generator, and its provenance file, `upstream/spec/PROVENANCE.md`, which
  lists every file read, every outside source and every black-box run with its command and the sha256 of its
  inputs.
- For `kcbs.h`, the status JSON and `kcbsd`, weighs the ideas in section 2 and the points in section 4 of
  [`review-pwxdev-kcbs2-drm-player-2026-12-11.md`](review-pwxdev-kcbs2-drm-player-2026-12-11.md) (ideas only; copy no
  code), and records in the entry page which were taken or left.

### The black-box run script

Earlier clean-room work leaked source lines through Python tracebacks ([`../core/PROVENANCE.md`, "Accidental exposures
(declared)"](../core/PROVENANCE.md#accidental-exposures-declared)). Every black-box run by any agent (agents A and C,
the porter and the verifiers of batches) goes through one script, `upstream/vectors/blackbox.sh`. This covers runs of
the oracle, of the nine clean-room scripts (among them the text-record parser in the L2 batch), of
`scripts/group_key_audit.py`, and of any script that imports one of them (for example `scripts/group_text_keys.py` in
the parity of step 5). A `--help` run gives command-line facts only, and its text is never copied. The script sets
`PYTHONWARNINGS=ignore`, sends standard output and standard error to files, and shows only the exit status and, when the
last line of standard error is an exception line, that line. No traceback or warning text is printed. No agent reads a
transcript that shows one, except the search for traceback frames by a verifier of a batch, which prints only the frame
header lines (file, line number and function name) and their count, never the source lines under them; the printed
header lines are declared as exposures. Runs use the bundled dumps or inputs the agent built, and a new output path each
time.

### Agent B (implementer side)

- A fresh agent (D6) that reads only `upstream/spec/` and `upstream/vectors/` at the commit its prompt names. It reads
  no other file of this repository and no web copy of one (`core/SPEC.md` and the documents included), no git
  history, and no KCBS or host code, and it consults no one. Its questions go to a log file, and agent A answers them
  by revising the spec.
- Starts in a later session, from a prompt that names a commit and only `upstream/spec/` and `upstream/vectors/`.
- Works in a checkout that holds only those two folders and its own output folder (a sparse checkout or a scratch
  repository). Its prompt carries the rules on the sealed folders, on `/home/user/quarantine` and on recorders.
- Runs no in-tree tool (owner decision): nothing from `scripts/`, `core/` or `examples/`, and no oracle. It runs its
  own code and tests, and the generator in `upstream/vectors/` in its synthetic modes, which call no in-tree tool
  (`upstream/vectors/README.md`, written in step 2, lists the modes). Reading the generator, which is in agent B's
  checkout, as outside this rule is the session's reading; the entry page lists it for the owner.
- Finds everything it needs in `upstream/spec/`: the target, compiler and platform model, the SPDX line, the output
  format of its test harness, the format of its provenance file and where to write.
- Writes the C code, its tests and a provenance file that lists everything it read.

### Agent C (parity checker)

- A fresh agent that keeps agent A's reading limits. It runs the oracle only through the black-box run script. It
  also runs the generator and the converter in `upstream/vectors/` and agent B's test harness.
- Compares the output of agent B's test harness with the oracle's output, converted by the converter in
  `upstream/vectors/`. It runs the generator's differential cases (exhaustive and fuzz) through the oracle.
- Passes agent B only a vector id (for a generated case, the name or seed that rebuilds it), the expected bytes and
  the actual bytes, never oracle code or a traceback. It never edits code or spec, and it writes its own provenance
  file.

### Fixing a mismatch

Agent C sends each mismatch (a vector id, the expected bytes and the actual bytes) to agent B and to agent A. Agent A
decides whether it points at the spec or at the code. For the spec, agent A revises the spec or the vectors; the
change is verified and the owner is told. For the code, agent B fixes it, or a fresh agent under agent B's limits that
reads `upstream/spec/`, `upstream/vectors/` and `upstream/libkcbs-core/`.

### Later components

- `libkcbs-keys`: a direct port of `scripts/group_text_keys.py` under its GPL-2.0-or-later grant. The porter reads that
  file and `upstream/spec/` and `upstream/vectors/`, and not `scripts/group_key_audit.py` beyond `write_g192`, not the
  text-record parser, not PWxDev's data headers. Text-record parsing and unmasking are written from the L2 spec.
- `kcbsd`: agent B, from the spec.
- `upstream/evs-plugin/`: the EVS plug-in wrapper, written fresh against `kcbs_evs.h`, with the 3GPP prototypes
  declared again in the wrapper (the rtpengine pattern). `scripts/evs_candidate_decoder.c` is adapted only after an
  owner MIT grant for that file and a check of its lineage. The author's reading goes into its provenance file.
- `upstream/adapters/<host>/`: may read the host's code, except its KCBS-specific code (see "What no agent reads"), and
  the spec. Before any Dream hook is shown outside this repository, the tracked files that carry 3GPP material are
  marked, and the hook is written fresh without the defects listed in
  [`upstream-hosts-2026-12-05.md`](upstream-hosts-2026-12-05.md) ("Order of work", item 0 (c)).

### Verifiers of batches

Each batch of this plan (the desk study, each spec batch, the vectors) is checked by an independent agent that did not
write it and that keeps agent A's reading limits. It checks the batch against its sources, the clean-room limits (the
provenance file), the links and the writing rules. It may run the oracle through the black-box run script. For vectors
it reproduces each expected output from its stated source and checks that a second run gives the same bytes. It searches
the writer's transcript for traceback frames of the nine clean-room scripts and prints only each frame's header line
(file, line number and function name) and their count, never the source line under it. That is more than the fixer of
`core/` printed (frame line numbers and counts; `core/PROVENANCE.md`, "The fixer"), so it is the session's reading, and
the entry page lists it for the owner. The verifier declares every printed header line in its "Accidental exposures"
section. If a frame shows that logic of one of them (not its command-line handling) was exposed, the batch stops and the
owner decides. A batch is labelled "WIP (unreviewed)" until a verifier accepts it.

## Order

### This session (agent A)

1. The onair desk study and the UberSDR check, from public sources, contacting nobody. The project is OnAir,
   `https://github.com/adswill/OnAir` (owner's answer above). Fields as in the brief: best integration, DRM path today,
   licence fit, acceptance risk, reach near Korea. The record is `docs/upstream-onair-2026-12-11.md`, with a row in the
   [docs index](README.md) and updated glossary entries.
2. The spec and vectors under `upstream/spec/` and `upstream/vectors/`, and the folder note `upstream/README.md`:
   - `kcbs.h`, ABI v1, with a platform model: `libkcbs-core` is plain C99 and single-threaded, with no threads, atomics
     or dynamic loading; worker threads, ring buffers and loading the user-built EVS plug-in (the EVS plug-in wrapper
     linked with the 3GPP decoder) live in `kcbsd`.
   - Live semantics in the ABI: windows over consecutive records of one source, a sequence gap breaking a window, the
     record index as sequence for dumps; duplicate, out-of-order and late records; finality across sources; late
     conflicts; eviction, with counter wrap; end-of-source and flush calls; what the merge window counts; status
     cadence. Every choice agent A makes here (for example late conflicts counted and never retracted, cadence in
     stream time, a deadline like the registered D = 4 s) is listed for the owner in the entry page's open questions.
   - KCBX, the MIT wire format, with a source-id rule and metadata that survive a round trip to and from `kcbs.h`.
   - The status JSON: a superset of the Dream 2.2 status-socket keys; the KCBS counters; per-source counters (drops,
     gaps); the word states exact, masked-unknown, partial and lost, with estimated reserved; the active stages and
     their defaults; latency p50, p95 and max; build provenance. Keys are reported as candidates with margins, never as
     accepted, until the L2 batch.
   - The `kcbs-receiver` process contract.
   - The `kcbsd` command-line contract: inputs and outputs, `--replay` and `--verify` with golden-vector equality, a
     `--version` line `keys: yes|no; evs: yes|no`, exit codes, and per-source metadata (source id, receive time,
     sequence and gaps, end of stream versus disconnect).
   - The EVS plug-in ABI v1 (MIT), with an optional audit entry reserved.
   - The L1 format: CRC, packets, units, structural detection with the SDC fields, phase and counter, salvage, merge,
     quarantine, the 60-word extraction, G.192 and MIME, the status counters. Which merge rule is normative for ABI v1
     is an open question with options.
   - Vectors: synthetic ones that cover conflicting copies, quarantine, pooling of complementary packets and reassembly
     failure; recorded ones on `dumps/*.msc.bin`; a test-harness output format and a converter from the oracle's
     output; a table giving, for each spec item, the oracle script that checks it or "vectors only". The generator has
     synthetic modes, which call no in-tree tool, and differential modes, which run the oracle;
     `upstream/vectors/README.md` lists the modes.
   - - The provenance file, `upstream/spec/PROVENANCE.md`, and an entry page, `upstream/spec/README.md`: each file with
     what it specifies, its licence, its status and its verifier's verdict; an evidence label on every rule
     ([documented], [observed behaviour] or [design]); a section of open questions for the owner, holding the design
     choices named above and every point this plan marks as the session's reading; and a section for agent B: target and
     compiler, platform model, the SPDX line of its files, the test-harness output format, the format of its provenance
     file, its output folder and the recorder rule.

   Then the session stops. The owner reviews the spec and vectors at a named commit.

### Later sessions, each started by the owner

3. `libkcbs-core` by agent B, then parity by agent C on `dumps/*.msc.bin` and the vectors.
4. The L2 spec batch (agent A): the text-record grammar, unmasking, TEXT events (the decoded text records), and key
   acceptance with the audit entry's behaviour, from the documents and black-box runs.
5. `libkcbs-keys`: the port, and parity against `scripts/group_text_keys.py` on development groups (no sealed data).
6. `kcbsd` on L1 and L2: status JSON, KCBX, G.192/MIME out; RSCI input next. Build and test `kcbs-receiver` and the
   EVS plug-in wrapper.
7. Thin adapter drafts per host, in this repository only.
8. A short proposal per host, kept in this repository. Then the owner approves each contact, one by one (D8).
