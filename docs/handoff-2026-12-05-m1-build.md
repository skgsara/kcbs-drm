# Handoff: 2026-12-05, M1 build day (merge, soft combining, gap-only listen, clean-room core, scout)

Development session on branch `claude/tender-bell-x2xnof`. **No registered result changed.** Sealed
`contrib/kcbsdrm/reference|keys` data was never opened, hashed or searched (two hygiene disclosures below).
Listener v3 stays frozen. Nothing is recording or armed. No pull request. Start from
[`roadmap.md`](roadmap.md), [`M1-protocol-2026-12-05.md`](M1-protocol-2026-12-05.md) (frozen) and
[`M1-capture-plan-2026-12-05.md`](M1-capture-plan-2026-12-05.md) (revision 2, owner signed off).

This handoff continues [`handoff-2026-12-05-night.md`](handoff-2026-12-05-night.md). Everything below is
development data and descriptive unless it says "owner decision".

## Where M1 stands

| piece | state |
|---|---|
| protocol | frozen. Section 4 amended with the owner's yes: the estimator is **retired as an M1 gap fill** (commit da5538d3) |
| capture plan | revision 2 signed off; **D = 4 s after the group's last (phase-2) data unit arrives at the first-arriving receiver** (owner-confirmed). Arrival = recording clock of the unit's last frame + Dream emission delay 0.4–0.8 s, from the packet timing; **not** measured from T(c) |
| recorder | the registered loop `examples/dec03/capture/amend3/record_loop_grid.sh` (sha256 c0420a43…) is unchanged; `examples/dec05/m1-capture/start_block.sh` starts it with the 6140 + 3205 channel list |
| scout | rounds 1 and 2 done (below). Rounds 3 and 4 are planned for the start of the next night (about 08:30 UTC, December 6) |
| analysis pieces | specified, **not built**: causal replay at D, three-number scorer, gate drift log, role-1 byte 12–15 truth runner, listening-session generator and scorer. The specs (`ANALYSIS-SPEC.md`, `ROLE1-TRUTH-SPEC.md`, `LISTEN-SESSION-SPEC.md`) are committed as **WIP (unreviewed), not frozen**; an independent review workflow was still running when this was written |
| registered block | none started. **Nothing may be analysed with `mode_mix` or decoded from a registered block before the analysis pieces are committed** |

## Results this session

1. **Two receivers lose independently, and the union is the coverage lever.**
   `examples/dec05/live-map/common_loss.py`, `results/common-loss.json` (Dec 4, 6140 kHz, 1,428 both-covered
   counters, 1,714 s). Complete groups: JL1EDU 307, Edogawa 417, union of data units 643 (+54.2 % over the best
   single receiver). Both-incomplete observed 55.1 % against 55.6 % if independent. Longest union outage 47
   groups; 162 union-not-complete bursts. Shared store: `scripts/group_store.py`, `scripts/merge_transports.py`
   (first-wins, conflicts dropped and counted; 0 conflicts on this data), `scripts/keyed_listen.py` (repeatable
   `--transport`), `examples/dec04/scheduler/scheduler.py`; 53 store and merge tests, 17 scheduler tests.
   `examples/dec05/live-map/latency_model.py` is a **desk model, not a measurement**: the inter-receiver lag is
   unmeasured, so whether a union gain arrives inside D is a question for the causal replay on a registered block.

2. **Soft combining: measured, not shipped.** `examples/dec05/soft-combining/` (README, `results/headline.json`).
   Gain in CRC-valid data units over the union (2,356 units): **A0 +229 (+9.7 %, 95 % interval +6.8 to +13.2 %)**;
   A0 + A1 +1,312 (+55.7 %). The pre-fixed kill (below +10 %) is met on the A0 point estimate and not met under
   A0 + A1. A1 is an alignment fill I added; it has no direct hard-packet confirmation, and the evidence for it is
   listed in the README (constant row offsets, phase and counter constants, a negative control that credits 1 to 13
   units, never 0). **Decision: M1 stays on the data-unit union.** Soft combining is a post-M1 offline candidate; a
   causal variant (the form that would run live at D) was not tested.

