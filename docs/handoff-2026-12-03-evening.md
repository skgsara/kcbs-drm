# December 3 (evening) handoff · prospective capture: why session 1 and session M gave nothing, and amendment 2

**Status.** Listener v3 passed its held-out synthetic rule on vb05. Its real-broadcast test is the
capture evaluation ([protocol](../examples/dec03/capture/protocol.md), frozen at `b39d8cc`), and it has
not yet scored. The next working session starts with the capture schedule below.

## What happened today

| step | result |
|---|---|
| capture session 1 (12:55–14:03 UTC, JL1EDU and Edogawa) | **no evaluation**: no segment met the passage rule ([addenda](../examples/dec03/capture/addenda.md)) |
| carousel-v1 arm M (registered at `1ed56c8`) | the carousel period changed 897 → 601 between 21:41 and 21:55 UTC; the per-group solver keys 92% of complete groups ([results](../examples/dec03/carousel-v1/results.md)) |
| session M, descriptive v3 run | both segments void at the alignment check ([results](../examples/dec03/sessM-desc/results.md)) |
| diagnosis | the 6100 kHz AM reference at the Japanese receivers usually is not KCBS, and the frozen alignment centre ignores a late first group |
| capture amendment 2 | registered at `f701e2b` (16:37 UTC), before session 2 ([amendment](../examples/dec03/capture/amend2/amendment.md)) |
| data branch `data-dec03-handoff` | session-1 recordings and the pinned `work/` runtime files, pushed (`5ed7084`) |

### The diagnosis in short

- **Three carriers share 6100 kHz in Japan.**
  - **KCBS's own carrier sits about 55 Hz low.** It is the −54 Hz line of November 28, whose programme
    matched the DRM audio. In session 1 it sat at −57 Hz and was received only until about 13:08 UTC.
    In session M it is absent.
  - **The other two carry other programmes.** Stations at 0 Hz and about −88 Hz are often 5–20 dB
    stronger.
  - **The frozen envelope reference follows the strongest carrier.** It therefore usually followed the
    wrong programme.
- **The DRM service is KCBS's second programme** (조선중앙제2라지오방송). So 6100 kHz, the first
  programme, matches it only when they share a feed.
- **The keyed WAV starts at the first received group, not at the IQ start.** In session 1 that start
  was up to 172 s late, far outside the ±30 s alignment search. A fixed group-counter clock, fitted on
  nine recordings from November 28 to December 3, is good to 0.87 s.

### Amendment 2 (sessions 2–4)

- **Reference.** `am_coherent.py`, coherent detection on KCBS's line in [−70, −40] Hz.
- **Screen.** It works on the AM channel alone and runs per 60 s block. KCBS's line must be at least
  20 dB over the median bin and at least 10 dB over any other carrier, in every block of the partner.
  November 28 passes (51 / 35 dB). Every session-1 segment fails.
- **Centre.** It comes from the group-counter clock, with a consistency check against the 6140 kHz
  recording.
- **Reference check, before any listener.** It uses only `keyed.wav` and the AM. The coarse alignment
  peak must reach 0.45 and every primary window must reach 0.5 × the peak. The threshold was calibrated
  on November 28 with noise added to the AM: below a peak of about 0.45, v3's expected margin over base
  nears the rule's 0.05.
- **Sessions and decision.**
  - Sessions 3 (Dec 4, 00:25–04:05 UTC) and 4 (10:25–13:58 UTC) are added.
  - Runs go in order: session 2 JL1EDU, session 2 Edogawa, session 3 JL1EDU, and so on.
  - The first scored run decides. If none scores, the evaluation ends with no evaluation.
- **Operating rules.** Rules for restarts, crashes, reruns and run start times are added, and an
  envelope-reference figure is reported as descriptive only.
- **Review.** Two independent review rounds found the defects that this version fixes. They are listed
  in its Disclosures.

**Expectation.** The protocol may well end with no evaluation.
- **No development minute met the screen.** At JL1EDU or Edogawa, the 0 Hz station was always within a
  few dB of KCBS's carrier.
- **Session 2** has session M's hours, when no KCBS carrier was received.
- **Session 3** covers November 28's hours, when a clean single carrier was received but not at these
  receivers. It is the likeliest to score.
- **If all six runs give no evaluation,** the next step is a new registration with receivers nearer
  Pyongyang, for example in Korea or northeast China, where KCBS's 6100 kHz carrier should dominate.
  Any receiver must be chosen, and its 6100 kHz census taken, before its test data exist.

## Issue #6 (PWxDev): follow-up directions

