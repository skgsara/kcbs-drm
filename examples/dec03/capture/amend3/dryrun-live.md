# Amendment 3 · live dry run of `record_loop_grid.sh` (2026-12-04, 07:45–08:08 UTC)

The loop run is byte-identical to the registered `record_loop_grid.sh` (sha256 `c0420a43…`). The controller script is copied at the end. Part 1 was written at 07:38 UTC, before the run; part 2 after it.

## Part 1 · predictions (written before the run)

Candidate: work/amend3-guard/candidate/examples/dec03/capture/amend3/record_loop_grid.sh (copied unchanged).
SEG 300, ANCHOR 2026-12-04T07:45:00Z, END 08:08. Frequencies 5000 and 10000 kHz (time-signal channels, not KCBS).
Loops: dry-jl1edu-5000, dry-jl1edu-10000 (JL1EDU), dry-edo-5000, dry-edo-10000 (Edogawa).
Events: 07:51:00 kill the recorder python of dry-jl1edu-5000; 07:58:20 kill both Edogawa recorders. By PID only.

Predicted stamps (all loops start on the boundary, complete segments sample_seconds = 290, last cell 170):
- JL1EDU 10000: 074500 (290), 075000 (290), 075500 (290), 080000 (290), 080500 (170).
- JL1EDU 5000: 074500 (290), 075000 (killed ~60 s), 0751:0x restart (~226, ends 07:54:50), 075500 (290), 080000 (290), 080500 (170).
- Edogawa 5000 and 10000 alike: 074500 (290), 075000 (290), 075500 (killed ~200 s), no segment between 07:58:2x and 08:00
  (dur = 87 < 140: wait), 080000 (290), 080500 (170).
Pairs by the frozen 10 s stamp/covers rules (10000 as the candidate, 5000 as the partner):
- JL1EDU: 074500 P, 075000 covers-fail (partner ended early), 075500 P, 080000 P, 080500 P.
- Edogawa: 074500 P, 075000 P, 075500 P (both cut at the same time, ends within 10 s), 080000 P, 080500 P.
Pass: post-boundary stamps on the grid and paired stamps equal within 1 s; complete segments 290 s (170 last);
wall - sample < 10 s; restart within ~5 s after the 07:51 kill; Edogawa waits after 07:58:20; no error other than the
induced ones; all loops exit by 08:08:15; no recorder left.

## Part 2 · result

Predictions: part 1 above, written at 07:38, before the run. Controller: copied below.

- **Run.** The candidate `record_loop_grid.sh` ran unchanged (sha256 c0420a43…), with the real recorder
  `scripts/record_ubersdr_iq.py`.
  - Four loops: JL1EDU and Edogawa, each on 5000 and 10000 kHz. These are time-signal channels, not
    KCBS.
  - SEG 300, ANCHOR 07:45:00, END 08:08.
  - Only receipts, stamps and file sizes were read. The WAVs were deleted unopened.
- **Induced events.**
  - 07:51:00: the recorder of dry-jl1edu-5000 was killed (PID 16788).
  - 07:58:20: both Edogawa recorders were killed (PIDs 30919, 30870).
  - The kills were made by PID, found through each loop's own child chain.