3. **Gap-only blind listen on real content: the estimator is retired as an M1 gap fill.** Kit and plan under
   `examples/dec05/music/listen/` (`GAPONLY-PLAN.md`, `GAPONLY.md`, `gaponly_listen.py`), results in
   `GAPONLY-RESULTS.md` and `gaponly_results.json` (commit 476c646e). The owner ranked conceal above the estimator
   in **4 of 4** excerpts, with the exact clip and the lightly damaged clip tied at the top and the floor last in
   every excerpt (validity passed). The metrics ranked them the other way (conceal LSD about 45–48, estimator about
   10–12), so for the second time the ear and the metrics disagree. Limits stated in the results file: one listener,
   four excerpts, stress-test densities, the exact decode as context; excerpt 1 is in the estimator's selection set.
   A "retired" result covers these conditions, not the role-0-only deployed context. The kit is on disk only
   (`work/listen-gaponly/`), never committed; clips were sign-inverted to defeat hash matching against git history.

4. **Clean-room salvage/assembly core.** `core/` (C core, CLI `kcbs_salvage`, `SPEC.md`, `PROVENANCE.md`, 55
   Python tests, 5,071 C checks, exhaustive and fuzz generators). Black-box differential-tested against the oracle
   `scripts/salvage_msc_packets.py`. **Process caveat, stated plainly in PROVENANCE:** the SPEC author and the
   implementer were the same agent, so this is not a two-person clean room, and I have not assessed whether it is
   legally sufficient. Licence and any relicensing are the owner's decision.

5. **Scout (development, never pooled with registered blocks).** `scout.sh`, `scout_report.py`, `SCOUT.md`,
   results `examples/dec05/m1-capture/results/scout-r1.csv` and `scout-r2.csv`.
   - Round 1 (about 18:40 UTC): no DRM lock, either band, either site.
   - Round 2 (20:40–20:51 UTC, 05:40 KST): **JL1EDU 6140 locked**: 3 segments, 590.9 s, 633 data units (43 % of
     the possible 150 per minute over the round); its 366 s segment had 168 complete groups and 155 accepted keys,
     with clear mode words HQ 2,666, TCX20 7,744, ACELP 130 (music-heavy). In-band power only about 2–4 dB.
     JL1EDU 3205: 1 segment of 600 s, in-band 22 dB, **7 data units** (essentially closed). Edogawa 3205 and 6140:
     11 short segments each, about 50 s of sample in total each, **0 data units**, ended by `ConnectionClosedError`
     (21 of the 26 segments carry that error, 1 a `TimeoutError`). **The cause of the Edogawa drops is not
     established**, and neither is why 3205 was closed at 05:40 KST.
   - By the frozen placement rule (at least 30 % of possible data units in the nearest round), JL1EDU 6140 qualifies
     on round 2. Where the first registered block starts is decided after rounds 3 and 4.

6. **Kiwi receivers are not usable through this container's egress path** (details in `SITES.md`): the proxy
   tunnels HTTP CONNECT, but plain-text websocket streaming never gets a reply after the handshake. The owner's
   own relay server was tried and withdrawn by the owner (no server details recorded). No further Kiwi connection
   without the owner's say-so.

## Disclosures (read before trusting the clean-room and sealed-data statements)

- **Sealed file names listed once.** In this session I ran `git ls-tree -r --name-only origin/data-dec05-reflabel
  | head -50` while orienting on the data branches. It printed the **names** of files under `contrib/kcbsdrm/keys`
  and `contrib/kcbsdrm/reference`. No sealed file was opened, hashed or searched, and every later agent was told to
  give `git ls-tree` explicit non-contrib paths.
- **A recursive search by a fixer agent was denied** (the clean-room fixer's 12th Bash call; see
  `core/PROVENANCE.md`, "Accidental exposures"). The denial held; nothing was read.
- `core/PROVENANCE.md` lists the other declared exposures of the oracle's source (three physical lines, standard
  library only) and the one undeclared item found by the independent check, which I corrected.

## Rules that still apply

Never open `/home/user/quarantine`. Never run a plain `git fetch origin` (fetch data branches by name only).
A data-branch push needs the owner's go-ahead, asked per night at the start of the night, naming branch and size.
No audio or binaries in the repo. No agent reads the source of the at-risk scripts (`salvage_msc_packets.py`,
`tail_fill_audit.py`, `kcbs_decode_fast.py`, `parse_text_records.py`, `native_text_records.py`,
`recover_carousel_keys.py`, `render_supported_nonidle.py`, `drm_row_alignment.py`, `drm_diversity.py`); the oracle
runs only as a black box. Do not circumvent the egress policy or the receivers' per-IP time limits. Label unreviewed
builder snapshots "WIP (unreviewed)". Commit by explicit path.

## Next steps, in order

1. Collect the analysis-specs review, apply its required changes, **decide what the hidden reference is on a real
   broadcast excerpt** (there is no true audio; the owner or Mythos if it needs escalating), then freeze the three
   specs and commit.
