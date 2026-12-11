# Placement of a third registered block (decided 2026-12-08): 20:45 to 23:55 UTC on 2026-12-08

Why. Owner decision A2 (ANALYSIS-SPEC 4.9 items 0 and 2; owner answer "All recommended", 2026-12-06) defines a session as
the UTC date of the block start and a night as a distinct UTC date. Blocks 1 (20261206T085500Z) and 2 (20261206T204500Z)
both started on 2026-12-06, so they are one session. Condition 5 (at least 3 music programmes in at least 2 sessions,
counted per frequency) needs a block that starts on a later UTC date. The earlier planned third block on 2026-12-07
(08:55 to 14:55 UTC, `placement-block3-2026-12-07.md`) passed before this session started, with no recording made.

Decision (owner, 2026-12-08, Option A): place the replacement third block tonight on 2026-12-08 from 20:45:00Z to 23:55 UTC
(3 h 10 min, about 8.8 GB raw / about 6.5 GB FLAC), block id `20261208T204500Z`, output directory
`work/m1-blocks/20261208T204500Z`, started by

    bash examples/dec05/m1-capture/start_block.sh 20261208T204500Z 23:55 work/m1-blocks/20261208T204500Z

which writes `start_end.txt` and appends the registry line to `results/session/recorded-blocks.txt` (committed by explicit
path). Placement: the hours 20:45 to 23:55 UTC match block 2, placed by round 2 (JL1EDU 6140 share 0.43, mostly transform
words) under the time-of-day reading of the frozen scout rule (`SCOUT.md`, owner decision 2026-12-06), ending before
midnight UTC as `start_block.sh` requires. Both bands (6140 and 3205 kHz) and both sites (JL1EDU and Edogawa) are recorded
regardless. Heavy build and test runs pause while recording (owner decision A7). The owner also gave the go-ahead
(2026-12-08) to pack and push the finished block to orphan branch `data-dec08-m1-block3`.

This note records a placement decision only and enters no reported number.
