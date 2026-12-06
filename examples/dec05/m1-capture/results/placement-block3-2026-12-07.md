# Placement of a third registered block (decided 2026-12-06): 08:55 to 14:55 UTC on 2026-12-07

Why. Owner decision A2 (ANALYSIS-SPEC 4.9 items 0 and 2; owner answer "All recommended", 2026-12-06) defines a session as the UTC date of the block start and a night as
a distinct UTC date. Blocks 1 (2026-12-06T08:55:00Z) and 2 (2026-12-06T20:45:00Z) both start on 2026-12-06, so they are one
session. Condition 5 (at least 3 music programmes in at least 2 sessions, counted per frequency) needs a block that starts
on a later UTC date. A statement that block 2 would be "a second night", made to the owner on 2026-12-06 before the second
placement question was answered, was wrong under A2; the owner was told and answered the corrected question.

Decision (owner, 2026-12-06, "Both: tonight, then 08:55-14:55 UTC on Dec 7"): block 2 is recorded tonight as planned
(`placement-block2-2026-12-06.md`) and a third block follows on 2026-12-07.

Block 3: START 2026-12-07T08:55:00Z, END 14:55 UTC (6 h, about 16.5 GB), block id `20261207T085500Z`, output directory
`work/m1-blocks/20261207T085500Z`, started by

    bash examples/dec05/m1-capture/start_block.sh 20261207T085500Z 14:55 work/m1-blocks/20261207T085500Z

which writes `start_end.txt` and the registry line (commit the line by explicit path). The waiter must be armed at most two
hours before the start (a `run_in_background` command is capped at two hours; the launched record loops are detached and are
not). Both bands and both sites are recorded regardless. Placement: the hours 08:55 to 14:55 UTC are those of block 1,
placed by round 3 (shares 0.99, 0.91, 0.89, 0.26), under the time-of-day reading of the scout rule that the owner chose for
block 2; under the absolute-time reading round 4 would be nearer and nothing would be placed. Nothing else about the block
changes. The pack to a data branch needs the owner's go-ahead for that night, asked at its start, naming branch and size.

This note records a placement decision only and enters no reported number.
