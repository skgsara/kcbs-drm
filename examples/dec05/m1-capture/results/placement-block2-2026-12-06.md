# Placement of a second registered block (2026-12-06)

Rule (SCOUT.md, frozen before any scout data): a registered block is placed on the hours at which at least one band at
least one site gave 30 percent or more of the possible data units in the nearest scout round; both bands and both sites
are recorded in the block regardless. Rounds are not extended or repeated to chase a result. SCOUT.md says the rounds
show "which band is open at which hour".

Erratum. The first version of this note (commit 3236c787) said round 2 gave no decodable data and that no channel
qualified anywhere. That was wrong: it rested on the Edogawa rows of round 2 only. JL1EDU 6140 kHz gave decodable data in
round 2 (table below). The numbers below are recomputed from `scout-r1.csv` to `scout-r4.csv`.

## The four rounds (development data, not registered)

Data-unit share of the possible 150 per minute, time-weighted over the segments long enough to decode:

| round (UTC start) | edo-6140 | jl1edu-6140 | edo-3205 | jl1edu-3205 |
|---|---|---|---|---|
| r1 2026-12-05 18:00 | 0.00 | 0.00 | 0.00 | 0.00 |
| r2 2026-12-05 20:40 | no decodable segment (50 s received) | **0.43** | no decodable segment (50 s received) | 0.01 |
| r3 2026-12-06 08:30 | 0.99 | 0.91 | 0.89 | 0.26 |
| r4 2026-12-06 15:45 | 0.00 | 0.00 | 0.00 | 0.00 |

In round 2 the 590.9 s of JL1EDU 6140 gave 0.222 (87 s), 0.576 (366 s) and 0.168 (138 s), and its clear mode words were
139 ACELP, 3,350 HQ and 9,171 TCX20, so the signal there is mostly transform (music-type) content. In-band power does not
track lock: JL1EDU 6140 was 1.9 to 3.7 dB in band in round 2 with share 0.43, and 10 to 12 dB in band in round 4 with no
lock; nothing was identified and nothing was listened to (SCOUT.md measures numbers only).

Round 4 (15:45:42 to 15:56 UTC) is the last of the four rounds; the scout's 40 minutes of connection are used.
`placement-block1-2026-12-06.md` says round 4 was not run; it was run on 2026-12-06 at 15:45 UTC, under the owner's answer of
2026-12-06 that covered scout rounds 3 and 4.

## Reading of "nearest scout round"

The rule does not say whether nearness is counted in absolute time or in time of day.

- **Time of day** (the reading SCOUT.md's own sentence "which band is open at which hour" suggests): the hours 08:30 to
  about 09:00 are placed by round 3, the hours around 20:40 by round 2 (JL1EDU 6140 at 0.43), and 15:45 and 18:00 are not
  placed (round 4 and round 1, both 0.00). Block 1 (08:55 to 14:55 UTC on 2026-12-06) is placed the same way under both readings.
  A second block starting at 20:45 UTC tonight is placed by round 2; it must end before midnight UTC (`start_block.sh`
  and the plan: a block never crosses midnight), so it is at most 3 h 15 min.
- **Absolute time:** for every hour from 16:05 UTC today the nearest round is round 4 (0.00), so nothing is placed tonight.
  For 08:55 UTC tomorrow round 4 (17 h earlier) is nearer than round 3 (24 h earlier), so nothing is placed then either.

Which reading governs changes what is registered, so the owner was asked (2026-12-06, about 16:05 UTC).

## Decision (owner, 2026-12-06, in answer to the question above)

The owner chose the time-of-day reading: block 2 is placed on the hours of round 2 and starts tonight. Block 2: START
2026-12-06T20:45:00Z, END 23:55 UTC (3 h 10 min, about 9 GB), block id 20261206T204500Z, output directory
`work/m1-blocks/20261206T204500Z` (gitignored), started by `start_block.sh`, which writes the block record and the registry
line. Both bands and both sites are recorded regardless. The owner also decided that the build workers are paused while
the recorders run (decision A7 in its strict form); they resume when the block has ended.

This note records a placement decision only and enters no reported number.
