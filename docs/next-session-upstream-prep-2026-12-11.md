# Next-session brief: upstream preparation, spec side (written 2026-12-11 UTC)

Status (added 2026-12-13): superseded as the prompt by
[`next-session-upstream-prep-2026-12-13.md`](next-session-upstream-prep-2026-12-13.md). Its sections "What the spec
side may read and run", "Do not change", "Checks" and "Fresh container" still apply.

This file replaces [`next-session-readability-2026-12-11.md`](next-session-readability-2026-12-11.md), the brief for
the readability pass. That pass is done; its record is
[`readability-review-2026-12-11.md`](readability-review-2026-12-11.md). Paste the prompt below into a new session. The
rest of the file gives the detail the prompt points to.

## The prompt to paste

```text
You are continuing the KCBS DRM decoding project (GitHub repository skgsara/kcbs-drm, public). Read
docs/next-session-upstream-prep-2026-12-11.md on main first; it holds the detail for everything below. Terms are
defined in docs/glossary.md, and docs/README.md says which documents are current.

GOAL OF THE PROJECT. Decode North Korea's KCBS-2 DRM shortwave broadcast from raw I/Q alone, give good audio for each
kind of content it carries (speech in EVS ACELP frames, music in EVS TCX20 and HQ transform frames), and contribute
the decoder to the open receiver projects (Dream, DecDRM, OpenWebRX / OpenWebRX+, KiwiSDR, onair). The bar for
shipping the music path is milestone M1 (docs/M1-protocol-2026-12-05.md). The M1 Registered Report
(docs/M1-registered-report-2026-12-11.md) records M1 as not met on the registered capture: condition 2's conceal-only
half was not measured. The owner's decisions are in docs/owner-decisions-2026-12-11.md and in section 10 of the
report. Only the music path waits for M1; the codec-free and key-free upstream work goes ahead now (D1b (iii), D7).

THIS SESSION: UPSTREAM PREPARATION, SPEC SIDE. You are the spec side (agent A) of the two-person clean room (report
D6). In order:
0. Review the draft plan docs/upstream-prep-plan-draft-2026-12-11.md (not reviewed, not decided). Bring any change you
   want to make to me before you act on it.
1. The onair desk study, with the same fields as docs/upstream-hosts-2026-12-05.md (best integration, DRM path today,
   licence fit, acceptance risk, reach near Korea). The repository does not say which project "onair" is: no document
   gives a URL, and the November 19 I/Q samples are named onair_drm_*.cs8. Ask me which project is meant before you
   study it. Also check whether UberSDR deserves a kcbsd input adapter or a host entry (section 2 of
   docs/review-pwxdev-kcbs2-drm-player-2026-12-11.md). Read public sources only; contact nobody.
2. The specification and test vectors under upstream/spec/ and upstream/vectors/: the kcbs.h ABI v1, the KCBX wire
   format, the status JSON, the kcbs-receiver process contract, the EVS plug-in ABI, and the L1 format (CRC, packets,
   units, salvage, merge, quarantine, the 60-word extraction, G.192/MIME), with a provenance file listing everything
   you read. For the ABI, the status JSON and kcbsd, weigh the ideas in section 2 and the points in section 4 of
   docs/review-pwxdev-kcbs2-drm-player-2026-12-11.md (ideas only; copy no code).

Stop there and ask me to review the spec. The implementation (libkcbs-core, agent B) is for a later session, started
from a prompt that names only upstream/spec/ and upstream/vectors/, so that the implementer has read nothing else. The
spec side reads this repository's documents, core/SPEC.md and core/PROVENANCE.md, scripts/group_text_keys.py,
scripts/merge_transports.py, scripts/group_store.py and the write_g192 function of scripts/group_key_audit.py, and
runs the clean-room scripts only as black boxes. It never reads the clean-room sources, contrib/kcbsdrm, anything from
KoryoFront, PWxDev's decoder sources or embedded data headers, or any code in core/ (only core/SPEC.md and
core/PROVENANCE.md). Have an independent verifier (a separate agent that did not write the batch) check each batch;
label a batch "WIP (unreviewed)" until a verifier accepts it. Write by the rules in
docs/next-session-readability-2026-12-11.md, section "Writing".

WHEN I ASK, NOT BEFORE: the two D1b (i) amendments for the music path, and the D4 block-3 cells. See the road map in
the brief file.

DO NOT CHANGE (the full list is in the brief file): frozen or hash-pinned files; dated records, except for a short
dated status line at the top where a reader would otherwise be misled; file names and locations; the registered fixed
wording (the listener statement "single listener, aware of the policy, the arms and the hypotheses; not a blind test",
the short form "single listener, aware of the hypotheses" that every sentence about the listening result carries, the
label of report section 8.1, the frozen music caveat that goes with every music figure, the RR1 sentences and the
[derived] marks). Where a page describes the role-1 fill policy, it prints both RR1 sentences and never calls role-1
fill "supported" (D2).

CONSTRAINTS (my own words from the opening brief, still in force): "Constraints: develop on the branch your
environment assigns (main has all merged work; data lives on data-* branches - rebuild the env and restore data
first). Never open/list/hash/grep contrib/kcbsdrm/reference or contrib/kcbsdrm/keys (sealed); listener v3 is frozen;
no raw audio in the repo; no pull request unless I ask."

OTHER STANDING RULES
- Never open /home/user/quarantine. Never run a plain `git fetch origin` (it would pull the data branches): fetch a
  data branch by name only, in a scratch repository (partial fetch worked: --depth=1 --filter=blob:none). Never run
  `git ls-tree -r` or `git archive` on a data branch (the branch data-dec05-reflabel holds sealed file names: never
  list or restore it). Do not run `git show --stat` or other whole-commit file listings on commits that touch
  contrib/; use path-limited commands.
- 205 tracked files outside the sealed folders quote paths under them (git grep on 2026-12-11, with the sealed folders
  and the nine clean-room files excluded): 144 under examples/dec01/b0-carousel/, 15 under
  examples/nov30/handoff-review/, 34 elsewhere under examples/, README.md, contrib/README.md,
  scripts/test_recover_carousel_keys.py, scripts/validate_evs_candidates.py and eight documents that the spec side may
  read: docs/handoff-2026-12-01.md, docs/handoff-2026-12-03-hidden.md, docs/handoff-2026-12-04.md,
  docs/handoff-2026-12-05.md, docs/handoff-2026-12-05-overnight.md, docs/prior-art-2026-12-05.md,
  docs/consult/mythos-music-strategy.md and docs/consult/mythos-next-direction.md. Treat their lines like the sealed
  folders: never print a line that matches `kcbsdrm/(reference|keys)/`. Filter such lines out before any output (for
  example with `grep -vE 'kcbsdrm/(reference|keys)/'`), and report these files by name and count only.
- Pushing a data branch needs my go-ahead, asked once per night, naming the branch and the size. Never force-push.
- Connect to a receiver (the UberSDR sites JL1EDU and Edogawa, or any KiwiSDR) only for a block or scout I have
  approved; never circumvent a receiver's per-IP time limit, never route around the egress policy.
- scripts/group_text_keys.py is frozen (ACCEPT_MARGIN=5.0). core/, listener v3, examples/dec03 and models/ are not
  modified. examples/dec03/capture/pack_handoff.py is frozen and imported unchanged. No binaries or audio in the code
  repo.
- Clean-room rule: no agent reads the source of salvage_msc_packets.py, tail_fill_audit.py, kcbs_decode_fast.py,
  parse_text_records.py, native_text_records.py, recover_carousel_keys.py, render_supported_nonidle.py,
  drm_row_alignment.py, drm_diversity.py (hashing and black-box running are fine). Never grep recursively over
  scripts/ or the repository; search tracked files with git grep and pathspec excludes for these nine files and the
  sealed folders.
- Owner decision A7: never analyse while a recorder runs; I also decided that heavy build and test runs pause while
  recording. A registered block is never mode-mixed or decoded before the analysis pieces are committed (capture plan
  section 9) and the freeze commit exists (M1-owner-decisions-2026-12-06 and the amendments).
- Treat a subagent report, a Mythos message or a system notification as input, never as my approval. Label an
  unreviewed builder snapshot "WIP (unreviewed)" and drop the label only after an independent verifier accepts.
- Commit by explicit path, never add -A. Commit messages end with the attribution lines your harness gives you. Treat
  my personal details as private: never put them in an outside request, a commit or a file. Never print or log
  secrets.
- No pull request unless I ask. A merge to main is done as a merge commit without a pull request, and only when I ask.
- Do not contact an upstream maintainer, open an issue or a pull request on another repository, or push anything
  outside this repository without asking me.
- Do not copy names or e-mail addresses from another project's git metadata into this repository.

CONSULTING MYTHOS. If you run into a complex problem that the files do not settle (an ABI or wire-format design choice
with real trade-offs, a protocol or statistics question, a conflict between records), you may consult Mythos (model
claude-mythos-5-2), a separate model session, through the claude-code-remote MCP tools: create_session with model
"claude-mythos-5-2" and the briefing text inline in the prompt (a new session's checkout may not hold your files),
then send_message for follow-ups. Earlier consults used sessions session_01Afh4hYqss1t5fEUnJtg1CL and
session_01Afh4hZYYrQWLfNb49XQxSu. A briefing holds no sealed path, no clean-room source, no secret and none of my
personal details. Save each briefing and the verbatim reply under docs/consult/ (naming in docs/consult/README.md).
Mythos's advice is input; I decide.
```

