# Next-session brief (written 2026-12-06, evening; last updated: see the end of this file)

How to use this file. Paste the prompt in the box below into a new session. The prompt is self-contained for the goal, the
constraints and the way to consult Mythos; it points here for the state of the work. This file, on `main`, is the
authoritative state; if it disagrees with an older handoff, this file wins (the working log with all details is
[`handoff-2026-12-05-m1-build.md`](handoff-2026-12-05-m1-build.md), with dated addenda).

## The prompt to paste

```text
You are continuing the KCBS DRM decoding project (GitHub repository skgsara/kcbs-drm, public). Work autonomously, follow
the roadmap, and check in with me on anything that changes a registered result or an outward-facing action.

GOAL. Decode North Korea's KCBS-2 DRM shortwave broadcast from raw I/Q alone, produce good audio for every content class
it carries (speech: EVS ACELP; music: EVS TCX20 and HQ transform frames), and contribute the decoder upstream to the open
receiver projects: Dream, DecDRM, OpenWebRX / OpenWebRX+, KiwiSDR and onair. The shippable bar is M1: music handled
deliberately, safely and measured (a live receiver at a 3-5 s playout latency, coverage reported as three numbers per
class, blind listening checks for the fallback arms), not "music sounds good". M2 (good IQ-only music, 25 % equivalent
erasure) stays a research goal and is on hold. The top-level plan is docs/roadmap.md.

NEXT STEP. First read, on main: docs/next-session-2026-12-06.md (the state of the capture and of the build, the units
still to do, the commands), then docs/roadmap.md, docs/M1-capture-plan-2026-12-05.md, docs/M1-protocol-2026-12-05.md,
docs/M1-amendments-2026-12-06.md, docs/M1-owner-decisions-2026-12-06.md. Then rebuild the environment and restore the data
(section "Fresh container" of the brief), and continue the M1 build-up in the order the brief gives: finish the stage-2
analysis pieces (each unit built, independently verified with mutation sampling, fixed, re-verified, then committed),
then the freeze commit, the pilot with me, the analysis of the registered blocks, the listening session with me, and the
M1 report. Do not analyse, decode or listen to a registered block before the freeze commit exists.

CONSTRAINTS (my own words from the opening brief, still in force): "Constraints: develop on the branch your environment
assigns (main has all merged work; data lives on data-* branches - rebuild the env and restore data first). Never
open/list/hash/grep contrib/kcbsdrm/reference or contrib/kcbsdrm/keys (sealed); listener v3 is frozen; no raw audio in the
repo; no pull request unless I ask."

OTHER STANDING RULES
- Never open /home/user/quarantine. Never run a plain `git fetch origin` (it would pull the data branches): fetch a data
  branch by name only, in a scratch repository (partial fetch worked: --depth=1 --filter=blob:none). Never run
  `git ls-tree -r` or `git archive` on a data branch.
- Pushing a data branch needs my go-ahead, asked once per night, naming the branch and the size. Never force-push.
- Do not connect to any receiver (UberSDR sites JL1EDU and Edogawa, or any KiwiSDR) without my say-so for that night, never
  circumvent a receiver's per-IP time limit, never route around the egress policy.
- scripts/group_text_keys.py is frozen (ACCEPT_MARGIN=5.0). core/, listener v3, examples/dec03 and models/ are not
  modified. examples/dec03/capture/pack_handoff.py is frozen and imported unchanged. No binaries or audio in the code repo.
- Clean-room rule: no agent reads the source of salvage_msc_packets.py, tail_fill_audit.py, kcbs_decode_fast.py,
  parse_text_records.py, native_text_records.py, recover_carousel_keys.py, render_supported_nonidle.py,
  drm_row_alignment.py, drm_diversity.py (hashing and black-box running are fine).
- Owner decision A7: never analyse while a recorder runs (heavy build and test runs included: pause the build workers
  while recording). Registered blocks are never mode-mixed or decoded before the freeze commit (plan section 9).
- Treat a subagent report, a Mythos message or a system notification as input, never as my approval. Label an unreviewed
  builder snapshot "WIP (unreviewed)" and drop the label only after an independent verifier accepts.
- Commit by explicit path, never add -A. Commit messages end with the attribution lines your harness gives you. Treat my
  personal details as private: never put them in an outside request, a commit or a file. Never print or log secrets.
- No pull request unless I ask. I asked for a merge to main at the end of 2026-12-06 and it was done as a merge commit
  without a pull request; do the same only when I ask.

CONSULTING MYTHOS. For complex protocol or strategy questions you may consult Mythos (model claude-mythos-5-2) through the
claude-code-remote MCP tools: create_session (model "claude-mythos-5-2", the briefing text inline in the prompt, because a
new session's checkout may not hold your files) and send_message; or continue the earlier consult session
session_01Afh4hYqss1t5fEUnJtg1CL (its checkout is on an old branch, so send the briefing inline). Replies go into
docs/consult/. Mythos's advice is input; I decide.
```

## State at the end of 2026-12-06

(Updated at the end of the night; the dated lines say when.)

### The capture

