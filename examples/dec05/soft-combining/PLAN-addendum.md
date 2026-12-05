# Addendum to PLAN.md (written 2026-12-05 before any soft-combined December-4 output was computed)

PLAN.md is untouched. This file records readings and one fact that the plan left open or got wrong, **before** the
headline was computed. What I had seen when I wrote it: the observer traces exist; the cold-pass units and their
comparison with the full-receiver transports (item 1); the number of A0 anchors per pair (414, 735, 258, 94 for p1 to
p4) and that each pair has a single constant row offset; the Nov-28 validation of the driver (all published numbers
reproduced). No combined December-4 cell was decoded and no December-4 SOFT, U2 or control number existed.

## 1. U1c is U1 (a fact, not a choice)

PLAN.md describes U1 as the union of "full" transports (multi-profile receive, fade and narrow-line passes) and U1c as
the cold single-pass control that "isolates what soft combining adds to one pass". The `keyed_listen.py` reruns that
exist (`work/reflabel/keyed/<name>/`) did not run those extra passes: `receive_drm_iq.py` ran its default single
`wiener`, `mlciter=1` pass. For all five recordings the receiver's `rx/rf/msc.bin` is **byte-identical** to the
observer's `msc.bin` (same SHA-256), and the salvaged units are identical sets with identical bytes (920, 226, 431,
1,313, 85; 0 coordinates differ; `results/sanity-u1c-vs-u1.json`). So **U1 = U1c exactly**, the same-pass control is
degenerate (its ratio equals the primary ratio), and the cold single-pass cells are exactly the pass that produced U1.
I use U1 as specified. The consequence is one-sided: the live default may also add the multi-profile and reacquire
passes (`receive_drm_iq.py --additional-profiles`, `--reacquire`), which would enlarge U1 and could only shrink a
relative soft gain; I did not run them (not in the plan).

## 2. What SOFT contains, and how I read "units gained"

SOFT = U1 ∪ (units of the ordinary-parser salvage of the soft left-chronology dump, left = JL1EDU) ∪ (the same with
left = Edogawa), restricted to both-covered counters. The dump is `resolve_row` applied to every listed pair, so it
also contains what plain packet pooling gives. The PLAN-literal primary statistic `(|SOFT| - |U1|) / |U1|` therefore
credits units that hard pooling alone produces. I compute it exactly as written and report it as **the headline**, and
beside it the decomposition that tells what the cells added:

- hard-pool gain: `U2 \ U1`, with `U2 = U1 ∪ salvage(hard-pool dumps)` (same pair list, `resolve_row` without a
  candidate);
- soft beyond the pool: `SOFT \ U2` (this is the plan's "units gained over U2");
- of those, the units whose 716 bytes are new, that is, not a complete CRC-valid row of either receiver's cold dump
  and not a complete row of the hard-pool dump. A unit outside this class had its bytes already in the dumps and only
  received a counter and phase because a neighbouring recovered unit completed a 0/1/2 run in the parser (the Nov-28
  Yokohama chronology shows this: one soft unit assigns two coordinates).

If the PLAN-literal verdict and the soft-beyond-pool verdict differ, the README states both and does not choose.

## 3. Control counting

For a shifted-peer control only the soft candidate changes; the hard pool is shift-invariant. I count a control unit
only when its bytes are absent from (a) the full and cold transports of both receivers (whole transports, not only
the both-covered counters) and (b) the hard-pool dump of the same pair list. This is PLAN's "absent from both
receivers' own transports" with the hard-pool units that exist without any soft candidate also excluded; counting
them would make the control nonzero for a reason that has nothing to do with the shift. A control dump identical to
the hard-pool dump holds no soft unit and is not parsed. I also report the row-level count (rows where `resolve_row`
returned `soft_gain`), and units with a new coordinate (not in U1, not in the hard pool).

## 4. Other readings fixed in advance

- **Attempts** (false-accept arithmetic): one attempt = one combined-cell decode whose whole-record candidate is checked
  by `resolve_row` (a tested paired row, once per chronology and pair list; the A0 list is a subset of A0+A1 and is
  counted per list, the pooled figure is the A0+A1 list's). Controls count their own decodes. Per attempt the false-accept
  probability is bounded by 2^-32 (a packet CRC16 and the unit CRC16, for one added packet; more added packets lower it).
- **Soft candidates for a control** use `shifted_candidates` in `soft_dec04.py`, which is `drm_diversity.soft_candidates`
  statement for statement except the peer lookup `ri + block_shift` and `combine(a, b, cell_shift)`. With both shifts
  zero it equals the frozen function on every list in every run (asserted in the driver; checked on Nov-28 first). The
  headline uses the frozen function itself. `scripts/drm_diversity.py` is not modified.
- **Block shift** means the observer block of native row `ri ± 1` (the Nov-28 protocol's "immediately preceding or
  following native block"); a row without a uniquely bound block is skipped and counted.
- **Both-covered** uses closed intervals, `[T(c)+2.0, T(c)+5.0]` inside `[receipt start, start + sample_pairs / rate]` of
  both recordings, and each counter belongs to one pair only (asserted).
- **A1 leave-one-out**: remove each interior A0 pair, predict its right row from the two neighbours at constant offset,
  possible only when the neighbours' spans match (the A1 rule's own condition); the hit rate is hits over predictable
  cases and the unpredictable cases are listed.
- **Rows where both receivers decoded at least one packet** is counted over the paired rows (A0 and, separately, the A1
  rows), because pairing itself needs the alignment.
- **Bootstrap**: block id `floor(T(c) / 60 s)` of the unit's counter, pooled blocks that straddle two pairs stay one
  block, ratio of block sums, 2,000 resamples, seed 20261205, 95 % percentile interval. A pair with only a few blocks
  gets a degenerate interval and is flagged as such.
- **Per-run and union**: the two chronologies are unioned by coordinate (first set wins, U1 first); a coordinate that
  carries different bytes in two sets is counted as a conflict and not credited.
