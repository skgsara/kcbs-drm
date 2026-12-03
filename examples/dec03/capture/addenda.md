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