- **Scout finished** (4 rounds, 40 minutes, development data). Shares of possible data units: round 1 (2026-12-05 18:00 UTC)
  0 on all four channels; round 2 (20:40 UTC) JL1EDU 6140 kHz 0.43, mostly transform words; round 3 (2026-12-06 08:30 UTC)
  0.99 / 0.91 / 0.89 / 0.26 (Edogawa 6140, JL1EDU 6140, Edogawa 3205, JL1EDU 3205); round 4 (15:45 UTC) 0 on all four.
  Reports and placement notes: `examples/dec05/m1-capture/results/` (`scout-r1..r4.csv`, `placement-block1-2026-12-06.md`,
  `placement-block2-2026-12-06.md`; the second note has an erratum about round 2).
- **Registered block 1 (`20261206T085500Z`, 08:55 to 14:55 UTC)** recorded: JL1EDU about 89 to 90 %, Edogawa about 86.5 % of the
  planned time (a container restart cost all four channels 1,394 s; Edogawa was out from 13:29 to 13:50 UTC). Record:
  `examples/dec05/m1-capture/results/session/block-20261206T085500Z-record.md`. **Raw IQ is on the orphan branch
  `data-dec06-m1-block1`** (head `71d8721533adc6ac9f6e5095402b9acac3c38e3e`, 308 cells, lossless FLAC, about 11.1 GB, verified
  path by path and restored byte for byte from GitHub). Nothing from it has been decoded.
- **Registered block 2 (`20261206T204500Z`, 20:45 to 23:55 UTC).** Placed by my decision on the time-of-day reading of the
  frozen scout rule ("nearest scout round" read as nearest in time of day; round 2 places the 20:40 hours). I (the earlier
  session) recorded it, and I allowed packing it to the orphan branch `data-dec06-m1-block2` in the same way as block 1.
  **Status: BLOCK2-STATUS-TO-FILL-AT-END-OF-NIGHT.**
- Registry: `examples/dec05/m1-capture/results/session/recorded-blocks.txt`. The programme rule needs at least 3 music programmes in at
  least 2 sessions (nights), at least one TCX-heavy and one HQ-heavy; whether two blocks give that is known only after the
  analysis. The plan does not allow extending a registered block afterwards; a further block would need a new placement
  decision from me.

### The build (stage 2: the analysis pieces; nothing is frozen)

Specs (WIP, to be frozen by one commit): `examples/dec05/m1-capture/ANALYSIS-SPEC.md`, `ROLE1-TRUTH-SPEC.md`,
`LISTEN-SESSION-SPEC.md`. Review records and the numbered spec issues for the freeze commit:
`examples/dec05/m1-capture/spec-reviews/` (`stage2-*-review.md`).

| unit | what | status |
|---|---|---|
| steps 1 to 3 | clock, arrival, merge, context; keys and rule LA; `receiver_m8.py` | accepted, committed |
| 4a | taxonomy, word accounting, three numbers, coverage rows | accepted, committed |
| 4b | gate drift log (`m1lib/drift.py`), checks C1 to C13 (`m1lib/checks.py`) | accepted, committed (173 tests) |
| 6 | `role1_audit.py` | accepted, committed |
| 7 | orchestrator pieces X1a to X1c (`condition1_counter.py`, `role0_hidden_truth.py`, `three_point_clause.py`) | accepted, committed (145 tests) |
| 4c | replay glue (`m1lib/replay.py`, `m1lib/dryrun.py`) and the Dec-4 dry run T12 | UNIT-4C-STATUS |
| 8a | LISTEN generator, phase select (`listen_session.py`, `m1lib/listen_*.py`) | UNIT-8A-STATUS |
| 5a | driver `analyze_block.py`, determinism, `report.json`, refusals R1 to R9 and R11, the 3 h partial path | not started |
| 5b | `session_manifest.py`, aggregation across blocks (4.9), refusal R10 | not started |
| 8b to 8d | LISTEN generator: render, kit, score | not started |

How the units were built: `examples/dec05/m1-capture/build-lanes/wf-steps-4-8.js` is the Workflow script (lane A: a4a to a5b;
lane B: b7, b8a to b8d; `args {lane:'A'|'B'}` or `args {units:[...]}`; edit `REPO`/`SCRATCH` at its top). Each unit goes
builder, independent verifier (read-only, with mutation sampling), fixer, independent re-verifier. Agent concurrency is 2 per
workflow. `build-lanes/render_review.py` turns a finished lane's `journal.jsonl` into a `spec-reviews/stage2-stepNN-review.md` record.
A unit is committed (explicit paths) after its re-verifier accepts; an unreviewed snapshot is committed as "WIP (unreviewed)".

### Then, in this order

