# Capture evaluation · amendment 3: grid-aligned recording for session 4 (2026-12-04)

**Registered before any session-4 recording exists.** Session 4's loops start at 10:25 UTC.
- **Registration commit.** It is the commit that adds [`MANIFEST.sha256`](MANIFEST.sha256). The
  manifest hashes this file, the two scripts, the live dry-run record, amendment 2's manifest and the
  recorder they call. They are frozen from that commit.
- **What was known.** No session of this protocol has been scored, so no test outcome was known when
  this was written.

**What it changes, for session 4 only:**
- when the record loops cut segments (point 1);
- the starter, which also refuses a second waiter (point 2);
- the switch to it (point 3);
- the restart clause (point 4);
- a fallback rule (point 5);
- the run-start rule, which now covers both loop kinds (point 6).

The grid starter appends to the loop logs rather than truncating them. The amendment-2 starter still
truncates them, so `fallback-s4.sh` copies them aside before a fallback.

**Unchanged:**
- the evaluation (`amend2/run_capture_eval2.sh` and everything it calls, as pinned by
  `amend2/MANIFEST.sha256`), with its rules, thresholds and evaluation window;
- the receivers, frequencies and session times;
- the recorder and its options;
- the 1,200 s cell length. Complete segments are now 1,190 s, because of the 10 s guard;
- the run order and the decision rule.

Sessions 2 and 3 are final and are not re-evaluated.

## Why

Session 3 gave no evaluation ([addenda](../addenda.md), "Session 3"). Its skip lines and receipts show a
failure of the frozen loop that does not depend on the signal.

- **The pairing rule.** `run_capture_eval2.sh` pairs a 6140 kHz segment only with the same receiver's
  6100 kHz segment whose stamp is within 10 s and which ends no more than 10 s before it.
- **How the frozen loop breaks it.** `record_loop.sh` starts each new segment 3 s after the previous one
  ends. After a single loop drops, its stamps no longer match its partner's, and they stay off for the
  rest of the session or until both loops drop together.
- **Session 3's losses.**
  - Edogawa: a 6140 drop at 01:36:58 and a 6100 drop at 01:43:20 left the two loops starting about
    6 min apart. All 8 later 6140 segments (2 h 28 min) went unpaired.
  - JL1EDU: 5 of 15 6140 segments.
  - In session 3 this probably cost nothing scoreable. In every screened segment from 00:45 UTC the
    KCBS carrier was within a few dB of the median bin (−8.1 to +3.3 dB), far below the screen's
    20 dB. That fits daytime absorption or the carrier being off. The unpaired segments were never
    screened.
  - Session 4 is the KST evening (19:25–22:58 KST), which includes the hours in which session 1
    received the carrier.
- **The fix.** The recorder now cuts every segment on a grid fixed by the clock at the registered START.
  A restarted loop is then back in step with its partner at the next boundary, so a single drop costs
  at most one 20-minute cell.

## Changes (session 4 only)

