# Soft combining across the two December-4 receivers: result

Development study, descriptive, decides nothing registered. It executes [PLAN.md](PLAN.md) as committed, with the
readings fixed before the headline in [PLAN-addendum.md](PLAN-addendum.md). Question: does combining the two
receivers' equalized MSC cells before the channel decoder add at least +10 % CRC-valid data units over the union of the
two receivers' own data units (the kill, fixed in advance)? Data: the five 6140 kHz recordings of December 4, 22:00 to
22:30 UTC, four overlapping JL1EDU x Edogawa pairs, 1,428 both-covered counters (1,714 s of airtime), 2,356 units in the
baseline union.

## Verdict

**The kill is met under the published A0 alignment (+9.7 %, interval +6.8 to +13.2 %, straddles the bar) and not met under A0+A1 (+55.7 %); A1 is an addition of this study.** "Met" means the kill condition is satisfied, that is, soft combining would be DROPPED as a coverage lever (gain below +10 %); "not met" means it survives. The A0 reading is inconclusive on its own (0.3 point below the bar, interval reaching above it), and the A0+A1 reading stands or falls with A1, whose support is listed below and is weaker than a direct check.

| Pair list | Units gained over U1 (pooled) | Ratio, 95 % block-bootstrap interval | +10 % kill |
|---|---:|---|---|
| **A0** (published alignment: rows paired through a CRC-valid packet that both receivers decoded) | 229 of 2,356 | **+9.7 %** (+6.8 % to +13.2 %) | **met** (soft combining would be dropped) on the point estimate, by 0.3 point; the interval straddles the bar, so A0 alone is inconclusive. Of the 229, 117 come from plain packet pooling and 112 from the cells: **+4.8 %** (+3.1 % to +6.8 %), clearly below. |
| **A0 + A1** (A1 = constant-offset fill between A0 anchors, evidence below) | 1,312 of 2,356 | **+55.7 %** (+40.7 % to +74.6 %) | **not met** (soft combining survives). Of the 1,312, 139 come from pooling and 1,173 from the cells: **+49.8 %** (+35.8 % to +68.2 %). |

The plan's prior ("more likely below +10 % than above") held for A0 and failed for A0 + A1. The reason is the one the
plan itself named: A0 needs a packet that **both** receivers decoded, so it excludes the rows where one receiver lost
everything, which is where cell combining helps most. A0 pairs 1,501 rows (about 35 % of the both-covered airtime at
0.4 s per row); A1 adds 2,590 rows (60 %), so A0 + A1 pairs about 95 %. Every gained unit passes its own transmitted
CRCs. Complete groups, which is what the key solver and the listener use, go from 643 to 1,182 (+83.8 %) under A0 + A1,
against 750 (+16.6 %) under A0. No coordinate carries different bytes in the two chronologies or against U1 (0
conflicts, counted on each chronology's own unit set before the union); 1,311 and 1,310 of the 1,312 gained units appear
in the JL1EDU-left and Edogawa-left runs respectively.

**What supports A1, and what does not.** A1 is added by me and labelled as such, and the pairing of an A1 row is an
inference: A0 pairs the rows that share a witnessed valid packet, A1 fills the rows between two anchors at the anchors'
constant offset.

- The leave-one-out (1,493 of 1,493) is **tautological**, not a validation: each pair has a single constant row offset
  (+1,935, -1,048, +1,968 and -1,055 rows), so predicting an anchor from its neighbours at that offset cannot miss. The
  shifted-peer controls (0 of 32,726 attempts) test the soft candidate, not the alignment.
- A1-only CRC validity: the cell candidate is a complete CRC-valid DU on **2,210 of the 2,590 A1 rows (85.3 %)**. The
  "3,700 of 4,091" quoted under "Rows, packets and data units" includes the 1,501 A0 rows (1,490 valid). The rate
  depends on the alignment (below, a wrong alignment gives 6 valid candidates in 8,182 rows) but it comes out of the
  same decoder that is being evaluated; it is not an independent check of the pairing.
- **There is no direct hard-packet check of A1**: no A1 row has a hard packet at the same ordinal at both receivers
  (0 of 2,590 per chronology; 42 of them have a valid packet at both receivers, always at different ordinals), so no
  packet that both receivers decoded confirms any A1 pair. By construction these are the rows A0 could not anchor.
- Independent evidence found by the two reviewers and now computed by the driver (`a1-evidence`,
  [results/a1-evidence.json](results/a1-evidence.json)):
  1. (phase - row index) mod 3 is constant with **0 change points in all five recordings** (rows with a valid packet 0:
     1,384 / 361 / 949 / 1,904 / 121; the phase is the DU's own byte, not a parser output), and the class difference of
     each pair equals the A0 offset mod 3 in all four pairs.
  2. 3 x counter + phase - row is **one value over all salvage provenance entries** of each recording (3,979 / 978 /
     2,033 / 5,716 / 378 entries; the phase-0 entries alone, whose counter comes from the unit's own counter packet,
     also give one value), and for each pair the two recordings' constants differ by exactly the A0 offset (+1,935,
     -1,048, +1,968, -1,055). So no row was dropped or inserted between the rows the parser could place, in either
     recording, unless a drop and an equal insertion fall between two consecutive placed rows.
  3. Tail-fill coherence (the 48 tail bytes of a complete group have exactly one text-consistent fill candidate in
     `tail_fill_audit.fill_candidates`): **38.4 % (207 of 539)** of the groups newly completed under A0 + A1, against
     **37.3 % (240 of 643)** of U1's own groups, and 0 of 539 for shuffled negative controls (phase 0 of a group with
     phases 1 and 2 of two other groups). Newly completed groups are as coherent as the receivers' own.
  4. The whole-alignment negative control (section "Whole-alignment negative control"): the A0 + A1 list with a
     random peer row or every peer row shifted by one credits 2 units (random, committed draw; 1 to 13 over 20 further
     draws, never 0) and 0 units (+1 row), against 1,312 for the true list; it yields 6 and 0 valid soft candidates
     against 7,400, and 2,802 and 3,033 refused rows against 0. A wrong alignment is rejected by the row rule and by
     the candidate CRC, but it is **not** credited exactly 0 units.

