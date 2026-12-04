# hq-beam Q2: is HQ envelope plausibility useful evidence for a mixed role's speech key bytes? (2026-12-04)

This is the Q2 measurement stage of the study planned in [../PLAN.md](../PLAN.md) (commit `03ac03d`), sections 6 and 7.3.
It uses the parser, score and Q1 beam built in [../BUILD.md](../BUILD.md) and the Q1 DEV runs of
[../q1-exact/NOTES.md](../q1-exact/NOTES.md).

**Data.** Development data only:
- `work/devsets/dev0448.npz` and `dev1246.npz`, with role 1 pseudo-hidden (its exact j0..j4 are the truth);
- the saved v4-k64 DEV LSF runs and folds (`work/v4-k64/dev32`, `devtd32`, `analyse/cvfold-*.pkl`,
  `analyse/cv-k32-v3recipe.json`), read only;
- the Q1 DEV beam outputs `work/hq-beam/q1-exact/runs/dev-{main,n2}.jsonl`.

Nothing under `contrib/` was touched. No capture recording and no session E or November 27–28 data were read. Nothing
was downloaded, committed or pushed. No tracked or MANIFEST-pinned file was changed. `work/h3` was not used.

## Answer

**Rule 7.3: REAL BUT COSTLY.**
- The flag condition holds. Of the n_td = 28 truth-deleted roles that v3 accepts at 0.7, the envelope evidence flags
  **28/28 = 1.000, 95% CI [0.877, 1.000]**.
- The false-flag condition fails, on its point estimate only. Among the C = 49 correct picks v3 accepts, it flags
  **6/49 = 0.122 [0.046, 0.248]**. The limit is 0.10; the upper bound passes (≤ 0.25).

What that means, in four lines:
1. A wrong (j0, j1) is almost never compatible with the role's HQ envelopes. Every wrong normal-run pick (43/43) and
   every accepted truth-deleted pick (28/28) is flagged. On the full truth-deleted run, 100 of 101 picks are flagged;
   the unflagged one has confidence 0.55 and is not accepted anyway.
2. The cost is in roles with few HQ frames. All 6 false flags are roles with 2–4 searched HQ frames, all in the
   mostly-ACELP groups (the saved stratum). There the envelope model prefers another (j0, j1): in 4 of the 6 only j1
   differs from the truth, and in the other 2 j0 is off by one (one of them also differs in j1). With 5 or more HQ frames: 0/27 false flags and 12/12 truth-deleted flags.
3. Agreement is low because the LSF pick is often wrong in this population, not because the envelope is.
   - The envelope-best (j0, j1) equals the LSF pick in 46/101 roles, and the LSF pick is right in all 46.
   - When the LSF pick is wrong, the envelope-best is the truth in 40/43.
4. The reach is limited. P2 is 101 of the 542 DEV role-1 roles with at least 4 ACELP frames (18.6%). It is 54 of the
   490 roles in v3's DEV population (11.0%).
   - Rejecting flagged picks there would take v3's DEV truth-deleted acceptance from 286/490 = 0.584 to 267/490 = 0.545.
     Only those 19 accepted truth-deleted roles have two or more HQ frames.
   - It would remove 5 of v3's 34 accepted wrong picks, and 6 of its 386 accepted correct ones.

**The ≥ 8-ACELP stratum** carries no label (PLAN 7.3). Its 54 saved roles alone give a flag rate of 19/19 = 1.000
[0.824, 1.000] and a false-flag rate of 6/33 = 0.182 [0.070, 0.355]. Here the false-flag condition fails on both the
rate and the bound.

**On "could the music beam be done at the same time?"** Yes, and it was: Q2 reuses the Q1 DEV beam that ran in the same
workflow, back to back with the SYN (roles 2–3 music) arms. Q2 itself took 0.142 CPU-h.

## What was run

Four steps, each through `../heavy.py` (flock on `work/hq-beam/heavy.lock`, `nice -n 19`, CPU appended to
`work/hq-beam/cpu.jsonl`). All ran with `OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1`, one heavy process at
a time.

