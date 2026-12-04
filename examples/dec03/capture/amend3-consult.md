# Amendment 3 (grid-aligned recording for session 4) · design consult (2026-12-04, about 05:30 UTC)

Consult memo only. It registers nothing and changes no frozen file. Sources read: `protocol.md`,
`addenda.md`, `amend2/amendment.md`, `amend2/start_session.sh`, `amend2/run_capture_eval2.sh`,
`record_loop.sh`, and the timing lines of `scripts/record_ubersdr_iq.py`. No recording, receipt or
receiver was touched. The simulations below use a stub recorder on a virtual clock.

## Decision

**Register amendment 3, in the guard-grid form of section B, if the tests of section C pass by
10:05 UTC. Otherwise change nothing and let the amendment-2 waiter run.**

- It is a recording-only change, made before any session-4 data exist and with no test outcome seen.
- It bounds the cost of a single-loop drop to one 20-minute cell instead of the rest of the session.
- On session 3's actual drop list (simulated) it pairs 12,052 s of Edogawa 6140 instead of 4,296 s,
  and 9,856 s of JL1EDU instead of 8,582 s.
- It costs about 3% of JL1EDU's paired time if JL1EDU's only drops are its hourly joint closes, and
  0.4% if nothing drops. That is the price, and it is small against the downside it removes.
- One change to the proposal: do not end segments *at* the boundary. End them 10 s before it and
  start every segment *on* the boundary. Then paired stamps are equal, not merely within a few
  seconds, and a loop that waited for a boundary pairs with one that did not (section B, point 3).

## A. Register or not

**Test integrity.**
- The evaluation, thresholds, windows, receivers, frequencies and run order do not change. The
  recorder, its options and the file naming do not change. Only the instants at which a loop cuts
  segments change.
- The cut instants are fixed by the clock (START + k × 1200 s). They do not depend on signal,
  content or any decode. Under the frozen loop they were also arbitrary: they followed drops and
  connect latency.
- The choice rule can pick a different segment than it would have under the frozen loop, because
  window tiling starts at group 25 of each keyed timeline and "most eligible windows" favours long
  segments. This shifts *which* passage is scored, with no direction toward pass or fail. The
  amendment raises the chance of a scored run, not the chance of a pass given a scored run.
- The motive is a failure seen in receipts and skip lines ("no 6100 partner") of a session whose
  KCBS carrier was absent. Nothing in it comes from a listener output or a score.
- It is still a deviation from amendment 2, which says sessions use "the same four frozen
  `record_loop.sh` loops". It must be registered as such: manifest, commit and push before 10:25,
  and the final report must say session 4 was recorded with the grid loop.

**Risk of new code in the last session.**
- This is the real cost. A bug loses session 4 and with it the protocol.
- It is containable: the diff from `record_loop.sh` is about ten lines, the loop can be tested
  offline in seconds on a virtual clock, and a 25-minute live dry run exercises the real recorder.
- A pre-registered fallback (section B, point 8) returns to the frozen loop if the grid loops are
  seen not to record.

**Expected benefit.** Session 3's rates were 3 drops in 3.7 h at Edogawa and 11 at JL1EDU.
- Edogawa has no joint drops, so the frozen loops never re-align after the first single drop. On
  average that loses about half the session. Session 3 lost 2 h 28 min of 3 h 40 min.
- JL1EDU closes both connections together about once an hour (20:02, 21:02, 22:02 in session 2 by
  the stamps in the addenda; 02:02:35, 03:02:36, 04:02:38 in session 3; not at 01:02). Each joint
  close re-aligns the frozen loops, so a single drop there costs up to an hour. Session 3 lost 5 of
  15 slots.
- Session 4 is the evening window in which sessions 1 and 2 showed the carrier, so pairing losses
  can now cost a scoreable segment.

**Doing nothing.** It keeps the registered text intact and adds no code risk. It accepts a
substantial chance that Edogawa is unpaired for most of the session and that JL1EDU loses about a
third of its slots. Given that the screen already rejects most segments, I would not accept that.

**Reason, as I would write it in the addenda.**

