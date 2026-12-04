# Capture evaluation · addenda

Notes written after the freeze. `protocol.md` is immutable from its registration commit (`b39d8cc`,
`MANIFEST.sha256`).

## Session 1: JL1EDU gives no evaluation; the Edogawa backup is run (2026-12-03, 14:05 UTC)

- **The frozen runner on JL1EDU.** It ran at 14:02 UTC on the four JL1EDU 6140 segments: 408.8,
  1,200, 1,200 and 1,172 s. `keyed_listen.py` took about 2 minutes per segment.
  - **Capture choice:** no segment is valid. Their eligible windows number 0, 0, 2 and 1, where two
    primary and two secondary windows are needed. The runner stopped at step 2, so no listener ran
    and nothing was scored.
- **Why, from the transport alone** (`score_capture.py select`):
  - **Reception.** Yokohama's reception was poor. Complete groups were 29, 174, 327 and 291, out of
    timelines of 343, 880, 1,111 and 742 s, and many windows received no data unit at all.
  - **Content.** From about 13:09 UTC most received words were transform-coded (speech-type share
    0.00–0.03), so the programme was music. Speech windows occur near 13:05–13:08, 13:26–13:28 and
    13:52–13:54 UTC.
- **The Edogawa backup.**
  - The protocol's Recordings section names Edogawa (7L4IOU) as the backup, used only if no JL1EDU
    segment qualifies, which is now the case. But `run_capture_eval.sh` handled the `jl1edu-` file
    prefix only.
  - It gains an optional fifth argument `RX`, the recording prefix (`edo` for Edogawa). Its default,
    `jl1edu`, leaves the frozen call unchanged.
  - Nothing else changes: the same steps, rules, thresholds and success rule. The partner is the same
    receiver's 6100 kHz segment.
  - The run: `run_capture_eval.sh work/cap-dec03/raw 20261203T125500Z 20261203T140300Z
    work/cap-dec03/eval-s1-edo edo`.
  - Edogawa's session-1 segments are short, because its server dropped the connection every few
    minutes. Only 20261203T125532Z (365 s) and 20261203T130615Z (363 s) reach 140 s.
- **If Edogawa gives no evaluation either:** session 2 records from 20:00 UTC (05:00 KST) with the same
  loops, and is evaluated with the same rules, JL1EDU first.

## Session 1: the Edogawa backup gives no evaluation either (14:07 UTC)

- **Result.** The backup run kept two segments and found 0 eligible windows in each. Session 1 gives
  **no evaluation**: no listener ran and nothing was scored.
- **Edogawa's reception that evening was almost nil.**
  - Segment 20261203T125532Z: 9 complete groups over a 306 s timeline. Only one window has data, 260
    received words.
  - Segment 20261203T130615Z: 6 complete groups over a 37 s timeline.
- **Session 2.**
  - `work/cap-dec03/start-s2.sh` starts the same four loops at 19:58 UTC, into
    `work/cap-dec03/raw-s2`, until 23:30 UTC (05:00–08:30 KST).
  - Session M recorded Edogawa DRM in the same morning hours.
  - The evaluation is `run_capture_eval.sh work/cap-dec03/raw-s2 20261203T195500Z 20261203T233500Z
    work/cap-dec03/eval-s2`. The Edogawa backup (`... eval-s2-edo edo`) runs only if that gives no
    valid segment.

## Amendment 2, before session 2 records (2026-12-03, registered at `f701e2b`, 16:37 UTC)

[`amend2/amendment.md`](amend2/amendment.md) changes how sessions 2–4 are evaluated. It is registered
in `f701e2b`, the commit that adds `amend2/MANIFEST.sha256`; the drafts before it (from `dbe02ff`) are not.
- **Alignment centre** from the group-counter clock, checked against the 6140 kHz recording. The
  frozen centre ignored a late first group, which in session 1 was up to 172 s.
- **AM reference:** coherent detection on KCBS's own 6100 kHz carrier, about 55 Hz low. In Japan two
  other stations share 6100 kHz and are often stronger, and they do not carry the DRM programme.
- **Carrier screen.** It is computed on the AM channel alone, per 60 s block. In every block of the
  partner, KCBS's line must be at least 20 dB over the median bin and at least 10 dB over any other
  carrier. Every session-1 segment fails it.