```sh
H=examples/dec04/hq-beam; PY=work/venv311/bin/python; T="env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1"
$PY -B $H/q2-evidence/population.py                                                  # light, 2 s, not logged
python3 $H/heavy.py --label q2-lsf-solve -- $T PYTHONDONTWRITEBYTECODE=1 python3 $H/q2-evidence/lsf_picks.py solve
python3 $H/heavy.py --label q2-lsf-conf  -- $T PYTHONDONTWRITEBYTECODE=1 python3 $H/q2-evidence/lsf_picks.py conf
python3 $H/heavy.py --label q2-envelope  -- $T $PY -B $H/q2-evidence/envelope.py
python3 $H/heavy.py --label q2-analyse   -- $PY -B $H/q2-evidence/analyse.py
```

The LSF steps use the system `python3` (3.13, numpy 2.5.3, scikit-learn 1.9.1, scipy 1.18.1). That is the interpreter
the v4-k64 runs and folds were made with, so their checks can ask for equality. The envelope steps use `work/venv311`
(Python 3.11), as the Q1 runs did.

**CPU** (user + sys, from `work/hq-beam/cpu.jsonl`):

| job | CPU s |
|---|---|
| q2-lsf-solve (5 regression roles + 47 new roles, both modes) | 145.0 |
| q2-lsf-conf (two fold density fits, features, confidences) | 64.8 |
| q2-envelope (4,604 `eb.emax` calls) | 302.0 |
| q2-analyse | 1.0 |
| **Q2 total** | **512.8 s = 0.142 CPU-h** (plan estimate 0.2) |

- The study total is now **1.672 CPU-h** of the 4.0 h budget.
- Not logged, a few seconds each: `population.py`, an independent recount (below), and a few read-only inspection
  one-liners.

### Step 0: population (`population.py` → `work/hq-beam/q2-evidence/population.json`)

**P2.** DEV role 1, accepted groups, with at least 2 searched (0xF8/0xF9) HQ frames and at least 4 ACELP frames, from
`data-dev.pkl` exactly as `data.py` counts them. That gives **101 roles: 73 in dev1246 and 28 in dev0448**, as planned.

| stratum | roles | definition |
|---|---|---|
| saved | 54 | in the saved v4-k64 runs. Those runs hold every accepted group whose ACELP share over all 60 slots is ≥ 0.5 (`lsf_solve.load_groups`, `--min-acelp 0.5`) |
| new | 47 | solved here |
| ≥ 8 ACELP frames (role-1 `acelp` flags) | 53 | the saved 54 minus `dev:dev0448:43680730:r1`, which has 7 role-1 ACELP frames in a group with ACELP share ≥ 0.5 |
| 4–7 ACELP frames | 48 | |

- PLAN 6.1's "54 have at least 8 ACELP frames and are in the saved runs" is therefore exact as "in the saved runs" and
  off by one as "≥ 8". The planned stratum is taken as saved-run membership, as BUILD.md proposed. Both breakdowns are
  in `results.json`.
- The role-1 `acelp` flags agree with the mode octets (`lsf_solve.acelp`) on every role.
- `dev:dev1246:43703356:r1` has only 1 anchored HQ frame. PLAN 6.1 says every P2 role has at least 2. It is kept, with
  n_a = 1.
- Searched HQ frames per P2 role: 2 (19 roles), 3 (17), 4 (9), 5 (18), 6 (15), 7 (7), 8 (7), 9 (4), 10 (4), 11 (1).
  The mean is 4.92: 3.65 in the saved stratum, 6.38 in the new one.

**Calibration roles for τ_D.** Every Q1 DEV role that is not in P2: 849 roles (dev1246 273, dev0448 576). The 9 with
n_a = 0 are dropped, leaving 840 (dev1246 270, dev0448 570). They have more HQ frames than P2: a mean of 7.99 in
dev1246 and 10.36 in dev0448.

**Coverage.** Accepted groups whose role 1 has at least 4 ACELP frames: dev1246 331, dev0448 211, 542 in all. P2 is
101/542 = 18.6% of them, inside H3's 13.7–22.7%.

