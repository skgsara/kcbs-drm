# hq-beam Q1: can j0..j3 of a hidden role's HQ frames be found exactly? (2026-12-04)

This is the Q1 measurement stage of the study planned in [../PLAN.md](../PLAN.md) (commit `03ac03d`) and built in
[../BUILD.md](../BUILD.md). It covers the beam's main arm and its two controls (N1, wrong anchors; N2, truth deleted) on
both sets, the out-of-fold commit/abstain rule of PLAN 4.7, and decision rules 7.1 and 7.2.

**Data.** Development data only:
- `work/devsets/dev0448.npz` and `dev1246.npz`, with role 1 pseudo-hidden;
- the nine synthetic music streams in `work/h3/syn`, with roles 2–3 hidden behind seeded random keys.

Nothing under `contrib/` was touched. No capture recording and no session E or November 27–28 data were read. Nothing
was downloaded, committed or pushed.

**Status.** Q2 and the extra null N3 were not run (see "Not done").

## Answer

1. **Issue #6's claim does not reproduce on our synthetic music (rule 7.1: NOT REPRODUCED).**
   - The claim: "a Stage-1 beam over j0..j3 for roles 2 and 3 reaches 90.3% exact on 186 groups, using a gate
     calibrated against wrong-anchor music".
   - With our version of that gate (G6, out of fold), the beam commits 287 of 1,082 SYN roles (26.5%).
   - Only **72 of the 287 commits are envelope-exact: 25.1%, 95% CI [20.2, 30.5]**. The upper bound is far below 0.85.
   - The label does not depend on the calibration. Rank SYN roles by margin in sample, with no threshold rule. Even
     then, at most the top 36 roles are ≥ 85% exact (the top 93 are 49.5% exact). Adding any cap on F from 0.6 to 2.0
     does not raise the 36.
   - Read as "(j0, j1) exact", the claim still fails: 217/287 = 75.6% of G6 commits.
2. **On real broadcast words (DEV, role 1 pseudo-hidden), the same G6 rule is INCONCLUSIVE.**
   - It commits 713 of 950 roles, and **605 are envelope-exact: 84.9% [82.0, 87.4]**. That is just under the 0.85 line,
     with the lower bound above 0.80.
   - This label is fragile. It turns to CONSISTENT under one reasonable reading of a point the plan left open (a role
     with no differing runner-up among the 64 finalists; see "Choices").
   - The SYN label (the headline) does not change under that reading.
