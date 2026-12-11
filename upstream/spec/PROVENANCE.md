<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Provenance of the upstream spec and vectors (agent A)

Status: WIP (work in progress, unreviewed). This is the provenance file of agent A, the spec side of the two-person
clean room, as the [work plan](../../docs/upstream-prep-plan-draft-2026-12-11.md) defines it. It grows with each batch
of the session of 2026-12-11. A section is final when the verifier of its batch accepts it. The section "Review of the
work plan" was accepted with the plan in round 4. The sections on files read, outside sources, black-box runs and the
spec batches are added in step 2 of the plan.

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