### Step A: LSF picks (`lsf_picks.py` → `work/hq-beam/q2-evidence/lsf-picks.json`, `lsf/solve.pkl`)

**Method.** v4-k64 variant A: the v3 recipe at K = 32, cross-capture. Confidence is out of fold.

**Saved 54 roles.** Picks and confidences come from the stored K=32 feature rows of `cvfold-<test>.pkl` (`('dev', test)`
and `('devtd', test)`). The fold weights come from v4-k64 `analyse.fit_w` on the other capture's rows; picks and
confidences from `analyse.apply_w`. Those functions are imported from `examples/dec03/v4-k64/analyse.py` and not
copied.

**New 47 roles.** `examples/dec03/v4-k64/lsf_joint_k.solve_role` is called unchanged, as its `main()` calls it for
`dev SRC OUT --roles 1 --exclude-gids LO:HI --chain-k 32 --save-cands C.pkl [--truth-deleted]`:
- LSF scales from `devvals` without the capture's own groups;
- two rounds, no re-ranker inside the search, 32 candidates saved.

Only the group selection differs. Then:
- `rerank_k.features()` is computed with the fold densities and prior refitted on the other capture
  (`rerank_k.fit_densities`, `train_prior`);
- the same fold weights give the pick and confidence;
- `rerank_k.v1_at_k` gives the v1 accept rule.

**Regression checks.** All passed before any envelope result existed.

| check (PLAN 6.2) | result |
|---|---|
| wrapper on 5 seeded saved P2 roles (`default_rng([20261204, 62])`; dev0448 43680680, 43680760; dev1246 43703380, 43703406, 43703472), normal and truth-deleted | every field of the saved `dev32` / `devtd32` records (k0, k1, top_keys, top_S, top_chain, smax, flips, null, split halves, ...) and of the saved candidates (top, real, tab, ber, inv, slots, modes, good, truth) **equal**: 0 mismatches in 10 role-modes |
| out-of-fold confidences of the 490 saved roles vs `cv-k32-v3recipe.json` per_role | max \|Δ\| **0.0** (dev1246, 293 roles; dev0448, 197 roles); hits equal |
| truth-deleted acceptance at 0.7, 490 saved roles | **286/490 = 0.5837** (= v4-k64's 0.584) |
| extra: new-role path (solved candidates + refitted densities) vs saved path, on the 10 regression role-modes | picks, v1 picks and accept flags equal. Features agree to a relative 1.2e-13 and confidences to 1.3e-13, but not bit-for-bit (see deviation 4) |

**LSF results on P2.**

| | count |
|---|---|
| top-1 right | 58/101 (saved 35/54, new 23/47) |
| accepted at 0.7 | 60, of which C = 49 right and 11 wrong |
| LSF-equivalent wrong picks | 6, all with confidence < 0.7 |
| truth in the 32-candidate list | 85/101 |
| truth-deleted picks accepted at 0.7 | 28 (saved 19, new 9) |
| truth-deleted picks passing the v1 rule | 3/101 |

### Step B: envelope evidence (`envelope.py` → `work/hq-beam/q2-evidence/envelope.json`)

**Model.** The model of a role in capture X is `fit.fit()` on the other capture, exactly as `beam.py` builds it.

**Checks.**
- Both models equal the σ_L, σ_bg, header and count tables in `q1-exact/runs/dev-main.meta.json`.
- For every evaluated role, the Q1 main-arm best key and the N2-arm best key re-scored with `eb.score` reproduce the
  recorded S. The maximum relative difference is 3.8e-16 for main and 3.6e-16 for N2.
- `E` of the main best's (j0, j1) is never below its S.
- Q1's τ_F is reproduced: 2.024 for the dev0448 test capture, 1.349 for dev1246.

**E(k0, k1).** `eb.emax`, the maximum over all 65,536 (j2, j3) of the role score, with main anchors. It is evaluated
for:
- P2 roles: the union of the normal and truth-deleted picks, both runs' 32-candidate lists, the (j0, j1) of the Q1 main
  best and of the Q1 N2 best, and the truth's (j0, j1). The truth's (j0, j1) is descriptive only and never enters S*
  for a P2 role.
- Calibration roles: the truth's (j0, j1) and the Q1 main best's (j0, j1).

That is 4,604 `emax` calls in all. For each argmax key, the envelope match with the truth and the fit F (`beam.py`'s
definition) are recorded.

### Step C: analysis (`analyse.py` → `work/hq-beam/q2-evidence/results.json`, copied to this folder)

**Definitions** (PLAN 6.3; readings of open points are listed under "Deviations"):
- **S\*_run** = max(Q1 main-arm best S, E over that run's 32-candidate list, E(that run's pick)), with run = normal or
  truth-deleted.