> Amendment 3 changes only when the record loops cut segments. Session 3's receipts and skip lines
> showed that after one loop of a receiver drops, `record_loop.sh` restarts it off its partner's
> schedule for the rest of the session, and the frozen 10 s stamp rule then pairs nothing (Edogawa:
> all 8 slots after 01:37; JL1EDU: 5 of 15). Session 4 is recorded with `amend3/record_loop_grid.sh`,
> which cuts every segment on a grid fixed at the session start, so a restarted loop is back in step
> at the next boundary. The evaluation, its rules and thresholds, the receivers, frequencies, windows
> and run order are unchanged. Registered before any session-4 recording exists. No session has been
> scored, so no test outcome was known. The change cannot favour a pass: cut times depend on the
> clock alone. Known cost: 10 s per 20 minutes, and a short unrecorded gap after a drop that falls
> within 150 s of a boundary.

## B. Exact spec

1. **Grid anchor.** ANCHOR = the registered START as epoch seconds (session 4: 2026-12-04T10:25:00Z).
   Boundaries are ANCHOR + k × 1200 s: 10:45, 11:05, … 13:45, and the last cell ends at END (13:58).
   - The anchor is the registered START even if the loops start late or are restarted.
   - Extrapolating JL1EDU's hourly close (about +2 s per hour) puts it near hh:02:50 in session 4,
     about 130 s before the hh:05 boundaries. That is a guess from five stamps, not a measurement.
     If it holds, both JL1EDU loops wait about 2 minutes and restart together on the boundary.
2. **Loop rule.** At the top of each pass, with `now` in whole seconds:
   - if END − now ≤ 5: exit (frozen);
   - stop = the next boundary after `now`, or END if that is earlier;
   - dur = stop − now − 10 (GUARD = 10 s);
   - if dur < 140: exit if stop is END, else sleep until stop and start the pass again;
   - otherwise record `dur` seconds, exactly as the frozen loop does, then `sleep 3` (frozen).
3. **Why the guard.** The recorder counts samples, so a segment lasts dur plus the connect latency
   (1.3–4.8 s in session 3). With the guard, a full segment finishes 5–9 s before the boundary. The
   next pass then finds dur < 140 and sleeps to the boundary. So every loop, whether it just
   finished a segment or was waiting after a drop, starts its next segment in the same second.
   - Without the guard, a continuing loop would stamp at boundary + latency + 3 s (4–8 s late) and
     a loop that waited would stamp at the boundary. That leaves 2–6 s of margin on the 10 s rule.
   - With the guard, the margin is the full 10 s, and a connect latency up to 10 s changes nothing.
     A latency of L > 10 s delays the next stamp by L − 10 s for one cell only.
4. **Stamp semantics.** Take the stamp from the same `now` used for dur
   (`date -u -d "@$now" +%Y%m%dT%H%M%SZ`), not from a second `date` call. Then for every complete
   segment stamp + `sample_seconds` = stop − 10 exactly, in both loops of a pair.
   - Partner rule: paired stamps are equal (within 1 s). No drift: a stamp never depends on an
     earlier segment.
   - Covers rule (partner end ≥ 6140 end − 10 s): equal ends when both are complete. A 6140 segment
     cut short by a drop still passes with a complete partner. A complete 6140 segment whose
     partner dropped fails, as it should.
5. **The 140 s rule and N.** N = 150 s before a boundary (140 + GUARD). A restart with less than
   that left waits for the boundary. Nothing usable is lost by waiting: a segment under 140 s can be
   neither a candidate nor a partner under the frozen rule.
   - If two loops restart on either side of the threshold, one records a sliver and one waits. The
     sliver is unpaired or under 140 s either way, and both are in step at the boundary.
6. **Last segment.** 13:45:00 to 13:57:50 (770 s). If END falls less than 150 s after a boundary,
   the last cell is not recorded. Not the case for session 4.
7. **Eval window.** Stamps run from 20261204T102500Z to 20261204T134500Z, plus restart stamps.
   All lie inside FROM 102000Z and TO 140000Z.
8. **Clauses to restate in the amendment.**
   - *Restart.* If the loops stop early, restart with the same command and the registered START
     (the script starts at once when START is past). Not "the current time as START", which would
     move the anchor. No recording is looked at first.
   - *When a run starts.* After all `record_loop_grid.sh` processes of the session have exited.
   - *Fallback.* If, from the process list and receipt status fields alone, the grid loops are not
     producing receipts within 5 minutes of 10:25 or of any boundary, stop them and start
     `amend2/start_session.sh` with the current time. Session 4 is evaluated on whatever files exist.