- **Unplanned event.** At 08:02:45 JL1EDU closed both streams at once ("ConnectionClosedError: no close
  frame received or sent"). This is its hourly joint close; session 3 had it at 02:02:35, 03:02:36 and
  04:02:38.

| loop | stamps (sample s) |
|---|---|
| dry-jl1edu-10000 | 074500Z (290), 075000Z (290), 075500Z (290), 080000Z (165.74, drop), 080500Z (170) |
| dry-jl1edu-5000 | 074500Z (290), 075000Z (killed, about 58 s by size), 075103Z (227), 075500Z (290), 080000Z (165.72, drop), 080500Z (170) |
| dry-edo-10000 | 074500Z (290), 075000Z (290), 075500Z (killed, about 198 s), 080000Z (290), 080500Z (170) |
| dry-edo-5000 | 074500Z (290), 075000Z (290), 075500Z (killed, about 198 s), 080000Z (290), 080500Z (170) |

**Pairing by the frozen rules.** 10000 kHz is the candidate and 5000 kHz the partner. The rules are: stamp
within 10 s, both segments at least 140 s, and the partner ending no more than 10 s before the candidate.

| receiver | 074500 | 075000 | 075500 | 080000 | 080500 |
|---|---|---|---|---|---|
| JL1EDU | pair | not paired: partner 58 s (killed) | pair | pair (joint drop, 165.7 s each) | pair |
| Edogawa | pair | pair | pair (both killed together, about 198 s each) | pair | pair |

Every pair's stamps differ by **0 s**.

**Against the consult's must-pass list (memo C.5):**

- Every post-boundary stamp is on the grid, and paired stamps differ by at most 1 s: **yes**, 0 s
  throughout.
- Complete segments have sample_seconds = stop − stamp − 10, and wall − sample under 10 s: **yes**.
  - 290 s in the full cells and 170 s in the last cell (08:05–08:08, cut by END).
  - wall − sample was 2.6–4.8 s.
- After a kill, the loop restarts within about 5 s, or waits when under 150 s remain, and is in step at
  the next boundary: **yes**.
  - dry-jl1edu-5000 restarted at 07:51:03 for 227 s, ending 07:54:50.
  - The Edogawa loops (killed at 07:58:20, about 100 s left) recorded nothing until 08:00:00.
  - After the 08:02:45 joint drop, about 130 s were left, so both JL1EDU loops waited and restarted together
    at 08:05:00.
- Receipts carry no error other than the induced ones: **yes**.
  - Killed recorders write an empty receipt, as the frozen loop would after a SIGTERM.
  - The two natural drops carry the usual ConnectionClosedError.
- All loops exit within 15 s of END and no recorder is left: **yes**. They exited at
  08:07:56–08:07:57, and 0 recorders remained.
- The frozen pairing rules give the predicted pairs: **yes**.
  - JL1EDU 075000 was predicted as covers-fail. It fails earlier, on the 140 s minimum (partner
    58 s), and is unpaired either way.
  - The 080000 joint-drop pair was not predicted, because the drop was not planned.

**The frozen loop in the same events (inferred, not run).**
- After the 07:51 kill, the frozen dry-jl1edu-5000 would have restarted at about 07:51:03 with full
  300 s segments. Its stamps would then sit about 63 s off its partner's until the 08:02:45 joint
  drop re-aligned them.
- Edogawa would have restarted both loops at about 07:58:23 and stayed paired.

## Controller (operational test script, as run)

```bash
#!/bin/bash
# Live dry run controller (operational test, not a protocol file). Kills only PIDs it started (by parent PID chain).
set -u
D=/home/user/kcbs-drm/work/amend3-dryrun
LOOP=$D/tree/examples/dec03/capture/amend3/record_loop_grid.sh
ANCHOR=$(date -u -d 2026-12-04T07:45:00Z +%s); END=08:08
log() { echo "$(date -u +%FT%TZ) $*" | tee -a $D/controller.log; }
until_t() { local t; t=$(date -u -d "$1" +%s); while [ "$(date -u +%s)" -lt "$t" ]; do sleep 1; done; }
rec_of() {  # recorder python PID under loop PID $1 (loop -> timeout -> python), empty if none
  local t; for t in $(ps -o pid= --ppid "$1"); do ps -o pid=,comm= --ppid "$t" | awk '$2 ~ /python/ {print $1}'; done
}
until_t 2026-12-04T07:45:00Z
declare -A P
for spec in "https://ubersdr.jl1edu.freeddns.org 5000000 dry-jl1edu-5000" "https://ubersdr.jl1edu.freeddns.org 10000000 dry-jl1edu-10000" \
            "https://7l4iou.tunnel.ubersdr.org 5000000 dry-edo-5000" "https://7l4iou.tunnel.ubersdr.org 10000000 dry-edo-10000"; do
  set -- $spec
  setsid nohup bash "$LOOP" "$1" "$2" "$3" "$END" "$D/out" "$ANCHOR" 300 > "$D/out/$3.loop.log" 2>&1 &
  P[$3]=$!; log "started $3 loop pid ${P[$3]}"
done
echo "${P[@]}" > $D/loop.pids
until_t 2026-12-04T07:51:00Z
r=$(rec_of "${P[dry-jl1edu-5000]}"); log "kill dry-jl1edu-5000 recorder: '$r'"; [ -n "$r" ] && kill $r
until_t 2026-12-04T07:58:20Z
r1=$(rec_of "${P[dry-edo-5000]}"); r2=$(rec_of "${P[dry-edo-10000]}"); log "kill edo recorders: '$r1' '$r2'"; [ -n "$r1$r2" ] && kill $r1 $r2
for k in "${!P[@]}"; do wait "${P[$k]}" 2>/dev/null; log "loop $k (pid ${P[$k]}) exited"; done
log "recorders left: $(for p in ${P[@]}; do rec_of $p; done | wc -w)"
log done
```