- **D(pick)** = (S\*_run − E(pick)) / n_a, where n_a is the number of anchored searched frames. If E(pick) = −∞,
  D = +∞.
- **τ_D[X]** is the 95th percentile (numpy, linear) of D(truth) over the other capture's calibration roles. For those
  roles, S\* = max(Q1 main-arm best S, E(truth)).
- **flag** iff D(pick) > τ_D.
- The **envelope-best (j0, j1)** of a run is the (j0, j1) that attains S\*_run. That is the Q1 best's (j0, j1) when its
  S is the maximum.
- **C** = normal-run roles with confidence ≥ 0.7 and the pick exactly right (key16 = truth).
- **n_td** = truth-deleted roles with confidence ≥ 0.7. Every truth-deleted pick is wrong by construction.
- **Intervals** are two-sided Clopper–Pearson 95%. Rule bounds are the ends of that interval.

**Independent recount.** A separate script that does not import `analyse.py` recomputed τ_D, C, the false flags,
accepted wrong picks and their flags, n_td and its flags from the raw JSON files. It matched every number:
τ_D 0.9108 / 0.7588, C 49, false flags 6, accepted wrong 11 flagged 11, n_td 28 flagged 28.

## Results

### τ_D (calibration, out of fold)

| test capture | calibration capture | roles | D(truth) = 0 | median / 90th / 95th / 99th percentile | τ_D |
|---|---|---|---|---|---|
| dev1246 | dev0448 | 570 | 92.8% | 0 / 0 / 0.911 / 4.14 | **0.911** |
| dev0448 | dev1246 | 270 | 92.6% | 0 / 0 / 0.759 / 5.94 | **0.759** |

### Pooled, all 101 P2 roles

| quantity | value |
|---|---|
| LSF top-1 | 58/101 = 0.574 [0.472, 0.672] |
| **agreement** (envelope-best (j0, j1) = LSF pick) | **46/101 = 0.455 [0.356, 0.558]** |
| LSF right when they agree | 46/46 = 1.000 [0.923, 1.000] |
| LSF right when they disagree | 12/55 = 0.218 [0.118, 0.350] |
| envelope-best is the truth when the LSF pick is wrong | 40/43 = 0.930 [0.809, 0.985] |
| envelope-best is the truth, all roles | 86/101 = 0.851 |
| **false flags among C** (accepted and right) | **6/49 = 0.122 [0.046, 0.248]** |
| flags among accepted wrong picks | 11/11 = 1.000 [0.715, 1.000] |
| ... of those not LSF-equivalent / LSF-equivalent | 11/11 / 0/0 |
| flags among all wrong normal picks (incl. the 6 LSF-equivalent, all flagged) | 43/43 = 1.000 [0.918, 1.000] |
| flags among all right normal picks | 6/58 = 0.103 [0.039, 0.212] |
| truth-deleted accepted at 0.7 (n_td) | 28/101 = 0.277 [0.193, 0.375] |
| **flags among the n_td** | **28/28 = 1.000 [0.877, 1.000]** |
| ... among n_td that also pass the v1 rule | 2/2 |
| flags among all truth-deleted picks | 100/101 = 0.990 |

**Combined gate view** ("v3 ≥ 0.7 and not flagged" against "v3 ≥ 0.7"):

