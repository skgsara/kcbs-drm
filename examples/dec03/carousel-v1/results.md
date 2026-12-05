# Carousel-v1 check · results

[`protocol.md`](protocol.md) is immutable from the registration commit (`1ed56c8`). `run_check.sh`
refuses to run if it or any other manifest file changes. Results are recorded here.

## Arm M: session M (development evidence; ran 14:16–14:29 UTC, 2026-12-03)

`restore_sessM.py` restored six Edogawa 6140 kHz recordings of 481 s or more from `871ff9c5`. Every
part hash and PCM hash matched the receipts ([segments](results/arm-M-segments.json)). The two
shorter recordings, 239.2 s and 261.7 s, were not eligible. `run_check.sh M` then ran the solver and
v1 once per segment ([log](results/arm-M.log), [summary with per-segment rows](results/arm-M-summary.json)).

| segment | recording (UTC start, s) | received | complete | solver keys | v1 period | v1 keys | agree | conflicts | v1 new |
|---|---|---|---|---|---|---|---|---|---|
| seg01 | 11-28 20:27, 673 | 512 | 510 | 475 | **897** confirmed | 280 | 279 | 1 | 0 |
| seg02 | 11-28 20:43, 3,500 | 1,134 | 1,013 | 937 | **897** confirmed | 565 | 562 | 1 | 2 |
| seg03 | 11-28 21:42, 799 | 29 | 11 | 11 | none | 0 | 0 | 0 | 0 |
| seg04 | 11-28 21:55, 3,500 | 1,578 | 1,084 | 997 | **601** confirmed | 518 | 491 | 1 | 26 |
| seg05 | 11-28 22:54, 2,491 | 1,418 | 1,127 | 1,028 | **601** confirmed | 626 | 596 | 0 | 30 |
| seg06 | 11-28 23:40, 1,187 | 784 | 638 | 586 | **601** confirmed | 302 | 294 | 0 | 8 |
| **total** | | **5,455** | **4,383** | **4,034** | 5 of 6 | **2,291** | **2,222** | **3** | **66** |

- **The carousel period changed during session M.** It was 897 until at least 21:41 UTC (seg02's end) and 601 from
  21:55 UTC.
  - Every segment with enough data confirms one of the two periods. Every strict2/filtered control at
    P±1..3 is clean, and XOR-linking was never blocked.
  - This is the mechanism B0 reproduced on planted edits (EDIT_NOT_HANDLED, session-M signature
    REPRODUCED). It explains why session M's whole-stream run confirmed no Edogawa 6140 period. Run per
    segment, v1 works.
- **The per-group solver makes the carousel nearly redundant here.**
  - It keys **4,034 of 4,383 complete groups (92%)**. Session M's earlier pipeline keyed about 30% (1,555
    class A plus 258 class-B-only).
  - v1 adds 66 keys on groups the solver did not accept, 1.2% of received groups. None of them flags
    in the role-0 audit. The audit's wrong-key control flags 75% of rolled keys on this arm.
- **Three conflicts, all in key bytes 14–15.** These are role-1 j = 3, 4, which the role-0 audit cannot
  see. Both keys pass the role-0 audit in all three.

  | segment | counter | v1 provenance | differing bytes |
  |---|---|---|---|
  | seg01 | 43,969,880 | fill crib | 14, 15 |
  | seg02 | 43,970,478 | fill crib | 14, 15 |
  | seg04 | 43,974,168 | XOR link | 14 |

  - A fill-crib key is the pure-0xBB phase tail XOR 0xBB, which fixes all 16 bytes. So in seg01 and
    seg02 the solver's last two bytes are the likely error.
  - The solver's own margin field is 1.84 there, against 1.12 for seg04. The solver accepts on bytes
    0–11; bytes 12–15 rest on its text model alone.
  - This is not adjudicated further. Arm M decides nothing.

## Arm P: capture sessions 1 and 2 (prospective; decides) · ran 04:23–04:37 UTC, 2026-12-04

**Decision: CLOSE_B.** The per-group solver supersedes the carousel tool for coverage, and track B
stops: no v2 and no template search.

- **Run.** `run_check.sh P work/carousel-v1` ran once, after session 3's capture evaluation. That was
  later than "after session 2's evaluation", as the capture addenda record; no input or rule changed.
  - It ran under `nice -n 10`, so that an overlap with session 4's recording could not slow the
    recorders. It finished long before that.
  - Records: [log](results/arm-P.log), [eligible segments](results/arm-P-eligible.json),
    [summary with per-segment rows](results/arm-P-summary.json).
- **Eligibility.** 23 of the 444 session-1 and session-2 6140 recordings in the two windows had at
  least 481 s. Three reused the capture evaluation's solver output; the other 20 were decoded here.

