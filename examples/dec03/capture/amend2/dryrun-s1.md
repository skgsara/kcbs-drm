# Dry run of `run_capture_eval2.sh` on session 1 (development; 2026-12-03, 15:33–15:36 UTC)

Session 1's evaluation is final (no evaluation). This run only checks amendment 2's chain on real
recordings. It decides nothing.

`bash examples/dec03/capture/amend2/run_capture_eval2.sh work/cap-dec03/raw 20261203T125500Z 20261203T140300Z work/amend2-dryrun-s1 jl1edu`

| JL1EDU segment | KCBS line, dB over the median | screen | eligible windows |
|---|---|---|---|
| 20261203T125521Z (408.8 s) | 35.3 | kept | 0 |
| 20261203T130215Z (1,200 s) | 34.6 | kept | 0 |
| 20261203T132221Z (1,200 s) | −3.3 | skipped | (not decoded) |
| 20261203T134228Z (1,172 s) | 0.6 | skipped | (not decoded) |

- **Result:** no segment satisfies the passage rule, so there is no evaluation.
  - The carrier screen behaved as section 2 of the amendment predicts. It kept the two segments with
    KCBS's 6100 kHz carrier and skipped the two recorded after it disappeared at about 13:08 UTC.
- **`keyed_listen.py` is reproducible.** Its `keys.npz` for 20261203T130215Z is byte-identical to the
  frozen evaluation's.
- **`counter_centre.py`** gives 172.396 s for 20261203T130215Z and 46.676 s for 20261203T125521Z. These
  equal the hand computations behind section 1. The frozen `--centre-from` gives 0.02 s and 0.0 s for
  the same segments.
- **Steps 3–4 (listeners, scoring)** did not run, because nothing was chosen. Their commands are the
  frozen runner's, apart from `--centre`. A negative `--centre` value was checked to parse.