These claims are external and not reproduced here.
1. **HQ music track.**
   - **Their claims.** Role 1's exact j0..j4 decodes the HQ band envelope on 532 of 532 frames.
     Synthesis shaped by `hq_ecu` and scaled to that envelope (H3) gives 8.50 dB LSD against 10.33 dB
     for PLC. A Stage-1 beam over j0..j3 for roles 2 and 3 reaches 90.3% exact on 186 groups, using a
     gate calibrated against wrong-anchor music.
   - **Assessment.** This is the most promising route to the music target, which no work here has
     touched since December 2 (14.28 dB keyed, against 8.92 dB for the estimator). It needs its own
     registered music protocol: role 1 H3 first, which needs no search, then the role-2/3 beam with
     its gate. The reference is November 27's published programme, which is spent for the keyed music
     numbers, or a new music capture.
   - **Measured since (2026-12-03, development data only):**
     [`examples/dec03/h3/README.md`](../examples/dec03/h3/README.md).
     - Role-1 H3 works on real broadcast words. But its whole-stream effect is −0.02 dB (−0.04 to
       −0.09 dB estimated on broadcast), at most about 2% of the gap. It was closed without
       registration.
     - The role-2/3 beam would close about 3–5% of the gap; 7.6 of the 8.6 dB per frame is fine
       structure.
2. **Role 3 widened to K = 64 (a v4 candidate).**
   - **Their claims.** It raises role-3 acceptance on real IQ, for example from 37/44 to 42/44.
   - **Assessment.** It agrees with the vb05 diagnosis: role 3's truth was in the top 32 for 93% of
     roles. But acceptance is not accuracy. On real broadcasts there is no truth for hidden roles, and
     wider lists also raise the false-accept rate. A v4 needs:
     - DEV or synthetic accuracy at K = 64 with the null control re-measured;
     - its own freeze;
     - new held-out speakers;
     - its own prospective capture test.
   - **Measured since (2026-12-04, development data only):** [`examples/dec03/v4-k64/README.md`](../examples/dec03/v4-k64/README.md).
     - K = 64 is a **STOP**. Synthetic role-3 top-1 rose +0.006 (6 fixed, 0 lost), but the DEV
       criterion failed (+0.010 [−0.004, +0.024]), and the eSTOI gain is under +0.003.
     - K = 256 looks better on synthetic data (+0.010 over K = 64), but it is unmeasured on DEV.
     - The null finding: with the true key class deleted, frozen v3's 0.7 gate still accepts
       77–83% of roles on the synthetic sets (58% on DEV). The v1 rule accepts 8–12%.
   - **Caveat.** Their files `7l4iou-part-0X.cf32` may be parts of session M or session E. Session E
     is reserved for v2's test and must not be used for development here.
3. **Per-frame scheduling** across HQ, TCX20 and ACELP within a superframe. This is a receiver
   integration step, not an evaluation. It belongs after the music protocol and v4.

## Next session: runbook

### Environment