9. **Sketch** (tested only on the virtual clock; the `cd` needs four levels from `amend3/`):

   ```bash
   ORIGIN=$1; FREQ=$2; LABEL=$3; END=$4; OUT=$5; ANCHOR=$6; SEG=${7:-1200}
   GUARD=10; MIN=140
   cd "$(dirname "$0")/../../../.."
   end_s=$(date -u -d "today $END" +%s)
   mkdir -p "$OUT"
   while :; do
     now=$(date -u +%s)
     [ $(( end_s - now )) -le 5 ] && break
     stop=$(( ANCHOR + ((now - ANCHOR) / SEG + 1) * SEG ))
     [ "$stop" -gt "$end_s" ] && stop=$end_s
     dur=$(( stop - now - GUARD ))
     if [ "$dur" -lt "$MIN" ]; then
       [ "$stop" -ge "$end_s" ] && break
       sleep $(( stop - now )); continue
     fi
     stamp=$(date -u -d "@$now" +%Y%m%dT%H%M%SZ)
     f="$OUT/${LABEL}-${stamp}.wav"
     # recorder call, receipt redirect, empty-file removal and `sleep 3`: the frozen lines, unchanged
   done
   ```

   `start_session_grid.sh` passes `$start` (already computed as epoch seconds) as ANCHOR.

**Simulation** (stub recorder, latency 1–5 s, frozen pairing rules; paired 6140 seconds).

| scenario | receiver | frozen loop | grid loop |
|---|---|---|---|
| session 3's drop list, 00:25–04:05 | JL1EDU | 8 of 15 segments, 8,582 s | 9 of 14, 9,856 s |
| session 3's drop list | Edogawa | 4 of 12, 4,296 s | 11 of 13, 12,052 s |
| session 4, joint drops near 11:02, 12:02, 13:02 only | JL1EDU | 11 of 11, 12,720 s | 11 of 11, 12,310 s |
| session 4, no drops | either | 11 of 11, 12,720 s | 11 of 11, 12,670 s |

The frozen-loop simulation reproduces session 3's real skip list: the same seven JL1EDU segments
and the same eight Edogawa segments are lost, for the same reasons. That is the check on the stub.

**Where the grid loop pairs less than the frozen loop.**
- **Joint drops.** After both loops drop together, the frozen loops both start a full 1,200 s
  segment, still paired. The grid loops record only to the next boundary, or wait if under 150 s
  remain. For JL1EDU's hourly close that is about 2 minutes lost per hour (row 3 above), and the
  segment before the close is about 1,065 s instead of up to 1,200 s.
- **Shorter fragments.** A paired fragment between a joint drop and a boundary may be too short for
  the passage rule (two primary and two secondary windows need about 140 s of clean timeline at the
  very least). The frozen loop would have recorded 1,200 s there.
- **Guard.** 10 s per cell, about 50 s over the session.
- **Not new, and not fixed.** `partner()` takes the nearest stamp. If a partner loop makes a short
  failed start within 10 s of the 6140 stamp and leaves a non-empty WAV, that sliver can be chosen
  and the pair skipped. The frozen loop has the same weakness. Leave it: it is evaluation code.
- **A single drop** still loses the rest of its cell (6140 drop) or the whole cell (6100 drop), as
  under the frozen loop. The gain is that the loss ends at the boundary.

## C. Test plan before 10:25

Work in a copied tree and a scratch output directory. Nothing under `work/cap-dec03/` is read or
written, and `run_capture_eval2.sh` is not run.

1. **Static.** `bash -n` on both new files. `diff record_loop.sh amend3/record_loop_grid.sh` and
   `diff amend2/start_session.sh amend3/start_session_grid.sh` show only the intended lines. Both
   manifests still verify.
2. **Offline, virtual clock** (seconds to run). Shim `date`, `sleep` and `timeout` on PATH so that
   time is a counter in a file and the recorder is a stub that writes a receipt with
   `sample_seconds`. Run the real `record_loop_grid.sh` for the 6100 and 6140 loops and apply the
   frozen partner, 140 s and covers rules to the receipts. Cases:
   - session 4 with no drops: 11 pairs, stamps on the boundaries, last stamp 134500Z;
   - session 3's drop list: the table above;
   - a drop 149 s and 151 s before a boundary (wait against sliver);
   - a drop in the last cell; a loop started 29 s late; a loop restarted mid-session with the
     registered START; connect latency of 12 s;
   - the recorder failing at once ten times in a row (no fast spin: each pass sleeps 3 s).