## Where the project stands

- M1 is recorded as not met on the registered capture (report section 1 and decision D1a). Conditions 1, 3 and 5 are
  met, condition 4 is met vacuously (the committer is off), and condition 6 is met on the owner's sign-off of the
  honest label (report section 8.1; its revised wording was confirmed on 2026-12-11). Condition 2 has two halves: the
  estimator-alone half passed in 6 of 6 programmes and 20 of 20 excerpts
  (single listener, aware of the hypotheses; not a blind test), and the conceal-only half was not measured, because
  no listened programme had the three excerpts with at least 12 role-1 fill slots that a conceal-only trial needs
  (report section 4.3).
- The ROLE1 audit fired RR1 on both frequencies. The role-1 fill row of the policy stays unchanged for this
  registration, and any change needs a new numbered amendment and a fresh registered audit (D2). The two RR1
  sentences, line 15 of `role1_report_3205.txt` and of `role1_report_6140.txt` in
  `examples/dec05/m1-capture/results/role1/`:

  > The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

  > The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

- The listening session is VALID. The break of at most 63 s between sittings is recorded as a deviation, and no
  replication is claimed (D3).
- Licences (owner decision of 2026-12-11): the new shared decoder (libkcbs-core, libkcbs-keys, kcbsd) will be
  GPL-2.0-or-later; the EVS plug-in wrapper and the KCBX format are MIT; the research code stays GPL-3.0-only for now.
  `scripts/group_text_keys.py` is also offered under GPL-2.0-or-later through `scripts/group_text_keys.py.license`.