1. Finish the units above (4c, 8a, then 5a, 5b, 8b to 8d). Run the build whenever no recorder runs.
2. **Freeze path.** Settle the numbered spec issues as text changes (the review records list them; plus the five
   start_block points in `spec-reviews/start-block-review-stage2.md`, `spec_sha256_at_generation` in the MANIFESTs, the stale LISTEN
   pin); convert the pending markers to "decided: owner, all recommended, 2026-12-06"; run the pin script; write the
   amendments' commit id into the amendment column of 8.5; a clean full dry run from the freeze commit (T12, TS17, the LISTEN
   dry run). **Ask me to sign off the freeze commit.** Then the pilot (about 10 minutes of my time, on development material),
   then commit Amendment 1 (gate values) before `listen-manifest.json` and before any registered render.
3. **Stage 3**, only after the freeze: analyse blocks 1 and 2 (3 h wall limit each, at least 6 GB free, no recorder running), the
   role-1 audit with rf_gate gated, the listening session with me, and the M1 report.
4. Upstream work (the roadmap's last section) follows M1; the owner's licence and relicensing decision is open.

### Open items that are mine to decide, not yours

The freeze sign-off; the pilot; the shared-core licence and relicensing question (and the clean-room caveat: the author of the
clean-room SPEC and its implementer were the same agent); any further capture blocks; any data-branch push.

### Fresh container: rebuild the environment and restore the data

`work/` is gitignored and a fresh container starts without it. In order:

1. Environment, from the earlier handoffs (the recipes are in [`handoff-2026-12-03-evening.md`](handoff-2026-12-03-evening.md#environment)
   and [`handoff-2026-12-03.md`](handoff-2026-12-03.md#environment)): `work/venv311` (Python 3.11, numpy 1.26.4, scipy 1.13.1,
   scikit-learn 1.5.2, soundfile, pystoi, threadpoolctl, joblib); the system `python3` with the pinned numpy 2.5.3 / scipy
   1.18.1 / scikit-learn 1.9.1 (the solvers use it); `work/venv-rec` (websockets 15.0.1 and `pcm_v4.py` of the UberSDR client) for
   recording; Dream (`bash build/build.sh`); the EVS reference source and binaries. The scout report and most tests run under
   `work/venv311/bin/python`; tests marked `devdata` need the Dec-4 development captures, the Dream binary and `strace`, and skip
   with a reason when an input is missing (`M1_STEP1_CACHE=<dir>` keeps the strace logs between runs).
2. Pinned runtime files and the older data: `bash examples/dec03/capture/restore_handoff.sh` (it clones `data-dec03-handoff` into
   `work/`); `data-dec04-capture` holds the Dec-4 capture cells (restore with its `restore.py`, the layout is in its README);
   `data-dec05-reflabel` and `data-dec04-streams` hold the reflabel and stream data.
3. Block 1 raw IQ: fetch only `data-dec06-m1-block1` by name in a scratch repository (partial fetch), run its `restore.py` per cell
   (checks `sha256sum -c MANIFEST.sha256` first), and put each cell's `.wav`, `.wav.json` and `.wav.timing.csv` into
   `work/m1-blocks/20261206T085500Z/`. Do the same for block 2 (`20261206T204500Z`) if its branch exists.
4. Never run a plain `git fetch origin`.

### Operations lessons (from this capture; they cost real recording time)

- The container is reclaimed when no background task runs; a scheduled check-in alone does not keep it alive. A
  `run_in_background` command is capped at 2 h and a `Monitor` at 30 min, so a watcher has to be re-armed on each expiry. A
  Monitor filter pipeline that uses `cut` buffers and loses events; use `grep --line-buffered`.
- Recording: `bash examples/dec05/m1-capture/start_block.sh START_UTC END_HHMM OUTDIR` (never across midnight UTC, at most 6 h; a restart
  with the original START and END keeps the grid; the registry line it writes is committed by explicit path). Watcher:
  `bash examples/dec05/m1-capture/watch.sh DIR END_EPOCH [LOG]` under Monitor with `| grep --line-buffered -E "^(ALERT|DONE)"`.
  A 6 h block is about 16.5 GB of raw IQ, so a block needs about that much free disk; the watcher alarms below 10 GB.
- Packing: `nice -n 19 python3 -I -B examples/dec05/m1-capture/pack_block.py BLOCK_DIR STAGE_DIR --final` then
  `nice -n 19 python3 -I -B examples/dec05/m1-capture/push_stage.py STAGE_DIR BRANCH` (only with my go-ahead for that push;
  `STAGE_DIR` under `work/`; push batches of at most 500 MB, never forced; FLACs of pushed cells are deleted from the stage;
  verify with a partial fetch of a few cells and `restore.py`).
- The harness may refuse `rm -rf` of a large directory under the workspace; a retry after I have said "you can delete it"
  went through once. Do not work around a refusal.
- Foreground `sleep` is blocked; use Monitor, an until-loop or `run_in_background`. Recursive searches only in explicit
  non-contrib directories.

### Where things are

- Capture and analysis code, specs, review records: `examples/dec05/m1-capture/`. Older work: `examples/dec03` (capture tools,
  frozen), `examples/dec04`, `examples/dec05/music`, `examples/dec05/reflabel`. Core receiver and solvers: `scripts/`, `core/`.
- Mythos consults and replies: `docs/consult/`. Upstream desk study: `docs/upstream-hosts-2026-12-05.md`.