**A1 buffering latency.** A1 can fill a row only once the next anchor has arrived, because it needs both ends of the
interval. The longest gaps between consecutive anchors are 64, 156, 138 and 50 rows (p1 to p4), up to 156 x 0.4 s =
62 s (`max_anchor_gap_rows` in a1-evidence.json). So **A1 as built is an offline / archival result**. A causal variant
(carry the last anchor's constant offset forward, no look-ahead) is untested; whether that offset stays valid until the
next anchor arrives is the open question for any live use, and four pairs with one offset each cannot answer it.

What this does not say: it does not say the live path should adopt cell combining (the plan's "survives" branch needs
both receivers' cells in one place, about 142 kB/s per receiver as written by the observer, uncompressed, against 1.8 kB/s for the raw data units), and the
baseline U1 is a single-pass union (next section), so the figure is against a weak baseline. How weak matters as a
number, not a direction: if a stronger baseline already held x of the 1,312 gained units (and nothing else new), the
A0 + A1 ratio would be (1,312 - x) / (2,356 + x), which falls below +10 % only if **x >= 979** (about 75 % of the
gained units). The one stronger-receiver measurement I have, more MLC iterations on a single receiver, recovered only
11 to 12 of the 1,067 soft-gain rows (supplementary section); other reception profiles and the reacquire pass are
untested.

## What U1 is (read this before the ratios)

PLAN.md describes U1 as the union of the receivers' *full* transports (multi-profile, fade and narrow-line passes) and
U1c as a cold single-pass control. The `keyed_listen.py` reruns that exist ran `receive_drm_iq.py`'s default single
`wiener`, `mlciter=1` pass. For all five recordings the receiver's `rf/msc.bin` and the observer's `msc.bin` have the
same SHA-256, and the salvaged units are the same sets with the same bytes
([results/sanity-u1c-vs-u1.json](results/sanity-u1c-vs-u1.json)):

| Recording | units cold = full | complete groups cold = full | msc.bin SHA-256 (first 16) |
|---|---:|---:|---|
| JL1EDU 22:00:59 | 920 | 249 | `9b0e96a678ceb6cf` |
| JL1EDU 22:21:05 | 226 | 59 | `284e16e1d76bf898` |
| Edogawa 21:47:52 | 431 | 86 | `e71305daa74f7d03` |
| Edogawa 22:07:57 | 1,313 | 341 | `4a700c69e629024a` |
| Edogawa 22:28:02 | 85 | 22 | `fd646cc90809351c` |

So **every cold-pass unit is already in U1, U1c = U1 exactly**, and U1c is not an independent control: every U1c
ratio below equals the U1 ratio (`gained_over_u1c` equals `gained_over_u1` in every pair file). The cold single-pass
cells are exactly the pass that produced U1. The live default may add the `linear-time` (`mlciter=2`) and reacquire
passes (`receive_drm_iq.py --additional-profiles`, `--reacquire`); those would enlarge U1 and lower the ratio, and
whether that flips the verdict is a number, not a direction: see "What this does not say" for the flip condition. I did
not run them. One partial check is below (extra MLC iterations on a single receiver).

## Headline tables

All counts are on both-covered counters: a counter counts if both recordings' sample spans (receipt start + sample
pairs / 48,000) contain `[T(c)+2.0, T(c)+5.0]` s on the counter clock `T(c) = 1795934381.232 + (c - 44,000,000) * 1.2`. Each counter
belongs to one pair (asserted). A unit is a complete 716-byte data unit with a valid DU CRC and a coordinate assigned
by the repo's ordinary parser (`salvage_msc_packets.py`) run on the combined left-chronology MSC dump. SOFT = U1 plus
the units of the soft dumps of both chronologies (left = JL1EDU, left = Edogawa), unioned by coordinate. U2 = U1 plus
the same with plain packet pooling (`resolve_row` without the soft candidate). Intervals: 60 s blocks of the counter
clock, resampled with replacement, ratio of block sums, 2,000 resamples, seed 20261205.

### A0 only

| pair | both-covered counters (s) | U1 units | U1 groups | SOFT units | SOFT groups | units gained over U1 | gain, 95 % interval | groups gained | blocks |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| p1 JL 22:00:59 x Edo 21:47:52 | 342 (410) | 527 | 144 | 586 | 175 | 59 | +11.2 % (+5.9 % to +20.4 %) | 31 (+21.5 %) | 8 |
| p2 JL 22:00:59 x Edo 22:07:57 | 649 (779) | 1,085 | 283 | 1,214 | 340 | 129 | +11.9 % (+6.6 % to +17.9 %) | 57 (+20.1 %) | 14 |
| p3 JL 22:21:05 x Edo 22:07:57 | 341 (409) | 605 | 176 | 633 | 189 | 28 | +4.6 % (+2.0 % to +8.1 %) | 13 (+7.4 %) | 7 |
| p4 JL 22:21:05 x Edo 22:28:02 | 96 (115) | 139 | 40 | 152 | 46 | 13 | +9.4 % (+5.9 % to +28.6 %) | 6 (+15.0 %) | 2 |
| **pooled** | 1,428 (1,714) | 2,356 | 643 | 2,585 | 750 | **229** | **+9.7 % (+6.8 % to +13.2 %)** | 107 (+16.6 %) | 30 |

### A0 + A1

| pair | both-covered counters (s) | U1 units | U1 groups | SOFT units | SOFT groups | units gained over U1 | gain, 95 % interval | groups gained | blocks |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| p1 | 342 (410) | 527 | 144 | 832 | 265 | 305 | +57.9 % (+25.1 % to +117.2 %) | 121 (+84.0 %) | 8 |
| p2 | 649 (779) | 1,085 | 283 | 1,818 | 588 | 733 | +67.6 % (+44.9 % to +102.0 %) | 305 (+107.8 %) | 14 |
| p3 | 341 (409) | 605 | 176 | 808 | 263 | 203 | +33.6 % (+17.1 % to +61.2 %) | 87 (+49.4 %) | 7 |
| p4 | 96 (115) | 139 | 40 | 210 | 66 | 71 | +51.1 % (+19.5 % to +228.6 %) | 26 (+65.0 %) | 2 |
| **pooled** | 1,428 (1,714) | 2,356 | 643 | 3,668 | 1,182 | **1,312** | **+55.7 % (+40.7 % to +74.6 %)** | 539 (+83.8 %) | 30 |

p4 has two 60 s blocks, so its interval is degenerate; read it as a point estimate. Per-pair files:
`results/pair-p{1..4}-{A0,A01}.json`; pooled and everything else: `results/headline.json`.

### What the gain is made of

| pair list | gained over U1 | plain packet pooling (U2 minus U1) | cells, beyond the pool (SOFT minus U2 = "units gained over U2") | of those, bytes new to both cold dumps and the pool |
|---|---:|---:|---:|---:|
| A0, pooled | 229 | 117 (+5.0 %, +3.2 % to +7.0 %) | 112 (+4.8 %, +3.1 % to +6.8 %) | 81 (+3.4 %, +2.2 % to +5.1 %) |
| A0 + A1, pooled | 1,312 | 139 (+5.9 %, +3.8 % to +8.4 %) | 1,173 (+49.8 %, +35.8 % to +68.2 %) | 946 (+40.2 %, +28.2 % to +55.6 %) |

Per pair (A0 + A1) the cells-beyond-pool count is 274 / 648 / 189 / 62 for p1 to p4 (+52.0 %, +59.7 %, +31.2 %,
+44.6 %); under A0 it is 29 / 63 / 16 / 4. A unit outside the last column had its bytes already in a dump as a complete
CRC-valid row of one receiver and only received a counter and phase because a recovered neighbour completed a 0/1/2 run
in the parser (227 of the 1,173 under A0 + A1; the Nov-28 Yokohama chronology shows the same effect). Units whose bytes
sit at another coordinate of U1 (a displaced copy): 0. Coordinates carrying other bytes than U1 (conflicts): 0, between
receivers, between runs, and between soft and U1. The live check is `conflicts.soft_vs_u1_or_between_runs` (the union's
own conflict list); `soft_coordinate_carrying_other_bytes_than_u1` and `per_run.soft_conflicts_with_u1` are computed
from each chronology's unmerged unit set against U1 (an earlier version of the driver counted them after the union,
where U1 wins and they are 0 by construction; the values did not change). Units gained over U2 as complete groups: 475 under A0 + A1, 49 under A0.