- **Reference check** before any listener, using only `keyed.wav` and the AM. The alignment peak must
  reach at least 0.45 rather than the frozen 0.30, and every primary window must reach 0.5 × the peak.
- **Sessions 3 and 4** on 2026-12-04, at the hours when KCBS's carrier was received:
  - session 3, 00:25–04:05 UTC;
  - session 4, 10:25–13:58 UTC.
- **The first scored run decides,** in this order: session 2 JL1EDU, then Edogawa, then session 3,
  then session 4. If none scores, the evaluation ends with no evaluation.
- **Operations.** Restarts, crashes, reruns and run start times follow the amendment.
- **Who records session 2.** The next working session's container records it. Session 1's
  `work/cap-dec03/start-s2.sh` waiter was stopped and is not used.

Everything else in `protocol.md` is unchanged. The frozen `run_capture_eval.sh` is not run on session 2.

## Sessions 2–4: recording container and preflight (2026-12-03, 18:53–19:10 UTC)

A new container (this working session) records sessions 2–4 and runs their evaluations.
- **Environment.** Rebuilt as the [evening handoff](../../../docs/handoff-2026-12-03-evening.md#environment)
  says: `work/venv311` and `work/venv-rec` with the listed pins, `pcm_v4.py` from the pinned commit
  (SHA-256 `85a34424…`), Dream from `build/build.sh` (exit 0), the EVS source from `26443-g30.zip`
  (SHA-256 `ca1db258…`, as registered), then `restore_handoff.sh`: 12 runtime files restored and
  verified, 686 session-1 recordings rebuilt, and all 8 manifest-pinned `work/` hashes OK.
- **Connectivity probe, 18:58 UTC.** One 10 s `record_ubersdr_iq.py` call per receiver on 6140 kHz
  (JL1EDU and Edogawa), into the session scratch directory, outside every session window. Both
  granted iq48 and reached their 480,000 sample pairs. The two WAVs were deleted unopened; only the
  recorder receipts were read.
- **Loops armed, 18:58 UTC.** `start_session.sh` was launched for sessions 2, 3 and 4 with the exact
  commands in amendment 2. All three waiters reported their start and end times.
- **Missing piece of the environment, found before any run.** The listeners (`hidden_listen.py`,
  `hidden_listen_v2.py`) start their solvers with `--python python3`, the system interpreter, not
  `work/venv311`. In this container that interpreter (Python 3.13.18, numpy 2.5.3) had no scipy or
  scikit-learn, so `lsf_joint.py` failed at `from scipy.optimize import minimize`. The v3 model
  pickle records scikit-learn 1.9.1 and NumPy 2 (`numpy._core`), and the a3s-fill addenda pin the
  system interpreter at numpy 2.5.3 and scipy 1.18.1. Installed into the system interpreter:
  scipy 1.18.1, scikit-learn 1.9.1 (with joblib 1.6.0, threadpoolctl 3.8.0, narwhals, cloudpickle),
  soundfile 0.14.0 and pystoi 0.4.1. No file, rule, threshold or input changed.
- **Preflight on development data (session 1, already final).**
  - The registered runner on session 1 JL1EDU (`work/amend2-dryrun-s1e`) reproduces
    [`dryrun-s1.md`](amend2/dryrun-s1.md): exit 3, and the same four screen figures
    (31.2 / −8.32, −11.88 / −59.46, −5.3 / −49.98, −2.95 / −49.29 dB).
  - `keyed_listen.py` on `jl1edu-6140-20261203T130215Z` exits 0 with 174 complete groups, as in
    the session-1 notes above.
  - Step 3's two listeners were then run on that keyed output as a smoke test (they had not run on a
    capture before), in `work/envcheck/`. Both exit 0 and write all five policy streams. v3: model
    SHA-256 `33327126…` as pinned, 157 live groups, LSF roles solved 77 / 76 and accepted 61 / 64
    (roles 2 / 3), pitch 132 roles, gain 199. v1: accepted 46 / 47. Nothing was scored: session 1
    has no AM reference that passes the screen, and its evaluation is final.

## Session 2: recorder status at 21:05 UTC (receipt status fields only)