1. **[`record_loop_grid.sh`](record_loop_grid.sh)** is `../record_loop.sh` with one change: where segments
   are cut. Arguments: `ORIGIN FREQ_HZ LABEL END_UTC OUTDIR ANCHOR_EPOCH [SEGMENT_S]`.
   - ANCHOR is the registered START in epoch seconds: 2026-12-04T10:25:00Z = 1796379900. Boundaries are
     ANCHOR + k × 1,200 s (10:45, 11:05, … 13:45). The anchor stays the registered START when the loops
     start late or are restarted.
   - Each pass reads `now`, then:
     - it exits if END − now ≤ 5 (frozen);
     - stop is the first boundary strictly after `now`, or END if that is earlier;
     - dur = stop − now − 10 (the guard);
     - if dur < 140, it exits when stop is END, and otherwise sleeps until stop and starts the pass
       again;
     - otherwise it records `dur` seconds with the frozen recorder command line, receipt redirect and
       empty-file removal, then sleeps 3 s (frozen).
   - The stamp is taken from the same `now` (`date -u -d "@$now"`). So a complete segment's
     `sample_seconds` equals stop − stamp − 10 exactly, and paired loops stamp the same second.
   - **Why the guard.** A full segment finishes 5–9 s before its boundary, and the next pass then waits
     for the boundary. So a loop that just finished and a loop that waited after a drop both start on
     the boundary, in the same second.
   - **Why 140.** A segment under 140 s can be neither a candidate nor a partner under the frozen
     rules, so not recording it loses nothing usable.
   - SEGMENT_S defaults to 1,200 and must be at least 150 (MIN + GUARD). The script does not check
     this, and a value below 150 records nothing. Session 4 never passes it.
   - **First segment.** The starter polls the clock every 30 s, so the four loops start together up to
     about 31 s after 10:25:00. Their first stamps are 1025xx with xx ≤ 31, within 1 s of each other,
     because each loop reads the clock itself. The first segment runs 1,159–1,190 s, to 10:44:50.
   - **Later stamps.** A segment that follows a complete segment or a wait starts on a boundary. A
     restart after a drop is stamped mid-cell.
2. **[`start_session_grid.sh`](start_session_grid.sh)** is `../amend2/start_session.sh`, launching
   `record_loop_grid.sh` with its START epoch as ANCHOR. It refuses to start while any other session
   waiter or loop of either kind exists for the same OUTDIR.
3. **The switch.** Before 10:15 UTC the amendment-2 session-4 waiter (`amend2/start_session.sh
   2026-12-04T10:25:00Z 13:58 work/cap-dec03/raw-s4`, not yet recording) is stopped by PID.
   - The amendment-3 waiter then starts with the same START, END and OUTDIR:

     ```
     setsid nohup bash examples/dec03/capture/amend3/start_session_grid.sh 2026-12-04T10:25:00Z 13:58 work/cap-dec03/raw-s4 > work/cap-dec03/start-s4-grid.log 2>&1 < /dev/null &
     ```

   - It runs at normal priority. The operational script [`ops/switch-s4.sh`](ops/switch-s4.sh) does
     this. Its preflight checks:
     - amendment 3 and this manifest are committed and pushed, and the files match the manifest;
     - PID 202 is the amendment-2 waiter and has launched nothing;
     - no other waiter of either kind, no loop and no recorder exists for `raw-s4`, and `raw-s4` does
       not exist;
     - PID 202's log holds only its waiting line, and the switch's own log and PID files do not exist
       yet;
     - the shell runs at nice 0;
     - it is before 10:15. The deadline is checked at preflight only.
   - **If the preflight fails or 10:15 has passed:** nothing is done. The amendment-2 waiter is left to
     run, and session 4 is recorded and evaluated exactly as amendment 2 registered it.
   - **If PID 202 has been stopped but the grid starter does not come up:** the script stops the grid
     starter it launched. If no process then remains for `raw-s4` and `raw-s4` does not exist, it
     re-arms the amendment-2 waiter with PID 202's command line (exit 4, log `start-s4-rearm.log`).
     Session 4 is then recorded under amendment 2.
   - **If it cannot re-arm** (exit 5), or another waiter, loop or recorder for `raw-s4` appears after
     PID 202 is stopped (exit 3, nothing launched): exactly one waiter is restored by hand at once. That
     is the amendment-2 command, unless a grid waiter is already armed and waiting.
   - **Two waiters.** If an amendment-2 waiter is ever armed next to the grid waiter, for example by a
     mistaken re-arm, the grid starter refuses when it wakes. The amendment-2 loops then record
     session 4, and `check-s4.sh` flags the second waiter before 10:25 so that it can be removed.