Per chronology (pooled, A0 + A1): left = JL1EDU gains 1,311 over U1 (1,173 beyond the pool), left = Edogawa gains 1,310
(1,173 beyond the pool); under A0, 186 and 202 (96 and 97 beyond the pool). The union of the two runs adds 1 to 2 units
under A0 + A1 and 27 to 43 under A0 over either run alone.

### Rows, packets and data units of the paired rows (left = JL1EDU; the Edogawa-left run mirrors it)

A0 + A1 (rows paired = A0 anchors + A1 fill):

| pair | native rows JL / Edo | rows paired | JL packets / DUs | Edo packets / DUs | pooled packets / DUs | soft candidate packets / DUs | soft output packets / DUs |
|---|---|---:|---|---|---|---|---|
| p1 | 2,994 / 2,963 | 1,010 | 2,219 / 447 | 1,857 / 312 | 2,898 / 608 | 3,653 / 835 | 3,571 / 878 |
| p2 | 2,994 / 2,993 | 1,940 | 3,383 / 624 | 4,943 / 921 | 6,280 / 1,315 | 7,637 / 1,843 | 7,537 / 1,871 |
| p3 | 1,332 / 2,993 | 926 | 910 / 154 | 2,712 / 587 | 2,918 / 652 | 3,458 / 822 | 3,336 / 831 |
| p4 | 1,332 / 280 | 215 | 462 / 94 | 476 / 94 | 647 / 142 | 836 / 200 | 820 / 204 |

