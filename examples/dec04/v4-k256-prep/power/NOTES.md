# v4-k256-prep, job P: prerequisites 4 (powered rule) and 5 (held-out selection rule)

> **DRAFT: not frozen, not registered; needs the owner's go-ahead.** Development data only. Nothing is downloaded,
> nothing heavy ran (no decoder, no search), and no tracked or MANIFEST-pinned file was changed. The protocol-like text
> is in `draft-sections.md`, under the same DRAFT mark.

## Running log (UTC, 2026-12-04)

- **18:37–18:43 Reading.**
  - `../PLAN.md` (commit 19e222b), `examples/dec03/v4-k64/README.md`, and `critique.json` `before_any_v4_freeze`.
  - In `analyse.py`: `mcnemar`, `gboot`, `syn_paired`, `segstoi` and `estoi_section`. In `wider_analyse.py`: `records`
    and `k32_context`. Also `results.json` and `wider.json` (`paired`, `nulls`, `cost`, `estoi`).
  - `examples/dec03/syn/make_syn.py`, `examples/dec03/live-v3/make_vb05.sh`, and `protocol.md`'s held-out section.
  - The other roles' NOTES (`../dev-k256/`, `../role3-calib/`). From them: line D stopped at D8 on a regression check,
    so D9 and C5 will not exist; line C was running C2 and then its C3 exact runs; C6, and with it f_C and l_C, did
    not exist.
  - Machine: line D had no job and line C had 1. No `run_capture_eval2|run_check.sh|recover_carousel_keys` process.
- **18:43** Wrote `power.py`.
- **18:46** `power.py discord`: 3.7 s CPU. It ran in a free line-D slot (line D stopped), so this workflow never had
  more than 2 processes.
- **18:47** `power.py estoi`: 0.7 s CPU.
- **18:47–18:50** `power.py power --calib work/v4-k256-prep/role3-calib/calib/report.json`: about 14 s CPU per run.
  - The report did not exist, so the design rates are those before f_C and l_C.
  - Before the last run, a scratch test (2 s) checked the binary search of the bootstrap power against a linear scan:
    equal on 5 cases, and monotone in f as assumed.
  - It was run three times while sections were added (guards, non-inferiority sizing, joint pass). The earlier
    sections' numbers did not change between runs.