4. **If the loops stop early,** for example because the container restarts, they are restarted as
   soon as this is noticed with the same command and the **registered START**. Amendment 2 used the
   current time instead, which would move the grid. The script starts at once when START is past, and
   no recording is looked at first.
   - [`ops/rearm-s4.sh`](ops/rearm-s4.sh) does this. It refuses while any waiter, loop or recorder
     remains, after a declared fallback, or within 10 minutes of END. It also refuses unless
     amendment 3 is registered (manifest matches, committed and pushed) and the shell runs at nice 0.
   - **If only some of the four loops stop,** neither script can restart them, because both refuse
     while any loop remains. Each lost loop is restarted by hand with its own command line, as the
     starter launches it, with the registered ANCHOR 1796379900.
   - **After a declared fallback (point 5),** amendment 2's restart rule applies, with the current time
     as START.
5. **Fallback.** This applies when a label's grid loop is alive, but no new segment's receipt *file*
   (`LABEL-*.wav.json`) stamped at or after the boundary minus 10 s exists for that label 5 minutes
   after 10:25 or after any boundary.
   - The receipt file is created when a recorder starts. Its status fields are filled only when the
     recorder exits.
   - The test reads the process list and file names alone. `check-s4.sh` performs it.
   - In that case the grid loops are stopped and `amend2/start_session.sh` is started with the current
     time as START. Session 4 is evaluated on whatever files exist.
   - `ops/fallback-s4.sh --go` does this.
     - It stops the loop shells by PID with SIGTERM. A recorder already running finishes its segment, so
       recordings of both loop kinds can overlap in `raw-s4` until the in-flight grid segments end:
       up to the rest of the cell, typically about 15 minutes.
     - It refuses before START, within 10 minutes of END, while no grid loop is alive, while any
       amendment-2 waiter or loop exists for `raw-s4`, once a fallback has been launched, and from a
       shell not at nice 0.
   - This is for a grid loop that runs but does not record. A label whose loop is not running is
     restarted under point 4 instead. `check-s4.sh` prints the fallback line for such a label too, and
     `fallback-s4.sh` does not refuse it, so the choice is made by reading which loops are alive.
6. **When a run starts.** A session-4 run starts only after all of its `record_loop_grid.sh` and
   `record_loop.sh` processes have exited.

## What it costs, and where it pairs fewer segments than the frozen loop

- **Joint drops.** After both loops of a receiver drop together, the frozen loops restart side by side
  with full segments and stay paired. The grid loops record only to the next boundary, or wait if less
  than 150 s remain.
  - JL1EDU closes both streams about once an hour, at hh:02:34–hh:02:45: 02:02:34/35, 03:02:36/37 and
    04:02:38/39 in session 3 (none at 01:02), and 08:02:45 in the dry run below.
  - With session 4's boundaries at hh:05, each such close loses about 2.5 minutes of recording at
    JL1EDU. Session 4's three closes together cost about 3–4% of its paired time.
  - The anchor is deliberately not moved off hh:05: the phase of the close rests on a handful of
    stamps.
- **The end of the session.** A joint drop whose restart leaves 140–149 s before END ends the grid
  loops, where the frozen loop would pair a 140–149 s tail. The last segment is 13:45:00–13:57:50
  (770 s). The frozen loop, drifting about 5 s per segment, would end on a last segment of about
  720 s.
- **A single drop early in a cell.** If one loop drops in the first 3–20 s of a cell, the grid loses
  that cell. The frozen loop's restart, 3 s later, can still land within 10 s of the partner's stamp.
  - In a reviewer's sweep of single drops in one cell, this gave the grid one pair fewer in 6 of 38
    placements. Drops later in the cell gave it up to 9 pairs more.
  - Two further sweeps of single drops found one such case each (1 of 64 and 1 of 32).
- **The guard** costs 10 s per cell, about 2 minutes over the session.
- **Fragments.** A paired fragment between a joint drop and a boundary can be shorter than the frozen
  loop's segment would have been, and so less likely to hold a valid passage.