No recording was opened. Only these receipt fields were read: `started_utc`, `sample_seconds`,
`wall_seconds` and `error`.
- **All four loops run** (`pgrep -f record_loop.sh` gives 4). No loop was restarted, and no recorder
  was signalled or reniced.
- **JL1EDU breaks are network closes, not CPU starvation.**
  - Each short JL1EDU segment ends with `ConnectionClosedError: no close frame received or sent`.
    Its wall time exceeds its sample time by only 1.4–2.4 s.
  - Full 1,200 s segments exceed theirs by 3.3–3.8 s.
  - The loop reconnects within seconds, as amendment 2 expects.
  - Segments so far (6100 / 6140 kHz): 260, 1200, 1013, 1200, 166 s and 259, 1200, 387, 194, 1200,
    593 s.
- **Edogawa is fragmenting.**
  - 84 / 80 receipts hold 3,001 / 3,026 s of samples in about 65 minutes.
  - Only 5 / 4 segments reach 60 s. The longest are 1,176 s (6100 kHz) and 1,200 s (6140 kHz).
  - Since about 20:58 UTC most attempts last seconds. Errors: connection closes, plus HTTP 503 / 502
    and read timeouts.
  - This is the receiver's side and is outside the protocol's control. An Edogawa run is likely to
    give no evaluation at the passage rule.

## Session 2: both runs give no evaluation (2026-12-03, 23:30–23:36 UTC)

- **Start.** An operational wrapper, `work/cap-dec03/run-s2.sh` (not a protocol file), waited for all
  four session-2 `record_loop.sh` processes to exit. They exited at 23:30:09. The wrapper then
  started the registered runs in amendment 2's order, with the registered commands.
- **Session 2 JL1EDU** (`run_capture_eval2.sh work/cap-dec03/raw-s2 20261203T195500Z
  20261203T233500Z work/cap-dec03/eval-s2`). It ran 23:30:09–23:32:53 and **exited 4: no valid
  passage.**
  - Carrier screen: one in-window 6140 segment passed, 20261203T220232Z (1,200 s). Its worst 60 s
    block had the KCBS carrier 45.97 dB over the median and 17.24 dB over the other carriers.
  - Every other segment either failed the screen or had no qualifying 6100 partner. Where one
    failed, the KCBS carrier was 28.8–46.4 dB over the median but 2.0–15.4 dB below another carrier.
  - That segment was decoded. It has 3 eligible windows; validity needs 2 primary plus at least 2
    secondary.
- **Session 2 Edogawa** (the same command with `work/cap-dec03/eval-s2-edo edo`). It ran because
  JL1EDU gave no evaluation, from 23:32:53 to 23:36:13, and **exited 8: failed reference check.**
  - Two segments passed the screen:
    - 20261203T220040Z: 50.35 / 18.23 dB. Not valid, 3 eligible windows.
    - 20261203T222046Z: 40.53 / 24.11 dB. Valid, 12 eligible windows, and chosen.
  - `ref_check.py` on the chosen segment: coarse peak 0.093, below 0.45. The runner-up, 0.087, is
    above 0.7 × the peak. The primary windows correlate at −0.033 and 0.028, below 0.5 × the peak.
- **Session 2 therefore gives no evaluation.** Session 3 (00:25–04:05 UTC) is next.
- **Reading (descriptive, decides nothing).**
  - Between about 22:00 and 22:40 UTC both receivers had KCBS's own 6100 kHz carrier isolated.
  - Yet the AM programme did not follow the keyed DRM audio.
  - This fits the evening handoff's caution: the DRM service carries the second programme, so 6100
    kHz matches it only when the two share a feed.
- **Carousel-v1 arm P is deferred** until after session 3's evaluation, and run before session 4
  starts at 10:25.
  - Its protocol only says it runs once, after session 2's capture evaluation has finished, so the
    deferral changes no input or rule.
  - Reason: it decodes every eligible session-1 and session-2 6140 recording with up to 3
    `keyed_listen.py` jobs, then runs v1 for up to 3,600 s per segment.
  - Started now, it would overlap session 3's recording, which is the session most likely to score.
    The loops record at normal priority on a 4-core machine.

## Container restart between sessions 2 and 3 (2026-12-03, about 23:56 UTC)