2. Build and independently verify the analysis pieces, committed before any registered block is analysed.
3. Scout rounds 3 and 4 at about 08:30 UTC on December 6 (at most 40 minutes of connection in total across all
   four rounds; run `scout_report.py` after each). Place the first registered block by the frozen rule.
4. At the start of the night: ask the owner for the data-branch pack go-ahead (named branch and size). Start the
   block with `start_block.sh START END OUTDIR` (must not cross midnight UTC), run `watch.sh` in the background with
   a two-hourly fallback check, and do health checks only while recording.
5. Soft combining stays a post-M1 offline candidate. M2 stays on hold.

## Addendum (later on 2026-12-05): spec revisions, Mythos reply, the one wrong reflabel key

Written after the sections above. Nothing here changes a registered result; no sealed path was opened.

- **Analysis specs.** `ANALYSIS-SPEC.md`, `ROLE1-TRUTH-SPEC.md`, `LISTEN-SESSION-SPEC.md` were revised against their
  stage-1 reviews and re-reviewed by fresh agents (all three "freeze with changes", no spec-level blocker), then a
  cross-spec pass found 2 blockers (the `report.json` interface; the protocol-7 role-0 codec-gate audit had no
  owner), 10 majors and a union of 42 pending decisions. All of it is in
  `examples/dec05/m1-capture/spec-reviews/` (commit ae032394). A third revision round (stage 1c) was running when
  this was written. The specs stay **WIP, not frozen**, until that round and a fresh check finish and the owner
  has answered the decisions that are theirs.
- **Mythos reply** on the five spec questions:
  [`consult/mythos-specs-reply-2026-12-05.md`](consult/mythos-specs-reply-2026-12-05.md) (briefing:
  `mythos-briefing-2026-12-05-specs.md`). Advice only. Main points: the 0-in-1,782 bound does not formally
  transfer to the history-free gate (freeze the live rule as top key only, isolated audit, no fallback); the
  role-1 headline is CRC-verified plus failures at group level with the cluster figure as a sensitivity line;
  gating role-1 fill on the eight-column margin is conformance, not a policy change; the development-panel
  reference is a listener check, not a broadcast reference, and the session must be labelled single listener,
  aware of the hypotheses; drop the empty conceal-only half and keep the estimator half at about 8 to 10 trials.
- **Counter 44406886** (the one wrong reflabel key, [`KEY-44406886.md`](../examples/dec05/reflabel/KEY-44406886.md)):
  the batch harness took alternative candidate 1 because decoder state carries across groups in its single
  audit call; in isolation the top candidate (margin 39.4) is audit-clean and its tail looks correct. The wrong-key
  explanation is probable, not CRC-proven; the stored label and gfit could not be rechecked (reference data is not
  in the container). The published "885 of 886" is unchanged until rescored by whoever holds the sealed data.
- **Still pending from the list above:** scout rounds 3 and 4 (about 08:30 UTC on December 6), the owner's decisions
  on the specs, the stage-2 build of the analysis pieces, the M8 gate in the shipped receiver (to be done as a
  wrapper module, no pinned file edited), and the owner's go-ahead for any data-branch pack at the start of the night.

## Addendum (2026-12-06, early): specs at stage 1e, owner decision list

Written after the sections above. Nothing here changes a registered result; no sealed path was opened.

- **Specs.** Stages 1d and 1e are committed (`spec-reviews/README.md`, sections "Stage 1d" and "Stage 1e"). The
  stage-1d contract check found no blocker (two text majors, both closed in stage 1e: key custody after a failed
  listening session, and a Departures row for L10 as request A-8). Verdicts after 1e: ANALYSIS freeze-ready, ROLE1 and
  LISTEN freeze-with-changes on small items, since applied by hand and checked mechanically only. Still WIP, not frozen.
- **Owner decisions.** [`M1-owner-decisions-2026-12-06.md`](M1-owner-decisions-2026-12-06.md): eight amendment requests
  (A-1 to A-8), nine other owner items, the operational go-aheads, and the defaults. The freeze commit, the pilot
  and the first look at a registered block wait for the answers. Stage 2 (the build of the analysis pieces) does not.
- **Still pending:** scout rounds 3 and 4 (about 08:30 UTC), the registered block, the stage-2 build, the data-branch
  pack go-ahead at the start of a night with data.

## Addendum (2026-12-06, 09:00 UTC): decisions answered, stage-2 build under way, registered block 1 recording

- **Owner answer.** "All recommended" (2026-12-06): amendments A-1 to A-8 are in
  [`M1-amendments-2026-12-06.md`](M1-amendments-2026-12-06.md); the plan lists the go-aheads as covered (section 10, item 6).
