# Soft combining across the two December-4 receivers: result

Development study, descriptive, decides nothing registered. It executes [PLAN.md](PLAN.md) as committed, with the
readings fixed before the headline in [PLAN-addendum.md](PLAN-addendum.md). Question: does combining the two
receivers' equalized MSC cells before the channel decoder add at least +10 % CRC-valid data units over the union of the
two receivers' own data units (the kill, fixed in advance)? Data: the five 6140 kHz recordings of December 4, 22:00 to
22:30 UTC, four overlapping JL1EDU x Edogawa pairs, 1,428 both-covered counters (1,714 s of airtime), 2,356 units in the
baseline union.

## Verdict

| Pair list | Units gained over U1 (pooled) | Ratio, 95 % block-bootstrap interval | +10 % kill |
|---|---:|---|---|
| **A0** (published alignment: rows paired through a CRC-valid packet that both receivers decoded) | 229 of 2,356 | **+9.7 %** (+6.8 % to +13.2 %) | **met on the point estimate**, by 0.3 point; the interval straddles the bar, so A0 alone is inconclusive. Of the 229, 117 come from plain packet pooling and 112 from the cells: **+4.8 %** (+3.1 % to +6.8 %), clearly below. |
| **A0 + A1** (A1 = constant-offset fill between A0 anchors, validated below) | 1,312 of 2,356 | **+55.7 %** (+40.7 % to +74.6 %) | **not met**. Of the 1,312, 139 come from pooling and 1,173 from the cells: **+49.8 %** (+35.8 % to +68.2 %). |

The plan's prior ("more likely below +10 % than above") held for A0 and failed for A0 + A1. The reason is the one the
plan itself named: A0 needs a packet that **both** receivers decoded, so it excludes the rows where one receiver lost
everything, which is where cell combining helps most. A0 pairs 1,501 rows (about 35 % of the both-covered airtime at
0.4 s per row); A1 adds 2,590 rows (60 %), so A0 + A1 pairs about 95 %. A1 is added by me and labelled as such; its pairing is validated three ways (leave-one-out 1,493 of
1,493, shifted-peer controls 0 of 32,726 attempts, 3,700 of 4,091 aligned candidates CRC-valid) and every gained unit
passes its own transmitted CRCs. Complete groups, which is what the key solver and the listener use, go from 643 to
1,182 (+83.8 %) under A0 + A1, against 750 (+16.6 %) under A0. No coordinate carries different bytes in the two
chronologies or against U1 (0 conflicts); 1,311 and 1,310 of the 1,312 gained units appear in the JL1EDU-left and
Edogawa-left runs respectively.

What this does not say: it does not say the live path should adopt cell combining (the plan's "survives" branch needs
both receivers' cells in one place, about 142 kB/s per receiver as written by the observer, uncompressed, against 1.8 kB/s for the raw data units), and the
baseline U1 is a single-pass union (next section), so the figure is against a weak baseline.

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
passes (`receive_drm_iq.py --additional-profiles`, `--reacquire`); those would enlarge U1 and can only shrink a
relative gain. I did not run them. One partial check is below (extra MLC iterations on a single receiver).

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
receivers, between runs, and between soft and U1. Units gained over U2 as complete groups: 475 under A0 + A1, 49 under A0.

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
The cell candidate is a complete CRC-valid DU on 3,700 of the 4,091 paired rows. 1,067 rows per chronology end in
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

(Same figures for the Edogawa-left chronology; `results/alignment.json`.) Because each pair has a single offset, the
leave-one-out validates a constant offset at the anchors only; the controls and the CRC validity of the aligned
candidates are the evidence for the rows between them. A wrong pairing cannot create a unit (the DU CRC would fail).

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

False accepts: a soft candidate must pass a packet CRC16 and the whole-DU CRC16, 2^-32 per attempt for one added
packet (less for more). Attempts: 8,182 (A0 + A1, both chronologies) and 3,002 (A0, a subset of the same rows), 32,726 in the A0 + A1 controls.
Expected false accepts: 1.9e-6 for the A0 + A1 headline, 7.6e-6 for its controls; observed 0 in the controls.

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
  receiver would hold more of the A1 rows and shrink the relative gain by an amount I did not measure.
- **Cold single-pass cells.** Cells come from the published cold configuration, one pass per recording; the full
  transports in U1 are the same pass, so there is no multi-pass advantage in U1 (the reverse of what the task text assumed).
- **Both receivers are in the Tokyo area** and sampled the same transmission within a single evening (22:00 to 22:30 UTC
  on December 4). Their fades are partly common; the measured diversity gain is what that geometry gives, not what
  distant receivers would give. One evening of development data; nothing here is a registered result.
- **A1 is mine** (plan: "added here, labelled as such"). It relies on neither receiver dropping a row between anchors;
  in these four pairs a single offset holds throughout. A live implementation needs anchors often enough to notice a
  drop; the plan's A0-only reading (+9.7 %) is the safe lower bound.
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
6. The supplementary MLC-iteration check is outside the plan and labelled as such.
7. No driver defect was found after the headline run, so nothing was re-run. The four pairs ran with one version of
   the run path (p4 first as a smoke test, then p1 to p3 with the same code). The "bytes new" classification and the
   second Nov-28 chronology were added to the aggregator and the validation before any pair was aggregated, and
   `crosscheck` and the supplementary check after; none of these touches a rule, a window or the combiner.

## Files and reproduction

| File | What |
|---|---|
| `soft_dec04.py` | the driver: `validate-nov28`, `sanity`, `run`, `aggregate`, `crosscheck`, `supplement-iterations` |
| `test_soft_dec04.py` | 23 unit tests on synthetic data (A1 fill, windows, unit counting, ratio and bootstrap, build_output, parser round trip, shifted candidates) |
| `PLAN.md`, `PLAN-addendum.md` | the frozen plan; the readings fixed before the headline |
| `results/headline.json` | pooled and per-pair tables for A0 and A0 + A1, bootstrap, kill statements, controls, rows, skip reasons |
| `results/pair-p{1..4}-{A0,A01}.json` | per-pair detail including the gained coordinates |
| `results/alignment.json` | A0, A1, leave-one-out, airtime shares |
| `results/sanity-u1c-vs-u1.json`, `validation-nov28.json`, `crosscheck.json`, `supplement-mlc-iterations.json` | the checks above |

Heavy outputs (combined MSC dumps, transports) are in `work/soft-out/`, not in the repository.

```sh
py=work/venv311/bin/python; d=examples/dec05/soft-combining
$py $d/test_soft_dec04.py                      # 23 tests
$py $d/soft_dec04.py validate-nov28            # reproduces fusion/metrics.json from the replayed traces
$py $d/soft_dec04.py sanity                    # U1c versus U1
nice -n 10 $py $d/soft_dec04.py run            # four pairs, both chronologies, controls (about 10 min)
$py $d/soft_dec04.py aggregate && $py $d/soft_dec04.py crosscheck
nice -n 10 $py $d/soft_dec04.py supplement-iterations
```

Inputs: `work/soft/<name>/{msc.bin,cells.bin}` (cold single-pass observer traces, pinned Dream with
`dream-msc-observer.patch`), `work/reflabel/keyed/<name>/rx/transport/data_units.npz` (U1), receipts in
`work/dec04-pack/iq-receipts/`, decoder `work/fusion-decoder/decoder` (built from `fusion/harness.mk`).