3. **A wrong-anchor-calibrated gate does not control false commits when the truth is absent.**
   - Under N2 (truth's envelope class deleted), G6 commits **26.2% of SYN roles [23.6, 28.9] and 49.4% of DEV roles
     [46.1, 52.6]**. Every one of those commits is false.
   - The plan's mandatory sentence (7.2) is formally triggered only if G6 is CONSISTENT. SYN is not, so it is not
     triggered there. It is triggered on DEV under the sensitivity reading, and the finding holds on both sets. This is
     the same failure mode v4-k64 found in v3's 0.7 gate.
4. **Rule 7.2, the G-both gate (calibrated against both nulls): NOT USABLE, because SYN fails. DEV passes every
   condition.**

   | condition | SYN | DEV |
   |---|---|---|
   | committed | 66/1,082 = 6.1% (fails the 25% floor) | 327/950 = 34.4% |
   | envelope-exact among committed | 41/66 = 62.1% [49.3, 73.8] (fails) | 324/327 = 99.1% [97.3, 99.8] |
   | N1 false commits | 0.6% [0.3, 1.3] | 0/950 = 0.0% [0.0, 0.4] |
   | N2 false commits | 4.3% [3.2, 5.7] | 41/950 = 4.3% [3.1, 5.8] |

   - SYN fails exact ≥ 0.95, lower bound ≥ 0.90, and commit rate ≥ 0.25. Its null conditions pass.
   - On DEV, the dev1246 test fold alone has an N2 false-commit share of 38/346 = 11.0% [7.9, 14.8]. The pooled rule
     still holds.
5. **Why SYN and DEV differ: frames per role.**
   - Exactness rises steeply with the number of HQ frames a role has. No-gate top-1 envelope-exact:

     | searched frames | SYN | DEV |
     |---|---|---|
     | 1 | 0.6% | 1.6% |
     | 2 | 3.9% | 7.4% |
     | 3–4 | 9.6% | 30.7% |
     | 5–9 | 26.6% | 70.9% |
     | 10–15 | 67.5% | 96.4% |

   - SYN roles have 3.2 searched frames on average; 55% have 1 or 2. DEV roles have 9.0; 49% have 10–15.
   - SYN is also weaker than DEV at equal frame count. This study does not say why.
   - Almost every SYN top-1 failure is a **model error**: a wrong envelope scores at least as high as the truth's own
     score (963 of 966 wrong top-1s). A wider beam would not help; the evidence in a few HQ frames is not enough.
6. **G264 (pointer-at-264) has no power here, as the plan expected from the source.**
   - It passes 99.85% (SYN) and 99.94% (DEV) of main-arm finalists.
   - It changed the top candidate in 1 SYN role and no DEV role.
   - No result here calls it a discriminating gate.

**For the question that started this ("the music-beam work for roles 2–3 is deferred: could we do it at the same
time?").**
- It has now been run at the same time. The SYN arms are the roles-2–3 music beam, run back to back with the DEV arms
  under the one-heavy-process rule, at 0.39 CPU-h for the three SYN arms.
- The result: on synthetic music, j0..j3 of hidden roles 2–3 cannot be committed exactly at a useful rate. On real
  words with many HQ frames per role, they can.
- Either way, the music value was already measured: exact envelopes on every hidden HQ frame would close about 0.2 dB,
  3–5% of the gap. This result does not reopen the music target.

## What was run

All six arms ran through `run_arm.py`, which calls `../beam.py` unchanged; only its I/O directory is redirected (see
"Files"). They ran one at a time via `../heavy.py` (flock, `nice -n 19`, CPU logged), in PLAN 8 order, with `--check` on.
B1 = B2 = 1024 and B_final = 64 in every arm; seed 20261204.

```sh
sh examples/dec04/hq-beam/q1-exact/run_all.sh          # syn main, n1, n2; dev main, n1, n2
python3 examples/dec04/hq-beam/heavy.py --label q1-analyse -- \
    work/venv311/bin/python examples/dec04/hq-beam/q1-exact/analyse.py
python3 examples/dec04/hq-beam/q1-exact/tables.py > work/hq-beam/q1-exact/tables.md
```

**Populations.** Both equal PLAN 5.1 and BUILD's counts:
- SYN: 1,082 roles (fold A 342, fold B 740), 3,464 searched HQ frames, in 569 of the 789 groups;
- DEV: 950 roles (dev0448 604, dev1246 346), 8,569 frames.

Every role of the main arm is also in N1 and N2; the analysis asserts this.

**Run checks.** Every role passed the `--check` assertions: one-shot rescoring of all 64 finalists agrees to 1e-9, and a
kept truth is envelope-exact with S = tS[2]. The truth passes G264 in every role of every arm (SYN 1,082/1,082, DEV
950/950).

**CPU.** From `work/hq-beam/cpu.jsonl`, user + sys of each job and its children, in seconds:

| job | CPU s |
|---|---|
| smoke, 2 roles | 1.5 |
| first SYN-main launch, stopped after 17 s | 17.0 |
| SYN main | 505.3 |
| SYN N1 | 422.3 |
| SYN N2 | 490.6 |
| DEV main | 1,272.9 |
| DEV N1 | 1,128.9 |
| DEV N2 | 1,307.0 |
| analysis | 4.9 |
| **Q1 total** | **1.431 CPU-h** |

- The first SYN-main launch was stopped and relaunched detached from the shell, so that a tool time limit could not cut
  the chain. Its CPU is logged with rc −15, and its partial output was deleted.
- The study total is now **1.530 CPU-h** of the 4.0 h budget. No reduction from PLAN 8 was needed.
- The plan estimated about 0.6 h (SYN) and 1.35 h (DEV) for these arms; they took 0.39 h and 1.03 h.

## How every number is computed (`analyse.py`)

**Decision per role** (PLAN 4.7, BUILD's "Decision procedure"), from the 64 finalists in score order:
- **best**: the first finalist with `g264` true. If there is none, abstain (`no_g264`). If best's S is −∞, abstain.
- **runner-up**: the first `g264` finalist after best whose `sig` differs from best's, i.e. a different envelope on at
  least one frame.
  - If there is none among the 64, abstain (`no_runnerup`). The sensitivity reading uses Δ = +∞ instead.
  - If the runner-up's S is −∞, Δ = +∞.
- **n_a**: the role's frames with at least one anchor, under that arm's anchors. If n_a = 0, abstain (`n_a0`).
- **Δ** = (S_best − S_runner-up) / n_a.
- **F**: best's `F`. If F is null, abstain.
- **Commit** iff n_a ≥ 1, best exists, Δ ≥ τ_Δ and F ≤ τ_F.

**Thresholds, per test fold, from the other fold only.**
- Folds: DEV by capture; SYN A = {seashore, vibeace, brahms, fishin}, B = the five wjs tracks.
- **τ_F**: the 95th percentile (numpy, linear interpolation) of `truth.F` over the calibration fold's main-arm roles
  with F defined.
- **τ_Δ**: the smallest value on the grid 0, 0.25, …, 20 whose calibration-fold null share is ≤ 0.05.
  - **G6**: N1 false commits / all N1 roles. An N1 commit is false when it is not envelope-exact.
  - **G-both**: that, and N2 commits / all N2 roles. Every N2 commit is false.
- The thresholds are then applied to the test fold's main, N1 and N2 records. Every reported number is out of fold,
  pooled over both test folds.

**Definitions.**
- Envelope-exact, key-exact and near-exact are the record fields of `beam.py`:
  - **envelope-exact**: the role-level signature of the final parse (bits < 104) equals the truth's on every frame;
  - **key-exact**: all 32 bits equal the truth;
  - **near-exact**: the same class on every frame, and every band final in both parses within one index step.
- **(j0, j1) exact**: the first two key bytes equal the truth's. It is reported only to test an alternative reading
  of the claim.
- **Commit rate**: committed / all main-arm roles of the set.
- **Null false-commit rates**: false commits / all roles of the null arm (PLAN 5.3). A share of only the null roles
  with n_a ≥ 1 is also given, as a description.
- **Intervals**: two-sided Clopper–Pearson 95%. Every "95% lower/upper bound" in the rules is an end of that interval.
  No decision changes with a one-sided bound; for example, the one-sided 95% lower bound for DEV G6's 605/713 is 0.825.
- **Mean band error of committed envelopes**: the mean over committed roles of `err_db` (mean |ΔE| over bands final in
  both, in dB). Exact commits count 0.

**No-gate view** (main arm, all roles):
- **top-1**: finalist 0, before G264 and with no commit rule;
- **env-exact in final 64**: any finalist is envelope-exact;
- **truth key in final 64**: `truth.kept[2]`;
- **search error vs model error**: for a wrong top-1, whether the truth's own stage-3 score `truth.tS[2]` beats the top
  finalist's S (search error: the beam pruned a winner) or not (model error).

**Margin curve.** In sample, with no calibration and no τ_F: main-arm roles ranked by Δ. It shows the best any Δ
threshold could do. It is a description, not a decision.

**Per frame.**
- Each truth word (candidate = truth j0..j3, j4..j10 ciphertext) is parsed with `eb.parse(..., readmap=True)`.
- **Final by bit 104**: n_fin = bands.
- **Identifiable bits**: the j0..j3 bits that the parse reads.

**Independent check.** A separate script recomputed τ_F, τ_Δ and the pooled G6 and G-both counts (commits, exact, N1,
N2) from the raw JSON lines without importing `analyse.py`, and matched every number.

## Results

### Thresholds per test fold

| set | test fold | calibration fold | τ_F | G6 τ_Δ | G6 cal N1 false | G-both τ_Δ | G-both cal N1 / N2 false |
|---|---|---|---|---|---|---|---|
| SYN | A | B | 1.408 | 0.5 | 15/740 | 1 | 1/740 / 21/740 |
| SYN | B | A | 1.564 | 0.25 | 15/342 | 0.75 | 1/342 / 13/342 |
| DEV | dev0448 | dev1246 | 2.024 | 0.5 | 8/346 | 2.25 | 1/346 / 17/346 |
| DEV | dev1246 | dev0448 | 1.349 | 0 | 21/604 | 1.5 | 0/604 / 16/604 |

**N1 is a weak null under its planned definition.**
- Its false-commit share is counted over all roles. But many N1 roles have no anchor at all at the partner group's
  slots, and abstain automatically: SYN 620/1,082, DEV 448/950.
- So G6's τ_Δ is small: 0.25–0.5, and **0 for DEV's dev1246 test fold**. With τ_Δ = 0, a role commits whenever its fit
  passes τ_F.
- Among N1 roles that do have an anchor, G6's out-of-fold N1 false-commit share is SYN 69/462 = 14.9% and DEV 22/502 =
  4.4%.

### G6 (issue #6 style), out of fold

| set | committed | env-exact among committed | false among committed (upper) | key-exact | near-exact | (j0,j1) exact | band err (dB) | N1 false / roles | N2 false / roles |
|---|---|---|---|---|---|---|---|---|---|
| SYN | 287/1,082 = 26.5% [23.9, 29.3] | 72/287 = 25.1% [20.2, 30.5] | 74.9% (≤ 79.8%) | 72/287 | 115/287 | 217/287 | 1.44 | 69/1,082 = 6.4% [5.0, 8.0] | 283/1,082 = 26.2% [23.6, 28.9] |
| DEV | 713/950 = 75.1% [72.2, 77.8] | 605/713 = 84.9% [82.0, 87.4] | 15.1% (≤ 18.0%) | 604/713 | 634/713 | 686/713 | 0.23 | 22/950 = 2.3% [1.5, 3.5] | 469/950 = 49.4% [46.1, 52.6] |

Per test fold:

| set | test fold | τ_Δ | committed | env-exact | N1 false | N2 false |
|---|---|---|---|---|---|---|
| SYN | A | 0.5 | 34/342 | 9/34 | 2/342 | 33/342 |
| SYN | B | 0.25 | 253/740 | 63/253 | 67/740 | 250/740 |
| DEV | dev0448 | 0.5 | 444/604 | 420/444 (94.6%) | 12/604 | 210/604 |
| DEV | dev1246 | 0 | 269/346 | 185/269 (68.8%) | 10/346 | 259/346 |

By searched frames (committed / roles; env-exact / committed):

| set | 1 | 2 | 3–4 | 5–9 | 10–15 |
|---|---|---|---|---|---|
| SYN | 51/339; 0/51 | 60/254; 6/60 | 63/250; 10/63 | 88/199; 36/88 | 25/40; 20/25 |
| DEV | 23/62; 1/23 | 25/54; 3/25 | 56/114; 28/56 | 172/251; 142/172 | 437/469; 431/437 |

**Groups.** SYN commits fall in 234 groups; all of a group's commits are exact in 45 of them (19.2%). On DEV, each role
is its own group (role 1 only): 605/713.

### G-both (calibrated on N1 and N2), out of fold

| set | committed | env-exact among committed | false among committed (upper) | key-exact | near-exact | (j0,j1) exact | band err (dB) | N1 false / roles | N2 false / roles |
|---|---|---|---|---|---|---|---|---|---|
| SYN | 66/1,082 = 6.1% [4.7, 7.7] | 41/66 = 62.1% [49.3, 73.8] | 37.9% (≤ 50.7%) | 41/66 | 51/66 | 63/66 | 0.45 | 7/1,082 = 0.6% [0.3, 1.3] | 47/1,082 = 4.3% [3.2, 5.7] |
| DEV | 327/950 = 34.4% [31.4, 37.5] | 324/327 = 99.1% [97.3, 99.8] | 0.9% (≤ 2.7%) | 324/327 | 324/327 | 326/327 | 0.02 | 0/950 = 0.0% [0.0, 0.4] | 41/950 = 4.3% [3.1, 5.8] |

Per test fold:

| set | test fold | τ_Δ | committed | env-exact | N1 false | N2 false |
|---|---|---|---|---|---|---|
| SYN | A | 1 | 8/342 | 5/8 | 0/342 | 4/342 |
| SYN | B | 0.75 | 58/740 | 36/58 | 7/740 | 43/740 |
| DEV | dev0448 | 2.25 | 198/604 | 197/198 | 0/604 | 3/604 |
| DEV | dev1246 | 1.5 | 129/346 | 127/129 | 0/346 | 38/346 = 11.0% [7.9, 14.8] |

By searched frames (committed / roles; env-exact / committed):

| set | 1 | 2 | 3–4 | 5–9 | 10–15 |
|---|---|---|---|---|---|
| SYN | 2/339; 0/2 | 5/254; 2/5 | 11/250; 3/11 | 33/199; 22/33 | 15/40; 14/15 |
| DEV | 0/62; – | 1/54; 1/1 | 12/114; 10/12 | 61/251; 61/61 | 253/469; 252/253 |

**Calibration transfer.** The N2 null transfers between DEV captures only roughly. dev0448's threshold gives dev1246 an
N2 share of 11.0%, against 16/604 = 2.6% in calibration.

### Decision rules

| rule | set | result | condition values |
|---|---|---|---|
| 7.1 (G6) headline | SYN | **NOT REPRODUCED** | 287 committed (≥ 93); exact 0.251 [0.202, 0.305]; upper bound < 0.85 |
| 7.1 (G6) real-word check | DEV | **INCONCLUSIVE** | 713 committed; exact 0.8485 (< 0.85); lower bound 0.820 (≥ 0.80); upper bound 0.874 (≥ 0.85) |
| 7.2 (G-both) | SYN | fails | exact 0.621 < 0.95; lower bound 0.493 < 0.90; commit rate 0.061 < 0.25. N1/N2 conditions pass |
| 7.2 (G-both) | DEV | passes all | N1 0.000 (upper bound 0.004); N2 0.043 (upper bound 0.058); exact 0.991 (lower bound 0.973); commit rate 0.344 |
| 7.2 overall | both | **NOT USABLE** | SYN fails |
| 7.2 sentence: G6 consistent with N2 > 0.10 | | not formally triggered | SYN G6 is not CONSISTENT. G6 N2 is 0.262 (SYN) and 0.494 (DEV), and the finding is stated in the Answer anyway |

**Sensitivity: a role with no differing runner-up among the 64 finalists gets Δ = +∞ instead of abstaining.**
- This affects few main-arm roles: SYN 7 (all 1-frame), DEV 1. It affects more N1 roles (SYN 11, DEV 29), which moves
  some calibrated thresholds.

| set | gate | committed | exact | N1 false | N2 false | label |
|---|---|---|---|---|---|---|
| SYN | G6 | 151 | 59 (39.1% [31.2, 47.3]) | 31/1,082 | 134/1,082 | NOT REPRODUCED (unchanged) |
| DEV | G6 | 683 | 591 (86.5% [83.7, 89.0]) | 24/950 | 381/950 = 40.1% | CONSISTENT |
| SYN | G-both | 73 | 41 | 14 | 54 (5.0%) | still fails 7.2 (exact, commit rate) |
| DEV | G-both | 328 | 325 | 7 | 42 (4.4%) | passes all |

- The 7.2 label is unchanged (NOT USABLE).
- Under this reading, DEV is CONSISTENT with an N2 false-commit rate of 0.40. So the plan's sentence applies on DEV: a
  gate calibrated against wrong-anchor music does not control false commits when the truth is absent.

**Sensitivity, DEV-calibrated thresholds applied to SYN** (PLAN 4.7; thresholds from all DEV roles; not a decision):
- G6: 348 committed, 79 exact (22.7% [18.4, 27.5]), N1 83, N2 346.
- G-both: 12 committed, 10 exact (83.3% [51.6, 97.9]), N1 0, N2 4.

### No gate (main arm)

| set | stratum | roles | top-1 env-exact | top-1 near-exact | top-1 (j0,j1) exact | env-exact in final 64 | truth key in final 64 | wrong top-1: search / model error |
|---|---|---|---|---|---|---|---|---|
| SYN | all | 1,082 | 116 = 10.7% | 24.5% | 57.4% | 43.0% | 42.9% | 3 / 963 |
| SYN | 1 frame | 339 | 2 = 0.6% | 4.7% | 12.7% | 5.0% | 4.7% | 2 / 335 |
| SYN | 2 | 254 | 10 = 3.9% | 17.3% | 57.5% | 30.3% | 30.3% | 1 / 243 |
| SYN | 3–4 | 250 | 24 = 9.6% | 28.8% | 80.0% | 60.4% | 60.4% | 0 / 226 |
| SYN | 5–9 | 199 | 53 = 26.6% | 48.2% | 96.5% | 90.5% | 90.5% | 0 / 146 |
| SYN | 10–15 | 40 | 27 = 67.5% | 92.5% | 100% | 100% | 100% | 0 / 13 |
| DEV | all | 950 | 670 = 70.5% | 78.0% | 90.4% | 88.4% | 88.2% | 1 / 279 |
| DEV | 1 frame | 62 | 1 = 1.6% | 8.1% | 14.5% | 8.1% | 6.5% | 0 / 61 |
| DEV | 2 | 54 | 4 = 7.4% | 44.4% | 64.8% | 51.9% | 51.9% | 1 / 49 |
| DEV | 3–4 | 114 | 35 = 30.7% | 52.6% | 83.3% | 81.6% | 81.6% | 0 / 79 |
| DEV | 5–9 | 251 | 178 = 70.9% | 77.3% | 100% | 98.0% | 97.6% | 0 / 73 |
| DEV | 10–15 | 469 | 452 = 96.4% | 97.7% | 100% | 99.8% | 99.8% | 0 / 17 |

- The n_a breakdown is in `work/hq-beam/q1-exact/tables.md`. It tracks the frame breakdown closely. Roles with n_a = 0
  (SYN 37, DEV 9) are never exact.
- **Truth rank after each stage** (rank 1 / within 64 / within 1024 / cut earlier):

  | set | stage 1 | stage 2 | stage 3 |
  |---|---|---|---|
  | SYN | 366 / 813 / 1,010 / 0 | 350 / 680 / 856 / 72 | 115 / 464 / 635 / 226 |
  | DEV | 763 / 893 / 936 / 0 | 775 / 878 / 912 / 14 | 668 / 838 / 877 / 38 |

  Median rank of the truth among scored candidates at stage 3: SYN 46, DEV 1.

**Margin curve** (in sample; the best any Δ threshold could do). For SYN, the 36 was also rechecked with an extra
cap on best's F at 0.6, 0.7, …, 1.6 and 2.0. No cap gives more than 36 roles at ≥ 85% exact, or more than 49.5% exact
among the top 93.



| set | top 25 exact | top 50 | top 93 | top 186 | largest M with ≥ 85% exact |
|---|---|---|---|---|---|
| SYN | 22 (88%) | 35 (70%) | 46 (49.5%) | 63 (33.9%) | 36 |
| DEV | 25 (100%) | 50 (100%) | 93 (100%) | 186 (100%) | 743 |

### G264 on the finalists

| set | arm | finalists passing | roles whose top-1 fails | roles with no finalist passing | failure reasons |
|---|---|---|---|---|---|
| SYN | main | 99.85% of 69,248 | 1 | 0 | range only (102) |
| SYN | N1 | 94.41% | 55 | 2 | range only (3,870) |
| SYN | N2 | 99.85% | 1 | 0 | range only (102) |
| DEV | main | 99.94% of 60,800 | 0 | 0 | range only (39) |
| DEV | N1 | 73.47% | 261 | 100 | range only (16,129) |
| DEV | N2 | 99.94% | 0 | 0 | range only (39) |

- Wrong-envelope finalists pass at the same rate as all finalists.
- G264 acts only where wrong anchors have already pushed candidates toward out-of-range bands.

### Per frame

| set | truth envelope final by bit 104 | identifiable j0..j3 bits per frame | per role, union over frames |
|---|---|---|---|
| SYN | 3,114/3,464 = 89.9% | 31.85 of 32 | 31.99 |
| DEV | 7,218/8,569 = 84.2% | 31.91 of 32 | 31.99 |

Almost every key bit is read by some parse. So the exactness gap is not about unidentifiable bits: it is about
discrimination.

Truth F (main arm), 5th/50th/95th percentiles: SYN 0.713 / 1.017 / 1.429; DEV 0.686 / 0.987 / 1.622.

## Comparison with issue #6's 90.3% on 186 groups

- **Like for like** (roles 2–3, synthetic music, a gate calibrated on wrong anchors): 25.1% envelope-exact among 287
  committed roles, in 234 groups. On a group basis, all commits are exact in 19.2% of groups.
- **Most favourable readings.**
  - (j0, j1) exact: 75.6%.
  - Any in-sample threshold: at most 36 roles at ≥ 85%.
  - Only SYN roles with 10–15 HQ frames come close: 20/25 = 80% exact among G6 commits, 27/40 = 67.5% no-gate.
- **On DEV**, role-1 HQ frames of real broadcasts with many frames per role, the same family of method gives figures
  near the claim: G6 84.9%, no-gate 70.5%, and 96.4% at 10–15 frames.
  - One possible reading: the claim was measured on roles with many HQ frames.
  - Its denominator ("186 groups") and its definition of "exact" are unknown, so this cannot be checked.
  - DEV is role 1 with role-0 anchors, not roles 2–3, and it is not music.
- **What this measures.** It is our implementation of the method family: the PLAN 4.3 score and the 4.4 beam. It is not
  issue #6's code. A different score could do better on SYN. Our SYN failures are model errors, not beam losses (963 of
  966).

## Choices the plan left open, and deviations

1. **Output location.** `run_arm.py` sets `beam.WORK` to `work/hq-beam/q1-exact`, which holds symlinks to
   `../data-dev.pkl`, `../data-syn.pkl` and `../build-gate.json`, so the runs land in `work/hq-beam/q1-exact/runs/`.
   - `beam.py`, the library, the gate binary and its hash check are unchanged. Every run's `.meta.json` records
     `lib_sha256` 4fac39e1… and `gate` d52c6e85….
   - Before the runs, the build files' hashes were checked against BUILD.md, and all matched.
2. **No differing runner-up among the 64 finalists → abstain.** The plan defines the runner-up but not its absence.
   Sensitivity: Δ = +∞. The DEV 7.1 label depends on this choice (INCONCLUSIVE vs CONSISTENT); the SYN headline and
   7.2 do not.
3. **−∞ handling.** best at −∞ → abstain; runner-up at −∞ → Δ = +∞; F null → abstain (as BUILD.md asked).
4. **Intervals** are two-sided Clopper–Pearson 95%, and their ends serve as the "95% bounds". **τ_F** is numpy's linear
   percentile.
5. **Null shares** use all roles of the arm as the denominator (PLAN 5.3). Because many N1 roles have no anchors, this
   makes G6 lenient. The share among anchored roles is given as a description.
6. **Extra descriptive quantities not in the plan.**
   - (j0, j1) exact, for the alternative reading of the claim;
   - the search vs model error split;
   - the in-sample margin curve;
   - group-level SYN commits.

   None enters a decision.
7. **N3 was not run** (see below).
8. **Build decisions** (TRANSIENT words in the gate, header LLRs, nuisance handling, σ fits, anchors, F and near-exact
   definitions) are BUILD.md's and were not changed here.

## Not done

- **N3, the random-mask null** (PLAN 5.2, "extra"; the first arm dropped under budget pressure; ordered after Q2 in
  PLAN 8).
  - It enters no decision rule, and it was left out of this Q1 step so that the heavy lock and budget stay free for Q2.
    About 0.3 CPU-h is projected.
  - `analyse.py` reports N3 false commits automatically if `runs/{syn,dev}-n3.jsonl` exist:

    ```sh
    H=examples/dec04/hq-beam; PY=work/venv311/bin/python
    python3 $H/heavy.py --label q1-syn-n3 -- $PY $H/q1-exact/run_arm.py --set syn --arm n3 --subsample 400 --check
    python3 $H/heavy.py --label q1-dev-n3 -- $PY $H/q1-exact/run_arm.py --set dev --arm n3 --subsample 400 --check
    ```

- **Q2** is a separate step. It needs the Q1 DEV main beam's best per role (PLAN 6.3, S*). That is in
  `work/hq-beam/q1-exact/runs/dev-main.jsonl`, field `cands[0]`, with `S` and `key`.

## Files

Code (`examples/dec04/hq-beam/q1-exact/`), SHA-256:

| file | role | SHA-256 |
|---|---|---|
| `run_arm.py` | runs `beam.main()` unchanged, with I/O in `work/hq-beam/q1-exact` | `4c59d04fee1503776a9eed7f2a33f69ef53fff646d1a7af18568a71cc3dbb6f0` |
| `run_all.sh` | the six arms in order through `heavy.py` | `07cf1300879001bdcdd8f6b6518362af187efcf8c29bc628b1fe2d98b9adfff2` |
| `analyse.py` | commit/abstain, thresholds, rules, no-gate view, G264, per frame → `results.json` | `1b5ab7e292f7fdfcfdecae9a9899077940fe02530527fd02102db41b2a76d2d0` |
| `tables.py` | Markdown tables from `results.json` | `b9cae53d3281e8ea604611b66abf7a282189f4f620cbb9501067423e5b36f807` |
| `results.json` | copy of `work/hq-beam/q1-exact/results.json` | `77beed6fcdbb117da68cc1f446490853c06740af00ee8c92e2bb88eca1d93f9e` |

Outputs (`work/hq-beam/q1-exact/`, not committed):
- `runs/{syn,dev}-{main,n1,n2}.jsonl`, one line per role, and their `.meta.json`, which holds the settings, both fold
  models, and the library and gate hashes;
- `results.json`;
- `tables.md`, all tables, including the n_a breakdown;
- `run_all.log` and `run_all-aborted.log`.

Run-file SHA-256:

| file | SHA-256 |
|---|---|
| syn-main | `156873298ec7ca705f0a6d5759ef024d2089ab409cf066ae4ff4372c51f5a59a` |
| syn-n1 | `2954e5ea8dc69e577adf03b041e001130fb3ac685386d8228c4661ae8903dc99` |
| syn-n2 | `c975ef7b7ac478b3a59b90756394032cc2886b1ce63dedf5e2b4e1a1dc1f34d6` |
| dev-main | `e07b917aa26348cabbe9ef577fef761fd3f777316492fcc90e6ddba2e1715fb7` |
| dev-n1 | `c9aba0048534bd57214aa7d2da601bb2ad9da98fbebe3463478d244d838e98b0` |
| dev-n2 | `bcf191b970827a989f8f24d249ee2c2ebeeedd83ae59d0eeb1ee5fac3bf6bc50` |

Unchanged:
- `work/h3/EVS_dec_h3` and `work/h3/src`;
- every tracked file;
- `../beam.py`, `../eb.py`, `../gate.py`, `../fit.py`, `../data.py`, the library and the gate binary, with hashes as in
  BUILD.md.
