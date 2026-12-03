# Dry runs of `run_capture_eval2.sh` on session 1 (development; 2026-12-03)

Session 1's evaluation is final (no evaluation). These runs only check amendment 2's chain on real
recordings, and they decide nothing.

## Registered runner (16:36 UTC)

`bash examples/dec03/capture/amend2/run_capture_eval2.sh work/cap-dec03/raw 20261203T125500Z 20261203T140300Z work/amend2-dryrun-s1d`

The same result was given by the revision before the reference check was added (`work/amend2-dryrun-s1c`).

| JL1EDU segment | worst 60 s block: dB over the median / dB over other carriers | screen |
|---|---|---|
| 20261203T125521Z (408.8 s) | 31.2 / −8.3 | skipped: the 0 Hz station within 8 dB of KCBS's carrier |
| 20261203T130215Z (1,200 s) | −11.9 / −59.5 | skipped: KCBS's carrier lost from minute 8 |
| 20261203T132221Z (1,200 s) | −5.3 / −50.0 | skipped |
| 20261203T134228Z (1,172 s) | −3.0 / −49.3 | skipped |

- **Result:** no usable segment (exit 3), so there is no evaluation.
- **The early segments.** No session-1 segment had a reference clean enough to score under amendment 2.
  In the two early segments, KCBS's line stood within a few dB of the 0 Hz station
  (`kcbs_line_re_strongest_db` −1.5 and −7.1 dB over the whole file).
- **The Edogawa path** (`... work/amend2-dryrun-s1c-edo edo`, the revision before the reference check)
  also gives no usable segment (exit 3).
  - Its server dropped the connection every few minutes, so only two of its segments reach 140 s.
    The next longest are 118 s and 90 s.
  - The screen skips both: 20261203T125532Z (31.8 / −5.7 dB) and 20261203T130615Z (−11.8 / −54.4 dB).

## Draft runner (15:33–15:36 UTC; superseded)

The draft screen was one whole-file figure, the KCBS line over the median.
- **What it did.** It kept 20261203T125521Z (35.3 dB) and 20261203T130215Z (34.6 dB) and skipped the
  later two (−3.3 and 0.6 dB).
- **Why it was wrong.** It kept 130215Z even though KCBS's carrier is absent from minute 8 of that
  recording. It also kept 125521Z, where another carrier is as strong as KCBS's.
- **What it found.** Both kept segments had 0 eligible windows, so no segment satisfied the passage
  rule.

Checks from that run that still hold:
- **`keyed_listen.py` is reproducible.** Its `keys.npz` for 20261203T130215Z is byte-identical to the
  frozen evaluation's.
- **`counter_centre.py`** gives 172.396 s for 20261203T130215Z and 46.676 s for 20261203T125521Z. These
  equal the hand computations behind section 1 of the amendment. The frozen `--centre-from` gives
  0.02 s and −0.02 s for the same segments.
  - The registered version adds the clock check. All four session-1 segments pass it: their centres
    are 46.676, 172.396, 15.976 and −0.404 s.
  - Pairing 130215Z's keyed output with 125521Z's recording fails it (exit 5), as intended.
- **Steps 3–5** (listeners, scoring, descriptive envelope figure) have not run on real data, because
  nothing was chosen. Their commands are the frozen runner's, apart from `--centre`.
  - `ref_check.py` was run on November 28's keyed output:
    - The clean reference passes: peak 0.693, primary windows 0.855 and 0.824.
    - The noise ladder passes down to peak 0.52 and fails from 0.448 (exit 8).
    - The wrong reference, session M seg01, fails (exit 8).
  - The runner's centre step maps `counter_centre.py`'s exit 5 to no evaluation, and any other
    failure (a missing keyed directory gave exit 1) to a crash.
  - The branch that tells a void alignment (exit 7) from a scorer crash was checked on November 28's
    keyed output. A mismatched reference (session M seg01) gave exit 7, and a missing file gave
    exit 1.
