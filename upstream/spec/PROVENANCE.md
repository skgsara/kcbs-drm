<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Provenance of the upstream spec and vectors (agent A)

Status: WIP (work in progress, unreviewed). This is the provenance file of agent A, the spec side of the two-person
clean room, as the [work plan](../../docs/upstream-prep-plan-draft-2026-12-11.md) defines it. It grows with each batch
of the session of 2026-12-11. A section is final when the verifier of its batch accepts it. The section "Review of the
work plan" was accepted with the plan in round 4. The other sections, written in step 2, await
the verifier of the spec batch.

Terms and abbreviations are as in the plan's section
[Terms](../../docs/upstream-prep-plan-draft-2026-12-11.md#terms). Owner decisions D1 to D8 are in section 10 of the M1
Registered Report ([glossary](../../docs/glossary.md#owner-decisions-d1-to-d8)).

## Review of the work plan

The plan `docs/upstream-prep-plan-draft-2026-12-11.md` was a draft at commit `b393e53`, not reviewed and not decided.
Step 0 of the session brief asked agent A to review it and to bring every change to the owner before acting.

### Review

One workflow (`wf_2df2de9a-550`, 8 agents) read the draft with four reviewers, one per lens, and checked each reviewer's
findings with an adversarial verifier of its own. The lenses were: the owner's decisions and the brief; the clean room
and licences; technical scope; process and verification. The reviewers rated 58 findings: 13 must, 40 should and 5
notes. The verifiers confirmed 34 in full and 24 in part, and refuted none. They kept 5 of the 13 must findings as must
(findings F2 and F3 of the decisions lens, F2 of clean room, F1 and F3 of process), lowered the other 8 to should, and
lowered one should (finding F13 of technical scope, asking the owner which project onair is) to a note: 5 must, 47
should and 6 notes after checking. The table gives the reviewers' ratings.

| Lens | Must | Should | Note | Confirmed | Partly confirmed |
|---|---:|---:|---:|---:|---:|
| Decisions and brief | 3 | 10 | 1 | 9 | 5 |
| Clean room and licences | 4 | 9 | 1 | 7 | 7 |
| Technical scope | 3 | 10 | 1 | 8 | 6 |
| Process and verification | 3 | 11 | 2 | 10 | 6 |

The reviewers' must findings, in short (the five the verifiers kept as must are findings F2 and F3 of decisions, F2 of
clean room, F1 and F3 of process):

- Decisions: the contact rule did not carry owner decision D8 in full (both `libkcbs-core` and `kcbsd` tested, and a
  short proposal per host, before any contact); the never-read list was narrower than the brief (PWxDev's data headers,
  all code in this repository's `core/`); the plan did not stop after the spec for the owner's review.
- Clean room and licences: the EVS (Enhanced Voice Services) plug-in header would have been GPL-2.0-or-later (GNU
  General Public License), so the MIT EVS plug-in wrapper would include a GPL header; the never-read list left this
  repository's `core/` headers, Makefile and Python files open; Python tracebacks of black-box runs had printed
  clean-room source lines in the last clean room, so every run needs one black-box run script; some facts the spec needs
  (the EVS MIME (Multipurpose Internet Mail Extensions) storage format, the Dream status keys, the fields of the service
  description channel (SDC) of DRM, Digital Radio Mondiale) are in no file the spec side may read.
- Technical scope: no contract for layer L2, the key layer (text records, unmasking, key acceptance); key acceptance
  needs a role-0 check by an instrumented EVS decoder, which the sketched plug-in interface lacks; no live-pool rules
  (finality, eviction, late data).
- Process: no owner review and no session boundary after the spec; no protection against traceback leaks; a never-read
  list narrower than the brief's.

### Owner's answers

The session put the findings to the owner as one question with eight groups of fixes, and three further questions: on
outside sources, on the spec's scope and on the EVS audit. The owner chose the recommended option each time: "Apply all
(Recommended)", "Standards + Dream keys (Recommended)", "kcbsd CLI contract (Recommended), Detection and counters
(Recommended), Live-pool rules (Recommended), Platform model (Recommended)" and "Reserve audit, L2 later (Recommended)".
Before the review, the owner had confirmed that onair is OnAir (`https://github.com/adswill/OnAir`). The plan's section
"Owner decisions on this plan (2026-12-11)" quotes the five answers.

The first of the four questions, verbatim:

> The plan review found the draft upstream-prep plan narrower than your brief and decisions. Shall I apply these fixes
> by editing docs/upstream-prep-plan-draft-2026-12-11.md in place and marking it reviewed and decided on 2026-12-11? (1)
> What no agent reads: the brief's full list (any code in core/; PWxDev's decoder sources and data headers; all of
> contrib/kcbsdrm; the nine scripts; KoryoFront), binding agents A, B and C, also for web copies; the spec side reads
> nothing beyond its list. (2) This session stops after the spec for your review. Agent B starts in a later session, in
> a checkout holding only upstream/spec and upstream/vectors, and runs no in-tree tool. Agent C runs the oracle through
> a wrapper that hides tracebacks, passes B only vector id, expected and actual bytes, and never edits code; spec fixes
> go back to A. (3) D8 in full, plus a 'short proposal per host' step. (4) Licences: the EVS plug-in ABI page and a
> standalone header become MIT, like KCBX; KCBX is self-contained; LICENSES/MIT.txt added; an SPDX header on every file.
> Vectors carry the licence of the spec they test, and vectors on the bundled dumps hold expected outputs only (dumps
> named by path and sha256). (5) GPL-3.0-only sources (core/SPEC.md, docs, merge_transports.py, group_store.py) are used
> for facts only, in my own words. (6) A verifier for each batch, reproducible vectors, and an entry page
> upstream/spec/README.md with open design questions. (7) Rules restated: no EVS upstream; the Dream inside
> kcbs-receiver is built without FDK-AAC or EVS; both RR1 sentences wherever role-1 fill is described. (8) The onair and
> UberSDR study goes in a new dated record, docs/upstream-onair-2026-12-11.md, with index and glossary updates.

The option chosen read: "Edit the draft plan with all eight groups of fixes, mark it reviewed and decided, and record
the review in the provenance file."

### Verification of the revised plan

Agent A rewrote the plan with all fixes. In rounds 1 to 3 two independent verifiers checked it, one per lens (fidelity
to the owner's words and the brief; writing, links and rules); in round 4 one verifier checked both:

| Round | Workflow | Fidelity lens | Writing lens |
|---|---|---|---|
| 1 | `wf_f26902f4-e36` | rejected, 16 findings (3 must) | rejected, 22 findings (4 must) |
| 2 | `wf_3e62cf57-277` | rejected, 13 findings (3 must) | rejected, 11 findings (1 must) |
| 3 | `wf_48ce816a-0df` | rejected, 14 findings (1 must) | accepted, 14 findings (no must) |
| 4 | `wf_59a3dd27-1b8` | accepted, 9 findings (no must); one verifier checked both lenses | (same verifier) |

Round 1 found, among others, that the vector licences and agent C's routing differed from the owner's words, and that
the brief's search rule was missing and the plan's sealed-path filter narrower than the brief's. Round 2 found that
agent B's reading limit ("reads only `upstream/spec/` and `upstream/vectors/`", "runs no in-tree tool") had been lost,
that the traceback rule covered only the oracle and not the text-record parser or scripts that import
`group_key_audit.py`, that the docs index still said "four decisions", and that the plan pointed to this file before it
existed. All findings of both rounds were applied.

Round 3 (`wf_48ce816a-0df`): the writing verifier accepted, with 6 should findings and 8 notes (the verifiers call them
nits); the fidelity verifier rejected, with 1 must, 6 should findings and 7 notes. The must: the search rule let `git
grep` scan the whole of `scripts/group_key_audit.py`, although only its `write_g192` function may be read. Among the
should findings: the rule against reading transcripts conflicted with the verifier's traceback search; agent A's limit
on black-box runs is narrower than the brief, and the list of PWxDev files never read was wider than the owner's words,
without either being marked as the session's reading; and this file did not hold the owner's question verbatim or the
verifiers' severity changes. All findings of round 3 were applied.

Round 4 had one verifier for both lenses. It accepted the plan, with 4 should findings and 5 notes, and found two
round-3 findings only partly fixed. The should findings: three points that go beyond the owner's words (the definition
of heavy runs, the licence of the vector tools, the PWxDev list) were not marked as the session's reading or tied to the
entry page (`upstream/spec/README.md`); the verifier's frame-header print went beyond what the fixer of `core/` printed;
"the documents" in the search rule did not exclude data files that embed script source; and the owner's question above
was one line of 1,727 characters. All findings of round 4 were applied before the plan was committed.

## Files read by agent A

Agent A is the main thread of the session. Subagents of its workflows are listed under "Workflows". Every file below
was read with lines that match `kcbsdrm/(reference|keys)/` filtered out.

### In this repository

| File | Part read | Used for |
|---|---|---|
| `docs/next-session-upstream-prep-2026-12-11.md` | whole | the brief |
| `docs/upstream-prep-plan-draft-2026-12-11.md` | whole | the plan |
| `docs/README.md`, `docs/roadmap.md`, `docs/glossary.md` | whole or the entries edited | index, road map, terms |
| `docs/review-pwxdev-kcbs2-drm-player-2026-12-11.md` | whole | `README.md` section 3 |
| `docs/upstream-hosts-2026-12-05.md` | whole | the interface sketch (word states 0 to 3), the registry fact on UA `0x000` |
| `docs/owner-decisions-2026-12-11.md` | whole | rules on EVS and contact |
| `docs/next-session-readability-2026-12-11.md` | status line, sections "Writing" and "Checks" | writing rules |
| `docs/M1-registered-report-2026-12-11.md` | headings; section 10 (D1, D6 to D8); lines 868-880 | owner decisions |
| `docs/M1-protocol-2026-12-05.md` | section 7 | the registered live receiver's deadline D = 4 s |
| `docs/upstream-koryofront-licence-2026-12-05.md` | whole | licence background |
| `docs/consult/README.md` and the two consult files of 2026-12-11 | whole (written by agent A) | `KCBS-ABI.md` |
| `core/SPEC.md` | whole | facts on CRC, packets, records, units, the container and the report, restated in this spec's words |
| `core/PROVENANCE.md` | whole | the earlier clean room's exposures |
| `dumps/README.md` | whole | the dump container |
| `README.md` | headings; lines 410-437 and 745-848 | the November 19 recordings; the container and the partial mask |
| `examples/dec05/live-map/README.md` | lines 1-200 | background only; it paraphrases a clean-room script, so no rule is taken from it |
| `examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md` | sections 1.1 and 3.3 | background |
| `examples/dec05/m1-capture/ANALYSIS-SPEC.md` | headings; lines 488-620 | background |
| `examples/dec05/m1-capture/results/role1/role1_report_3205.txt` and `_6140.txt` | line 15 | the two RR1 sentences, quoted in the plan |
| `examples/nov28/standard-service-audit/README.md`, `protocol.md`, `packets.md` | lines 1-40; lines 1-80; lines 14-16 | the FAC and SDC values of `L1-FORMAT.md` section 4.1 |
| `examples/nov28/standard-service-audit/receipt.json`, `block-comparison.json` | the FAC and SDC keys, read by name | the same |
| `examples/dec01/direct-acoustics/on-air-level/nov19/receipt.json` | first 30 lines | the November 19 recordings |
| `build/README.md`, `docs/NOTICE.md` | whole | build and notice background |
| `scripts/group_text_keys.py`, `scripts/merge_transports.py`, `scripts/group_store.py` | whole | the word layout and the store format, as facts |
| `scripts/group_key_audit.py` | the `write_g192` function only, cut out by its line range | `L1-FORMAT.md` section 10.2 |
| `dumps/*.msc.bin` (six files) | bytes, by agent A's own code (R1) and as oracle inputs | recorded vectors |

`scripts/salvage_msc_packets.py`, the oracle, was hashed and run only, through `../vectors/blackbox.sh`. No other
clean-room script was opened, run or hashed. Nothing under `contrib/kcbsdrm` or `/home/user/quarantine` was opened,
listed, hashed or searched.

### Outside sources

Read by the workflow `wf_d3f8ab0a-586` for interface facts only, as the owner allowed ("Standards + Dream keys"); agent
A read its report and the text extract of G.192.

| Source | Version | Parts read |
|---|---|---|
| ETSI ES 201 980, DRM system specification, `https://www.etsi.org/deliver/etsi_es/201900_201999/201980/04.03.01_60/es_201980v040301p.pdf` | V4.3.1 (2023-11), sha256 `9e700784...2b76` | clauses 2.1, 3, 4.4 (Table 2), parts of 6.1 to 6.7, 7.2, 7.5.1, 8.1, 8.2 and 8.5, Annexes C, D, J and T; keyword searches |
| ETSI ES 201 980, earlier versions | V4.2.1 (sha256 `aaeac6a6...af3e`), V4.1.2, V3.1.1, V2.3.1, V1.2.2 | the SDC type 5 and label clauses; keyword searches |
| ETSI TS 101 756, DAB registered tables, `https://www.etsi.org/deliver/etsi_ts/101700_101799/101756/02.05.01_60/ts_101756v020501p.pdf` | V2.5.1 (2025-06), sha256 `91102561...2da3`; also V2.4.1, V1.8.1, V1.3.1 | clause 5.10, Table 16 |
| ETSI TS 101 968, DRM data applications directory, `https://www.etsi.org/deliver/etsi_TS/101900_101999/101968/01.04.01_60/ts_101968v010401p.pdf` | V1.4.1 (2020-11) | clause 4.3.1, Table 2 (read by the OnAir workflow `wf_318b22e8-925`) |
| 3GPP TS 26.445, EVS detailed algorithmic description, `https://www.3gpp.org/ftp/Specs/archive/26_series/26.445/26445-j10.zip` | V19.1.0 (2025-12); the zip holds specification text and figures, no code | clauses 2, 3.1 (part), 4, 5.6.1, 6.1 (start), parts of 7 with Table 180; Annex A.0 to A.2.6.2; a full-text search for G.192, BFI, NO_DATA and SPEECH_LOST |
| ITU-T G.192, `https://www.itu.int/rec/T-REC-G.192-199603-I/en` | (03/96) | foreword, clauses 1 to 4.1, Annex B, Appendix I.2 |
| Dream 2.2.4 fork, `https://github.com/wwek/dream` | commit `fddf0cc6` | `src/util/StatusBroadcast.h` and `.cpp`, `src/main.cpp` lines 60-112, the option and help lines of `src/util/Settings.cpp`, for key names, types, timing and the command line |
| Dream upstream, `https://github.com/Drm-tools/dream` | commit `7b38ce59` | the file list only, to check that it has no status socket |
| OpenWebRX+, `https://github.com/luarvique/openwebrx` | commit `9bfc9212` | `csdr/module/drm.py`, `csdr/chain/drm.py`, `owrx/monitor.py`, the Dream parts of `owrx/feature.py`, `htdocs/lib/MetaPanel.js` |
| OpenWebRX+ package index, `https://luarvique.github.io/ppa/` | fetched 2026-12-11 | the `dream` package entries |

The OnAir and UberSDR sources are listed in `docs/upstream-onair-2026-12-11.md`, section "Sources read"; none of them
is used in this spec except TS 101 968 above. Two web searches for "onair" were made before the owner named OnAir.

## Black-box runs

Every run went through `../vectors/blackbox.sh` (sha256 `5f28b6cf...6edd`), which prints only the exit status and an
exception line. The oracle is `scripts/salvage_msc_packets.py`, sha256
`de976480dc1ba2fa6fc10352c1b8bd40a9a3cf7c9fb8a362f05dfa61754bf77e`, run with `--transport-only --save-packets --out
DIR` and the input files, and `--allow-truncated-tail` where a case asks for it. Outputs were converted by
`../vectors/oracle_convert.py`, which reads only the files the oracle writes.

| Run | What | Command (short) | Result |
|---|---|---|---|
| B1 | the oracle's command line | `blackbox.sh LOG python3 scripts/salvage_msc_packets.py --help` | status 0; command-line facts only |
| B2 | the output layout | the oracle on `dumps/hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin` | status 0; the names, types and shapes of the arrays in its output files |
| B3 | cases S01 to S29 | `python3 upstream/vectors/gen_vectors.py oracle WORKDIR` | 0 of 29 cases differ from the intent |
| B4 | every sequence of three records over 14 kinds | agent A's comparison script, set `x3`: 33 oracle runs | 0 of 33 differ from agent A's model |
| B5 | every sequence of four records over 9 kinds | the same, set `x4`: 79 oracle runs | 0 of 79 differ |
| B6 | 300 random cases of one to three sources, seeds 1000 to 1299 | the same, set `fuzz` | 0 of 300 differ; 18 end in a container error without `--allow-truncated-tail`, as intended |
| B7 | the written vectors | `python3 upstream/vectors/gen_vectors.py write WORKDIR` | exit 0; 0 of 29 cases differ; sets x3 (33 runs), x4 (79), fuzz (300); recorded R01 to R07 |

The model in B4 to B6 is agent A's own implementation of the rules of `L1-FORMAT.md` sections 3 to 7, kept in the
session's scratch folder and not part of the vectors. The generator at B7 had sha256
`0843ae28...82d2` after the later change to its `check` mode, which does not touch what B7 wrote. The recorded vectors
give, per dump, 210, 267, 726, 732, 674 and 241 units, and 2,646 units and 865 complete groups for all six together.

| Dump | sha256 |
|---|---|
| `dumps/hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin` | `e3b85c6538c9aaf9084edf3730ed2164e48bfc3f4634db944f693050ae1ce5a9` |
| `dumps/hl5ntr.ddns.net_2026-03-16T19_51_14Z_3205.000__c000.msc.bin` | `425c1366475179195a193a28b8b3bde0eb2cdf43544344000274ff42e96712f5` |
| `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c000.msc.bin` | `f25a3e9fbfb88bde3e80748638236982f8911ea6e1e27075dc263a8aacc0505b` |
| `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c001.msc.bin` | `241d63a6fa5b3b62b6eb6aaafc4b242d12f4db12f089861e74199161da9c778d` |
| `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c002.msc.bin` | `1abe947ad2a5d3db5b0b5cb6015edb0129ce176a9af0c0e78d3aeab8a85d799a` |
| `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c003.msc.bin` | `73add720cfd7d1644a3cfa5d53d0abd208f87a4c5954916049b3ec0e4b34d465` |

### R1: agent A's own reading of the dumps

R1 is not an oracle run. Agent A read the six dumps with `../vectors/kcbsvec.py` and its own code: the container, the
packet CRCs and headers, the unit CRCs, the phases and the counters. R1 found that all 16,660 good packets have the
expected header of their position, that all 4,099 records whose four packets are good give a unit with a right unit CRC,
and that each dump has one backward step of 66 to 243 counters, after which 54 to 81 earlier groups come again, with
every repeated phase-0 unit byte-identical to its first copy.

## Design advice weighed

Mythos, a separate model session (`session_01Afh4hZdU2THbfD4cfDmSsy`), was consulted on the live semantics of the
library. The briefing and the verbatim reply are `docs/consult/mythos-briefing-2026-12-11-upstream-abi.md` and
`docs/consult/mythos-upstream-abi-reply-2026-12-11.md`. Taken: a single-threaded library with lazy finality (push
marks groups final, poll assembles them), no callbacks and no global state, the event lifetime, memory limits with a
counted cap; both the horizon and host-driven finality, with W = 4 as the horizon equivalent of D = 4 s; a named
at-flush mode; the parity invariant; late conflicts as events, never retracted, with tombstones and an unclassified
class; confirmation of counters before they move the horizon; packet-level pooling as normative; a config struct that
starts with its size, rejected flag bits, ignored unknown event types, and the rule bits on every unit event; the
conditions on `kcbs_push_unit`; no clock in the library; the complete event order; the conservation identity;
unsigned counter comparison; resync after backward records. Changed or left: the epoch threshold is 512, not 16,
because of the backward steps that R1 found in every dump; unconfirmed counters wait in the normal pool under the cap,
not in a separate side pool; `kcbsd` applies its deadline on the host clock in real-time mode only, not from receive
times, so that replay has no deadline at all; the live call-script vectors are not written yet. The owner decides on
each ([`README.md`](README.md), section 5).

## Workflows of this session

| Workflow | Purpose | Agents |
|---|---|---|
| `wf_2df2de9a-550` | review of the draft plan | 8 |
| `wf_3a1277df-d35` | UberSDR desk check | 2 |
| `wf_318b22e8-925` | OnAir desk study | 4 |
| `wf_d3f8ab0a-586` | outside facts: standards and the Dream status keys | 3 |
| `wf_f26902f4-e36`, `wf_3e62cf57-277`, `wf_48ce816a-0df` | verification of the plan, rounds 1 to 3 | 2 each |
| `wf_eb4f3bf0-d31` | verification of the OnAir and UberSDR record, round 1 | 2 |
| `wf_067804f4-3c1` | verification of the consult batch | 1 |
| `wf_59a3dd27-1b8` | plan round 4 and OnAir record round 2 | 2 |

## Accidental exposures

Declared so far by agent A, by the review's agents and by the verifiers of the revised plan. None of the lines shown is
used in the spec.

- Agent A's first search wrapper excluded `contrib/kcbsdrm` and the nine clean-room scripts but not the code in `core/`,
  other scripts, example code or `examples/dec05/live-map/prototypes/`. Four searches therefore scanned those files. No
  line of `core/` code and no line of a clean-room script was shown. Shown were: a URL (web address) string in
  `examples/dec01/direct-acoustics/on-air-level/nov19/evaluate_nov19.py` line 136; lines matching "traced" in seven
  Python files under `examples/dec01/direct-acoustics/`; one comment line of
  `examples/dec05/live-map/prototypes/dream-stream-input.patch`. The search wrapper was then limited to documents
  (`*.md`, `*.txt`, `*.json`, `*.csv`) and the three permitted scripts; its data-file patterns still matched JSON files
  that embed example-script source. After round 4 it was limited to Markdown documents (`*.md`), `core/SPEC.md`,
  `core/PROVENANCE.md` and the three permitted scripts.
- `ls core/` showed the file names of `core/`, without content.
- `scripts/merge_transports.py` was read in full, as permitted, so its comment at lines 29-30 about a clean-room script
  was shown. It is not used.
- `examples/dec05/live-map/README.md`, a permitted document, paraphrases the salvage rules of a clean-room script. No
  rule is taken from it.
- Reviewers of the plan and the verifiers of their findings: they used the first search wrapper, which did not exclude
  the code in `core/` or the eight documents that quote sealed paths, so their searches scanned both. No line of `core/`
  code was shown, and lines of the eight documents were filtered before display. A search through that wrapper printed
  the import lines (14-21) and six function signature lines of `scripts/group_key_audit.py`, without bodies; two other
  greps scanned the whole of that file, with output cut to line numbers. `git grep -l` printed the names of other
  scripts that hold "EVS_MC1" or a MIME writer. Searches printed one matching line each of
  `scripts/compare_evs_group.py`, `scripts/test_check_evs_origin.py` and `scripts/test_compare_evs_evidence.py`, two
  lines of `scripts/test_evs_storage.py`, one docstring line each of two example scripts under `examples/nov28/` and
  `examples/nov30/`, and one line of an example script under `examples/nov27/`. A line of the permitted document
  `examples/dec01/b0-carousel/protocol.md` (line 789) named files under `contrib/kcbsdrm/scripts/`, outside the sealed
  folders. One reviewer also ran `ls core`. `git ls-files` printed the name `scripts/test_salvage_msc_packets.py`; `git
  log --all --grep` printed three commit subjects that name clean-room scripts.
- Verifiers of round 2: one search printed matching lines from tracked JSON (JavaScript Object Notation) data files
  under `examples/`; one verifier read the scratch file that lists the reviewers' incidents.
- Verifiers of round 3: one search printed lines from tracked JSON data files and a README under
  `examples/nov28/release-sample-set/` that name paths under `/home/user/quarantine`, which was not opened. Reading the
  review's scratch files showed the reviewers' disclosures, among them the names of functions in
  `scripts/group_key_audit.py` other than `write_g192`. One verifier read the scratch file of the review's full result,
  which was not among its listed inputs; it quotes documents and names functions, and shows no source code.
- Verifier of round 4: a search through the search wrapper, then still matching `*.json`, printed 13 lines of
  `examples/dec05/m1-capture/results/spec-evidence/listen/sources.json`. That tracked file embeds the source of 42
  example scripts, so the lines were example code (an import of `write_g192` and calls to it); none is from a
  clean-room script or from `scripts/group_key_audit.py`. The same search printed lines of a tracked JSON result file
  (`codecheck_static.json`). The verifier then printed only the structure of `sources.json` (42 key names and list
  lengths, none of them one of the nine scripts), ran two count-only searches, and read the verification results of
  rounds 1 and 2 and the review's incident list, which quote documents and name functions of
  `scripts/group_key_audit.py` other than `write_g192`, without code.
- Agent A, step 2: while listing its own tool calls for this file, agent A re-displayed two lines of the oracle's
  `--help` output from run B1 (one about counters of packets at both ends of a run, and the `--help` line itself). No
  rule is taken from them. The OnAir and UberSDR verifiers' own declarations are in that record's process notes.