- **Stage 2 (analysis pieces), accepted by independent re-verification and committed:** steps 1 to 3 (clock, arrival,
  merge, context; keys and rule LA; `receiver_m8.py`), step 4a (taxonomy, word accounting, three numbers, coverage rows),
  step 6 (`role1_audit.py`). Records: `examples/dec05/m1-capture/spec-reviews/stage2-steps1-3-review.md`,
  `stage2-step4a-review.md`, `stage2-step6-review.md`; each lists the spec issues for the freeze commit. **Not yet built or
  not yet verified:** step 4b (drift log and checks C1-C13), 4c (replay glue and the Dec-4 dry run T12), 5a (driver,
  `report.json`), 5b (session manifest, aggregation), step 7 (builder snapshot committed as WIP (unreviewed), verifier did
  not report), step 8 (LISTEN generator: select, render, kit, score). Nothing is frozen.
- **Build lanes are paused while recorders run** (owner decision A7: never analyse while a recorder runs; I extended it
  to heavy test runs). Resume with the scripts in the session scratchpad
  (`/tmp/claude-0/s/620788846405/scratchpad/stage2/wf-steps-4-8.js`, lanes A and B, `resumeFromRunId` wf_cb0ea6bc-6d4 and
  wf_37dc27b2-c3c); if the scratchpad is gone, rebuild the lanes from the unit list in this addendum.
- **Scout round 3** (08:30-08:40 UTC, `results/scout-r3.csv`, development data): DRM locked on all four channels; time-weighted
  data-unit share 0.99 (Edogawa 6140), 0.89 (JL1EDU 6140), 0.89 (Edogawa 3205), 0.26 (JL1EDU 3205); the clear mode-byte
  words are mostly HQ and TCX20 on both bands, that is, a music-heavy programme. Round 4 is not run (see
  `results/placement-block1-2026-12-06.md`); 30 of the 40 scout minutes were used.
- **Registered block 1: `20261206T085500Z`, 08:55:00 to 14:55:00 UTC**, directory `work/m1-blocks/20261206T085500Z`
  (gitignored), started 08:55:16Z by `start_block.sh`, registry line committed (`results/session/recorded-blocks.txt`).
  A background watcher and check-ins at about 11:00, 13:00 and 15:00 UTC are scheduled. **Nothing from block 1 may be
  mode-mixed, decoded or analysed before the analysis pieces are committed and the freeze commit exists** (plan section 9);
  the file sizes and receipts are the only things looked at.
- **Disk:** 45 GB free before block 1 (about 17 GB for six hours); two blocks fit, a second night needs packing or
  removal of block 1 first. A data-branch pack of that size is not possible on GitHub as raw IQ: the pack format is the
  owner's call, asked when a night has data to pack.

## Addendum 2026-12-06, 15:00 UTC: block 1 finished and packed

- **Block 1 (`20261206T085500Z`) ended 14:55:00 UTC; every recorder stopped, no cell open.** Record, with the numbers per channel
  and the causes of the gaps: `examples/dec05/m1-capture/results/session/block-20261206T085500Z-record.md`. In short: a
  container restart cost all four channels 1,394 s (11:24:16Z to 11:47:28Z; my watcher had reached its two-hour cap and had
  not been replaced, and the container is reclaimed when no background task runs); Edogawa dropped every connection
  from 13:29:17Z to 13:50:28Z; JL1EDU lost about two minutes at five of the 20-minute boundaries. Recorded: JL1EDU about
  89 to 90 % of the planned 21,600 s, Edogawa about 86.5 %.
- **Owner decisions today (genuine messages):** "Resume" (restart block 1 with the original START and END); "You can pack and you
  decide for format and branch". Still unanswered: a second block tonight (about 15:10 to 21:10 UTC; default no) and whether the
  build may run at lowest priority while recorders run (moot now: no recorder runs).
- **Data branch `data-dec06-m1-block1`** (orphan), head `71d8721533adc6ac9f6e5095402b9acac3c38e3e`: all 308 cells, lossless FLAC, about
  11.1 GB, layout of `data-dec04-capture`; verified path by path and size by size against the stage manifests, and three cells
  restored from GitHub byte for byte. The repository was about 10.8 GiB before it. Tools: `pack_block.py`, `push_stage.py`
  (two verification rounds; see the record). To restore on a new container: fetch only that branch by name, run
  `restore.py` per cell, put the `.wav`, `.wav.json` and `.wav.timing.csv` into `work/m1-blocks/20261206T085500Z/`.
  `work/data-dec06-m1-block1` still holds the local stage (about 11 GB, `.git` only); delete it when the disk is needed.