As in the [December 3 handoff](handoff-2026-12-03.md#environment) and the
[hidden-role handoff](handoff-2026-12-03-hidden.md#environment). A fresh container needs:
- **Analysis venv.** Python 3.11 at `work/venv311` with `numpy==1.26.4 scipy==1.13.1
  scikit-learn==1.5.2 soundfile==0.14.0 pystoi==0.4.1 threadpoolctl==3.8.0 joblib==1.6.0`.
- **System `python3` for the solvers.** The listeners run `lsf_joint.py`, `pitch_solve.py` and
  `gain_solve.py` with the system interpreter (`--python python3`), not the venv. It must be Python
  3.13.18 with numpy 2.5.3, scipy 1.18.1 and scikit-learn 1.9.1 (the v3 model pickle records 1.9.1),
  plus soundfile and pystoi: `python3 -m pip install scikit-learn==1.9.1 numpy==2.5.3 scipy==1.18.1
  soundfile==0.14.0` and `python3 -m pip install --no-deps pystoi==0.4.1`. Without them the v3 run
  fails at step 3 (added 2026-12-03 19:10 UTC, see the capture addenda).
- **Recorder venv.** `work/venv-rec` with `websockets==15.0.1`, and the UberSDR client:
  - `pcm_v4.py` from `raw.githubusercontent.com/madpsy/ka9q_ubersdr/8134b1fa5d989de776999ae80145c9a0b8d46e2e/clients/python/pcm_v4.py`;
  - placed in `work/ext/ka9q_ubersdr/clients/python/`.
- **Dream.** `bash build/build.sh`. The EVS reference source (`26443-g30.zip`) goes in
  `work/ref/evs/src/c-code` ([handoff](handoff-2026-12-01.md)).
- **Pinned runtime files and session 1.** Then
  `bash examples/dec03/capture/restore_handoff.sh`. It:
  - clones `data-dec03-handoff` into `work/`;
  - restores the v3 model, the DEV densities and the EVS binaries;
  - rebuilds session 1's recordings into `work/cap-dec03/raw`, which carousel-v1 arm P needs;
  - verifies every hash that the frozen manifests pin.
- **Don't plain-fetch.** Never run a plain `git fetch origin`: it would pull the data branches.

### Schedule (UTC)

| when | what |
|---|---|
| before 19:58, Dec 3 | launch session 2: `setsid nohup bash examples/dec03/capture/amend2/start_session.sh 2026-12-03T19:58:00Z 23:30 work/cap-dec03/raw-s2 > work/cap-dec03/start-s2.log 2>&1 < /dev/null &` |
| any time before 00:25 | launch session 3 the same way: `2026-12-04T00:25:00Z 04:05 work/cap-dec03/raw-s3`, log `start-s3.log` |
| any time before 10:25 | launch session 4: `2026-12-04T10:25:00Z 13:58 work/cap-dec03/raw-s4`, log `start-s4.log` |
| 10:05–10:15 Dec 4 | amendment 3 (registered at `7dafd18`): `bash work/cap-dec03/switch-s4.sh examples/dec03/capture/amend3/MANIFEST.sha256` replaces the amendment-2 waiter with the grid starter; then `setsid nohup bash work/cap-dec03/run-s4.sh >> work/cap-dec03/run-s4.log 2>&1 < /dev/null &` |
| after 23:30 and the loops exit | `run_capture_eval2.sh work/cap-dec03/raw-s2 20261203T195500Z 20261203T233500Z work/cap-dec03/eval-s2`; then `... eval-s2-edo edo` if that gives no evaluation |
| after session 2's evaluation | carousel-v1 arm P: `bash examples/dec03/carousel-v1/run_check.sh P work/carousel-v1` |
| after 04:05 Dec 4 | session 3 runs (`raw-s3`, window `20261204T002000Z`–`20261204T041000Z`, `eval-s3`, then `eval-s3-edo`), unless a run has already decided |
| after 13:58 Dec 4 | session 4 runs, the same way; after the switch, `run-s4.sh` starts them once every loop has exited |

**Keeping the container alive.** The cloud container is reclaimed after inactivity, which would stop
the loops.
- **During recording.** Schedule check-ins with `send_later` during the recording windows.
  - **Session 4:** run `bash work/cap-dec03/check-s4.sh` at each one. It lists the waiters, the loops
    of both kinds with their anchors, the recorders, `run-s4.sh` and the receipt status fields, and
    prints `ACT:` lines. It never opens a recording.
  - **Sessions 2–3:** count the files in `raw-sN`, and check the loops with `pgrep -f record_loop`,
    which matches both loop scripts.
  - Never open a recording.
- **If the loops have stopped.**
  - **Session 4 after the amendment-3 switch:** restart with the registered START, never the current
    time: `bash work/cap-dec03/rearm-s4.sh`. It refuses if a waiter, loop or recorder is still there,
    if a fallback was declared, or within 10 minutes of END. Then relaunch `run-s4.sh` if it says so.
    See `examples/dec03/capture/amend3/amendment.md`.
  - **Session 4 after a declared fallback, and sessions without the switch:** restart as amendment 2
    says, with the same command and the current time as START.

Push results after each run. The recordings themselves stay out of git until a data branch is made
for them.

### After the capture evaluation

- If v3 scores, record the verdict in `examples/dec03/capture/results.md` and update the README and
  roadmap.
- Then choose among the remaining directions. Role-1 H3 was closed on December 3, so a music
  protocol would rest on the role-2/3 beam. K = 64 was measured and stopped. A v4 round would start from K = 256 and the critique's list in
  `examples/dec03/v4-k64/README.md`. Either needs its own registration and held-out data.

## Data-hygiene notes (this session)

- **Development data looked at.** Session M (opened), session 1, November 28 (spent) and the probes.
  Amendment 2's Disclosures list every look.
- **Not touched.** Session E was not touched.
- **Downloads.** The issue #6 text was read through the GitHub API only. No files from it were
  downloaded.
- **Data branches.** `data-dec03-handoff` holds session 1's recordings, which are development data
  now, and the runtime files whose hashes the frozen manifests already pin.
