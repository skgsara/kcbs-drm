# Next-session brief (written 2026-12-06 18:15 UTC; last updated: see the stamp at the end of this file)

How to use this file. Paste the prompt in the box below into a new session. The prompt is self-contained for the goal, the
constraints and the way to consult Mythos; it points here for the state of the work. This file, on `main`, is the
authoritative state; where it disagrees with an older handoff, this file wins (the working log with all details is
[`handoff-2026-12-05-m1-build.md`](handoff-2026-12-05-m1-build.md), with dated addenda).

## The prompt to paste

```text
You are continuing the KCBS DRM decoding project (GitHub repository skgsara/kcbs-drm, public). Work autonomously, follow
the roadmap, and check in with me on anything that changes a registered result or an outward-facing action.

GOAL. Decode North Korea's KCBS-2 DRM shortwave broadcast from raw I/Q alone, produce good audio for every content class
it carries (speech: EVS ACELP; music: EVS TCX20 and HQ transform frames), and contribute the decoder upstream to the open
receiver projects: Dream, DecDRM, OpenWebRX / OpenWebRX+, KiwiSDR and onair. The shippable bar is M1: music handled
deliberately, safely and measured (a live receiver at a 3-5 s playout latency, coverage reported as three numbers per
class, listening checks for the fallback arms with one informed listener and never called blind, amendment A-7), not
"music sounds good". M2 (good IQ-only music, 25 % equivalent erasure) stays a research goal and is on hold. The top-level
plan is docs/roadmap.md.

NEXT STEP. Read, on main: docs/next-session-2026-12-06.md (the state of the capture and the build, the units still to do,
the commands, how to rebuild a fresh container). The first time-critical item is a registered capture block on 2026-12-07
08:55-14:55 UTC (docs/next-session-2026-12-06.md, "Block 3"): decide from the clock whether you can be ready in time, and
if so rebuild only the recording environment first. Then read docs/roadmap.md, docs/M1-capture-plan-2026-12-05.md,
docs/M1-protocol-2026-12-05.md, docs/M1-amendments-2026-12-06.md, docs/M1-owner-decisions-2026-12-06.md,
examples/dec05/m1-capture/{ANALYSIS,ROLE1-TRUTH,LISTEN-SESSION}-SPEC.md (headers, and the sections of the unit you build),
examples/dec05/m1-capture/spec-reviews/README.md and the stage2-*-review.md records. Then continue the M1 build-up in the
order the brief gives: finish the stage-2 analysis pieces (each unit built, independently verified with mutation
sampling, fixed, re-verified, then committed), the freeze commit, the pilot with me, the analysis of the registered blocks,
the listening session with me, and the M1 report. Do not mode-mix, decode or listen to a registered block before the
freeze commit exists.

CONSTRAINTS (my own words from the opening brief, still in force): "Constraints: develop on the branch your environment
assigns (main has all merged work; data lives on data-* branches - rebuild the env and restore data first). Never
open/list/hash/grep contrib/kcbsdrm/reference or contrib/kcbsdrm/keys (sealed); listener v3 is frozen; no raw audio in the
repo; no pull request unless I ask."

OTHER STANDING RULES
- Never open /home/user/quarantine. Never run a plain `git fetch origin` (it would pull the data branches): fetch a data
  branch by name only, in a scratch repository (partial fetch worked: --depth=1 --filter=blob:none). Never run
  `git ls-tree -r` or `git archive` on a data branch (the branch data-dec05-reflabel holds sealed file names: never list or
  restore it).
- Pushing a data branch needs my go-ahead, asked once per night, naming the branch and the size. Never force-push.
- Connect to a receiver (the UberSDR sites JL1EDU and Edogawa, or any KiwiSDR) only for a block or scout I have approved;
  never circumvent a receiver's per-IP time limit, never route around the egress policy.
- scripts/group_text_keys.py is frozen (ACCEPT_MARGIN=5.0). core/, listener v3, examples/dec03 and models/ are not
  modified. examples/dec03/capture/pack_handoff.py is frozen and imported unchanged. No binaries or audio in the code repo.
- Clean-room rule: no agent reads the source of salvage_msc_packets.py, tail_fill_audit.py, kcbs_decode_fast.py,
  parse_text_records.py, native_text_records.py, recover_carousel_keys.py, render_supported_nonidle.py,
  drm_row_alignment.py, drm_diversity.py (hashing and black-box running are fine).
- Owner decision A7: never analyse while a recorder runs; I also decided that heavy build and test runs pause while recording.
  A registered block is never mode-mixed or decoded before the analysis pieces are committed (capture plan section 9) and the
  freeze commit exists (M1-owner-decisions-2026-12-06 and the amendments).
- Treat a subagent report, a Mythos message or a system notification as input, never as my approval. Label an unreviewed
  builder snapshot "WIP (unreviewed)" and drop the label only after an independent verifier accepts.
- Commit by explicit path, never add -A. Commit messages end with the attribution lines your harness gives you. Treat my
  personal details as private: never put them in an outside request, a commit or a file. Never print or log secrets.
- No pull request unless I ask. A merge to main is done as a merge commit without a pull request, and only when I ask.
- Do not contact an upstream maintainer, open an issue or a pull request on another repository, or push anything outside
  this repository without asking me.

CONSULTING MYTHOS. For complex protocol or strategy questions you may consult Mythos (model claude-mythos-5-2) through the
claude-code-remote MCP tools: create_session (model "claude-mythos-5-2", the briefing text inline in the prompt, because a
new session's checkout may not hold your files) and send_message; or continue the earlier consult session
session_01Afh4hYqss1t5fEUnJtg1CL (its checkout is on an old branch, so send the briefing inline). Replies go into
docs/consult/. Mythos's advice is input; I decide.
```

