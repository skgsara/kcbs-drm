# Placement of the first registered block (2026-12-06)

Rule (SCOUT.md, frozen before any scout data): a registered block is placed on the hours at which at least one band at
least one site gave 30 percent or more of the possible data units in the nearest scout round; both bands and both sites
are recorded in the block regardless.

Scout round 3 (08:30:01 to 08:40:09 UTC, `scout-r3.csv`, development data, not registered): data-unit share of the possible
150 per minute, time-weighted over the decodable segments of the round:

| channel | share |
|---|---|
| edo-6140 | 0.99 |
| jl1edu-6140 | 0.89 |
| edo-3205 | 0.89 |
| jl1edu-3205 | 0.26 |

Three of four channels are far above 0.30 (the rule needs one). Decision: block 1 starts at 08:55:00 UTC and ends at
14:55:00 UTC (6 h, the longest block the plan allows, about 17 GB), block id 20261206T085500Z, output directory
`work/m1-blocks/20261206T085500Z` (gitignored). `start_block.sh` writes the block record and the registry line.
Scout round 4 is not run: the block records the same two receivers on the same four channels, and a scout on top of it
would double the connections to two third-party receivers; the scout used 30 of its 40 minutes. This note records a
placement decision only and enters no reported number.