- **What happened.** The container restarted at about 23:56 UTC. The disk was kept, but every process
  stopped.
- **Nothing was recording.** Session 2's loops had exited at 23:30, and session 3 starts at 00:25.
  So no recording was cut short.
- **What stopped.** The two `start_session.sh` waiters for sessions 3 and 4, and the operational
  wrapper `work/cap-dec03/run-s3.sh`.
- **Relaunched at 23:58 UTC.**
  - Both waiters, with amendment 2's exact commands and their registered START times
    (2026-12-04T00:25:00Z and 2026-12-04T10:25:00Z). Their logs report the same start and end times
    as before.
  - The wrapper `run-s3.sh`.
  - The earlier logs are kept as `start-s3.before-restart.log`, `start-s4.before-restart.log` and
    `run-s3.before-restart.log`.
- **Environment check after the restart.** It needs no recording.
  - System `python3` 3.13.18 with numpy 2.5.3, scipy 1.18.1 and scikit-learn 1.9.1.
  - `work/venv-rec` with websockets 15.0.1; `pcm_v4.py`, Dream and the EVS binaries present;
    `work/venv311` intact.
  - No file, rule, threshold or input changed.

## Session 3: both runs give no evaluation (2026-12-04, 04:05–04:07 UTC)

- **Recording.** The four session-3 loops ran from 00:25:00 to 04:05:25 into `work/cap-dec03/raw-s3`.
  - Files: 15 / 14 (JL1EDU 6140 / 6100) and 12 / 12 (Edogawa 6140 / 6100).
  - Every finished receipt kept real time: its wall clock ran 1.3–4.8 s past its sample count.
  - Each drop showed as "ConnectionClosedError: no close frame received or sent", and each loop
    restarted in about 4 s.
    - JL1EDU dropped 11 times across its two loops:
      - 6100: 01:09:43, 02:02:35, 03:02:36, 03:51:25, 04:02:39.
      - 6140: 01:35:18, 02:02:34, 03:02:37, 03:46:12, 03:53:09, 04:02:38.
      - At 02:02, 03:02 and 04:02 both loops dropped together.
    - Edogawa dropped 3 times: 6140 at 01:36:58, 6100 at 01:43:20, 6140 at 03:55:31.
  - No receipt shows any other error. No loop was restarted by hand.
- **Start.** `work/cap-dec03/run-s3.sh` (operational, not a protocol file) waited for 04:05 and for
  all four loops to exit (04:05:25). It then ran the registered commands in amendment 2's order.
- **Session 3 JL1EDU** (`run_capture_eval2.sh work/cap-dec03/raw-s3 20261204T002000Z
  20261204T041000Z work/cap-dec03/eval-s3`). It ran 04:05:25–04:06:28 and **exited 3: no usable
  segment.** By 6140 segment:
  - 002500Z: the KCBS carrier was 40.18 dB over the median but 2.71 dB below another carrier.
  - 004507Z, and every segment from 020239Z to 034255Z (7 in all): the KCBS carrier was at or below
    the median, −5.06 to −0.15 dB.
  - 010513Z: its 6100 partner ended 930 s early (a drop).
  - 012520Z, 013524Z, 015530Z, 034617Z, 035313Z: no 6100 partner within 10 s.
  - 040243Z: 137 s, under the 140 s minimum.
- **Session 3 Edogawa** (the same command with `work/cap-dec03/eval-s3-edo edo`). It ran because
  JL1EDU gave no evaluation, from 04:06:28 to 04:07:02, and **exited 3: no usable segment.**
  - 002500Z: 44.55 dB over the median but 4.89 dB below another carrier.
  - 004508Z, 010513Z, 012518Z: the KCBS carrier was −8.08 to +3.28 dB over the median.
  - All 8 later segments, 013704Z to 035537Z: no 6100 partner within 10 s.
- **Session 3 therefore gives no evaluation.** Session 4 (10:25–13:58 UTC, armed by the
  `start_session.sh` waiter since 23:58) is the last registered session.