A0 only: 414 / 735 / 258 / 94 rows paired, all with a packet decoded by both receivers; soft candidate DUs 412 / 727 /
257 / 94, against pooled DUs 384 / 678 / 239 / 91 and the better receiver alone 308 / 461 / 196 / 73. Packets and DUs
here are row-level counts on the paired rows, not units with coordinates.

Of the 2,590 A1 rows per chronology, 42 have a packet decoded by both receivers, 2,011 by exactly one, 537 by neither.
The cell candidate is a complete CRC-valid DU on 3,700 of the 4,091 paired rows: 1,490 of the 1,501 A0 rows and
**2,210 of the 2,590 A1 rows (85.3 %)**. 1,067 rows per chronology end in
`soft_gain` (949 of them with a coordinate assigned by the parser); 301 of those had no valid packet at either receiver
(four soft-added packets), 167 gained three, 217 two, 382 one. 217 rows were refused as `unconfirmed_soft_packets`
(soft packets with a valid packet CRC but no valid whole-DU CRC). Skip reasons from `soft_candidates` on the headline
runs: none (every tested row was decoded; no `no_unique_native_to_soft_binding`, no geometry or hard-decision mismatch).

## Alignment

A0 is `drm_row_alignment.witnessed_pairs`: 414, 735, 258 and 94 pairs, one constant row offset in each pair (+1,935,
-1,048, +1,968, -1,055 rows, right minus left with JL1EDU left): neither receiver dropped or inserted a row inside a pair.
A1 fills the rows strictly between consecutive A0 anchors at constant offset when `i2 - i1 == j2 - j1` and extrapolates
nowhere. Validation before use, leave-one-out over interior A0 pairs (remove each, predict it from its neighbours):

