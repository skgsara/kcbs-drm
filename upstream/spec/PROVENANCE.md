<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Provenance of the upstream spec and vectors (agent A)

Status: reviewed and confirmed by the owner on 2026-12-13; accepted by the independent verifiers (rounds 29 and 30).
This is the provenance file of agent A, the spec side of the two-person clean room, as the
[work plan](../../docs/upstream-prep-plan-draft-2026-12-11.md) defines it. It grows with each batch of the
sessions of 2026-12-11 and 2026-12-13. A section is final when the verifier of its batch accepts it. The section
"Review of the work plan" was accepted with the plan in round 4. The other sections, written in step 2, were accepted
by the independent verifiers in rounds 29 and 30 and confirmed by the owner on 2026-12-13.

Terms and abbreviations are as in the plan's section
[Terms](../../docs/upstream-prep-plan-draft-2026-12-11.md#terms). Owner decisions D1 to D8 are in section 10 of the M1
Registered Report ([glossary](../../docs/glossary.md#owner-decisions-d1-to-d8)).

## Review of the work plan

The plan `docs/upstream-prep-plan-draft-2026-12-11.md` was a draft at commit `b393e53`, not reviewed and not decided.
Step 0 of the session brief asked agent A to review it and to bring every change to the owner before acting.

### Review

One workflow (`wf_2df2de9a-550`, 8 agents) read the draft with four reviewers, one per lens, and checked each
reviewer's findings with an adversarial verifier of its own. The lenses were: the owner's decisions and the brief; the
clean room and licences; technical scope; process and verification. The reviewers
rated 58 findings: 13 must, 40 should and 5 notes. The verifiers confirmed 34 in full and 24 in part, and refuted none.
They kept 5 of the 13 must findings as must (findings F2 and F3 of the decisions lens, F2 of clean room, F1 and F3 of
process), lowered the other 8 to should, and lowered one should (finding F13 of technical scope, asking the owner which
project onair is) to a note: 5 must, 47 should and 6 notes after checking. The table gives the reviewers' ratings.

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
- Clean room and licences: the EVS (Enhanced Voice Services) plug-in header would have been GPL-2.0-or-later
  (GNU General Public License), so the MIT EVS plug-in wrapper would include a GPL header; the never-read list left this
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
nits); the fidelity verifier rejected, with 1 must, 6 should findings and 7 notes. The must: the search rule let
`git grep` scan the whole of `scripts/group_key_audit.py`, although only its `write_g192` function may be read. Among
the should findings: the rule against reading transcripts conflicted with the verifier's traceback search; agent A's
limit on black-box runs is narrower than the brief, and the list of PWxDev files never read was wider than the owner's
words, without either being marked as the session's reading; and this file did not hold the owner's question verbatim or
the verifiers' severity changes. All findings of round 3 were applied.

Round 4 had one verifier for both lenses. It accepted the plan, with 4 should findings and 5 notes, and found
two round-3 findings only partly fixed. The should findings: three points that go beyond the owner's words (the
definition of heavy runs, the licence of the vector tools, the PWxDev list) were not marked as the session's reading or
tied to the entry page (`upstream/spec/README.md`); the verifier's frame-header print went beyond what the fixer of
`core/` printed; "the documents" in the search rule did not exclude data files that embed script source; and the owner's
question above was one line of 1,727 characters. All findings of round 4 were applied before the plan was committed.

## Files read by agent A

Agent A is the main thread of the session. Subagents of its workflows are listed under "Workflows". Every file below
was read with lines that match `kcbsdrm/(reference|keys)/` filtered out.

### In this repository

| File | Part read | Used for |
|---|---|---|
| `docs/next-session-upstream-prep-2026-12-11.md` | whole | the brief |
| `docs/upstream-prep-plan-draft-2026-12-11.md` | whole | the plan |
| `docs/README.md`, `docs/roadmap.md`, `docs/glossary.md` | whole or the entries edited | index, road map, terms |
| `docs/review-pwxdev-kcbs2-drm-player-2026-12-11.md` | whole; sections 2 and 4 again in round 2 | `README.md` section 3 |
| `docs/upstream-hosts-2026-12-05.md` | whole; the process contract and the OpenWebRX+ entry again in round 2 | the interface sketch (word states 0 to 3), the registry fact on user application (UA) type `0x000`, the Dream command line and the format of its I/Q (in-phase and quadrature) input, the `--version` line, the loopback rule, the proposed `kcbs` mode of OpenWebRX+ |
| `docs/upstream-onair-2026-12-11.md` | whole (written by agent A in step 1) | the UberSDR recommendation; the fact that application domain 1 is the domain of DAB (Digital Audio Broadcasting) |
| `docs/owner-decisions-2026-12-11.md` | whole | rules on EVS and contact |
| `docs/next-session-readability-2026-12-11.md` | status line, sections "Writing" and "Checks" | writing rules |
| `docs/M1-registered-report-2026-12-11.md` | headings; section 10 (D1, D6 to D8); lines 868-880 | owner decisions |
| `docs/M1-protocol-2026-12-05.md` | section 7 | the registered live receiver's deadline D = 4 s |
| `docs/upstream-koryofront-licence-2026-12-05.md` | whole | licence background |
| `docs/consult/README.md` and the two consult files of 2026-12-11 | whole (written by agent A) | `KCBS-ABI.md` |
| `core/SPEC.md` | whole | facts on the cyclic redundancy check (CRC), packets, records, units, the container, the salvage rules, pooling, quarantine, groups, unit merge and the report; restated in this spec's own words and tables (round 2 rewrote `L1-FORMAT.md` sections 5, 6 and 8 as tables), with no 8-word run shared with it (section "Checks"); the section order follows the processing order, which `core/SPEC.md` also follows |
| `core/PROVENANCE.md` | whole | the earlier clean room's exposures |
| `dumps/README.md` | whole | the dump container |
| `README.md` | headings; lines 410-437 and 745-848 | the November 19 recordings; the container and the partial mask |
| `examples/dec05/live-map/README.md` | lines 1-200 | background only; it paraphrases a clean-room script, so no rule is taken from it |
| `examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md` | sections 1.1 and 3.3 | background |
| `examples/dec05/m1-capture/ANALYSIS-SPEC.md` | headings; lines 488-620 | background |
| `examples/dec05/m1-capture/results/role1/role1_report_3205.txt` and `_6140.txt` | line 15 | the two RR1 sentences, quoted in the plan and in `README.md` section 5.1, item 17 |
| `examples/nov28/standard-service-audit/README.md`, `protocol.md`, `packets.md` | lines 1-40; lines 1-80; lines 14-16 | the values of the fast access channel (FAC) and the service description channel (SDC) in `L1-FORMAT.md` section 4.1 |
| `examples/nov28/standard-service-audit/receipt.json`, `block-comparison.json` | the FAC and SDC keys, read by name | the same |
| `examples/dec01/direct-acoustics/on-air-level/nov19/receipt.json` | first 30 lines | the November 19 recordings |
| `build/README.md`, `docs/NOTICE.md` | whole | build and notice background |
| `scripts/group_text_keys.py`, `scripts/merge_transports.py`, `scripts/group_store.py` | whole | the word layout and the store format, as facts |
| `scripts/group_key_audit.py` | the `write_g192` function only, cut out by its line range | `L1-FORMAT.md` section 10.2 |
| `dumps/*.msc.bin` (six files) | bytes, by agent A's own code (R1) and as oracle inputs | recorded vectors |

`scripts/salvage_msc_packets.py`, the oracle, was hashed and run only, through `../vectors/blackbox.sh`. No other
clean-room script was opened, run or hashed. Nothing under `contrib/kcbsdrm` or `/home/user/quarantine` was opened,
listed, hashed or searched.

Agent A also read files of the session's scratch folder: the outside-facts report of the workflow `wf_d3f8ab0a-586` (its
facts, and in round 2 its source and incident entries, with e-mail addresses filtered out), the text extract of G.192,
the results of the plan reviews and verifications, and the results of the spec verification rounds 1 to 28. In
round 3 it also read the contents entries and the text of clause 6.6.1.0 of the text extract of ETSI
(European Telecommunications Standards Institute) ES (ETSI Standard) 201 980 V4.3.1 (for the label of `L1-FORMAT.md`
section 2.2), which the permission covers, and listed its own `outside` folder with the names of the Dream and
OpenWebRX+ folders filtered out. In round 4 it read the text of four of its own earlier commands in the session
transcript, to save the one-off script of section "Black-box runs", and the results of the design panel of section
"Design advice weighed": the three proposals, the judge's verdict and the judge's replacement text. From round 5 on, it
read in each round the verification results of the round before. In round 7 it also searched its own session transcript
by program for the "name.py:N" tokens that the round-6 writing verifier found there: those of `salvage_msc_packets.py`
come from its reading of `examples/dec05/live-map/README.md` and from plan-review results that quote that file, and the
one of `recover_carousel_keys.py` is part of the name `scripts/test_recover_carousel_keys.py` in
`docs/upstream-koryofront-licence-2026-12-05.md`; it printed the context of each token, through the sealed-path filter,
and the commands that produced them. In round 12 it also read the results of the lag-condition design workflow of
section "Design advice weighed": the three designs, the three attacks and the judge's choice and text. It also listed
the files of the round-11 simulation verifier's model folder and read lines 207 to 330 of its `sim.py`, a model written
from the page text, to brief that workflow, and printed the reading rules of the workflow's own script. In round 14 it
also read the lines of the design results on the break-window attacker's sweep k6. In round 16 it searched its own
session transcript by program for one of its earlier commands, the one that masks the other excluded code base's author
handle, and printed parts of two lines that hold it. In round 17 it searched the transcript by program for that command
again and for its own earlier check commands, saved that command to a file of its scratch folder, and printed them with
the handle masked and through the sealed-path filter. In round 24 it read files of the round-23 simulation verifier, all
written from the page text: the host-rule script `host23.py`, the functions of `chk23.py` that test the lag conditions
and sort pairs of GROUP events, the battery profiles of `bat23.py` and the result files `bA.log`, `bB.log` and
`hostA.log`. It ran that verifier's model `km23.py`, its generator `gen23.py` and those checks, unchanged, under a check
of its own (section "Design advice weighed", round 23). In round 25 it ran them again, read the main loop of
`host23.py`, the seed and profile lines of `bat23.py` and the import lines of `gen23.py` and `chk23.py`, searched those
files and `km23.py` for clock and environment calls, and listed and hashed that verifier's folder. The
first 16 hex digits of the SHA-256 (Secure Hash Algorithm, 256 bits) of these files are: `host23.py` `f475417b9c0e0112`,
`chk23.py` `a7c25ae2482ac388`, `bat23.py` `ff7ab0b43122e9b6`, `gen23.py` `1c66fc58bc755737`,
`km23.py` `0e487535f363c97d`, `hostA.log` `7a6fd273a0f9f550`, `bA.log` `47af7bb59388dcc3` and
`bB.log` `c886017f7b8f83b5`.

In the continuation session of 2026-12-13, agent A read `docs/next-session-upstream-prep-2026-12-13.md`,
`docs/upstream-spec-verification-round28-2026-12-13.md`, `docs/next-session-upstream-prep-2026-12-11.md`,
`docs/next-session-readability-2026-12-11.md`, `docs/README.md`, `upstream/spec/README.md`, `KCBSD-CLI.md`,
`KCBS-ABI.md`, `L1-FORMAT.md`, `STATUS-JSON.md`, `EVS-PLUGIN.md`, `PROVENANCE.md`, and the three headers
(`kcbs.h`, `kcbs_evs.h`, `kcbx.h`). In its checks it read `core/SPEC.md`, line 15 of
`examples/dec05/m1-capture/results/role1/role1_report_3205.txt` and `role1_report_6140.txt`, and
`docs/upstream-prep-plan-draft-2026-12-11.md` by program, extracting the excluded author handle from line 135 in memory
only, without printing it.

### Outside sources

The owner allowed outside reading for the spec in one answer, "Standards + Dream keys (Recommended)": the ETSI DRM
specification, ITU-T G.192 (a recommendation of the standardization sector of the International Telecommunication Union)
and the 3GPP (3rd Generation Partnership Project) TS (technical specification) 26.445 text, never the EVS reference
code, plus one public Dream status-socket source, read for its JSON (JavaScript Object Notation) key names only (plan,
section "Owner decisions on this plan"). The workflow `wf_d3f8ab0a-586` read these sources for interface facts, and also
read more than the permission covers, as the last column of the table says. The OnAir desk study (`wf_318b22e8-925`)
read ETSI TS 101 968 for step 1. Facts that this spec takes from reading beyond the permission carry the label
[documented beyond permission]; [`README.md`](README.md) section 5.1, item 14, asks the owner to confirm the reading or
to have the facts found again. Agent A read the workflow's report, the text extract of G.192 and, in round 3, the
contents entries and clause 6.6.1.0 of the text extract of ES 201 980 V4.3.1; no other part of the sources.

| Source | Version and SHA-256 | Parts read | Within the permission |
|---|---|---|---|
| ETSI ES 201 980, DRM system specification, `https://www.etsi.org/deliver/etsi_es/201900_201999/201980/04.03.01_60/es_201980v040301p.pdf` | V4.3.1 (2023-11), `9e7007847704aa3e6cac32eda20bf0ac916602db5afb4faa47b8902b7bd72b76` | the cover, copyright notice, contents and History; clauses 2.1, 3, 4.4 (Table 2), parts of 6.1 to 6.7, 7.2, 7.5.1, 8.1, 8.2 and 8.5; Annexes C, D, J and T; keyword searches | yes |
| ETSI deliver folders of ES 201 980 and TS 101 756, `https://www.etsi.org/deliver/etsi_es/201900_201999/201980/` and `https://www.etsi.org/deliver/etsi_ts/101700_101799/101756/` | fetched 2026-12-11 | the folder listings only | yes for ES 201 980; no for TS 101 756 |
| ETSI ES 201 980, V4.2.1 (2021-01) | `aaeac6a68c65f3b41c2f5803e4380f6008ba7a1b92cd4d98ae171f2c9b62af3e` | clauses 6.3.3, 6.4.3.2, 6.4.3.9 and 6.4.3.10; keyword searches | yes |
| ETSI ES 201 980, V4.1.2 (2017-04) and V2.3.1 (2008-02) | `b9ba8c5f48cdb2db7fd70487a69797d40c7f2361510ee468427ca6428f194cd3`; `02d34068549ad14082ed53ba4943746862c53bbde162659bf2dc2f866ac01541` | keyword searches only | yes |
| ETSI ES 201 980, V3.1.1 (2009-08) and V1.2.2 (2003-04) | `06b1b87d331aabeb86e8a5987e8145f5f79fe7f4a1e4a902f0cf729c38d87bf3`; `10a14c9818860ab41f504e39a3d66f5db913f9fef28fbd85e1a08d0b0d7f6890` | clauses 6.4.3.2 and 6.4.3.6; in V1.2.2 also reference [11]; keyword searches | yes |
| ETSI TS 101 756, DAB registered tables, `https://www.etsi.org/deliver/etsi_ts/101700_101799/101756/02.05.01_60/ts_101756v020501p.pdf` | V2.5.1 (2025-06), `91102561f6fe0855e06b02debe3a1ace310faa5c8debf71fee61ca41bb422da3` | copyright notice; clause 5.10, Table 16 | no |
| ETSI TS 101 756, V2.4.1 (2020-08), V1.8.1 (2015-12), V1.3.1 (2006-02) | `7e75fcecfa6190badb94674b4fdb513038467267ca07fbb53003577f689318a5`; `a361f5bbbbe49a970efa29d7ec29a2b8d91615a98f0de549c4582659f914090a`; `d36f4c1820d5391fda066f937aca4cfdfe0846fae8c186139fb1eaa72d56b83f` | Table 16 (in V2.4.1 the row `0x000`, by keyword search) | no |
| ETSI TS 101 968, DRM data applications directory, `https://www.etsi.org/deliver/etsi_TS/101900_101999/101968/01.04.01_60/ts_101968v010401p.pdf` | V1.4.1 (2020-11), digest not recorded | clause 4.3.1, Table 2 (read by the OnAir workflow for the desk study) | no, for the spec |
| 3GPP TS 26.445, EVS detailed algorithmic description, `https://www.3gpp.org/ftp/Specs/archive/26_series/26.445/26445-j10.zip`, and the listing of its archive folder | V19.1.0 (2025-12), digest not recorded; the zip holds specification text and figures, no code | the cover and contents; clauses 2, 3.1 (part), 4, 5.6.1, 6.1 (start), parts of 7 with Table 180; Annex A.0 to A.2.6.2 and the start of A.3.1; the last rows of Annex B; a full-text search for G.192, BFI (bad frame indicator), NO_DATA and SPEECH_LOST | yes |
| ETSI TS 126 445, the ETSI twin of 3GPP TS 26.445, `https://www.etsi.org/deliver/etsi_ts/126400_126499/126445/` | folder listing | the listing only | yes |
| ITU-T G.192, `https://www.itu.int/rec/T-REC-G.192-199603-I/en`, its index page and its English PDF (Portable Document Format) file | (03/96), digest not recorded | foreword, contents, clauses 1 to 3, 4 (introduction) and 4.1, Annex B, Appendix I.2, references | yes |
| Dream 2.2.4 fork, `https://github.com/wwek/dream` | commit `fddf0cc69d0085d864d35e43e761de76104cfb17` (tag v2.2.4) | `src/util/StatusBroadcast.h` and `src/util/StatusBroadcast.cpp`, both whole (891 lines in the second) | in part: the key names are within it, the rest of the file is not |
| the same | the same | `src/main.cpp` lines 60-112; the option lines (612-628) and help text (699-740) of `src/util/Settings.cpp`; the version constants of `src/Version.cpp`; `README.md` lines 1-80; the first 12 lines of `debian/changelog`; the subjects and dates of its 78 commits; its file tree, checked for files named after KCBS (the Korean Central Broadcasting Station) or EVS | no |
| Dream upstream, `https://github.com/Drm-tools/dream` | commit `7b38ce59637a588960f7f379ca36f1851f68ce6e` | the file list and the count of matches of `status-socket` (0), to check that it has no status socket | no |
| OpenWebRX+, `https://github.com/luarvique/openwebrx` | commit `9bfc9212f51c2f6088052a2f114c8e34da4dc908` | `csdr/module/drm.py`, `csdr/chain/drm.py` and `owrx/monitor.py`, whole; the Dream parts of `owrx/feature.py`; `owrx/drm.py` lines 1-40; the DRM panel of `htdocs/lib/MetaPanel.js`, for key names; the top entries and entries 1.2.97 and 1.2.98 of `CHANGELOG.md`; the header of `LICENSE.txt`; the commit subjects and dates of these files; its file tree, checked for KCBS-named files | no |
| OpenWebRX+ package index, `https://luarvique.github.io/ppa/` and its `bookworm`, `trixie` and `noble` package lists | fetched 2026-12-11 | the list of distributions and the `dream` package entries | no |

The OnAir and UberSDR sources are listed in `docs/upstream-onair-2026-12-11.md`, section "Sources read"; none of them
is used in this spec except TS 101 968 above. Two web searches for "onair" were made before the owner named OnAir.

## Black-box runs

Every oracle run went through `../vectors/blackbox.sh`
(SHA-256 `5f28b6cf759b28fb958bfb3f01b13e6c394ed35c59ab3d99ab7b4e55c6246edd`). It writes standard output and standard
error to files and prints only the exit status and, when the command fails, its exception line or, for a command-line
error, the `error:` line of the program's option parser; the plan names only the first two. The oracle is
`scripts/salvage_msc_packets.py`, SHA-256 `de976480dc1ba2fa6fc10352c1b8bd40a9a3cf7c9fb8a362f05dfa61754bf77e`, run with
`--transport-only --save-packets --out DIR` and the input files, and `--allow-truncated-tail` where a case asks for it.
Outputs were converted by `../vectors/oracle_convert.py`, which reads only the files the oracle writes and the input
dumps (to count `records_read`); it never reads the oracle itself.

Agent A's model is its own implementation of the rules of `L1-FORMAT.md` sections 3 to 7, kept in the session's scratch
folder and not part of the vectors: `model/l1model.py`,
SHA-256 `de39397156810853167209df000198c27aca44c1445febd6ed014231605b3fba`. The comparison script `model/diff.py`,
SHA-256 `0b8958bf417206e8bdfa7bf3a563f8852ea5c541275d714da8cdd090e2f528fb`, runs the oracle and the model on the same
inputs and compares the converted results; an oracle run with a status other than 0 gives an error result.

| Run | What | Command (short) | Result |
|---|---|---|---|
| B1 | the oracle's command line | `blackbox.sh LOG python3 scripts/salvage_msc_packets.py --help` | status 0; command-line facts only |
| B2 | the output layout | the oracle on `dumps/hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin` | status 0; the names, types and shapes of the arrays in its output files |
| B3 | cases S01 to S29 | `python3 upstream/vectors/gen_vectors.py oracle WORKDIR` | 29 oracle runs: 25 status 0, 4 status 1 (S24, S25, S26 and S28, which end in a container error as intended); 0 of 29 cases differ from the intent |
| B4 | every sequence of three records over 14 kinds | `python3 model/diff.py x3 WORKDIR`, set `x3` | 33 oracle runs, all status 0; 0 of 33 differ from the model |
| B5 | every sequence of four records over 9 kinds | `python3 model/diff.py x4 WORKDIR`, set `x4` | 79 oracle runs, all status 0; 0 of 79 differ |
| B6 | 300 random cases of one to three sources, seeds 1000 to 1299 | `python3 model/diff.py fuzz WORKDIR 1000 1300`, set `fuzz` | 300 oracle runs: 282 status 0, 18 with another status (a container error without `--allow-truncated-tail`, as intended); 0 of 300 differ |
| B7 | the written vectors | `python3 upstream/vectors/gen_vectors.py write WORKDIR` | exit 0; 29 cases (25 status 0, 4 status 1), 0 differ; sets `x3` (33 runs), `x4` (79), `fuzz` (300, 18 with an error result); recorded R01 to R07 |
| B8 | the vectors of round 2 | `python3 -B upstream/vectors/gen_vectors.py write WORKDIR`, 2026-12-11 14:48:30 to 14:52:49 UTC (Coordinated Universal Time) | exit 0; 33 cases: 26 status 0, 7 status 1 (S24, S25, S26, S28, S30, S31 and S32, as intended); 0 of 33 differ from the intent; sets `x3` (33 runs), `x4` (79), `fuzz` (300, 18 with an error result), `pool` (300, none); recorded R01 to R07 the same as in B7 |
| B9 | the model on set `pool` | `python3 model/poolcmp.py`, not an oracle run | 0 of 300 runs differ from the stored expectations of B8 |

The generator at B7 was not kept: it was changed afterwards in its `check` mode only, and that version
(SHA-256 `0843ae28ea7c6646fab1c5a0b66d682bf6206dd0ee4dfb1232b04a92e30d82d2`) gave the same `l1/` files. B8 ran the
generator with SHA-256 `9c774e6ee951773a1c9168417f20ecf8fb060265c9454d7ee98c3f1aadec3d2e`, which added cases S30 to S33
and set `pool`, renamed S05 and reworded three descriptions. B8 rewrote every file of `l1/`, `l1/sets/` and `recorded/`;
the files of `x3`, `x4` and `fuzz` changed only in their descriptions, and the recorded files not at all. B9's script
`model/poolcmp.py` has SHA-256 `70a8b19f9f9aea57465e109d7cd6b5efa1460e86da4225380f47aceeba94dd1a`; it rebuilds the
inputs with the generator and runs the model on them, with no oracle.

Round 3 changed the vector programs without a new oracle run. The generator
(SHA-256 `2b4aa21ba91028c2a7444687f35424f3e1dc54135729066c5e2d7b471ef4d3a6` at commit `f1f3e92`) gives each set run an
`inputs_sha256` (`HARNESS.md` section 4.2) in its `inputs` mode and compares it in its `check` mode. A one-off script
added these digests to the four set files and their `l1/INDEX.json` entries: it rebuilt the inputs with the generator
and wrote the files in the generator's own format, so every `expected` value is still that of B8. It ran once from
standard input; its text, saved afterwards from the session transcript as `r3/add_digests.py` in the scratch folder, has
SHA-256 `f676920323b400356ec3423571ca202cdf82c1f10c2473e270496b22612e9e02`. `gen_formats.py`
(SHA-256 `280b6094499bdda103820b9a8a58c174554d2474ef8e84741503bdbba86146be` from commit `f1f3e92` to `82a2e51`) gained
the reader vector R20 and a `check` mode that compares every stored file; `oracle_convert.py`
(now SHA-256 `1a6f9134b184b7d39981b38a714b51c6dc4e98163c26944129c6d334dadd37cf`) changed in its docstring only.
`kcbsvec.py` (SHA-256 `8fe2fcbf900b52c92e08480c7acafed6503a161a2702034a227cf2b3aeef896f`) and `blackbox.sh` have not
changed since the first commit of the batch.

Round 4 changed the generator again without an oracle run
(SHA-256 `9619dcc5fb3487544783b002b02956d30e1a9e71ad4b50fbc80ea53e6a5d9938` at commits `d2fcbda` and `3a4972c`): its
`check` mode counts a missing or extra case or set file as a difference and compares the set files' other keys, and the
description of sets `x3` and `x4` names the vectors README by the right relative path. The one-off script
`r4/fix_set_desc.py` (SHA-256 `79f53f9a6da767461aaf70f0f198eba6653ce352b9df9553742281e7c5263f26`) wrote the new
description into the two set files and their digests into `l1/INDEX.json`; it changed no other key.

Round 5 changed the generator once more without an oracle run
(SHA-256 `b9996a67d593e04d15e26d3b5d830576a03b0e073a90c4943f59ca1284cb96f9` at commits `59b8838` and `82a2e51`): its
`check` mode also compares every key of each set run except `expected` and every digest of `l1/INDEX.json`, and the
descriptions of `x3` and `x4` are split into string pieces differently, with the same text, so no vector file changed.
Round 6 rewrapped one line of its docstring (SHA-256 `de3b4ca249f484ecce1ac8acb09343d75f38ac88dae6e34e40b94d88793e69fa`
since commit `b849b3e`), which changes no output. In round 6, `gen_formats.py`
(SHA-256 `e019675c049c1302b871b1908a2c8fde042ab4482f8a07ce562aa358cbe5441a` at commit `b849b3e`) gained the
vectors G08 and M08, in which a group is handed out a second time, and their entries in the two `INDEX.json` files; no
other vector file changed. In round 7 it changed again
(SHA-256 `20dd7468af37dab3a81ad298818ca3db3107438bb6f3a0237d6c38ca392bf837` at commit `f43e6a8`): the two groups
of G08 and M08 now have different words, and the vectors G09 and M09 fill a gap across the counter wrap; only these four
vectors and the two `INDEX.json` files changed. In round 8 it changed again
(SHA-256 `5fceb56334174a218350412483beebdeaa83d38dac4865777cc9169777a57042` at commits `d85c106` and `bcfbbf9`): an
input group may carry the key `new_count`, and the vectors G10 and M10 (a step backward and then forward, from
counter 5) and G11 and M11 (a new count) were added; only these four vectors and the two `INDEX.json` files changed. In
round 10 it changed again (now SHA-256 `5ed4dc565ee95ea9046171583fb84c3176a32c9c8d1a1c5d3c21e64f938f6ae5`): G11 and M11
gained a third group after the new count, so that the fill after it is tested (L19-1); only these two vectors and the
two `INDEX.json` files changed.

The recorded vectors give, per dump, 210, 267, 726, 732, 674 and 241 units, and 2,646 units and 865 complete groups
for all six together.

| Dump | SHA-256 |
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
every packet that is good in both copies of a repeated record equal. In round 13 agent A measured with its own model
(`model/l1model.py`) where each repeat starts and how long after its first copy each repeated record comes: each
dump's counter steps back to a counter 3 to 5 after the first counter read from a phase-0 record of the dump, each
repeated record comes 212 to 745 records after its first copy, the same number throughout one dump, and each dump ends
inside its repeat, its last counter read from a phase-0 record 13 to 164 counters short of the counter it stepped back
from. Two round-12 verifiers found the same (IN12-3, L112-1). In round 14 it checked the round-13 finding L113-1 with
the same model: counted from the phase-0 record at which the counter steps back, 1,224 records come again, and 1,214 are
byte-identical to their first copy and 10 differ only in packets that are bad in one copy or both (7 in the dump of
recorded vector R03, 3 in that of R05), and the dump of R05 gives 674 units, 690 packet rows and 215 complete groups in
full, and 671 units, 688 rows and 213 complete groups without the records from its backward step on. In round 15 it
checked L114-2 with the same model: in five dumps the two records just before that phase-0 record already repeat
the phase-1 and phase-2 records of the counter before the one that the counter steps back to, with every packet that is
good in both copies equal, and in the dump of R04 those two records have no good packet.

## Checks

Checks that agent A ran on the batch of round 30, after applying the round-29 findings to this file and
`README.md`, on 2026-12-13. The earlier container's scratch folder is gone, so the continuation session wrote and
ran new check scripts in its own scratch folder; `KCBSD-CLI.md` has not changed since round 29, and `KCBX.md`,
`L1-FORMAT.md`, `STATUS-JSON.md`, the three headers and `upstream/vectors/` have not changed since round 28.

| Check | Command or method | Result |
|---|---|---|
| L1 cases and set inputs | `python3 -I -B upstream/vectors/gen_vectors.py check` | 33 cases built, 33 stored files compared, 0 differ or are missing, 0 extra; the inputs of x3 (33 runs), x4 (79), fuzz (300) and pool (300) rebuilt, 0 runs (every key but `expected`) and 0 other keys differ from the set files; the 37 entries of `l1/INDEX.json` match; status 0. In a scratch copy with one case file removed and one extra case file and one extra set file added, it reported all three and ended with status 1 (round 4); in a copy with three run keys and one index digest changed, it reported all four and ended with status 1 (round 5) |
| Format vectors | `python3 -I -B upstream/vectors/gen_formats.py check`, which builds every vector and compares it and each `INDEX.json` with the stored file byte for byte | words 5, G.192 11, MIME 11, detection 14 and KCBX 29 vectors, check values right; 75 files compared (the vectors and five `INDEX.json`), 0 differ, 0 missing, 0 extra; status 0 |
| Index digests | `check_index.py` (SHA-256 `00997879a784a11497738de338ef0f7a60054982f2193dad79308c622e396089`), hashing every file listed in an `INDEX.json` | all 110 listed files and the 4 set files match their digests; no file in a vector folder is unlisted |
| KCBX reader | `r2/kcbxcheck/reader.py` (round 28, SHA-256 `73013724d629ddbd14e2645b1e63ab8f2129aba5499b36b137fcd28833ea8240`), a reader agent A wrote from the steps of `KCBX.md` section 2 alone | all 20 reader vectors reproduced, R20 included (`KCBX.md` and vectors unchanged since round 28) |
| Groups handed out | `model/l1model.py` (round 28) on dump R01, counted by the definition of `L1-FORMAT.md` section 11 | 210 units, 211 rows, 69 complete groups, 0 reassembly failures, 0 conflicts; 71 counters handed out, as in the example of `STATUS-JSON.md` section 5 (71 groups, 4,260 words; `L1-FORMAT.md` and `STATUS-JSON.md` unchanged since round 28) |
| Headers | `check_headers.py` (SHA-256 `f872530b523a8dcb8f490889a7be36b2bb403da0f8dac45d78c48e1a90eeaf68`): each of `kcbs.h`, `kcbx.h` and `kcbs_evs.h` alone (included twice) and the three together, with GCC (the GNU Compiler Collection) 13.3.0 and Clang 18.1.3, `-std=c99` and `-std=c++11`, each with `-Wall -Wextra -pedantic -Werror` | 16/16 compiles passed; no warning, no error |
| Shared wording with `core/SPEC.md` | `check_cleanroom.py` (SHA-256 `865ee1e54be2997f2f3980c89f27b77e16896ddc854d75320f4eeca2f9ff8f20`) for 8-grams over every page and header of `upstream/spec/`, `upstream/README.md` and `upstream/vectors/README.md`, and `check_words.py` (SHA-256 `6564e18784b9a249e5e21092319f39b899607580c521058fc57c44465816f49f`) for 6-grams on added lines | no run of 8 words shared with `core/SPEC.md`, and 0 shared 6-grams on added lines; 0 sealed paths, 0 e-mail addresses, 0 frame headers, 0 occurrences of the excluded author handle, 141 of 141 files carry an SPDX header or licence field, both RR1 sentences byte-identical, no `__pycache__` under `upstream/` |
| Writing | `check_writing.py` (SHA-256 `ffcd735c0a3d156e92f7b94cf67d99f6a256fe059b7b2e825431c83a43f0d341`) and earlier session scripts for line width, links, bold, quote marks, dashes, the first use of abbreviations, references split before a number (a word such as "section" or "Bits" at the end of a line and a number at the start of the next), and ranges, pairs and tuples split after their first number or id ("sections 3.4" at the end of a line and "and 4.3" at the start of the next, "S2" and "to S5", "1-28 and" and "31-45", or "(10," and "40, 3)"), id lists split after a comma ("G10," and "G11"), values split from their noun ("(status" and "0)"), from a code span ("`max_held_groups`" and "0 or 1") or from a verb ("p is" and "0"), product names split from their version ("Dream" and "2.2.4"), name lists split after a comma ("CRC-16," and "CRC-32"), symbols split from their code-span gloss ("T" and "(`tombstone_groups`)"), values split from "with" ("With" and "0"), values split from their unit noun ("about 1,279" and "groups", "more than L" and "counters", "8,000,000" and "kB", "5" and "notes"), values split from "or more" ("W" and "or more counters"), values split from a verb or from "about" ("reached" and "1,035 groups", "(about" and "10 min)"), symbol ranges split after "between", "from" or "rules" ("between W - 1" and "and W groups", "rules A" and "and B"), "about" split from a symbolic value ("about" and "d + E groups"), values split from "is", "are", "was", "be" or "let" ("let" and "47 violations"), a number split from the word after it when that word is not a function word such as "and" or "of" ("64" and "ended ones"), count lists split before their last item, with items of any length ("40 should" and "and 5 notes", "ran 160,000 horizon and at-flush runs" and "and 6,000 replays"), pairs of ids with digits ("round-18" and "and round-19"), ranges of short names after "between" or "from" ("between b" and "and tau"), short parentheses ("(g below" and "L)"), lines that start with a number or an id (bare or parenthesised) that holds a digit, other than a name such as "KCBS-2" or "L1" ("bit" and "2", "on cases" and "S15", "names it too" and "(SIM12-2)"), lines that start with a formula ("L is" and "E / 2"), parentheses of four words or fewer split across lines, at any length and with a code span counted as one word ("(cyclic" and "redundancy check)", "(`KCBS-ABI.md`" and "section 4.4)"), a number and a word split from the noun after them ("and 69 complete" and "groups", "0 e-mail" and "addresses"), a dotted number split from a word that is not a function word ("section 5.2" and "says"), a range after "from" or "between" split after its first value ("from 0" and "to (c* - H_old)"), a range of symbols split after its first value ("counters W" and "to 2^31 behind H"), a word such as "Commit" or "workflow" split from a bare or parenthesised code span that holds a digit ("Commit" and "`bcfbbf9`", "workflow" and "(`wf_55ce7a7c-54d`)"), pairs of code-span ids ("`G10`" and "and `M10`"), lines that start with a numeric code span or a commit id ("`0x811C9DC5`"), a one-letter or symbolic value split from "is" ("where L" and "is E / 2", "counter is" and "W or more"), a lower-case one-letter symbol or a formula split from "is" ("A counter c" and "is closed", "so H - x" and "is from 0"), a one-letter symbol at line end before "at least", "at most" or "or more" ("in it: o" and "at least H_old"), a line that is not the start of a sentence and starts with a symbol and "is" or with a formula whose first symbol carries a star ("L is E / 2", "c* - H_old"), a comparison word or a preposition split from the symbol after it ("less than" and "W behind c", "far ahead of" and "H becomes final"), a comparison split before "than" ("more" and "than 513"), a symbol split from "to", "between", "from", "within", "with", "past", "until", "into", "at least" or "at most" before it ("can move H to" and "W or more", "is at least" and "W"), a parenthesis of four words or fewer that holds a link ("(it tests" and a link to `KCBX.md`), "is" split from "true" or "false", standard numbers split from their version, and lines that start with a number and ")" or "." outside a numbered list, then a list of every prose line that starts with a number, then reading | prose lines at most 120 characters, except the two RR1 sentences, which stay on one line each as in the plan; the checkers find no code span, no reference such as "section 4.4", no range or pair such as "sections 3.4 and 4.3", "S2 to S5", "W - 1 and W", "rules A and B", "round-18 and round-19" or "between b and tau", no tuple, no id list such as "G10, G11" or "CRC-16, CRC-32", no count list such as "13 must, 40 should and 5 notes" or "160,000 horizon and at-flush runs and 6,000 replays", no value such as "status 0", "`max_held_groups` 0" or "p is 0", none after "with", "about" or a verb such as "reached", "lost" or "let", none before its unit noun such as "1,279 groups", "L counters" or "8,000,000 kB" or before "or more", no number before a word other than a function word, such as "64 ended ones", no short parenthesis such as "(g below L)", no prose line that starts with a number or an id (bare or parenthesised) that holds a digit, other than a name such as "KCBS-2" or "L1", none that starts with a formula such as "E / 2", no parenthesis of four words or fewer split across lines, a code span counted as one word, no number and word split from their noun such as "69 complete groups" or "0 e-mail addresses", no dotted number split from the word after it such as "section 5.2 says", no range such as "from 0 to" or "W to 2^31" split after its first value, no word such as "Commit" or "workflow" split from its bare or parenthesised code-span id, no pair of code-span ids such as "`G10` and `M10`", no prose line that starts with a numeric code span or a commit id such as "`0x811C9DC5`", no one-letter or symbolic value split from "is" such as "L is" or "is W or more", no lower-case symbol or formula split from "is" such as "c is" or "H - x is", no one-letter symbol at line end before "at least", "at most" or "or more", no line outside the start of a sentence that starts with a symbol and "is" or with a starred formula such as "c* - H_old", no comparison word or preposition split from its symbol such as "less than W" or "ahead of H", no comparison split before "than" such as "more than 513", no symbol split from "to", "at least", "between" or a like word before it such as "to W" or "at least W", no short parenthesis with a link split across lines, no symbol and its gloss such as "T (`tombstone_groups`)", no product name with its version such as "Dream 2.2.4" and no standard number with its version split across two lines; no line that starts with a number and ")" outside a numbered list; every relative link resolves (78 of 78 links and anchors); no bold; straight quotes; no em dash. The checks of line starts, id lists and pairs of code-span ids leave out a code span that does not start with a digit, such as a file name or a command ("`L1-FORMAT.md`", "`git show 825d59b:<path>`"), and a list of such names split after a comma |

## Verification of the spec batch

| Round | Workflow | Interfaces | L1 and vectors | Writing and clean room | Simulation of `KCBS-ABI.md` section 4 |
|---|---|---|---|---|---|
| 1 | `wf_57340be9-b9e` | rejected: 5 must, 14 should, 9 nits | rejected: 2 must, 9 should, 5 nits | rejected: 3 must, 7 should, 10 nits | not run |
| 2 | `wf_2b769c96-ba5` | accepted: 6 should, 10 nits | accepted: 11 nits | accepted: 4 should, 9 nits | not run |
| 3 | `wf_0e15e23b-d4e` | accepted: 5 should, 6 nits | accepted: 8 nits | accepted: 2 should, 11 nits | not run |
| 4 | `wf_b19b9345-682` | rejected: 1 must, 1 should, 6 nits | accepted: 6 nits | accepted: 1 should, 13 nits | not run |
| 5 | `wf_f35cde59-81f` | accepted: 1 should, 10 nits | accepted: 5 nits | accepted: 2 should, 8 nits | rejected: 5 must, 1 should, 2 nits |
| 6 | `wf_23599e9d-4ad` | rejected: 1 must, 6 should, 4 nits | accepted: 1 should, 4 nits | accepted: 2 should, 10 nits | rejected: 3 must, 3 should, 1 nit |
| 7 | `wf_775172d0-3ee` | accepted: 5 nits | accepted: 3 nits | accepted: 10 nits | rejected: 5 must, 2 should, 2 nits |
| 8 | `wf_5f4b5d1f-90d` | accepted: 2 should, 5 nits | accepted: 1 nit | rejected: 1 must, 8 nits | rejected: 4 must, 1 should, 5 nits |
| 9 | `wf_eae2194e-847` | rejected: 1 must, 2 should, 5 nits | accepted: 3 nits | accepted: 1 should, 8 nits | rejected: 5 must, 3 should, 3 nits |
| 10 | `wf_f5aa4d86-10a` | rejected: 1 must, 4 nits | accepted: 2 nits | accepted: 5 nits | rejected: 2 must, 3 nits |
| 11 | `wf_57aa35de-fa2` | accepted: 2 should, 1 nit | accepted: 2 nits | accepted: 7 nits | rejected: 2 must, 1 nit |
| 12 | `wf_9f58ff75-30a` | accepted: 5 should, 3 nits | accepted: 1 should, 1 nit | accepted: 5 should, 7 nits | rejected: 1 must, 2 should, 2 nits |
| 13 | `wf_19b965e2-8ca` | rejected: 2 must, 1 should, 5 nits | rejected: 1 must, 1 should, 4 nits | accepted: 1 should, 12 nits | rejected: 1 must, 4 nits |
| 14 | `wf_ee644fd5-f98` | accepted: 5 nits | accepted: 1 should, 4 nits | accepted: 1 should, 13 nits | rejected: 1 must, 2 should, 3 nits |
| 15 | `wf_23766108-359` | accepted: 1 should, 4 nits | accepted: 3 nits | accepted: 1 should, 8 nits | rejected: 2 must, 2 nits |
| 16 | `wf_9792ed92-068` | rejected: 2 must, 2 nits | accepted: 2 nits | accepted: 1 should, 7 nits | rejected: 4 must, 1 should, 2 nits |
| 17 | `wf_891c0187-764` | accepted: 3 nits | accepted: 3 nits | accepted: 1 should, 4 nits | rejected: 2 must, 1 should, 2 nits |
| 18 | `wf_e3e77465-71b` | rejected: 1 must, 1 should, 3 nits | accepted: 2 nits | accepted: 1 should, 6 nits | rejected: 2 must, 1 should, 1 nit |
| 19 | `wf_be9fa32c-59f` | accepted: 5 nits | accepted: 2 should, 1 nit | accepted: 11 nits | rejected: 3 must, 1 should |
| 20 | `wf_1b4422c3-1e6` | accepted: 1 should, 2 nits | accepted: 1 should, 4 nits | accepted: 8 nits | accepted: 3 nits |
| 21 | `wf_d18621b2-c12` | accepted: 1 should, 4 nits | accepted: 6 nits | accepted: 4 nits | rejected: 2 must, 4 nits |
| 22 | `wf_00c5fd6f-c69` | accepted: 1 should, 4 nits | accepted: 1 should, 4 nits | accepted: 9 nits | rejected: 1 must, 1 should, 1 nit |
| 23 | `wf_18d244a3-bea` | accepted: 2 should, 4 nits | accepted: 1 should, 5 nits | accepted: 8 nits | rejected: 3 must, 1 nit |
| 24 | `wf_ca4d3855-992` | accepted: 1 should, 3 nits | accepted: 1 should, 2 nits | accepted: 2 should, 6 nits | rejected: 2 must |
| 25 | `wf_ca2412e2-873` | accepted: 2 should, 3 nits | accepted: 1 should, 2 nits | accepted: 1 should, 7 nits | rejected: 3 must, 1 nit |
| 26 | `wf_48872131-07e` | accepted: 5 nits | accepted: 1 should, 1 nit | accepted: 7 nits | rejected: 2 must, 1 should, 1 nit |
| 27 | `wf_52911144-d0b` | rejected: 1 must, 1 should, 3 nits | rejected: 2 must, 1 nit | accepted: 8 nits | rejected: 2 must |
| 28 | `wf_31af6d69-de7` | accepted: 3 nits | rejected: 1 must, 1 should, 1 nit | accepted: 6 nits | rejected: 2 must, 1 nit |
| 29 | Antigravity subagents (`8cc8cf89`, `feee762e`, `102ee67f`, `54faec1b`) | accepted: 0 findings | accepted: 0 findings | rejected: 1 must, 3 nits | accepted: 0 findings |
| 30 | Antigravity subagent (`837964f6`) | not run (unchanged since round 29) | not run (unchanged since round 29) | accepted: 2 nits | not run (unchanged since round 29) |

Commit `7e8435c` applied every finding of round 1, and commit `f1f3e92` every finding of round 2, four of them only in
part (IN2-1, WR2-4, WR2-9 and L12-11), as round 3 found. The design-level findings of round 2 became items 23 and 24 of
[`README.md`](README.md) section 5.1. One should finding of round 2, on the reading beyond the permission, stays open
until the owner answers item 14. Commit `d2fcbda` applied every finding of round 3 except the five on closed counters
and the old band (IN2-1, IN3-1, IN3-2, IN3-6 and WR3-1); a design panel (section "Design advice weighed") wrote the
rules for those five, and commit `3a4972c` applied them. Round 4 found that a band set only by a move of H of
more than E counters misses a restart that lands up to E counters ahead (IN4-1, must), and that the counter F of
`kcbs_finalize_through()` could make rule 2 close every counter after a move of H by nearly 2^31 (IN4-2).
Commit `59b8838` applied the findings of round 4, WR4-5 only in part, as round 5 found: a move of more than L counters
sets the band, a band holds no counter less than W behind H, and the context forgets F once H is W or more ahead of it
or when H is first set. Round 5 added a verifier that simulates `KCBS-ABI.md` section 4 from the page text alone. Its
model contradicted five statements of section 4 (SIM5-1, SIM5-2, SIM5-4, SIM5-5 and SIM5-6, must): a false counter
less than W behind H is pooled, not late; an undetected restart loses up to E + 1 groups of the new count and the last
W groups of the old one; two rare cases hand a group out a second time with an EPOCH event between the two GROUP events;
a false counter far ahead or far behind H also leads to an epoch of the true count; and after a move of H by
nearly 2^31, held groups can stay held until a flush. Commit `b849b3e` applied every finding of round 5, with the three
rule changes that the verifier tested in its model (section "Design advice weighed"), and added the vectors G08 and M08.
Round 6 found three more contradictions in `KCBS-ABI.md` section 4 (must): with `tombstone_groups` 0 or below W - 1, a
group could still be handed out a second time with an EPOCH event between the two GROUP events (SIM5-4, fixed in part);
a lagging receiver can detect a restart that the page called undetected (SIM6-1); and at L = 1 the false-counter
thresholds were off by one (SIM6-2). Commit `f43e6a8` applied every finding of round 6: the page states the one case
with an EPOCH event between two GROUP events, an epoch keeps only the tombstones of counters that were ahead
of H_old (SIM6-3), the order of section 7.2 takes B from H as it was before the call made any group final (SIM6-4), and
the false-counter bounds are stated from the first counter that the true count confirms after the band; it added the
vectors G09 and M09 and changed G08 and M08. Round 7 accepted the interfaces, L1 and writing lenses with nits only. The
simulation verifier found five more statements of `KCBS-ABI.md` sections 4 and 4.4 and of item 23 of `README.md` that
its model contradicts (must), none of them a loss bound: a lagging receiver can start the epoch back to the true count
with a counter other than t (SIM7-1), which item 23 of `README.md` said it could not (SIM7-3); t is f - W + 1 when that
comes before H_old + L (SIM7-4); when packet 3 of the phase-0 record of group f is changed in every receiver, group f is
handed out with the carrier's units and no CONFLICT or LATE event (SIM7-5); and the lag claims fail with two events that
set a band closer together than a receiver lags, or with a lag of exactly L groups (SIM7-6). Commit `d85c106` applied
every finding of round 7, all as text except the rule of `KCBS-ABI.md` section 4.6 (IN7-4): the lag claims need a lag of
fewer than L groups and no two events that set a band within the largest lag, the false-counter list is stated for one
receiver with a paragraph on other receivers and flushes, and the limit of held groups follows the order of section 7.2;
it added the vectors G10, M10, G11 and M11. Round 8 accepted the interfaces lens, with two should findings, and the L1
lens, with one nit. The writing verifier found that the new sentence on the stall flush fails when the true count starts
an epoch, which drops F and the tombstone of the false counter (WR8-1, must). The simulation verifier found four
statements that its model contradicts (must), again none of them a loss bound: the page stated too small a loss when a
lagging receiver starts the epoch (SIM7-1, fixed in part); with `max_held_groups` 1 the true records at a false counter
are late, not quarantined (SIM8-1); the lag claims fail when no counter was confirmed in the last L groups before a
restart (SIM8-2); and a group handed out a second time can follow its first copy directly with `tombstone_groups` 1,
since the limit and step 4 of a push make groups final in an order other than that of their events (SIM8-3).
Commit `bcfbbf9` applied every finding of round 8, all as text except the order of the offers within a push (IN8-1): the
lag claims hold under three lag conditions named in `KCBS-ABI.md` section 4.4, the outcomes after a false counter that
depend on damage, flushes, a limit of 1 and other receivers form a list, and invariant 2 excludes a `kcbs_end_source()`
that comes while its source's window holds records that no window assigned. Round 9 accepted the L1 lens, with three
nits, and the writing lens, with one should finding. The interfaces verifier found that with `max_held_groups` 1 and a T
below W - 1, the true records at a false counter can be pooled again and handed out a second time, not
late (IN9-1, must). The simulation verifier found five statements that its model contradicts (must), none of them a loss
bound: a call of `kcbs_finalize_through()` after the epoch back to the true count closes the true count up to its
counter (SIM9-1); with `max_held_groups` 1 and the false counter at H_old + 2 the true records quarantine (SIM9-2); the
lag claims fail when the old count ends well behind H_old, as an undetected restart behind H can (SIM9-3), or when
groups of the new count pooled while H was unset became final by the push that first set H in the old count (SIM9-4);
and old groups can stay less than W behind H, outside the band (SIM9-5). Three verifiers found that t is H_old + 2,
not H_old + 1, when the false counter sets no band (IN9-2, SIM9-6, WR9-1), and two that invariant 2 still missed a
source that pushes again after its `kcbs_end_source()` (SIM8-4). Commit `2f3d138` applied every finding of round 9, all
as text except the vectors G11 and M11, which gained a third group (L19-1): `KCBS-ABI.md` section 4.4 names five lag
conditions, its section 4 host rule names the false counter as a second case with an EPOCH event between two GROUP
events, and invariant 2 excludes a source that pushes after its `kcbs_end_source()`. Round 10 accepted the L1 lens, with
two nits, and the writing lens, with five nits. The interfaces verifier found that the carrier is not H_old + 1 when the
group before it confirmed nothing, so that the limit-of-1 bullet split its cases at the wrong counter (IN10-1, must).
The simulation verifier found two cases that the five lag conditions let through (must): H unset before the restart,
when the context opens during one (SIM10-1), and two restarts within the largest lag, the later of which sets no
band (SIM10-2). In both, a receiver that lags by fewer than L groups starts an epoch back to an earlier count, and the
newest count loses up to L groups, which the page said needs a loss of reception. The next commit applied every finding
of round 10, all as text: the lag conditions are six, t and the limit-of-1 bullet count from the carrier, and item 23 of
`README.md` points to the numbered conditions instead of restating them. Round 11 accepted the interfaces lens, with two
should findings and one nit, the L1 lens, with two nits, and the writing lens, with seven nits. The interfaces verifier
found that f can lie between H_old and the carrier, so that the true group f comes before the records that went
to f (IN11-1), and that `kcbsd` hands a second input's groups out again, after an epoch, when the first input spans
more than 513 groups (IN11-3). The simulation verifier found two more cases that the six lag conditions let through
(must): a count of one group between two restarts, which never moves H, hides the count before it from
conditions 3 and 4 of the page then, which looked only at the old count (SIM11-1); and two false counters can come
within the largest lag of each other (SIM11-2). In both, a receiver that lags by fewer than L groups moves H back to an
earlier count or starts an epoch back to it, and the newest count loses groups. Commit `770b1d3` applied the findings
outside the lag conditions. Since rounds 7 to 11 each found cases outside the lag conditions, a design workflow wrote a
new set of three conditions with a proof (section "Design advice weighed"), and the next commit replaced the six
conditions by them; item 23 of `README.md` restates them in short. Round 12 accepted the interfaces lens, with five
should findings and three nits, the L1 lens, with one should finding and one nit, and the writing lens, with five should
findings and seven nits. The simulation verifier wrote its own model and found every earlier case outside the three
conditions and each part of them needed, and one case inside them (must): when the first receiver lost the end of the
old count, H is stale at the time of a restart whose push starts an epoch, so a group of the new count is held and made
final before that push and is handed out a second time with the EPOCH event between (SIM12-1). It also found that case 2
of the host rule must cover false counters that no push confirms (SIM12-2). The L1 verifier found that the step back of
the bundled dumps is the source delivering the start of its recording again, a lag, not a restart (L112-1); the
interfaces verifier found the dumps to support that reading but proposed text that left the cause open (IN12-3), which
the page did not take. The interfaces verifier also found that section 3.3 of `KCBS-ABI.md` called rule C safe across
such a step (IN12-2). The next commit applied the findings of round 12, all as text,
and WR12-7, WR12-12 and SIM12-5 only in part: condition 3 also bounds H at the time of a restart whose push starts an
epoch, case 2 of the host rule covers false counters confirmed or not, and the terms list defines a count and a restart.
Round 13 accepted the writing lens, with one should finding and twelve nits. The interfaces lens rejected the batch with
two must findings, one should finding and five nits, the L1 lens with one must finding, one should finding and four
nits, and the simulation lens with one must finding and four nits. The interfaces and simulation verifiers found that
the new part of condition 3 read H at the time of the restart, and that the terms list counted in that H the pushes at
that time. With a lagging receiver's push at that time after the push that pools a copy of the new count,
the SIM12-1 case met the conditions again (SIM12-1, carried), and a restart whose own push comes at its time failed the
new part although nothing was lost (IN13-1). Both found that H before the time of the restart, from the pushes whose
time is before it, closes both cases. The L1 verifier found that `L1-FORMAT.md` section 2.5 called every
repeated phase-0 unit byte-identical and said that repeats change nothing, while in the dump of recorded vector R05 the
repeat adds 3 units and 2 complete groups (L113-1). The next commit applied the findings of round 13, all as
text, WR13-2 and WR13-6 only in part; for SIM13-1 it records the margin in section "Design advice weighed" and keeps the
bound. Round 14 checks every change made after round 13. Round 14 accepted the interfaces lens, with five nits, the L1
lens, with one should finding and four nits, and the writing lens, with one should finding and thirteen nits. The
simulation lens rejected the batch with one must finding, two should findings and three nits. It found a run in scope in
which every receiver lost reception before a restart and a lagging receiver's copies of the old count then moved H by
more than L, which set a band around the stale H. The new count landed in that band, no push detected the restart, and
the new count lost 942 groups, more than item 23 of `README.md` allowed (SIM14-1). Three verifiers found that the
repeats of the bundled dumps hold good packets whose first copy was bad, so that "every good packet equal to its first
copy" was false; every packet that is good in both copies is equal (IN14-1, L114-1, WR14-1). The next commit applied the
findings of round 14, all as text. Round 15 checks every change made after round 14. Round 15 accepted the interfaces
lens, with one should finding and four nits, the L1 lens, with three nits, and the writing lens, with one should finding
and eight nits. The simulation lens rejected the batch with two must findings and two nits. It found two steps of the
text false, though both bounds of the new text on a band set by a move of H held in every run. A new count that leaves
such a band while a lagging receiver's copies of the old count still move H starts no epoch there (SIM15-1). The older
last paragraph of section 4.4 said that an undetected restart loses up to E + 1 groups from the first counter of the new
count that a push confirms, which fails when those copies move H after that push (SIM15-2; the interfaces verifier found
the same, IN15-1). The writing verifier found that the summary of condition 3 put the band case out of scope, while the
page puts it in (WR15-1). The next commit applied the findings of round 15, all as text. Round 16 checks every change
made after round 15. Round 16 accepted the L1 lens, with two nits, and the writing lens, with one should finding and
seven nits. The interfaces lens rejected the batch with two must findings and two nits, and the simulation lens with
four must findings, one should finding and two nits. Both found that the loss in a band set by a move of H can exceed
the page's bounds by up to the largest lag: when the copy that sets the band comes after the restart, the copies of the
new count that come before it are late against the stale H, and in scope at the defaults the new count
lost 1,274 and 1,276 groups, more than about E + 2L (SIM16-2, IN16-1). The simulation verifier found that H can stop
short of the old count's last group, so that d was measured to the wrong counter (SIM16-1), that a lagging receiver's
copy can start an epoch behind a band's first counter whatever d is (SIM15-1, carried), and that such a band can last
more than 2L groups while H stays (SIM16-3). Both found that the last paragraph of section 4.4 gave no bound when only
the receivers whose copies come before the push lost the old count's last groups (SIM15-2, carried; the writing verifier
found the same, WR16-1). The next commit applied the findings of round 16, all as text. Round 17 checks every change
made after round 16. Round 17 accepted the interfaces lens, with three nits, the L1 lens, with three nits, and the
writing lens, with one should finding and four nits. The simulation lens rejected the batch with two must findings, one
should finding and two nits. The example of the first case measured from when the copy that sets the band comes. A copy
from a lagging receiver comes up to the largest lag after the broadcast sent it, so the band can be dropped
less than 2L groups after it comes (SIM17-1). The bounds of a band set by a move of H assumed that the records of the
new count confirm counters. A run of its records that confirm no counter is lost on top, without bound, as the last
paragraph of section 4.4 already said for a restart that no push detects (SIM17-2). The writing verifier found that no
page said which bounds come from simulations (WR17-1). The next commit applied the findings of round 17, all as text.
Round 18 checks every change made after round 17. Round 18 accepted the L1 lens, with two nits, and the writing lens,
with one should finding and six nits. The interfaces lens rejected the batch with one must finding, one should finding
and three nits, and the simulation lens with two must findings, one should finding and one nit. Both found that the
bounds of a band set by a move of H still assumed that a push confirms a counter of the new count where it is outside
the band and more than E behind H. When each of those groups is lost by every receiver or has records that confirm no
counter, no epoch starts. The loss then reaches about d + E groups in the simulation verifier's runs, and the lag
conditions do not limit it (SIM17-2, carried). The simulation verifier found that section 5.2 of `KCBS-ABI.md` called a
late conflict the one place where live output contradicts the batch result, though a late unclassified packet, a group
handed out a second time and an epoch contradict it with no LATE event (SIM18-1); the interfaces
verifier (L117-3, carried) and the L1 and writing verifiers (L118-2, WR18-2) found parts of this. The next commit
applied the findings of round 18, all as text. Round 19 checks every change made after round 18. Round 19 accepted the
interfaces lens, with five nits, the L1 lens, with two should findings and one nit, and the writing lens, with eleven
nits. The simulation lens rejected the batch with three must findings and one should finding. Section 5.2 of
`KCBS-ABI.md` still missed ways in which live output differs from the batch result with no LATE event. After an epoch, a
late unclassified packet of the old count can come before the new count's group is handed out at its coordinate, with
one GROUP event (SIM19-1, IN19-1). A late packet can differ from a packet row (SIM19-3, IN19-2, L119-1), or complete one
whose joined unit has a wrong unit CRC (L119-1). The L1 verifier found that invariant 2 did not exclude flag
bit 2 (L119-2). Item 23 put the run that brings the new count into the band of its restart's epoch in the
first 2L groups after the restart, though it only has to start before H has moved 2L counters since the
epoch (SIM19-4, IN19-3). The text did not say from which move d counts when a later band replaces the one that holds the
new count's first counter (SIM19-2). The next commit applied the findings of round 19, all as text, and rewrapped the
lines that split a value from its unit noun (WR19-8). Round 20 checks every change made after round 19.
Round 20 accepted all four lenses: the interfaces lens with one should finding and two nits, the L1 lens with one should
finding and four nits, the writing lens with eight nits and the simulation lens with three nits. The interfaces and
L1 verifiers found that the sentence of section 5.2 on two groups with one counter named only quarantine. A batch run
also joins the copies where one fills positions that another left empty (IN20-1, L120-1). The next commit applied the
findings of round 20, all as text. Round 21 checks every change made after round 20. Round 21 accepted the interfaces
lens, with one should finding and four nits, the L1 lens, with six nits, and the writing lens, with four nits. The
simulation lens rejected the batch with two must findings and four nits. Section 5.2 of `KCBS-ABI.md` said that in the
second case of two GROUP events with one counter an EPOCH event comes between them, and section 4 said the like. Both
were false outside the lag conditions, where a lagging receiver's copy of the old count can be handed out after the
epoch (SIM21-1, IN21-2). The sentence of section 3.3 of `KCBSD-CLI.md` on the groups that the first input leaves held
missed a group ahead of the horizon, such as one at an unconfirmed last counter (SIM21-2, IN21-5, L121-2). The
interfaces verifier found that after a `kcbs_end_source()` live output can read records that a batch run drops as
backward records (IN21-1). The next commit applied the findings of round 21, all as text. Round 22 checks every change
made after round 21. Round 22 accepted the interfaces lens, with one should finding and four nits, the L1 lens, with one
should finding and four nits, and the writing lens, with nine nits. The simulation lens rejected the batch with one must
finding, one should finding and one nit. The second exception of the host rule in section 4 of `KCBS-ABI.md` named only
groups of the true count at a false counter f. Within the lag conditions, the group whose own counter is f can also be
of a later count, begun by a restart that starts no epoch (SIM22-1). After a `kcbs_end_source()`, a batch run can also
accept records that live output drops, for example when the two resync at different records (SIM22-2, IN21-1, IN22-1).
The next commit applied the findings of round 22, all as text, and rewrapped the lines that start with a value or split
a short parenthesis (WR21-1, WR22-1, L122-4). Round 23 checks every change made after round 22. Round 23 accepted the
interfaces lens, with two should findings and four nits, the L1 lens, with one should finding and five nits, and the
writing lens, with eight nits. The simulation lens rejected the batch with three must findings and one nit. The host
rule in section 4 of `KCBS-ABI.md` listed the cases of an EPOCH event between the two GROUP events of a group handed out
a second time. The simulation verifier found two more within the lag conditions. A count begun by a restart that starts
no epoch reaches a counter at which a group of an earlier count was handed out before the epoch (SIM23-1). At a false
counter, the other group at f can be of an earlier count, or a second carrier (SIM23-2). In both, the two GROUP events
hold different groups of the broadcast. Section 5.2 said that a duplicate never changes the batch result, which fails
after a `kcbs_end_source()` (SIM23-3). The next commit restated the host rule by groups of the broadcast, applied the
other findings of round 23 as text, and rewrapped the lines that the extended split checker finds. Round 24 checks every
change made after round 23. Round 24 accepted the interfaces lens, with one should finding and three nits, the L1 lens,
with one should finding and two nits, and the writing lens, with two should findings and six nits. The simulation lens
rejected the batch with two must findings. The host rule had one exception. Within the lag conditions, the simulation
verifier found a second: the carrier of a false counter that no push confirms is handed out at that counter on both
sides of an EPOCH event when one of its records comes again after the epoch and no rule then closes the
counter (SIM24-1). The sentence of section 3.3 of `KCBSD-CLI.md` on a limit at least as large as the number of held
groups also fails when the first input does not start its groups in counter order (SIM24-2). The next commit named the
second exception, applied the other findings of round 24 as text, and rewrapped the lines that the extended split
checker finds. Round 25 checks every change made after round 24. Round 25 accepted the interfaces lens, with two should
findings and three nits, the L1 lens, with one should finding and two nits, and the writing lens, with one should
finding and seven nits. The simulation lens rejected the batch with three must findings and one nit.
Sections 4.3 and 4.6 of `KCBS-ABI.md` gave two different lists of the ways in which an unconfirmed counter far ahead
of H becomes final, and neither named `kcbs_finalize_through()` (SIM25-1). The second exception covered only a false
counter that no push confirms, but a push after the epoch can confirm the counter when a record of the carrier comes
again (SIM25-2). The sentence of section 3.3 of `KCBSD-CLI.md` on a limit at least as large as the number of held groups
said that the limit changes nothing, but the limit can make a group final early while the first input is read (SIM25-3).
The next commit made sections 4.1, 4.3 and 4.6 agree on those ways, stated the second exception for a false counter
confirmed or not, narrowed the held-groups sentence, applied the other findings of round 25 as text, and rewrapped the
lines that the extended split checker finds. Round 26 checks every change made after round 25. Round 26 accepted the
interfaces lens, with five nits, the L1 lens, with one should finding and one nit, and the writing lens, with seven
nits. The simulation lens rejected the batch with two must findings, one should finding and one nit. In section 3.3 of
`KCBSD-CLI.md`, the wrap sentence was false when the limit is first reached after the horizon has been set (SIM26-1),
and the held-groups sentences were false when an epoch starts while the first input is read (SIM26-2). The next commit
stated the held-groups text for a first input in which no epoch starts and no push moves the horizon ahead by
more than 2^31 - W + 1 counters, stated how the groups held at once are counted, applied the other findings of round 26
as text, and rewrapped the lines that the extended split checker finds. Round 27 checks every change made after
round 26. Round 27 accepted the writing lens, with eight nits. The interfaces lens rejected the batch with one must
finding, one should finding and three nits, the L1 lens with two must findings and one nit, and the simulation lens with
two must findings. In section 3.3 of `KCBSD-CLI.md`, the bound on a move of the horizon did not keep a group that the
first input had already made final from coming to count as ahead of the horizon (SIM27-1, IN27-1, L127-2). The wrap
sentence was false while no group after the wrap was held other than the group of the offer (SIM27-2, L127-1, IN27-2).
The next commit stated the held-groups text for a first input in which no epoch starts and all groups lie within one run
of 2^31 consecutive counters, narrowed the wrap sentence, applied the other findings of round 27 as text, and rewrapped
the lines that the extended split checker finds. Round 28 checks every change made after round 27. Round 28 accepted the
interfaces lens, with three nits, and the writing lens, with six nits. The L1 lens rejected the batch with one must
finding, one should finding and one nit, and the simulation lens with two must findings and one nit. The verifiers found
the new scope of the held-groups paragraph of section 3.3 of `KCBSD-CLI.md` right and enough. Agent A's sentence
on n + x outside the bounds of the three cases is false when n + x is above 2^32, which a first input with an epoch or
with moves of the horizon that add up past 2^31 gives (SIM28-1, L128-1, IN27-5, WR28-5). The older exception sentence of
the same paragraph misses a final group whose tombstone is no longer kept, as after an epoch
or 512 later final groups; the second input's packets there are pooled, not late (SIM28-2). At the owner's request,
agent A stopped after round 28 and applied only three corrections of this file (WR28-2 to WR28-4); the other round-28
findings are not applied. The verifiers' output of round 28 is kept in
the [round-28 record](../../docs/upstream-spec-verification-round28-2026-12-13.md). In the continuation session
of 2026-12-13, with the owner's approval of the simplification plan, agent A replaced the derived n + x and held-groups
claims in section 3.3 of `KCBSD-CLI.md` with direct pointers to `KCBS-ABI.md` sections 3.4, 4 and 5
(resolving SIM28-1, SIM28-2, SIM28-3, L128-1 to L128-3, IN27-5, IN28-1, IN28-2 and WR28-5),
and applied WR28-1 and WR28-6 to this file. Round 29 checked commit `7ae5182` against commit `1881fae`.
Round 29 accepted the simulation, interfaces and L1 lenses with 0 findings each. The writing verifier accepted every
text, link, licence, RR1 and clean-room check on `KCBSD-CLI.md` and `PROVENANCE.md`, and rejected with one must
finding (`WR29-1`) and three nits (`WR29-2` to `WR29-4`), because the Antigravity remote runtime writes no
`.system_generated/logs/transcript.jsonl` to disk and the verifier prompt did not grant `sha256sum`-only access to the
five check scripts in agent A's scratch folder. On 2026-12-13 the owner chose option A: waiving the programmatic
transcript audit for this continuation session, recording item 31 in `README.md` section 5.2.
Agent A applied `WR29-2` to `WR29-4`, recorded the runtime limit, and prepared round 30 with the `writing-cleanroom`
lens only (with `sha256sum`-only access to the five named check scripts). Round 30 checked commit `84713af` against
commit `7ae5182` and accepted the writing and clean-room lens with 0 must findings, 0 should findings and
two nits (`WR30-1` and `WR30-2`). Because no must finding remained across rounds 29 and 30, agent A dropped the WIP
labels across the twelve batch pages, the three headers and `docs/README.md`, and listed the two round-30 nits for
the owner without applying them. On 2026-12-13 the owner reviewed the specification, confirmed every default
of section 5 as written ([owner decisions](../../docs/owner-decisions-2026-12-13.md)), left `WR30-1` and `WR30-2`
unapplied and directed updating the status lines, merging to `main` and writing the next-session brief
for step 3 (`libkcbs-core`).

## Design advice weighed

Mythos, a separate model session (`session_01Afh4hZdU2THbfD4cfDmSsy`), was consulted on the live semantics of the
library. The briefing and the verbatim reply are `docs/consult/mythos-briefing-2026-12-11-upstream-abi.md` and
`docs/consult/mythos-upstream-abi-reply-2026-12-11.md`.

Taken: a single-threaded library with lazy finality (push marks groups final, poll assembles them), no callbacks and
no global state, the event lifetime, memory limits with a counted limit; both the horizon and host-driven finality,
with W = 4 as the horizon equivalent of D = 4 s; a named at-flush mode; the parity invariant; late conflicts as events,
never retracted, with tombstones and an unclassified class; confirmation of counters before they move the horizon;
packet-level pooling as normative; a config struct that starts with its size, rejected flag bits, ignored unknown event
types, and the rule bits on every unit event; the conditions on `kcbs_push_unit`; no clock in the library; the
complete event order; the conservation identity; unsigned counter comparison; resync after backward records.

Changed or left:

- the epoch threshold is 512, not 16, because of the backward steps that R1 found in every dump;
- unconfirmed counters wait in the normal pool under the limit of held groups, not in a separate side pool, and no
  "unconfirmed outlier" is counted;
- `kcbsd` applies its stall deadline on the host clock in real-time mode only, not from receive times, so that replay
  has no deadline at all;
- `kcbs_end_source()` leaves the window's unassigned records unassigned and uncounted, where the reply counted them as
  lost;
- `kcbsd` has no unit-level merge, where the reply kept unit merge in the daemon;
- per-source attribution is defined without an order: a source counts for `n_sources` and `units_contributed` when it
  offered any pooled packet at the coordinate, copies included, where the reply offered the lowest source id or no
  comparison;
- the live call-script vectors are not written yet;
- the advice to check the batch vectors under permutation of their sources is not a rule of the vectors: the batch
  result depends on the order of the sources for the container error reported and for the source index of a truncated
  tail (`L1-FORMAT.md` section 3), so a test passes the sources in the stored order, and a check under permutation of
  the other fields is left to the live call scripts.

The owner decides on each ([`README.md`](README.md) section 5.1, items 3, 4, 11, 15 and 16).

A design panel (`wf_2e2023e9-ced`) wrote the rules on closed counters, groups handed out a second time and the old band,
for the round-3 findings IN2-1, IN3-1, IN3-2, IN3-6 and WR3-1. Three designers each revised `KCBS-ABI.md` section 4 from
one angle (fewest changes, widest cover of lags and losses of reception, smallest state) and checked the revision with a
simulation of their own. A judge then wrote its own model of the round-3 rules and of the three revisions, ran the same
scenarios (restarts with lagging receivers, losses of reception, backward steps, flushes, at-flush batches, small and
large E) and a random check of invariant 2 and of conservation, and chose one revision with parts of the other two. In
the judge's model the round-3 rules lost 516 groups after a loss of reception of 5 to 60 s that ended at the band's
first counter, and up to 40 groups lost and 49 handed out a second time after a restart that lands ahead of H; the
chosen rules lost none and handed out none a second time in those scenarios, every remaining loss stayed within the
bound the page now states, and invariant 2 held in 231 of 231 random runs where its conditions held (the round-3
invariant failed in 26 of 302). The models are files of agent A's scratch folder, not part of the spec.

Taken: `kcbs_flush()` in horizon mode first does `kcbs_finalize_through(ctx, H)`; a push after `kcbs_flush()` in
at-flush mode returns `KCBS_E_STATE`; the old band of 2L counters (L = E / 2) that loses a counter for each counter H
moves and is also set by a move of H ahead by more than E (more than L since round 5); the closed range of rule 1 and
the epoch test ending at 2^31; the band test made before the step that moves H; the bounds for confirmed false counters;
E of at least twice the largest lag; and the condition on GROUP events in invariant 2. Left: a stats counter of
tombstones dropped while no other rule closes their counter (a header change for a count of risk, not of events); one
closing counter in place of rules 1 and 2, with a flush that closes up to W ahead of H; a band aged by each
source's record count; and a band of E / 4, which holds back half the lag. Item 23 of [`README.md`](README.md)
section 5.1 offers the first as option (d). Option (a), a band of G groups, covers the third and the fourth: a band
of E / 4 is G = 128 at the default E, and the record-count ageing makes the same trade in another form. The single
closing counter is not offered: it rewrites sections 4, 4.3, 4.5 and 4.6 for a gain of up to W groups in one case.

The verifier that simulated `KCBS-ABI.md` section 4 in round 5 tested three rule changes in its own model; with them,
none of its runs showed a new violation of a bound that the page states. All three were taken: `epoch_backward` is at
least twice `horizon_groups`, so that L is at least W (`KCBS-ABI.md` section 2); an epoch keeps the tombstones of the
counters less than W behind the new H (section 4.4); and a move of H makes final every held group that it leaves
more than 2^31 behind (section 4.3). The bounds that its runs broke are now stated as text
fixes (SIM5-1, SIM5-2 and SIM5-5).

In round 6 the simulation verifier and the interfaces verifier offered more changes. Taken: an epoch keeps only the
tombstones of the counters less than W behind the new H that were ahead of H_old (SIM6-3, tested in the simulation
verifier's model, where it kept every bound and lost one group fewer in 6 runs); and B in the order of `KCBS-ABI.md`
section 7.2 comes from the H before the call moved it (SIM6-4 and IN6-1). Left: an `epoch_backward` of at
least 4 (SIM6-2), since section 4.4 now states the false-counter bounds from the first counter that the true count
confirms after the band, which holds at L = 1 too; and kept tombstones that do not count toward T, or a lower limit on
`tombstone_groups` (SIM5-4), since section 4 then stated the one case with an EPOCH event between two GROUP events,
which needs an epoch that steps back by nearly 2^31 counters and a small T (the batch of round 10 adds the false counter
as a second case, which does not depend on T).

In round 7 the simulation verifier offered text for its five must findings and tested it in its model, where no bound
broke; the page takes that text, reworded in places. For SIM7-6 it also named rule changes that it did not try: keep the
previous band until its p reaches 2L, so that at most two bands are kept; start the band one counter further back; or
option (b) of item 23 of `README.md`. None is taken: the page narrows the claim, and item 23 keeps options (a) to (d).
The page states no loss bound for several receivers; in the verifier's runs none lost more than E + L groups. Taken from
the interfaces verifier: the limit of held groups makes final the held group that comes first in the order of
`KCBS-ABI.md` section 7.2, and the group being added is not a candidate (IN7-4). For the events of a call that sets H
for the first time, B in the order of section 7.2 comes from the H that the call sets, not 0 as IN6-1 proposed, so that
the groups behind the first H come out oldest first (WR7-5); the limit of held groups chooses before step 4 of the push
sets H, and so takes B = 0 while H is unset (section 4.6). Left from the L1 verifier: limiting "skip it" of item 7 to
`tombstone_groups` 0, or skipping a group whose counter was written in the last N groups (L17-3); the G.192 writer keeps
comparing each group with the one written just before it, and item 7 names comparing with the counter furthest ahead as
the alternative.

In round 8 the simulation verifier tested a narrower scope for the lag claims in its model, in which no violation
remained: after the new count first moves H, no receiver sends a group of the old count L or more counters ahead
of H_old. The page takes it as the third lag condition, and adds, untested, a case outside that scope: after a restart
that sets no band, a group of the old count that is ahead of H but fewer than L counters ahead of H_old also moves H
back (the verifier's case (b) had such a group L or more counters ahead). The verifier named two rule changes that it
did not try: a band whose top reaches the furthest counter held or final ahead of H_old, or an epoch that keeps the
tombstones of the counters ahead of H_old; neither is taken. For SIM8-3 it also offered to count the groups that one
call makes final in the order of `KCBS-ABI.md` section 7.2 for the tombstones; the page keeps the order of finality and
says where the two differ (section 5.2). Taken from the interfaces verifier: the offers of a push go in the order of the
records, oldest first, and within a record by packet position (IN8-1), since the limit now acts at each offer.

In round 9 the simulation verifier proposed, for SIM9-3, that the last group of the old count be fewer than L counters
behind H_old, and tested a narrower scope in its model, in which the old count had moved H. The page takes a condition
between the two: the last group of the old count is not behind H_old (condition 4 of `KCBS-ABI.md` section 4.4). With
that group m counters behind H_old, a restart d counters ahead (d at most L, so no band) and a lag of g groups
(g below L), the lagging receiver sends that group m + d + g - 1 counters behind the new H, which can be more than E
once m is 3 or more (4 or more for an odd E, since L is E / 2 rounded down); so fewer than L behind does not suffice. No
model tested this condition. For SIM9-4 the page adds, also untested, that a call of `kcbs_flush()` or
`kcbs_finalize_through()` while H is unset makes the new count's pooled groups final in the same way (condition 5).
Rounds 7, 8 and 9 each found cases outside the lag claims as they stood. Option (b) of item 23 of `README.md` replaces
the band by one bit per source slot; it stays the owner's choice, and no model has tested it. SIM9-8 and IN9-3 proposed
different wording for the false counter in the host rule of section 4: the page takes the simulation verifier's reading,
that the second GROUP event at f is that of a group handed out a second time and a second case with an EPOCH event
between, with the interfaces verifier's naming of the two groups. For SIM8-4 the page takes the interfaces verifier's
wording, which says the same as the simulation verifier's.

In round 10 the simulation verifier tested its fixes for SIM10-1 and SIM10-2 in its model, where they left no violation
in any battery; the page takes them as conditions 5 and 2 of `KCBS-ABI.md` section 4.4. The writer adds, untested,
condition 6, on false counters, from its own reading of why the conditions suffice. After the push in which the new
count first moves H, a receiver that lags g groups sends the old count's group o - k (k of 0 or more), where o is the
last counter of the old count, when the first receiver is g - k - 1 groups into the new count. While only the new count
moves H, H is then at most n + g - k - 1, where n is the first counter of the new count, so the group is at
most n - o + g - 1 counters behind H. Without a band, n is at most H_old + L and o is at least H_old (condition 4), so
that is below 2L; with a band, the group stays at or after the band's first counter, H_old - L + p, where p is the
number of counters H has moved since the band was set (`KCBS-ABI.md` section 4.4), since p is at most g - k - 1 and g is
below L, and condition 3 bounds it from above. A false counter that moves H ahead within the lag breaks the first step,
so condition 6 excludes it. The sketch is the writer's and is not tested as such. Taken from the interfaces verifier: t
and the limit-of-1 bullet count from the carrier (IN10-1). Taken from the writing verifier: item 23 of `README.md`
points to the numbered conditions instead of restating them (WR10-3).

In round 11 the simulation verifier found two more cases that the six lag conditions let through (SIM11-1 and SIM11-2)
and checked that each of the six is needed. Since rounds 7 to 11 had each found such cases, a design
workflow (`wf_55ce7a7c-54d`) sought a set of conditions with a proof. Three designers each wrote conditions, the claims
they support and a proof, from one angle: breaks (restarts and false counters) more than the largest lag apart, seeded
with agent A's reading that the receivers then send at most two counts at once; a fresh derivation with no seed; and the
stream of groups that each receiver sends. An attacker of each design wrote the design's conditions as a scope predicate
in a copy of the round-11 simulation verifier's model, ran between about 76,000 and 188,000 runs, tested whether each
condition is needed and attacked the proof. All three designs were broken. The fresh design measured a receiver's lag
against the first copy of the same record, so that a receiver whose delay drops, or a switch from receivers with long
delays to one with a short delay, sends records far behind H (up to 189 moves of H back to the old count). The
receiver-streams design ordered each count only against the count two after it, so that four counts, the middle two each
received by one receiver only, let the first count move H back 12 times. The break-window design missed a restart that
comes within the largest lag before the context's first push (2 moves back with a lag of 4 groups). The attacker of the
fresh design also found that a reading of the design's condition on false counters let a lagging receiver confirm a
false counter a few groups into a new count (58 violations in a random battery), and that the round-11 model did not
count false counters confirmed by condition 4 of `KCBS-ABI.md` section 4.2; with that fixed, the six conditions
let 47 violations through in 65,081 runs in their scope.

A judge took the break-window design, whose one class of violation (738 of the 3,318 runs of its attacker's sweep) the
attacker's fix closes with a proof step, and applied that fix and four more: the context's first push comes more than
the largest lag after the last restart at or before it (the second part of condition 2); a restart whose new count never
moves H or starts an epoch needs only that H was set; at a false counter the bound is measured from the group that the
broadcast sends at the time of the push, which settles ties; the bound at a restart is fewer than L counters, which is
what the proof uses, while the bound at a false counter stays L - 1 less the largest lag; and five sentences of the
proof were corrected. From the other designs it took the wording that a push which moves H by L or fewer counters sets
no band, the summary of condition 3 as H set, not ahead of the broadcast and less than about L counters behind it, the
one-group delay of rule C stated in the text, and a restart counted whether or not a receiver gets it. Its rerun with
the final conditions, in a copy of the attacker's model, found 0 violations in about 71,900 runs in scope out of
about 137,000; 17,910 of all its runs, 9,492 of them in scope, and the 8,000 runs of a battery added for that placed the
first push near a restart. Each condition, and each part of condition 3, dropped alone, let violations through. The
break-window attacker's sweep k6 found the bound at a false counter exact in its model: with (W, E, largest lag)
of (10, 40, 3), (4, 16, 1), (10, 20, 2), (4, 512, 2) and (4, 512, 1), s of L - 1 less the largest lag, measured as the
attacker did, gave a group handed out a second time with an EPOCH event between, and s of L - 2 less the largest lag
gave none. The judge's form measures s from the group that the broadcast sends at the time of the push, which is one
counter stricter when the first receiver carries the false counter. The round-12 simulation verifier found no violation
within 2 counters of the bound in its runs (SIM12-5), and the round-13 simulation verifier found the bound tight in its
model. The page takes the judge's text, reworded in places: `KCBS-ABI.md` section 4.4 names three lag conditions in
place of six, the host rule of section 4 is unchanged, and item 23 of `README.md` restates the conditions in short. The
condition numbers in the paragraphs on rounds 8, 9 and 10 above, and in the round-11 text of section "Verification of
the spec batch", are those of the page then, and the proof below replaces the round-10 sketch. No design changes a rule
of the page.

The proof, from the judge's text, with symbols renamed so that none has two meanings within the proof. Agent A rewrote
step S6 (A) in round 13 from the derivation in finding SIM12-1 and changed it in round 14 to read H before the time of
the restart (SIM12-1, IN13-1), and in round 15 its reason that no push between b and tau starts an epoch, from the
derivation in finding SIM14-3; that step is not the judge's text, and no model tested it as a proof step, only the
condition that it uses. After round 23 agent A restated the host rule by groups of the broadcast
(`KCBS-ABI.md` section 4); after round 24 it added a second exception, and after round 25 it extended that exception to
a false counter, confirmed or not. In S6 below, the first case of the host rule is its first exception. The second case,
the carrier and the true group at f, holds two different groups of the broadcast, which the host rule allows. The end
of S6 names the second exception: the carrier of a false counter, confirmed or not, handed out at f on both sides of an
epoch (SIM24-1, SIM25-2). Times are in groups of 1.2 s on the broadcast's clock, moved by the shortest delay of any
push; the broadcast sends group i at time i, and k(i) is its counter, so that within one count k(j) - k(i) = j - i. M is
the largest lag in whole groups, and t0 the time of the context's first push. A restart has b, the index and time of the
first group of the new count; o = k(b - 1), the last counter of the old count; H_b, H before time b (after every push
whose time is before b); tau, its push, at a time of b or later; and c*, the counter that tau confirms. A false counter
f has t_f, the time of its push; g_n, the group that the broadcast sends at t_f; and s = k(g_n) - H_old. For a restart
or a false counter, H_old is H before its push (tau, or the push at t_f), and p is the number of counters H has moved
since that push. A false counter's escape is the first later push in which a counter of the true count moves H or starts
an epoch. Counter differences are taken mod 2^32 (`KCBS-ABI.md` section 3.4), and L, which is E / 2 rounded down, is at
least W. The proof uses these rules of the page: H moves only when a push confirms a counter ahead of it (section 4.3);
a push starts an epoch only when it confirms a counter more than E and at most 2^31 behind H, and it confirms no counter
in the band (sections 4.2 and 4.4); counters W to 2^31 behind H are closed (rule 1 of section 4), and a packet for a
closed counter is late, not pooled (section 5.1); an epoch makes every held group final before its EPOCH event and drops
every tombstone except those less than W behind its counter and ahead of H_old; and the band is the 2L - p counters
from H_old - L + p, less those less than W behind H, kept until p reaches 2L or a new band is set.

- P (timing): a receiver whose lag is at most M pushes phase q of group i at time i + q/3 plus its lag, and rule C
  offers phases 1 and 2 of group i at that receiver's push of the phase-0 record of group i + 1, at i + 1 plus its lag.
  So every offer of group i comes between times i and i + 1 + M, and a push at time z offers only groups z - 1 - M to z.
- S0 (opening, condition 2): for the last restart b' at or before t0, t0 is more than b' + M, so no push offers a count
  that ended before b'.
- S1 (two counts, condition 2): the last copy of a break's old count comes by b + M, before the next break, so after b
  only the old count (until b + M) and the new count are offered.
- S2 (between breaks): when H is a counter of the count being sent and not ahead of the broadcast, a true copy at time z
  has a counter of at least k(z - 1 - M), which is at least H - M - 1 and so at least H - L (condition 1). It starts no
  epoch and moves H only forward in that count. Only a restart (until its push) and a false counter (until the true
  count passes f or escapes) leave this state, and condition 3 asks that each break find H set and
  in it: o at least H_old at a restart, s at least 0 at a false counter.
- S3 (the lag paragraph of section 4.4): take a restart b with push tau. Until b + M, H moves only through counters of
  the new count: earlier counts are not offered (S0, S1), no false counter comes within M of b (condition 2), and the
  old count moves nothing (cases (a) and (b) below). So at a push at time z, p is at most z - b, which is at most M and
  below L: no new band is set, the band of tau is kept, and a copy of the new count is at most M + 1 behind H, which
  starts no epoch. A copy of old group g at a time z of tau or later has counter x = o - (b - 1 - g),
  and (b - 1 - g) + p is at most z - 1 - g, which is at most M. (a) When tau sets a band, x - (H_old - L + p) is at
  least (o - H_old) + L - M, which is above 0, and x - H_old is at most o - H_old, which is below L (condition 3),
  so x is in the band, which is closed and confirms nothing, or less than W behind H. (b) When tau sets
  no band, c* - H_old is at most L, and condition 3 puts H_old at or behind o, o at or behind c*, and c* at or behind H,
  so H - x is from 0 to (c* - H_old) + (b - 1 - g) + p, which is at most L + M, below 2L and so at most E. Either way x
  neither moves H nor starts an epoch.
- S4 (item 23 of `README.md`): after tau the old count moves nothing (S3) and earlier counts are not offered (S0, S1),
  so no receiver moves H back to the count before the last restart. The push tau itself, and the escape after a false
  counter, can be a lagging receiver's push, which the claim allows. A restart with no push never moves H to its new
  count.
- S5 (false counter): groups pooled at or before t_f have an index of g_n or less. A later copy of one of them has an
  index of g_n - 1 - M or more and lies in the count of g_n (condition 2); its counter is
  from H_old + s - M - 1 to H_old + s, inside H_old - L to H_old + L - 1, since s is from 0 to L - 2 - M. Every true
  copy after t_f is H_old - M - 1 or more. When f is at most L ahead, it sets no band, and every true copy is at
  most L + M + 1 behind f, which is at most 2L and so at most E: no epoch. When f is more than L ahead, or more than E
  behind (an epoch), f sets the band around H_old, and H stays at f until the escape. The escape's counter is outside
  the band and not below it, so it is H_old + L or more, and its group index is at least g_n + L - s, which is
  more than g_n + 1 + M. So every later copy of a group pooled by t_f comes before the escape, while the band is kept,
  and is in the band or less than W behind f; the second happens only when f is at most L + W - 2 ahead, and then no
  epoch follows. When f is W to E behind, or less than W behind, it moves nothing.
- S6 (the host rule of section 4): let a group with index g and counter x be handed out a second time with the EPOCH
  event of a push at t_e between its two GROUP events. It was pooled by t_e and again after it, by g + 1 + M (P).
  By S2 to S5 the epoch is one of three kinds. (A) The push tau of a restart: a copy of the old count after tau is in
  the band and more than L ahead of H, since H_old - c* is more than E, so it is closed. A group of the new count pooled
  before tau, at a time z, has an index of at most that of the group that tau confirms plus M (P), so its counter is
  at most c* + M, which is at most H_old - E - 1 + M and so at most o - E - 1 + M. H at the push that pools the group,
  whose time is b or later, is at least H_b, since that push comes after every push whose time is before b and
  between b and tau no push starts an epoch, and condition 3 puts H_b at least o - (E - W + 1 - M).
  So the counter is W or more behind H at that push and closed by rule 1, unless the step back is nearly 2^31 and the
  counter is ahead of H; after the epoch rule 1 closes all of those but the ones less than W behind c*, whose
  tombstones the epoch keeps: the first case of the host rule. No push between b and tau starts an epoch: a false
  counter f confirmed there that would start one sets H more than E behind its H_old, which is at o or behind it,
  since H_b is (condition 3) and between b and that push only the old count moves H. H stays at f until the escape,
  which is tau, so at tau, where H_old is f, the old count's last group is neither at H_old nor less than L ahead of
  it, and condition 3 fails. This takes one false counter between b and tau; the proof does not treat two or more.
  (B) The push of a false counter more than E behind H_old: a group pooled by t_f with later copies has an index
  of g_n or less, and each later copy is in the band and, with f more than E behind, not less than W behind H (S5),
  so it is late. (C) An escape that starts an epoch: a group with an index of g_n or less has no copy after the
  escape (S5). A group with a larger index was not pooled before the escape, since its counter was in the band,
  or H_old + L or more and W to 2^31 behind f, so closed. A counter less than W behind f is more than E - W counters
  after the escape's counter, and E - W is at least L, which is at least M + 1, so its group is first sent after the
  escape. What remains is the carrier and the true group at f: the second case of the host rule.
  A false counter that no push confirms moves nothing, but its carrier's records are pooled at f, so the carrier and
  the true group f can also be handed out on either side of one of these epochs; case 2 of the host rule
  names it too (SIM12-2). The argument of (A) takes a copy's counter from its group's place in the broadcast, which
  does not hold for f. So a record of the carrier that reads f and comes again after an epoch of any kind can find
  counter f not closed and give the carrier a second hand-out at f with the EPOCH event between, whether or not a
  push then confirms f: the second exception of the host rule (SIM24-1, SIM25-2). The proof bounds neither case
  further.

The judge named these limits, which stay open. Step P fails when a rule-C window spans records that a host dropped
without a gap in `seq`, across a backward step of the source, or across a restart inside the drop when the new count
happens to reach the counter after the one before the drop; `KCBS-ABI.md` section 4.4 now says that the lag conditions
make no claim there. No model tests it; its damage would be a second hand-out or mixed data, not a move of H. The
conditions are about the broadcast, which a host cannot check as it runs: restart times and the old count's last group
come from the broadcaster's log, or afterwards from a recording's counters, the largest lag must be bounded in advance,
and the parts on false counters can only be judged as a likelihood. The judge read the backward steps of the bundled
dumps as restarts of the broadcast; in round 12 the L1 verifier showed, and the interfaces verifier found the dumps to
support, that each is the source delivering the start of its recording again, which in the page's terms is a lag of up
to 248.3 groups, a largest lag of 249 (`KCBS-ABI.md` section 4.4 now says so). The attacker of the fresh design
ran 700 runs of repeats as restarts and found no group handed out a second time with an EPOCH event between and one move
back to byte-identical data. The judge found the bound at a false counter one counter stricter than needed when the
first receiver, the fastest, carries the false counter; an exact form exists and was not taken, for brevity, and
at E = 4 or 5 (L = 2) almost no false counter is in scope. The models cover 1 to 4 receivers, mostly E of 2 to 64,
with E = 512 and lags near L in 1,500 runs and the constructed sweeps, host calls only near restarts and changing lags
only in two generators; they checked no loss bound, and the checker's sorting of the two cases of the host rule decides
what counts as a violation. Old-count data that a lagging receiver sends at H or less than W behind it after a restart
is pooled with the new count's groups at those counters, which the claims do not address. A band set by a move of
more than L after a loss of reception by every receiver is limited by no lag condition; `KCBS-ABI.md` section 4.4 states
what it costs (SIM14-1): a bound of about d + E groups that follows from the rules, and smaller bounds that the
verifiers' batteries support and no proof covers (SIM16-2, IN16-1, SIM17-2). Both count from the first counter of the
new count that a push confirms, or would confirm but for the band (SIM17-2, IN18-1). The smaller bounds hold only when a
push confirms a counter of the new count whenever it is outside the band and more than E behind H (SIM17-2, round 18).
The proof is by hand and relies on the page's list of false-counter outcomes for the counters t and u of `KCBS-ABI.md`
section 4.4, which earlier rounds found wrong more than once.

In round 12 the simulation verifier found a case inside the three conditions (SIM12-1): with H stale at the time of a
restart whose push starts an epoch, a group of the new count was held and made final before that push and handed out
a second time with the EPOCH event between; step S6 (A) of the judge's proof had taken H at the time of pooling to be
near H_old. The verifier derived and tested a further part of condition 3, the old count's last group at H or ahead of
it by at most E - W + 1 counters less the largest lag at the time of the restart, under which no such case remained
in 19,978 runs in scope of its model. The page takes it, and step S6 (A) above now uses it. The verifier also found that
case 2 of the host rule must cover false counters that no push confirms (SIM12-2, 4 runs), which the page takes without
a further proof, and that README item 23 and this file said "before it" where condition 2 says "at or before
it" (SIM12-3). Taken from the interfaces verifier: section 3.3 of `KCBS-ABI.md` limits the safety of rule C to one
count (IN12-2); `KCBSD-CLI.md` section 3.3 decides by the first counter that the second input confirms (IN12-1); the
terms list defines a count and a restart (IN12-7); and the page says that neither the library nor a host checks the
conditions (IN12-6). Taken from the L1 verifier: the repeats of the bundled dumps are late as duplicates or as
new (L112-2). Taken from the writing verifier: section 4 names the host rule (WR12-3), and E is at least twice the
largest lag plus 2 groups (WR12-5). The models are files of the verifiers' and agent A's scratch folders, not part of
the spec.

In round 13 the interfaces and simulation verifiers each found, in their own models, that the new part of
condition 3 failed as worded (SIM12-1, carried, and IN13-1). It read H at the time of the restart, and the terms list
counted in that H the pushes at that time. When a lagging receiver's push at time b came after the push that pooled the
first receiver's copy of the new count, H at time b met the bound while the copy had been pooled against the stale H:
the SIM12-1 case and a case at E = 512 were in scope again and broke the host rule (17 of 6,639 runs in scope of a
battery of ties, and 4 of 526 at E = 512). A restart whose own push comes at time b, the usual case with one receiver,
failed the new part although nothing was lost. Both verifiers tested H before the time of the restart, from the pushes
whose time is before it: no violation in the interfaces verifier's batteries of 4,000 and 6,000 runs, or in the
simulation verifier's batteries of more than 90,000 runs. The page takes that reading, and step S6 (A) above uses it.
The simulation verifier also found each condition, the new part and the bound at a false counter needed, and the bound
at a false counter tight. It found the new part one counter stricter than its model needs (SIM13-1): 1 counter past the
bound gave no violation in 1,368 runs, and 2 counters past it gave 79 violations of the kind
that SIM12-1 found and 58 of the host rule in 1,003 runs. The page keeps the bound, which step S6 (A) uses. Taken from
the interfaces verifier: the loss bound of the flush bullet includes f when f is behind the carrier (IN13-2), and
section 3.3 limits the safety of rule C to a source that delivers one count in broadcast order (IN13-3, and IN12-2 as
carried by the L1 verifier). Taken from the L1 verifier: `L1-FORMAT.md` section 2.5 no longer calls the repeats
byte-identical or without effect (L113-1), and the late class "new" of the repeats names its cause (L112-2). Taken from
all four: the step back of the broadcast that no push detects is one of E or fewer
counters (WR13-1, IN13-4, L113-2, SIM13-4), and E is sized from the largest lag with a source's repeats
included (IN13-5, L113-3, SIM13-2, WR13-4). Taken from the simulation and writing verifiers: the rule-C sentence of
section 4.4 no longer calls a step of one a restart (SIM13-3, WR13-2).

In round 14 the simulation verifier found no group handed out a second time with an EPOCH event between outside the two
cases of the host rule in 28,779 runs in scope of its model, out of 45,100, and the interfaces verifier found none in
batteries of 6,000, 20,000 and 8,000 runs, 5,388, 9,347 and 6,462 of them in scope. The simulation verifier found that
dropping any part of the conditions except "H was set" let violations in, and the new part of condition 3 again one
counter stricter than its model needs: 1 counter past the bound admitted 2,203 more runs with
no violation, and 2 counters past it a violation. It found one run in scope that item 23 of `README.md`
misstated (SIM14-1): after every receiver lost reception before a restart, a band set by a move of H around the stale H
held the new count, no push detected the restart, and the new count lost 942 groups with H 700 counters behind the old
count's last group. The page then stated that case and its cost, in the verifier's words in part, with a bound of
about E + 2L groups for that loss that agent A had derived and no model had tested. It also found that the reason
step S6 (A) gave for no epoch between b and tau was false when the new count had passed H unseen (SIM14-3); the step now
gives the push part of condition 3 as the reason, for one false counter. Taken from the interfaces verifier:
condition 3's clauses name breaks (IN14-4). Taken from the L1 verifier: the counting point of the repeats (L114-2) and
their lateness with the defaults, W included (L114-3). Taken from the interfaces, L1 and writing verifiers: every packet
that is good in both copies of a repeat is equal (IN14-1, L114-1, WR14-1), and the wording of `KCBSD-CLI.md`
section 3.3 (IN14-2, L114-4, WR14-4). Taken from the simulation verifier: the last paragraph of section 4.4 covers a
first confirmed counter ahead of H and packets in a band (SIM14-2), the page's summary of step S6 (A) adds that no push
between the restart and its push starts an epoch (SIM14-4), and the flush bullet names the general cost of a
flush (SIM14-5).

In round 15 the simulation verifier ran 30,000 runs at small W and E, 600 at the defaults, a sweep of 6,968 band runs
at E = 64 and 400 random band runs at the defaults with a third receiver, and found no violation of the host rule, of
conservation or of invariant 2 in any run in scope. The bound of about E + 2L groups for the loss in a band set by a
move of H held in every run: the worst was 1,026 groups at the defaults, E + 2L + 2, and the interfaces verifier's worst
was 1,025. Two steps of the text were false. Let d be the number of counters from the H that the move left to the old
count's last group. The page had said that with d more than E + L the new count leaves the band more than E behind H and
starts an epoch. While a lagging receiver's copies of the old count still move H, it can leave the band E or fewer
behind H and start no epoch; it then loses at most about E groups plus the largest lag (SIM15-1). The bound
of E + 1 groups from the first counter of the new count that a push confirms fails when those copies move H after that
push, with or without a band (SIM15-2, IN15-1). The page now states both, in the verifiers' words in part. It also
states that a move before the restart sets such a band, when the copy that ends a loss of reception by every receiver
comes less than 2L groups before it; that is agent A's own reading, which no model has tested. The simulation verifier
found 847 runs out of 20,000 with an epoch between b and tau, all out of scope, 17 of them only by the false counters'
own part of condition 3, so the page's sentence on such epochs now names that part (SIM15-3); the proof still treats one
false counter. Taken from the interfaces and simulation verifiers: data after a flush is late while its tombstone is
kept (IN15-5, SIM15-4). Taken from the writing verifier: the summary of condition 3 reads H at the push of the break, so
that it puts the band case in scope as the page does (WR15-1). Taken from the L1 and interfaces verifiers:
`KCBSD-CLI.md` section 3.3 states the epoch condition by the first input's span and the second input's earlier start,
and names the counters behind the horizon (IN15-4, L115-1). Taken from the interfaces verifier: a new count starts no
epoch while it is in a band, and the bound of about E + 2L groups is reached with d near E + L (IN15-2); the case is a
loss of the old count's last groups (IN15-3). Taken from the L1 and writing verifiers: `L1-FORMAT.md` section 2.5 counts
the start and end of each repeat by the counters read from phase-0 records (L115-2), and names the counter
whose phase-1 and phase-2 records come again just before the step back (WR15-6).

In round 16 the simulation verifier ran 24,300 random runs, 16,831 of them in
scope, 9,300 runs of a band battery and 3,133 runs of a battery with the copy that sets the band after the restart. The
interfaces verifier ran batteries of 8,000, 8,000 and 6,000 runs, 6,232, 6,202 and 3,954 of them in scope. Neither found
a violation of the host rule in scope. In the simulation verifier's runs, conservation held in every run, and
invariant 2 in all 2,134 runs where it applies. Both tested agent A's reading of a band set before the restart: the
simulation verifier in 7,680 runs at E = 64 and 240 at the defaults, the interfaces verifier in 546 runs
at the defaults and 1,200 at E = 64. That reading held: with d more than E + L the new count started an epoch at the
band's end and lost at most 2L groups, and otherwise it lost at most about d + L groups. The bound of
about E + 2L groups failed when the copy that sets the band comes after the restart. The copies of the new count that
come before that copy are late against the stale H, so the new count can be up to the largest lag behind the band's
first counter when the band is set (SIM16-2, IN16-1). No run of either verifier lost more than about E + 2L groups plus
the largest lag, or more than about d + L groups plus the largest lag with d measured to the furthest counter of the old
count that H reaches (SIM16-1); the worst was 1,277 groups at the defaults with a largest lag of 255 groups. The page
now states those bounds, in the verifiers' words in part; they are tested, not proven. A lagging receiver's copy behind
a band's first counter can start the epoch whatever d is, and the new count then loses about as many groups as that
receiver lags (SIM15-1, carried). A band lasts until H is 2L counters past the copy that set it, which can take
more than 2L groups while H stays (SIM16-3). The page also makes two statements that agent A derived and that no model
had tested in that form. With the copy that sets the band after the restart, an epoch at the band's end fails
condition 3; the round-15 simulation verifier's band sweep at E = 64 agrees with it (all 2,239 epochs at a band's end
out of scope by condition 3). Without a band, the lagging receiver's copies of the old count that move H after the push
of the first confirmed counter move it by at most about L counters plus the largest lag, so the new count loses up to
about E + L groups plus the largest lag from that counter on (SIM15-2, WR16-1). Counted over every counter of the new
count (IN17-3), the bound of E + 1 groups plus the largest lag that the interfaces and simulation verifiers proposed
needs the lagging receiver to have every group of the old count that the first receiver lost. Taken from the simulation
verifier: the summary of condition 3 subtracts the largest lag (SIM16-4), and the paragraph after it asks that H was set
before the restart (SIM16-5). Taken from the interfaces, L1 and writing verifiers: `KCBSD-CLI.md` section 3.3 covers a
second input that starts later (IN16-3, L116-1, WR16-7). Taken from the interfaces verifier: the flush bullet names
`kcbs_flush()` (IN16-2). Taken from the writing verifier: the band text is split by case (WR16-3), the page names a
forward step of H in one way (WR16-6), and the rewraps keep values, standard numbers and id lists on one line (WR16-2).

In round 17 the simulation verifier ran a band battery of 10,000 runs at E = 64, 5,089 of them in scope, a battery
of 6,000 runs with the copy that sets the band after the restart, 894 in scope, two batteries of 400 runs at the
defaults and a general battery of 6,400 runs. The interfaces verifier ran 12,000 random runs, 8,437 of them in scope,
two band batteries of 8,000 runs at E = 32 and 64, and band runs at the defaults. Neither found a violation of the host
rule in scope. Conservation held in every run of both, and invariant 2 in all 817 and 720 runs where it applies. Both
tested agent A's two derived statements, and both held. No epoch at the band's end with the copy that sets the band
after the restart was in scope; the interfaces verifier found 1,164 such epochs at E = 32 and 64 and 43 at the defaults,
all out of scope by condition 3. Without a band, no run lost more than about E + L groups plus the largest lag from the
first confirmed counter, and runs of both verifiers came within 1 group of it, the simulation verifier's with records of
the old count that confirm no counter. The bounds remain tested, not proven. Taken from the simulation verifier: the
first case is stated by when the broadcast sent the group of the copy that sets the band (SIM17-1). The bounds of a band
set by a move of H count from the first counter of the new count that a push confirms, and the groups before it whose
records confirm no counter can be lost as well (SIM17-2); round 18 found that this was not enough. A run of records that
confirm no counter can also bring the new count into the band of its epoch (SIM17-3). A band set by the push of a
forward restart or of a confirmed false counter holds a new count in the same way, and the losses in its runs stayed
within the same bounds (SIM17-4). Taken from the simulation and interfaces verifiers: the examples with d = 768 give the
bound and the largest loss in the verifiers' runs, 1,032 and 1,277 groups, since the loss also depends on the new
count's first counter (SIM17-5, IN17-1). Taken from the interfaces verifier: option (a) of item 23 says what it leaves
of the band set by a move of H (IN17-2), and the last paragraph of section 4.4 says that its bounds count every counter
of the new count, whether or not a receiver got its group (IN17-3). Counted only over the groups that a receiver got,
the interfaces verifier's runs stayed within about E + 1 groups plus the largest lag. Taken from the L1 verifier:
`KCBSD-CLI.md` section 3.3 puts n + x = 1 at the horizon (L117-1) and states the counters where the second input is
pooled by where the first input left no final group (L117-2). Section 5.2 of `KCBS-ABI.md` names late new and late
unclassified packets as a second cause of a difference from the batch result (L117-3). Taken from the writing verifier:
the pages say that the bounds come from simulations (WR17-1), wording in section 4.4 and item 23 (WR17-2, WR17-3), and
the rewraps keep values after a code span or a verb, product names with their version and name lists on one
line (WR17-5).

In round 18 the simulation verifier ran a band battery of 7,102 runs, 3,967 of them in scope, a general battery
of 43,732 runs and a battery of 4,822 runs for section 5.2. The interfaces verifier wrote a new model, reproduced
the round-17 figures and ran a random battery of 400 runs. The simulation verifier found no violation of the host rule
in its 34,706 general runs in scope: all 356 pairs of a group handed out a second time with an EPOCH event between were
the exception for a carrier and the true group f. Conservation held in every run of both, and invariant 2 in
all 11,524 and 69 runs where it applies. Where a push of the new count confirms a counter whenever the new count is
outside the band and more than E behind H, no run lost more than about d + L groups plus the largest lag,
about E + 2L groups plus the largest lag or about E + 3L groups. Where no push does, runs of both verifiers lost more.
In the interfaces verifier's runs the excess over about E + 2L groups plus the largest lag was the length of the run of
groups that confirm no counter, and the loss reached 1,764 groups at the defaults with d = 1,500. Over the simulation
verifier's runs in scope, the loss exceeded d + E by at most 1 group. The bound of about d + E groups follows from the
rules; the smaller bounds remain tested, not proven. Taken from the simulation and interfaces verifiers: section 4.4 and
item 23 state that condition and the loss of about d + E groups without it, and the last paragraph of
section 4.4 applies its count only to the bounds without a band (SIM17-2). Taken from the simulation verifier:
section 5.2 lists the contradictions of the batch result that come with no LATE event and the records lost across
`kcbs_end_source()` (SIM18-1). A run that mixes groups that every receiver loses and groups whose records confirm no
counter brings the new count into the band of its epoch like a single run (SIM18-2), and item 23 names the band of a
confirmed false counter (SIM18-3). Taken from the interfaces verifier: the loss is counted from the first counter that a
push confirms or would confirm but for the band (IN18-1). The examples give the spans of the verifiers'
runs, 1,035 and 1,280 groups, where round 17 gave the 1,032 and 1,277 groups not handed out (IN18-2). Taken from the
interfaces and L1 verifiers: `KCBSD-CLI.md` section 3.3 says when the limit of held groups makes a group final before
the second input reaches it (L117-2, L118-1). Taken from the interfaces, L1 and writing verifiers: section 5.2 names
late unclassified packets and groups handed out a second time (L117-3, L118-2, WR18-2). Taken from the writing verifier:
section 4.6 names `max_held_groups` (WR18-1), section 3.3 of `KCBSD-CLI.md` puts `--horizon-groups` after W (WR18-3),
section 4.4 names the verifiers before their figures, credits the bound of E + 1 groups to the epoch rule and splits
long sentences (WR18-4), this file is corrected in its round-16 and round-17 paragraphs and exposure
entries (WR18-5, WR18-6), and item 7 keeps "T (`tombstone_groups`) is 0" on one line (WR17-5).

In round 19 the simulation verifier ran two general batteries of 3,000 runs each, 4,254 of the 6,000 runs in scope, a
band battery of 4,000 runs, 2,680 of them in scope, a battery of 1,500 runs for the last paragraph of section 4.4 and
one of 1,431 runs after an epoch. The interfaces verifier ran a random battery of 6,600 runs, 3,595 of them in
scope, 1,471 runs of bands set by a confirmed false counter, 108 runs after an epoch, 108 cases of `KCBSD-CLI.md`
section 3.3 and a battery of 1,500 runs for section 5.2. The L1 verifier ran 3,480 two-input horizon replays. The
simulation and interfaces verifiers reproduced the spans of 1,035 and 1,280 groups. Without the condition on pushes, the
loss reached d + E + 1 groups. Where a push of the new count confirms a counter whenever the new count is outside the
band and more than E behind H, no run in scope exceeded about d + L groups plus the largest lag, about E + 2L groups
plus the largest lag or about E + 3L groups by more than 2 groups. The loss in the band of a restart's epoch was at
most 2L groups, and the run that brings the new count there had to miss J - L - 1 counters, mixed runs included. The
host rule held in the simulation verifier's 68 pairs in scope. Invariant 2 held in all 638 and 146 runs of the two
verifiers where it applies. Conservation held in every run of the simulation verifier and in all 1,500 runs of the
interfaces verifier's battery for section 5.2. Taken from the simulation, interfaces and L1 verifiers:
section 5.2 states the ways in which live output differs from the batch result through the packets that a batch run
pools and live output does not, including a late packet that differs from a packet row and one that comes before the
group at its coordinate is handed out (SIM19-1, SIM19-3, IN19-1, IN19-2, L119-1). Taken from the L1 verifier:
invariant 2 excludes flag bit 2, and section 3.3 of `KCBSD-CLI.md` says what it changes for a KCBX input (L119-2) and
names the group at the horizon that the limit of held groups can make final (L119-3). Taken from the simulation and
interfaces verifiers: item 23 says that the run must start before H has moved 2L counters since the
epoch (SIM19-4, IN19-3). Taken from the simulation verifier: d counts from the earlier move when a later band replaces
the one that holds the new count's first counter (SIM19-2). Taken from the interfaces verifier: the paragraph after an
epoch says "beyond the groups of the run" (IN19-4), and this file credits the host-rule check of round 18 to the
simulation verifier only (IN19-5). Taken from the writing verifier: the verifiers are named "of this
specification" (WR19-1), the pages say which bounds are derived (WR19-2, WR19-10) and that "about" covers the 1 group by
which the runs exceed the examples (WR19-3), long sentences are split (WR19-4, WR19-5), the band sentences use the
per-group wording of mixed runs (WR19-6), section 5.2 names the EPOCH event (WR19-7), the lines that split a value from
its unit noun are rewrapped (WR19-8), and this file's round-18 credits and exposure entries are
corrected (WR19-9, WR19-11).

In round 20 the simulation verifier ran 6,000 general runs, 2,400 runs for invariant 2, 4,500 band runs, 2,500 runs
after an epoch and 2,500 runs with an undetected restart. The interfaces verifier ran a random battery of 3,300 runs for
section 5.2, a band battery of 750 runs, 576 runs after an epoch and sweeps of bands at a d of 768 counters. The L1
verifier ran a random battery of 12,000 horizon runs and 5,568 two-input horizon replays. In the runs of all three
verifiers, every coordinate where live output differs from the batch result fell into a case that section 5.2 names. The
verifiers counted the joins of two hand-outs under two GROUP events with one counter, an effect that the page did not
yet describe (IN20-1, L120-1). Invariant 2 held in all 1,542, 362 and 4,604 runs of the three verifiers where it
applies. In the simulation verifier's runs, 271 of 613 runs with flag bit 2 differ, and no loss exceeded an "about"
bound by more than 1 group. Conservation held in all 3,300 runs of the interfaces verifier's battery, in all 12,000 runs
of the L1 verifier's battery and in every run of the simulation verifier, whose count also includes the packets of
records not assigned. Taken from the interfaces and L1 verifiers: section 5.2 says that a batch run joins the hand-outs
of one counter where one fills positions that another left empty (IN20-1, L120-1); the simulation verifier raised the
same point as a nit (SIM20-1). Taken from the interfaces and L1 verifiers: section 3.3 of `KCBSD-CLI.md` says what flag
bit 2 changes in the result and names records after an `END` record as another exception for a KCBX
input (IN20-2, IN20-3, L120-2). Taken from the simulation and L1 verifiers: the limit sentence of that section names a
held group ahead of the horizon (SIM20-2, L120-3). Taken from the simulation, L1 and writing verifiers: item 23 says
that "about" allows a group or two more without giving it as a cause (SIM20-3, L120-5, WR20-3). Taken from the writing
verifier: section 5.2 says "two or more GROUP events with one counter" (WR20-4), invariant 2 lists its
conditions (WR20-5), the lines that WR20-1 and WR20-2 named and four of the five places that WR20-6 named are
rewrapped (WR20-1, WR20-2, WR20-6), and this file's credits and exposure entries are corrected (WR20-7, WR20-8, L120-4).

In round 21 the simulation verifier ran 8,400 random runs (4,302 of its 6,400 general runs within the lag conditions)
and a band battery of 840 runs. The interfaces verifier ran 20,000 horizon runs and 10,000 at-flush runs. The L1
verifier ran two random horizon batteries of 12,000 runs each and a sweep of 12,000 two-input horizon replays.
Invariant 2 held in all 832, 1,162 and 6,844 runs of the three verifiers where it applies, and conservation held in
every run of the three. Within the lag conditions, each of the 7,840 pairs of GROUP events of the second case in the
simulation verifier's runs had an EPOCH event between them. Outside them, the simulation and interfaces verifiers
found 10 and 23 such pairs with none. The simulation verifier reproduced the spans of 1,035 and 1,280 groups. Taken from
the simulation and interfaces verifiers: the sentences of sections 4 and 5.2 on the EPOCH event between the GROUP events
of two counts at one counter hold while the lag conditions hold (SIM21-1, IN21-2). Taken from the simulation,
interfaces, L1 and writing verifiers: section 3.3 of `KCBSD-CLI.md` names the groups that the first input leaves held
from the horizon, any group ahead of it included (SIM21-2, IN21-5, L121-2, WR21-2). The condition on counter order in
the last sentence on held groups is agent A's; no model of round 21 tested it. Taken from the interfaces and simulation
verifiers: section 5.2 says that after a `kcbs_end_source()` live output can read records that a batch run drops, and
section 3.3 of `KCBSD-CLI.md` says what the end of a source changes (IN21-1, SIM21-5, WR21-2). Taken from the simulation
verifier: invariant 2 and section 5.2 name a restart that starts no epoch as a cause of a group handed out
a second time (SIM21-3), and section 5.2 words the second case with an earlier count and says that the old count gives
no GROUP event where each of its packets came late (SIM21-4). Taken from the interfaces, L1 and simulation verifiers:
section 3.3 of `KCBSD-CLI.md` names a packet row where the batch result has a conflict, the conflicts that only rule B
gives and some of the report counts that flag bit 2 changes (IN21-3, L121-1, SIM21-6, IN20-2), and a third exception for
a KCBX input, with more sources open at once than `--max-sources` (IN21-4, L121-3). Taken from the L1 and writing
verifiers: "A ten-hour night" and most of the other split values, ranges and lists that they found are on one line, the
split checker covers their shapes, and the Writing row of the checks says what the checkers
find (WR20-6, L121-4, WR21-1). Taken from the writing verifier: this file's round-20 paragraph and exposure entry are
corrected (WR21-3).

In round 22 the simulation verifier ran 16,000 random runs (9,059 of them within the lag conditions), an edge sweep
of 5,400 runs near a lag of L, 3,000 horizon replays for the held groups and 2,000 for the epoch thresholds of
section 3.3 of `KCBSD-CLI.md`, 1,707 at-flush runs and 406 runs with refused sources. The interfaces verifier
ran 20,000 horizon runs, 20,000 at-flush runs and 6,000 at-flush runs with flag bit 2. The L1 verifier
ran 24,000 random horizon runs and a sweep of 12,000 two-input horizon replays. Invariant 2 held in
all 1,589, 1,371 and 5,658 runs of the three verifiers where it applies, and conservation held in every run of the
three. Within the lag conditions, an EPOCH event came between the GROUP events of an earlier count and of the new count
at one counter in all 43,081 and 88,740 pairs of the simulation verifier's battery and sweep. The held-groups sentences
of section 3.3 of `KCBSD-CLI.md`, the condition on counter order included, agreed with all 3,000 replays of the
simulation verifier, all 264 combinations of the interfaces verifier and all 12,000 replays of the L1 verifier. In the
simulation verifier's band runs with a largest lag of 10 groups, the largest loss was 1,005 groups, within the bound of
about 1,034; its construction for a largest lag of 255 groups fell outside the lag conditions, so that bound was not
tested. Taken from the simulation verifier: the second exception of the host rule in section 4 also names the group at f
of a later count, begun by a restart that starts no epoch (SIM22-1). Taken from the simulation, interfaces and L1
verifiers: section 5.2 says that after a `kcbs_end_source()` a batch run can also accept records that live output drops,
and that either side can then hold what the other lacks; section 3.3 of `KCBSD-CLI.md` says the
same (SIM22-2, IN21-1, IN22-1, L122-1). Taken from the interfaces and L1 verifiers: the sentence of section 5.2 on the
packets of every hand-out excepts the records that live output assigned only through a window that held a record the
batch run dropped (IN22-2, IN21-1). Taken from the simulation, interfaces and L1 verifiers: with flag bit 2, section 3.3
of `KCBSD-CLI.md` names a reassembly failure where the batch result has a conflict, says which report counts can then
differ, and gives the three ways of section 5.2 for more sources than `--max-sources` (SIM22-3, IN22-3, L122-2). Taken
from the interfaces verifier: section 3.2 of `KCBSD-CLI.md` says that `kcbsd` clears bits 4 to 7 of a `UNIT` record's
`ok_mask` before a push (IN22-4). Taken from the L1 and writing verifiers: the held-groups sentences of section 3.3 of
`KCBSD-CLI.md` first state the case without a limit (L122-3, WR22-5). Taken from the writing verifier: the three
exceptions of that section are a list (WR22-5), "a batch run" names the run that reads and drops records (WR22-2),
section 4 says what an earlier count is (WR22-3), section 5.2 names its two cases of two GROUP events with one
counter (WR22-4), its new paragraph has a label (WR22-6), and this file's round-21 paragraphs and exposure entries are
corrected (WR22-7, WR22-8). Taken from the writing and L1 verifiers: the places that they named are rewrapped, and the
split checker also finds a line that starts with a number, an id with a digit or a formula, and a short parenthesis
split across lines (WR21-1, WR22-1, L122-4).

In round 23 the simulation verifier ran 7,000 random runs (3,058 of them within the lag conditions),
about 3,900 at-flush runs of the three exceptions of section 3.3 of `KCBSD-CLI.md` and 3,000 horizon replays for the
held groups. The interfaces verifier ran 140,000 horizon and at-flush runs and 6,000 at-flush runs with flag bit 2. The
L1 verifier ran 29,000 random runs (26,000 horizon and 3,000 at-flush), 3,000 at-flush runs with flag bit 2 and a sweep
of 12,000 two-input horizon replays. Invariant 2 held in all 870, 4,999 and 3,238 runs of the three verifiers where it
applies, and conservation held in every run of the three. The held-groups sentences agreed with all 3,000 replays of the
simulation verifier and all 12,000 of the L1 verifier. Within the lag conditions, the simulation verifier's runs
held 11,076 pairs of GROUP events with one counter and an EPOCH event between them, by its result file
`hostA.log`: 9,662 with an earlier count in the first and the new count in the second, 103 that the old second exception
named, 1,249 of the shape of SIM23-1, 57 of an earlier count at a false counter, and 5 that its checker left unsorted,
among them the 2 later-count mixtures and the 1 two-carrier pair of its report. Agent A then ran the simulation
verifier's model and checks, unchanged, on the same 7,000 seeds with a check of its own, `r24/content24.py`
(SHA-256 `7be0bf216b6f2f6230a077c57520b1bfa1da4f43e4b26e67757d7258b7cbbe03`). It found 3,057 runs within the lag
conditions, not 3,058, and 10,992 such pairs, not 11,076; the count of each shape differs by up to 52 pairs. In
round 25 it ran the same seeds again with the batch comparison that `host23.py` makes first
(`r25/content25.py`, SHA-256 `24bef79569af75f87faa7e7255b2e831dce2bdba74787058265ab0b3ee94ff6c`), and the
first 3,500 seeds under three hash seeds of Python. It got the same counts each time and did not find the cause of the
difference. None of the 10,992 pairs had packets of one group of the broadcast in both hand-outs. No run stepped back by
nearly 2^31, so the first exception, then the only one, did not arise. Step S6 of the proof above follows one group of
the broadcast handed out twice, which is this form of the host rule. Taken from the simulation verifier: the shapes
of SIM23-1 and SIM23-2, which section 4 gives as examples of different groups of the broadcast (SIM23-1, SIM23-2), and
the exception in section 5.2 to the sentence on duplicates for the records pushed after a `kcbs_end_source()` whose
packets a batch run does not pool (SIM23-3). Agent A restated the host rule by groups of the broadcast, with one
exception, in place of the third case and the widened list that the verifier proposed. Taken from the simulation,
interfaces and L1 verifiers: section 3.3 of `KCBSD-CLI.md` names a reassembly failure where the batch result has a
conflict for more sources than `--max-sources` (SIM23-4, SIM22-3), and section 5.2 names the records that only a window
holding a record that live output dropped assigns (SIM22-2). Taken from the interfaces verifier: item 22 of `README.md`
names the rule on `ok_mask` and its alternative (IN23-1), and section 3.3 of `KCBSD-CLI.md` names the counter wrap with
the horizon unset in the held-groups sentences (IN23-3) and a dump after a KCBX source with the same
`source_id` (IN23-4). Taken from the interfaces and L1 verifiers: the bullet on flag bit 2 leaves out `files`,
`records_read` and the two `rejected` counts (IN23-2, L123-1). Taken from the L1 verifier: section 5.2 checks against
the `seq` of the last record accepted before the end (L123-2), and invariant 2 compares with the batch result of the
pushes that the library accepted (L123-3). Taken from the writing verifier: `kcbsd` is the subject of the bullet on the
end of a source (WR23-2); section 5.2 names the records after the end, uses one verb for the sequence state and one name
for the record that completes a resync (WR23-3); the held-groups sentence names the groups (WR23-4); the 50-word
sentence is split (WR23-5); and this file's design paragraphs and exposure entries are corrected (WR23-6, WR23-7). Taken
from the writing and L1 verifiers: the places that they named are rewrapped, the split checker also finds the shapes
that they named, and the Writing row of the checks says what it finds (WR22-1, WR23-1, L123-4).

In round 24 the simulation verifier ran 7,992 random runs (3,310 of them within the lag conditions), a focused battery
of 4,000 runs (3,303 within them), 3,000 at-flush replays for each of the three exceptions of section 3.3 of
`KCBSD-CLI.md` and 8,799 first inputs for the held groups. The interfaces verifier
ran 160,000 horizon and at-flush runs and 6,000 replays with `--max-sources` 1. The L1 verifier
ran 36,000 random runs, 3,000 at-flush runs with flag bit 2 and 8,000 first-input replays, and its own batch model
reproduced R01 to R07. In the runs of the three, every difference between live output and the batch result was of a kind
that section 5.2 names, except in 5 runs of the L1 verifier with refused pushes (L124-2). Invariant 2 held in
all 1,741, 2,879 and 7,513 runs of the three where it applies, and conservation held in every run. Within the lag
conditions, the simulation verifier's main battery held 13,245 pairs of GROUP events with one counter and an EPOCH event
between them, none with packets of one group of the broadcast in both hand-outs. Its focused battery held 668 such pairs
in 576 runs, all of the carrier shape of SIM24-1, outside the first exception. Taken from the simulation verifier:
section 4 names the carrier of a false counter that no push confirms as the second exception to the host rule,
section 4.4 and item 23 of `README.md` follow, and proof step S6 names the gap (SIM24-1); the sentence of section 3.3 of
`KCBSD-CLI.md` on a limit at least as large as the number of held groups needs the first input to start its groups in
counter order (SIM24-2). Agent A states the second exception by the carrier, not by where f lies. The verifier's
condition, a counter from L to 2^31 - 1 ahead of H before the epoch, covered all 668 pairs. The lag conditions bound
neither f nor H at the carrier's push. By agent A's reading, which the round-25 simulation verifier then tested (below),
a false counter can be more than L behind H before a later epoch: for example, one just ahead of an H that a loss of
reception by every receiver left stale. Taken from the interfaces and L1 verifiers: invariant 2 compares with the batch
result of every push that returned `KCBS_OK`, and section 5.2 says that its batch result is that of those
pushes (IN24-1, L124-1); section 3.3 of `KCBSD-CLI.md` cites section 3.1 for the end of a dump (IN24-3, L124-3). Taken
from the interfaces verifier: section 5.2 names the other records of a window (IN24-2), and the held-groups sentence
names the oldest group, not the one furthest behind (IN24-4). Taken from the L1 verifier: the max-sources bullet names a
refused source that takes the slot of an ended source (L124-2). Taken from the writing verifier:
the round-23 paragraph above gives the source of its figures and the difference of agent A's rerun, and credits the
restatement of the host rule to agent A (WR24-1, WR24-3); the files-read paragraph names
the round-23 simulation verifier's files that agent A read and ran (WR24-2); two round-23 exposure entries name the
handle at plan line 135 (WR24-4); the host rule uses one term for groups of the broadcast and speaks of hand-outs and of
the EPOCH event (WR24-5); the END bullet and the duplicate sentence are split or reworded (WR24-6); and the places
that WR22-1 and WR23-1 named are rewrapped, the split checker finds those shapes, and the Writing row says what it
leaves out.

In round 25 the simulation verifier ran a general battery of 6,000 runs (2,276 of them within the lag conditions), a
focused battery of 5,000 runs (2,540 within them), a battery of 1,500 runs in which two receivers read the same false
counter (918 within them), a battery of 1,500 runs for
invariant 2 (1,498 within its conditions), 3,000 at-flush replays, 2,973 first inputs for the held groups and 400 runs
for the bounds of section 4.4. The interfaces verifier ran 8,000 horizon and at-flush runs, nine forced batteries
of 1,500 runs, 1,843 runs in which a refused source later took the slot of an ended source, 7,500 runs for LATE
events, 6,000 first inputs and 1,304 at-flush replays with refused pushes. The L1 verifier
ran 8,000 horizon runs, 1,500 at-flush replays, 1,508 one-source first inputs and two batteries of two-source first
inputs, and its own batch model reproduced R01 to R07. In the runs of the three, every difference between live output
and the batch result was of a kind that section 5.2 names, except 11 LATE coordinates of the interfaces verifier that
are not conflicts in the batch result, each with an assignment that only live output made after an end (IN25-2).
Invariant 2 held in all 1,498, 1,774 and 2,980 runs of the three where it applies, and the simulation verifier found
that conservation held in every run of its batteries. Within the lag conditions, the simulation verifier's general
battery held 12,182 pairs of GROUP events with one counter and an EPOCH event between them, none with packets of one
group of the broadcast in both hand-outs. Its focused battery held 95,223 such pairs, 194 of them with the carrier in
both hand-outs, all the second exception as then worded. In the battery with the same false counter at two
receivers, 43 pairs in 38 runs had the carrier in both hand-outs, with the false counter confirmed only after the
epoch (SIM25-2). The simulation verifier also tested agent A's reading of round 24 in five configurations: a false
counter more than L behind H before the epoch gave a second hand-out of the carrier, which the carrier form of the
exception covers (SIM25-4). Taken from the simulation verifier: section 4 states the second exception for a false
counter, confirmed or not, and item 23 of `README.md` follows (SIM25-2); the examples of the second exception include a
false counter more than L behind H (SIM25-4). Agent A wrote the paragraph on when no rule closes counter f after the
epoch; no verifier of round 25 tested its conditions together. Taken from the simulation, interfaces, L1 and writing
verifiers: sections 4.3 and 4.6 name every way in which an unconfirmed counter far ahead of H becomes final,
`kcbs_finalize_through()` included (SIM25-1, IN25-1, L125-2, WR25-1); agent A also added the epoch to the list of
section 4.1, which lacked it. Taken from the simulation, interfaces and L1 verifiers: the held-groups sentence of
section 3.3 of `KCBSD-CLI.md` says that such a limit leaves the same groups held, that the limit can make a group final
early, and which limit makes no group final while the first input is read (SIM25-3, IN25-4, L125-1). Taken from the
interfaces verifier: the example of the second exception needs f still ahead of the H that the epoch sets (IN25-3); the
late-conflict sentence of section 5.2 has the exception of the duplicate sentence, which agent A extended to a late copy
that the batch run does not pool (IN25-2); and the max-sources bullet names a window of the batch run that holds a
refused record (IN25-5). Taken from the L1 and writing verifiers: the max-sources bullet says that its batch result
includes the refused records and that of section 5.2 does not (L125-3, WR25-5). Taken from the writing verifier: the
old-band sentence of the second exception is split, and section 5.2 keeps the word "exception" for the host
rule (WR25-4); the END bullet's parenthesis covers both of its cases, the slot sentence is split, and the held-groups
condition is stated once (WR25-5); item 23 of `README.md` says that the record comes again (WR25-6); SHA-256 is expanded
at its first use in this file (WR25-3); the places that it named are rewrapped, and the split checker also finds count
lists with items of any length and ranges of symbols (WR25-2); and this file's cross-references, files-read paragraph
and exposure entries are corrected (WR25-7, WR25-8). For WR25-4, agent A did not define an open counter: the pages now
say "not closed", so that only sources are open.

In round 26 the simulation verifier ran a general battery of 3,998 runs (1,953 of them within the lag conditions), a
focused battery of 6,000 runs (about 2,990 within them), a second general battery of 6,000 runs (2,289 within them), a
battery of 3,000 runs with three counts (1,527 within them), batteries for section 5.2 and
invariant 2, and 8,000 first inputs for the held groups. Within the lag conditions these batteries held
about 367,000 pairs of GROUP events with one counter and an EPOCH event between them; 290 of them had the carrier in
both hand-outs, all the second exception, and none fell outside the two exceptions. It checked agent A's list of
conditions on 11,302 offers of a carrier's record after an epoch: counter f was never closed while the list held, and in
the 1,862 offers in which f was not closed although the list did not hold, f was at H (SIM26-4). The interfaces verifier
ran 12,000 horizon and at-flush runs, half of them with changed records after ends, 804 at-flush replays with refused
pushes and 3,000 first inputs. The L1 verifier ran two batteries of 20,000 horizon runs, 6,000 at-flush replays with
refused pushes and 3,898 first inputs, and its own batch model reproduced R01 to R07. In the runs of the three, every
difference between live output and the batch result was of a kind that section 5.2 names, and every LATE event was a
conflict in the batch result or fell under the exception for a record pushed after an end. The interfaces verifier built
one case in which the batch run pools such a record at another coordinate, which the exception's wording did not
cover (IN26-1). Invariant 2 held in all 695, 1,688 and 6,175 runs of the three where it applies, and the simulation
verifier found that conservation held in every run of its batteries. In the simulation verifier's first inputs, the
sentence of section 3.3 of `KCBSD-CLI.md` on the groups left held without a limit failed in 143 of 7,994, each with an
epoch while the first input was read, and the sentence on later packets failed in 7, all with epochs (SIM26-2). With the
wrap crossed while the horizon was unset and the limit first reached after it was set, the limit made the oldest group
final (SIM26-1). Counted at each offer of a packet, the most groups held at once exceeded the largest `groups_held`
after a push by 1 in 2,597 of 3,000 first inputs, and on one intact dump at W 4 a limit of 4 made 16 of 20 groups
final (SIM26-3, L126-1). Taken from the simulation verifier: the held-groups text of section 3.3 is about a first input
in which no epoch starts (SIM26-2), and the wrap sentence is about a limit reached before the horizon is set (SIM26-1).
Agent A also left out of that text a first input in which a push moves the horizon ahead by
more than 2^31 - W + 1 counters, which makes final groups that are then ahead of the horizon
(`KCBS-ABI.md` section 4.3); round 27 found that bound not enough (SIM27-1, IN27-1, L127-2). For the later packets of a
group that the limit made final, agent A wrote "while its counter is closed" in place of the proposed "unless an epoch
has started since". Taken from the simulation and L1 verifiers: the text counts the groups held at once at each offer of
a packet and says that this count can exceed `groups_held` after a push (SIM26-3, L126-1). Taken from the L1 verifier: a
push that starts a group before its step 4 is the reason that more groups can be held at once than at the end (L126-1).
Taken from the simulation, interfaces and writing verifiers: the list of conditions includes f at H, and the record
starts or joins a held group f (SIM26-4, IN26-2, WR26-1). Taken from the interfaces verifier: both exceptions of
section 5.2 name a record whose packets a batch run does not pool at that coordinate, and point to the two kinds of
record (IN26-1); section 3.3 of `KCBSD-CLI.md` names a false counter that no push confirms, and its section 6 one that a
push confirms by chance (IN26-3); section 4.4 says "exclusion" for the counters that the band leaves
out (IN26-5, WR26-4); and this file no longer calls a counter open (IN26-4, WR26-4). Taken from the L1 verifier: the
slot sentences of the max-sources bullet compare with the batch run over the same inputs and no longer cite
section 5.2 (L126-2); agent A did not add the proposed sentence on when the result equals the batch result of
section 5.2. Taken from the writing verifier: the paragraph on when no rule closes f is a list, names the
epoch's counter one way and says how a loss of reception puts f more than L behind H (WR26-1); the sentence of
section 4.3 is split, and the late-conflict sentence of section 5.2 has fewer commas (WR26-2); the END bullet names this
page's section first, the held-groups text has a paragraph of its own after the n + x cases, and its phrases are
reworded (WR26-3); the round-25 paragraph of this file credits conservation to the simulation verifier alone, gives the
battery of 1,500 runs for invariant 2, and says that agent A wrote the paragraph on when no rule closes f (WR26-5); the
exposure entries of round 25 and agent A's entry of round 26 are corrected (WR26-6); and the six places that it named
are rewrapped, and the split checker also finds a comparison word or a preposition split from the symbol after it and a
comparison split before "than", which found 20 more places, now rewrapped too (WR26-7). Agent A dropped the entry for
two-word count lists from the Writing row, since the entry for count lists of any length covers it.

Round 27 (`wf_52911144-d0b`) checked the changes made after round 26. The simulation verifier wrote a new model from the
page text and ran 11,999 first inputs of `kcbsd` replay, two batteries of 12,000 runs for the host rule and directed
cases. Within the scope that agent A had set in round 26, the sentence of section 3.3 of `KCBSD-CLI.md` on the groups
left held without a limit failed in 766 of 9,192 first inputs, each with groups that do not fit in 2^31 consecutive
counters (SIM27-1). A group that rule 1 has made final counts as ahead of the horizon (`KCBS-ABI.md` section 3.4) once
the horizon is more than 2^31 ahead of it. That happened after one move of the horizon by 2^31 - W + 1 counters or
fewer, after a false counter read while the horizon was unset, and after several moves that add up. The interfaces
verifier found the same in 451 of 4,237 first inputs (IN27-1), and the L1 verifier in 252 of 9,158 (L127-2); in the
L1 verifier's sweep the sentence held in all 8,906 first inputs in which no final group came to lie ahead of the
horizon. With the scope of all groups within one run of 2^31 consecutive counters, the simulation verifier
found 0 failures of that sentence in 8,329 first inputs, 0 in 35,077 checks of "the same groups" and 0 in 13,438 checks
of "the last `--max-held-groups`". The wrap sentence was false while no group after the wrap was held other than the
group of the offer: in 3,000 first inputs that crossed the wrap with the horizon unset, 5,125 of 12,211 groups that the
limit made final made final the oldest group, from before the wrap (SIM27-2, L127-1, IN27-2). The host rule held
in 7,718 runs within the lag conditions, with 9,933 pairs of GROUP events at one counter and an EPOCH between;
the 22 pairs that share a group of the broadcast all fall under the second exception. The list of conditions after an
epoch agreed with the four rules at 2,118,070 offers. In the runs of the three verifiers that simulated the library,
every difference between live output and the batch result was of a kind that
section 5.2 names: 1,009,059 differing coordinates for the simulation verifier and 99,772 for the interfaces verifier,
and every one of the L1 verifier's 550,849 LATE events was a conflict in the batch result or fell under the exception
for a record pushed after an end. Invariant 2 held in all 1,233, 326 and 2,660 runs of the three where it applies, and
conservation held in every run. A limit at least as large as the most groups held after an offer made no group final
in 51,185 checks of the simulation verifier, 6,000 first inputs of the interfaces verifier and 29,150 checks of the
L1 verifier. In 4,000 first inputs of the interfaces verifier, that count exceeded the largest `groups_held` after a
push by 0 in 829, by 1 in 3,157 and by 2 in 14 (IN27-4). The interfaces verifier found that the n + x cases of
section 3.3 have no bounds near 2^31 (IN27-5). Taken from the simulation verifier: the held-groups text is about a first
input in which all groups lie within one run of 2^31 consecutive counters (SIM27-1), and the wrap sentence says that the
group with the smallest counter can be a group after the wrap while older groups from before the wrap are still
held (SIM27-2). Agent A took this scope rather than the conditions on final groups that the interfaces and L1 verifiers
proposed, since it is a property of the input's groups, and said in a sentence of its own that such a run can cross the
counter wrap. Taken from the L1 verifier: without a limit every group stays held when no push of the first input
confirms a counter (L127-3). Taken from the interfaces verifier: the first use of "false counter" in section 3.3 cites
`KCBS-ABI.md` sections 4.2 and 4.4, and section 6 drops its second citation of them (IN27-3, IN26-3); the count of
groups held after an offer exceeds `groups_held` after a push by at most 2, since one push offers packets to at most two
counters (IN27-4); and the n + x cases have bounds (IN27-5). Agent A worked out the bounds 2 - 2^31 and 2^31 + 1, and
the sentence on n + x outside them, from `KCBS-ABI.md` section 3.4; round 28 found the three bounded cases right and
that sentence false above 2^32 (SIM28-1, L128-1). Taken from the writing verifier: the count of groups held after each
offer is worded as in its fix (WR26-3); the six splits after "to", "at least" or "between" are rewrapped, and the split
checker also finds a symbol split from "to", "between", "from", "within", "with", "past", "until", "into", "at least" or
"at most" (WR27-1); the two long sentences of section 3.3 are split, the scope sentence puts "with a limit or without
one" first, and the slot sentence says "the batch run accepts" in place of the proposed "that batch run
accepts" (WR27-2); the late-conflict sentence of section 5.2 is split and says "that it differs from" (WR27-3), with
"That need not hold where" in place of the proposed "The exception is"; the examples paragraph of section 4 says
what L is (WR27-4); three exposure entries of round 26 are corrected (WR27-5); and the round-26 paragraph credits the
reason for the count to the L1 verifier (WR27-6).

In the continuation session of 2026-12-13, with the owner's approval, agent A simplified section 3.3 of `KCBSD-CLI.md`
by cutting the derived n + x and held-groups claims down to what `KCBS-ABI.md` sections 3.4, 4 and 5 say, with
pointers to those sections, rather than adding further scope conditions.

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
| `wf_57340be9-b9e` | verification of the spec batch, round 1: interfaces, L1 and vectors, writing and clean room | 3 |
| `wf_2b769c96-ba5` | verification of the spec batch, round 2, with the same three lenses | 3 |
| `wf_0e15e23b-d4e` | verification of the spec batch, round 3, with the same three lenses | 3 |
| `wf_2e2023e9-ced` | design panel on closed counters, groups handed out a second time and the old band (round 3 findings IN2-1, IN3-1, IN3-2, IN3-6 and WR3-1): three designers and a judge | 4 |
| `wf_b19b9345-682` | verification of the spec batch, round 4, with the same three lenses | 3 |
| `wf_f35cde59-81f` | verification of the spec batch, round 5: the three lenses and a simulation of `KCBS-ABI.md` section 4 | 4 |
| `wf_23599e9d-4ad` | verification of the spec batch, round 6, with the same four lenses | 4 |
| `wf_775172d0-3ee` | verification of the spec batch, round 7, with the same four lenses | 4 |
| `wf_5f4b5d1f-90d` | verification of the spec batch, round 8, with the same four lenses | 4 |
| `wf_eae2194e-847` | verification of the spec batch, round 9, with the same four lenses | 4 |
| `wf_f5aa4d86-10a` | verification of the spec batch, round 10, with the same four lenses | 4 |
| `wf_57aa35de-fa2` | verification of the spec batch, round 11, with the same four lenses | 4 |
| `wf_55ce7a7c-54d` | design of the lag conditions of `KCBS-ABI.md` section 4.4, with a proof (round-11 findings SIM11-1 and SIM11-2): three designers, an attacker of each design and a judge | 7 |
| `wf_9f58ff75-30a` | verification of the spec batch, round 12, with the same four lenses | 4 |
| `wf_19b965e2-8ca` | verification of the spec batch, round 13, with the same four lenses | 4 |
| `wf_ee644fd5-f98` | verification of the spec batch, round 14, with the same four lenses | 4 |
| `wf_23766108-359` | verification of the spec batch, round 15, with the same four lenses | 4 |
| `wf_9792ed92-068` | verification of the spec batch, round 16, with the same four lenses | 4 |
| `wf_891c0187-764` | verification of the spec batch, round 17, with the same four lenses | 4 |
| `wf_e3e77465-71b` | verification of the spec batch, round 18, with the same four lenses | 4 |
| `wf_be9fa32c-59f` | verification of the spec batch, round 19, with the same four lenses | 4 |
| `wf_1b4422c3-1e6` | verification of the spec batch, round 20, with the same four lenses | 4 |
| `wf_d18621b2-c12` | verification of the spec batch, round 21, with the same four lenses | 4 |
| `wf_00c5fd6f-c69` | verification of the spec batch, round 22, with the same four lenses | 4 |
| `wf_18d244a3-bea` | verification of the spec batch, round 23, with the same four lenses | 4 |
| `wf_ca4d3855-992` | verification of the spec batch, round 24, with the same four lenses | 4 |
| `wf_ca2412e2-873` | verification of the spec batch, round 25, with the same four lenses | 4 |
| `wf_48872131-07e` | verification of the spec batch, round 26, with the same four lenses | 4 |
| `wf_52911144-d0b` | verification of the spec batch, round 27, with the same four lenses | 4 |
| `wf_31af6d69-de7` | verification of the spec batch, round 28, with the same four lenses | 4 |
| `54faec1b343f7a27fd48f0cd25e0be78`, `8cc8cf899c1b2aca815936429da0d8b4`, `feee762e0f054a60db791cc67058bf81`, `102ee67f113828b1430c5032130e6a46` | verification of the spec batch, round 29, with the same four lenses | 4 |
| `837964f6af4e1d902e2b688d29522ea0` | verification of the spec batch, round 30, writing and clean room | 1 |

## Accidental exposures

Declared so far by agent A, by the agents of its workflows and by the verifiers. None of the lines shown is used in
the spec.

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
  folders. One reviewer also ran `ls core`. `git ls-files` printed the name `scripts/test_salvage_msc_packets.py`;
  `git log --all --grep` printed three commit subjects that name clean-room scripts.
- Verifiers of round 2: one search printed matching lines from tracked JSON data files under `examples/`; one verifier
  read the scratch file that lists the reviewers' incidents.
- Verifiers of round 3: one search printed lines from tracked JSON data files and a README under
  `examples/nov28/release-sample-set/` that name paths under `/home/user/quarantine`, which was not opened. Reading the
  review's scratch files showed the reviewers' disclosures, among them the names of functions in
  `scripts/group_key_audit.py` other than `write_g192`. One verifier read the scratch file of the review's full result,
  which was not among its listed inputs; it quotes documents and names functions, and shows no source code.
- Verifier of round 4: a search through the search wrapper, then still matching `*.json`, printed 13 lines of
  `examples/dec05/m1-capture/results/spec-evidence/listen/sources.json`. That tracked file embeds the source
  of 42 example scripts, so the lines were example code (an import of `write_g192` and calls to it); none is from a
  clean-room script or from `scripts/group_key_audit.py`. The same search printed lines of a tracked JSON result file
  (`codecheck_static.json`). The verifier then printed only the structure of `sources.json` (42 key names and list
  lengths, none of them one of the nine scripts), ran two count-only searches, and read the verification results of
  rounds 1 and 2 and the review's incident list, which quote documents and name functions of
  `scripts/group_key_audit.py` other than `write_g192`, without code.
- Agent A, step 2: while listing its own tool calls for this file, agent A re-displayed two lines of the oracle's
  `--help` output from run B1 (one about counters of packets at both ends of a run, and the `--help` line itself). No
  rule is taken from them. The OnAir and UberSDR verifiers' own declarations are in that record's process notes.
- The outside-facts workflow `wf_d3f8ab0a-586` read beyond the owner's permission (section "Outside sources"). It
  declared a "minor overreach on the Dream status source limit": it read all 891 lines of the status source, with
  helpers not needed for the key names (an encoder, two escape functions and a status-code table), and other files of
  the Dream fork: `README.md` lines 1-80, `src/Version.cpp`, `src/main.cpp` lines 60-112, the option and help lines of
  `src/util/Settings.cpp`, and the first 12 lines of `debian/changelog`, which hold personal names and e-mail addresses.
  None of those names or addresses is reproduced in this repository. Its `git grep` on clones without file contents
  downloaded many files into the scratch folder; only matching lines or counts were shown. It also read OpenWebRX+
  files, the OpenWebRX+ package index and ETSI TS 101 756, which the permission does not cover. Agent A's step-2 text
  did not declare this; round 1 of the spec verification found it.
- Verifier of the interfaces, spec verification round 1: several multi-line outputs were printed without the
  sealed-path filter (the MIT licence text, KCBX and detection vector files, the include and SPDX lines of the headers,
  the first lines and imports of the vector programs, summaries of vector keys, counts, and the line, quote and bold
  checks of the upstream pages); none held a sealed path. It ran `git show --stat` limited by a pathspec to the batch
  paths, which printed only those 16 paths, and `git log --oneline -3`, which printed three subjects that name no
  clean-room script. `ls -la` of the scratch folder printed the names of agent A's scratch files. It read the
  outside-facts report and ran `gen_formats.py check`.
- Verifier of L1 and the vectors, round 1: its first run without `-B` created `upstream/vectors/__pycache__`
  (ignored by git), which it removed. It later saw a second `upstream/vectors/__pycache__`, dated 14:13:59, probably
  made by the interfaces verifier, which ran `gen_formats.py` with `-I` but without `-B`; it left that folder in place.
  The folder was gone by round 2; who removed it is not recorded. A grep of this file with a basic regular expression
  printed the text `121:w`. It hashed the oracle and ran it six times through `blackbox.sh`: on
  cases S15, S16, S22 and S27 (status 0) and on two new inputs (status 1), which printed their exception lines (a
  truncated record header and a bad record length 0). `oracle_convert.py` printed a traceback of its own lines and of
  the `json` module after a relative path. A search through agent A's search wrapper printed lines of permitted Markdown
  documents; one names lines 110-113 of an OnAir source file, which was not opened. It read
  `scripts/merge_transports.py` lines 1-28 and 31-45; the FAC and SDC keys of
  `examples/nov28/standard-service-audit/receipt.json` and lines 1-20 of that folder's README, whose printed text held a
  link to a Dream source file, not opened; `ls` there printed the names of four example scripts, and `ls dumps/` the
  names of two JSON files, none opened. It listed the scratch folder and its `outside` folder, among them the clone
  folders of Dream and OpenWebRX+, and opened none of their files. It read the text extract of ES 201 980 V4.3.1 and the
  outside-facts report, and agent A's vector programs after writing its own code.
- Verifier of writing and the clean room, round 1: it counted traceback markers and frame headers in agent A's
  transcript and printed counts only (no frame-header line matched). It read `scripts/merge_transports.py` in full, so
  its comment at lines 29-30, which names the oracle and the arrays it writes, was shown. It printed the headings of
  `examples/dec05/live-map/README.md` and compared that file's lines 132-147 with the spec by n-grams, printing counts
  only; the copy was deleted. It hashed the oracle; read `core/SPEC.md`
  lines 51-55, 64-67 and 85-246, whose section 5.4 names the oracle's output members; and read parts of the
  outside-facts report. Its searches over `upstream/` printed hex lines of vector files. It ran the two synthetic check
  modes and compiled the headers. To test its traceback search it wrote two invented frame-header lines to a scratch
  file and printed them; they come from no transcript.
- Agent A, round 2: it read the round-1 verification results (sealed-path lines filtered) and the source and incident
  entries of the outside-facts report (e-mail addresses filtered). Nothing else outside the files listed above was
  shown.
- Verifier of L1 and the vectors, round 2: it ran the oracle six times through `blackbox.sh` with `python3 -B`:
  on S30, S31 and S32 (status 1; the exception lines named a truncated record header and a bad record length 0) and
  on S33, S16 and S19 (status 0); it read no standard-error file. Several multi-line outputs went without the
  sealed-path filter: lines of the ES 201 980 V4.3.1 text extract, listings of its own scratch folders and of five
  folders of agent A's `outside` folder (`es201980-text`, `es201980-v4.3.1`, `itu_pdf`, `ts26445_j10` and
  `ts101756-v020501`), small JSON summaries, and a two-line traceback of agent A's generator, which refuses an existing
  output folder; none held a sealed path. It listed the top of the `outside` folder with Dream and OpenWebRX+ names
  filtered out and opened no clone folder; it hashed, without reading, the PDFs of ES 201 980 V4.3.1 and
  TS 101 756 V2.5.1. It printed the first 30 lines of agent A's search wrapper, which its task named only as a tool, and
  the wrapper printed lines of two permitted records, one naming an OnAir source file, which was not opened. One
  `grep -rn` over `upstream/` and one `grep -l` over the vector files came near the rule against recursive searches;
  both stayed in agent A's batch. It read `core/SPEC.md` lines 26-248, whose sections 5.4 and 6.2 name the oracle's
  output members and report keys; `scripts/merge_transports.py` lines 1-28 and 31-45 (four comment lines on the merge
  rule were printed); `write_g192` by its line range; the line count of `scripts/group_store.py`; keys of
  `examples/nov28/standard-service-audit/receipt.json` (one text string printed), the headings of that folder's README
  and the matching lines of `dumps/README.md`; parts of `docs/glossary.md`; the outside-facts report (matching lines and
  lines 22-26 and 46, e-mail addresses filtered); and agent A's vector programs after writing its own code. It hashed
  agent A's scratch scripts without opening them. Its git commands were limited by path; `git log --oneline -3` printed
  three subjects that name no clean-room script.
- Verifier of the interfaces, round 2: a grep of `docs/upstream-hosts-2026-12-05.md` without the e-mail filter printed
  one public support e-mail address from line 258 of that tracked document; it is not reproduced here. It printed the
  whole of agent A's search wrapper (about 17 lines: a list of paths and the sealed-path filter), which its task named
  only as a tool. It ran `gen_formats.py check` and `write` in a scratch copy with `-I -B`, without reading the program,
  after its own KCBX code agreed with the vectors, and hashed agent A's scratch scripts without opening them. It ran no
  oracle and no clean-room script, and every other multi-line output went through the sealed-path filter.
- Verifier of writing and the clean room, round 2: several multi-line outputs of `upstream/` pages went without the
  sealed-path filter (the checks of abbreviations at first use, the `#include` lines of the headers, counts of reference
  forms); a count over `upstream/` finds no sealed path. To test its traceback search it wrote two invented frame-header
  lines that name `drm_diversity.py` and `tail_fill_audit.py` to a scratch file and printed them; they come from no
  transcript, and the file was deleted. From agent A's transcript it printed counts, the kind of the 10 Python files
  that frame headers name (agent A's scratch scripts and `upstream/vectors/`), and one workflow id with its line number;
  no frame header of the nine clean-room scripts matched. It read `core/SPEC.md` (headings, lines 79-146 and 308-343;
  section 4 names the oracle's report keys) and, for n-gram counts, several permitted files without printing their text;
  `scripts/merge_transports.py` was copied with lines 29-30 removed before any processing, and the copies were deleted.
  It read the round-1 results and the source and incident entries of the outside-facts report
  (e-mail addresses filtered), which printed path names in the `outside` folder and a script path in the scratch folder,
  none opened. It hashed the oracle, the dumps, the batch programs and agent A's scratch scripts; read line 15 of the
  two role-1 reports in Python and printed only booleans and lengths; printed seven description lines of
  `gen_vectors.py` where runs of 6 words matched `core/SPEC.md`; and read `blackbox.sh` in full. It ran no oracle and no
  generator, and its git commands were limited by path.
- Agent A, round 3: it read the round-2 verification results (sealed-path lines and e-mail addresses filtered), the
  source entries of the outside-facts report (e-mail addresses filtered), the lines of
  `docs/upstream-hosts-2026-12-05.md` on the `--version` line, a listing of its own `outside` folder with Dream and
  OpenWebRX+ names filtered out, and the contents entries and clause 6.6.1.0 of the ES 201 980 V4.3.1 text extract,
  which the permission covers. It ran `gen_formats.py` and `gen_vectors.py` in their synthetic modes and the one-off
  script of section "Black-box runs"; it ran no oracle.
- Verifier of L1 and the vectors, round 3: it searched agent A's batch files with plain `grep -n` on named files instead
  of the search wrapper, and read `gen_vectors.py` lines 579-598 and 628-656 beyond the diffs, after its own code was
  done; both stayed in agent A's batch. Its own Python read the six bundled dumps at the paths the recorded vectors
  name, after a SHA-256 check, and printed no dump bytes. It listed eleven `es201980` folder names of agent A's
  `outside` folder and the contents of two of them, and read the first 600 bytes, the clause 6.6 headings and
  lines 5355-5400 of the ES 201 980 V4.3.1 text extract; it opened no Dream or OpenWebRX+ folder. It ran
  `gen_vectors.py` (`inputs` and `check`) and `gen_formats.py check`, in the repository and in changed scratch copies,
  and no oracle, and read the set files of commit `7e8435c` with `git show`. A few outputs went without the sealed-path
  filter (`git status`, `find`, listings of its own scratch inputs, a `cmp` line); none held a sealed path.
- Verifier of the interfaces, round 3: one search through the search wrapper also printed four lines of permitted
  Markdown documents under `examples/dec04/` and `examples/dec05/m1-capture/spec-reviews/`, and two lines of
  `gen_formats.py`. It read the outside-facts report by grep, with e-mail addresses filtered (parts of fact
  lines 127-131, 161-164, 168-170, 177, 182 and 185-186, and line 129 in full), and lines of
  `docs/upstream-hosts-2026-12-05.md`. Several outputs went without the sealed-path filter (listings of `upstream/spec`,
  hashes, its own programs' output, compiler runs, `git status`); none held a sealed path. It ran `gen_formats.py check`
  and no oracle.
- Verifier of writing and the clean room, round 3: a search through the search wrapper that it meant for the plan alone
  searched every Markdown document, because the wrapper adds its own pathspecs, and printed line 236 of
  `examples/dec05/live-map/README.md`, which its task forbade: a sentence on where a cold-start loss falls and a "dream
  report", not the part of that README that paraphrases the salvage rules. No rule is taken from it. The same search
  printed lines of other permitted documents. Its traceback search printed two frame-header lines, 4 times in all: the
  invented lines of the round-2 writing verifier as the transcript quotes them, not real frames. It read `core/SPEC.md`
  by program only and printed three batch headings that equal headings of `core/SPEC.md` ("1. Scope", "4. Outputs", "1.1
  Scope"). It read the results of rounds 1 and 2 and the source and incident entries of the outside-facts report
  (filtered), which printed names of `outside` folders and of OnAir and Dream source files, none opened. Its searches
  over `upstream/` printed batch lines that name three clean-room scripts (names only), and it read lines of
  `docs/upstream-hosts-2026-12-05.md` that name OpenWebRX+ files. It read line 15 of the two role-1 reports in Python,
  printing only booleans and lengths, and ran `gen_formats.py check` twice in a scratch copy. A few outputs went without
  the sealed-path filter; none held a sealed path.
- Agent A, round 4: it read the round-3 verification results and the round-1 and round-2 incident entries that the
  findings cite (sealed-path lines and e-mail addresses filtered), and the text of four of its own earlier commands in
  the session transcript. After round 3 it changed its search wrapper
  (now SHA-256 `ba16bcd69e2e0675466a66121bb0d013d2bfc76b2af3e49f9d2f9433aecce2be`): it excludes
  `examples/dec05/live-map/` and refuses a pathspec of the caller. It ran `gen_vectors.py check`, in the repository and
  in a changed scratch copy, and the one-off script of section "Black-box runs"; it ran no oracle. It read the design
  panel's results, which quote no file outside `upstream/spec/`, the findings file and the "Writing" section of the
  readability document.
- Design panel, round 4 (three designers and a judge): each read `KCBS-ABI.md`, parts of the other spec pages, the
  findings file and the "Writing" section of `docs/next-session-readability-2026-12-11.md`; one designer also read
  lines 270 to 330 of the plan and searched the plan and the readability document, each as one file. Two listed the
  headings of the readability document, and one printed its "Checks" section with the "Writing" section. One ran
  `git log --oneline -3`, `git diff --stat` and `git status --short` on the spec folder. Some outputs went without the
  sealed-path filter (`ls` of `upstream/spec/`, `wc -l`, their own programs' output); none held a sealed path. None
  opened anything under `contrib/`, `core/`, `scripts/` or `examples/`, none used the web, and none ran an oracle.
- Verifier of L1 and the vectors, round 4: it searched batch files with plain `grep` on named files and globs inside
  `upstream/` instead of the search wrapper, and its own Python read every JSON vector file as a class (keys, names and
  paths printed). It read the headings of the plan and of the readability document, the plan's lines 121-340 and the
  "Writing" section, and the round-3 results (filtered); it hashed agent A's scratch scripts without opening them. It
  ran `gen_vectors.py` in its `inputs` and `check` modes and `gen_formats.py check`, in the repository and in changed
  scratch copies, printed the file names of one generated run, and hashed the six bundled dumps without printing their
  bytes; it ran no oracle. Some outputs went without the sealed-path filter (`git status`, `git log --oneline -3`,
  listings, `ps` lines of its own runs, hashes); none held a sealed path.
- Verifier of the interfaces, round 4: it read the plan's lines 121-232 and 277-320 and the round-3 results (filtered),
  and two searches through the search wrapper printed line 19 of `docs/upstream-hosts-2026-12-05.md`
  (cut to 400 characters) and lines of `upstream/`. One command of its own printed a traceback of its own code. Some
  outputs went without the sealed-path filter (`git status`, `git log --oneline -5`, line counts); none held a sealed
  path. It ran no program of the repository and no oracle.
- Verifier of writing and the clean room, round 4: its traceback search printed the two invented frame-header lines of
  the round-2 writing verifier, 4 times each, as the transcript quotes them; reading the round-2 incidents printed them
  again with names of `outside` folders, none opened. It searched batch files with plain `grep` instead of the search
  wrapper, listed the headings of the plan and of the readability document, read the design panel's results file
  (allowed to it, the panel's model files not opened), and read `core/SPEC.md` by program only. Reading
  the round-1 to round-3 results also printed names of OpenWebRX+ and Dream files, none opened. One large output was
  saved by the harness to a tool-results file of the session, not opened; it read a background run's output where the
  harness wrote it, and its link checker tested whether 3 targets under `docs/` exist. A stray command of its own ran
  `git archive --help`, with its output discarded; no archive was made. It ran `gen_formats.py check` and
  `gen_vectors.py check` in scratch copies and no oracle. Some outputs went without the sealed-path filter; none held a
  sealed path.
- Agent A, round 5: it read the round-4 verification results (sealed-path lines filtered). It changed the generator's
  `check` mode and tested it in the repository and in a changed scratch copy; it ran no oracle.
- Verifier of the interfaces, round 5: it searched batch files with plain, non-recursive `grep` on named files and globs
  inside `upstream/` instead of the search wrapper; the output, filtered, held batch lines only. It printed
  `git log --oneline -5` (subjects only) and one `git blame` line cut to 20 characters (a commit id and the start of the
  author field). It read the plan's sections on the clean room, agent B, verifiers and order, the "Writing" section,
  the round-4 results (e-mail addresses masked) and the batch pages. It compiled the headers and ran model scripts of
  its own, written from the page text; one `gcc -m32` attempt failed. It ran no program of the repository and no oracle.
- Verifier of L1 and the vectors, round 5: it searched batch files with plain `grep` instead of the search wrapper. It
  read `gen_formats.py` lines 111-128 and `gen_vectors.py` lines 380-392, parsed the set descriptions of
  `gen_vectors.py` at two commits, and read parts of the round-4 results (filtered), the plan's
  lines 121-240 and 277-320, and batch text outside its lens; one printed range of `L1-FORMAT.md` held the Korean
  station label of section 4.1. The round-4 incidents it read name earlier verifiers' scratch folders, which it did not
  open. Its own Python read every JSON vector file as a class (counts and digests printed). It ran `gen_vectors.py` in
  its `inputs` and `check` modes, 11 times on scratch copies, stopped one wait loop of its own by its process id, and
  hashed agent A's scratch scripts without opening them; it ran no oracle. Some outputs went without the sealed-path
  filter (`git status`, `git log --oneline -3`, the first 800 bytes of `l1/INDEX.json`, which name the oracle's script,
  listings, hashes and `ps` lines of its own runs); none held a sealed path.
- Verifier of writing and the clean room, round 5: its traceback search printed the two invented frame-header lines of
  the round-2 writing verifier, with counts; reading the round-4 results printed them again, with two `outside` folder
  names and paths of the harness, none opened. It searched with plain `grep` and one count-only `git grep` with its own
  pathspec, not the search wrapper. Its n-gram checker printed two runs of 8 tokens on `L1-FORMAT.md` lines 248-249 that
  also occur in `core/SPEC.md`: field formulas, not prose. It printed `README.md` lines 190-206, which hold the two RR1
  sentences, read the design panel's results file (allowed to it), listed the headings of the plan and of the
  readability document, and read the plan's lines 121-330 and the "Writing" section. One output was saved by the harness
  to a tool-results file of the session, not opened. Its link checker tested whether 4 targets outside `upstream/` exist
  and opened the plan for its anchors. It hashed agent A's scratch scripts and the vector programs without opening them,
  and the generator at six commits through `git show`; it read line 15 of the two role-1 reports by path
  (lengths and booleans printed) and every JSON vector file as a class. It ran `gen_formats.py check` once in the
  repository and `gen_vectors.py check` twice in a scratch copy, and no oracle. A few outputs went without the
  sealed-path filter; none held a sealed path.
- Verifier of the simulation of section 4, round 5: it read the plan's lines 121-240 and 277-320 and
  the round-2 to round-4 results through the sealed-path and e-mail filters; the round-3 evidence names an earlier
  verifier's script by path, which it did not open. It read the batch pages and path-limited diffs, printed the two RR1
  sentences cut to 90 characters, ran one search through the search wrapper that printed `upstream/` lines only, and
  plain `grep` on named spec files. One traceback of its own scratch script was printed. It wrote its model and
  simulation in its scratch folder from the page text alone, and ran no program of the repository and no oracle.
- Agent A, round 6: it read the round-5 verification results (sealed-path lines and e-mail addresses filtered). It
  changed `gen_formats.py`, ran it in its `write` and `check` modes, and ran `gen_vectors.py check`; it ran no oracle.
- Verifier of the interfaces, round 6: it opened the search wrapper's file once, printing nothing, and used it once as a
  search tool; otherwise it searched batch files with plain, non-recursive `grep` over globs inside `upstream/`, and one
  count-only search printed "PROVENANCE.md: 2". It read the round-5 results (sealed-path lines and e-mail addresses
  filtered), which printed the round-5 simulation verifier's scratch folder and script names, none opened, and keyword
  searches over the round-1 to round-5 results printed parts of a few earlier findings. It printed the plan's
  lines 121-320, the headings of the plan and of the readability document and its "Writing" section; `README.md`
  lines 140-315, which hold the two RR1 sentences; `L1-FORMAT.md` lines 194-198, which hold the Korean station label;
  and the added lines of the `PROVENANCE.md` diff and its lines 280-418 (filtered), which name a test script of a
  clean-room script, commit subjects, a dump and agent A's scratch scripts, none opened. It hashed two of agent A's
  scratch scripts and the two generators without opening them, read the generator hunks of the path-limited diff, read
  the G01 to G08 and M01 to M08 vector files with its own Python, wrote model and check scripts in its scratch folder
  and compiled the headers; one `gcc -m32` attempt failed. It ran no program of the repository and no oracle. Some
  outputs went without the sealed-path filter (`git status`, `git log --oneline -3`, line counts, compiler versions);
  none held a sealed path.
- Verifier of L1 and the vectors, round 6: it printed the expected values of G08 and M08 before it wrote its own writer
  from `L1-FORMAT.md` section 10 alone, and read `gen_formats.py` (its definitions, lines 111-128 and its diff)
  afterwards. It used plain `grep` on several named batch files at once, and the search wrapper three times. It read
  batch text outside its lens, the plan's lines 121-320, the headings and the "Writing" section of the readability
  document, and parts of the round-5 results (filtered), whose incidents name an earlier verifier's scratch folders, not
  opened; a regex search over the round-1 to round-5 results printed fragments of three earlier findings; it printed
  `README.md` lines 201-206 cut at 150 characters, the start of the two RR1 sentences. Its own Python read every JSON
  vector file as a class (keys, counts and digests printed), and one print showed the oracle's script name from
  `l1/INDEX.json`; one traceback of its own code was printed. It hashed agent A's scratch scripts without opening them,
  ran `gen_vectors.py check` once and `gen_formats.py check` twice in the repository and once in a scratch copy, and ran
  no oracle. Some outputs went without the sealed-path filter (`git log --oneline -3`, branch names, hashes, line
  widths, counts); none held a sealed path.
- Verifier of writing and the clean room, round 6: one command of its own ran `git archive --help` with its output
  discarded; no archive was made. Its traceback search printed the two invented frame-header lines of
  the round-2 writing verifier, with counts, and the line numbers of the frame lines; it also printed
  the 17 workflow ids of the transcript, 50-character cuts of `PROVENANCE.md` lines 66-79, and the ids, descriptions,
  counters and expected sizes of G08 and M08. It probed agent A's transcript by program for "name.py:N" tokens and for
  strings in agent A's commands, printing counts, line numbers and booleans, and compared tokens with
  `docs/upstream-koryofront-licence-2026-12-05.md`, `examples/dec01/b0-carousel/protocol.md`, `core/PROVENANCE.md` and
  `core/SPEC.md` by program, printing none of their lines. One count-only search through the search wrapper printed two
  document names with counts; otherwise it used plain `grep` on batch files and a recursive `grep` over `upstream/`
  only, which printed fragments of `PROVENANCE.md` and `README.md` lines that name `contrib/kcbsdrm` and
  `/home/user/quarantine`, with no sealed path. It read the plan's lines 121-330, the readability
  document's lines 188-218 (its "Checks" section with the "Writing" section), two heading lines of `docs/glossary.md`,
  and the round-5 results (filtered), which printed earlier verifiers' scratch folders, harness paths, two `outside`
  folder names and the design panel's results path, none opened. It read line 15 of the two role-1 reports by path
  (lengths and booleans printed) and `README.md` lines 198-210 cut to 100 characters. It hashed agent A's scratch
  scripts, the search wrapper and the vector programs without opening them, and the five vector programs at seven
  commits through `git show`, and read every JSON vector file as a class. It ran `gen_formats.py check` and
  `gen_vectors.py check` in a scratch copy, deleted afterwards, and no oracle. Some outputs went without the sealed-path
  filter; none held a sealed path.
- Verifier of the simulation of section 4, round 6: it read the plan's lines 121-320, the round-5 results and the batch
  at commit `b849b3e`, with outputs filtered, used the search wrapper once, and printed the two RR1 lines cut
  to 200 characters. It wrote its model and batteries in its scratch folder from the page text alone and ran them with
  `python3 -I -B`; it stopped one of its own runs with `pkill` and ran it again smaller, and importing one of its own
  scripts ran that script's main code again. It ran no program of the repository and no oracle, and fetched nothing.
- Agent A, round 7: it read the round-6 verification results (sealed-path lines and e-mail addresses filtered) and
  searched its own transcript as section "Files read by agent A" says; that printed the name of a folder under
  `/home/user/quarantine` from the licence study, which it did not open. It changed `gen_formats.py`, ran it in its
  `write` and `check` modes, and ran `gen_vectors.py check`; it ran no oracle.
- Verifier of the interfaces, round 7: it searched batch files with `awk` loops over globs and plain `grep` over several
  named batch files at once, and used the search wrapper twice with its output limited to `upstream/` lines; it hashed
  the wrapper without opening it. It printed the plan's lines 121-232 and 277-330 (filtered), which name the nine
  clean-room scripts and the PWxDev files never read, and the round-6 results, some of them filtered for sealed paths
  only, which name earlier verifiers' scratch folders and scripts, none opened. It read `KCBS-ABI.md`, `KCBSD-CLI.md`
  and `KCBS-RECEIVER.md` in full and parts of the other pages, `README.md` lines 191-192 included, and the path-limited
  diff with its `gen_formats.py` hunk. Its own Python read the vector JSON files, and it built one C program of its own.
  It ran no program of the repository and no oracle. Some outputs went without the sealed-path filter (`git rev-parse`,
  hashes, compiler versions, counts); none held a sealed path.
- Verifier of L1 and the vectors, round 7: it wrote its G.192 and MIME writer and its mutation tests before it read
  `gen_formats.py` (its diff, its definitions, lines 108-134 and 383-399). It read the plan's headings and
  lines 121-200, 216-232 and 264-330, the headings and the "Writing" section of the readability document, parts of
  the round-6 results (filtered), and batch text outside its lens, among them `README.md` lines 196-204 cut
  at 200 characters, which end just before the RR1 sentences. It used plain `grep` on named files, `ls` on vector
  folders and the search wrapper three times (filtered, limited to `upstream/` lines). One print showed the oracle's
  script name from `l1/INDEX.json`, and one traceback of its own code was printed. Its own Python read the G.192 and
  MIME vector files as a class and the old G08 and M08 through `git show`; the round-6 incidents it read name an earlier
  verifier's scratch files, not opened. It hashed the five vector programs at nine commits and agent A's scratch scripts
  without opening them, ran `gen_vectors.py check` once in the background, which left an empty task output file of the
  harness that it did not open, and `gen_formats.py check` in the repository and in a scratch copy; it ran no oracle.
  Some outputs went without the sealed-path filter (`git status`, hashes, counts); none held a sealed path.
- Verifier of writing and the clean room, round 7: it printed the plan's lines 121-232 and 264-330 and the readability
  document's lines 188-208, the round-6 results and the round-5 simulation findings cut to 110 characters (filtered),
  which name earlier verifiers' scratch folders, harness paths, two `outside` folder names and the design panel's
  results path, none opened, and `README.md` lines 203-210 cut to 100 characters, the start of the RR1 sentences. A few
  git commands went without the sealed-path filter (`git status`, `git log --oneline -3`, two path-limited `git log`);
  none printed a sealed path. It used plain `grep` in loops over the batch pages and count-only searches over all of
  `upstream/`, and a search of `PROVENANCE.md` for "live-map" printed a line that names a file under
  `examples/dec05/live-map/prototypes/`. Its list-marker check printed 50-character cuts of `PROVENANCE.md` lines 66-79.
  It read `core/SPEC.md` by program only, line 15 of the two role-1 reports by path (lengths and booleans printed), and
  tested by `os.path` whether four link targets outside `upstream/` exist. In agent A's transcript it printed the two
  invented frame-header lines, the workflow ids and line numbers, five of agent A's commands cut
  to 300 characters, and 30 characters on each side of the eight "name.py:N" tokens. One of those contexts is a fragment
  of the part of `examples/dec05/live-map/README.md` that paraphrases the salvage rules, which its task forbade; it did
  not open that folder. Another is cut before the folder name under `/home/user/quarantine` in the licence study. It
  printed the path-limited diff of the spec pages, the vectors README and `gen_formats.py`, its generator hunk included,
  two heading lines of `docs/glossary.md`, and the ids, descriptions, counters, expected values and word-difference
  counts of G07 to G09, M08 and M09. It hashed agent A's scratch scripts and the vector programs by reading their bytes,
  ran `gen_formats.py check` once in the repository and ran no oracle. Some outputs went without the sealed-path filter
  (`ls`, hashes, counts); none held a sealed path.
- Verifier of the simulation of section 4, round 7: it read `KCBS-ABI.md` sections 1 to 8, parts of `README.md`,
  `L1-FORMAT.md`, `KCBSD-CLI.md` and `PROVENANCE.md`, the path-limited diff of the spec pages, the plan's lines 121-320,
  the "Writing" section of the readability document and the round-6 results (filtered). It printed `L1-FORMAT.md`
  line 196, which holds the Korean station label, while it checked line widths. It wrote its model and batteries in its
  scratch folder from the page text alone and ran them with `python3 -I -B`; it stopped one of its own runs with `pkill`
  and ran it again, and one crashed and was run again. It ran no program of the repository and no oracle, and fetched
  nothing.
- Agent A, round 8: it read the round-7 verification results, which held no sealed path and no e-mail address, and
  printed the incidents of all four lenses in full; they quote the fragments of `examples/dec05/live-map/README.md` and
  of the licence study named above, the two invented frame-header lines with transcript line numbers, workflow ids, a
  harness task-output path and earlier verifiers' scratch file names, none opened. It changed `gen_formats.py`, ran it
  in its `write` and `check` modes, and ran `gen_vectors.py check`; it ran no oracle.
- Verifier of the interfaces, round 8: it printed the plan's lines 121-170, 216-232 and 264-320 (filtered), which name
  the nine clean-room scripts and the PWxDev files never read, and the round-7 findings and the round-7 interfaces
  incidents (filtered, e-mail addresses masked), which name earlier verifiers' scratch scripts and folders, none opened.
  A search of `PROVENANCE.md` for hash lines printed the line of section "Black-box runs" that names the oracle's script
  and its hash; no source was shown. It read `KCBS-ABI.md`, `KCBSD-CLI.md` and `KCBS-RECEIVER.md` in full, parts of the
  other pages, and the path-limited diff with its `gen_formats.py` hunk; its own Python read the vector JSON files by
  glob. It used plain `grep` over several named batch files and over the glob `upstream/spec/*.md`, not the search
  wrapper, and hashed agent A's scratch scripts and the wrapper without opening them. It built C programs of its own and
  ran no program of the repository and no oracle. Some outputs went without the sealed-path filter (`git status`,
  `git log --oneline -3`, `git rev-parse`, hashes, compiler versions, `ls` of its scratch folder); none held a sealed
  path.
- Verifier of L1 and the vectors, round 8: it wrote its writer and mutation tests before it read `gen_formats.py` (its
  diff and lines 109-134). It printed the plan's headings and lines 121-320 (filtered), which name the nine clean-room
  scripts, the PWxDev files never read and a data file under `examples/`, not opened, and the headings and lines 188-208
  of the readability document. From the round-7 results it printed the id, severity and first 150 characters of every
  finding, seven findings in full and the round-7 L1 summary, checks and incidents, which name that verifier's scratch
  files and a harness task-output folder, not opened. Its batch reading included `PROVENANCE.md` lines 210-317, which
  name the oracle's script, its hash and the dump files, and `README.md` lines 209 and 211 cut at 90 characters, the
  start of the RR1 sentences. It used plain `grep` on named files, one `grep` over five batch pages, an `awk` loop over
  the batch pages and the search wrapper three times (filtered, limited to `upstream/` lines); its own Python read every
  vector file, set file and `INDEX.json` as a class. It hashed the five vector programs at ten commits, the wrapper and
  agent A's scratch scripts without opening them, ran `gen_vectors.py check` once in the background, which left a
  harness task-output file that it did not open, and `gen_formats.py check` in the repository and in a scratch copy; its
  width checker read `gen_formats.py` and `gen_vectors.py` as text after those tests; it ran no oracle. Some outputs
  went without the sealed-path filter (`git status`, `git log`, hashes, mutant results, counts, `ls`); none held a
  sealed path.
- Verifier of writing and the clean room, round 8: it printed the plan's lines 121-340 (filtered), which name the nine
  clean-room scripts, the PWxDev files never read, `contrib/kcbsdrm`, `/home/user/quarantine` and
  `examples/dec05/live-map/README.md`, and the readability document's lines 188-208. It printed the round-7 findings and
  incidents of all four lenses in full and IN6-1 of round 6 (filtered), which name earlier verifiers' scratch folders, a
  harness path and the two invented frame-header lines, and quote the fragments of `examples/dec05/live-map/README.md`
  and of the licence study named above, none opened. It printed the path-limited diff of the spec pages, the vectors
  README and `PROVENANCE.md` (e-mail addresses masked), without the `gen_formats.py` and JSON hunks; `KCBS-ABI.md`
  lines 1-66 and 132-520; `PROVENANCE.md` lines 210-330 and 425-450, which name the oracle's script, its hash, the dump
  paths and agent A's scratch scripts; one line of `PROVENANCE.md` that names a file under
  `examples/dec05/live-map/prototypes/`; and `README.md` lines 209 and 211 cut at 200 characters, the start of the RR1
  sentences. It used plain `grep` on batch files and on globs of `upstream/spec/*.md`, count-only searches over the
  tracked files of `upstream/`, and printed two heading lines of `docs/glossary.md`; its own Python read every JSON file
  under `upstream/vectors/` as a class. It printed the ids, descriptions, counters and frame and byte counts
  of G10, G11, M10 and M11; a sanity run printed six added batch lines, and two tracebacks of its own code were printed.
  It read `core/SPEC.md` by program only, line 15 of the two role-1 reports by path (lengths and booleans printed), and
  tested by `os.path` whether two link targets outside `upstream/` exist. In agent A's transcript it printed the two
  invented frame-header lines (14 of each), counts and line numbers of traceback markers and of "name.py:N" tokens,
  without context, and the workflow ids. It hashed agent A's scratch scripts, the search wrapper and the vector
  programs, compiled the headers, ran `gen_formats.py check` once and ran no oracle. A few git commands and other
  outputs went without the sealed-path filter (`git status`, `git log`, `git rev-parse`, hashes, counts); none held a
  sealed path.
- Verifier of the simulation of section 4, round 8: it read the batch pages it needed (`KCBS-ABI.md`, `L1-FORMAT.md`,
  `KCBSD-CLI.md`, `README.md` and the `EVS-PLUGIN.md` diff), the plan's lines 121-330, and the round-1 to round-7
  results through a search for one word (e-mail addresses filtered). It called the search wrapper once with a commit
  argument, which it refused, and then used plain `grep` on named batch files, sometimes two or three in one command. It
  ran a path-limited `git diff --stat` and `git status` (filtered); a foreground `sleep` was blocked. It wrote its model
  and batteries in its scratch folder from the page text alone and ran them with `python3 -I -B`. It ran no program of
  the repository and no oracle, and fetched nothing.
- Agent A, round 9: it read the round-8 verification results, which held no sealed path and no e-mail address, and
  printed the findings, checks and incidents of all four lenses in full; the incidents name the plan's mentions of the
  nine clean-room scripts, the oracle's script and hash from `PROVENANCE.md`, earlier verifiers' scratch files, harness
  paths and transcript line numbers, and quote again the fragment of `examples/dec05/live-map/README.md` named above,
  and the two invented frame-header lines, a workflow id, transcript line numbers of "name.py:N" tokens and the name of
  a file under `examples/dec05/live-map/prototypes/`, none opened. It ran `gen_formats.py check` and
  `gen_vectors.py check`; it ran no oracle.
- Verifier of the interfaces, round 9: it printed the plan's headings and lines 121-200, 216-232 and 264-320 (filtered),
  which name the nine clean-room scripts, `contrib/kcbsdrm`, `/home/user/quarantine`, the PWxDev files never read,
  `core/`, `examples/dec05/live-map/README.md` and `prototypes/`, and a data file under `examples/`, none opened, and
  the readability document's lines 188-208. It wrote the round-8 findings (filtered) to a scratch file and read it; they
  name earlier verifiers' scratch scripts, not opened. It read the path-limited diff of the spec pages (filtered; the
  `PROVENANCE.md` hunk without masking e-mail addresses, of which it held none) and `PROVENANCE.md` lines 300-330; a
  search for script and hash pairs printed two lines that name agent A's scratch scripts and their hashes. It read
  `README.md` in full, the RR1 sentences included, `KCBS-ABI.md` in full, and parts of the other pages and of `kcbs.h`.
  It used plain `grep` on named batch files and on globs of the batch pages, not the search wrapper, and hashed the
  eight scratch files that `PROVENANCE.md` names without opening them. It compiled C programs of its own and ran its own
  Python models; it ran no program of the repository and no oracle. Some outputs went without the sealed-path filter
  (`git status`, `git log`, `git rev-parse`, counts, compiler results, its model outputs); none held a sealed path.
- Verifier of L1 and the vectors, round 9: it wrote its writer and mutation tests before it read `gen_formats.py` (its
  definition and constant lines and lines 108-185) and the `g192_bytes` function of `kcbsvec.py`. It printed the plan's
  headings and lines 121-320 and the readability document's lines 188-208 (filtered), which name the nine clean-room
  scripts, `contrib/kcbsdrm`, the PWxDev files never read, `/home/user/quarantine` and a data file under `examples/`,
  none opened. From the round-1 to round-8 results it printed the id and location of every round-8 finding, three
  findings in full, its lens's round-8 summary, checks and incidents, and parts of earlier findings and incidents, which
  name earlier verifiers' scratch files and a harness task-output folder, not opened. Its batch reading included
  `PROVENANCE.md` lines 210-293, which name the oracle's script, its hash and the dump files, and exposure entries that
  name that script and `/home/user/quarantine`. It read `write_g192` by the prescribed command only. It used the search
  wrapper three times (filtered, limited to `upstream/` lines) and plain `grep` on named files and globs; its own Python
  read every vector file, set file and `INDEX.json` as a class and printed ids, counts and key names. It hashed the five
  vector programs at 11 commits, the wrapper and agent A's scratch scripts without opening them, ran
  `gen_vectors.py check` once in the background, which left a harness task-output file that it did not open, and
  `gen_formats.py check` once; it ran no oracle. Some outputs went without the sealed-path filter (`git status`,
  `git log`, the branch name, `ls` of the vector folders, hashes, counts); none held a sealed path.
- Verifier of writing and the clean room, round 9: it printed the plan's lines 121-340 (filtered), which name the nine
  clean-room scripts, the PWxDev files never read, `contrib/kcbsdrm`, `/home/user/quarantine`,
  `examples/dec05/live-map/README.md` and `prototypes/`, and a data file under `examples/`, none opened, and the
  readability document's lines 188-208. From the round-8 results it printed its lens's findings in full, the other
  findings with evidence cut at 1,500 characters, and the incidents of all four lenses in full
  (filtered, e-mail addresses masked); these name earlier verifiers' scratch files, a harness task-output path, a file
  under `examples/dec05/live-map/prototypes/`, transcript line numbers and a workflow id, hold the two invented
  frame-header lines, and quote the fragment of `examples/dec05/live-map/README.md` named above, none opened. The
  harness saved one of those prints as a tool-results file, which it did not open. It printed SIM7-5 of round 7, the
  full path-limited diff of `upstream/` (filtered), parts of the batch pages, `README.md` lines 209 and 211 cut
  at 140 characters (the start of the RR1 sentences), lines of `PROVENANCE.md` that name agent A's scratch scripts and
  their hashes, and two heading lines of `docs/glossary.md`. Its count-only searches over the tracked files of
  `upstream/` included the vector programs and printed file names and counts only; its licence and index scripts read
  every batch file by program, and a bug of its own first printed 20 vector file names as unlisted. It read
  `core/SPEC.md` by program only (the shared runs it printed are file paths, a generic phrase and a table header),
  line 15 of the two role-1 reports by path (lengths and booleans printed), and agent A's transcript by program: the two
  invented frame-header lines (16 of each) with 8 line numbers, counts of traceback markers and frame headers, the
  number of workflow ids, and the one id not yet in the table with its line number. It hashed agent A's scratch scripts
  and the search wrapper without opening them, ran `gen_formats.py check` once and ran no oracle. Some outputs went
  without the sealed-path filter (hashes, counts, scratch paths, `git rev-parse`); none held a sealed path.
- Verifier of the simulation of section 4, round 9: it wrote its model and batteries in its scratch folder from the page
  text alone and ran them with `python3 -I -B`; its battery of several receivers was killed twice by the out-of-memory
  killer, from a loop of its own, and ran again under a memory limit. One command that would have listed the top level
  of the scratch folder and hashed the search wrapper was denied by the permission system and printed nothing. Early
  outputs of its own scripts and output files, one process listing and background-task output files went without the
  sealed-path filter; they held model numbers and no sealed path. It ran no program of the repository and no oracle, and
  fetched nothing.
- Agent A, round 10: it read the round-9 verification results, which held no sealed path and no e-mail address, and
  printed the findings of all four lenses in full and their incidents; these name the plan's mentions of the nine
  clean-room scripts, the oracle's script by path, three data files under `examples/` (a source list and the two role-1
  reports), a file under `examples/dec05/live-map/prototypes/`, earlier verifiers' scratch files, harness paths,
  transcript line numbers and workflow ids, hold the two invented frame-header lines, and quote again the fragment of
  `examples/dec05/live-map/README.md` named above, none opened. It changed `gen_formats.py`, ran it in its `write` and
  `check` modes, and ran `gen_vectors.py check`; it ran no oracle. Its first run of its own L1 model in this round
  imported `kcbsvec.py` without `-B` and so wrote a `__pycache__` folder under `upstream/vectors/`, which it deleted
  before the commit.
- Verifier of the interfaces, round 10: it printed the plan's lines 121-200, 216-232 and 277-320 (filtered), which name
  the nine clean-room scripts, `contrib/kcbsdrm`, `/home/user/quarantine`, `examples/dec05/live-map/README.md` and
  `prototypes/`, KoryoFront and the PWxDev files never read, none opened. It printed the round-9 findings
  (filtered, e-mail addresses masked), which hold a workflow id, the name of a file under
  `examples/dec05/live-map/prototypes/` and paths under earlier verifiers' folders, not opened. It searched batch pages
  with plain `grep` over globs, not the search wrapper; its own Python read the G.192 and MIME vector files as a glob
  and printed the key structure of G11 and M11 with the first 100 characters of each `hex` value. It ran
  `gen_formats.py check` once, its own models and C programs under a memory limit, and no oracle. Some outputs went
  without the sealed-path filter (`git rev-parse`, `git cat-file`, `git status`, `find`, hashes, compiler results, `ls`
  of its scratch folder, its model outputs); none held a sealed path.
- Verifier of L1 and the vectors, round 10: it wrote its writer and mutation tests before it read `gen_formats.py` (its
  diff, its definition and constant lines and lines 108-136 and 166-186). It printed the plan's headings and
  lines 121-320 and the readability document's lines 188-208 (filtered), which name the nine clean-room scripts,
  `contrib/kcbsdrm`, the PWxDev files never read, `/home/user/quarantine` and a data file under `examples/`, none
  opened. From the round-9 results it printed the id and location of every finding, five findings in full and its lens's
  summary, checks and incidents, which name earlier verifiers' scratch files, a harness task-output folder and the
  oracle's script by name, not opened. Its batch reading included lines of `PROVENANCE.md` that name the oracle's script
  and its hash, and grep hits on `README.md` that printed the two RR1 sentences. It used the search wrapper once
  (filtered, limited to `upstream/` lines) and plain `grep` on named files; its own Python read every vector file, set
  file and `INDEX.json` as a class and printed ids, counts, key names and the descriptions of four vectors, and it saved
  the `bcfbbf9` versions of G11, M11 and the two `INDEX.json` files to its scratch folder with `git show`. It hashed the
  five vector programs at 12 commits, the wrapper and agent A's scratch scripts without opening them, ran
  `gen_vectors.py check` once in the background, which left a harness task-output file that it did not open, and
  `gen_formats.py check` twice, all under a memory limit; it ran no oracle. Some outputs went without the sealed-path
  filter (`git status`, `git log`, `git rev-parse`, hashes, mutant results, counts, `ls`); none held a sealed path.
- Verifier of writing and the clean room, round 10: it printed the plan's headings and lines 121-330 and the readability
  document's lines 188-208 (filtered), which name the nine clean-room scripts, the PWxDev files never read,
  `contrib/kcbsdrm`, `core/`, `/home/user/quarantine`, `examples/dec05/live-map/README.md` and `prototypes/` and a data
  file under `examples/`, none opened. From the round-9 results it printed its lens's findings in full, parts
  of 19 other findings, the evidence of five and the incidents of all four lenses in full
  (filtered, e-mail addresses masked); these name earlier verifiers' scratch files, harness paths, a file under
  `examples/dec05/live-map/prototypes/`, the role-1 report paths, the oracle's script path, workflow ids and transcript
  line numbers, and hold the two invented frame-header lines and quote again the fragment of
  `examples/dec05/live-map/README.md` named above, none opened. It printed the path-limited diff (filtered), parts of
  the batch pages, `README.md` lines 210 and 212 cut at 200 characters (the start of the RR1 sentences), and lines of
  `PROVENANCE.md` that name agent A's scratch scripts and hashes and the oracle's command, dump names and hashes. It
  used plain `grep` on named batch files and globs (one call carried a stray `-r` flag but was given only named files),
  and a Python walk over `upstream/` that printed counts and file names only; its licence and index scripts read every
  batch file by program. It read `core/SPEC.md` by program only (the shared runs it printed are file paths and a generic
  phrase), line 15 of the two role-1 reports by path (lengths, booleans and the first 8 and last 3 characters of the two
  `README.md` lines), and agent A's transcript by program: the two invented frame-header
  lines (16 copies and 2 escaped copies of each) with 9 line numbers, counts, the line count, the number of workflow ids
  and the one id not yet in the table. It hashed `gen_formats.py`, agent A's scratch scripts and the search wrapper
  without opening them, ran `gen_formats.py check` once and ran no oracle. Some outputs went without the sealed-path
  filter (`git status`, hashes, counts, its scratch listing, the transcript program outputs); none held a sealed path.
- Verifier of the simulation of section 4, round 10: every multi-line output went through the sealed-path filter. It
  hashed the search wrapper without opening it and printed the hash, searched single batch files with plain `grep` by
  path, and opened only `spec-verify-r9.json` of the writer's scratch files. A listing of its own round folder showed
  the name of a sibling verifier's folder, which it did not open, and a foreground `sleep` was blocked. It wrote its
  model and batteries from the page text alone and ran them with `python3 -I -B` under a memory limit; it ran no program
  of the repository and no oracle, and fetched nothing.
- Agent A, round 11: it read the round-10 verification results, which held no sealed path and no e-mail address, and
  printed the findings of all four lenses in full and their incidents; these name the plan's mentions of the nine
  clean-room scripts, the oracle's script by path, a data file under `examples/`, the role-1 report paths, a file under
  `examples/dec05/live-map/prototypes/`, earlier verifiers' scratch files, harness paths, transcript line numbers,
  workflow ids and the hash of the search wrapper, and hold the two invented frame-header lines, none opened. It ran
  `gen_formats.py check` and `gen_vectors.py check`; it ran no oracle.
- Verifier of the interfaces, round 11: it printed the plan's lines 121-200, 216-232 and 264-330 (filtered), which name
  the nine clean-room scripts, `scripts/test_recover_carousel_keys.py`, `contrib/kcbsdrm`, `/home/user/quarantine`,
  `examples/dec05/live-map/README.md` and `prototypes/`, KoryoFront, another excluded code base, the PWxDev files never
  read and a data file under `examples/`, none opened. From the round-10 results (filtered, e-mail addresses masked) it
  printed its lens's summary and findings, nine other findings in full and the ids and locations of all findings, which
  name earlier verifiers' scratch files, not opened; it searched the results of rounds 1 to 10 by program for one phrase
  and printed parts of two earlier findings. It printed the path-limited diff of `PROVENANCE.md` (filtered), which names
  agent A's scratch scripts with their hashes, workflow ids, the vector programs and, in words, the oracle's script and
  a file under `examples/dec05/live-map/prototypes/`, none opened, and lines of `README.md` that include the two RR1
  sentences. It searched batch pages with plain `grep` on named files and globs, not the search wrapper, hashed the
  wrapper and seven scratch scripts without opening them, and ran its own model under a memory limit; it stopped one
  long sweep of its own by its process name and ran a smaller one, and twice used a foreground `sleep 1` where the brief
  asks for a wait loop. Some outputs went without the sealed-path filter (`git status`, `git log`, hashes, diff counts,
  compiler results, its model outputs); none held a sealed path. It ran no oracle and no program of the repository, and
  fetched nothing.
- Verifier of L1 and the vectors, round 11: it printed the plan's headings and lines 121-320 and the "Writing" section
  of the readability document (filtered), which name the nine clean-room scripts, `contrib/kcbsdrm`,
  `/home/user/quarantine`, a data file under `examples/`, `examples/dec05/live-map/README.md` and `prototypes/`,
  KoryoFront, another excluded code base and the PWxDev files never read, none opened. From the round-10 results
  (filtered, e-mail addresses masked) it printed the id and location of every finding, three findings in full and its
  lens's summary, checks and incidents, which name earlier verifiers' scratch files, a harness task-output path and the
  oracle's script, none opened. Its batch reading printed, from `PROVENANCE.md`, the oracle's script name with its
  SHA-256, its command-line options and the six dump paths, and the docstring lines of a diff of agent A's
  `oracle_convert.py`, which name the oracle's output files; it read no other line of the vector programs and not the
  `write_g192` function. Its printed `PROVENANCE.md` diff named two clean-room scripts,
  `scripts/test_recover_carousel_keys.py`, `examples/dec05/live-map/README.md`, `prototypes/`, `/home/user/quarantine`
  and the KoryoFront licence document, none opened. It searched with the wrapper once (filtered, limited to `upstream/`
  lines) and with plain `grep` on named files. Its own Python read every vector file, set file and `INDEX.json`, and the
  six bundled dumps at the paths that the recorded vectors list after checking their SHA-256, and printed ids, counts,
  booleans, lengths and digest prefixes; one traceback of its own code was printed, filtered. It ran
  `gen_vectors.py check` once in the background, which left a harness task-output file that it did not open,
  `gen_formats.py check` twice and `gen_vectors.py inputs` into its scratch folder, deleted after use, all under a
  memory limit; it ran no oracle. Some outputs went without the sealed-path filter (`git status`, `git log`, hashes,
  counts, `ls` of its scratch folder); none held a sealed path.
- Verifier of writing and the clean room, round 11: it printed the plan's headings and lines 121-330 and the readability
  document's lines 188-208 (filtered), which name the nine clean-room scripts, `scripts/test_recover_carousel_keys.py`,
  `contrib/kcbsdrm`, `core/`, `/home/user/quarantine`, `examples/dec05/live-map/README.md` and `prototypes/`,
  KoryoFront, another excluded code base, the PWxDev files never read, `scripts/group_key_audit.py` and a data file
  under `examples/`, none opened. From the round-10 results (filtered, e-mail addresses masked) it printed finding ids
  and severities, eleven findings in full and the incidents of all four lenses, which name earlier verifiers' scratch
  files, a harness path, the oracle's script, the role-1 report paths, a file under
  `examples/dec05/live-map/prototypes/`, workflow ids, transcript line numbers and the wrapper's hash, and hold the two
  invented frame-header lines, none opened; the round-9 results it read by program, printing counts only. It printed the
  path-limited diff of `upstream/` (filtered), parts of the batch pages, and lines 210 and 212 of `README.md` cut
  at 200 characters (the start of the RR1 sentences). It searched with plain `grep` on named files and with programs
  over the batch files that printed licence strings, counts and file names; it read `core/SPEC.md` by program only and
  printed batch lines, line 15 of the two role-1 reports by path (lengths and booleans), and agent A's transcript by
  program: the two invented frame-header lines with their counts, other counts, two transcript line numbers and the one
  workflow id not yet in the table. It hashed agent A's scratch scripts and the wrapper without opening them, ran
  `gen_formats.py check` once and ran no oracle. Some outputs went without the sealed-path filter (`git status`, hashes,
  counts, its scratch listing, the transcript counts); none held a sealed path.
- Verifier of the simulation of section 4, round 11: one command that would have listed the top level of the scratch
  folder was denied by the permission system and printed nothing; it ran again without the listing. It opened nothing
  under `contrib/` or `/home/user/quarantine`, no clean-room script, no code in `core/`, no example and no earlier
  verifier's folder, and hashed the search wrapper without opening it. It wrote its model and batteries from the page
  text in its own folder, ran no oracle and fetched nothing.
- Agents of the lag-condition design workflow, round 11: they kept agent A's reading limits and had a list of files to
  read: the page, item 23 of `README.md` and three paragraphs of this file at commit `1957812`, the results of
  rounds 7 to 11, and the round-11 simulation verifier's model, which they copied into their own folders; each attacker
  also read the design it attacked, and the judge read the three designs and the three attacks and worked in a copy of
  the break-window attacker's model folder. Their brief asked for no list of incidents; their results name no sealed
  path, no e-mail address and no file outside that list and their own folders, and one attacker says that it did not
  open the designer's folder, which was not on its list.
- Agent A, round 12: it read the round-11 verification results and the results of the design workflow, which held no
  sealed path and no e-mail address. From the round-11 results it printed the findings of all four lenses and their
  incidents in full; these name the plan's mentions of the nine clean-room scripts, `contrib/kcbsdrm`,
  `/home/user/quarantine`, KoryoFront, another excluded code base, the PWxDev files never read, the oracle's script by
  path, a data file under `examples/`, the role-1 report paths, `examples/dec05/live-map/README.md` and `prototypes/`
  with a file under it, `scripts/test_recover_carousel_keys.py`, `scripts/group_key_audit.py`, the KoryoFront licence
  document, earlier verifiers' scratch files, harness paths, transcript line numbers, workflow ids and the hash of the
  search wrapper, none opened. It listed the files of the round-11 simulation verifier's folder and read
  lines 207 to 330 of its `sim.py`, and from the design results it printed the three attacks' summaries and violations
  and the judge's text, which name the design agents' scratch files, not opened. It ran `gen_formats.py check` and
  `gen_vectors.py check`; it ran no oracle.
- Verifier of the interfaces, round 12: it printed the plan's lines 121-330 (filtered), which name the nine clean-room
  scripts, `scripts/test_recover_carousel_keys.py`, `contrib/kcbsdrm`, `/home/user/quarantine`, KoryoFront, another
  excluded code base, the PWxDev files never read, `core/`, `scripts/group_key_audit.py`,
  `examples/dec05/live-map/README.md` and `prototypes/`, and a data file under `examples/`, none opened. It printed
  all round-11 findings (filtered, e-mail addresses masked), which name earlier verifiers' scratch files, not opened,
  and the path-limited diff of `upstream/` (filtered), which names agent A's scratch scripts and hashes, workflow ids,
  the lines of the round-11 simulation verifier's `sim.py` that agent A read and `examples/dec05/live-map/README.md`,
  and, in the exposure entries, two clean-room scripts, `contrib/kcbsdrm`, `/home/user/quarantine`, KoryoFront and
  `prototypes/`, none opened. It printed `README.md` in full, with the two RR1 sentences, and parts of `L1-FORMAT.md`.
  It hashed the search wrapper and two scratch scripts without opening them, and searched batch files with plain `grep`;
  one call carried a stray `-r` flag but was given only named files and globs under `upstream/`. It read the six bundled
  dumps at the paths that the recorded vectors list, after checking their SHA-256, with its own parser, and printed
  counters, record indices and counts. One traceback of its own one-line code went to standard error without the filter;
  it named only a vector file. Some outputs went without the sealed-path filter (`git rev-parse`, hashes, compiler
  results, its model outputs); none held a sealed path. It ran its own model under a memory limit, no oracle and no
  program of the repository, and fetched nothing.
- Verifier of L1 and the vectors, round 12: it printed the plan's headings and lines 121-320 and the readability
  document's lines 188-208 (filtered), which name the nine clean-room scripts, `contrib/kcbsdrm`,
  `/home/user/quarantine`, a data file under `examples/`, `examples/dec05/live-map/README.md` and `prototypes/`,
  KoryoFront, another excluded code base, the PWxDev files never read and `scripts/test_recover_carousel_keys.py`, none
  opened. From the round-11 results (filtered; not masked for e-mail addresses, and none appeared) it printed the id and
  location of every finding, three findings in full and its lens's summary, checks and incidents, which name earlier
  verifiers' scratch files, the round-11 simulation verifier's `sim.py`, the design agents' files, workflow ids, a
  harness task-output path and the oracle's script, none opened. Its batch reading printed the oracle's script name with
  its SHA-256 and options and the six dump paths and hashes, and, in the `PROVENANCE.md` diff, the names of two
  clean-room scripts, `scripts/test_recover_carousel_keys.py`, `examples/dec05/live-map/README.md` and `prototypes/`,
  the KoryoFront licence document, `/home/user/quarantine` and `contrib/kcbsdrm`, none opened. It read `dumps/README.md`
  (filtered), which names `core/SPEC.md`, a test file in `core/`, two other READMEs and files under `examples/`, none
  opened. It used the search wrapper once (filtered, with `PROVENANCE.md` lines dropped), which printed one line each
  from three documents, three READMEs under `examples/` and batch pages. One traceback of its own code was printed,
  filtered. Its own Python read the vector files, set files and `INDEX.json` files, and the six bundled dumps at the
  vector-named paths after checking their SHA-256, and printed ids, counts, counters, record indices, booleans, lengths
  and digest prefixes. It ran `gen_vectors.py check` once in the background and `gen_formats.py check` once, under a
  memory limit; it stopped one background run of its own and ran a smaller one, and left harness task-output files that
  it did not open. It ran no oracle. Some outputs went without the sealed-path filter (`git status`, `git log`, hashes,
  counts, `ls` of its scratch folder); none held a sealed path.
- Verifier of the simulation of section 4, round 12: it read the results of rounds 7 to 11 and printed extracts
  (filtered, e-mail addresses masked), searched single batch files with plain `grep`, ran only path-limited git
  commands, and opened nothing outside its list; it did not read the "Writing" section of the readability document. It
  wrote its model and batteries in its own folder and ran them with `python3 -I -B` under a memory limit, the longest
  for 17.5 min; it ran no oracle and fetched nothing.
- Verifier of writing and the clean room, round 12: it printed the plan's headings and lines 121-320 and the readability
  document's lines 188-208 (filtered), which name the nine clean-room scripts, `scripts/test_recover_carousel_keys.py`,
  `contrib/kcbsdrm`, `core/`, `/home/user/quarantine`, `examples/dec05/live-map/README.md` and `prototypes/`,
  KoryoFront, another excluded code base, the PWxDev files never read, `scripts/group_key_audit.py` and a data file
  under `examples/`, none opened. From the round-11 results (filtered, e-mail addresses masked) it printed finding ids,
  twelve findings in full or in part and the incidents of all four lenses, which name two clean-room scripts,
  `scripts/test_recover_carousel_keys.py`, `contrib/kcbsdrm`, `/home/user/quarantine`, the live-map README and
  `prototypes/` with a file under it, KoryoFront, another excluded code base, the PWxDev files, a data file,
  the role-1 report paths, the KoryoFront licence document, a harness path, workflow ids, transcript line numbers and
  the wrapper's hash, none opened. From the design results (filtered, e-mail addresses masked) it printed the judge's
  text, the attacks' verdicts, summaries and run counts and a list of the file names they hold, none opened. It printed
  the path-limited diff of `upstream/` (filtered), whose `PROVENANCE.md` part names two clean-room scripts,
  `contrib/kcbsdrm`, `/home/user/quarantine`, KoryoFront, the live-map README and `prototypes/`, none opened, parts of
  the batch pages, and the first 80 characters of lines 210 and 212 of `README.md` (the start of the RR1 sentences). It
  searched with plain `grep` on named batch files and counted by program over every batch file; one printed structure of
  an `INDEX.json` showed the oracle's script path. It read `core/SPEC.md` by program only and printed the batch words of
  shared runs (a docs path, dump names, two generic phrases and the live-map README path), line 15 of the
  two role-1 reports by path (lengths, offsets, booleans and a 6-character prefix), and agent A's transcript by program:
  the two invented frame-header lines with their counts, a classification of where they sit, counts and the first
  transcript lines of three workflow ids; `test -e` showed that the two invented paths do not exist. It hashed the
  wrapper (and printed its hash), the scratch scripts and `gen_formats.py` without opening them, ran
  `gen_formats.py check` once and ran no oracle. Some outputs went without the sealed-path filter (counts, hashes, the
  frame classification, the id comparison); none held a sealed path.
- Agent A, round 13: it read the round-12 verification results, which held no sealed path and no e-mail address, and
  printed the findings of all four lenses in full and their incidents; these name the plan's mentions of the nine
  clean-room scripts, `contrib/kcbsdrm`, `/home/user/quarantine`, KoryoFront, another excluded code base, the PWxDev
  files never read, `examples/dec05/live-map/README.md` and `prototypes/`, the oracle's script, a data file under
  `examples/`, the files that `dumps/README.md` names, `scripts/test_recover_carousel_keys.py`,
  `scripts/group_key_audit.py`, `core/` and a test file in it, the KoryoFront licence document, the role-1 report paths,
  the design workflow's folder and scripts, two documents and three READMEs under `examples/` that a verifier's search
  printed, earlier verifiers' scratch files, harness paths, transcript line numbers, workflow ids and the wrapper's
  hash, none opened. It read the six bundled dumps with its own model to check the repeat facts of IN12-3 and L112-1. It
  ran `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1 model and the header compilations;
  it ran no oracle.
- Verifier of the interfaces, round 13: it printed the plan's lines 121-232 and 277-320 (filtered), which name the
  clean-room scripts and the other excluded material as in earlier rounds, none opened; it did not open the readability
  document. It printed the round-12 findings of the interfaces and simulation lenses and ten findings of the other two
  (filtered, e-mail addresses masked); the harness saved that filtered output to a tool-results file of the writer's
  session folder, which the verifier then read, a file outside its scratch folder that it did not write. It printed the
  path-limited diff 8747a83..100b74e of four pages (filtered), path-limited `git diff --stat` of `upstream/` and the
  headers, and commit subjects, and read parts of six batch pages. It searched named files with plain `grep`, hashed
  none of the named scratch scripts, wrote its models in its own folder and ran them with `python3 -I -B` under a memory
  limit and a timeout, each under 20 min. One traceback of its own script was printed. It ran no oracle and no program
  of the repository.
- Verifier of L1 and the vectors, round 13: it printed six round-12 findings in full (filtered) and two tracebacks of
  its own one-line code (filtered), which name only its code and a guessed vector name. One `git diff --name-only` call
  used the pathspec '*.h', which covers headers anywhere, `core/` included; its output was empty and filtered. It ran
  `git ls-files upstream/` and `git log --oneline -3 -- upstream/vectors/` (three commit subjects), and four searches
  with the wrapper, cut to `upstream/` lines and filtered. Printed `PROVENANCE.md` lines named the oracle's script path,
  SHA-256 and options, `contrib/kcbsdrm`, `examples/` and `dumps/README.md`, none opened. It read the six bundled dumps
  at the vector-named paths after checking their SHA-256 and printed counters, record indices, packet flags, booleans
  and two FNV-1a (Fowler-Noll-Vo, variant 1a) digests of made-up bodies. It ran `gen_vectors.py check` in the
  background, leaving a harness task-output file that it did not open, and `gen_formats.py check`, without opening their
  source; the heavier runs had a memory limit. It printed line 199 of `L1-FORMAT.md`, which holds the Korean label. It
  ran no oracle.
- Verifier of the simulation of section 4, round 13: it read the results of rounds 7 to 12 at their named paths and
  printed extracts with the e-mail filter, filtered every multi-line output, and opened nothing outside its list. It
  wrote its model and batteries in its own folder and ran them with `python3 -I -B` under a memory limit
  of 8,000,000 kB, each for at most 1,150 s; one battery reached that limit after 597 of 600 runs. It discarded the
  results of a first version of its battery builder, which had bugs of its own. It ran no oracle and no test suite.
- Verifier of writing and the clean room, round 13: it printed the plan's headings and lines 121-340 and the readability
  document's headings and lines 188-218 (filtered), which hold that document's "Checks" section as well as "Writing",
  more than the one section its brief allowed. The plan lines name the nine clean-room scripts and their tests,
  `scripts/test_recover_carousel_keys.py`, `contrib/kcbsdrm`, `/home/user/quarantine`, KoryoFront, another excluded code
  base, the PWxDev files never read, `core/`, `scripts/group_key_audit.py`, the live-map README and `prototypes/`, a
  data file under `examples/`, `docs/upstream-hosts-2026-12-05.md` and a C file under `scripts/`, none opened. The
  permission system refused one command, which printed nothing: a diff stat of everything outside `upstream/`, near the
  rule against whole-commit listings; it then used only the path-limited stat. From the round-12 results
  (filtered, e-mail addresses masked) it printed every WR12 finding, fifteen findings of other lenses in part, the
  simulation lens's summary and checks and the incidents of all four lenses, which name the files that
  the round-12 entries above name and earlier verifiers' scratch files, none opened. From the design results (filtered,
  e-mail addresses and paths masked) it printed the key structure, the judge's tests and open limits and the attacks'
  lines on the sweep k6, tightness and run totals, which name the agents' script names, not opened. It printed the
  path-limited diff of `upstream/` (filtered), whose `PROVENANCE.md` part names two clean-room scripts,
  `scripts/test_recover_carousel_keys.py`, `contrib/kcbsdrm`, `/home/user/quarantine`, KoryoFront, another excluded code
  base, the PWxDev files, the live-map README and `prototypes/`, the KoryoFront licence document,
  `scripts/group_key_audit.py`, `core/`, the oracle's script, an earlier verifier's `sim.py`, workflow ids and agent A's
  `model/l1model.py`, none opened; and parts of four batch pages, among them 70-character prefixes of the lines that
  hold the two RR1 sentences and about 50 characters of each from a search. It searched named batch files with plain
  `grep`, counted over the batch files by program, and read the vector, set and `INDEX.json` files by program (counts,
  key names, types and licence strings). It read `core/SPEC.md` by program only and printed one shared run of 5 words,
  line 15 of the two role-1 reports by path (lengths, booleans, offsets and character codes of a 6-character prefix),
  and agent A's transcript by program: the two invented frame-header lines with their counts (20 each), totals, and the
  workflow-id comparison. It hashed seven scratch scripts and the wrapper without opening them and printed 16-character
  hash prefixes, ran `gen_formats.py check` once under a memory limit and ran no oracle. Some outputs went without the
  sealed-path filter (`git status`, `git log`, counts, hash prefixes, `test -e` results, the id comparison); none held a
  sealed path.
- Agent A, round 14: it read the round-13 verification results, which held no sealed path and no e-mail address, and
  printed the findings and incidents of all four lenses in full (filtered, e-mail addresses masked, the other excluded
  code base's author handle masked); these name the excluded material that the plan names, a harness tool-results file,
  the oracle's script, `contrib/kcbsdrm`, `examples/`, `dumps/README.md`, `docs/upstream-hosts-2026-12-05.md`, a C file
  under `scripts/`, the role-1 report paths, earlier verifiers' scratch files, the design agents' script names, the
  design workflow's folder and results file, the search wrapper, harness task-output files, workflow ids, the `outside/`
  folder of extracts, and the consult briefing document and three READMEs under `examples/`, none opened. It printed the
  lines of the design results that mention the sweep k6 (paths masked). It read the six bundled dumps with its own model
  to check L113-1. It ran `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1 model and the
  header compilations; it ran no oracle.
- Verifier of the interfaces, round 14: a background command of its own ran its second job in the repository directory
  instead of its scratch folder and wrote a stray untracked file to the repository root, which held only a Python error
  and the word "done". It printed the file (filtered) and deleted it, and `git status` was then empty; nothing was
  committed. It read `KCBS-ABI.md` and part of `L1-FORMAT.md` with a file-reading tool whose output does not pass
  through the sealed-path filter; a count by program afterwards found no sealed path in either. It printed the plan's
  headings and lines 121-233 and 277-320 (filtered), which name the clean-room scripts and the other excluded material
  as in earlier rounds, all round-13 findings (filtered, e-mail addresses masked), which name earlier verifiers' scratch
  files and lines of the design results, and the path-limited diff 100b74e..ecaeb88 of `upstream/`
  (filtered, e-mail addresses masked), whose `PROVENANCE.md` part names the excluded material as in
  the round-13 entries, none opened. It printed parts of the batch pages, and of the RR1 lines of `README.md` only their
  length. It read the dump of recorded vector R05 with its own code after checking its SHA-256, and printed record
  indices, packet flags and booleans. It searched named batch files with plain `grep`, did not use the search wrapper
  and did not open the readability document. It wrote its models in its own folder and ran them with `python3 -I -B`
  under a memory limit and a timeout, each under 2 min. It read the recorded vector R05 at its named path and printed
  its keys and its sources entry, with the dump path and SHA-256. Some outputs went without the sealed-path filter
  (compiler results, `git status` and `git log`, listings of its folder, model outputs, `ps`, counts and the dump
  check); none held a sealed path. It ran no oracle and no program of the repository.
- Verifier of L1 and the vectors, round 14: it printed the plan's lines 121-320 (filtered), which name the clean-room
  scripts and the other excluded material as in earlier rounds, and from the round-13 results
  (filtered, e-mail addresses masked) the id, severity and location of every finding and 13 findings in full, which name
  earlier verifiers' scratch files, none opened; it did not open the readability document. It printed the path-limited
  diff 100b74e..ecaeb88 of `upstream/` (filtered, e-mail addresses masked), which names the excluded material as in
  the round-13 entries, and parts of the batch pages, which name the oracle's script with its SHA-256 and options,
  `core/SPEC.md`, files under `examples/`, `dumps/README.md` and agent A's scratch scripts, none opened. A summary of
  the recorded vectors printed the start of `recorded/INDEX.json`, with the oracle's script path. It searched named
  batch files and globs under `upstream/` with plain `grep` and did not use the search wrapper. It hashed the wrapper
  and the seven scratch scripts that this file names without opening them. It read the six bundled dumps at the
  vector-named paths after checking their SHA-256, and printed counters, record indices, packet flags, booleans and
  counts. It ran `gen_vectors.py check` once in the background, leaving a harness task-output file that it did not open,
  and `gen_formats.py check` once, under a memory limit, without opening their source. One traceback of its own script
  was printed (filtered). Some outputs went without the sealed-path filter (`git branch`, hashes, line counts, its
  scratch listing, a count); none held a sealed path. It ran no oracle.
- Verifier of the simulation of section 4, round 14: it searched the named batch pages with plain `grep -n` instead of
  the search wrapper, filtered, and ran `find` twice inside `upstream/`, to locate pages after a wrong path and for the
  `__pycache__` check, filtered. It stopped one background run of its own with a pattern that matched only that run and
  ran a smaller one; the harness refused one foreground `sleep`. The round-11 results that it read name an earlier
  verifier's folder, not opened. It read the results of rounds 7 to 13 at their named paths with the e-mail filter and
  opened nothing outside its list. It wrote its model and batteries in its own folder and ran them with `python3 -I -B`
  under a memory limit, in the background with timeouts under 1,180 s. It ran no oracle and fetched nothing.
- Verifier of writing and the clean room, round 14: it printed the plan's headings and lines 121-320 and the readability
  document's headings and lines 188-208 (filtered), which name the excluded material as in earlier rounds, none opened.
  It ran one `git diff --numstat` over everything outside `upstream/`, near the rule against whole-commit listings,
  which printed only the count 0; its other git commands were path-limited, except `git log --oneline -3`, and one
  pickaxe search printed one commit hash. It printed the path-limited diff 100b74e..ecaeb88 of `upstream/` (filtered;
  only its last part also e-mail-masked, and the batch holds no e-mail address), whose `PROVENANCE.md` part names the
  excluded material as in the round-13 entries, none opened; the harness saved one printed part to a tool-results file
  of the writer's session folder, which it did not open. It printed parts of the batch pages, and from
  the round-13 results (filtered, e-mail addresses masked) the findings of its lens, the issue and fix of other lenses'
  findings and the incidents of all four lenses, which name the excluded material, another excluded code base's author
  handle (not masked), earlier verifiers' scratch files, the design results, the `outside/` folder, harness paths,
  workflow ids and the search wrapper, none opened. From the round-12 results and the design results (filtered, e-mail
  addresses and paths masked) it printed the issues of four findings and the lines on k6 and tightness. It read line 15
  of the two role-1 reports by path and printed lengths and booleans, read `core/SPEC.md` by program only and printed
  one shared run of 5 words, and read agent A's transcript by program: the two invented frame-header lines with their
  counts (22 each), totals, transcript line numbers, the "name.py:N" tokens counted by script name, which name two
  clean-room scripts, and the workflow-id comparison. It counted by program over every file under `upstream/` for sealed
  paths, e-mail addresses, the quarantine path and the nine clean-room script names, printing counts, file names and one
  line number. It hashed agent A's scratch scripts and the wrapper without opening them, ran `gen_formats.py check` once
  under a memory limit and ran no oracle. One traceback of its own code went to standard error without the filter; it
  named only its code and two guessed vector paths. Some outputs went without the sealed-path filter (`git status`,
  counts, hash prefixes, `test -e` results, the id comparison); none held a sealed path.
- Agent A, round 15: it read the round-14 verification results, which held no sealed path and no e-mail address, and
  printed the findings of all four lenses in full and their incidents (filtered, e-mail addresses masked, the other
  excluded code base's author handle masked); these name the excluded material that the plan names, the oracle's script,
  `core/SPEC.md`, files under `examples/`, `dumps/README.md`, the role-1 report paths,
  `docs/upstream-hosts-2026-12-05.md`, a C file under `scripts/`, the consult briefing document, harness tool-results
  and task-output files, earlier verifiers' scratch files, the design results, the design panel's and design workflow's
  folders, the design agents' script names, the `outside/` folder, transcript line numbers, workflow ids and the search
  wrapper, none opened; they also hold the two invented frame-header lines. It read the six bundled dumps with its own
  model to check L114-2. It ran `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1 model and
  the header compilations; it ran no oracle.
- Verifier of the interfaces, round 15: it read `KCBS-ABI.md` with a file-reading tool whose output does not pass
  through the sealed-path filter; a count by program afterwards found no sealed path in it. It printed the plan's
  headings and lines 121-232 and 264-330 (filtered), which name the clean-room scripts and the other excluded material
  as in earlier rounds, none opened. From the round-14 results (filtered, e-mail addresses masked) it printed the
  findings of its own lens and of the simulation lens in full and the L1 and writing findings in its area, which name
  earlier verifiers' scratch scripts and folders, none opened. It printed the path-limited diff ecaeb88..00d284b of
  `upstream/` (filtered, its `PROVENANCE.md` part also e-mail-masked), which names the excluded material as in
  the round-14 entries, agent A's scratch scripts, the design workflow and an earlier verifier's `sim.py`, none opened;
  the harness saved one long printed part to a tool-results file of the session folder and showed a filtered preview,
  and it did not open that file. It hashed the eight scratch files that this file names without opening them, searched
  named batch files with plain `grep`, did not use the search wrapper and did not open the readability document. It
  wrote its models in its own folder and ran them with `python3 -I -B` under a memory limit and timeouts; three
  tracebacks of its own scripts were printed, one background run hit its timeout and was run again smaller, and it read
  the harness task-output files of its own background jobs. Some outputs went without the sealed-path filter
  (`git status`, `git log --oneline -3`, `git branch`, hashes, `nproc` and `free`, compiler outputs, model results and a
  `ps` listing that showed other agents' command lines); none held a sealed path. It ran no oracle and no program of the
  repository, and created nothing in the repository.
- Verifier of L1 and the vectors, round 15: it printed the plan's lines 121-200 and 216-320 (filtered), which name the
  clean-room scripts and the other excluded material as in earlier rounds, none opened; it did not open the readability
  document. From the round-14 results (filtered) it printed the id, severity and location of every finding
  and 13 findings in full, and a search of the round-11 to round-14 results printed parts of 18 entries
  (filtered, e-mail addresses masked); these name earlier verifiers' scratch files and folders, none opened. It printed
  the path-limited diff ecaeb88..00d284b of `upstream/` (filtered) and parts of the batch pages, which name the oracle's
  script with its SHA-256 and options, `core/SPEC.md`, files under `examples/` and `docs/`, `dumps/README.md`, the dump
  paths, workflow ids and agent A's scratch scripts, none opened apart from the dumps. It read the vector, set and
  `INDEX.json` files by program, printing the recorded vectors' ids, dump paths, SHA-256, reports and digests, and read
  the six bundled dumps with its own code after checking their SHA-256, printing record indices, packet flags, phases
  and counters. It listed `upstream/` with a path-limited `git ls-files` and `ls`, hashed the eight scratch scripts that
  this file names without opening them, and searched named batch files with plain `grep`. It ran `gen_vectors.py check`
  once in the background, leaving a harness task-output file that it did not open, and `gen_formats.py check` once,
  under a memory limit, without opening their source. Some outputs went without the sealed-path filter (listings of its
  own status files, hashes, line counts, `pgrep` with its own command line, `find` and `git status`); none held a sealed
  path. It ran no oracle.
- Verifier of the simulation of section 4, round 15: it piped every multi-line output through the sealed-path filter.
  It read the round-12 to round-14 results with the e-mail filter and did not open earlier verifiers' folders or the
  design folders and results. It hashed the search wrapper without opening it and used it for searches of tracked
  documents. It ran one path-limited, filtered `git blame` on the two lines of `README.md` that hold the RR1 sentences,
  near the rule against whole-commit listings, and otherwise path-limited diffs and `git show` of single paths. It
  wrote its model and batteries in its own folder from the page text and ran them with `python3 -I -B` under a memory
  limit, in the background with timeouts under 20 min. It ran no oracle and fetched nothing.
- Verifier of writing and the clean room, round 15: it printed the plan's headings and lines 121-340 and the readability
  document's headings and lines 188-208 (filtered), which name the excluded material as in earlier rounds, among them
  another excluded code base, a data file under `examples/`, the PWxDev review note, `docs/upstream-hosts-2026-12-05.md`
  and a C file under `scripts/`, none opened. From the round-14 results (filtered, e-mail addresses masked) it printed
  the per-lens counts, the issue and fix of every finding, the incidents of all four lenses in full and sentences around
  run counts, which name the excluded material, that code base's author handle (not masked), earlier verifiers' scratch
  folders and files, the design results and folders, the `outside/` folder, the design agents' script names, the two
  invented frame-header lines, transcript line numbers, workflow ids, the search wrapper, harness paths, a stray file
  path in the repository root, `core/test_core.py`, a DecDRM source file name, the role-1 report paths and files under
  `examples/`, none opened; the harness saved one long printed part to a tool-results file of the writer's session
  folder, which it did not open. It printed the path-limited diff ecaeb88..00d284b of `upstream/` (filtered), whose
  `PROVENANCE.md` part names two clean-room scripts and the excluded material as in the round-14 entries, none opened,
  and parts of the batch pages, `upstream/README.md` in full; one print cut to 140 characters showed the
  first 134 characters of each of the two RR1 lines of `README.md`. It read line 15 of the two role-1 reports by path
  and printed lengths and booleans, read `core/SPEC.md` by program only and printed one shared run of 5 words, and read
  agent A's transcript by program: the two invented frame-header lines with their counts (24 each), totals, transcript
  line numbers and the workflow-id comparison. It hashed agent A's scratch scripts and the wrapper without opening them,
  read the `INDEX.json` and vector files by program, ran `gen_formats.py check` once under a memory limit and ran no
  oracle. It searched named batch files and a glob of the batch pages with plain `grep`, and counted by program over
  every file under `upstream/`. Its git commands were path-limited, except `git log --oneline -3`, which printed three
  commit subjects (filtered), `git status` and `git rev-parse`; one `git blame` printed two commit hash prefixes. Some
  outputs went without the sealed-path filter (`git status`, counts, hash prefixes, `test -e` results, the id
  comparison, line numbers, the `INDEX.json` key structure and listings of `upstream/` and of its folder); none held a
  sealed path.
- Agent A, round 16: it read the round-15 verification results, which held no sealed path and no e-mail address, and
  printed the findings and incidents of all four lenses in full (filtered, e-mail addresses masked, the other excluded
  code base's author handle masked); these name the excluded material that the plan names, two clean-room scripts, the
  oracle's script, `core/SPEC.md` and `core/test_core.py`, files under `examples/` and `docs/`, the role-1 report
  paths, `docs/upstream-hosts-2026-12-05.md`, a C file under `scripts/`, a DecDRM source file name, harness
  tool-results and task-output files, earlier verifiers' scratch folders and files, the design results and folders,
  the design agents' script names, the `outside/` folder, the two invented frame-header lines, transcript line
  numbers, workflow ids, a stray file path in the repository root and the search wrapper, none opened. Its search of
  its own session transcript for an earlier command printed that command with the author handle, and a fragment of
  the round-13 incidents (filtered). It ran `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and
  L1 model and the header compilations; it ran no oracle.
- Verifier of the interfaces, round 16: it printed the plan's headings and lines 121-200, 216-232 and 264-320
  (filtered), which name the clean-room scripts, `contrib/kcbsdrm`, `/home/user/quarantine` and the other excluded
  material as in earlier rounds, none opened. It printed every lens's round-15 results in full
  (filtered, e-mail addresses masked), which name earlier verifiers' scratch folders and scripts, the design folders and
  results and the `outside/` folder, none opened; one parse printed a traceback of its own one-line script. It printed
  the path-limited diffs 00d284b..3fb558e of the six changed pages (filtered, e-mail addresses masked), whose
  `PROVENANCE.md` part names the excluded material as in earlier rounds, none opened, and read batch pages in parts
  through the sealed-path filter. It hashed the eight scratch files that this file names without opening them, did not
  use the search wrapper, searched named batch files with plain `grep` and did not open the readability document. It
  wrote its model and batteries in its own folder and ran them with `python3 -I -B` under memory limits and timeouts,
  the longest for about 8 min, and read the harness task-output files of its own background jobs. Some outputs went
  without the sealed-path filter (`git status`, `git log`, `git rev-parse`, `git cat-file`, hashes, compiler outputs,
  `nproc` and `free`, listings and counts of its own folder and of `upstream/`, and model results); none held a sealed
  path. It ran no oracle and no program of the repository, and created nothing in the repository.
- Verifier of L1 and the vectors, round 16: it printed the plan's lines 121-320 (filtered), which name the clean-room
  scripts and the other excluded material as in earlier rounds, none opened; it did not open the readability document.
  From the round-15 results (filtered, e-mail addresses masked) it printed the id, severity, file and location of every
  finding and seven findings in full, which name earlier verifiers' scratch scripts, none opened; two scripts of its own
  share names with those and were written afresh. It printed path-limited diffs 00d284b..3fb558e of `upstream/`
  (filtered), which name `core/SPEC.md`, files under `examples/` and `docs/`, workflow ids, agent A's scratch scripts
  and earlier verifiers' activity, none opened. It printed `recorded/INDEX.json` and the R01 and R07 vector files, which
  name the oracle's script, and read batch pages in parts. It searched named batch files with plain `grep`, several in
  one command, and did not use the search wrapper. Its own code read the vector files, and the six bundled dumps after
  checking their SHA-256, and printed record indices, phases, packet flags, counters, reports and digests. It ran
  `gen_vectors.py check` once in the background and `gen_formats.py check` once, under a memory limit, without opening
  their source, and compiled the headers from a test file in its own folder. It hashed the eight scratch files that this
  file names without opening them and did not list the scratch folder. Some outputs went without the sealed-path filter
  (`git status`, `git log --oneline -3`, hashes, status files, compiler outputs, counts and model outputs); none held a
  sealed path. It ran no oracle, created and deleted one helper file in its own folder, and created nothing in the
  repository.
- Verifier of the simulation of section 4, round 16: in the last part of its session it printed some ranges of
  `KCBS-ABI.md` and `README.md`, and its own scratch scripts and outputs, without the sealed-path filter, then counted
  the lines that match a sealed path in exactly those ranges and files: 0. Every other multi-line output was filtered.
  It read the round-15 results with the e-mail filter, the plan's lines 121-330, `KCBSD-CLI.md` section 6 and parts of
  `PROVENANCE.md`. One traceback of its own scratch script was printed. One foreground `sleep 60` was blocked by the
  tool, and one command had a 1 s `sleep`. Two battery runs had a timeout of 25 min, above the limit of about 20 min per
  run; each finished in about 8 min. Every run used a memory limit and `python3 -I -B`. It ran no oracle and no Dream or
  EVS build, fetched nothing, opened nothing under `contrib/kcbsdrm`, no code in `core/`, no clean-room script and
  nothing under `examples/`, and changed nothing in the repository.
- Verifier of writing and the clean room, round 16: it printed the plan's headings and lines 121-330 and the readability
  document's headings and lines 188-208 (filtered), which name the excluded material as in earlier rounds, among them
  the other excluded code base's author handle (not masked), none opened. From the round-15 results
  (filtered, e-mail addresses masked) it printed the per-lens counts, the first 200 characters of each summary and the
  first 1,500 characters of the workflow progress, which held an agent id, part of the verifier prompt with the sealed
  folders' names (not paths under them) and a result preview that names an earlier verifier's folder and scripts.
  Through files of its own folder it printed every round-15 finding in full and the incidents of all four lenses, which
  name the excluded material, earlier verifiers' folders and scripts, the design folders and results, the `outside/`
  extracts, the search wrapper, the two invented frame-header lines, transcript line numbers, workflow ids, the writer's
  tool-results file path, task-output paths, a stray file path in the repository root, `core/test_core.py`, a DecDRM
  source file name, the role-1 report paths, files under `examples/` and `docs/`, and that author handle (not masked),
  none opened. From the round-14 results (filtered, e-mail addresses masked) it printed parts of three findings; one
  attempt printed a traceback of its own script. It printed the path-limited diff 00d284b..3fb558e of `upstream/` in
  full (filtered), whose `PROVENANCE.md` part names the excluded material as in earlier rounds, none opened, and parts
  of the batch pages; one print cut to 100 characters showed the first 96 characters of each of the two RR1 lines of
  `README.md`. It saved six batch pages at 00d284b with `git show` to its folder, and one `git show` piped to `grep -n`
  printed two old lines. It read line 15 of the two role-1 reports by path and printed lengths and booleans, read
  `core/SPEC.md` by program only and printed counts, and read agent A's transcript by program, printing the two invented
  frame-header lines with their counts (28 each), totals, counts of "name.py:N" tokens by script name with their
  transcript line numbers, and the workflow-id comparison. It hashed the eight scratch files that this file names
  without opening them, read the first 2,000 bytes of every file under `upstream/` by program for licence ids, and ran
  `gen_formats.py check` once under a memory limit; it ran no oracle, no `blackbox.sh` and no `gen_vectors.py`. It ran
  pandoc on the batch pages, with output in its folder. It searched batch files with plain `grep` and path-limited
  `git grep -c`, sometimes several files at once, and did not use the search wrapper. Its git commands were
  path-limited, except `git log --oneline -3`, which printed three commit subjects without the filter, `git status` and
  `git rev-parse`. Some outputs went without the sealed-path filter (`git status`, `git log`, `git rev-parse`, counts,
  hash prefixes, pandoc tag counts and listings of its folder); none held a sealed path. It created nothing in the
  repository.
- Agent A, round 17: it read the round-16 verification results, which held no sealed path and no e-mail address, and
  printed the findings and incidents of all four lenses in full (filtered, e-mail addresses masked, the other excluded
  code base's author handle masked); these name the excluded material that the plan names, the clean-room scripts, the
  oracle's script, `core/SPEC.md`, files under `examples/` and `docs/`, the role-1 report paths, a DecDRM source file
  name, harness tool-results and task-output files, earlier verifiers' scratch folders and files, the design folders and
  results, the `outside/` folder, the two invented frame-header lines, transcript line numbers, workflow ids, a stray
  file path in the repository root and the search wrapper, none opened. It searched its own session transcript by
  program for the command that masks that handle and for its own earlier check commands, saved that command to a file of
  its scratch folder, and printed them with the handle masked and through the sealed-path filter; three searches first
  matched their own search command. It printed parts of `KCBS-ABI.md`, `README.md`, `KCBSD-CLI.md` and `PROVENANCE.md`
  through the sealed-path filter. It ran `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1
  model and the header compilations; it ran no oracle.
- Verifier of the interfaces, round 17: it printed the plan's headings and lines 121-200, 216-232 and 264-320
  (filtered), which name the clean-room scripts, `contrib/kcbsdrm`, `/home/user/quarantine`, KoryoFront, PWxDev's files,
  `core/` and the other excluded material as in earlier rounds, none opened, and the readability document's headings and
  its Writing section. It printed every lens's round-16 summary and findings in full
  (filtered, e-mail addresses masked), and its own lens's round-16 checks and incidents, which it saved to its folder;
  these name earlier verifiers' folders and scripts and agent A's results, none opened; some scripts of its own share
  names with those and were written afresh, and one parse printed a traceback of its own one-line script. It printed the
  path-limited diffs 3fb558e..322c834 of three pages in full and the lines of the `PROVENANCE.md` diff that name its
  findings (filtered), and read `KCBS-ABI.md` in full and other batch pages in parts through the sealed-path filter. It
  hashed the eight scratch files that this file names without opening them, did not use the search wrapper and searched
  named batch files with plain `grep`. Some outputs went without the sealed-path filter (`git status`,
  `git log --oneline -3`, `git branch`, `git rev-parse`, exit codes, hash prefixes, compiler outputs, `nproc` and
  `free`, counts of its own folder and of `upstream/`, and model results); none held a sealed path. One process listing
  showed the command lines of the simulation verifier's jobs, which it did not touch. It ran two foreground `sleep`
  commands outside a wait loop and stopped only its own jobs. It wrote its model and batteries in its own folder and ran
  them with `python3 -I -B` under memory limits and timeouts, each run under 20 min, and read the harness task-output
  file of its own background job. It ran no oracle and no program of the repository, and created nothing in the
  repository.
- Verifier of L1 and the vectors, round 17: it printed the plan's lines 121-330 and the heading lists of both documents
  (filtered), which name the clean-room scripts and the other excluded material as in earlier rounds, none opened, and
  of the readability document only its Writing section. From the round-16 results (filtered, e-mail addresses masked) it
  printed the id, severity, file and location of every finding and six findings in full, which name earlier verifiers'
  scratch scripts, none opened; two scripts of its own share names with those and were written afresh, and one parse
  printed a traceback of its own one-line script. It printed path-limited diffs 3fb558e..322c834 of five pages, the hunk
  list of `KCBS-ABI.md` and the `PROVENANCE.md` diff (filtered, e-mail addresses masked), which name agent A's
  transcript and scratch files, the masking of the other excluded code base's author handle (not the handle),
  `core/test_core.py`, a DecDRM source file name, files under `examples/` and `docs/`, workflow ids and earlier
  verifiers' activity, none opened. With `git show` it saved the 3fb558e and 322c834 versions of three pages into its
  folder. A `grep` of `PROVENANCE.md` printed lines that hold the path of a role-1 report, and its width check printed
  the start of the two RR1 lines; it read batch pages in parts through the filter. Several plain-`grep` calls went over
  more than one named batch page at once, and it did not use the search wrapper. It ran path-limited `git ls-files` on
  `upstream/`, listed the six dumps and searched `upstream/` for `__pycache__`. Its own code read the vector files, and
  the six dumps after checking their SHA-256. It ran `gen_vectors.py check` once in the background, with a timeout
  of 25 min around a run of about 2 min, and `gen_formats.py check` once, under memory limits and without opening their
  source. Some outputs went without the sealed-path filter (`free`, `nproc`, hashes, dump names, counts and status
  files); none held a sealed path. It ran no oracle and created nothing in the repository.
- Verifier of the simulation of section 4, round 17: it ran plain `grep -n` on named batch pages instead of the search
  wrapper, with filtered output. It ran one foreground `sleep 1` and some `sleep 0` calls, which were not refused, and
  then waited only with until-loops. Some output of its own scratch scripts and result files went without the
  sealed-path filter; it holds no repository path. It stopped two of its own background sweeps by script name and reran
  them with smaller grids. Its battery jobs ran with timeouts of 900 to 1,150 s and memory limits of 2 to 3 GB. It read
  the round-13 to round-16 results (e-mail addresses filtered), the plan's lines 121-200, 216-232 and 264-320, and parts
  of `PROVENANCE.md`. It opened nothing under `contrib/`, no code in `core/`, nothing under `examples/`, no quarantine
  file and no clean-room script, ran no oracle, fetched nothing and changed nothing in the repository.
- Verifier of writing and the clean room, round 17: one compound command, whose second half was a diff stat of the paths
  outside `upstream/`, was denied by the tool's permission classifier and printed nothing. It printed the plan's
  headings and lines 121-320 (filtered), which name the excluded material as in earlier rounds, among them the other
  excluded code base's author handle (not masked), none opened; its own later commands hold that handle as a mask
  pattern and in a count. It printed the readability document's headings and lines 188-218, which hold its Checks
  section as well as its Writing section. It printed the path-limited diff 3fb558e..322c834 of `upstream/` in full
  (filtered), whose `PROVENANCE.md` part names the excluded material as in earlier rounds, none opened. From
  the round-16 results (filtered, e-mail addresses masked) it printed the per-lens counts, two lines of summary text,
  every finding in full, selected checks and the incidents of all four lenses with the handle masked, and from
  the round-15 results up to about 900 characters around four figures. These name earlier verifiers' folders and
  scripts, the design folders and results, the `outside/` folder, the search wrapper, harness task-output paths, the
  writer's tool-results path, `core/test_core.py`, a DecDRM source file name, the role-1 report paths, a stray file
  path, transcript line numbers and the oracle field, none opened; one parse printed a traceback of its own one-line
  script. It read batch pages in parts and six pages at 3fb558e by program, printing word-diff snippets; a `grep` of
  `PROVENANCE.md` printed exposure lines that name the role-1 report paths, and its width check printed the
  first 60 characters of the two RR1 lines. It read line 15 of the two role-1 reports by path and printed lengths and
  booleans, read `core/SPEC.md` by program only, and read agent A's transcript by program, printing the two invented
  frame-header lines with their counts (30 each), totals, the file size and the workflow-id comparison. It hashed the
  eight scratch files that this file names without opening them, read the first 4,000 bytes of every file under
  `upstream/` by program for licence ids, checked the `INDEX.json` digests by program (one attempt printed a traceback
  of its own script) and ran `gen_formats.py check` once under a memory limit. It searched batch files with plain
  `grep`, some calls over several files or over the tracked files of `upstream/`, and did not use the search wrapper.
  Its git commands were path-limited, except `git status`, `git rev-parse`, `git branch` and `git log --oneline -3`,
  which printed three commit subjects (filtered). Some outputs went without the sealed-path filter (hashes, counts, the
  workflow-id comparison and the status of `gen_formats.py`); none held a sealed path. It created nothing in the
  repository.
- Agent A, round 18: it read the round-17 verification results, which held no sealed path, no e-mail address and no
  occurrence of the other excluded code base's author handle, and printed the findings and incidents of all four lenses
  in full (filtered, e-mail addresses masked, that handle masked); these name the excluded material that the plan names,
  the clean-room scripts, the role-1 report paths, `core/SPEC.md`, earlier verifiers' scratch folders and files,
  agent A's scratch scripts and transcript, harness task-output files, the search wrapper and workflow ids, none opened.
  To count that handle in the results without printing it, it read its own masking script by program and printed only
  the shape of its masking line, with every letter and digit hidden. From the round-15 results it printed
  about 800 characters around two terms (filtered, e-mail addresses and that handle masked), which name an earlier
  verifier's scripts, none opened. It printed parts of `KCBS-ABI.md`, `README.md`, `KCBSD-CLI.md`, `KCBS-RECEIVER.md`,
  `STATUS-JSON.md`, `vectors/README.md` and `PROVENANCE.md` through the sealed-path filter. It ran
  `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1 model and the header compilations; it
  ran no oracle.
- Verifier of the simulation of section 4, round 18: it printed the plan's lines 121-200, 216-232 and 264-320
  (filtered), which name the clean-room scripts and the other excluded material as in earlier rounds, none opened, and
  read the readability document only through the brief. It printed the round-17 findings of all lenses and the
  `PROVENANCE.md` diff (filtered, e-mail addresses masked), which name earlier verifiers' scratch scripts, none opened;
  some scripts of its own share names with those and were written afresh. It hashed the search wrapper without opening
  it, did not use it and ran plain `grep` on named batch pages. Some outputs went without the sealed-path filter (output
  of its own scripts and result files, `nproc`, `free`, the load average, process listings of its own jobs,
  `git status`, `git log`, `git rev-parse` and the wrapper's hash); none held a sealed path. It stopped only its own
  processes, by process id or by a pattern that matches its own result file names, used `sleep 0` once in a compound
  command and otherwise waited only inside loops on its own jobs. Its batteries ran with `python3 -I -B` under memory
  limits, each within about 20 min. It opened nothing under `contrib/`, no code in `core/`, no example code, no
  quarantine file, no clean-room script and no earlier verifier's folder, ran no oracle, fetched nothing and changed
  nothing in the repository.
- Verifier of the interfaces, round 18: it printed the plan's headings and lines 121-340 (filtered), which name the
  clean-room scripts, `contrib/kcbsdrm`, `/home/user/quarantine`, KoryoFront, PWxDev's files, `core/` and the other
  excluded material as in earlier rounds, among them the other excluded code base's author handle (not masked), none
  opened; it did not open the readability document. From the round-17 results (filtered, e-mail addresses masked) it
  printed the summary and every lens's findings in full, its own lens's checks and incidents and the simulation lens's
  checks, which name earlier verifiers' folders and scripts and agent A's results, none opened; four scripts of its own
  share names with those and were written afresh, and one parse printed a traceback of its own one-line script. From
  the round-16 results a program of its own counted three terms per lens and printed two short snippets
  (filtered, e-mail addresses masked). It printed the path-limited diffs 322c834..4d1ddba of six pages in full, the
  first 250 lines of the `PROVENANCE.md` diff (filtered, e-mail addresses masked) and word diffs of four pages; the
  `PROVENANCE.md` lines name agent A's transcript searches, the masking of the other excluded code base's author handle
  (not the handle), folders of agent A's `outside/` folder, `core/SPEC.md`, files that the spec side may read, a file
  under `examples/` and earlier verifiers' activity, none opened. It read `KCBS-ABI.md` in full and other batch pages in
  parts through the sealed-path filter. It hashed the eight scratch files that this file names without opening them,
  printing the search wrapper's full hash once, and did not use the wrapper; it searched named batch files with plain
  `grep`, one call over two pages and one `grep -c` over the pages and headers of `upstream/`, which printed counts
  only. Some outputs went without the sealed-path filter (`git status`, `git log --oneline -3`, `git branch`, an empty
  diff stat of the headers, `ls` of two named result files and of its own folder, a `find` for `__pycache__`, compiler
  results, hash prefixes and its model's results); none held a sealed path. Its scripts ran with `python3 -I -B` under
  memory limits and timeouts, each run under 1 min, with no foreground `sleep` and no background job. It ran no oracle
  and no program of the repository, and created nothing in the repository.
- Verifier of L1 and the vectors, round 18: it printed the plan's headings and lines 121-330 (filtered), which name the
  clean-room scripts and the other excluded material as in earlier rounds, none opened, and took the writing rules from
  the brief without opening the readability document. From the round-17 results (filtered, e-mail addresses masked) it
  printed the id, severity, file and location of every finding, and in full its own lens's summary, findings, checks and
  incidents and the findings WR17-1, WR17-4 and WR17-5, which name earlier verifiers' scratch scripts,
  `core/test_core.py`, a DecDRM source file name and files under `examples/` and `docs/`, none opened; two scripts of
  its own share names with those and were written afresh, and one parse printed a traceback of its own one-line script.
  Two `git diff --name-only` calls used glob pathspecs not limited to `upstream/`
  (`-- upstream/vectors/ *.h` and `-- *.py *.sh *.json`); they printed nothing, through the sealed-path filter. It
  printed path-limited diffs of two pages, hunks of `KCBS-ABI.md`, the changed lines of the `PROVENANCE.md` diff cut
  to 400 characters (filtered, e-mail addresses masked) and paragraph-level word diffs; the `PROVENANCE.md` lines name
  workflow ids, agent A's handling of its transcript (the handle masked), five folders of agent A's `outside/` folder,
  Dream, OpenWebRX+ and earlier verifiers' runs, none opened. It printed parts of `L1-FORMAT.md`, `HARNESS.md`,
  `KCBS-ABI.md`, `KCBSD-CLI.md`, `README.md` and `PROVENANCE.md` through the filter; the lines of `PROVENANCE.md` name
  the oracle's script and its SHA-256, the oracle command line and agent A's scratch scripts, none opened. Several
  plain-`grep` calls went over more than one named batch page at once, and it did not use the search wrapper, which it
  only hashed. It ran path-limited `git ls-files` on `upstream/vectors/`, printed as counts and as the names of the
  recorded vectors, and `git ls-files --others -- upstream/` as a count, listed the vector folders with its own code and
  counted `__pycache__` folders with `find`. With `git show` it saved both versions of eight batch pages into its
  folder; these may hold lines that quote sealed paths, and nothing from them was printed except through the filter. Its
  own code read the vector files, and the six dumps after checking their SHA-256. It ran `gen_vectors.py check` once in
  the background and `gen_formats.py check` once, under memory limits and timeouts and without opening their source.
  Some outputs went without the sealed-path filter (`free`, `nproc`, hashes, the status files of the two programs and
  the output of its own models, which hold synthetic counters only); none held a sealed path. It ran no oracle and
  created nothing in the repository.
- Verifier of writing and the clean room, round 18: it printed the plan's headings and
  lines 121-170, 216-232 and 264-330 (filtered, e-mail addresses masked), which name the excluded material as in earlier
  rounds, among them the other excluded code base's author handle (not masked), none opened; a helper of its own takes
  that handle from the plan by a regular expression to mask and count it, and it never printed the handle again. It
  printed the readability document's headings and lines 188-208, its Writing section. From the round-17 results
  (filtered, e-mail addresses masked) it printed the summary, the per-lens counts, every finding in full, the incidents
  of all four lenses with the handle masked, up to about 220 characters around run counts and three checks in full; from
  the round-15 and round-16 results it printed per-lens counts of four terms and one round-15 check of
  about 360 characters. These name earlier verifiers' folders and scripts, harness task-output paths,
  `scripts/test_recover_carousel_keys.py`, a path under `examples/`, the role-1 report paths, a DecDRM source file name
  and the oracle field, none opened. It printed the path-limited diffs 322c834..4d1ddba of six pages in full, read the
  `PROVENANCE.md` diff in full from a file in its folder and printed word-diff runs of eight pages
  (filtered, the handle masked); the `PROVENANCE.md` part names the excluded material as in earlier rounds, none opened.
  It ran `git diff --stat 322c834 4d1ddba -- . :!upstream`, a stat of every path outside `upstream/`, which comes near
  the rule on whole-commit listings and printed nothing. It searched with plain `grep` over several named batch files at
  once and did not use the search wrapper, which it only hashed; one search printed many exposure lines of
  `PROVENANCE.md`, cut to 160 characters and filtered, which name the role-1 report paths and other excluded material,
  none opened. It printed parts of the batch pages through the filter, read `core/SPEC.md` by program only and printed
  four batch lines that hold shared 8-token runs, and read line 15 of the two role-1 reports by path, printing lengths,
  booleans, match offsets and a 6-byte prefix. It read agent A's transcript by program, printing its size, line and
  frame-header counts, the two invented frame-header lines with their counts (32 each), the workflow-id comparison and,
  for seven later tool calls that name a results file, their line index, the files named, their length and four
  booleans, and also the line indices of the first line that names the round-17 results and of one `git commit` call,
  and counts of those calls by tool name. Agent A's task-list reminders appeared in its context. It hashed the eight
  scratch files that this file names without opening them, read the first 4,000 bytes of every file under `upstream/` by
  program for licence ids, read every `INDEX.json`, hashed the vector files and ran `gen_formats.py check` once under a
  memory limit. Its git commands were path-limited, except `git status`, `git log --oneline -3` and `git rev-parse`.
  Some outputs went without the sealed-path filter (hashes, licence ids, counts, the two frame-header lines, the
  workflow-id comparison and the size of the transcript); none held a sealed path. It created nothing in the repository.
- Agent A, round 19: it read the round-18 verification results, which held no sealed path and no e-mail address and held
  the other excluded code base's author handle once, in an incident of the interfaces verifier; it counted that handle
  by program without printing it. It printed the findings and incidents of all four lenses in full (filtered, e-mail
  addresses masked, that handle masked); these name the excluded material that the plan names, the clean-room scripts,
  the role-1 report paths, `core/SPEC.md`, earlier verifiers' scratch folders and files, agent A's scratch files and
  transcript, harness task-output files, the search wrapper and its hash, and workflow ids, none opened. It printed
  parts of `KCBS-ABI.md`, `README.md`, `KCBSD-CLI.md` and `PROVENANCE.md`, some without the sealed-path filter; these
  pages hold no sealed path. It ran `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1 model
  and the header compilations; it ran no oracle.
- Verifier of the simulation of section 4, round 19: it read the plan's lines 121-320 and the readability document's
  headings, not its Writing section; the plan's lines name the clean-room scripts and the other excluded material as in
  earlier rounds, among them the other excluded code base's author handle (not masked), none opened. It printed
  the round-17 and round-18 findings of earlier lenses (filtered, e-mail addresses masked), which name earlier
  verifiers' folders and scripts, none opened. It hashed the search wrapper without using it and searched only named
  batch files with plain `grep`. Some outputs went without the sealed-path filter (`git status`, `git log`,
  `git branch`, `nproc`, `free`, the output of its own models and Read-tool views of parts of `KCBS-ABI.md` and
  `L1-FORMAT.md`); none held a sealed path. It ran a short foreground `sleep` twice outside a wait loop (`sleep 1` after
  starting a background job, and `sleep 0`), and it stopped only its own processes, three times with `pkill -f` and its
  own script names. Its Python ran with `python3 -I -B` under memory limits. It opened nothing under `contrib/kcbsdrm`,
  no quarantine file, no code in `core/`, no other code under `scripts/`, no example code and no clean-room script, ran
  no oracle and changed nothing in the repository.
- Verifier of the interfaces, round 19: it printed the plan's headings and lines 121-330 (filtered), which name the
  clean-room scripts, `contrib/kcbsdrm`, `/home/user/quarantine`, KoryoFront, PWxDev's files, `core/` and the other
  excluded material as in earlier rounds, among them the other excluded code base's author handle (not masked), none
  opened, and the readability document's headings and Writing section. From the round-18 results
  (filtered, e-mail addresses masked) it printed the summary and every lens's summary and findings in full,
  the round-18 interfaces checks on the host rule, invariants and conservation, that lens's incidents with the handle
  masked and counts of four phrases per lens; these name earlier verifiers' folders and scripts, harness paths and
  agent A's results, none opened. Two tracebacks of its own scripts were printed. It printed the path-limited
  diff 4d1ddba..c7dbf02 of `KCBS-ABI.md`, `KCBSD-CLI.md` and `README.md` and of `PROVENANCE.md` in full
  (filtered, e-mail addresses masked) and a word diff of `README.md`; the `PROVENANCE.md` lines name agent A's
  transcript and scratch files, the masking of the handle (not the handle), earlier verifiers' activity, files under
  `examples/` and `docs/`, the search wrapper and workflow ids, none opened. It read `KCBS-ABI.md`, `KCBSD-CLI.md` and
  `README.md` in full and parts of `L1-FORMAT.md` through the filter. It hashed the eight scratch files that this file
  names without opening them and did not use the search wrapper; it searched named batch files with plain `grep`, one
  call over five named pages at once, and scanned the batch pages for line splits with its own code. Some outputs went
  without the sealed-path filter (`git log --oneline -3`, `git rev-parse`, compiler results, hash prefixes, `ls` and
  `wc` of its own folder, its model's results and a count); none held a sealed path. Its other git commands were
  path-limited diffs, among them `git diff --numstat b849b3e c7dbf02` on the headers and `upstream/vectors`. It ran its
  batteries in the background with `nohup` under memory limits and timeouts, about 8 min in all, waited in an until-loop
  on a file of its own and ran its Python with `python3 -I -B`. It ran no oracle, no program of the repository and no
  clean-room script, opened nothing under `contrib/`, no code in `core/`, nothing under `examples/` and no earlier
  verifier's folder, fetched nothing and created nothing in the repository.
- Verifier of L1 and the vectors, round 19: it printed the plan's headings and lines 121-320 and the readability
  document's headings and Writing section (filtered); the plan's lines name the clean-room scripts and the other
  excluded material as in earlier rounds, among them the other excluded code base's author handle (not masked), none
  opened. From the round-18 results it printed every finding of all four lenses in full
  (filtered, e-mail addresses masked); the output was large, so the harness saved it to a file in agent A's session
  folder, which it printed again through the filter. These name earlier verifiers' scratch scripts and folders, none
  opened; some scripts of its own share names with those and were written afresh. One regular-expression search over the
  results of rounds 1 to 18 printed nothing, and one parse printed a traceback of its own one-line script. It printed
  `L1-FORMAT.md`, `HARNESS.md`, `KCBS-ABI.md`, `KCBSD-CLI.md` and `vectors/README.md` in full and parts of
  `PROVENANCE.md` and of the diff 4d1ddba..c7dbf02, through the filter; these name agent A's scratch scripts, workflow
  ids, `examples/dec05/live-map/` and, in an exposure entry, `core/test_core.py`, a DecDRM source file name and files
  under `examples/` and `docs/`, none opened. Some outputs went without the sealed-path filter (`git log`, `git status`,
  loops of `git diff --quiet` and of hashes, `wc`, the generator status file, a `find` for `__pycache__`, its models'
  output and two process listings that showed the harness's shell wrapper command lines); none held a sealed path. With
  `git show` it saved both versions of `README.md` into its folder and printed only one filtered line and counts. Its
  own code read the six dumps after checking their SHA-256. It searched named batch pages with plain `grep`, sometimes
  several at once, and did not use the search wrapper, which it only hashed. It ran `gen_vectors.py check` in the
  background and `gen_formats.py check`, under memory limits and timeouts and without reading their source; the harness
  moved a slow sweep of its own to the background, and it stopped that sweep with `pkill -f` and its script name. It ran
  no oracle and created nothing in the repository.
- Verifier of writing and the clean room, round 19: it printed the plan's headings and lines 121-320
  (filtered, without e-mail masking), which name the excluded material as in earlier rounds, the OnAir URL and the other
  excluded code base's author handle (not masked), none opened; a helper of its own takes that handle from the plan by a
  regular expression to mask and count it, and it never printed the handle again. It printed the readability document's
  headings and Writing section. From the round-18 results (filtered, e-mail addresses and the handle masked) it printed
  the summary, the key structure, every lens's summary and findings, the incidents of all four lenses and snippets of up
  to about 350 characters of checks; these name earlier verifiers' folders and scripts, agent A's transcript, the
  oracle's script name and SHA-256, folders of agent A's `outside/` folder, the role-1 report paths,
  `core/test_core.py`, `scripts/test_recover_carousel_keys.py`, two source file names of DecDRM and of this repository,
  paths under `examples/`, OpenWebRX+ and Dream source files and harness task-output files, none opened; one parse
  printed a traceback of its own one-line script. The harness saved two of its outputs to files in agent A's session
  folder, which it did not open. It printed the path-limited diff 4d1ddba..c7dbf02 of `upstream/` in parts and word
  diffs (filtered, e-mail addresses masked), saved four pages at both commits with `git show` and ran a path-limited
  `git diff --stat` on `upstream/` without the filter. It printed parts of the batch pages through the filter, read
  `core/SPEC.md` by program only and printed the first shared 8-token run of each of 9 batch lines, and read line 15 of
  the two role-1 reports by path, printing lengths, booleans, match offsets, the 6-byte prefix and about 50 characters
  around "support" in the two RR1 lines. It read agent A's transcript by program, printing its size and line count,
  counts of frame lines and headers, the two invented frame-header lines with their counts (36 each), counts of other
  file-and-line tokens without the tokens, and the workflow-id comparison, and ran `ls` on the two invented paths to
  confirm that they do not exist, and on `/a` and `/z`. Among agent A's scratch files it opened only
  the round-18 results; it hashed the eight scratch scripts that this file names, `gg.sh` among them, without opening
  them, and listed no scratch folder. It searched named batch files with plain `grep`, several at once through
  `git ls-files upstream | xargs`, and once counted over every tracked file under `upstream/`; it did not use the search
  wrapper, which it only hashed. It ran `gen_formats.py check` once, and its own code read the first 4,000 bytes of
  every tracked file under `upstream/`, every `INDEX.json` and the hashes of the vector files; it printed the key
  structure of one `INDEX.json` and the description of vector M01. Some outputs went without the sealed-path filter
  (`git status`, `git log --oneline -3`, `git rev-parse`, hashes, counts, licence ids, the `ls` errors, `find` counts,
  the status of `gen_formats.py` and its checkers' results); none held a sealed path or an e-mail address. Agent A's
  task-list reminders appeared in its context. It created nothing in the repository.
- Agent A, round 20: it read the round-19 verification results, which held no sealed path, no e-mail address and not the
  other excluded code base's author handle, counted by program. It printed the findings and incidents of all four lenses
  in full (filtered, e-mail addresses and that handle masked); these name the excluded material that the plan names, the
  clean-room scripts, the role-1 report paths, `core/SPEC.md`, earlier verifiers' scratch folders and files, agent A's
  scratch files and transcript, harness task-output files, the search wrapper and workflow ids, none opened. The harness
  saved two of those outputs to files in agent A's session folder, which it read there. It printed parts of
  `KCBS-ABI.md`, `README.md`, `KCBSD-CLI.md`, `L1-FORMAT.md` and `PROVENANCE.md`, some without the sealed-path filter;
  these pages hold no sealed path. It rewrapped paragraphs of nine pages with a reflow script of its own and compared by
  hash the words of the five pages whose changes are line breaks only, and of `PROVENANCE.md` outside its intended
  edits. It ran `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1 model and the header
  compilations; it ran no oracle.
- Verifier of the simulation of section 4, round 20: it read the plan's headings and lines 121-330, which name the
  clean-room scripts and the other excluded material as in earlier rounds, among them the other excluded code base's
  author handle (not masked), none opened, and the Writing section of the readability document, all through the
  sealed-path filter. It read the round-19 results through the filter with e-mail addresses masked; some findings name
  earlier verifiers' folders, none opened. It hashed the search wrapper without opening or using it and searched only
  named files with plain `grep`. Some single-line outputs went without the sealed-path filter (`git rev-parse`,
  `git status --short`, `nproc`, `free`, the Python version and hashes); none can hold a sealed path. It read the output
  files of its background jobs with `cat` through the filter. It ran one foreground `sleep 0` outside a wait loop, and
  it stopped two of its own processes by process id after finding a bug in its loss measure. Its Python ran with
  `python3 -I -B` under memory limits. It opened nothing under `contrib/kcbsdrm`, no code in `core/` or `scripts/` and
  no clean-room script, ran no oracle, fetched nothing and changed nothing in the repository.
- Verifier of the interfaces, round 20: it printed the plan's headings and lines 121-340, which name the clean-room
  scripts, `contrib/kcbsdrm`, `core/` and `examples/dec05/live-map/` as reading rules and, among the other excluded
  material, the other excluded code base's author handle (not masked), none opened, and the readability document's
  headings and Writing section, all filtered. From the round-19 results (filtered, e-mail addresses masked) it printed
  the summary, every lens's finding ids, the findings of three lenses in full, WR19-1 to WR19-8 and snippets of figures;
  from the round-18 results it printed only snippets around three figures. It printed `KCBS-ABI.md` in full and parts of
  `L1-FORMAT.md`, `KCBSD-CLI.md`, `KCBX.md`, `HARNESS.md`, `KCBS-RECEIVER.md`, `README.md` and `PROVENANCE.md` through
  the filter; the `PROVENANCE.md` parts name earlier verifiers' exposure entries, none opened. It searched named batch
  pages with plain `grep`, sometimes through a shell glob over `upstream/spec/*.md` and `upstream/spec/*.h`, and hashed
  the search wrapper without using it. Its git commands were `git status`, `git log --oneline -3`, path-limited diffs
  and `git show` of five pages, hashed only; a path-limited `git diff --stat` on `upstream/vectors` printed two vector
  file names. It ran `ls upstream/spec` and a `find` for `__pycache__`, listed only its own scratch folder and hashed
  the eight scratch scripts that this file names. Two tracebacks of its own scripts were printed. It stopped one of its
  own sweeps with `pkill -f` and its own command line; its other batteries ran in the background under memory limits and
  timeouts, about 5 min at most. One foreground `sleep` was blocked by the harness and did not run. It ran no oracle, no
  clean-room script and no program of the repository, opened nothing under `contrib/` or the quarantine folder and no
  code in `core/`, ran its Python with `python3 -I -B` and created nothing in the repository.
- Verifier of L1 and the vectors, round 20: it printed the plan's headings and lines 121-320 and the readability
  document's headings and Writing section (filtered); the plan's lines name the clean-room scripts, `contrib/kcbsdrm`,
  `core/`, PWxDev's and KoryoFront's material, `examples/dec05/live-map/prototypes/` and the other excluded code base's
  author handle (not masked), none opened. From the round-19 results it printed every finding id and location, its own
  lens's result in full and seven findings of other lenses in full (filtered, e-mail addresses masked); these name
  earlier verifiers' scratch files and a harness tool-results path, none opened. Three of its scripts share names
  with round-19 scripts and were written afresh. A `grep -o` for workflow ids over those results printed two ids without
  the filter, and one traceback of its own one-line script was printed. It printed `L1-FORMAT.md`, `HARNESS.md`,
  `KCBSD-CLI.md` and `vectors/README.md` in full, `KCBS-ABI.md` in parts, parts of `PROVENANCE.md` and path-limited
  diffs c7dbf02..449736e through the filter; these name agent A's scratch scripts, workflow ids, the oracle's script
  name (also in the `oracle` key of `INDEX.json`), `scripts/group_key_audit.py`, `scripts/merge_transports.py`,
  `core/SPEC.md` and files under `examples/nov28/` and `docs/`, none opened. Some multi-line outputs went without the
  sealed-path filter (loops of `git diff --quiet` and of word hashes, the generator status file, `ls` of its own files,
  counts, line lengths, the exit lines of its `gen_vectors.py inputs` runs and two process listings that showed the
  harness's shell wrapper paths); none held a sealed path. Its own code read the six bundled dumps after checking their
  SHA-256. It searched named batch pages with plain `grep`, several at once, and its split scanner read every page of
  `upstream/spec/` and the two README files by path; it hashed the search wrapper without using it. It ran
  `gen_vectors.py check` in the background, `gen_formats.py check` and `gen_vectors.py inputs` for the fuzz and pool
  sets into its own folder, under memory limits and without reading their source. Its battery of 12,000 runs ran in the
  background, and its sweep of 5,568 replays ran in the foreground for 243 s. One foreground `sleep` was blocked by the
  harness and did not run. It ran no oracle and created nothing in the repository.
- Verifier of writing and the clean room, round 20: it printed the plan's headings and lines 94-320 through the
  sealed-path filter, without e-mail masking; they name the excluded material as in earlier rounds, the OnAir URL and,
  at plan line 135, the other excluded code base's author handle, printed unmasked once, none opened. A helper of its
  own takes that handle from the plan by a regular expression to mask and count it, and it printed only the line number
  afterwards. It printed the readability document's headings and Writing section. From the round-19 results (filtered,
  e-mail addresses masked, the handle masked from the incidents on, count 0) it printed the key structure, the summary,
  per-lens counts and ids, every finding and incident of all four lenses, the summaries and checks of three lenses (the
  L1 checks cut to 700 characters) and snippets around "oracle"; these name earlier verifiers' folders and scripts,
  harness tool-results paths in agent A's session folder, agent A's transcript path, the two invented frame-header
  paths, the role-1 report paths and other excluded material, none opened. It printed the workflow ids of
  the round-18 and round-19 results by program. Two tracebacks of its own code were printed. It printed the path-limited
  diff c7dbf02..449736e of `upstream/` in full (filtered), saved 12 pages at c7dbf02 with `git show`, printed word diffs
  from them (filtered, masked) and printed parts of `README.md`, `KCBS-ABI.md` and `PROVENANCE.md` and line-end and
  line-start snippets of every page through the filter. It read `core/SPEC.md` by program only and printed
  the 9 batch lines (cut to 170 characters) that share 8-token runs with it. It read line 15 of the two role-1 reports
  by path, printing lengths, booleans and the prefix length. It read agent A's transcript by program, printing its size
  and line count, the counts of frame headers and of traceback markers, the two invented frame-header lines with their
  counts (38 each), counts of other file-and-line tokens without the tokens, the workflow-id comparison with the missing
  id and its line index, one more line index, and for two later tool calls that name `vspec19/` their lengths, the shell
  programs in them, two booleans and the masked shape of a word. Among agent A's scratch files it opened only
  the round-19 results and, by program for workflow ids, the round-18 results; it hashed the eight scratch scripts that
  this file names, `gg.sh` among them, without opening them, and listed no scratch folder. It searched named batch files
  with plain `grep`, several at once through globs, and counted the clean-room script names, `contrib/kcbsdrm` and the
  quarantine path over every tracked file under `upstream/` with `git ls-files` and `xargs grep -c`, printing counts
  only; it did not use the search wrapper. It ran `gen_formats.py check` once. Its own code read the first 4,000 bytes
  of every tracked file under `upstream/`, every `INDEX.json` and set file and the hashes of the vector files, and
  printed the key structure of two `INDEX.json` files. Some outputs went without the sealed-path filter (`git status`,
  `git log --oneline -3`, `git rev-parse`, hashes, counts, licence ids, the transcript counts, the results of its
  `INDEX.json` checks and `find` and `wc` counts); none held a sealed path or an e-mail address. Agent A's task-list
  reminders appeared in its context. It created nothing in the repository.
- Agent A, round 21: it read the round-20 verification results, which held no sealed path, no e-mail address and not the
  other excluded code base's author handle, counted by program. It printed the summaries, findings and incidents of all
  four lenses through the sealed-path filter; these name the excluded material that the plan names, the clean-room
  scripts, the role-1 report paths, `core/SPEC.md`, earlier verifiers' scratch folders and files, agent A's scratch
  files and transcript, harness task-output files, the search wrapper and workflow ids, none opened. It printed parts of
  `KCBS-ABI.md`, `README.md`, `KCBSD-CLI.md`, `L1-FORMAT.md` and `PROVENANCE.md`, some without the sealed-path filter;
  these pages hold no sealed path. It rewrapped paragraphs of five pages with a reflow script of its own and compared by
  hash the words of `L1-FORMAT.md`, whose changes are line breaks only. It ran `gen_formats.py check` and
  `gen_vectors.py check`, its own KCBX reader and L1 model and the header compilations; it ran no oracle.
- Verifier of the simulation of section 4, round 21: it printed, through the sealed-path filter, the plan's sections
  "Two-person clean room" with "Agent A", "The black-box run script", "Agent B" and step 2 of "Order", which name the
  clean-room scripts and, at plan line 135, the other excluded code base's author handle (not masked), none opened. It
  printed the path-limited diff 449736e..825d59b of five pages and parts of `KCBS-ABI.md`, `L1-FORMAT.md` and
  `KCBSD-CLI.md` through the filter. From the round-20 results it printed only the findings that bear on its lens,
  through the sealed-path and e-mail filters; a first parse printed a traceback of its own one-line script. It hashed
  the search wrapper without opening it and searched only named spec files with plain `grep`. It printed `ps aux` once
  to check the load, which showed process command lines. Its Python ran with `python3 -I -B` under memory limits. It
  opened nothing under `contrib/kcbsdrm` or the quarantine folder, no clean-room script, no code in `core/` or
  `scripts/`, no example code and no earlier verifier's folder, ran no oracle and changed nothing in the repository.
- Verifier of the interfaces, round 21: it printed the plan's lines 121-232 and 264-320 through the sealed-path filter;
  they name the nine clean-room scripts and, at plan line 135, the other excluded code base's author handle
  (not masked), none opened. It printed all round-20 findings and two earlier findings (SIM8-4 and L119-2) through the
  sealed-path filter and the e-mail mask; to find those two it ran a regular expression over the findings of
  the round-1 to round-20 results and printed the first 400 characters of each match. It hashed the search wrapper
  without opening it, and it searched with plain `grep` over `upstream/spec/*.md` and named batch files, through the
  filter. Through the filter it read `KCBS-ABI.md`, `KCBSD-CLI.md`, `KCBX.md`, `KCBS-RECEIVER.md`, the three headers,
  parts of `L1-FORMAT.md`, `STATUS-JSON.md` and `PROVENANCE.md`, the starts of the two RR1 lines of `README.md`
  (cut to 140 characters) and the path-limited diff 449736e..825d59b. Tracebacks of its own scripts were printed, and a
  `gcc -m32` attempt printed a system-header error. It ran no oracle and no black-box run, ran its Python with
  `python3 -I -B` under memory limits, opened nothing under `contrib/`, no code in `core/`, nothing under `scripts/` or
  `examples/` and nothing in the quarantine folder, and created nothing in the repository.
- Verifier of L1 and the vectors, round 21: it printed the plan's headings and lines 121-320 and the readability
  document's headings and Writing section (filtered); the plan's lines name the clean-room scripts, `contrib/kcbsdrm`,
  `core/`, PWxDev's and KoryoFront's material, `examples/dec05/live-map/prototypes/` and, at plan line 135, the other
  excluded code base's author handle (not masked), none opened. From the round-20 results
  (filtered, e-mail addresses masked) it printed every finding of all four lenses, its own lens's incidents and extracts
  of about 280 characters around run counts and "conservation"; these name earlier verifiers' scratch folders and
  scripts, none opened. Three of its scripts share names with those and were written afresh. A first parse printed a
  traceback of its own one-line script. Through the filter it printed `L1-FORMAT.md`, `HARNESS.md`, `vectors/README.md`
  and `KCBSD-CLI.md` in full, most of `KCBS-ABI.md`, parts of `KCBX.md` (one call printed sections 6 and 7 twice),
  `README.md` and `PROVENANCE.md`, and the path-limited diffs 449736e..825d59b of five pages; the harness saved one
  large output to its tool-results file. These name agent A's scratch scripts and workflow ids, the oracle's script
  name, `scripts/group_key_audit.py`, `scripts/merge_transports.py`, `core/SPEC.md`, files under `examples/nov28/` and
  `docs/` and the dump paths, none opened except the dumps. Some outputs went without the sealed-path filter
  (`git status`, `git log --oneline -3`, `git rev-parse`, `ls` of folders under `upstream/` and of its own folder, loops
  of `git diff --quiet` and of word hashes, hashes of the vector programs, counts, the generator status file, a `ps`
  count, `find` counts and one `grep` of `PROVENANCE.md` for the generator hashes, 3 lines cut to 200 characters); none
  held a sealed path or an e-mail address. Its plain `grep` and `awk` went beyond one named file: over
  `upstream/spec/*.md`, over three named pages at once, and in split scans over the pages and the two README files. It
  did not use the search wrapper, which it only hashed, and it hashed the eight scratch scripts that this file names.
  Its own code read the six bundled dumps after checking their SHA-256 and walked the vector folders. It ran
  `gen_vectors.py check` in the background and `gen_formats.py check`, without reading their source. Its batteries ran
  in four parallel processes under memory limits, and its small model scripts ran without a memory limit, each for
  under 10 s. One run was discarded for a bug in its own classifier; the harness moved its sweep of 12,000 replays to
  the background, and it waited in an until-loop. Agent A's task-list reminders appeared in its context. It ran no
  oracle and created nothing in the repository.
- Verifier of writing and the clean room, round 21: it printed the plan's headings and lines 121-320 through the
  sealed-path filter, without e-mail masking; they name the excluded material as in earlier rounds, the OnAir URL and,
  at plan line 135, the other excluded code base's author handle, printed unmasked once, none opened. A helper of its
  own takes that handle from the plan to mask and count it, and it never printed the handle again. It printed the
  readability document's headings and Writing section. From the round-20 results (filtered, e-mail addresses and the
  handle masked) it printed the key structure, the summary, per-lens counts and ids, every finding and incident of all
  four lenses and snippets of about 260 characters around figures; these name earlier verifiers' folders and scripts,
  harness task-output files, the role-1 report paths, `core/SPEC.md`, the oracle's script name and other excluded
  material, none opened. It read the round-19 results by program and printed snippets of about 280 characters around
  figures. A traceback of its own one-line script was printed. Through the filter it printed the path-limited
  diff 449736e..825d59b of five pages in full (the `PROVENANCE.md` part without e-mail masking; the batch holds no
  e-mail address), word diffs from 12 pages that it saved at 449736e with `git show`, three lines around "ten-hour" at
  three commits, parts of the batch pages and line-end and line-start snippets; it also ran a path-limited
  `git diff --stat`, `git diff -U0` and `git log --oneline -3 -- upstream/`. Once it ran
  `git grep -n -i 'support' -- upstream/` directly instead of through the search wrapper; it covered only the batch, and
  its filtered output was empty. Its other searches were plain `grep` on named batch files, and one count over every
  tracked file under `upstream/` printed counts only. It hashed the search wrapper and the eight scratch scripts that
  this file names without opening them. It read `core/SPEC.md` by program and printed four 6-word runs of the batch's
  own tokens in `L1-FORMAT.md` that also occur there. It read line 15 of the two role-1 reports by path, printing
  booleans and lengths. It read agent A's transcript by program, printing its size and line count, the two invented
  frame-header lines with their counts (38 each) and totals, the number of workflow ids, the missing id with its first
  and last line index and count, and two more line indices. Among agent A's scratch files it opened only
  the round-20 and round-19 results, and it listed no scratch folder. It ran `gen_formats.py check` once and printed its
  last 5 count lines. Its own code read the first 4,000 bytes of every tracked file under `upstream/` and every
  `INDEX.json` and set file, and printed the key structure of one `INDEX.json` and the set names. Some outputs went
  without the sealed-path filter (`git rev-parse`, `git status --short`, `git branch --show-current`, `wc`, hash
  prefixes, counts, licence ids and some checker outputs); none held a sealed path or an e-mail address. Agent A's
  task-list reminders appeared in its context. It created nothing in the repository.
- Agent A, round 22: it read the round-21 verification results, which held no sealed path, no e-mail address and not the
  other excluded code base's author handle, counted by program. It printed the summaries, findings and incidents of all
  four lenses through the sealed-path filter; the harness saved one of those outputs to a file in agent A's session
  folder, which it read there. These name the excluded material that the plan names, the clean-room scripts,
  the role-1 report paths, `core/SPEC.md`, earlier verifiers' scratch folders and files, agent A's scratch files and
  transcript, harness task-output files, the search wrapper and workflow ids, none opened. It printed parts of
  `KCBS-ABI.md`, `KCBSD-CLI.md`, `README.md`, `STATUS-JSON.md` and `PROVENANCE.md`, some without the sealed-path filter;
  these pages hold no sealed path. It rewrapped paragraphs of six pages with a reflow script of its own and compared by
  hash the words of `KCBX.md`, `STATUS-JSON.md` and `README.md`, whose changes are line breaks only, and of
  `PROVENANCE.md` outside its intended edits. It ran `gen_formats.py check` and `gen_vectors.py check`, its own KCBX
  reader and L1 model and the header compilations; it ran no oracle.
- Verifier of the simulation of section 4, round 22: it printed repository files, diffs and search output through the
  sealed-path filter. From the round-21 results it printed the findings that bear on its lens, with e-mail addresses
  masked in the other lenses' findings. It hashed the search wrapper and called it twice; the wrapper refused one call
  and git refused the other, so no search ran through it. It ran one foreground `sleep 1` before reading an output file.
  Its Python ran with `python3 -I -B` under memory and time limits, the long jobs in the background. It opened nothing
  under `contrib/kcbsdrm` or the quarantine folder, no clean-room script, no code in `core/`, `scripts/` or `examples/`
  and no earlier verifier's or design folder, ran no oracle, fetched nothing and changed nothing in the repository.
- Verifier of the interfaces, round 22: it printed the plan's headings and lines 121-232 and 264-330 through the
  sealed-path filter; they name the nine clean-room scripts and, at plan line 135, the other excluded code base's author
  handle (not masked), none opened. It did not open the readability document. It printed the round-21 findings and its
  own lens's round-21 summary and checks through the sealed-path filter and the e-mail mask; a first parse printed a
  traceback of its own one-line script. Through the filter it ran `git ls-files upstream/`, printing 60 lines and a
  count, and it ran path-limited `git diff --name-only` and `git diff --stat` and `git log --oneline` for three commits
  and for b849b3e. Through the filter it printed `KCBS-ABI.md`, `KCBSD-CLI.md`, `KCBX.md`, sections of `L1-FORMAT.md`,
  parts of `STATUS-JSON.md`, `KCBS-RECEIVER.md`, `EVS-PLUGIN.md`, `README.md` and `PROVENANCE.md`, and word diffs. It
  neither used nor opened the search wrapper, and it did not hash the scripts that this file names. It ran its Python
  with `python3 -I -B` under memory limits and compiled the headers to `/dev/null`. It opened nothing under `core/`,
  `scripts/`, `examples/`, `contrib/` or the quarantine folder and no earlier verifier's folder, ran no oracle, fetched
  nothing and created nothing in the repository.
- Verifier of L1 and the vectors, round 22: it printed the plan's headings and lines 121-232 and 264-330 and the
  readability document's headings and Writing section through the sealed-path filter; the plan's lines name the
  clean-room scripts, `contrib/kcbsdrm`, `core/`, PWxDev's and KoryoFront's material,
  `examples/dec05/live-map/prototypes/` and, at plan line 135, the other excluded code base's author handle
  (not masked), none opened. From the round-21 results (filtered, e-mail addresses masked) it printed every finding of
  all four lenses, its own lens's summary, checks and incidents and extracts of about 300 characters around run counts;
  these name earlier verifiers' scratch folders and scripts, none opened. Some of its scripts share names with those and
  were written afresh. A first parse printed a traceback of its own one-line script. Through the filter it printed
  `L1-FORMAT.md`, `HARNESS.md`, `KCBS-ABI.md` and `KCBSD-CLI.md` in full, the path-limited diffs and word diffs of the
  changed pages, the first 80 lines of the `PROVENANCE.md` word diff (cut to 400 characters, e-mail addresses masked),
  parts of `README.md` and `PROVENANCE.md` and the `oracle` key of `l1/INDEX.json`; it read the old pages with
  `git show 825d59b:<path>`. These name agent A's scratch scripts and workflow ids, the oracle's script name,
  `scripts/group_key_audit.py`, `scripts/merge_transports.py`, `scripts/group_store.py`, `core/SPEC.md`, files under
  `examples/nov28/` and `docs/` and the dump paths, none opened except the dumps. Some outputs went without the
  sealed-path filter (`git status --short`, `git log --oneline -3`, `git branch --show-current`, the generator status
  files, hashes, `grep -c`, `wc`, `awk` and `find` counts, `ls` of its own folder, and one `ps aux` of its own jobs,
  which printed the harness's shell wrapper command line); none held a sealed path or an e-mail address. Its plain
  `grep` and short scans went beyond one named file: over several named pages at once, and over the changed pages and
  `PROVENANCE.md`. It did not use the search wrapper, which it only hashed, and it hashed the eight scratch scripts that
  this file names. Its own code read the six bundled dumps after checking their SHA-256 and walked the vector folders.
  It ran `gen_vectors.py check`, `gen_formats.py check` and `gen_vectors.py inputs` for the four sets into its own
  folder, without reading their source. Its batteries and sweep ran under memory and time limits; its small case scripts
  ran without a memory limit, each for under 10 s. Agent A's task-list reminders appeared in its context. It ran no
  oracle and created nothing in the repository.
- Verifier of writing and the clean room, round 22: it printed the plan's lines 121-232 and 264-340 through the
  sealed-path filter, with e-mail masking; they name the excluded material as in earlier rounds, the OnAir URL and, at
  plan line 135, the other excluded code base's author handle, printed unmasked once, none opened. A helper of its own
  takes that handle from the plan to mask and count it, and it never printed the handle again. It printed the
  readability document's headings and Writing section. It ran `git diff --name-status 825d59b d200f71` over the whole
  commit except `contrib/`, which printed only the six changed pages; its other git commands were path-limited or
  printed no file list. Through the filter it printed the path-limited diff 825d59b..d200f71 of `upstream/`, its
  first 268 lines (`KCBS-ABI.md`, `KCBSD-CLI.md` and `KCBX.md`) without e-mail masking; the batch holds no e-mail
  address. The harness saved one printed part to a file in agent A's session folder, which it did not open. From
  the round-21 results (filtered, e-mail addresses and the handle masked) it printed the key structure, the start of the
  summary, per-lens counts and ids, every finding and incident of all four lenses and snippets of
  about 280 to 350 characters around figures; these name earlier verifiers' folders and scripts,
  the role-1 report paths, `core/SPEC.md`, the oracle's script name and other excluded material, none opened. A
  traceback of its own one-line script was printed. Through the filter it printed parts of the batch pages, a word diff
  of the changed paragraphs, `grep` lines for "support" and "role-1", which print the RR1 lines of `README.md` cut
  to 200 and 220 characters, and line-end and line-start snippets of its own checkers. Its searches were plain `grep` on
  named batch files and on globs over the pages, and two counts over every tracked file under `upstream/` that printed
  counts only; it hashed the search wrapper and the eight scratch scripts that this file names without opening them. It
  read `core/SPEC.md` by program and printed counts and batch line numbers only. It read line 15 of the
  two role-1 reports by path, printing lengths and booleans. It read agent A's transcript by program, printing its size
  and line count, the two invented frame-header lines with their counts (38 each) and the first 12 transcript line
  indices of each, a looser frame count, the count of traceback markers, counts of file-and-line tokens by script, which
  name two clean-room scripts, the number of workflow ids, the missing id with its line index, two more line indices and
  counts of substrings in agent A's later commands. Among agent A's scratch files it opened only the round-21 results,
  and it listed no scratch folder. It ran `gen_formats.py check` once and printed its last 6 lines. Its own code read
  every tracked file under `upstream/` for licence ids and every `INDEX.json` and set file, and printed the key
  structure of the seven `INDEX.json` files. Some outputs went without the sealed-path filter (`git status`,
  `git log --oneline -3`, `git branch`, `git rev-parse`, `wc`, hash prefixes, counts, licence ids, the `INDEX.json`
  results, `find` counts and some checker outputs); none held a sealed path or an e-mail address. Agent A's task-list
  reminders appeared in its context. It created nothing in the repository.
- Agent A, round 23: it read the round-22 verification results, which held no sealed path, no e-mail address and not the
  other excluded code base's author handle, counted by program. It printed the summaries, findings, checks of the
  simulation lens and incidents of all four lenses through the sealed-path filter; the harness saved one of those
  outputs to a file in agent A's session folder, which it read there. These name the excluded material that the plan
  names, the clean-room scripts, the role-1 report paths, `core/SPEC.md`, earlier verifiers' scratch folders and files,
  agent A's scratch files and transcript, harness task-output files, the search wrapper and workflow ids, none opened.
  It printed parts of `KCBS-ABI.md`, `KCBSD-CLI.md`, `README.md`, `KCBS-RECEIVER.md`, `L1-FORMAT.md`, `STATUS-JSON.md`
  and `PROVENANCE.md`, some without the sealed-path filter; these pages hold no sealed path. It rewrapped paragraphs of
  ten pages of `upstream/spec/` and of `vectors/README.md` with a reflow script of its own, and compared by hash the
  words of the eight pages whose changes are line breaks only, and of the other three outside its intended edits. Its
  own code counted sealed paths, e-mail addresses and that handle over every tracked file under `upstream/` and over its
  diff, printing counts only. It ran `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1 model
  and the header compilations; it ran no oracle.
- Verifier of the simulation of section 4, round 23: one early command, a near whole-commit `git diff --stat` of
  everything outside `upstream/`, was denied before it ran and printed nothing; its other diffs were path-limited to
  `upstream/`. A background job started from the repository folder created an untracked file `bB.log` of 98 bytes in the
  repository root, holding only an error line of its own; it deleted the file, and nothing was committed or pushed.
  Background runs started with `&` died with their shell and were run again, and one foreground `sleep 60` was blocked.
  Through the sealed-path filter it read the plan's lines 121-320, which name the excluded material and, at plan
  line 135, the other excluded code base's author handle, printed unmasked, none opened; the readability document's
  Writing section; and the check texts of the round-20 to round-22 results, with e-mail addresses masked. It hashed the
  search wrapper and did not open it. Its Python ran with `python3 -I -B` under memory limits, and its files are in its
  own scratch folder. It opened nothing under `contrib/kcbsdrm` or the quarantine folder, no code in `core/`, `scripts/`
  or `examples/`, no Dream or OpenWebRX+ clone and no earlier verifier's or design folder, read no clean-room script and
  fetched nothing.
- Verifier of the interfaces, round 23: some outputs went without the sealed-path filter: its first `git status`,
  `git log` and `git rev-parse`, which printed three commit subjects and a hash, a path-limited `git log` and the
  `git diff --stat` of the headers (empty), `nproc`, `free`, compiler versions, hashes and listings of its own folder,
  and its model outputs; none held a sealed path. It searched with plain `grep`, not the search wrapper: one count of
  `kcbsdrm/` over the pages of `upstream/spec/` printed counts only (0 per page, 2 for `PROVENANCE.md`), one search ran
  on `kcbs.h`, and many ran on its own filtered copies of the 12 batch pages. Through the filter it read the
  plan's lines 121-232 and 264-330, a little more than the sections named in its brief; these name the excluded material
  and, at plan line 135, the other excluded code base's author handle, printed unmasked, none opened. Among agent A's
  scratch files it read only the round-22 results, filtered and with e-mail addresses masked, and it printed 8 filtered
  and masked lines of a search over the findings of rounds 1 to 22. Its batteries ran under memory and time limits, the
  longest for about 15 min; four small scripts ran without a memory limit, each for under about 1 min. Every Python run
  used `python3 -I -B`. It ran no oracle, no clean-room script, no generator and no program of the repository, and only
  compiled the three headers with test files of its own. It opened nothing under `core/`, `scripts/`, `examples/`,
  `contrib/kcbsdrm` or the quarantine folder and changed nothing in the repository.
- Verifier of L1 and the vectors, round 23: it read `L1-FORMAT.md` and `KCBS-ABI.md` with a file tool that the
  sealed-path filter cannot wrap; a count then found 0 sealed paths in both. Its plain `grep` and `awk` ran over several
  named pages at once and over the pages of `upstream/spec/` with `vectors/README.md`, with output through the filter;
  it did not use the search wrapper, and it hashed the eight scratch scripts that this file names without opening them.
  Through the filter it printed the plan's headings and lines 121-200, 216-232 and 264-320, which name the excluded
  material and, unmasked, the other excluded code base's author handle, none opened; the readability document's
  headings and Writing section; from the round-22 results, with e-mail addresses masked, the summary, every finding
  list and the full texts of some findings, which name earlier verifiers' scratch folders and scripts, none opened; and
  parts of `PROVENANCE.md`, two of them without e-mail masking, where a count found no e-mail address. Two tracebacks
  of its own one-line scripts were printed. Some outputs went without the filter: `git status`, `git log` and
  `git rev-parse`, one `ls -la` of an untracked file `bB.log` in the repository root, which it did not open, counts,
  dump hashes, and one `pgrep -af` of its own jobs, which printed the harness's shell wrapper command line; none held a
  sealed path or an e-mail address. Its own code read the six bundled dumps after checking their SHA-256 and walked the
  JSON files under `upstream/vectors/`. It ran `gen_vectors.py check` and `gen_formats.py check` without reading their
  source. Its batteries and sweeps ran under memory and time limits, each for under 20 min; its small case scripts ran
  without a memory limit, each for under 10 s. Agent A's task-list reminders appeared in its context. It ran no oracle,
  imported no clean-room script and created nothing in the repository.
- Verifier of writing and the clean room, round 23: it printed the plan's headings and lines 121-325 through the
  sealed-path filter, without e-mail masking; they name the excluded material as in earlier rounds, the OnAir URL and,
  at plan line 135, the other excluded code base's author handle, printed unmasked once, none opened. A helper of its
  own then took the handle from that line to mask and count it, and never printed it. It printed the readability
  document's headings and Writing section. From the round-22 results, filtered and with e-mail addresses and the handle
  masked, it printed the key structure, the summary, per-lens counts and ids, the writing lens's findings, the issue
  and fix of every other finding, the incidents of all four lenses and snippets of about 110 to 500 characters around
  figures; these name earlier verifiers' folders and scripts, the search wrapper's hash prefix, agent A's transcript, a
  harness tool-results file, the role-1 report paths, `core/SPEC.md` and other excluded material, none opened. Two
  first parses printed tracebacks of its own scripts. It saved the path-limited diff d200f71..084d690 of `upstream/`
  through the filter and printed word diffs of all 12 pages, that of `PROVENANCE.md` in full, filtered and masked. Its
  git commands were path-limited or printed no file list; one `git diff --stat` of everything outside `upstream/`
  printed nothing. Through the filter it printed parts of the batch pages and line-end and line-start snippets of its
  checkers. It printed the two RR1 lines of `README.md`, cut to 160 characters, and read line 15 of the two role-1
  reports by path, printing booleans, lengths and hash prefixes. It read `core/SPEC.md` by program and printed counts
  and batch line numbers only; to judge the shared runs it printed three batch passages that share tokens with it. It
  searched with plain `grep` on named batch files and on the glob of the 12 pages, and one count over every tracked file
  under `upstream/` printed counts only; it hashed the search wrapper without using it, and read `docs/glossary.md` and
  the plan by program only to compute heading anchors. It read agent A's transcript by program, printing its size and
  line count, the two invented frame-header lines with their counts (40 each), their first 5 line indices and a looser
  count, counts of file-and-line tokens by script, which name two clean-room scripts, with their first line indices, the
  count of traceback markers, the number of workflow ids, the missing id with its line indices, other line indices,
  tool-use counts, substring counts in agent A's later commands and the paths of agent A's later file reads and writes,
  none opened. Among agent A's scratch files it opened only the round-22 results; it hashed eight scratch scripts
  without opening them and listed no scratch folder. It ran `gen_formats.py check` once and printed its 11 output lines.
  Its own code read every tracked file under `upstream/` for licence ids and read and hashed the files listed in the
  seven `INDEX.json` files. Some outputs went without the sealed-path filter (git status counts, hashes, counts, checker
  summaries, transcript counts and listings of its own folder); none held a sealed path or an e-mail address. Agent A's
  task-list reminders appeared in its context. It created nothing in the repository.
- Agent A, round 24: it read the round-23 verification results, which held no sealed path, no e-mail address and not the
  other excluded code base's author handle, counted by program. It printed the summaries, checks and incidents of all
  four lenses through the sealed-path filter, with e-mail addresses and the handle masked. These name the excluded
  material that the plan names, the clean-room scripts, `core/SPEC.md`, earlier verifiers' scratch folders and files,
  agent A's scratch files and transcript, the search wrapper and workflow ids, none opened except the files of
  the round-23 simulation verifier named below. To test the new form of the host rule, it read
  the round-23 simulation verifier's host-rule script, the functions of its checks that test the lag conditions and sort
  pairs of GROUP events, its battery profiles and its result files, all written from the page text, and it ran that
  verifier's model, generator and those checks, unchanged, under a check of its own on the same 7,000 seeds, with memory
  and time limits. It printed parts of `KCBS-ABI.md`, `KCBSD-CLI.md`, `README.md`, `EVS-PLUGIN.md`, `KCBS-RECEIVER.md`,
  `L1-FORMAT.md` and `PROVENANCE.md`, and line-end snippets of its split checker over every page, some without the
  sealed-path filter; these pages hold no sealed path. It rewrapped paragraphs with a reflow script of its own, and
  compared by hash the words of the pages whose changes are line breaks only, and of the others outside its intended
  edits. Its own code counted sealed paths, e-mail addresses and that handle over every tracked file under `upstream/`
  and over its diff, printing counts only. It ran `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader
  and L1 model and the header compilations; it ran no oracle.
- Verifier of the simulation of section 4, round 24: through the sealed-path filter it printed `KCBS-ABI.md`
  sections 1 to 12, parts of `L1-FORMAT.md` and `KCBSD-CLI.md`, items 16 to 23 of `README.md` with the two RR1 quotes,
  the path-limited word diffs of three pages and the diff of `upstream/vectors/`, and the
  plan's lines 121-240 and 277-330, which name the excluded material and, at plan line 135, the other excluded code
  base's author handle, printed unmasked, none opened. It ran `git log --oneline -3`, which printed three commit
  subjects, and path-limited `git diff --stat` commands. It listed `upstream/`, `upstream/spec/` and `upstream/vectors/`
  and searched them for `__pycache__`. From the round-23 results it printed its own lens's summary and findings and the
  findings of other lenses that touch its area, through the e-mail and sealed-path filters; a first attempt printed a
  traceback of its own code. It searched with plain `grep` on named pages only and did not use the search wrapper.
  Agent A's task-list reminders appeared in its context. Its batteries ran under memory limits, each for under
  about 20 min; a few short scripts ran without an explicit limit, each for seconds. It opened no earlier verifier's or
  design folder and no folder of agent A, nothing under `contrib/kcbsdrm` or the quarantine folder, and no code in
  `core/`, `scripts/` or `examples/`; it ran no oracle and no program of the repository, and changed nothing in the
  repository.
- Verifier of the interfaces, round 24: it searched with plain `grep` over several named batch files at once in
  `upstream/spec/`, not recursively, with output through the sealed-path filter. It ran `git log --oneline -3`, which
  printed three commit subjects; its other git commands were path-limited, or `git show 084d690:<path>` of batch pages.
  From agent A's scratch files it printed, through the filter, the findings of the round-22 and round-23 results, and it
  hashed two scratch scripts without reading them. Through the filter and the e-mail mask it printed parts of
  `PROVENANCE.md` and the plan's lines 121-330, which name the excluded material and, at plan line 135, the other
  excluded code base's author handle, printed unmasked, none opened. Its Python ran with `python3 -I -B` under memory
  limits, two batteries for a few minutes each, and one foreground `sleep 60` was blocked. Its first battery pass
  flagged 2 cases that came from its own checker; it refined the checker and found 0 on the same seeds. It ran no
  oracle, no clean-room script and no program of the repository, opened nothing under `contrib/`, the quarantine folder,
  `scripts/` or `examples/`, no code in `core/`, no earlier verifier's folder and no folder of agent A, and wrote only
  to its own scratch folder.
- Verifier of L1 and the vectors, round 24: some outputs of batch files went without the sealed-path filter: two line
  ranges of `KCBS-ABI.md`, `grep -n` hits over the spec pages and `vectors/README.md`, the headings of `KCBX.md`,
  listings of vector folders, five hashes and one line of `l1/INDEX.json`; none held a sealed path. Through the filter
  it read the plan's sections "Two-person clean room", "Agent B" and "Order", which name the excluded material and, at
  plan line 135, the other excluded code base's author handle, none opened; the readability document's Writing section;
  and the round-22 and round-23 results, filtered for sealed paths and e-mail addresses. Its own code read the six
  bundled dumps at the paths that the recorded vectors list. It hashed the eight scratch scripts that this file names
  without opening them, and ran neither the search wrapper nor the oracle. It ran `gen_vectors.py check` and
  `gen_formats.py check` with `python3 -I -B` from its own folder. Its batteries ran under memory and time limits, each
  for under 5 min. It opened no clean-room script, no code in `core/`, nothing under `contrib/` or the quarantine
  folder, no earlier verifier's folder and no folder of agent A, and changed nothing in the repository.
- Verifier of writing and the clean room, round 24: it printed the plan's headings and lines 121-330 through the
  sealed-path filter and the e-mail mask; they name the excluded material as in earlier rounds and, at plan line 135,
  the other excluded code base's author handle, printed unmasked once, none opened. Its own code then took the handle
  from that line only to count and mask it, and never printed it. It printed the readability document's headings and
  Writing section. From the round-23 results, filtered and with e-mail addresses masked, and with the handle masked in
  the incidents, it printed the key structure, the summary, workflow progress entries cut to 300 characters, per-lens
  flags, counts and ids, every finding in full, the simulation lens's checks, the incidents of all four lenses and
  snippets of about 300 characters around figures; these name earlier verifiers' folders and scripts, a result file of
  the round-23 simulation verifier, agent A's transcript, the search wrapper's hash, an untracked log file,
  `core/SPEC.md`, the role-1 report paths and other excluded material, none opened. A first parse printed a traceback of
  its own one-line script. It saved the path-limited diff 084d690..08420ab of `upstream/` through the filter and printed
  its own word diffs of every page, that of `PROVENANCE.md` in full, filtered and masked. It ran `git log --oneline -3`,
  which printed three commit subjects; its other git commands were path-limited or printed no file list; one
  `git diff --name-only` with three glob pathspecs not limited to `upstream/` printed only `upstream/vectors/README.md`.
  Through the filter it printed parts of the batch pages, old versions of some lines with `git show 084d690:<path>`, and
  line-end and line-start snippets of its checkers. It read line 15 of the two role-1 reports by path, printing
  booleans, lengths and hash prefixes. It read `core/SPEC.md` by program and printed counts, batch line numbers,
  letter-and-digit shapes of six batch lines and token-class counts, and no text of it. It read agent A's transcript by
  program, printing its size and line count, the two invented frame-header lines with their counts (40 each), a looser
  count (80), the count of traceback markers (102), the number of workflow ids (36), the missing id with its line
  indices, other line indices, and counts of agent A's later tool uses by substring, with their line indices, lengths
  and booleans. Among agent A's scratch files it opened only the round-23 results; it hashed eight scratch scripts
  without opening them and listed no scratch folder. It searched with plain `grep` on named batch files and on the glob
  of the batch pages, and did not use the search wrapper. Its own code read every tracked file under `upstream/` for
  licence ids and counts, and read `docs/glossary.md` and the plan only to compute heading anchors. It ran
  `gen_formats.py check` once and compiled the headers with test files of its own; its transcript scans ran without a
  memory limit, each for under about 1 min. Some outputs went without the sealed-path filter (git status, counts,
  hashes, compiler output, transcript counts and listings of its own folder); none held a sealed path. Agent A's
  task-list reminders appeared in its context. It created nothing in the repository.
- Agent A, round 25: it read the round-24 verification results, which held no sealed path, no e-mail address and not the
  other excluded code base's author handle, counted by program. It printed the summaries, findings, checks and incidents
  of all four lenses through the sealed-path filter, with e-mail addresses and the handle masked. These name the
  excluded material that the plan names, the clean-room scripts, `core/SPEC.md`, earlier verifiers' scratch folders and
  files, agent A's scratch files and transcript, the search wrapper and workflow ids, none opened except the files of
  the round-23 simulation verifier that the files-read paragraph names. To trace the figures of round 23 (WR24-1), it
  ran that verifier's model, generator and checks again, unchanged, under checks of its own, with memory and time
  limits; it listed and hashed that verifier's folder, printed its three result logs, read the main loop of `host23.py`,
  the seed and profile lines of `bat23.py` and the import lines of `gen23.py` and `chk23.py`, and searched those files
  and `km23.py` for clock and environment calls. It printed the plan's headings, without the handle's line. It printed
  parts of `KCBS-ABI.md`, `KCBSD-CLI.md`, `README.md`, `STATUS-JSON.md`, `vectors/README.md` and `PROVENANCE.md` and the
  headings of `L1-FORMAT.md`, some without the sealed-path filter; these pages hold no sealed path. It rewrapped
  paragraphs with a reflow script of its own, and compared by hash the words of the pages whose changes are line breaks
  only, and of the others outside its intended edits. Its own code counted sealed paths, e-mail addresses and that
  handle over every tracked file under `upstream/` and over its diff, printing counts only. It ran
  `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1 model and the header compilations; it
  ran no oracle.
- Verifier of the simulation of section 4, round 25: many outputs of its own scratch files went without the sealed-path
  filter: listings of its scripts and result files, log tails and the results of its direct cases; they held only its
  own code and numbers, and no sealed path. Two short `python3 -` scripts without `-I -B` edited one of its own scratch
  files. One plain `grep` searched three named spec pages at once, with its output filtered. It searched `upstream/` for
  `__pycache__` and ran a path-limited `git status`. It hashed the search wrapper and used it. Its batteries ran under
  memory and time limits, each for under 20 min. It opened nothing under `contrib/kcbsdrm`, no clean-room script, no
  code in `core/` or `examples/`, no earlier verifier's folder and no folder of agent A; it ran no oracle, fetched
  nothing and changed nothing in the repository.
- Verifier of the interfaces, round 25: it read `KCBS-ABI.md`, `KCBSD-CLI.md` and lines 1-429 of `L1-FORMAT.md` with the
  Read tool, which does not filter; a count afterwards found no sealed path in them. It printed the headings of the
  readability document and of the plan, the readability document's Writing section and the
  plan's lines 121-200, 216-232 and 264-320, which name the excluded material and, at plan line 135, the other excluded
  code base's author handle, printed unmasked, none opened. One search with the search wrapper printed single matching
  lines, through the filter, of Markdown documents outside `upstream/` that agent A may read, under `docs/` and
  `examples/`, none under `examples/dec05/live-map/`. From agent A's scratch files it printed
  the round-24 results through the filter, and it hashed the search wrapper and eight named scripts without opening
  them. It ran one foreground `sleep 1`. A few small scripts ran without a memory limit, each for seconds; its batteries
  ran under memory and time limits, one for about 3 min in the background. Its Python ran with `python3 -I -B` in its
  own folder. It opened nothing under `contrib/`, the quarantine folder or `scripts/`, no code in `core/` or
  `examples/`, no earlier verifier's folder and no folder of agent A, and changed nothing in the repository.
- Verifier of L1 and the vectors, round 25: it read lines 1-550 of `L1-FORMAT.md` and lines 1-414 and 560-865 of
  `KCBS-ABI.md` with the Read tool, which does not filter; a count afterwards found no sealed path in either. It listed
  the folder `dumps/`, which printed file names and sizes, and read the six dumps as bytes after checking their
  SHA-256 against the recorded vectors. Its `git ls-files` and `git diff` commands were path-limited and filtered. It
  hashed the search wrapper and the seven scratch scripts that this file names without opening them, and did not use the
  wrapper. Through the filters it printed the round-24 findings and parts of the plan, which name the excluded material,
  of `PROVENANCE.md` and of `KCBX.md`. One test output printed unit bytes of its own synthetic generator, and
  `pgrep -af` printed the command lines of its own jobs. One of its scripts started an unguarded loop when it was
  imported, and it stopped that script after about 2 min. It ran `gen_vectors.py check` and `gen_formats.py check` with
  `python3 -I -B` under memory and time limits. It ran no oracle and no clean-room script, read no code in `core/`,
  `scripts/` or `examples/`, and changed nothing in the repository.
- Verifier of writing and the clean room, round 25: it printed the plan's headings and lines 121-330 through the
  sealed-path filter and the e-mail mask; they name the excluded material and, at plan line 135, the other excluded code
  base's author handle, printed unmasked once, none opened. Its own code then took the handle from that line only to
  count it. It printed the readability document's headings and Writing section. Its first git command printed the
  status, three commit subjects and the branch name without the filter; its other git commands were path-limited, and
  one diffstat of everything outside `upstream/` printed nothing. It saved the path-limited diff of `upstream/` and
  printed it through the filter and the e-mail mask. From the round-24 results, filtered and with the handle masked, it
  printed the summary, per-lens flags, counts and ids, its own lens's findings in full, the other lenses' findings cut
  to 1,500 characters, snippets around figures and the incidents of all four lenses; a first parse printed a traceback
  of its own code. It printed the seven result logs that its brief allows: `hostA.log` of
  the round-23 simulation verifier, agent A's `r24/cA.log` and `r24/cB.log`, and four logs of agent A's `r25/` folder.
  It hashed without opening the eight files of the round-23 simulation verifier, `r24/content24.py`, `r25/content25.py`,
  the seven scripts that this file names and the search wrapper. Through the filter it printed parts of the batch pages,
  snippets of its checkers and word diffs. It read line 15 of the two role-1 reports by path, printing booleans, lengths
  and hash prefixes. It read `core/SPEC.md` by program, printing counts, line numbers and token classes, and printed two
  ranges of batch lines that share 8-token runs with it. It read agent A's transcript by program, printing its size and
  line count, the two invented frame-header lines with their counts, the count of traceback markers, workflow-id counts
  and line indices, and for a few commands their lengths, booleans and the base names of the files they named. It
  searched with plain `grep` on named batch files and on the glob of the batch pages and did not use the search wrapper.
  It ran `gen_formats.py check` once and compiled the headers with test files of its own; it ran no oracle and no
  clean-room script. Its link checker read `docs/glossary.md` and the plan by program to compute anchors, printing
  nothing, and its small checkers ran without a memory limit, each for seconds. Some outputs went without the filter
  (git status and log, counts, hashes and compiler output); none held a sealed path. Agent A's task-list reminders
  appeared in its context. It created nothing in the repository.
- Agent A, round 26: it read the round-25 verification results, which held no sealed path, no e-mail address and not the
  other excluded code base's author handle, counted by program. Its own script wrote the summaries, findings, checks and
  incidents of all four lenses to files of its own through the sealed-path filter, with e-mail addresses and the handle
  masked, and it read those files with the Read tool, which does not filter. These name the excluded material that the
  plan names, the clean-room scripts, `core/SPEC.md`, earlier verifiers' scratch folders and files, agent A's scratch
  files and transcript, the search wrapper and workflow ids, none opened. To see how it had read the results file in
  round 24, it printed the first lines of its own round-24 extract script, whose mask pattern holds that handle; the
  handle so appeared once in agent A's own tool output, and in no file of the repository. It printed parts of
  `KCBS-ABI.md`, `KCBSD-CLI.md`, `README.md` and `PROVENANCE.md`, some without the sealed-path filter; these pages hold
  no sealed path. It rewrapped paragraphs with a reflow script of its own, and compared by hash the words of the pages
  whose changes are line breaks only, and of the others outside its intended edits. Its own code counted sealed paths,
  e-mail addresses and that handle over every tracked file under `upstream/` and over its diff, printing counts only. It
  ran `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1 model and the header compilations;
  it ran no oracle.
- Verifier of the simulation of section 4, round 26: the auto-mode classifier refused one `git diff --stat` of
  everything outside `upstream/`, which printed nothing; its later diffs were path-limited under `upstream/`. A
  foreground `sleep` was blocked, and it waited on its background jobs with a loop. It piped every multi-line output
  through the sealed-path filter and searched only named spec pages with plain `grep`. Besides the batch pages it
  printed lines 121-170, 216-233 and 277-321 of the plan, which name the excluded material and, at line 135, the other
  excluded code base's author handle, none opened, and parts of the round-25 results. Its Python ran with
  `python3 -I -B`, and its batteries ran in the background under a memory limit of 3 GiB, each for under about 20 min.
  It opened nothing under `contrib/kcbsdrm` or the quarantine folder, no clean-room script, no code in `core/`,
  `scripts/` or `examples/`, no earlier verifier's folder and no folder of agent A; it ran no oracle, fetched nothing
  and changed nothing in the repository.
- Verifier of the interfaces, round 26: a background job that it started in the wrong folder wrote four small files into
  the root of the repository, which said only that Python could not open its script, and a fifth that said "done"; it
  printed their first bytes through the filter and deleted them, and `git status` was empty again. No tracked file
  changed, and Python did not start there. Outputs of its own scratch scripts (battery tails, directed cases, listings
  and hashes of its folder, the compile loop) went without the sealed-path filter; they held only its own data and code.
  With the Read tool it read one harness file, the saved output of its own filtered command that printed
  the round-25 findings. It used the search wrapper three times, printing only lines of `upstream/` pages through the
  filter, and ran one `grep` over eight named spec pages at once, filtered. Through the filter it printed the plan's
  headings and lines 121-200, 216-232 and 264-320, which name the excluded material and, at line 135, the other excluded
  code base's author handle, none opened, the round-25 results and parts of `PROVENANCE.md`, with e-mail addresses
  masked. It hashed the search wrapper and seven named scratch scripts without opening them. Its batteries ran under
  memory and time limits; its short directed scripts ran without them, each for under 2 s. It opened nothing under
  `contrib/` or the quarantine folder, no code in `core/`, `scripts/` or `examples/`, no earlier verifier's folder and
  no folder of agent A, ran no oracle, and changed nothing tracked in the repository.
- Verifier of L1 and the vectors, round 26: through the sealed-path and e-mail filters it printed parts of
  the round-25 results, the plan's lines 121-200, 216-232 and 264-320, which name the excluded material and, at
  line 135, the other excluded code base's author handle, none opened, and the readability document's Writing section.
  It printed parts of the batch pages and of `PROVENANCE.md` with `sed` or `cat` through the filter, and searched only
  named files with plain `grep`. Its git commands were path-limited and filtered. It read the six dumps as bytes at the
  paths that the recorded vectors list, after checking their SHA-256, without listing `dumps/`. It hashed the search
  wrapper and seven named scratch scripts without opening them. It ran `gen_vectors.py check`, `gen_formats.py check`
  and `gen_vectors.py inputs` with `python3 -I -B` under memory and time limits, the last writing only to its own
  folder. `pgrep -af` printed the command lines of its own jobs. Some of its scripts ran another script's battery again
  when they imported it, under memory limits, for seconds to minutes. It ran no oracle and no clean-room script, read no
  code in `core/`, `scripts/` or `examples/`, and changed nothing in the repository.
- Verifier of writing and the clean room, round 26: it printed the plan's headings and lines 121-232 and 264-320 through
  the sealed-path filter, without the e-mail mask; they name the excluded material and, at line 135, the other excluded
  code base's author handle, printed unmasked once, none opened. Its code then kept the handle in a scratch file of its
  own only to count it, printing its length and counts, and deleted that file. It printed the readability document's
  headings and Writing section. Its first git command printed the status, three commit subjects and the full HEAD hash
  without the filter; its other git commands were path-limited and filtered, among them `git blame` of three lines of
  `PROVENANCE.md`. From the round-25 results, through the filter and the e-mail mask, it printed the summary, per-lens
  flags, counts and ids, its own lens's findings, the issue and fix of twelve findings of other lenses, the incidents of
  all four lenses and snippets around figures; a first parse printed a traceback of its own code. Through the filter it
  printed parts of the batch pages, word diffs of all twelve pages and its checkers' output. It read line 15 of the
  two role-1 reports by path, printing booleans, lengths and hash prefixes, and `core/SPEC.md` by program, printing
  counts, line numbers and token classes. It read agent A's transcript by program, printing its size and line counts,
  the two invented frame-header lines with their counts, workflow-id counts, four workflow ids and line indices,
  tool-call counts and the base names of the files that agent A's commands named. Its link checker read
  `docs/glossary.md` and the plan by program, printing nothing. It searched with plain `grep` on named files and on the
  glob of the batch pages, and did not use the search wrapper; it hashed the wrapper and seven named scripts without
  opening them. It ran `gen_formats.py check` once; it ran no oracle and no clean-room script. Its small checkers ran
  without a memory limit, each for seconds. Some outputs went without the filter (the first git command, counts, hashes
  and a listing of its own folder); none held a sealed path. Agent A's task-list reminders appeared in its context. It
  created nothing in the repository.
- Agent A, round 27: it read the round-26 verification results, which held no sealed path, no e-mail address and not the
  other excluded code base's author handle, counted by program. Its own script wrote the summaries, findings, checks and
  incidents of all four lenses to files of its own through the sealed-path filter, with e-mail addresses and the handle
  masked, and it read those files with the Read tool, which does not filter. These name the excluded material that the
  plan names, the clean-room scripts, `core/SPEC.md`, earlier verifiers' scratch folders and files, agent A's scratch
  files and transcript, the search wrapper and workflow ids, none opened. It printed the verdicts, the counts per
  severity and the finding ids from the results file by program. To see what its extract script filters, it printed some
  lines of that script, leaving out the lines of the mask pattern and masking the pattern. It printed parts of
  `KCBS-ABI.md`, `KCBSD-CLI.md` and `PROVENANCE.md`, some without the sealed-path filter; these pages hold no sealed
  path. It rewrapped paragraphs with a reflow script of its own, and compared by hash the words of the pages whose
  changes are line breaks only, and of the others outside its intended edits. Its own code counted sealed paths, e-mail
  addresses and that handle over every tracked file under `upstream/` and over its diff, printing counts only. It ran
  `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1 model and the header compilations; it
  ran no oracle.
- Verifier of the simulation of section 4, round 27: through the sealed-path filter it printed lines 121-330 of the plan
  without line 135; they name the excluded material, none opened. Its first git commands, `git status --short` over the
  whole working tree, which printed nothing, `git log --oneline -3`, which printed three commit subjects and no file
  lists, and later `git rev-parse HEAD`, were not path-limited; its diffs were path-limited under `upstream/` and
  filtered. Through the filter it printed its own lens of the round-26 results in full and eight findings of other
  lenses. It read the batch pages in parts and ran plain `grep` on five named pages, filtered. Its first background
  launch of a battery lost its jobs and left empty output files, and it ran them again. Its batteries ran under a memory
  limit of 3 GiB, each for at most about 10 min; `p3bat.py`, `t_nx.py` and its small directed scripts ran without a
  limit, each for under about a minute. It changed its own model and generator during the work and reports only the
  figures of the battery run after the change. Its Python ran with `python3 -I -B`. It opened nothing under
  `contrib/kcbsdrm` or the quarantine folder, no clean-room script, no code in `core/`, `scripts/` or `examples/`, no
  earlier verifier's folder and no folder of agent A, and did not use, open or hash the search wrapper; it ran no
  oracle, fetched nothing and changed nothing in the repository.
- Verifier of the interfaces, round 27: through the filter it printed the plan's headings and
  lines 121-340 without line 135, which name the excluded material, none opened. Through the filter and the e-mail mask
  it printed every lens's findings and its own lens's summary, checks and incidents from the round-26 results, saved
  that text in its folder and printed it again, and printed parts of `PROVENANCE.md` and of its diff. It read
  `KCBS-ABI.md` and `KCBSD-CLI.md` in full and parts of six other pages and of `kcbs.h`, all through the filter, and ran
  plain `grep` over several named pages in one command or loop, filtered; one `grep -c` for sealed paths over those
  pages printed only counts, all 0. Its git commands were `status --short`, `log --oneline -3`, `rev-parse HEAD` and
  path-limited diffs under `upstream/`, filtered. Outputs of its own scratch scripts (batteries, directed cases, sweeps,
  the compile loop, a listing of its folder and hashes of eight of its scripts) went without the filter; they held only
  its own data and code. It hashed the search wrapper and seven named scratch scripts without opening them. Its
  batteries ran under memory and time limits, the longest for 83 s; its short scripts ran without a memory limit, each
  for at most about 20 s. It opened nothing under `contrib/` or the quarantine folder, no code in `core/`, `scripts/` or
  `examples/`, no earlier verifier's folder and no folder of agent A, ran no oracle, fetched nothing and changed nothing
  in the repository.
- Verifier of L1 and the vectors, round 27: its first command printed `git status --short`, which was empty, three
  commit subjects and the full HEAD hash without the sealed-path filter; none holds a sealed path. One
  `git diff --name-status` of header files was not limited to `upstream/`; it went through the filter and printed
  nothing. Through the filter it printed the plan's headings and lines 121-330 without line 135, which name the excluded
  material, none opened. Its own script wrote all four lenses of the round-26 results to files of its own through the
  filter and the e-mail mask, and it printed parts of them; a first parse printed a traceback of its own code. The
  harness saved one filtered output to a file, which it did not open. Through the filter it printed parts of seven batch
  pages and of `PROVENANCE.md`, also e-mail masked, and searched only named files with plain `grep`. It read the six
  dumps as bytes at the paths that the recorded vectors list, without listing `dumps/`, and checked their SHA-256 in the
  same run that fed them to its model; all six matched. `pgrep -af` printed the command lines of its own jobs. Its
  batteries and the generator checks ran with `python3 -I -B` under memory and time limits, each for up to about 2 min;
  some short scripts ran without a memory limit, each for under about 5 s, and a few one-line edits of its own scripts
  ran without `-I -B`, importing nothing from the repository. It ran no oracle and no clean-room script, read no code in
  `core/`, `scripts/` or `examples/`, did not open the readability document, opened no earlier verifier's folder and no
  folder of agent A, fetched nothing and changed nothing in the repository.
- Verifier of writing and the clean room, round 27: through the sealed-path filter and the e-mail mask it printed the
  plan's headings and lines 121-232 and 264-330 without line 135, and later lines 132-134 and 136-138; they name the
  excluded material, none opened. For line 135 it printed only the shape of its letters; its code took the other
  excluded code base's author handle from that line in memory and printed only that it was found, its length and counts.
  It printed the readability document's headings and Writing section. Its first command printed `git status`, the short
  HEAD hash and the branch name without the filter, and a later one three commit subjects of `git log` limited to
  `upstream/`; `git blame` of two lines of `KCBS-ABI.md` and `git log -L` of one line of `L1-FORMAT.md` printed one hash
  each. Its other git commands were path-limited under `upstream/` and filtered. Its filtered diff of `PROVENANCE.md`
  was larger than the tool's output limit; the harness saved it to a file in agent A's session folder and showed a
  filtered preview, and it did not open that file. From the round-26 results, through the filter and the e-mail mask, it
  printed the top-level keys, the per-lens flags, counts and ids, the full text of eighteen findings, the incidents of
  all four lenses and snippets around figures; two tracebacks of its own code and the Python standard library appeared.
  Through the filter it printed parts of five batch pages, diffs and its checkers' output; one `grep` printed two lines
  of `STATUS-JSON.md` that hold a dump file name with a host name. It read line 15 of the two role-1 reports by path,
  printing booleans, lengths and hash prefixes, and `core/SPEC.md` by program, printing counts, line numbers and token
  classes. It read agent A's transcript by program, printing its size and line counts, the two invented frame-header
  lines with their counts and indices, workflow-id counts, the one missing workflow id, tool-call counts, booleans,
  token classes and the base names of files that agent A read; one print listed single words of agent A's filter
  commands. Its link checker read `docs/glossary.md` and the plan by program and printed nothing from them; a first run
  of its index checker printed key names and base names of vector files. It searched with plain `grep` on named files
  and on the glob of the batch pages, and did not use the search wrapper; it hashed the wrapper and seven named scripts
  without opening them. It ran `gen_formats.py check` once; it ran no oracle and no clean-room script. Its small
  checkers and transcript scans ran without a memory limit, each for seconds. Some outputs went without the filter (git
  output, counts, hashes, transcript counts and a listing of its own folder); none held a sealed path. Agent A's
  task-list reminders appeared in its context. It created nothing in the repository.
- Agent A, round 28: it read the round-27 verification results, which held no sealed path, no e-mail address and not the
  other excluded code base's author handle, counted by program. Its own script wrote the summaries, findings, checks and
  incidents of all four lenses to files of its own through the sealed-path filter, with e-mail addresses and the handle
  masked, and it read those files with the Read tool, which does not filter. These name the excluded material that the
  plan names, the clean-room scripts, `core/SPEC.md`, earlier verifiers' scratch folders and files, agent A's scratch
  files, transcript and session folder, the search wrapper and workflow ids, none opened. It printed parts of
  `KCBS-ABI.md`, `KCBSD-CLI.md`, `L1-FORMAT.md` and `PROVENANCE.md` and the diff of `README.md` through the sealed-path
  filter, some of them, at three commands, without that filter; those outputs hold no sealed path. It printed parts of
  its own edit, reflow and check scripts, and one run of its reflow script printed a traceback of its own code. It
  rewrapped paragraphs with a reflow script of its own, and compared by hash the words of the pages whose changes are
  line breaks only, and of the others outside its intended edits. Its own code counted sealed paths, e-mail addresses
  and that handle over every tracked file under `upstream/` and over its diff, printing counts only. It ran
  `gen_formats.py check` and `gen_vectors.py check`, its own KCBX reader and L1 model and the header compilations; it
  ran no oracle.
- Verifiers of round 28 (simulation, interfaces, L1 and the vectors, writing and the clean room): their incidents are
  kept as they declared them, filtered and masked, in `docs/upstream-spec-verification-round28-2026-12-13.md`. None
  opened, listed or searched anything under `contrib/` or the quarantine folder, read a clean-room source or code in
  `core/`, `scripts/` or `examples/`, or ran the oracle, and none changed the repository. Each printed the
  plan's lines 121-340 at most, without line 135, through the sealed-path filter; those lines name the excluded
  material, none opened. The harness blocked one foreground `sleep` of the simulation verifier. The L1 verifier's
  scratch code printed two tracebacks of its own. The writing verifier's first git command and some counts, hashes and
  listings went without the filter and held no sealed path; it read agent A's transcript by program, printing counts,
  indices and booleans; and one of its n-gram classifiers printed, lower-cased, the shared 8-token runs of
  `core/SPEC.md` for 9 older batch lines, where the brief asked for counts and line numbers only (the spec side may read
  `core/SPEC.md`).
- Agent A, after round 28: the workflow's completion notice printed the start of the raw round-28 results without the
  sealed-path filter; the results hold no sealed path, no e-mail address and not the other excluded code base's author
  handle, counted by program. Its own script wrote the results to files of its own through the filter, with e-mail
  addresses and the handle masked, and it printed the finding headers, issues and fixes and grepped the incidents from
  those files. It saved the filtered and masked results in `docs/upstream-spec-verification-round28-2026-12-13.md`. It
  printed parts of `PROVENANCE.md`, of the docs index and of the 2026-12-11 brief, some without the filter; these hold
  no sealed path. It ran no oracle.
- Agent A, round 29 (continuation session): it read the briefs, the round-28 record, the docs index, the spec pages and
  headers, and prefixes of two `INDEX.json` files. Some git, `ls`, `head` and `grep` commands ran without the
  sealed-path filter and held no sealed path; the `PROVENANCE.md` diff ran through the filter. A one-liner checking
  line 135 of `docs/upstream-prep-plan-draft-2026-12-11.md` printed only token counts and lengths, never the line or the
  excluded author handle. A first run of `check_cleanroom.py` printed a `RuntimeError` traceback of its own code only.
  Its check scripts read `core/SPEC.md`, line 15 of the two role-1 reports and
  `docs/upstream-prep-plan-draft-2026-12-11.md` by program, printing counts and booleans only (0 sealed paths,
  0 e-mail addresses, 0 frame headers, 0 occurrences of the excluded author handle, 0 shared 8-grams and 6-grams). It
  ran the header compiles, `gen_vectors.py check`, `gen_formats.py check` and the index and writing checks; it ran no
  oracle and opened no excluded file.
- Verifiers of round 29 (`abi-simulation`, `interfaces`, `l1-vectors`, `writing-cleanroom`): none opened, listed or
  searched anything under `contrib/` or `/home/user/quarantine`, read a clean-room source or code in `core/`,
  `scripts/` or `examples/`, or ran the oracle, and none changed the repository. Each read only permitted spec and
  doc pages and ran `python3 -I -B` in its own scratch folder; scratch-script tracebacks printed only their own code.
  During a `ps` check for its own Python jobs, `abi-simulation` saw the command line of the parallel `writing-cleanroom`
  process without opening its folder. `writing-cleanroom` read `core/SPEC.md` and plan line 135 in memory only
  (0 text printed), hashed the six `dumps/*.msc.bin` files against `recorded/R*.json`, searched
  `/home/antigravity/.gemini` outside `/scratch/` to confirm `transcript.jsonl` is absent, and cancelled
  `gen_vectors.py check` after 5m55s.
- Agent A, round 30 (continuation session): it read `upstream/spec/README.md` section 5.2 and parts of this file, saved
  the round-29 summary in its scratch folder, updated `check_writing.py` and ran its five check scripts; some `ls` and
  `sha256sum` commands ran without the sealed-path filter and held no sealed path. It ran no oracle and opened no
  excluded file.
- Verifier of round 30 (`writing-cleanroom`): it read permitted `upstream/` and `docs/` pages, read `core/SPEC.md`,
  line 15 of the two role-1 reports and `docs/upstream-prep-plan-draft-2026-12-11.md` (with line 135 read in memory
  only, never printed) by program, and ran `sha256sum` on only the five named check scripts in agent A's scratch folder
  without opening or listing them. It ran path-limited git commands, `gen_formats.py check`, all 16 header compiles
  and its own scratch checkers with `python3 -I -B`; a first run of `verify_cleanroom_and_meta.py` printed a `KeyError`
  traceback of its own code only. It opened no excluded file, ran no oracle and changed nothing in the repository.
- Agent A, after round 30: it saved the round-30 results in its scratch folder, dropped the WIP labels across the twelve
  batch pages, the three headers and `docs/README.md`, recorded round 30 in this file, compiled the headers, and ran
  `gen_vectors.py check`, `gen_formats.py check` and its index, clean-room and writing checks; it ran no oracle and
  opened no excluded file.
- Agent A, owner confirmation on 2026-12-13: it updated the status lines across the twelve batch pages
  and three headers, updated `upstream/spec/README.md` section 5 and this file, compiled the headers, ran
  `gen_vectors.py check`, `gen_formats.py check` and its index, clean-room, writing and 6-gram checks, and wrote the
  owner-decisions record; it ran no oracle and opened no excluded file.
- `KCBS-ABI.md` clarification for agent B on 2026-12-13: agent B halted before writing C code and recorded six
  questions (`Q1` to `Q6`) in its clean-room `PROVENANCE.md`. With the owner's approval on 2026-12-13 (`Q1-A`, `Q2-A`,
  `Q3-A`, `Q4-A`, `Q5-A`, and `Q6-A`), the coordinator updated [`KCBS-ABI.md`](KCBS-ABI.md) sections 1, 3.1, 3.2, 3.3,
  4.5, 5.1, 6, 7.1, 7.2, 8, and 11, [`README.md`](README.md) section 5, and this file; `kcbs.h`, `L1-FORMAT.md`, and
  `../vectors/` stayed unchanged from commit `4339b80`. No excluded file was opened and no oracle was run.

## Layer L2 spec batch (2026-12-13)

### Files read by agent A (L2)

- `scripts/group_text_keys.py` (SHA-256 `104c501358cec749abf3ff2b2a585662363a4648915e9846360def97146e7b6e`,
  `GPL-2.0-or-later`, explicitly permitted for roadmap steps 4 and 5).
- `models/kcbs-text-keys-v1.npz` (schema, array shapes/dtypes, and `pmi` SHA-256
  `45d877719cbabf7c1e76c7f7b8f4cf50f261c31ee2f14eb28a2a2a5f956c01c3`; file SHA-256
  `a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321`) and `models/README.md`.
- `examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md` and `examples/dec05/m1-capture/ANALYSIS-SPEC.md` (role-0 and role-1
  masks, rule LA, rule RF, `R_complete`, role-0 syntax audit contract, audit claim note, and base text grammar).
- `examples/dec05/m1-capture/results/role1/role1_report_3205.txt` and `role1_report_6140.txt` line 15 (both verbatim
  RR1 sentences).
- `docs/review-pwxdev-kcbs2-drm-player-2026-12-11.md`, `docs/upstream-prep-plan-draft-2026-12-11.md` (lines 1-134 and
  136-331, loading line 135 in memory only for the check script and never printing it),
  `docs/next-session-readability-2026-12-11.md`, `docs/upstream-koryofront-licence-2026-12-05.md`, and `docs/README.md`
  (lines 30-80).
- All specification pages and headers under `upstream/spec/`, all generators and README under `upstream/vectors/`,
  `upstream/README.md`, and `upstream/libkcbs-core/Makefile`.

### Script and model SHA-256 digests (L2)

| File | SHA-256 | Access |
|---|---|---|
| `scripts/group_text_keys.py` | `104c501358cec749abf3ff2b2a585662363a4648915e9846360def97146e7b6e` | read (`GPL-2.0-or-later`) |
| `scripts/parse_text_records.py` | `cb724e5c64413d41b2cfbd0289eebe075c9e0c8f336595d3a8ce0041be1be2f6` | hash and `blackbox.sh` only |
| `scripts/native_text_records.py` | `a0249ac25dfd51c300482e830b3020029738931876109d6122279bc01383159` | hashed only |
| `scripts/group_key_audit.py` | `595ec3b2c2965a975f1bb3e0a1ea10c1504ab3dd9dcdb22672aafd328918c2f6` | hash and `--help` via `blackbox.sh` |
| `models/kcbs-text-keys-v1.npz` | `a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321` | schema and `pmi_sha256` read |

### Black-box runs (L2)

- `T1` to `T6`: black-box probes of `scripts/parse_text_records.py` (default base mode, without `--extended`) through
  `upstream/vectors/blackbox.sh`, reading `stdout.txt` and `status.txt` only (never `stderr.txt`), confirming header
  bits, zero padding, trailing fill block rules, strict UTF-16LE decoding, and C99 BMP charset gate boundaries, plus
  `--help` confirming the KoryoFront `--extended` grammar exclusions.
- `R1-idle`: black-box run of `IDLE_MESSAGE` check against bundled dump `R01` (`hl5ntr...3205.000__c000.msc.bin`),
  confirming 69 idle groups with prefix `68 f0 TextMessage is sending...` + CRC-16 `0x9DCE` and `00 00 00` trailer.
- `upstream/vectors/gen_l2_vectors.py oracle`: differential black-box verification through
  `upstream/vectors/blackbox.sh` checking `T01` to `T17` against `scripts/parse_text_records.py` (base mode, status `0`
  for non-empty and `1` for empty) and `L201` / `L205` against `scripts/group_text_keys.py` (`0` mismatches).

### Self-checks (L2)

- Charset table parity against Python 3.12 (`0` mismatches across the 27-range allowed BMP printable table excluding
  `U+00A0`, `U+00AD`, `U+3000`, `U+321F`, and `0` mismatches across the 17-range alphanumeric table excluding `0xBBBB`).
- 24 header compilations under `gcc -std=c99`, `clang -std=c99`, `g++ -std=c++11`, and `clang++ -std=c++11` with
  `-Wall -Wextra -pedantic -Werror -I upstream/spec`, plus standalone MIT compiles of `kcbx.h` and `kcbs_evs.h` without
  `upstream/spec` on `-I` (`24/24` passed).
- Vector generators and verification: `gen_formats.py write/check`, `gen_l2_vectors.py write/check/oracle/inputs`,
  `gen_vectors.py check`, `libkcbs-core` (`check-abi`, `check-cpp`, `check-san`, `check-vectors`), and the writing,
  SPDX, 8-gram, RR1, link, `INDEX.json`, and frozen-file checks.

### Independent verification (L2)

- L2 round 1 (commit `3ecb49b`): independent verifier (`l2-spec-verifier`) audited the WIP batch without reading
  `contrib/kcbsdrm/`, any of the nine clean-room scripts, `scripts/group_key_audit.py`, `core/` code, KoryoFront or
  PWxDev files, `/home/user/quarantine`, `blackbox.sh` `stderr.txt`, `gen_l2_vectors.py`, or `gen_formats.py`. Writing
  new verification code under `/tmp/l2-verifier/` from the specification prose alone, it independently reproduced
  `L201` (2/2), `L202` (11/11), `L203` (audit slots, role-0 exact, role-1 partial), `L204` (`655,724`-byte `KMTK` v1
  check and 6 invalid cases), `L205` (all 4 Viterbi solve cases matching `ks`, `provenance`, `score`, `margin5`,
  `margin8`, and `column_margin`, plus parity with `scripts/group_text_keys.py`), `T01` to `T18` (including 16-block
  FIFO wrap/lookahead/idle flush and Python 3.12 charset parity), KCBX `K08`/`K09`/`R21`/`R22`, all 141 `INDEX.json`
  digests, 24/24 C99/C++11 header compiles, `libkcbs-core` checks (`check-abi`, `check-cpp`, `check-san`,
  `check-vectors`), and clean-room/SPDX/8-gram/RR1/writing checks. Verdict: `accepted` (`0` must, `2` should, `4` note).
- L2 round 2 (commit `02f66cc`): agent A fixed both `should` findings (restored `"handle, the"` in `EVS-PLUGIN.md`
  section 4; documented `kcbs_key_solve_opts` fields, `out->counter`, `out->prev_unit_used`, and full unmask prototypes
  in `KCBS-KEYS-ABI.md`; matched `has_prev_unit`/`has_next_unit` in `L2-FORMAT.md`) plus notes 1 and 2 (64-bit `KMTK`
  size arithmetic and explicit `req_blocks` wait rule for `final == 0` and `final == 1` in `L2-FORMAT.md` section 7.6).
  The verifier confirmed every fix, reproduced `T18` (`6/6`) plus a cross-group 4-group `L=126` (`12`-block peak FIFO)
  edge case from the revised prose, re-ran clean-room, writing, link, and black-box vector checks, and returned
  `VERDICT: accepted` (`0` must, `0` should, `2` non-blocking notes). Exposure count across both rounds: `0` sealed
  or excluded files, handles, or `stderr.txt` contents; repository stayed read-only throughout verification.
- Agent A after round 2: dropped `WIP (unreviewed)` across L2 specs, headers, and `../vectors/README.md`, updated this
  section, `README.md`, `../README.md`, and `../../docs/README.md`, and ran the full final check suite.
- Agent A, Layer L2 owner confirmation on 2026-12-13: on branch `antigravity/upstream-l2-spec` (commit `d2d94c9`), the
  owner confirmed the Layer L2 specification, vectors, and all ten defaults in [`README.md`](README.md) section 5.4.
  Agent A recorded the confirmation in
  [`owner-decisions-l2-2026-12-13.md`](../../docs/owner-decisions-l2-2026-12-13.md), updated the status lines across
  the L2 specs, headers, `../vectors/README.md`, and `../README.md`, wrote the step-5 brief
  (`docs/next-session-libkcbs-keys-2026-12-13.md`), updated `docs/README.md` and `docs/roadmap.md`, re-ran checks,
  merged to `main`, and pushed.

### Accidental exposures (L2)

- One benign `ValueError` traceback on permitted `GPL-2.0-or-later` `scripts/group_text_keys.py` line 64
  (`np.asarray(tails, np.uint8)`) while testing invalid-shape input handling; 0 lines of any clean-room script exposed.
- 0 sealed paths (`contrib/kcbsdrm/reference` or `contrib/kcbsdrm/keys`) opened, listed, or printed; 0 KoryoFront or
  PWxDev source or data files read; 0 `stderr.txt` files opened; 0 occurrences of the excluded author handle.