- **Reading (descriptive, decides nothing).**
  - From about 00:45 UTC (09:45 KST) onward, neither receiver showed KCBS's 6100 kHz carrier above
    the noise in any screened segment. That fits daytime absorption at 6 MHz over this path, or the
    carrier being off. Session 4 is in the KST evening.
  - **Segment drift after a drop.** `record_loop.sh` starts each new segment 3 s after the last one
    ends. So once one loop of a receiver drops, its segments start at different times from its
    partner's for the rest of the session, and the 10 s stamp-match rule no longer pairs them.
    - Edogawa: the 6140 drop at 01:36:58 and the 6100 drop at 01:43:20 left the two loops starting
      segments about 6 min apart. So all 8 later 6140 segments (2 h 28 min) went unpaired.
    - JL1EDU: 5 segments were lost this way.
    - In session 3 this cost nothing scoreable, since the carrier was absent anyway. In session 4 it
      could.

## Amendment 3: grid-aligned recording for session 4 (registered 2026-12-04, before 10:25 UTC)

- **What it is.** [`amend3/amendment.md`](amend3/amendment.md) is registered by the commit that adds
  [`amend3/MANIFEST.sha256`](amend3/MANIFEST.sha256), before any session-4 recording exists. No session
  had been scored, so no test outcome was known.
- **What it changes.** Session 4's record loops cut segments on a clock grid anchored at the
  registered START (10:25:00 + k × 1,200 s), each ending 10 s before its boundary.
  - So a loop that restarts after a drop is back in step with its partner at the next boundary.
  - The evaluation, its rules, thresholds and window, the receivers, frequencies, times and run order
    are unchanged.
  - Restarts use the registered START. The amendment also sets switch, partial-loss and fallback
    rules for session 4.
- **Why.** Session 3 lost every Edogawa 6140 segment after 01:37, and 5 of 15 at JL1EDU, to the frozen
  loop's stamp drift after single drops (section above).
- **How it was decided.**
  - An external design consult recommended it in this form, if the tests passed by 10:05.
  - The scripts were tested on a simulated clock (55 cases) and with a stub recorder in real time.
  - A live dry run on 5000/10000 kHz (07:45–08:08 UTC) met every criterion fixed in advance but one:
    an unplanned receiver close at 08:02:45 left two error receipts.
  - Independent reviewers checked timing, pairing against the frozen loop, and deployment. Their
    confirmed findings are fixed or disclosed in the amendment.
- **The switch.** Between 10:05 and 10:15 UTC the amendment-2 session-4 waiter is stopped by PID, and
  `amend3/start_session_grid.sh` is armed with the same START, END and OUTDIR.
  - If that is not done by 10:15, the amendment-2 waiter records session 4 as registered.
  - The outcome of the switch is recorded below.

## Container restart before session 4 (2026-12-04, about 09:35 UTC)

- **What happened.** The container restarted at about 09:35 UTC, after amendment 3's registration
  (`7dafd18`, 09:10 UTC). The disk was kept, but every process stopped, including the session-4
  amendment-2 waiter (PID 202).
- **Nothing was recording.** Session 4 starts at 10:25, and `raw-s4` did not exist.
- **Relaunched at 09:36 UTC.** The waiter was relaunched with amendment 2's exact command and the
  registered START, as after the 23:56 restart. Its log reports the same start and end times as
  before. The earlier log is kept as `start-s4.before-restart2.log`.
- **A second restart at about 09:46 UTC** stopped the relaunched waiter (PID 259) in the same way.
  - It was relaunched at 09:46:57 with the same command, and is now PID 179.
  - Its earlier log is kept as `start-s4.before-restart3.log`.
  - Both restarts followed idle periods of about 10–25 minutes. A background watcher process now keeps
    the session active.
- **The switch** is unchanged. It is made at 10:05–10:15 against the relaunched waiter.
  - At 09:36 the switch's read-only preflight passed against PID 259.
  - The recorder environment (`work/venv-rec`, websockets 15.0.1) is intact.

## Amendment 3 switch (2026-12-04, 10:05 UTC)

- **Preflight.** `work/cap-dec03/switch-s4.sh --check examples/dec03/capture/amend3/MANIFEST.sha256 179`
  passed every check at 10:05:22.
  - PID 179 is the amendment-2 waiter relaunched after the 09:46 restart. It replaces the default 202.