| pair | A0 pairs | A1 extra row pairs | share of both-covered airtime | leave-one-out hits / predictable | intervals rejected (spans differ) |
|---|---:|---:|---:|---:|---:|
| p1 | 414 | 596 | 58.1 % | 412 / 412 | 0 |
| p2 | 735 | 1,205 | 61.9 % | 733 / 733 | 0 |
| p3 | 258 | 668 | 65.3 % | 256 / 256 | 0 |
| p4 | 94 | 121 | 42.0 % | 92 / 92 | 0 |
| pooled | 1,501 | 2,590 | 60.5 % (1,036 s of 1,714 s at 0.4 s per row) | **1,493 / 1,493 (100 %)** | 0 |

(Same figures for the Edogawa-left chronology; `results/alignment.json`.) The leave-one-out is **tautological** here:
each pair has a single constant row offset (+1,935, -1,048, +1,968, -1,055 rows), so predicting an anchor from its
neighbours at that offset cannot miss, and 1,493 of 1,493 says nothing beyond "there is one offset at the anchors". It
is not evidence about the rows between the anchors; "What supports A1, and what does not" under the Verdict and the
negative control below are. A wrong pairing cannot create a unit with false content except through a false CRC accept
(bound below); it can still move genuine packets onto a wrong row and have the parser credit a few units (negative
control below).

## Controls and false-accept arithmetic