3. **Offline, real clock.** `start_session_grid.sh` in the copied tree with a stub in place of
   `work/venv-rec/bin/python`, START two minutes ahead: check the refusal cases, the "waiting" line,
   four loops started with the right ANCHOR, labels and frequencies.
4. **Live dry run, about 25 minutes, finished by 09:45.**
   - Both receivers, two loops each, calling `record_loop_grid.sh` directly with SEG = 300.
   - Frequencies 5000 and 10000 kHz (time-signal channels; neither is a KCBS frequency). Labels
     `dry-…`, output in a scratch directory. WAVs are deleted unopened; only receipts are read.
   - ANCHOR on a round minute, END 22 minutes later, so the last cell is cut by END.
   - Cell 1: nothing. Cell 2: kill one recorder process at +60 s (single drop; kill the python
     child, not the loop). Cell 3: kill both recorders of one receiver at +200 s (both must wait).
     Cell 4: nothing. Cell 5: ends at END.
5. **Must pass before switching.**
   - Every post-boundary stamp is on the grid, and paired loops' stamps differ by at most 1 s.
   - Complete segments have `sample_seconds` = stop − stamp − 10, and wall − sample under 10 s.
   - After each kill the loop restarts within about 5 s, or waits when under 150 s remain, and is in
     step at the next boundary.
   - Receipts carry no error other than the induced ones, and timing files exist.
   - All loops exit within 15 s of END, and no recorder process is left.
   - The frozen pairing rules, applied to the dry-run receipts, give the pairs predicted in advance.
6. **Switch, between 10:05 and 10:15.** The order matters.
   - Commit and push the amendment and `amend3/MANIFEST.sha256` first.
   - Kill the amendment-2 session-4 waiter by PID and confirm that `pgrep -f start_session.sh` is
     empty. Two waiters would start eight loops writing the same file names.
   - Start the amendment-3 waiter with the same START, END and OUTDIR, and read its "waiting" line.
   - Fix the operational wrapper: `run-s3.sh` waited on `record_loop.sh` processes. A pattern for
     that name does not match `record_loop_grid.sh`, so an unchanged `run-s4.sh` could start the
     evaluation while the loops still record.
   - At 10:26 check four loops, four recorders and four receipts with the 102500Z stamp.
   - If any step of C is not done by 10:05, do not switch.

## D. What must not be bundled

- Nothing in the evaluation: the partner rule (including the nearest-stamp weakness and any
  overlap-based pairing), the 140 s minimum, the covers rule, the carrier screen, the reference
  check, the centre, the choice and passage rules, the scorer, FROM and TO.
- No change to receivers, frequencies, session times, segment length (1,200 s), recorder options,
  reconnect behaviour, or the number of sessions. No third receiver and no extra session.
- No retuning of the anchor to JL1EDU's hourly close. It would save about a minute per hour and
  rests on an extrapolation.
- No re-evaluation of sessions 2 or 3 under any new pairing.
- What does belong: the three restated clauses of B.8, the disclosure of what was seen before
  registering (sessions 2 and 3 skip lines, screen figures, session 2's reference check; receipts;
  this simulation), and the statement that the wrapper is operational.

## E. If session 4 also gives no evaluation

A fresh registration should first fix the reference, then the reception, then the pairing, each
chosen from development data before its test data exist. The dominant failure so far is not
pairing: session 2 had KCBS's 6100 kHz carrier isolated at both receivers and the programme still
did not match the DRM audio (peak 0.093), so the registration should say when the two programmes
share a feed, or name another reference, and should say so from a development session that is then
spent. It should use a receiver nearer the transmitter where the two co-channel carriers are weak,
such as a Korean KiwiSDR, after a development check of its carrier census, of DRM decode in the
narrower Kiwi IQ bandwidth, and of its timestamps against the counter clock. It should restrict
windows to the hours with carrier on development evidence (KST evening, plus the 02:00 UTC hour only
if confirmed). It should record both frequencies on one clock-fixed grid from the start and pair
segments by time overlap from the timing files rather than by stamp, cutting the reference to the
6140 span. Finally it should fix the number of sessions and the stopping rule in advance, and
report the expected yield from a recorded but unscored pilot.