- **Switch.** The same command without `--check` ran at 10:05:31 and **exited 0: SWITCHED.**
  - It stopped PID 179 at 10:05:31.
  - It confirmed that no waiter or loop of either kind remained.
  - It armed `amend3/start_session_grid.sh 2026-12-04T10:25:00Z 13:58 work/cap-dec03/raw-s4` as PID
    1167, at nice 0. Its log reads the same waiting line.
  - Output: `work/cap-dec03/switch-s4.out`.
- **Session 4 is therefore recorded with `record_loop_grid.sh`** (ANCHOR 1796379900), under amendment 3.
- **Runs.** `run-s4.sh` was launched at 10:05:40. It waits for 13:58 and for every session-4 loop,
  waiter and recorder to exit, then starts the registered runs in amendment 2's order.
- **`check-s4.sh` at 10:05:43:** mode grid, one grid waiter, no loops, `raw-s4` absent, OK.

## Session 4 recording (2026-12-04, from 10:25 UTC)

- **Start.** The grid starter (PID 1167) launched the four `record_loop_grid.sh` loops at 10:25:01:
  jl1edu-6140, jl1edu-6100, edo-6140 and edo-6100.
  - All four have anchor 1796379900 and run at nice 0.
  - Their first segments are stamped `20261204T102501Z`, the same second, with `--seconds 1189`
    (to 10:44:50).
- **`check-s4.sh` at 10:26:59:** OK. Four recorders are in flight, and the fallback criterion is met
  for every label.

## Session 4: both runs give no evaluation (2026-12-04, 13:58–14:05 UTC)

- **Recording.** The four grid loops ran from 10:25:01 to 13:57:50 into `work/cap-dec03/raw-s4`, and
  had all exited at 13:58:13. No loop was restarted by hand, and no fallback was needed.
  - **JL1EDU:** 13 / 12 files (6140 / 6100), every one at least 140 s. Its drops, each a
    "ConnectionClosedError: no close frame received or sent":
    - both loops at 11:02:52, 12:02:54 and 13:00:36;
    - 6140 alone at 11:08:45.
  - **Edogawa:** 280 / 279 files, of which 12 / 13 reach 140 s.
    - Before 12:25 it dropped as follows:
      - 6100 at 11:11:46;
      - both loops at 11:17:31, 11:44:23 and 12:24:46;
      - 6100's 11:45:00 connect closed at once (0.0 s), and it retried at 11:45:05.
    - From 12:25 to 13:52 its server mostly dropped or refused connections. There were 268 / 265
      attempts of under 140 s, ending in:
      - closes, mostly under 1 s after connecting (201 / 196);
      - HTTP 502 / 503 (59 / 60);
      - read and handshake timeouts (8 / 9).
    - Between those attempts it recorded five longer pieces (345–720 s).
  - Every receipt of at least 140 s kept real time: its wall clock ran 1.4–11.0 s past its sample
    count.
- **Start.** `work/cap-dec03/run-s4.sh` (operational, not a protocol file) waited for 13:58 and for
  every session-4 loop, waiter and recorder to exit (13:58:13). It then ran the registered commands
  in amendment 2's order.
- **Session 4 JL1EDU** (`run_capture_eval2.sh work/cap-dec03/raw-s4 20261204T102000Z
  20261204T140000Z work/cap-dec03/eval-s4`). It ran 13:58:13–14:01:43 and **exited 8: failed
  reference check.**
  - Pairing: 12 of 13 6140 segments had a 6100 partner. 110851Z, the restart after the 11:08:45
    single drop, had none.
  - Carrier screen: one segment passed, 20261204T102501Z (1,189 s). Its worst 60 s block had the KCBS
    carrier 43.94 dB over the median and 35.16 dB over the other carriers. The other 11:
    - 104500Z to 130041Z (8 segments): 26.3–41.8 dB over the median, but 0.66–13.86 dB below another
      carrier;
    - 130500Z: 17.13 dB over the median;
    - 132500Z and 134500Z: below the median (−11.58 and −7.94 dB).
  - 102501Z was valid, with 32 eligible windows, and was chosen. Its primary windows were 414.0–433.2
    and 471.6–490.8 s.
  - `ref_check.py`: coarse peak 0.058, below 0.45. The runner-up, 0.056, is above 0.7 × the peak.
    The primary window 471.6–490.8 s correlates at −0.169, below 0.5 × the peak (414.0–433.2 s: 0.093).
