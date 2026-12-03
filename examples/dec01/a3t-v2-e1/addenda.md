# Addenda to the E1 protocol

Notes written after the freeze go here. This file is not in `MANIFEST.sha256`. Nothing here changes a decision rule.

## 1. Interruptions of the DEV run on 1 December (written 2026-12-01, about 12:45 UTC, by the registering session)

Every start below is logged in `results/dev_run.json`. Each resume followed section 4 ("Restarts"): the start was logged before any data was read, both preflights were clean, and the determinism check on the last two records was identical.

| Start (UTC) | Cause of the preceding stop | Determinism check |
|---|---|---|
| 01:30 | First start | (none) |
| 01:53 | Container restart at about 01:48; `work/` survived | identical (2 of 2) |
| 02:18 | Container restart at about 02:17; `work/` survived | identical (2 of 2) |
| 08:34 | Container reclaimed at about 06:44, while the session was idle. The driver ran under `nohup`, which the harness did not count as activity. About 1 h 50 min of run time was lost. | identical (2 of 2) |

**Operator stop at 12:35 UTC.** The session was ending, so the operator stopped the driver (pid 192, running since 08:34) with SIGTERM to its process group.
- At the stop there were 1,297 records, committed in `c54dd45`: m = 4 624/624, m = 7 514/514, m = 5 159/572, m = 6 0/544, and 6140 0/187.
- Every line parses. No record holds an error.
- To E1, this stop is the same as a container reclaim. Nothing in the protocol, scripts or plan changed.

**Operator for the rest of the run.** Section 4 names "the Claude Code session that registered E1, under the repository owner's account" as the operator, and that session ended with E1 unfinished. A later session under the same account may resume the run unchanged only with the user's confirmation, recorded here as the next entry. No decision rule depends on the operator. Interim results have printed throughout the run, as section 4 allows.

**Operator confirmation, 2026-12-03 (item 7).** Asked whether this session (`claude/confident-feynman-iuicnp`, same account) may resume E1 unchanged, the repository owner answered "Yes, resume E1". Before the resume, the session rebuilt `work/` from the pinned sources: the EVS tree at `work/ref/evs/src/c-code`; the TCX20 probe, rebuilt with gcc 13.3.0 and bit-identical at `05f429eb…`; Python 3.13.18, numpy 2.5.3, scipy 1.18.1. `examples/dec01/a3t-v2/scripts/preflight.py` reported no mismatches. In the same exchange the owner also gave the go-ahead to freeze B0 and to run B0 and a3s-fill once E1 has finished (handoff 2026-12-01, items 1–2).

**Run completed, 2026-12-03 09:21:55 UTC.** The resumed start (00:18:01, 3 workers) ended on its own. `dev_records.jsonl` has 2,441 lines, and its determinism check was identical (2 of 2). `test_e1_summarize.py` passed all 13 cases. `e1_summarize.py --name dev` then ran once and wrote `results/dev_summary.json`.
- Verdict **FAIL_M4_PASS_M7**:
  - m = 4: S4 = 29 of N4 = 624;
  - m = 5: 4 of 572;
  - m = 6: 0 of 544;
  - m = 7: 0 of 514.
- The 6140 capture's m = 4 leak count is 0 of 187 (one-sided 95% upper bound 1.6%).
- No key failures (0 of 1,103 groups) and no errors (0 of 2,254 instances).
- W4 = 79, so widening is dropped and E2 runs v2.1.
- j9 on broadcast is not allowed: the verdict is not PASS, and the whole-role truth-(b) failure rate is 27 of 627, upper bound 5.9%.
- Consequence (section 5): broadcast TCX20 commits stay exploratory. A v3 takes eligibility from the leak curve and is tested on E3.