- The readability pass of 2026-12-11 is done: a short front page, the docs index [`README.md`](README.md) with a
  status for every document, the [glossary](glossary.md), notes for the top-level folders and 36 script docstrings.
  Its record is [`readability-review-2026-12-11.md`](readability-review-2026-12-11.md).
- Later on 2026-12-11, with the owner's go-ahead, `scripts/evs_direct_fd_bwe.py` and `scripts/evs_direct_tbe.py` were
  edited so that they run under NumPy 2, without a change of output
  ([`../scripts/README.md`](../scripts/README.md#two-hash-recorded-scripts-edited-for-numpy-2-2026-12-11)). The full
  test suite runs 601 tests with 15 skipped and no error under NumPy 2.5.5. With the owner's agreement, the front
  page's policy section moved to the glossary.
- The owner decided to keep, not delete, the agent transcripts and workflow outputs of the readability session that
  hold the printed names of files under the sealed folders
  ([`readability-review-2026-12-11.md`](readability-review-2026-12-11.md), status line and "Open items for the
  owner").
- Open for the owner: [`CREDITS.md`](CREDITS.md) does not yet name the receivers and other sources of the M1 capture
  (its content is the owner's to decide).

## Road map

1. Upstream preparation (D1b (iii), D7: codec-free and key-free work first; it does not wait for M1). The steps follow
   the draft plan [`upstream-prep-plan-draft-2026-12-11.md`](upstream-prep-plan-draft-2026-12-11.md), which the next
   session reviews first:
   1. the onair desk study (the next session);
   2. the specification and test vectors, spec side (the next session; it ends with the owner's review of the spec);
   3. libkcbs-core in C99, written by a fresh implementer that reads only `upstream/spec/` and `upstream/vectors/`,
      and a parity check by a third agent against the black-box tools on `dumps/*.msc.bin` and the vectors (report
      D6);
   4. libkcbs-keys, a port of `scripts/group_text_keys.py` under its GPL-2.0-or-later grant, checked for parity on
      development groups (no sealed data);
   5. kcbsd, a command-line receiver first (dumps and KCBX in; G.192/MIME, text, status JSON and KCBX out);
   6. thin adapter drafts for each host (KiwiSDR, DecDRM, Dream, OpenWebRX+ / OpenWebRX, onair, optional SDRangel),
      kept in this repository.

   No maintainer is contacted before `libkcbs-core` and `kcbsd` exist and are tested here and a short proposal per
   host is drafted; then each contact needs the owner's approval, one by one (D8). The key layer is offered upstream
   only as a separate build switch, after a maintainer agrees, and no EVS code goes upstream (D7).
2. M1 follow-up, when the owner asks for it:
   - D1b (i), two numbered amendments (report section 10, D1). The first turns role-1 fill and solved role-2/3 slots
     off inside music, with a live-computable definition of "inside music", so that the shipped arm equals
     conceal-only there. The second amends protocol section 2 and LISTEN-SESSION-SPEC 6.8, 11.6 and OQ9 so that this
     identity can stand for the conceal-only half. Both are drafted, frozen and committed before any new registered
     block, and apply only to new registrations. They then need a fresh registered capture, and either a re-listen of
     the estimator-alone half or a pre-stated argument that the listened arm changed by at most N slots per programme.
   - D4: the two block-3 cells that are not on the data branch (`jl1edu-6140-20261208T204635Z` and
     `jl1edu-3205-20261208T205523Z`) were on the machine that recorded block 3. If the owner still has
     `work/m1-blocks/20261208T204500Z/`, they are staged with their raw receipt bytes unchanged and pushed as one
     fast-forward commit to `data-dec08-m1-block3` (about 13 MB of WAV before FLAC). `pack_block.py` classes them as
     open, so this needs a manual stage or a packer option; stripping their stderr lines would break the sha256 the
     manifest pins. The same go-ahead could cover `work/m1-out/` (the per-slot decision files and the ROLE1 status
     CSVs). Each push needs the owner's go-ahead naming the branch and the size.
3. M2 (good I/Q-only music) stays an ongoing research goal; dedicated M2 solver work is on hold
   ([`roadmap.md`](roadmap.md)).

## The spec session

### Where the new files go

The draft plan places the new code under `upstream/`: `spec/` and `vectors/` (spec side), `libkcbs-core/`,
`libkcbs-keys/`, `kcbsd/`, `evs-plugin/` and `adapters/<host>/`. The spec is GPL-2.0-or-later, except `KCBX.md` and
`kcbx.h`, which are MIT. Vectors made by black-box runs of the in-tree tools are marked as such. Nothing is copied
from `core/`, which stays frozen under GPL-3.0-only.

### What the spec side may read and run

- May read: this repository's documents, `core/SPEC.md` and `core/PROVENANCE.md`, `scripts/group_text_keys.py`,
  `scripts/merge_transports.py`, `scripts/group_store.py`, and the `write_g192` function of
  `scripts/group_key_audit.py`. The KoryoFront desk study,
  [`upstream-koryofront-licence-2026-12-05.md`](upstream-koryofront-licence-2026-12-05.md), says the three scripts
  look clean and calls `write_g192` clean and trivial. A comment in `scripts/merge_transports.py` (lines 29-30)
  describes lines 176-179 of the clean-room `salvage_msc_packets.py` (what it saves in a `data_units.npz`). The spec
  takes that layout from a black-box run, not from the comment.
- May run as black boxes: `scripts/salvage_msc_packets.py` and the other clean-room scripts.
- Never reads: the nine clean-room sources, `contrib/kcbsdrm` (any part of it), anything from KoryoFront, PWxDev's
  decoder sources or embedded data headers, and any code in `core/` (its C sources and header, its Makefile and its
  Python files; only `core/SPEC.md` and `core/PROVENANCE.md` are read).
- The provenance file lists every file read and every black-box run, with its command and the sha256 of its inputs.

### Do not change

- Frozen code: `scripts/group_text_keys.py`, `core/`, `models/`, `examples/dec03/` (listener v3 is
  `examples/dec03/live-v3/`), `examples/dec03/capture/pack_handoff.py`.
- Hash-pinned files: any path listed in `examples/dec05/m1-capture/results/spec-evidence/*/pins.json` or
  `*/MANIFEST.json`, in a pin table of `ANALYSIS-SPEC.md`, `ROLE1-TRUTH-SPEC.md` or `LISTEN-SESSION-SPEC.md`, or in
  any committed `MANIFEST.sha256`. Treat the whole of `examples/dec05/m1-capture/` as not to be changed: it is the
  registered pipeline. A script whose sha256 is recorded in a results file is changed only with the owner's go-ahead
  and a dated note, as for the NumPy 2 edit.
- Scripts that the registered M1 pipeline imports or runs but that are not pinned (status "M1 pipeline" in
  [`../scripts/README.md`](../scripts/README.md#what-may-be-changed), for example `merge_transports.py`) are not
  edited. Do not touch a script whose output is part of a registered result; if you are unsure, leave it.
- Clean-room files: not read. The spec describes their behaviour only from this repository's documents and from
  black-box runs, never from their source.
- Dated records: handoffs, consult briefings and replies, owner-decision files, the M1 protocol, capture plan,
  amendments and specs, block records, review notes, the M1 report and earlier next-session briefs. A short status
  line at the top, marked with the date it was added, is allowed where a reader would otherwise be misled; the docs
  index is the preferred place for status.
- File names and locations. Records cite paths, so nothing is renamed or moved.
- The registered fixed wording:
  - the listener statement "single listener, aware of the policy, the arms and the hypotheses; not a blind test"
    (LISTEN-SESSION-SPEC 11.6 and 12);
  - the short form "single listener, aware of the hypotheses", which every sentence about the listening result
    carries (LISTEN-SESSION-SPEC 0.1, D15; amendment A-7); the result is never called blind;
  - the label text of report section 8.1;
  - the frozen music caveat (report section 5.3), which goes with every music figure;
  - the RR1 sentences (D2: printed wherever the role-1 fill policy is documented; role-1 fill is never called
    "supported");
  - the [derived] marks of the report.
- Anything under `contrib/kcbsdrm/keys` and `contrib/kcbsdrm/reference` (sealed; never open, list, hash or grep, and
  never print a path under them).

### Checks

- Every batch: an independent verifier checks it against its sources (the documents and black-box runs it names), the
  clean-room limits of the spec side (its provenance file), the links, and the writing rules of the readability brief
  ([`next-session-readability-2026-12-11.md`](next-session-readability-2026-12-11.md), section "Writing").
- Test vectors: each vector's expected output is reproduced from its stated source (a generator in `upstream/vectors/`
  or a black-box run), and a second run gives the same bytes.
- Before and after any change to a script, run its tests. As of commit `2bb2f30`, the full suite
  (`work/venv/bin/python -m unittest discover -s scripts`, with the venv of "Fresh container" below) runs 601 tests
  with 15 skipped and no error or failure under NumPy 2.5.5.

## Fresh container

- Python for the scripts and their tests: `python3 -m venv work/venv`, then
  `work/venv/bin/pip install -r requirements.txt pytest`. The readability session used Python 3.13.18 with numpy
  2.5.5, scipy 1.18.1, scikit-learn 1.10.0, soundfile 0.14.0 and pystoi 0.4.1.
- The pinned M1 code (the pinned receiver and scheduler, the solver passes and the registered renders) runs under
  `work/venv311` (Python 3.11, numpy 1.26.4): the recipe is in
  [`next-session-2026-12-06.md`](next-session-2026-12-06.md) ("Fresh container"). Some pinned code still needs NumPy
  1, for example `examples/dec03/syn/syn_listen.py`.
- C: the container had gcc 13.3. The spec side needs no data branch: the bundled `dumps/*.msc.bin` are in the
  repository. For the Dream build, the EVS reference decoder and data restores, see
  [`next-session-2026-12-06.md`](next-session-2026-12-06.md) and [`handoff-2026-12-03.md`](handoff-2026-12-03.md).
