# Capture evaluation · amendment 3: grid-aligned recording for session 4 (2026-12-04)

**Registered before any session-4 recording exists.** Session 4's loops start at 10:25 UTC.
- **Registration commit.** It is the commit that adds [`MANIFEST.sha256`](MANIFEST.sha256). The
  manifest hashes this file, the two scripts, the live dry-run record, amendment 2's manifest and the
  recorder they call. They are frozen from that commit.
- **What was known.** No session of this protocol has been scored, so no test outcome was known when
  this was written.

**It changes only when the session-4 record loops cut segments.** Unchanged:
- the evaluation (`amend2/run_capture_eval2.sh` and everything it calls, as pinned by
  `amend2/MANIFEST.sha256`), with its rules, thresholds and evaluation window;
- the receivers, frequencies, session times, segment length (1,200 s) and the recorder with its options;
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
  - Edogawa: one drop on each frequency, at 01:36:58 and 01:43:20, left the two loops starting about
    6 min apart. All 8 later 6140 segments (2 h 28 min) went unpaired.
  - JL1EDU: 5 of 15 6140 segments.
  - In session 3 this cost nothing scoreable, because the KCBS carrier was absent in daytime. Session 4
    is the KST evening, when sessions 1 and 2 received the carrier.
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
   - SEGMENT_S defaults to 1,200 and must exceed 150 (MIN + GUARD). Session 4 never passes it.
   - **First segment.** The starter polls the clock every 30 s, so the four loops start together up to
     30 s after 10:25:00. Their first stamps are 1025xx with xx ≤ 31, equal across the loops, and
     the first segment runs 1,160–1,190 s to 10:44:50. Every later stamp falls on a boundary.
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
     this with preflight checks:
     - the amendment-3 files match this manifest;
     - PID 202 is the amendment-2 waiter and has launched nothing;
     - no loop exists for `raw-s4`;
     - it is before 10:15.
   - **If the switch is not done by 10:15:** the amendment-2 waiter is left to run, and session 4 is
     recorded and evaluated exactly as amendment 2 registered it.
4. **If the loops stop early,** for example because the container restarts, they are restarted as
   soon as this is noticed with the same command and the **registered START**. Amendment 2 used the
   current time instead, which would move the grid. The script starts at once when START is past, and
   no recording is looked at first.
   - [`ops/rearm-s4.sh`](ops/rearm-s4.sh) does this. It refuses while any waiter, loop or recorder
     remains, after a declared fallback, or within 10 minutes of END.
5. **Fallback.** Suppose the grid loops, judged from the process list and receipt status fields alone,
   produce no receipt within 5 minutes after 10:25 or after any boundary, while their processes are
   alive.
   - Then they are stopped, and `amend2/start_session.sh` is started with the current time as START.
   - Session 4 is evaluated on whatever files exist.
   - This is for a grid loop that runs but does not record. Loops that are not running are restarted
     under point 4 instead.
6. **When a run starts.** A session-4 run starts only after all of its `record_loop_grid.sh` and
   `record_loop.sh` processes have exited.

## What it costs, and where it pairs fewer segments than the frozen loop

- **Joint drops.** After both loops of a receiver drop together, the frozen loops restart side by side
  with full segments and stay paired. The grid loops record only to the next boundary, or wait if less
  than 150 s remain.
  - JL1EDU closes both streams about once an hour, at hh:02:3x–hh:02:5x: 02:02:35, 03:02:36 and
    04:02:38 in session 3, and 08:02:45 in the dry run below.
  - With session 4's boundaries at hh:05, each such close loses about 2.5 minutes of recording at
    JL1EDU, about 3–4% of its paired time.
  - The anchor is deliberately not moved off hh:05: the phase of the close rests on a handful of
    stamps.
- **The end of the session.** A joint drop whose restart leaves 140–149 s before END ends the grid
  loops, where the frozen loop would pair a 140–149 s tail. The last segment is 13:45:00–13:57:50
  (770 s), 10 s shorter than the frozen loop's.
- **The guard** costs 10 s per cell, about 2 minutes over the session.
- **Fragments.** A paired fragment between a joint drop and a boundary can be shorter than the frozen
  loop's segment would have been, and so less likely to hold a valid passage.
- **Simultaneous connects.** At each boundary all loops connect in the same second. If a receiver event
  in a cell's first seconds drops only the 6100 connection, `partner()` picks the broken file (stamp
  difference 0) over the retry, and the cell is lost.
- **Not new.** The nearest-stamp choice in `partner()` and its lack of a fallback are evaluation code,
  and stay as registered.
- **Latency.** Stamps stay on the boundary while connect latency plus recorder exit stays under about
  7 s. Session 3's worst case was 4.8 s. A slower connect delays only the next stamp, and the 10 s rule
  still pairs up to about 16 s.

**On balance.** The drop lists below show what a single drop costs the frozen loop. The grid loop
pairs fewer only when nearly every drop in a session hits both loops together. In development
simulations that was 0.2% of random draws, and never with session 3's real drops.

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
  `date`, `sleep` and `timeout` shimmed and a stub recorder. The frozen pairing rules were applied;
  their checker was re-read against `run_capture_eval2.sh` lines 28–65 and cross-checked by the
  registered runner on 40 raw directories. 55 cases, 0 failed assertions.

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
  - **Monte Carlo, 60 draws per receiver,** with drops at the same instants for both loops:
    - JL1EDU-like (hourly joint closes plus session 3's rate of single drops): the grid pairs +2.5
      segments on average, and never fewer.
    - Edogawa-like: +5.7, and never fewer.
- **Real clock, stub recorder.** `start_session_grid.sh` and the operational scripts were run in a
  copied tree. They covered refusals, the "waiting" line, anchors, labels and frequencies, a stand-in
  amendment-2 waiter, and the two-waiter refusal.
- **Live dry run** ([`dryrun-live.md`](dryrun-live.md)), 07:45–08:08 UTC.
  - The candidate `record_loop_grid.sh` ran with the real recorder on both receivers, at 5000 and
    10000 kHz (time-signal channels, not KCBS), with SEG 300.
  - Recorders were killed at 07:51:00 (one) and 07:58:20 (both of Edogawa's). JL1EDU also closed both
    streams on its own at 08:02:45.
  - Every outcome matched predictions written before the run. Every pair's stamps were equal to the
    second, complete segments were 290 s and the last 170 s, and wall − sample was 2.6–4.8 s. The
    loops waited when under 150 s remained, all exited within 4 s of END, and no recorder was left.
- **Reviews.** Independent reviewers checked bash and timing, pairing against the frozen loop, and
  deployment. Their confirmed findings are fixed or disclosed above.
  - A guard against two armed waiters was added to the starter.
  - A re-arm script restarts with the registered START.
  - The status checks were corrected.
  - The cost figures and latency margin were corrected.

## Operational scripts (not protocol files)

[`ops/`](ops/) holds the wrappers used for session 4. They are not pinned by the manifest, and they
change no rule. Each runs as a saved copy in `work/cap-dec03/`.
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