- **Simultaneous connects.** At each boundary all loops connect in the same second. If a receiver event
  in a cell's first seconds drops only the 6100 connection, `partner()` picks the broken file (stamp
  difference 0) over the retry, and the cell is lost.
  - A joint close recurring exactly at hh:05:00 would cost one cell an hour: 8 of 11 pairs against
    the frozen loop's 11 in a stub test.
- **Not new.** The nearest-stamp choice in `partner()` and its lack of a fallback are evaluation code,
  and stay as registered.
- **Latency.** Stamps stay on the boundary while connect latency plus recorder exit stays under about
  7 s. Session 3's worst case was 4.8 s of wall − sample, about 5.5 s counting recorder start-up. A
  slower connect delays only the next stamp, and the 10 s rule still pairs up to about 17 s.

**On balance.** The grid loop can pair fewer segments than the frozen loop in the cases above:
- a joint drop whose restart leaves 140–149 s before END (4 of 10 placements in a sweep, one pair
  fewer each);
- a single drop in a cell's first 3–20 s (one pair fewer);
- a joint close recurring exactly at a boundary (three pairs fewer);
- a joint drop in a cell's first ~140 s, when the frozen loop's segment had started earlier, so the
  grid's piece before the drop is under 140 s and unpaired. In the simulated-clock case
  `joint-post-boundary` this gave 11/12 pairs against 12/12.

Other joint drops near a boundary cost the grid seconds, not pairs, in the reviewers' sweeps.

A single drop anywhere else costs the frozen loop the rest of the session, or until a joint drop,
and costs the grid one cell.
- With session 3's real drop lists, the grid pairs more at both receivers (table below).
- In the final Monte Carlo (120 draws), the grid paired at least as many segments in every draw.
- Its paired seconds were sometimes lower: by at most 1,346 s at JL1EDU and 100 s at Edogawa.

## Is the change outcome-neutral?

- **The cut times depend on the clock alone,** not on the signal, any decode or any score.
- **What it can shift.** Which segments exist can change which candidate the frozen choice rule picks:
  "most eligible windows" favours long segments. That shifts which passage is scored, in no direction
  toward pass or fail.
- **What it raises.** The change raises the chance that a run is scored. It does not raise the chance
  that a scored run passes.
- **Where the motive came from.** It came from receipts and skip lines ("no 6100 partner") in sessions
  with no evaluation, not from any listener output or score.

## Tests