| | v3 ≥ 0.7 | and not flagged |
|---|---|---|
| truth-deleted acceptance, all | 28/101 = 0.277 | **0/101 = 0.000 [0.000, 0.036]** |
| normal run, accepted | 60 | 43 |
| normal run, accepted and right | 49 | 43 |
| saved stratum: truth-deleted acceptance | 19/54 = 0.352 | 0/54 |
| saved stratum: accepted and right | 33 | 27 |
| new stratum: truth-deleted acceptance | 9/47 = 0.191 | 0/47 |
| new stratum: accepted and right | 16 | 16 |

### Per stratum

| stratum | roles | LSF top-1 | agreement | C | false flags among C | accepted wrong flagged | n_td | flagged among n_td |
|---|---|---|---|---|---|---|---|---|
| saved (PLAN's "≥ 8 ACELP") | 54 | 35 | 23 | 33 | 6/33 = 0.182 [0.070, 0.355] | 5/5 | 19 | 19/19 = 1.000 [0.824, 1.000] |
| new (4–7 ACELP) | 47 | 23 | 23 | 16 | 0/16 = 0.000 [0.000, 0.206] | 6/6 | 9 | 9/9 = 1.000 [0.664, 1.000] |
| ≥ 8 ACELP by role-1 flags | 53 | 34 | 22 | 32 | 6/32 = 0.188 | 5/5 | 19 | 19/19 |
| 4–7 ACELP by role-1 flags | 48 | 24 | 24 | 17 | 0/17 | 6/6 | 9 | 9/9 |
| dev1246 | 73 | 40 | 30 | 33 | 5/33 = 0.152 | 10/10 | 22 | 22/22 |
| dev0448 | 28 | 18 | 16 | 16 | 1/16 = 0.062 | 1/1 | 6 | 6/6 |

- In the new stratum, the envelope-best (j0, j1) is the truth in **47/47** roles. Those roles have more HQ frames
  (mean 6.38 against 3.65) and more anchored frames (6.17 against 3.63).
- In the saved stratum it is the truth in 39/54.

### By number of searched HQ frames (descriptive)

| frames | roles | LSF top-1 | envelope-best = truth | C | false flags | n_td | flagged |
|---|---|---|---|---|---|---|---|
| 2 | 19 | 13 | 13 | 11 | 2 | 7 | 7 |
| 3 | 17 | 10 | 10 | 9 | 3 | 7 | 7 |
| 4 | 9 | 2 | 7 | 2 | 1 | 2 | 2 |
| 5–7 | 40 | 23 | 40 | 19 | 0 | 10 | 10 |
| 8–11 | 16 | 10 | 16 | 8 | 0 | 2 | 2 |

**The 6 false flags** (all saved stratum, all v3 confidence ≥ 0.73):

| role | frames (n_a) | D | τ_D | pick | envelope-best |
|---|---|---|---|---|---|
| dev1246:43703423 | 2 (2) | 17.83 | 0.911 | (219, 24) | (219, 171) |
| dev1246:43703430 | 3 (3) | 8.66 | 0.911 | (14, 145) | (15, 170) |
| dev1246:43703455 | 4 (4) | 4.42 | 0.911 | (124, 229) | (125, 229) |
| dev1246:43703460 | 2 (2) | 6.57 | 0.911 | (172, 113) | (172, 1) |
| dev1246:43703777 | 3 (3) | 2.00 | 0.911 | (47, 241) | (47, 223) |
| dev0448:43680760 | 3 (3) | 7.55 | 0.759 | (79, 124) | (79, 108) |

**How separated wrong and right picks are** (descriptive, in sample):
- D of all wrong normal-run picks: minimum 9.49, median 206; 13 are +∞.
- D among the n_td: minimum 2.34, median 60.2; 5 are +∞.
- D among C: 43/49 are 0, and the other six are listed above.

So the false flags overlap the lower end of the truth-deleted D range. Moving τ_D in sample, without a rule:

| τ_D | 0.5 | 0.91 | 2.3 | 3 | 4.5 | 8 | 10 | 18 |
|---|---|---|---|---|---|---|---|---|
| false flags among C | 9 | 6 | 5 | 5 | 4 | 2 | 1 | 0 |
| flagged among n_td (of 28) | 28 | 28 | 28 | 27 | 26 | 26 | 24 | 24 |

No threshold in this range gives both ≤ 10% false flags (4/49) and every truth-deleted acceptance flagged. This table
is a description, not a decision.

### Sensitivities (not decisions)

- **S\* without the LSF-list term**, so that it mirrors the calibration S\* exactly: identical flags. False flags 6/49;
  truth-deleted flags 28/28.
- **τ_D from calibration roles with 2–11 frames only** (P2's range): τ_D = 0.647 for dev1246 and 0.000 for dev0448. False
  flags rise to 10/49 = 0.204; truth-deleted flags stay 28/28. Calibrating on shorter roles makes the false-flag side
  worse, not better: the 95th percentile of D(truth) is lower among those calibration roles, so more of P2's correct
  picks exceed it.

### Secondary: double-deleted (descriptive, PLAN 6.3)

The envelope search has the truth's envelope class removed: S\*_dd = max(Q1 N2-arm best S, E over the truth-deleted
list and pick, leaving out any (j0, j1) whose argmax envelope is the truth's). No entry needed to be left out.

Among the 28 n_td roles:
- D_dd > τ_D: 28/28;
- the fit F of the pick's argmax envelope > Q1's τ_F (or no fit defined): 25/28;
- either: 28/28.

The N2 arm keeps near misses of the truth (the true (j0, j1) with other j2/j3), by its design (PLAN 4.5). So this is
not a search with the truth absent. It shows only that the truth-deleted picks also lose to the truth's near misses.

### Descriptive: envelope ranks within the 32-candidate list (normal run)

- The LSF pick ranks first by E in 54/101 roles (median rank 1).
- The truth is listed in 85 roles and ranks first in 78 of them (median 1).
- In the truth-deleted run, the pick ranks first by E in its own list in 13/101 roles (median rank 11).

## Decision rule 7.3 (P2, all 101 roles)

| condition | value | met |
|---|---|---|
| n_td ≥ 20 | 28 | yes (not INSUFFICIENT DATA) |
| flags among n_td ≥ 0.50 | 1.000 | yes |
| its 95% lower bound ≥ 0.30 | 0.877 | yes |
| false flags among C ≤ 0.10 | 0.122 | **no** |
| its 95% upper bound ≤ 0.25 | 0.248 | yes |
| **label** | | **REAL BUT COSTLY** |

The false-flag condition fails on the point estimate (6/49). One fewer false flag, 5/49 = 0.102, would still fail.
4/49 = 0.082 would pass.

"Worth adding" meant worth carrying into a future pre-registered gate design. This result does not change v3 or any
registered test.

## Deviations and readings of open points

1. **Strata.** PLAN 6.1's "54 with ≥ 8 ACELP frames, in the saved runs" is applied as saved-run membership, which is
   group ACELP share ≥ 0.5. One saved role has 7 role-1 ACELP frames. Both breakdowns are reported. Rule 7.3 uses all
   101 roles, so it does not depend on this.
2. **One P2 role has n_a = 1**, against the plan's "every one has at least 2". It is kept. Its normal pick is wrong,
   with D = +∞, and is flagged.
3. **The 47 new roles were solved at K = 32 directly** (`--chain-k 32`). The saved `dev32` / `devtd32` were emulated
   from K = 64 runs, and v4-k64 showed those to be byte-identical to K = 32 runs. The regression roles match every
   saved field exactly.
4. **Fold densities for the new roles were refitted with one BLAS thread** (PLAN 8, single-threaded jobs). The cvfold
   features were made with OpenBLAS's default 4 threads, which changes the 32-dimensional pair GMM fits in the last
   bits. That was diagnosed in `examples/dec04/v4-k256-prep/dev-k256/NOTES.md`.
   - On the 10 regression role-modes, the new path's features differ by at most a relative 1.2e-13, and picks, v1
     flags and accept flags are equal. Confidences differ by ≤ 1.3e-13.
   - The saved roles' confidences, which PLAN 6.2's 1e-12 check is about, come from the stored features and match to
     0.0.
   - No new-role confidence is near enough to 0.7 for this to matter: the nearest is 0.7125
     (`dev:dev1246:43703569:r1`, normal run).
5. **S\* for calibration roles has no LSF-list term.** Most calibration roles have no saved LSF list, either fewer than
   4 ACELP frames or a group outside the saved runs. For them S\* = max(Q1 best S, E(truth)). Dropping the list term for
   P2 roles too changes no flag.
6. **S\* uses the Q1 main-arm best S as recorded,** as the plan says, not E of that key's (j0, j1). The latter is never
   lower; it was evaluated as a check.
7. **Each run's S\* uses that run's own 32-candidate list.** The truth-deleted S\* does not include the normal run's
   list, so the truth's E enters only through the Q1 beam.
8. **Double-deleted** is read as described under "Secondary" above, with Q1's τ_F for the F view. It is descriptive
   only.
9. **The calibration population differs from P2.** Calibration roles have 8–10 HQ frames on average against P2's 4.9,
   and 93% have D(truth) = 0. This is what the plan fixed. The 2–11-frame sensitivity shows that matching frame counts
   does not reduce the false flags.
10. **A small dependence, as in Q1's τ_F.** A calibration role's score model is fitted on the test capture, whose
    role-1 truth envelopes include the P2 roles being tested. τ_D therefore depends very weakly on the tested
    capture's truths.
11. **Not done:** the plan's optional "envelope rank within the top-32" is reported above. Nothing from PLAN 6.4 was
    left out.

## Files

**Code**, in `examples/dec04/hq-beam/q2-evidence/` (SHA-256):

| file | SHA-256 |
|---|---|
| `population.py` | `d94fcac19bca99867f7f7a9c56bceab050d62b6c952e42cb02bcda0a47c0b0a2` |
| `lsf_picks.py` | `3a4012b535b4261c96108ce9e702090471212af8e76c8d1f8084e2ff0cd7a90e` |
| `envelope.py` | `01d426d1a872aa8cac1a28b601d49be5d6347c6964f55d3aba8c96a47b68bccc` |
| `analyse.py` | `67c8037863b8efcd24f7f6eae0e896d31c39d067e40b5cda332834a20eba808c` |
| `results.json` | copy of `work/hq-beam/q2-evidence/results.json` |

**Outputs**, in `work/hq-beam/q2-evidence/` (not committed):

| file | SHA-256 |
|---|---|
| `population.json` | `d295382fb6079bb854006b0d79c9765993536a9d93226d02cd55c71d299dfea5` |
| `lsf/solve.pkl` | `12140b1c790fdae306f115dc86c8335dffa1a9fa095b98a4b3d3721cfb9f3af3` |
| `lsf-picks.json` | `cb01b794076a4dd98b02214d4733e19d39bb85fd0f0662f171f297df9053af5c` |
| `envelope.json` | `4aa5767695b429d8292b178bea44d6b0c4814dbcf51f0fe8f60789c6ea3f3ca4` |
| `results.json` | `ff41c7b870cca34b4aea0951cd5df090919a05e245dab8b727c6cecb98594e19` |
| `logs/` | the four job logs |

**Unchanged inputs used:**
- the library `work/hq-beam/libenvbeam.so` (`4fac39e1…`, checked in `envelope.json`);
- `examples/dec04/hq-beam/{eb,fit}.py` and `envbeam.c`, hashes in `envelope.json`;
- `examples/dec03/v4-k64/{lsf_joint_k,rerank_k,analyse}.py` and the v4-k64 folds, hashes in `lsf-picks.json`.

`results.json` holds every number above. It has per-role rows (picks, confidences, E, S\*, D, flags, envelope-best,
ranks, double-deleted fields), the pooled and per-stratum metrics with intervals, τ_D, the sensitivities, the
regression results and the rule-7.3 record.