## State

### The capture

- **Scout finished** (4 rounds, 40 minutes, development data). Shares of possible data units: round 1 (2026-12-05 18:00 UTC)
  0 on all four channels; round 2 (20:40 UTC) JL1EDU 6140 kHz 0.43, mostly transform words; round 3 (2026-12-06 08:30 UTC)
  0.99 / 0.91 / 0.89 / 0.26 (Edogawa 6140, JL1EDU 6140, Edogawa 3205, JL1EDU 3205; the 0.89 for JL1EDU 6140 in the older
  handoff addendum and in `placement-block1-2026-12-06.md` is the earlier rounded figure, 0.913 recomputed); round 4 (15:45
  UTC) 0 on all four. Reports and placement notes: `examples/dec05/m1-capture/results/` (`scout-r1..r4.csv`,
  `placement-block1-2026-12-06.md`, `placement-block2-2026-12-06.md` with an erratum about round 2, `placement-block3-2026-12-07.md`).
- **Registered block 1 (`20261206T085500Z`, 2026-12-06 08:55 to 14:55 UTC)** recorded: JL1EDU about 89 to 90 %, Edogawa about
  86.5 % of the planned time (a container restart cost all four channels 1,394 s; Edogawa was out from 13:29 to 13:50 UTC).
  Record: `examples/dec05/m1-capture/results/session/block-20261206T085500Z-record.md`. **Raw IQ is on the orphan branch
  `data-dec06-m1-block1`** (head `71d8721533adc6ac9f6e5095402b9acac3c38e3e`, 308 cells, lossless FLAC, about 11.1 GB; the
  GitHub tree equals the stage manifests path by path and size by size, and three cells were fetched back and restored
  byte for byte). Nothing from it has been decoded.