- **18:50** `power.py results` wrote `results.json`.
- **18:51–** Wrote `draft-sections.md` and this file.
- Every command used the plan's prefix `env PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
  MKL_NUM_THREADS=1 nice -n 19`. No `.pyc` was written into `examples/dec03/v4-k64/` (its `__pycache__` files are
  older, as before).

## 1. Discordance in the existing outputs (recomputed from saved arrays; exact-key scoring)

`power.py discord` → `work/v4-k256-prep/power/discord.json`. Every count equals the published one:
- `check_results_json` for the 500-group K=32 against K=64 counts and the DEV A/B/C top-1;
- `check_wider_json` for the K=256 counts against `wider.json` `k32_context`.

**Role 3, synthetic** (v3 = frozen K=32; "v3 at K" = v3 weights in a K-candidate search; "refit" = the K=64 round's
refit applied offline at K=256, with `wider_analyse.records`' one-group fixups):

| comparison | data | n | fixed / lost | rate fixed |
|---|---|---|---|---|
| v3 K=32 → K=64 | 500 groups, vb05 + am02 | 987 | 6 / 0 (vb05 5/0, am02 1/0) | 0.0061 |
| v3 K=32 → K=64 | first 250 groups | 491 | 2 / 0 | 0.0041 |
| v3 K=64 → K=256 | first 250 groups | 491 | 5 / 0 | 0.0102 |
| v3 K=32 → K=256 | first 250 groups | 491 | **7 / 0** (vb05 6/0 of 241, am02 1/0 of 250) | 0.0143 |
| refit K=256 vs v3 K=32 | first 250 groups | 491 | 7 / 0 | 0.0143 |

**Role 2, synthetic:**

| comparison | data | n | fixed / lost |
|---|---|---|---|
| v3 K=32 → K=64 | 500 groups | 987 | 2 / 3 |
| v3 K=32 → K=256 | first 250 groups | 491 | 3 / 1 |
| refit K=256 vs v3 K=32 | first 250 groups | 491 | 3 / 3 |

**Mechanism, role 3** (`x_truth_rank`, the truth's position in the role's table over all 65,536 keys):
- Over the 987 roles of the 500-group K=64 runs, 19 truths sit at ranks 32–255: 7 at 32–63 and 12 at 64–255. That is
  an entering rate of 0.0193 (vb05 16/487, am02 3/500).
- In the first 250 groups (K=256 runs), 9 truths enter between ranks 32 and 255. v3 at K=256 fixes 7 of them, a
  conversion of 0.778. No listed truth was lost.
- Picks that changed, roles 2 and 3 pooled over the 491 + 491 records:
  - v3 K=32 → K=64: 8 + 5;
  - v3 K=32 → K=256: 14 + 6;
  - refit K=256 against v3 K=32: 13 + 8.

**Correct among accepted, role 3, both arms at 0.7 (491 roles):**
- K=32 v3: 0.9649 (484 accepted).
- K=256 v3: 0.9833, a difference of +0.0185 [+0.0062, +0.0326], bootstrap SD 0.00661.
- K=256 refit: 0.9793, a difference of +0.0144 [+0.0039, +0.0268], bootstrap SD 0.00606.
- The bootstrap: B = 10,000, seed 20261204, units (set, gid), stratified by set (`boot_ratio_diff`).

**DEV proxy (role 1 pseudo-hidden, 490 roles; `work/v4-k64/critique/dev-per-role.npz`):**
- C64 − A: 9 fixed / 4 lost (dev1246 4/4, dev0448 5/0).
- B64 − A: 8 / 4.
- 8 truths enter the list between K=32 and K=64, and C64 fixes all 8.
- Truth in the table's top-32 / 64 / 128 / 256, from this round's D1/D2 K=256 joints (`x_truth_rank`; their checks
  passed): 462 / 470 / 475 / 478 of 490. So at most 16 roles can gain a listed truth from K=32 to K=256, 8 of them
  beyond K=64.

## 2. eSTOI per-block SD (`power.py estoi` → `estoi.json`)

- **Definition.** The SD (ddof 1) of the 10-group block means of the per-segment eSTOI difference. It is
  `role3-calib/calib_analyse.py`'s C5 definition.
- **Source.** C5 has not run, so the K=64 round's listen runs stand in: `work/v4-k64/analyse/listen/*/segments.npz`.
  There are 50 blocks per set.

| difference | vb05 SD | am02 SD | pooled SD (100 blocks) | pooled mean |
|---|---|---|---|---|
| k64-refit solver_p_g − k32-v3 solver_p_g (the K=64 round's adopted comparison) | 0.00699 | 0.00519 | **0.00623** | +0.0012 |
| k64-v3 solver_p_g − k32-v3 solver_p_g | 0.00697 | 0.00472 | 0.00602 | +0.0013 |
| k64-refit solver_all_p_g − k32-v3 solver_p_g (a policy change, e.g. threshold 0.0) | 0.00848 | 0.00507 | 0.00707 | +0.0018 |

- **Cross-check.** The SDs implied by `results.json`'s bootstrap intervals, (hi − lo)/3.92 × √50, are 0.00654 (vb05)
  and 0.00527 (am02).
- Almost every block differs (49–50 of 50), even though only a few picks change: one changed pick alters the decoded
  audio beyond its own group.

## 3. Power (`power.py power` → `power.json`)

**Model, as PLAN.md section 7 fixed it:**
- per role, fixes ~ Bin(n, p_f) and losses ~ Bin(n, p_l), independently;
- the test rejects iff P(Bin(f + l, 1/2) ≥ f) < 0.025;
- exact enumeration over (f, l), with binomial supports cut at pmf < 1e-13 (mass kept ≥ 1 − 1.4e-13);
- n = 487 role-3 roles per set.

Reported beside it, but not used by any rule: the power of "bootstrap 95% lower bound > 0". It uses the exact
bootstrap distribution of (f* − l*)/n (multinomial, B → ∞, unstratified, so slightly conservative), and is the
quantity the bootstrap intervals of (b) and NI (i) test.

### 3.1 Regression against PLAN.md's indicative table

The recomputed values match the plan's to 2 decimals. The largest difference, 0.01, comes from rounding:
- the design value at 4 sets is 0.8450, which the plan rounded half-up to 0.85;
- the plan's "pilot" row matches 7/491 = 0.01426 (1 set 0.5537, shown as 0.55). The 0.0143 of its label gives
  0.5565.

The DEV figures (0.20 / 0.42 / 0.62 / 0.77 at 490 / 980 / 1,470 / 1,960 roles) and (b256)'s 0.79 (17/4) and
0.52 (13/4) reproduce: 0.1955 / 0.4236 / 0.6247 / 0.7688, then 0.7894 and 0.5175.

### 3.2 Pooled McNemar rule: design rates and N80

| scenario (p_f, p_l) | 1 set | 2 | 3 | 4 | 5 | 6 | 8 | N80 McNemar | N80 bootstrap LB > 0 |
|---|---|---|---|---|---|---|---|---|---|
| **design before f_C, l_C (0.00713, 0.00102)** | 0.092 | 0.434 | 0.693 | **0.845** | 0.926 | 0.966 | 0.993 | **4** | 4 (power 0.885 at 4) |
| pilot as observed, v3 K=32 → 256 (7/491, 0.00102) | 0.554 | 0.941 | 0.994 | 1.000 | | | | 2 | 2 |
| refit K=256 vs v3 K=32 (7/491, 0.00102) | same as above | | | | | | | 2 | 2 |
| entering × conversion (0.0193 × 0.778 = 0.0150, 0.00102) | 0.599 | 0.956 | 0.997 | 1.000 | | | | 2 | 2 |
| K=32 → 64 on 500 groups (6/987, 0.00102) | 0.052 | 0.306 | 0.548 | 0.720 | 0.835 | 0.905 | 0.970 | 5 | 5 |
| am02-like (1/250, 0.00102) | 0.009 | 0.091 | 0.219 | 0.342 | 0.453 | 0.552 | 0.709 | 10 | 9 |
| vb05-like (6/241, 0.00102) | 0.941 | 1.000 | | | | | | 1 | 1 |
| pessimistic (0.004, 0.002) | 0.006 | 0.043 | 0.087 | 0.129 | 0.172 | 0.213 | 0.287 | 26 | 25 |

- Under the multinomial model, as a sensitivity check, the design power at 4 sets is 0.8447.
- At the design rates, 4 sets give an expected 15.9 discordant roles (3.97 per set).

### 3.3 Framing rule (PLAN.md section 7) and the (f_C, l_C) lookup

- **The rule:** N80 ≤ 4 gives superiority on N80 pooled sets; N80 > 4 gives non-inferiority with the +0.003 eSTOI
  prize.
- **The cap and floor:** p_f = min(0.00713, f_C/491) reaches the cap at f_C ≥ 4 (4/491 = 0.00815). p_l =
  max(0.00102, l_C/491) leaves the floor at l_C ≥ 1 (1/491 = 0.00204).
- **The lookup** (`framing_lookup_fC_lC`, f_C 0–8 × l_C 0–5): superiority iff f_C ≥ 4 and l_C = 0 (N80 = 4).
  Otherwise:
  - f_C ≥ 4, l_C = 1: N80 7;
  - f_C ≥ 4, l_C = 2: N80 21;
  - f_C = 3, l_C = 0: N80 5;
  - f_C = 2, l_C = 0: N80 10;
  - f_C = 2, l_C = 1: N80 26;
  - f_C = 3, l_C = 1: N80 9;
  - every other combination: not reached within 40 sets.
- **Status: pending.** C6 had not run (`work/v4-k256-prep/role3-calib/calib/report.json` absent), so f_C and l_C are
  unknown. At the pre-f_C design rates, N80 = 4 and the provisional framing is superiority.
  - Once C6 exists, the decision is `power.py power --calib <report> && power.py results` (about 15 s, light).
  - The existing stand-ins for C256 (v3 at K=256, and the K=64 refit at K=256) both give 7/0, which would mean
    superiority on 4 sets.

### 3.4 Non-inferiority rule

**(i) Role-3 top-1, bootstrap lower bound > −0.005** (exact bootstrap, enumerated):

| true rates (p_f, p_l) | 1 set | 2 | 3 | 4 | 6 | 8 | N80 |
|---|---|---|---|---|---|---|---|
| design (0.00713, 0.00102), Δ +0.0061 | 0.890 | 0.987 | 1.000 | 1.000 | | | 1 |
| Δ 0, low discordance (0.00102 each) | 0.635 | 0.787 | 0.957 | 0.983 | 0.999 | | 3 |
| Δ 0, design total split (0.004075 each) | 0.313 | 0.390 | 0.585 | 0.667 | 0.845 | 0.926 | 5 |
| Δ 0, pilot total split (0.00766 each) | 0.177 | 0.239 | 0.358 | 0.418 | 0.590 | 0.715 | 10 |
| Δ −0.002 (0.003, 0.005) | 0.183 | 0.182 | 0.283 | 0.316 | 0.454 | 0.551 | 15 |

The power is saw-toothed in N, because the bound is checked on the lattice floor(−0.005 n).

**(ii) Correct among accepted, margin 0.005** (normal approximation):
- SE = the 491-role bootstrap SD of section 1 × √(491/n); both arms at 0.7, because no K=256 threshold exists.
- At a true difference of 0, N80 is 14 sets (SD 0.00661, v3 at K=256) or 12 sets (SD 0.00606, refit). The power at 4
  sets is 0.32 or 0.38.
- At the observed differences (+0.0185, +0.0144), N80 is 1 set.

**(v) eSTOI prize.**
- N80 = ⌈((z.975 + z.80) SD / 0.003)² / 50⌉ sets, normal approximation.
- At the pooled K=64 SD of 0.00623: 34 blocks, so **1 set** (power 0.925 at 1 set).
- At √2 × SD: 68 blocks, 2 sets. At 2 × SD: 136 blocks, 3 sets.
- With the policy-change SD of 0.00707: 44 blocks, 1 set; 175 blocks (4 sets) at 2×.
- At the K=64 round's observed gain (+0.0012), a gain of +0.001 needs 7 sets and +0.002 needs 2.

**PLAN.md sizes the non-inferiority sets by (v) alone, which gives 1 set.**
- The joint pass probability is computed for K=256 helping as designed: (i) at the design rates, (ii) moving by the
  design top-1 change of +0.0061, (v) at the prize. Treating the three as independent (descriptive only), it is
  0.37 at 1 set, 0.72 at 2, 0.89 at 3 and 0.95 at 4.
- With a doubled eSTOI SD: 0.16, 0.49, 0.74 and 0.88.
- (ii) is the binding criterion: 0.45 at 1 set and 0.89 at 3.
- `draft-sections.md` A4 records this as an open point for the owner. The rule is not changed.

### 3.5 Guards of the superiority version (normal approximations, `guards_superiority`)

- **(c), point estimate ≥ 0.** Pass probability at 4 sets:
  - 0.50 if correct among accepted does not move;
  - 0.978 if it moves by the design top-1 change;
  - 1.00 at the observed +0.014.
  - SD: 0.00606 × √(491/n).
- **(d), td3.**
  - It fails iff the paired difference exceeds 1.96 × min(SE_A, SD_paired).
  - SD_paired = 0.0213 at 491 roles, from `wider.json` pooled-td3 `diff_k256_refit_vs_k32_v3`: −0.0509
    [−0.0937, −0.0102]. SE_A comes from v3_32's td3 acceptance of 0.792.
  - Pass probability: 0.954 at an unchanged null acceptance, for any N; 1.00 at the observed −0.051.

### 3.6 DEV-proxy sizing (prospective capture) and (b256) on the existing 490 roles

- **At the K=64 DEV discordance** (9/490, 4/490):
  - exact McNemar power is 0.196 / 0.424 / 0.625 / 0.769 / 0.861 / 0.918 at 490 / 980 / 1,470 / 1,960 / 2,450 / 2,940
    roles;
  - **N80 = 2,104 roles**, scanned in steps of 1 near the crossing; power stays ≥ 0.80 from there to +500;
  - with the bootstrap lower bound > 0 instead, power is 0.251 at 490 roles and 0.793 at 1,960.
- **(b256) on the existing 490 roles:**
  - 17/4: McNemar 0.789, bootstrap 0.831, N80 502 roles;
  - 13/4: 0.518 and 0.577, N80 865;
  - 9/4: 0.196 and 0.251.
  - 17/4 is the K=64 round's 9/4 plus all 8 roles whose truth enters beyond K=64. It is the most K=256 can add on these
    roles if no listed truth is lost.

### 3.7 Cost of a fresh set (`cost`)

- **Mean wall seconds per group** of the wider K=256 jobs (one core each, nice 19, 2–3 jobs at a time): normal 19.79,
  td3 21.36, td2 10.15.
- **Per 500-group set:** 2.75 + 2.97 + 1.41 h, plus 0.1 h of eSTOI (PLAN.md's figure), so **7.22 h**. That is 28.9 h
  for N80 = 4.
- K=32 is emulated inside each run.

## 4. Decision rules of PLAN.md in this role's scope

| rule | status |
|---|---|
| Section 7 power model and indicative table | reproduced: largest difference 0.01, from rounding |
| Section 7 design rates and N80 | **pending f_C, l_C** (C6 not run). Provisionally N80 = 4 at the pre-f_C rates |
| Section 7 framing rule | **pending**. Provisional: superiority on 4 pooled sets. The lookup is fixed: superiority iff f_C ≥ 4 and l_C = 0 |
| Section 7 NI sizing by (v) with C5's SD | **not computable as specified** (C5 not run). With the K=64 SD stand-in, N = 1 set (3 at 2× SD). Open point on joint power recorded |
| Section 7 DEV-proxy N80 (roles) | 2,104 roles at 9/4 per 490. (b256) power at 490 roles: 0.79 (17/4), 0.52 (13/4), as the plan stated |
| Section 8 selection rule | written as a DRAFT section (`draft-sections.md` B), unchanged; nothing downloaded |
| Section 9 round outcome | not this role's. Lines D and C decide it; line D stopped on a regression check, so no outcome on (b256), (c256) or (d256) exists |

## 5. Deviations from PLAN.md

1. **Job P ran before C6.** The plan orders P after C6, and f_C and l_C were not available. P ran on the pre-f_C
   design rates and reports the framing as pending, with the full (f_C, l_C) lookup. It is re-runnable in about 15 s
   with `--calib`.
2. **C5's per-block SD did not exist** (C5 needs D9; line D stopped at D8). The K=64 round's listen runs stand in,
   with √2× and 2× sensitivity values. The NI number of sets must be recomputed from C5's SD if C5 runs.
3. **Placement.** Code is in `examples/dec04/v4-k256-prep/power/` and outputs in `work/v4-k256-prep/power/`, as this
   role was told; the plan lists `power.py` directly under `examples/dec04/v4-k256-prep/`.
4. **Additions beyond the plan's P** (descriptive; no rule changed):
   - the exact-bootstrap power beside McNemar;
   - NI (i) power by the exact bootstrap;
   - NI (ii) power by a normal approximation;
   - the guards' pass probabilities;
   - the joint NI pass probability;
   - a multinomial sensitivity check;
   - the discordance and eSTOI extractions.
5. **Light jobs.** They ran in a free line-D slot (line D had stopped; line C held its one slot). That is within the
   cap of 3 for this workflow, and each used at most 15 s of CPU with no decoder.
6. **Reads of other roles' outputs** (read only): line D's D1/D2 K=256 joints (truth ranks only), and line C's notes
   and `calib_analyse.py` (to read the key names of `power_inputs` and C5's SD).
7. **One search under `examples/`, `docs/`, `scripts/`** counted the files that mention LibriVox (248) and checked that
   the seeds 2026120481–84 are new. It printed file names only and built no exclusion list: that list is step 1 of
   the selection rule, after the go-ahead. No search touched the repository root or `contrib/`.

## 6. Files

- **Code:** `examples/dec04/v4-k256-prep/power/power.py`, with subcommands discord, estoi, power, results and all.
- **Results:** `examples/dec04/v4-k256-prep/power/results.json`. It holds discord, estoi and power in full, with the
  inputs' SHA-256 and the code's SHA-256.
- **Draft:** `examples/dec04/v4-k256-prep/power/draft-sections.md`, the powered rule and the selection rule.
- **Outputs (not committed):** `work/v4-k256-prep/power/discord.json`, `estoi.json` and `power.json`.