- **Session 4 Edogawa** (the same command with `work/cap-dec03/eval-s4-edo edo`). It ran because
  JL1EDU gave no evaluation, from 14:01:43 to 14:04:47, and **exited 8: failed reference check.**
  - Pairing: of the 12 6140 segments of at least 140 s, 9 were paired.
    - 110500Z: its partner ended early (the 11:11:46 drop).
    - 133007Z: no partner within 10 s, during the outage.
    - 114500Z: `partner()` chose the 0.0 s 6100 file of the same second over the retry 5 s later.
      Amendment 3 disclosed this case ("Simultaneous connects").
    - The other 268 files were under 140 s.
  - Carrier screen: one segment passed, 20261204T102501Z (1,189 s), at 41.6 / 33.94 dB. The other 8:
    - 104500Z to 124858Z (6 segments): 25.7–37.3 dB over the median, but 0.8–10.8 dB below another
      carrier;
    - 131736Z: 19.88 dB over the median;
    - 135205Z: below the median (−6.2 dB).
  - 102501Z was valid, with 12 eligible windows, and was chosen. Its primary windows were 970.8–990.0
    and 990.0–1,009.2 s.
  - `ref_check.py`: coarse peak 0.098, below 0.45. The runner-up, 0.087, is above 0.7 × the peak.
    The primary windows correlate at 0.015 and 0.051.
- **Session 4 therefore gives no evaluation.**

## The capture evaluation ends with no evaluation (2026-12-04, 14:05 UTC)

- **All six registered runs gave no evaluation.** By amendment 2's end clause, the prospective capture
  test of hidden-role listener v3 ends with **no evaluation**:
  - session 2 JL1EDU: exit 4;
  - session 2 Edogawa: exit 8;
  - session 3 JL1EDU and Edogawa: exit 3;
  - session 4 JL1EDU and Edogawa: exit 8.

  Session 1, under the frozen protocol, had already given none.
- **What that means.** No hidden-role listener output was scored. The test neither supports nor refutes
  v3 on a live broadcast. Any further session needs a new registration, made before its data exist.
- **Reading (descriptive, decides nothing).**
  - **Reception stopped most runs. Where it allowed a check, the reference check failed.**
    - Five of the eight runs stopped before any reference check:
      - session 1 on eligible windows;
      - session 2 JL1EDU on a passage with 3 eligible windows;
      - session 3 on the carrier screen and on unpaired segments.
    - In the other three, a segment had KCBS's own 6100 kHz carrier isolated and a valid passage, yet
      the AM programme did not align with the keyed DRM audio:
      - session 2 Edogawa: coarse peak 0.093;
      - session 4 JL1EDU: 0.058;
      - session 4 Edogawa: 0.098.

      The threshold is 0.45.
    - The three runs cover two broadcast intervals, Dec 3 22:20–22:40 UTC (a KST morning) and Dec 4
      10:25–10:45 UTC (a KST evening, seen at both receivers).
    - Noise alone does not explain them. By amendment 2's noise calibration, those carrier levels
      (40.5–43.9 dB over the median in the worst block) would predict coarse peaks of about
      0.47–0.52.
    - This fits the evening handoff's caution that the DRM service carries a different programme
      from 6100 kHz AM, though it does not prove it.
  - **The 6100 kHz channel.** From 10:45 UTC (19:45 KST), every screened segment had at least one
    60 s block in which another station on 6100 kHz was stronger than KCBS's carrier.
    - KCBS's carrier itself faded. Its worst block was 17.1 dB over the median at 13:05 UTC, and
      below the median from 13:25 UTC (22:25 KST).
  - **The grid loops behaved as amendment 3 described.**
    - JL1EDU paired 12 of 13 segments. Its one single drop (6140, 11:08:45) cost the rest of that
      cell, as designed.
    - Edogawa paired 9 of its 12 segments of at least 140 s. It lost one to a single 6100 drop, one
      to the disclosed simultaneous-connect case (114500Z), and one during the outage (133007Z).
    - Edogawa's outage cut its later pieces to 345–720 s. Four of its five later cells still had a
      paired piece, and each failed the carrier screen, as JL1EDU's same cells did.
  - What a new test might need is discussed in [`results.md`](results.md), outside this reading.