- **Registered block 2 (`20261206T204500Z`, 2026-12-06 20:45 to 23:55 UTC)** recorded and pushed. Placed by the owner on the
  time-of-day reading of the frozen scout rule (`placement-block2-2026-12-06.md`). The four loops started at 20:45:12Z, ran to the
  end without a restart or a relaunch (the watcher was re-armed once, at 22:45Z), and the owner's go-ahead covered the pack:
  JL1EDU 6140 / 3205 kHz recorded 11,268.6 / 11,269.6 s (98.8 / 98.9 %) and Edogawa 6140 / 3205 kHz 11,147.8 / 11,156.5 s
  (97.8 / 97.9 %) of the 11,400 s planned; both Edogawa channels were out 21:03:07Z to about 21:05:23Z, and every channel has a
  hole of about 10 s at each 20-minute boundary. Record: `examples/dec05/m1-capture/results/session/block-20261206T204500Z-record.md`.
  **Raw IQ is on the orphan branch `data-dec06-m1-block2`** (head `6363d19dd634eb599b69d212f5559d9aa443a1de`, 56 cells, 167 FLAC
  parts, 6,502,765,691 bytes; two independent verifiers checked the whole tree against the manifests and restored four cells byte
  for byte; the other cells' FLAC hashes were not re-checked). Nothing from it has been decoded or listened to. Under owner
  decision A2 blocks 1 and 2 are **one session** (same UTC date). Disk for the analysis: about 6.5 GB of FLAC plus about 8.6 GB of WAV.
- **Block 3 (`20261207T085500Z`, 2026-12-07 08:55 to 14:55 UTC), decided by the owner ("Both")**, because under owner decision
  A2 (ANALYSIS-SPEC 4.9 items 0 and 2: session = UTC date of block start, night = distinct UTC date) blocks 1 and 2 are **one
  session**. A second night counts for a frequency only if its frequency-block is analysed valid and not partial; the programme
  counts (at least 3, at least one TCX-heavy and one HQ-heavy) are summed per frequency over the measured blocks and need not
  occur in both sessions. Note: `results/placement-block3-2026-12-07.md`. **Exactly one session arms block 3: the session
  that reads this brief. The session that wrote this brief recorded block 2 and has stopped; it will not arm block 3.** If you cannot tell whether another
  session is also arming it, ask me first (two containers would double-connect to the same receivers).
  - Approval: the owner's "Both" decision covers block 3 and its connections to the two sites. The first connection to a receiver
    is the block's own, at START; make no earlier probe.
  - Before arming (no connection needed): `cat examples/dec05/m1-capture/results/session/recorded-blocks.txt` shows the block 1
    line and block 2's line (two lines in all, both committed); `work/venv-rec/bin/python -I -c "import websockets.sync.client"` runs clean and
    `work/ext/ka9q_ubersdr/clients/python/pcm_v4.py` exists; `sha256sum examples/dec03/capture/amend3/record_loop_grid.sh` equals
    its line in `examples/dec03/capture/amend3/MANIFEST.sha256`; `df -BG --output=avail work | tail -1` shows at least 27 G
    (16.5 GB raw plus the watcher's 10 GB floor); the environment allows `ubersdr.jl1edu.freeddns.org` and
    `7l4iou.tunnel.ubersdr.org` (read it with get_environment, which is read-only).
  - Arm one waiter between about 07:15 and 08:30 UTC as a `run_in_background` Bash command with `timeout` 7200000 (the default is
    30 minutes and would kill it before 08:55; the cap is 2 h): `bash examples/dec05/m1-capture/start_block.sh
    20261207T085500Z 14:55 work/m1-blocks/20261207T085500Z`. When it exits, read its last line: "started ..." means the four
    record loops are running and detached; "refused ..." means nothing is recording, so fix the cause and re-run the same command
    at once (a late start with the original START and END keeps the grid; never change START; report the lost time to me).
  - Then commit the registry line it wrote (`examples/dec05/m1-capture/results/session/recorded-blocks.txt`) by explicit path and
    push the working branch. Keep the container busy with the watcher, `bash examples/dec05/m1-capture/watch.sh
    work/m1-blocks/20261207T085500Z 1796655300` (14:55:00Z) as a `run_in_background` command with `timeout` 7200000, re-armed on
    each expiry (about three times); a `Monitor` on it with `| grep --line-buffered -E "^(ALERT|DONE)"` is an optional extra.
  - Ask me for the pack go-ahead in your first message of that day, naming `data-dec07-m1-block3` and the size (about 11 GB of
    FLAC, about 16.5 GB raw), so the answer exists before 14:55; pack and push only after it. During the block do only light work
    (the packing prerequisites in Part B); do not restore block raw IQ until block 3 is packed or `df` shows room.
  - If you cannot be recording by 08:55 UTC, tell me; the late-start rule above applies.
- Registry: `examples/dec05/m1-capture/results/session/recorded-blocks.txt`. The programme rule (condition 5) needs at least 3 music programmes, at
  least 2 sessions, at least one TCX-heavy and one HQ-heavy, per frequency (6140 and 3205 kHz, sites pooled, never pooled across frequencies). The plan does not allow extending a registered block afterwards;
  any further block is a new placement decision of mine.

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
| 7 | orchestrator pieces X1a to X1c (`m1lib/condition1_counter.py`, `m1lib/role0_hidden_truth.py`, `m1lib/three_point_clause.py`) | accepted, committed (145 tests) |
| 4c | replay glue (`m1lib/replay.py`, `m1lib/dryrun.py`) and the Dec-4 dry run T12 | accepted, committed (273 tests, 1 skip under numpy 2; record `stage2-step4c-review.md`; its minor findings include a Step 5 checklist item: there is no labels-only entry point, so the driver must write and hash `labels.json` before the forward pass, see the record) |
| 8a | LISTEN generator, phase select (`listen_session.py`, `m1lib/listen_*.py`) | accepted, committed (246 tests after a third, test-only round; record `stage2-step8a-review.md`) |
| 5a | driver `analyze_block.py`, determinism, `report.json`, refusals R1 to R9 and R11, the 3 h partial path | not started |
| 5b | `session_manifest.py`, aggregation across blocks (4.9), refusal R10 | not started |
| 8b to 8d | LISTEN generator: render, kit, score | not started |

How the units were built: `examples/dec05/m1-capture/build-lanes/wf-steps-4-8.js` is the Workflow script (lane A: a4a to a5b;
lane B: b7, b8a to b8d). **Never run a whole lane: it would rebuild accepted units over their committed code.** Run
`args {units:['a5a','a5b']}` and `args {units:['b8b','b8c','b8d']}` (4a, 4b, 4c, 6, 7 and 8a are accepted and must not be re-run). Edit `REPO`,
`SCRATCH` and the branch name in the `RULES` string at its top for the new container. Each unit goes builder, independent
verifier (read-only, with mutation sampling), fixer, independent re-verifier; agent concurrency is 2 per workflow.
`build-lanes/render_review.py` turns a finished lane's `journal.jsonl` into a `spec-reviews/stage2-stepNN-review.md` record
(set `M1_WF_DIR`, edit its `render()` calls; the journals of the earlier container will not exist). The fixer and re-verifier run only if the verifier
found a blocker or major issue or a missed mutant, and `render_review.py` needs all four results: for a clean first accept write the record by
hand. The lane script does exactly one fix round: if the re-verifier answers accept_with_changes, a further tests-only round and a fresh
independent re-verifier were run by hand (8a needed one; the generated script is `build-lanes/wf-finish-unit-example.js`). A unit is committed
(explicit paths) after its re-verifier accepts; an unreviewed snapshot is committed as "WIP (unreviewed)".

Known test state: the full `tests/` run has two known failures, `test_step1_cells` T15 and `test_step1_devdata`, because the
step-1 tests pin nine scout cells while `work/m1-scout/raw` (on no data branch) holds more; they need re-pinning in the freeze
path. Tests that use inputs a fresh container lacks skip with a reason; skipped is not passed.

### Then, in this order

1. Block 3 on 2026-12-07 (above), if it can be started in time.
2. Finish the units above (5a, 5b, 8b to 8d). Run the build whenever no recorder runs.
3. **Freeze path.** Settle the numbered spec issues as text changes (the review records list them; plus the five start_block
   points in `spec-reviews/start-block-review-stage2.md`; steps 0 and 9 of `build_order` in
   `spec-reviews/contract-check-stage1d.json`: re-pin `spec_sha256` in the fixtures and refresh the three `MANIFEST.json`, which
   every spec text change makes necessary; ANALYSIS-SPEC line 1262 names `work/venv311/bin/python -m pytest`, which is wrong, see
   the interpreter note below). Convert the pending markers to "decided: owner, all recommended, 2026-12-06". **The pin script
   does not exist yet: write and test it** (contract C-3; the pin tables are ANALYSIS-SPEC 6.5, ROLE1-TRUTH-SPEC 3.12 and LISTEN-SESSION-SPEC 3.1 and 3.5, plus
   `pins.json`; ANALYSIS-SPEC 3.12 says `receiver_m8.py` joins the table; the interpreter is named in the session manifest; pin tables are
   never typed by hand). Write the amendments' commit id (`b117845b`)
   into the amendment column of 8.5. A clean full dry run from the freeze commit (T12, TS17, the LISTEN dry run). **Ask me to
   sign off the freeze commit.** Then the pilot (about 10 minutes of my time, on development material), then commit Amendment 1
   (gate values) before `listen-manifest.json` and before any registered render.
4. **Stage 3**, only after the freeze: author and commit `examples/dec05/m1-capture/blocks/<block_id>/manifest.json` for each
   recorded block from file names and hashes only (ANALYSIS-SPEC 1.6; hash `start_end.txt` into `start_end_sha256`; the
   directory does not exist yet), then analyse the blocks (3 h wall limit each, at least 6 GB free on the output, no recorder
   running), `session-manifest.json` (5b), the role-1 audit with rf_gate gated, the listening session with me (the generator
   needs at least 15 GB free), and the M1 report.
5. Upstream work (the roadmap's last section) follows M1.

### Open items that are mine to decide, not yours

The freeze sign-off; the pilot; the shared-core licence and relicensing question (and the clean-room caveat: the author of the
clean-room SPEC and its implementer were the same agent); any capture block beyond the three above; every data-branch push; any
contact with an upstream maintainer and the contents of the first upstream change.

### Fresh container: rebuild the environment and restore the data

`work/` is gitignored and a fresh container starts without it. The recipes are in
[`handoff-2026-12-03-evening.md`](handoff-2026-12-03-evening.md#environment) and
[`handoff-2026-12-03.md`](handoff-2026-12-03.md#environment); this summarises them and adds what the M1 work needs.

**Part A, recording only (block 3).** `python3 -m venv work/venv-rec` (Python 3.13.18) with `websockets==15.0.1`; fetch
`pcm_v4.py` from
`raw.githubusercontent.com/madpsy/ka9q_ubersdr/8134b1fa5d989de776999ae80145c9a0b8d46e2e/clients/python/pcm_v4.py` into
`work/ext/ka9q_ubersdr/clients/python/` (the recorders pass `--ubersdr-source work/ext/ka9q_ubersdr`). Then `start_block.sh`.

**Part B, build, test and analysis.**

- Interpreters. First `python3.11 -m venv work/venv311` for the pinned one below. The `m1-capture` tests run under the **system python3** (3.13.18, numpy 2.5.3, scipy 1.18.1, scikit-learn 1.9.1,
  pytest, soundfile 0.14.0, pystoi 0.4.1): `python3 -m pip install scikit-learn==1.9.1 numpy==2.5.3 scipy==1.18.1 soundfile==0.14.0`,
  `python3 -m pip install --no-deps pystoi==0.4.1`, and `nice -n 19 python3 -m pytest examples/dec05/m1-capture/tests`. The pinned
  receiver and scheduler, the solver passes, `scout_report.py` and every registered render run under **`work/venv311/bin/python`**
  (Python 3.11: `numpy==1.26.4 scipy==1.13.1 scikit-learn==1.5.2 soundfile==0.14.0 pystoi==0.4.1 threadpoolctl==3.8.0
  joblib==1.6.0`; there is no pytest in it, and the tests start it as a subprocess). `pack_block.py` needs `soundfile` in the
  python that runs it, and `restore.py` runs under the system `python3`. If `pytest` is missing there, `python3 -m pip install pytest`.
- Dream: `bash build/build.sh` (it applies the signalling observer itself). `strace` must be installed (`apt-get install -y
  strace`): the devdata tests skip without it. EVS reference source and binaries: see the December 3 handoff.
- Pinned runtime files and `work/devsets`: `bash examples/dec03/capture/restore_handoff.sh` (clones `data-dec03-handoff`
  into `work/`). `work/phase1/streams`: after `restore_handoff.sh` (it provides `EVS_cod`), run `python examples/nov30/common/prepare_streams.py
  work/phase1/streams` (`docs/iq-only-handoff-2026-11-30.md`, "The A1/A2 streams"; it downloads public sources) and check the hashes against
  LISTEN-SESSION-SPEC 3.1.
- Dec-4 development cells for the devdata tests and the dry run (T12, unit 4c): they are on `data-dec04-streams`, not on
  `data-dec04-capture`. Fetch that branch by name (partial), run `python restore_probe.py <abs>/work/streams/probe-2000` from the
  branch root (the target must not exist), then `mkdir -p work/dec04-pack/iq-receipts && cp
  work/streams/probe-2000/iq/*.wav.json work/dec04-pack/iq-receipts/`. The keyed transports under `work/reflabel/keyed` are rebuilt
  by the cold pass when absent; **do not restore `data-dec05-reflabel`** (it holds sealed file names).
- `pack_block.py` needs `work/dec04-pack/restore.py` (sha256 `9361b3db55b2e099a3e81db4255fcd752e4534328eb7f8923974364eac71afa5`).
  The same file is the top-level `restore.py` of `data-dec06-m1-block1` and of `data-dec04-capture`: copy one of them there.
- Block raw IQ for the analysis. Fetch only `data-dec06-m1-block1` by name (partial). For each cell directory `<block_id>/<cell>/`
  of its tree (list one level at a time, never recursively, and with plain `git ls-tree`, **not `-l`**: in a `blob:none` clone `-l` downloads every
  blob it lists to learn the sizes, and one verifier pulled 4 GB that way; take sizes from the GitHub trees API if you need them): `sha256sum -c MANIFEST.sha256`, then
  `python restore.py <block_id>/<cell> <cell>.wav`, `gunzip -c <block_id>/<cell>/timing.csv.gz > <cell>.wav.timing.csv` and
  `cp <block_id>/<cell>/receipt.json <cell>.wav.json`, into `work/m1-blocks/<block_id>/`; recreate `start_end.txt` there from `block.json`:
  `printf 'start_utc=%s\nend_utc=%s\nend_hhmm=%s\n'` with the three values of `block.json["start_end"]` (three lines, one trailing newline). The branches
  `data-dec06-m1-block2` (it exists) and `data-dec07-m1-block3` (if block 3 was recorded and I approved the push) follow the same layout (`git ls-remote --heads origin`). Disk: block 1 is about 11.1 GB of FLAC plus about 14.8 GB of WAV (peak about 26 GB); restore cell by cell and
  delete the fetched copy afterwards (a large `rm -rf` under the workspace may need my say-so, see below). The branch README
  has the same three commands.
- Never run a plain `git fetch origin`.

### Operations lessons (from this capture; they cost real recording time)

- The container is reclaimed when no background task runs; a scheduled check-in alone does not keep it alive. A
  `run_in_background` command is capped at 2 h and a `Monitor` at 30 min, so a watcher has to be re-armed on each expiry. A
  Monitor filter pipeline that uses `cut` buffers and loses events; use `grep --line-buffered`.
- Recording: `bash examples/dec05/m1-capture/start_block.sh START_UTC END_HHMM OUTDIR` (never across midnight UTC, at most 6 h; a
  restart with the original START and END keeps the grid; the registry line it writes is committed by explicit path). Watcher:
  `bash examples/dec05/m1-capture/watch.sh DIR END_EPOCH [LOG]` as a `run_in_background` command with `timeout` 7200000 (that keeps the
  container busy; `Monitor` with `| grep --line-buffered -E "^(ALERT|DONE)"` is an optional extra).
  A 6 h block is about 16.5 GB of raw IQ; the watcher alarms below 10 GB free.
- Packing: `nice -n 19 python3 -I -B examples/dec05/m1-capture/pack_block.py BLOCK_DIR STAGE_DIR --final` then
  `nice -n 19 python3 -I -B examples/dec05/m1-capture/push_stage.py STAGE_DIR BRANCH --session-url <your own session URL>` (only with my go-ahead for that push;
  `STAGE_DIR` under `work/`; batches of at most 500 MB, never forced; FLACs of pushed cells are deleted from the stage; verify
  with a partial fetch of a few cells and `restore.py`).
- The harness may refuse `rm -rf` of a large directory under the workspace as "only a person may approve"; after I had said "you
  can delete it", a retry went through. Do not split or script around a refusal.
- Foreground `sleep` is blocked; use Monitor, an until-loop or `run_in_background`. Recursive searches only in explicit
  non-contrib directories.

### Where things are

- Capture and analysis code, specs, review records: `examples/dec05/m1-capture/`. Older work: `examples/dec03` (capture tools,
  frozen), `examples/dec04`, `examples/dec05/music`, `examples/dec05/reflabel`. Core receiver and solvers: `scripts/`, `core/`.
- Mythos consults and replies: `docs/consult/`. Upstream desk study: `docs/upstream-hosts-2026-12-05.md`.

Last updated: 2026-12-07 00:30 UTC (block 2 recorded, packed, pushed and verified; build lanes stopped; nothing frozen; block 3 not yet armed).