| segment | session | s | solver | received | complete | solver keys | v1 period | v1 keys | agree | conflicts | v1 new |
|---|---|---|---|---|---|---|---|---|---|---|---|
| jl1edu-20261203T130215Z | s1 | 1,200 | new | 261 | 174 | 157 | **917** confirmed | 17 | 17 | 0 | 0 |
| jl1edu-20261203T132221Z | s1 | 1,200 | new | 432 | 327 | 305 | **917** confirmed | 50 | 50 | 0 | 0 |
| jl1edu-20261203T134228Z | s1 | 1,172 | new | 338 | 291 | 267 | **917** confirmed | 37 | 37 | 0 | 0 |
| jl1edu-20261203T200229Z | s2 | 1,200 | new | 126 | 96 | 83 | none | 0 | 0 | 0 | 0 |
| jl1edu-20261203T203226Z | s2 | 1,200 | new | 125 | 75 | 70 | 917, unconfirmed | 0 | 0 | 0 | 0 |
| jl1edu-20261203T205233Z | s2 | 593 | new | 31 | 17 | 17 | none | 0 | 0 | 0 | 0 |
| jl1edu-20261203T210230Z | s2 | 1,200 | new | 3 | 0 | 0 | none | 0 | 0 | 0 | 0 |
| jl1edu-20261203T212237Z | s2 | 1,200 | new | 1 | 0 | 0 | none | 0 | 0 | 0 | 0 |
| jl1edu-20261203T214243Z | s2 | 1,185 | new | 98 | 60 | 54 | none | 0 | 0 | 0 | 0 |
| jl1edu-20261203T220232Z | s2 | 1,200 | reused | 457 | 293 | 270 | **716** confirmed | 33 | 32 | 0 | 1 |
| jl1edu-20261203T222239Z | s2 | 1,200 | new | 582 | 446 | 404 | **716** confirmed | 82 | 81 | 0 | 1 |
| jl1edu-20261203T224246Z | s2 | 1,154 | new | 169 | 121 | 113 | **v1 failed twice** | | | | |
| jl1edu-20261203T230204Z | s2 | 1,200 | new | 224 | 136 | 124 | **716** confirmed | 17 | 17 | 0 | 0 |
| edo-20261203T200922Z | s2 | 1,200 | new | 540 | 343 | 322 | **917** confirmed | 86 | 82 | 0 | 4 |
| edo-20261203T203825Z | s2 | 1,176 | new | 711 | 537 | 499 | **917** confirmed | 164 | 159 | 0 | 5 |
| edo-20261203T210026Z | s2 | 1,200 | new | 15 | 4 | 4 | none | 0 | 0 | 0 | 0 |
| edo-20261203T212030Z | s2 | 1,200 | new | 200 | 112 | 104 | **1834** confirmed | 15 | 15 | 0 | 0 |
| edo-20261203T214035Z | s2 | 1,200 | new | 46 | 12 | 12 | none | 0 | 0 | 0 | 0 |
| edo-20261203T220040Z | s2 | 1,200 | reused | 580 | 373 | 341 | **716** confirmed | 52 | 52 | 0 | 0 |
| edo-20261203T222046Z | s2 | 1,200 | reused | 817 | 620 | 567 | **716** confirmed | 271 | 257 | 0 | 14 |
| edo-20261203T224051Z | s2 | 1,200 | new | 779 | 637 | 588 | **716** confirmed | 265 | 256 | 0 | 9 |
| edo-20261203T230057Z | s2 | 1,200 | new | 948 | 859 | 785 | **716** confirmed | 402 | 388 | 0 | 14 |
| edo-20261203T232103Z | s2 | 537 | new | 430 | 384 | 355 | **716** confirmed | 121 | 119 | 0 | 2 |
| **total (22 rows)** | | | | **7,744** | **5,796** | **5,328** | 14 confirmed | **1,612** | **1,562** | **0** | **50** |

For the failed segment, received, complete and solver keys come from its solver report
(`keyed-…/report.json`: groups with data, complete groups, accepted); it has no comparison row.

**The ADOPT_COMPLEMENT conditions, one by one.**

| condition | arm P | holds |
|---|---|---|
| no eligible segment failed | jl1edu-20261203T224246Z: v1 failed twice | **no** |
| at least 100 agreements and 0 conflicts | 1,562 and 0 | yes |
| every segment's controls clean | all 22 rows clean, XOR-linking never blocked | yes |
| at most 10% of v1's new keys flag in the role-0 audit | 0 of 50 (0%); the wrong-key control flags 79% | yes |
| v1's new keys at least 5% of received groups | 50 of 7,744 = **0.65%** | **no** |

- **The decision does not hinge on the failed segment.** That segment received 169 groups and the
  solver accepted 113, so v1 could have added at most 56 new keys there. Pooled, that is at most
  106 of 7,913 groups, 1.34%, still far below 5%.
- **Why it failed (descriptive; it changes nothing).** `recover_carousel_keys.py` refused the input
  before running: `…/keyed-jl1edu-20261203T224246Z/rx/transport/data_units.npz is on the exclusion
  list: sealed TEST capture nov25-2242 (*2242*)`. The retry refused identically.
  - The path-pattern guard matched "2242" inside the stamp 20261203T**2242**46Z, a December 3
    recording. Its first group counter, 44,336,157, lies outside the guard's sealed counter range
    (43,730,000–43,772,000).
  - The run did not use `--allow-sealed-input`, and nothing was rerun. A false positive of this
    guard can only make v1 fail, never feed it sealed data.

**Reading (descriptive).**
- **Carousel periods.**
  - 917 in session 1 (13:02–14:02 UTC), and in session 2 at least until 20:58 UTC.
  - Edogawa's 21:20–21:40 segment confirmed 1834 = 2 × 917.
  - 716 from 22:00 UTC.
  - Session M also changed period within the evening (897 → 601). A whole-stream run cannot lock to
    one period across such a change.
- **Coverage.** The solver keys 5,328 of 5,796 complete groups (92%), as in arm M (92%). v1 adds 50
  keys, 0.65% of received groups, with 0 conflicts and 0 flagged.
- **Arm M's three byte-14/15 conflicts did not recur here.** Arm M decides nothing, and this arm has
  none to adjudicate.