| control (peer shifted) | attempts, A0 + A1 | candidates with a valid whole DU | rows ending in `soft_gain` | soft-gained units (bytes absent from both receivers' own transports and the hard pool) |
|---|---:|---:|---:|---:|
| block -1 | 8,182 | 0 | 0 | **0** |
| block +1 | 8,180 | 0 | 0 | **0** |
| cell -1 | 8,182 | 0 | 0 | **0** |
| cell +1 | 8,182 | 0 | 0 | **0** |

Under A0 the same four controls give 3,002 / 3,000 / 3,002 / 3,002 attempts and 0 everywhere. The two missing attempts
at block +1 are two rows, one in p2 and one in p4 (each in one chronology), whose following block has no unique native
binding (counted `no_unique_native_to_soft_binding` skips). No shifted candidate was even a
valid DU here: the Nov-28 calibration finding (a wrong block can return a displaced but valid DU) did not occur. The
control counting rule is in the addendum (item 3). Hard decisions preserved: `build_output` raises if any CRC-valid
left packet changes, in every run; it never raised.

False accepts: a soft candidate enters a row only through the packet slots it adds (at most four per row), each of which
must pass its packet CRC16, and the whole-DU CRC16 must then pass: at most **4 x 2^-32 per attempt** (four packet slots,
9.3e-10). Attempts: 8,182 (A0 + A1, both chronologies) and 3,002 (A0, a subset of the same rows), 32,726 in the A0 + A1
controls. Expected false accepts: **at most 7.6e-6 over the 8,182 headline attempts** (A0 + A1; 2.8e-6 for the 3,002 A0
attempts) and at most 3.0e-5 over the 32,726 control attempts; observed 0 in the controls. (The first version of this
page said 2^-32 per attempt and 1.9e-6; that counted one packet slot.)

## Whole-alignment negative control

Added after review (not in PLAN.md; `soft_dec04.py alignment-control`, [results/alignment-negative-control.json](results/alignment-negative-control.json)).
The A0 + A1 pair list is broken on purpose and pushed through the headline pipeline: the same pair list feeds the hard
pool and the soft path (`resolve_row`, frozen `soft_candidates`), the repo parser assigns coordinates, the dumps are
restricted to both-covered counters, united with U1 and counted over U1 exactly as the headline counts them. Modes:
`true` (positive control: must reproduce the headline and the run dumps), `random_peer` (every left row paired with a
random other peer row that has a bound soft block; fixed seed per pair and chronology) and `offset_plus1` (every peer
row + 1, for both paths). Pooled over four pairs and both chronologies:

| pair list | rows tested | valid whole-DU soft candidates (bytes in neither receiver's data) | rows refused by `resolve_row`, hard pool / soft | units credited over U1, hard pool / soft (soft, bytes in neither receiver's data) | coordinates carrying other bytes than U1, hard / soft | left-receiver units lost, hard / soft |
|---|---:|---:|---:|---:|---:|---:|
| true | 8,182 | 7,400 (2,856) | 0 / 0 | 139 / **1,312** (1,312) | 0 / 0 | 0 / 0 |
| random peer row | 8,182 | 6 (0) | 2,802 / 2,803 | 2 / 2 (1) | 6 / 6 | 6 / 6 |
| every peer row + 1 | 8,180 | 0 (0) | 3,033 / 3,035 | 0 / 0 (0) | 0 / 0 | 0 / 0 |

- The positive control holds: the true list through this code path gives 139 and 1,312 over U1, and all 16
  hard and soft dumps (four pairs, two chronologies) have the SHA-256 recorded in the run files.
- The **conflict counter trips**: a refused row is one whose status is not `hard_pool`, `soft_gain` or
  `unconfirmed_soft_packets` (random: 2,779 `independent_packet_conflict`, 23 `hard_union_du_crc_failed`, 1
  `crc_valid_wrong_header`; the true list has none). Under the random alignment the parser also loses 6 units the left
  receiver had on its own and reports 6 coordinates with other bytes than U1.
- **The credited units are not 0 under the random alignment.** The committed draw credits 2 units in the hard pool and in
  the soft path (soft adds nothing over the hard pool), 1 of them with bytes in neither receiver's data. Twenty
  further random draws (hard pool only, the soft path is not decoded there) credit 1 to 13 units (median 7), 1 to 7 of
  them with new bytes, and none credits 0; every draw refuses 2,738 to 2,859 rows. I traced the two units of the
  committed draw by hand (a throwaway script, not in the repository): one is a complete CRC-valid DU of the other
  receiver copied onto an empty row whose slot in the parser's 0/1/2 run happens to be the DU's own phase (a displaced
  copy, bytes already in a receiver's data); the other is a correct DU whose packets were spread over two left rows,
  the second of which received the missing packet because the random pick was the true partner of the first (the parser
  merges the packets of one coordinate across rows). Neither is a false CRC accept (bound 3.0e-5 over all control
  attempts). So the "0 credited units" that a reviewer's own run of this control gave for a random alignment was one
  draw (a different seed), not a property of the pipeline; the +1 shift is a single deterministic list and credits 0.
- What the control does show: a wrong alignment is told apart by 1,312 against at most 13 credited units (about 1 %), 7,400
  against 6 valid candidates, and 0 against about 2,800 refused rows; it does not show that the credit metric is
  exactly 0 under a wrong alignment, and it says nothing about individual A1 pairs (the true list's A1 rows have no
  packet at a shared ordinal, so they can neither conflict nor confirm; under the broken lists a refusal needs both
  rows of a pair to hold a valid packet at one ordinal with different bytes). It leaves the headline untouched: the headline pools only rows paired by A0 or
  A1 at the one offset that the other evidence supports. For A0 alone note that the point estimate is 7 units
  (0.3 point) below the bar; the A0 rows are witnessed pairs (0 refused rows in the A0 run), so the wrong-alignment
  floor does not enter the A0 count, but the margin is of the same size as that floor.

## Validation of the driver on November 28

On the 12:32 UTC Edogawa x Yokohama pair (`work/obs-replay-nov28`), `soft_dec04.py validate-nov28` finds the same 135
witnessed pairs as the published row map and reproduces **every** counted field of `fusion/metrics.json`: aligned,
both block shifts and both cell shifts, in the calibration (55), guard (7) and evaluation (73) cohorts
(`every_variant_equals_published_metrics_json: true`). The 73-pair evaluation: Edogawa 261 packets / 54 DUs, Yokohama
284 / 68, union 290 / 71, combined 292 / 73, 2 packets and 2 DUs added, all shifts 0. `shifted_candidates` (the one
copy of a frozen function, see below) equals `drm_diversity.soft_candidates` on it. Through the ordinary parser, the
Yokohama-left dump assigns the recovered unit to 43945691/1 as `coordinates/README.md` says and completes group
43945691 (complete groups 65, 66 pooled, 67 soft); the Edogawa-left dump leaves both soft units unassigned. A1 on
Nov-28: 63 extra row pairs, leave-one-out 133 / 133. `fusion/combine.py` rerun into a new directory gives
`metrics.json`, `proof.json`, `original-witnesses.msc.bin` and `recovered.msc.bin` byte-identical to the committed
files (`scripts/drm_diversity.py` is not modified).

## Supplementary (not in PLAN.md, not part of the kill): is it just more MLC iterations?

Same A0 + A1 rows, JL1EDU as reference, each receiver's own cells decoded again with 2 or 4 MLC iterations instead of
the trace's 1, accepted by the same `resolve_row` rule ([results/supplement-mlc-iterations.json](results/supplement-mlc-iterations.json)).
A single receiver with more iterations completes 12 (2 iterations) or 11 (4 iterations) rows, of which all are among the
1,067 rows that cell combining completes; 1,055 and 1,056 of the 1,067 are not recovered by either receiver alone. With
1 iteration the control reproduces the native bits on all 4,091 rows (0 gains). So the gain is not an MLC-iteration
artefact, at least for this decoder. It does not test other Dream reception profiles or the reacquire pass.

## Caveats

- **Baseline.** U1 is the single `wiener`, `mlciter=1` pass, identical to the cold pass (above). A multi-profile live
  receiver would hold some of the gained units already. The A0 + A1 ratio stays at or above +10 % unless a stronger
  baseline already holds at least 979 of the 1,312 gained units (flip condition under "What this does not say"); the
  only measurement I have of a stronger single receiver (more MLC iterations) recovered 11 to 12 of the 1,067 rows.
- **Cold single-pass cells.** Cells come from the published cold configuration, one pass per recording; the full
  transports in U1 are the same pass, so there is no multi-pass advantage in U1 (the reverse of what the task text assumed).
- **Both receivers are in the Tokyo area** and sampled the same transmission within a single evening (22:00 to 22:30 UTC
  on December 4). Their fades are partly common; the measured diversity gain is what that geometry gives, not what
  distant receivers would give. One evening of development data; nothing here is a registered result.
- **A1 is mine** (plan: "added here, labelled as such"). It relies on neither receiver dropping a row between anchors;
  in these four pairs a single offset holds throughout, and the evidence that it holds between the anchors is indirect
  (see "What supports A1"). A1 also needs the NEXT anchor, so it is an offline result (buffering latency below); a live
  implementation needs anchors often enough to notice a drop; the plan's A0-only reading (+9.7 %) is the safe lower bound.
- **Coordinates are assigned on one chronology** by the repo's parser; 227 of the 1,173 beyond-pool units are
  coordinate-only (bytes already present). The "bytes new" counts are the conservative reading (+40.2 %).
- **Cost of the live variant.** Cells must reach one place: `cells.bin` is 170 MB per 20 min per receiver (about
  142 kB/s, binary64 triples, uncompressed), against about 1.8 kB/s for the raw data units (716 bytes per 0.4 s frame);
  quantised cells would be much smaller but that was not tested.
- p4 is 2 blocks and 115 s: no usable interval. The A0 pooled interval (+6.8 % to +13.2 %) straddles the +10 % bar.

## Deviations from PLAN.md and additions

1. U1 = U1c exactly (above, addendum item 1); not a choice, but it changes what the same-pass control means.
2. Headline decomposition (pooling versus cells, "bytes new") is added; the PLAN-literal statistic is reported first.
3. Control units are counted only if their bytes are absent from both receivers' own transports **and** the hard-pool
   dump (addendum item 3). Row-level `soft_gain` counts are reported beside it; both are 0.
4. `drm_diversity.soft_candidates` has no cell-shift or block-shift argument, so the controls use
   `shifted_candidates` in `soft_dec04.py`, a statement-for-statement copy with those two parameters; with both zero it
   equals the frozen function in every run (asserted) and on Nov-28. The headline uses the frozen function. No frozen
   script was edited.
5. `crosscheck`: pooled counts recomputed with plain set arithmetic straight from the salvage outputs, with the
   both-covered window re-derived per unit from the receipts, equal `headline.json` exactly (`results/crosscheck.json`).
   **Scope: the aggregation arithmetic and the window logic only.** It re-reads the salvage outputs of the runs; it does
   not re-run or re-check the combine, `resolve_row`, parser or salvage pipeline that produced them (the Nov-28
   validation, the controls and the reviewers' independent reruns are what cover that). Each chronology is now compared
   with U1 and with the other chronology separately; the first version merged them with `dict.update`, so the second
   overwrote the first and a disagreement in the first could not show.
6. The supplementary MLC-iteration check is outside the plan and labelled as such.
7. No driver defect was found after the headline run, so nothing was re-run. The four pairs ran with one version of
   the run path (p4 first as a smoke test, then p1 to p3 with the same code). The "bytes new" classification and the
   second Nov-28 chronology were added to the aggregator and the validation before any pair was aggregated, and
   `crosscheck` and the supplementary check after; none of these touches a rule, a window or the combiner.
8. **Pre-registration rests on timestamps for the addendum.** `PLAN.md` was committed (e03079c4, 17:31:36) before any
   December-4 cell trace existed. `PLAN-addendum.md` was not: it was committed in a9d2c4b8 at 17:56:32, after the runs.
   That it was fixed before the headline rests on file timestamps only: the addendum's mtime is 17:46:01, the first
   December-4 soft output (`work/soft-out/p4/left-jl/A0/soft/msc.bin`) was written at 17:46:06 and the first
   `run.json` at 17:46:21. File times can be set by hand and are not a registration; treat the addendum's readings as
   the builder's account supported by those times. The driver also changed after the runs (git history of
   `soft_dec04.py`: 85847b29 before them, a9d2c4b8 and 4fc06b78 after), see item 7 for what.
9. **Revision after review (this revision).** No headline number changed (`aggregate` was re-run; every headline field
   and every `pair-*.json` field other than the ones named here is identical). Changed: (a) the two conflict
   diagnostics now compare each chronology's unmerged unit set with U1 (values unchanged, 0); (b) the false-accept
   bound is `4 x 2^-32` per attempt, so `false_accept.probability_per_attempt`, `false_accept.expected_false_accepts`
   and `controls_expected_false_accepts` in `headline.json` changed (a new `false_accept.packet_slots` field) and no
   other field did; (c) `crosscheck` compares chronologies separately and says what it covers (new fields
   `scope` and `byte_disagreements_between_chronologies`); (d) new subcommands `alignment-control` and `a1-evidence`
   with new result files (the control does NOT credit 0 units under a random alignment: 2 on the committed draw, 1 to
   13 on 20 more; see "Whole-alignment negative control"); (e) 12 new unit tests; (f) this README. `PLAN.md` and `PLAN-addendum.md` are untouched; the
   addendum's statements that more passes "could only shrink a relative soft gain" and that the false-accept
   probability is "bounded by 2^-32" are superseded here (flip condition; 4 x 2^-32) and left as written because it
   is a pre-registration text.

## Files and reproduction

| File | What |
|---|---|
| `soft_dec04.py` | the driver: `validate-nov28`, `sanity`, `run`, `aggregate`, `crosscheck`, `supplement-iterations`, `alignment-control`, `a1-evidence` |
| `test_soft_dec04.py` | 35 unit tests on synthetic data (A1 fill, windows, unit counting, ratio and bootstrap, build_output, parser round trip, shifted candidates, unmerged conflicts, crosscheck, whole-alignment control, A1 evidence) |
| `PLAN.md`, `PLAN-addendum.md` | the frozen plan; the readings fixed before the headline |
| `results/headline.json` | pooled and per-pair tables for A0 and A0 + A1, bootstrap, kill statements, controls, rows, skip reasons |
| `results/pair-p{1..4}-{A0,A01}.json` | per-pair detail including the gained coordinates |
| `results/alignment.json` | A0, A1, leave-one-out, airtime shares |
| `results/alignment-negative-control.json` | the whole-alignment negative control (random peer row, +1 row), per pair and chronology |
| `results/a1-evidence.json` | phase-mod-3, counter constants, anchor gaps, A1-row packet overlap, tail-fill coherence |
| `results/sanity-u1c-vs-u1.json`, `validation-nov28.json`, `crosscheck.json`, `supplement-mlc-iterations.json` | the checks above |

Heavy outputs (combined MSC dumps, transports) are in `work/soft-out/`, not in the repository.

```sh
py=work/venv311/bin/python; d=examples/dec05/soft-combining
$py $d/test_soft_dec04.py                      # 35 tests
$py $d/soft_dec04.py validate-nov28            # reproduces fusion/metrics.json from the replayed traces
$py $d/soft_dec04.py sanity                    # U1c versus U1
nice -n 10 $py $d/soft_dec04.py run            # four pairs, both chronologies, controls (about 10 min)
$py $d/soft_dec04.py aggregate && $py $d/soft_dec04.py crosscheck
nice -n 10 $py $d/soft_dec04.py supplement-iterations
nice -n 10 $py $d/soft_dec04.py alignment-control   # about 5 min; --only p4 writes work/soft-out/alignment-control-partial.json
$py $d/soft_dec04.py a1-evidence
```

Status of these files: everything in this folder is committed, in WIP snapshot commits whose messages say
"unreviewed" (`PLAN.md` e03079c4; driver 85847b29, ca97271e, a9d2c4b8, 4fc06b78; tests, addendum and the first results
a9d2c4b8; README and results 4fc06b78). They are committed, not reviewed as separate commits; two independent
reviewers reproduced the numbers byte for byte, and this revision is the follow-up to their findings.

Inputs: `work/soft/<name>/{msc.bin,cells.bin}` (cold single-pass observer traces, pinned Dream with
`dream-msc-observer.patch`), `work/reflabel/keyed/<name>/rx/transport/data_units.npz` (U1), receipts in
`work/dec04-pack/iq-receipts/`, decoder `work/fusion-decoder/decoder` (built from `fusion/harness.mk`).