- **Simulated clock.** The real `record_loop_grid.sh` and the frozen `record_loop.sh` were run with
  `date`, `sleep` and `timeout` shimmed and a stub recorder. The frozen pairing rules were applied.
  Their checker was re-read against `run_capture_eval2.sh` lines 28–65, and cross-checked on 109 raw
  directories against those lines copied unchanged (step 1 only, with paths adapted). 55 cases, 0
  failed assertions.

  | case | grid pairs (paired 6140 s) | frozen pairs (s) |
  |---|---|---|
  | session 4, no drops | 11/11 (12,670) | 11/11 (12,722) |
  | session 3's JL1EDU drop list, 00:25–04:05 | 9/14 (9,856) | 8/15 (8,573) |
  | session 3's Edogawa drop list | 11/13 (12,052) | 4/12 (4,293) |
  | session 4, JL1EDU-like joint drops at hh:02:50 | 11/11 (12,297) | 11/11 (12,712) |
  | one 6140 drop 149 s before a boundary | 11/11 (12,527) | 2/11 (2,242) |
  | one 6100 drop | 10/11 (11,480) | 1/11 (1,200) |
  | joint drop with the restart 148 s before END | 11/11 (12,525) | 12/12 (12,713) |
  | loops started 29 s late (6100 only) | 10/11 (11,480) | 0/11 (0) |

  - The frozen-loop simulation reproduces session 3's real skip list: the same JL1EDU and Edogawa
    segments are lost, for the same reasons.
  - **Monte Carlo, 60 draws per receiver.** The grid and frozen loops get the same drop times.
    - JL1EDU-like (hourly joint closes plus independent single drops at session 3's rate): the grid
      pairs +2.5 segments on average, and never fewer.
    - Edogawa-like (independent single drops only): +5.7, and never fewer.
    - Paired seconds were lower in some draws: at most −1,346 s (JL1EDU) and −100 s (Edogawa).
- **Real clock, stub recorder.** `start_session_grid.sh` and the operational scripts were run in a
  copied tree. They covered refusals, the "waiting" line, anchors, labels and frequencies, a stand-in
  amendment-2 waiter, and the two-waiter refusal.
- **Live dry run** ([`dryrun-live.md`](dryrun-live.md)), 07:45–08:08 UTC.
  - The candidate `record_loop_grid.sh` ran with the real recorder on both receivers, at 5000 and
    10000 kHz (time-signal channels, not KCBS), with SEG 300.
  - Recorders were killed at 07:51:00 (one) and 07:58:20 (both of Edogawa's). JL1EDU also closed both
    streams on its own at 08:02:45.
  - It met every pass criterion fixed before the run but one.
    - Every pair's stamps were equal to the second.
    - Complete segments were 290 s and the last 170 s; wall − sample was 2.6–4.8 s.
    - The loops waited when under 150 s remained, all exited within 4 s of END, and no recorder was
      left.
    - The exception: the unplanned 08:02:45 JL1EDU close left two receipts with a
      ConnectionClosedError. Strictly, that fails "no error other than the induced ones". It was
      judged a receiver event, not a loop fault.
  - The outcomes matched the predictions with two differences:
    - JL1EDU's 07:50 segment went unpaired on the 140 s minimum, not on the covers rule as predicted;
    - the unplanned 08:02:45 close cut both 08:00 JL1EDU segments to 165.7 s. They paired, and the
      loops waited for 08:05 as designed.
- **Reviews.** Independent reviewers checked bash and timing, pairing against the frozen loop, and
  deployment. Their confirmed findings are fixed or disclosed above.
  - A guard against two armed waiters was added to the starter.
  - A re-arm script restarts with the registered START.
  - The status checks were corrected.
  - The cost figures and latency margin were corrected.

## Operational scripts (not protocol files)

[`ops/`](ops/) holds the wrappers used for session 4. They are not pinned by the manifest, and they
change no rule. Each session-4 wrapper runs as a saved copy in `work/cap-dec03/` (`dryrun.sh` ran from
`work/amend3-guard/candidate/ops/`).
- `switch-s4.sh`: the switch in point 3.
- `run-s4.sh`: starts the session-4 runs after 13:58, once no loop of either kind, waiter or recorder
  remains for `raw-s4`, in amendment 2's order.
- `check-s4.sh`: read-only status. It lists loops, anchors, recorders and receipt status fields, and
  prints ACT lines.
- `rearm-s4.sh`: point 4.
- `fallback-s4.sh`: point 5. It acts only with `--go` and only while a grid loop is alive.
- `dryrun.sh` with `dryrun_check.py`: a scripted version of the live dry run, tested offline only.

## Disclosures

- **Seen before registering:**
  - sessions 2 and 3: their evaluation logs (skip lines, carrier-screen figures), session 2's
    reference-check figures, and every receipt's status fields (as recorded in the addenda);
  - a design consult (`amend3-consult.md`, branch `claude/mythos-s4-alignment-consult`);
  - the simulations and the dry run above.

  No recording of any session was opened for this amendment.
- **Inherited weaknesses.** The draft considered first ended segments *at* the boundary. The consult
  showed that a loop which waited and one which did not would then stamp 4–8 s apart. Hence the guard.
- **What the change is.** It is a deviation from amendment 2's "the same four frozen `record_loop.sh`
  loops". The final report must say that session 4 was recorded with `record_loop_grid.sh`, if the
  switch was made.