- **Watcher lesson:** a `run_in_background` or `Monitor` command is capped (2 h and 30 min); the watcher must be re-armed on each expiry,
  and `watch.sh` now counts the record loops as well as the recorders (a 8 s hole between cells gave a false alarm).
- **Build lanes resumed at 14:56 UTC** (lane A from step 4b, lane B from the step 7 verification); results and commits follow.
  Nothing is frozen; no analysis of block 1 yet.

## Addendum 2026-12-06, 16:05 UTC: scout round 4, block 2 placed

- **Scout round 4 (15:45 to 15:56 UTC): no lock on any channel (share 0.00 at 6140 and 3205 kHz, both sites).** That finished the scout
  (40 of 40 minutes). Numbers for all four rounds, recomputed, in `results/scout-r1.csv` to `scout-r4.csv` and
  `results/placement-block2-2026-12-06.md`. Correction there: an earlier version of that note (commit 3236c787) wrongly said round 2
  gave no decodable data; JL1EDU 6140 kHz gave share 0.43 at 20:40 UTC on Dec 5, mostly transform (music-type) words
  (139 ACELP, 3,350 HQ, 9,171 TCX20 words).
- **Owner decisions (genuine answers, about 16:05 UTC):** "second block, yes" (earlier); "Time of day: start 20:45 UTC tonight": the
  frozen rule's "nearest scout round" is read as nearest in time of day. **Block 2: START 2026-12-06T20:45:00Z, END 23:55 UTC (3 h 10 min,
  about 9 GB), id `20261206T204500Z`, `work/m1-blocks/20261206T204500Z`.** And "Pause during recording": the build workers (lanes A and B) are
  stopped before 20:45 and resumed after the block (`resumeFromRunId`; finished calls replay from the journal).
- **Local stage of block 1 deleted** (the owner had said so; the removal went through at 16:00 UTC): `work/data-dec06-m1-block1` is gone,
  30 GB free. The branch head `71d8721533adc6ac9f6e5095402b9acac3c38e3e` was checked on GitHub just before. The raw IQ of block 1 is
  still in `work/m1-blocks/20261206T085500Z/` for the analysis.
- **Committed:** the step 4b builder snapshot (drift log, checks C1 to C13) as "WIP (unreviewed)", commit 998ff8fe; its independent
  verification has not reported yet.

## Addendum 2026-12-07, 00:30 UTC: block 2 recorded and pushed; wrap-up

- **Block 2 (`20261206T204500Z`, 20:45 to 23:55 UTC) recorded.** The four loops started at 20:45:12Z and ran to the end without a restart
  (watcher re-armed once at 22:45Z, `DONE` at 23:56:45Z). Recorded seconds of 11,400: JL1EDU 6140 / 3205 kHz 11,268.6 / 11,269.6 (98.8 / 98.9 %),
  Edogawa 6140 / 3205 kHz 11,147.8 / 11,156.5 (97.8 / 97.9 %); both Edogawa channels were out 21:03:07Z to about 21:05:23Z. 56 cells, all closed.
  Build workers stayed paused for the whole block (owner decision). Record: `results/session/block-20261206T204500Z-record.md`.
- **Packed and pushed with the owner's go-ahead ("Yes, same as block 1"):** `pack_block.py --final` (2 min), then `push_stage.py` in 16 batches
  to the orphan branch `data-dec06-m1-block2`, head `6363d19dd634eb599b69d212f5559d9aa443a1de`, 396 files, 167 FLAC parts, 6,502,765,691 bytes.
  Two independent read-only verifiers (workflow `wf_6d9feafe-7c3`): the whole tree matches the manifests, `receipt.json` equals the recorder's
  receipt in all 56 cells, four cells restored byte for byte. Not re-checked: the FLAC hashes of the other 52 cells. Lesson: `git ls-tree -l` in a
  `blob:none` clone downloads every blob it lists (a verifier pulled 4 GB by mistake); list with plain `git ls-tree`.
  `work/data-dec06-m1-block2` still holds the local stage (`.git` only, about 6.5 GB); the raw IQ of both blocks is still in `work/m1-blocks/`.
- **Wrap-up (owner request, 2026-12-06 about 17:50 UTC):** README, roadmap and the next-session brief
  (`docs/next-session-2026-12-06.md`, with the paste-able prompt) are updated and merged to `main`. The build lanes were not resumed: units 5a, 5b
  and 8b to 8d are for the next session, as are block 3 (2026-12-07 08:55 to 14:55 UTC, one session arms it), the freeze commit, the pilot and
  stage 3. Blocks 1 and 2 are one session under owner decision A2.

