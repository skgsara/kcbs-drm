# v4-k256-prep, line C: calibrating the DEV proxy against role 3 (prerequisite 3)

> **DRAFT: not frozen, not registered; needs the owner's go-ahead.** Development data only: the synthetic sets vb05
> and am02 (`work/syn/`, groups 0–249, both spent) and the existing v4-k64 outputs. Nothing here freezes a listener,
> registers a test or changes a rule of `../PLAN.md`. Nothing was downloaded; no capture, reference or key file was
> opened.

## 1. Answer in brief

The question (PLAN.md section 6): on the same synthetic audio, does a K gain on the role-1 proxy (`synr1`: DEV
geometry, only role 0 exact) predict the K gain on role 3? Here C256 (line D's K=256 refit, D8) at K=256 is compared
with v3 at K=32. The figures are exact-key top-1, paired on the same records. Intervals come from a stratified group
bootstrap (95%), and p-values are two-sided exact McNemar tests on the discordant records.

| role | records | Δ = top-1(C256, K=256) − top-1(v3, K=32) | fixed / lost | p | vb05 | am02 |
|---|---|---|---|---|---|---|
| proxy, role 1 (synr1) | 493 (243 + 250) | **+0.0020** [−0.0162, +0.0203] | 10 / 9 | 1.00 | +0.0123 (8/5) | −0.0080 (2/4) |
| role 3 | 491 (241 + 250) | **+0.0122** [+0.0020, +0.0244] | 7 / 1 | 0.070 | +0.0249 (6/0) | 0.0000 (1/1) |
| role 2 | 491 (241 + 250) | −0.0041 [−0.0163, +0.0061] | 3 / 5 | 0.73 | 0.0000 (3/3) | −0.0080 (0/2) |

- The difference Δ_r1 − Δ_3 = **−0.0102** [−0.0306, +0.0101], from the same bootstrap draws, so a group's roles stay
  together. The proxy **understated** role 3's gain for C256; it did not overstate it.
- The Δs are identical under all three scoring conventions of section 5 (exact, LSF-equivalent, audio-identical). The
  only LSF-equivalent wrong picks (am02 gids 17 and 18) are chosen by every variant, so they cancel in each Δ.

**Decision rules of PLAN.md section 6:**

| rule | value | status |
|---|---|---|
| U1: Δ_r1 ≤ Δ_3 + 0.005 | 0.0020 ≤ 0.0172 | **met** |
| U2: not (Δ_r1 > 0 and Δ_3 ≤ 0) | Δ_3 = +0.0122 > 0 | **met** |
| usable (U1 and U2) | | **yes**, with the plan's own caveat: about 1% of about 490 roles change, so the rule can catch only a gross overstatement |
| G1: Δ_3 ≥ 0 | +0.0122 | **pass** |
| G2: role 2, C256 fixed ≥ lost | 3 < 5 | **FAIL**. All 5 losses have the truth at table rank 0 (vb05 gids 84, 95, 190; am02 gids 6, 31): the symptom the K=64 refit showed at K=256 |
| G3: role-3 correct-among-accepted, C256 at the DEV threshold − v3 at 0.7 (audio) ≥ 0 | needs D9 | **not evaluable**. D9 does not exist because line D stopped after D8's regression check failed. At 0.7 (descriptive only): +0.0123 [−0.0000, +0.0249] |
| G4: per null run, C256's acceptance at the DEV threshold ≤ v3's upper Wilson bound at 0.7, and paired lower bound ≤ 0 | needs D9 | **not evaluable**. At 0.7 (descriptive only), all four null runs satisfy both conditions |

**Consequence under section 9.** "Any of G1–G4 fails" is a STOP condition, and G2 fails. So, whatever D9 or (b256)
would give, the K=256 line meets a STOP condition on the synthetic guards. Line C does not declare the round outcome.
Line D's D8 regression failure also stands; section 9 has its own clause for that ("a regression check fails …"), and
the owner decides.

**Power inputs for section 7 (job P, prerequisite 4; not run here).**
- f_C = 7 and l_C = 1: C256's role-3 fixed and lost counts over v3_32 on the 491 calibration roles.
- p_f = min(0.00713, 7/491 = 0.01426) = **0.00713**.
- p_l = max(0.00102, 1/491) = **0.002037**. That is twice the continuity value behind the plan's indicative "N80 = 4"
  row, so that row does not carry over. Job P computes N80.

The descriptive eSTOI for section 7 (v) is C256 at v3's threshold 0.7, not at the DEV threshold. Pooled solver_p_g
difference: +0.0011 [−0.0015, +0.0037]. Per-block standard deviation of the difference: **0.0100** over 50 blocks of
10 groups (vb05 0.0112, am02 0.0075).

## 2. Method

### Data and runs (all development)

| run | roles | source | K values | used for |
|---|---|---|---|---|
| synr1 (C1, C2, new) | 1 (pseudo-hidden; only role 0 exact, DEV geometry) | `work/syn/{vb05,am02}/syn.npz`, gid 0–249 | K=256 with the exact K=32 result emulated (`--emulate-k 32`); v3 re-ranker in the search; `y_F` saved | the proxy, role 1 |
| syn normal (existing, reused) | 2, 3 | `work/v4-k64/wider/{set}/joint256-a{1,2}.npz` (K=256, `y_F`), `joint64e-a{1,2}.npz` (exact K=64), `work/v4-k64/{set}/joint32.npz` (K=32); gid < 250 | 32, 64, 256 | role 3 (and role 2) |
| td3, td2 (existing, reused) | role 3 truth-deleted on a normal role 2; role 2 alone truth-deleted | `work/v4-k64/wider/{set}-td3`, `-td2` and `work/v4-k64/{set}-td3`, `-td2`; gid < 250 | 32, 64, 256 | guard G4 (descriptive here) |
| C3 fixups (new) | 2, 3 | 8 one-group `lsf_joint_k.py syn … --rerank C256 --chain-k 256` runs (plus `--truth-deleted --null-roles 3` for td3) | 256 | exact C256 role-3 records where C256's role-2 pick changes the context |
| C3 exactness check (new) | 1, 2, 3 | 73 one-group integrated C256 runs (46 synr1, 27 normal) | 256 | checks that the offline C256 application is exact (deviation 1) |

The synr1 and syn runs decode the same synthetic audio: the same groups, ciphertext and encoder input. They differ in
what the receiver is given:
- synr1: role 0 exact.
- syn: role 0, role 1 j0–j4 and role 3 j10 exact.

Role-1 records: vb05 243 (7 of the 250 groups have no ACELP frame in role 1), am02 250. Role-2 and role-3 records:
vb05 241, am02 250.

### Variants (per record: the exact-key pick and its confidence)

- **v3_32:** v3 at K=32, the reference. For synr1 this is the emulated K=32 track; for syn, `joint32.npz`.
- **v3_64:** v3's weights at K=64. For synr1: the offline v3 pick on the first 64 rows of `y_F`. For syn: the exact
  emulated K=64 file.
- **B256:** v3's weights at K=256, i.e. the in-run pick of the K=256 runs.
- **C256:** D8's model, `work/v4-k256-prep/dev-k256/model/model-k256-signed-nostatic.pkl`, SHA-256
  8911a0aa1a92b51e8ef5400adbce7001c991a6e341b1e69182799bd362019eab. It is applied offline as softmax(`y_F` @ w)
  at K=256.
  - Weights: table 0.1022, prior 0.9148, pair 0.3912, nber −0.00523, ninv −2.607 (v3: 0.0908, 0.8913, 0.3090,
    −0.00480, −2.533; chain and static 0 in both).
  - For role 3 the offline value is used wherever C256's role-2 pick equals v3's in-run K=256 role-2 pick. Elsewhere
    the role-3 record comes from C3's fixup run, whose role-2 pick must equal the offline one (asserted).

### Scoring conventions (PLAN.md section 5)

- **exact:** pick = truth.
- **lsf:** exact, or the pick's whole-group decode (in the chain re-score's context) gives the truth's LSF vectors on
  every ACELP frame of the role.
- **audio:** lsf, and the int16 PCM is bit-identical to the truth's over all 60 frames.

C4 (`tie_audio_syn.py`) decoded every wrong pick of every variant together with the truth in the same context: 176 keys
and 133 truth decodes. For role 3 the context is on top of that variant's own role-2 pick. The decoder is the
LSF-sweep build of the stock decoder (`work/dec03-lsf/EVS_dec_lsfsweep`, no sweep frames). Its PCM equals the stock
decoder's: pre-check on vb05 gids 0–2, 19,200 samples each. The chain-score self-check recomputes each decode's chain
score and compares it with the saved `top_chain`; it passes for 176/176 keys and 97/97 listed truths.

### Statistics (how every number is computed; code `calib_analyse.py`)

- **Top-1:** the fraction of a role's records whose pick is correct under the convention. Proportions carry 95% Wilson
  intervals.
- **Δ_X:** top-1(variant) − top-1(v3_32) over all records of role X in gid 0–249.
  - fixed = records the variant gets right and v3_32 gets wrong; lost = the converse.
  - p = two-sided exact binomial (McNemar) on fixed + lost.
- **Interval:** percentile 95% of a stratified group bootstrap (`sboot`).
  - Units are (set, gid); the multinomial draw is made within each set; B = 10,000; seed 20261204.
  - Roles of one group (role 1 of the synr1 run, roles 2 and 3 of the normal run) share a unit, so Δ_r1 − Δ_3 has a
    joint interval (493 units, 2 strata).
- **Mechanism.** The truth table rank is `x_truth_rank` of the K=256 run; for role 3 it is taken in the context of
  v3's K=256 role-2 pick.
  - E_X: records with truth rank in [32, 256).
  - conversion: C256 fixes in E_X ÷ |E_X|.
  - disturbance: C256 losses among records with truth rank < 32 ÷ their number.
- **U1, U2:** on the point estimates of Δ_r1 and Δ_3 (exact; the lsf and audio values are identical).
- **G1:** Δ_3 ≥ 0.
- **G2:** role 2, C256 fixed ≥ lost, pooled over both sets; the losses are listed with their truth rank.
- **G3 (pooled), G4 (per null run):** need D9's C256 DEV threshold. At 0.7 they are reported as descriptive figures,
  not decisions. In G4 descriptive figures, "fixed/lost" means accepted by C256 only / by v3 only.
- **f_C, l_C:** C256's role-3 fixed and lost counts over v3_32 (exact) on all role-3 records of the normal runs.
  p_f and p_l divide by 491, as PLAN.md writes them; the actual role-3 count is also 491.
- **eSTOI (C5d, descriptive):**
  - Runs: per set, `syn_listen.py` runs k32-v3 (v3 at K=32, threshold 0.7) and k256-c256-t0p7 (C256 at K=256,
    threshold 0.7), policies base, base_g, solver_p_g, solver_all_p_g, shuffled_all_p_g and exact; then
    `analyse.py segstoi`.
  - Difference: C256's solver_p_g minus v3's solver_p_g; segment-weighted means over 10-group blocks (gid // 10).
  - Intervals: per set, analyse.gboot on blocks; pooled, the stratified block bootstrap (50 units, 2 strata).
  - Per-block SD: the standard deviation of the 10-group block means of the difference.

These readings of PLAN.md's open points were fixed at 17:45, before any C3–C6 output existed (running log).

## 3. Results

### 3.1 Top-1 (exact) and truth in the list

| role | v3_32 | v3_64 | B256 | C256 | truth in list K=32 / 64 / 256 |
|---|---|---|---|---|---|
| r1 (n 493) | 0.8641 (426) | 0.8742 (431) | 0.8702 (429) | 0.8661 (427) | 0.937 / 0.957 / 0.976 (462 / 472 / 481) |
| role 3 (n 491) | 0.9511 (467) | 0.9552 (469) | 0.9654 (474) | 0.9633 (473) | 0.961 / 0.967 / 0.980 (472 / 475 / 481) |
| role 2 (n 491) | 0.9450 (464) | 0.9470 (465) | 0.9491 (466) | 0.9409 (462) | 0.986 / 0.990 / 0.992 (484 / 486 / 487) |

Per set, exact top-1 counts (v3_32 / v3_64 / B256 / C256) and truth-in-list counts (K=32 / 64 / 256):

| role | vb05 top-1 | vb05 truth in list | am02 top-1 | am02 truth in list |
|---|---|---|---|---|
| r1 | 203 / 208 / 208 / 206 of 243 | 220 / 229 / 236 | 223 / 223 / 221 / 221 of 250 | 242 / 243 / 245 |
| role 3 | 222 / 224 / 228 / 228 of 241 | 224 / 227 / 232 | 245 / 245 / 246 / 245 of 250 | 248 / 248 / 249 |
| role 2 | 224 / 225 / 226 / 224 of 241 | 236 / 238 / 239 | 240 / 240 / 240 / 238 of 250 | 248 / 248 / 248 |

Under lsf scoring every top-1 count rises by the same amount for all four variants: +1 for r1, +2 for role 3, +2 for
role 2. Under audio scoring the rise is 0, 0 and +1. Section 3.4 gives the cause.

### 3.2 Paired comparisons with v3_32 (exact; identical under lsf and audio)

| comparison | r1 | role 3 | role 2 |
|---|---|---|---|
| C256 − v3_32 | +0.0020 [−0.0162, +0.0203], 10/9, p 1.00 | +0.0122 [+0.0020, +0.0244], 7/1, p 0.070 | −0.0041 [−0.0163, +0.0061], 3/5, p 0.73 |
| v3_64 − v3_32 | +0.0101 [−0.0020, +0.0223], 7/2, p 0.18 | +0.0041 [0.0000, +0.0102], 2/0, p 0.50 | +0.0020 [−0.0041, +0.0102], 2/1, p 1.00 |
| B256 − v3_32 | +0.0061 [−0.0101, +0.0223], 9/6, p 0.61 | +0.0143 [+0.0041, +0.0265], 7/0, p 0.016 | +0.0041 [−0.0041, +0.0122], 3/1, p 0.63 |
| C256 − B256 | −0.0041 [−0.0122, +0.0041], 1/3, p 0.63 | −0.0020 [−0.0061, 0.0000], 0/1, p 1.00 | −0.0081 [−0.0163, −0.0020], 0/4, p 0.13 |

The usability rule read descriptively for the secondary variants (point estimates; not a decision of PLAN.md):
- **v3_64:** Δ_r1 +0.0101 against Δ_3 +0.0041. U1 is not met (0.0101 > 0.0091); U2 is met. At K=64 the proxy
  overstated role 3's gain by 0.006.
- **B256:** Δ_r1 +0.0061 against Δ_3 +0.0143. U1 and U2 are met; the proxy understated.

Beside it, the K=64 round's real DEV role-1 figure for v3 weights at K=64 (B) minus K=32 was +0.0082 (8/4, 490 roles;
`examples/dec03/v4-k64/results.json`, `paired.dev_role1.pooled.rerank_B`). That is close to synthetic role 1's
+0.0101, and both are above synthetic role 3's +0.0041. So the direction in which the proxy misreads role 3 is not
stable across variants.

### 3.3 Mechanism (C256 against v3_32)

| | r1 | role 3 | role 2 |
|---|---|---|---|
| entering E (truth rank 32–255) | 19 (3.9%) | 9 (1.8%) | 3 (0.6%) |
| conversion (fixes in E) | 9/19 (0.47) | 7/9 (0.78) | 3/3 (1.00) |
| fixes outside E | 1 (am02 gid 60, truth rank 6) | 0 | 0 |
| disturbance (losses with truth rank < 32) | 9/462 (0.019) | 1/472 (0.002) | 5/484 (0.010) |
| truth rank ≥ 256 (natural misses at K=256) | 12 (31 at K=32) | 10 (19 at K=32) | 4 (7 at K=32) |

- **Role-3 fixes:** vb05 gids 22, 69, 112, 116, 220, 222 and am02 gid 214, with truth ranks 112, 37, 33, 77, 157, 89
  and 116.
- **Role-3 loss:** am02 gid 200, truth rank 0; confidence fell from 0.878 (v3_32) to 0.353 (C256).
- **Role-3 context:** 4 role-3 records have a different C256 context (the fixup groups). The truth rank is unchanged
  in all of them.
- **Role-2 losses (G2):** vb05 84, 95, 190 and am02 6, 31, all with truth rank 0.
  - C256's confidence on them: 0.99985, 0.628, 0.528, 0.492, 0.556. Only vb05 84 would be accepted at 0.7.
  - vb05 84 is also lost by B256. The other four are exactly the C3 fixup groups, i.e. C256 − B256's 0/4.
  - The K=64 refit showed the same symptom at K=256 (vb05 84, 95; am02 31).
- **Role-1 losses:** vb05 76, 91, 97, 167, 192 and am02 10, 50, 64, 204, with truth ranks 6, 18, 2, 0, 1, 1, 2, 23, 0.

The proxy has more entering roles than role 3 but converts fewer of them and is disturbed more. It churns more in both
directions, which is why its point estimate ends up near zero while role 3's is positive.

### 3.4 Scoring conventions (C4)

Wrong picks per run and variant (v3_32 / v3_64 / B256 / C256):

| run | wrong picks | LSF-equivalent | PCM-identical |
|---|---|---|---|
| vb05 r1 | 40 / 35 / 35 / 37 | 0 | 0 |
| vb05 r2 | 17 / 16 / 15 / 17 | 0 | 0 |
| vb05 r3 | 19 / 17 / 13 / 13 | 0 | 0 |
| am02 r1 | 27 / 27 / 29 / 29 | 1 (gid 17) | 0 |
| am02 r2 | 10 / 10 / 10 / 12 | 2 (gids 17, 18) | 1 (gid 18) |
| am02 r3 | 5 / 5 / 4 / 5 | 2 (gids 17, 18) | 0 |

- All five LSF-equivalent keys are chosen by all four variants, and each differs from the truth only on INACTIVE
  frames.
- The four that are not PCM-identical have SNR 13.0–18.4 dB, a maximum absolute sample difference of 1–3 and 3–31
  differing frames.
- So every Δ, fixed/lost count and interval is the same under exact, lsf and audio scoring.

### 3.5 Acceptance at 0.7 and on the nulls (descriptive; D9 missing)

Normal runs, audio scoring, pooled; acceptance and correct-among-accepted:

| role | v3_32 at 0.7 | C256 at 0.7 | band-rule threshold on these synthetic records (v3_32 / C256) |
|---|---|---|---|
| r1 | 460/493 (0.933); 419/460 (0.911) | 466/493 (0.945); 419/466 (0.899) | 0.7 / 0.9 |
| role 3 | 484/491 (0.986); 467/484 (0.965) | 481/491 (0.980); 470/481 (0.977) | 0.9 / 0.8 |
| role 2 | 481/491 (0.980); 461/481 (0.958) | 480/491 (0.978); 461/480 (0.960) | 0.9 / 0.7 |

The band-rule thresholds are the K=64 round's band rule (`analyse.py`) applied to synthetic records. They are not D9's
DEV threshold and are not used for any decision.

Truth-deleted null acceptance at 0.7. "Paired" is C256 − v3_32, with records accepted by C256 only / by v3 only:

| null run | n | v3_32 (upper Wilson) | C256 | B256 | v3_64 | v1 rule | paired |
|---|---|---|---|---|---|---|---|
| vb05-td3 | 241 | 0.830 (0.872) | 0.780 | 0.751 | 0.809 | 0.075 | −0.050 [−0.112, +0.012], 23/35 |
| am02-td3 | 250 | 0.756 (0.805) | 0.772 | 0.712 | 0.768 | 0.092 | +0.016 [−0.044, +0.076], 33/29 |
| vb05-td2 | 241 | 0.755 (0.805) | 0.780 | 0.730 | 0.755 | 0.075 | +0.025 [−0.033, +0.083], 29/23 |
| am02-td2 | 250 | 0.748 (0.798) | 0.728 | 0.688 | 0.728 | 0.088 | −0.020 [−0.080, +0.040], 27/32 |
| pooled td3 | 491 | 0.792 (0.826) | 0.776 | 0.731 | 0.788 | 0.084 | −0.016 [−0.061, +0.029] |
| pooled td2 | 491 | 0.752 (0.788) | 0.754 | 0.709 | 0.741 | 0.081 | +0.002 [−0.039, +0.045] |

### 3.6 eSTOI (C5d, descriptive; C256 at 0.7, not at D9's threshold)

| set | v3_32 solver_p_g | C256@0.7 solver_p_g | difference [95%] | per-block SD (blocks) | segments |
|---|---|---|---|---|---|
| vb05 | 0.71150 | 0.71555 | +0.0040 [+0.0002, +0.0083] | 0.0112 (25) | 20,281 |
| am02 | 0.75048 | 0.74789 | −0.0026 [−0.0058, −0.0000] | 0.0075 (25) | 16,640 |
| pooled | | | +0.0011 [−0.0015, +0.0037] | 0.0100 (50) | |

Checks on these runs:
- base, base_g and exact are identical between the two runs of each set (differences 0 to 2e-16), as they must be,
  since they do not depend on the picks.
- The segstoi per-segment means equal `scores.json` to 1.3e-15.

Other policies (C256 − v3):
- solver_all_p_g: vb05 +0.0033, am02 −0.0007.
- shuffled_all_p_g: vb05 −0.0002, am02 −0.0003.

The prize in section 7 (v) is +0.003. The pooled point estimate here, +0.0011, is below it, but it is at 0.7, not at
C256's DEV threshold and policy.

### 3.7 Real against synthetic proxy

Not computed: it needs D9's DEV C256 − A figure.

## 4. Regression and exactness checks

- **C0** (smoke, 3 groups): passes.
  - The truth is (ks[11], ks[12]); `y_F` is 3 × 256 × 7 and finite; in-run utilities = `y_F` @ w(v3) to 2.8e-14.
  - Every array of the emulated K=32 file except `y_F` (25 arrays) equals the direct `--chain-k 32 --no-extra` run's,
    bit for bit.
  - Files: `work/v4-k256-prep/role3-calib/smoke/check.json`.
- **C1 and C2:** pass (`synr1/{vb05,am02}/check.json`).
  - The C0 checks hold on all records, with utilities to 5.7e-14.
  - The `x_e_` fields equal the emulate-out file, and the first 3 records of vb05 equal C0's.
- **C3:**
  - Densities against v3: the static GMM and the prior are bit-identical; the pair GMMs differ by at most 3.3e-11
    absolute and 1.8e-12 relative.
  - Offline v3 on `y_F` reproduces the in-run v3 pick and confidence exactly in every record of every run (482, 482,
    241, 243, 500, 500, 250, 250).
  - For synr1, the offline v3 pick on the first 32 rows equals the emulated K=32 pick (243/243, 250/250).
  - Fixups: vb05 [95, 190], am02 [6, 31], the same in td3; 8 runs, all applied; 0 approximate records remain.
  - **Exactness check:** 73 integrated C256 runs and 104 records compared. Top-K lists are identical, utilities differ
    by at most 3.3e-11 and confidences by at most 1.8e-12, and **0 picks differ**.
- **T4** (test of C3's picks file and C4's decoder path on 12 groups, with the K=64 refit standing in): passes.
- **C4:** the pre-check passes, and the self-check passes for 176/176 keys and 97/97 truths.
- **C5d:** all 8 commands rc 0 (`listen/listen.json`).

## 5. Deviations from PLAN.md (each recorded in the running log when decided)

1. **C3 uses D8's model although D8's regression check failed** (18:35, before any C256 pick on synthetic data was
   computed).
   - The failed check is the densities' bit-identity with v3; line D attributes it to the BLAS thread count.
   - Line C replaced that condition with a direct measurement: integrated one-group C256 searches compared with the
     offline application. 0 of 104 records differ in pick.
   - `calib_apply.model()` asserts that the densities are v3's to within a relative difference of 1e-9, with an
     identical prior.
   - Line D's failure itself stands.
2. **D9 does not exist** (line D stopped at D8). As a result:
   - G3 and G4 are not evaluable; figures at 0.7 are reported as descriptive only.
   - The real-vs-synthetic proxy comparison is not computed.
   - C5 as specified (k256-c256 at D9's threshold and policy) was not run.
   - Instead, **C5d** (19:05) ran the same four `syn_listen.py` runs with C256 at 0.7 under the tag `k256-c256-t0p7`.
     The `k32-v3` runs are PLAN.md's as specified.
   - C6 ran with C4 as its only dependency (PLAN.md: C4, C5, D9), and **C6b** re-ran it with the C5d section.
3. **Paths.**
   - Outputs: `work/v4-k256-prep/role3-calib/…` (as the task assigns), not `$P/{smoke,synr1,calib,ties,listen}`.
   - Code: `examples/dec04/v4-k256-prep/role3-calib/`.
   - PLAN.md's `tie_audio.py syn` is `tie_audio_syn.py` here, because line D's `tie_audio.py` implements only `dev`
     and belongs to line D.
4. **Queue.**
   - `jobqueue.py` is line D's copy plus `busy_cap`; line C runs 0 jobs while a registered evaluation runs, as
     section 2 asks. No pause occurred.
   - The extra test job T4 ran in the slot.
   - C3 took 18 min against PLAN.md's 5–15 min, because of the exactness check.
5. **Light tests outside the single slot** (17:36–18:00): C3's two picks tests (1.7 s CPU and a few seconds) and
   C6's code test (21.7 s). No decoder ran in them.
6. **Job P (power, prerequisite 4) was not run.** It is outside this role. Its inputs are in section 1 and in
   `results.json` `power_inputs`.
7. **Commits.** The parent session's WIP commits 548652a and 7217128 snapshotted earlier versions of this directory.
   Line C kept editing its own files after that and made no commit of its own.

## 6. Role-0 pseudo-hidden proxy: feasibility note (code reading only; nothing was run)

PLAN.md section 6 asks for a written note, no runs. Read: `examples/dec03/lsf-pair/lsf_solve.py` (`load_groups`,
`neighbour`, `fit_scales`), `examples/dec03/v4-k64/lsf_joint_k.py` (`main`, `solve_role`), `rerank_k.py`
(`fit_densities`, `cand_features`, `LAGS = (1, 3, 4)`), `scripts/group_key_audit.py` (`write_g192`).

**What the geometry would give.** With role 0 pseudo-hidden on DEV, the frame order around a hidden frame s is:
- role 3 at s−1, erased in DEV geometry;
- role 0 at s, hidden;
- role 1 at s+1, with j0–j4 exact, so its LSF bytes are exact.

The right anchor (role 1, lag 1) is decoded with LSF predictor memory taken from the hidden frame, as role 3's right
anchor (role 0 at s+1) is in the live geometry. The left anchor is role 1 at s−3 (lag 3). Role 3's live left
neighbour is role 2 at s−1, solved first, so the left side differs: the proxy's left neighbour is an erased frame.

**What a copied `load_groups` mode would need** (a new mode, e.g. `devr0`, in a copy of `lsf_solve.py`):
1. **Frames.** Role 0's keyed bytes j0–j10 go back to cipher (`payload[0::4, KEYED]`); role 1's j0–j4 are plain
   (ks[11:16]). Set `known[1::4, :5] = True` and nothing known for role 0. The record's truth is (ks[0], ks[1]);
   `G['ks'][11*r]` with r = 0 already gives this.
2. **Role 1's late bytes.** In every existing mode, role 1's j5–j10 are either plain (syn) or copied from the exact
   role-0 word before it (`main`'s `1 not in roles` step and `neighbour(1, s) = s − 1`).
   - With role 0 hidden there is no exact role-0 word, so the copy would take cipher bytes (or the hidden word with
     only j0/j1 hypothesised).
   - A fixed fill must be chosen, for example role 1's own previous word at s−4, whose late bytes are themselves
     copies.
   - The fill changes role 1's decode (excitation, gains) but not its LSF bytes. The LSF chain the search scores
     depends only on the LSF bits, the mode byte and predictor memory, so the search should be little affected. PCM
     comparisons (the audio-identical convention) would be affected.
3. **`neighbour(0, s) = s + 1`** fills role 0's unknown bytes from role 1's next word: j0–j4 exact, but j5–j10 are the
   fill of item 2, which is circular in the live definition. This must be defined explicitly.
4. **`main`** starts with `good[0::4] = True` (role 0 always exact). A role-0 mode needs `good[0::4] = False` until
   role 0 is solved; `solve_role` then sets `g2[0::4] = True`, as for any role.
5. **Group start.** Frame 0 is a role-0 frame, so the hidden frame would be the first frame of every decoded group,
   with reset predictor memory. Role 0 at s = 0 has no left anchor (s − 3 < 0), only a right anchor.
6. **Anchors and scales.** `solve_role`'s `exact = good & (slot % 4 != r) & (slot % 4 < 2)` gives only role-1 frames
   for r = 0, found at lag 1 (right) and lag 3 (left). `fit_scales` fits lag 1 on (role 0 → role 1) pairs and lag 3
   on (role 1 → next role 0) pairs, exactly these two ordered pair types. So the scales transfer as they are, with
   `--exclude-gids` for the scored capture, as now.
7. **Re-ranker densities.** `fit_densities` fits the static GMM on exact ACELP frames, and the pair GMMs on
   consecutive exact frames at lags 1, 3 and 4 (roles 0 and 1 only).
   - In DEV geometry (roles 2 and 3 erased), the consecutive good frames of a hidden role 0 give (role 0, role 1)
     pairs at lag 1 and (role 1, role 0) pairs at lag 3. These are the ordered types the densities were fitted on,
     and the same two a hidden role 1 gives, so no new density is needed.
   - For live role 3, the lag-1 pairs are (role 2, role 3) and (role 3, role 0), types the densities never saw. The
     proxy would therefore be closer to role 3 in decode geometry than in density coverage.
   - The v3 and C256 weights were fitted on role-1 DEV roles, so applying them to role 0 is itself a transfer, which
     is what the proxy would test.
8. **Nulls.** `--truth-deleted` and `--random-mask-null` are per role and need no change beyond items 1–4.

**Regression a later round would need:**
- The copied `lsf_solve.py` / `lsf_joint_k.py` with the new mode must reproduce the frozen outputs byte for byte in
  every existing mode (dev role 1, syn roles 2/3, synr1), as `setup.json` did for `lsf_joint_k.py`.
- A synthetic version of the new geometry (`synr0`: only role 1 j0–j4 known, role 0 hidden), run on the same
  synthetic groups as role 3, as C1/C2 did for synr1. The role-0 proxy is then itself calibrated against role 3
  before its DEV result is read.
- Then the DEV role-0 run on both captures, with the test capture excluded from scales and densities.
- Its truth-deleted null on DEV, and its tie classes (INACTIVE-coded roles) decoded for PCM identity.

**Feasibility.** It is feasible with a copied `load_groups` mode, a defined fill for role 1's late bytes, and a
changed initial good mask in `main`. About 490 role-0 DEV roles would be available, one per group, as for role 1. The
fill of item 2 and the erased left neighbour are the two places where it departs from role 3's live geometry. This
calibration's finding gives a reason to want it: the role-1 proxy churns more than role 3 in both directions
(section 3.3).

## 7. Files, jobs and CPU

Code: `examples/dec04/v4-k256-prep/role3-calib/`.

| file | purpose |
|---|---|
| `jobqueue.py`, `calib_jobs.py`, `calib_run.py` | line-C queue (cap 1, `busy_cap` 0, CPU stop 3.75 h) and job definitions |
| `check.py` | C0–C2 checks |
| `calib_apply.py` | C3: offline application, fixups, exactness check, picks file, listen joints |
| `tie_audio_syn.py`, `test_c4.py` | C4 and its test (T4) |
| `listen_run.py` | C5/C5d |
| `calib_analyse.py` | C6/C6b |
| `make_results.py` | builds `results.json` |
| `results.json` | the results JSON (copied from the job outputs) |

Outputs: `work/v4-k256-prep/role3-calib/`.

| output | contents |
|---|---|
| `smoke/` | C0 |
| `synr1/{vb05,am02}/` | `joint256.npz`, `joint32e.npz`, `check.json` |
| `calib/picks.npz` | SHA-256 af92b9bc…ce8 |
| `calib/apply.json`, `fixup-list.json`, `exact-list.json`, `calib/fixup/`, `calib/exact/` | C3 |
| `ties/syn.json`, `ties/syn.npz` | C4 |
| `listen/` | C5d: four run directories, `listen.json`, joint files |
| `calib/report.json` | C6b, the analysis |
| `calib/{driver.log,jobs.jsonl}`, `logs/` | queue logs |

Jobs (all under `nice -n 19`, one at a time, one BLAS thread):

| job | start–end (UTC) | wall s | CPU s |
|---|---|---|---|
| C0 | 17:34–17:35 | 60 | 36.5 |
| C1 | 17:35–18:12 | 2,204 | 1,780.1 |
| C2 | 18:12–18:43 | 1,823 | 1,759.9 |
| T4 | 18:43–18:43 | 40 | 37.7 |
| C3 | 18:43–19:02 | 1,101 | 1,076.2 |
| C4 | 19:02–19:02 | 20 | 12.5 |
| C6 | 19:02–19:02 | 30 | 21.0 |
| C5d | 19:05–19:11 | 361 | 356.3 |
| C6b | 19:11–19:11 | 30 | 21.4 |
| **line C** | | | **5,101.6 (1.42 h; stop at 3.75 h)** |

The light tests outside the queue added under 30 s of CPU. No job was paused.

## 8. Running log (UTC)

- 17:25–17:33 Read `../PLAN.md` (commit 19e222b), `examples/dec03/v4-k64/README.md`, `critique.json`
  `before_any_v4_freeze`, `lsf_joint_k.py`, `lsf_joint_w.py`, `wider_run.py`, `wider_analyse.py` (records, fixups),
  `analyse.py` (statistics, band rule, listen-prep, segstoi), `lsf-pair/lsf_solve.py` (`load_groups` synr1/syn,
  `neighbour`, `fit_scales`), `syn/syn_listen.py`, and line D's `../dev-k256/` notes and code (job queue,
  `tie_audio.py`, `dev_analyse.py` output keys, `check_model.py`). Line D's D1 and D2 were running (2 heavy processes);
  no `run_capture_eval2|run_check.sh|recover_carousel_keys` process.
- 17:34 Wrote `jobqueue.py` (line D's copy plus one parameter, `busy_cap`: line C runs 0 jobs while a registered
  evaluation runs, as PLAN.md section 2 asks; line D's queue keeps 1), `calib_jobs.py`, `calib_run.py` (cap 1, CPU stop
  1.5 × 2.5 h = 3.75 h), `check.py`. Started the line-C driver with C0 only.
- 17:35 **C0 smoke passed** (rc 0; wall 60 s; CPU 36.5 s, of which the K=256 search 23.4 s for 3 groups, the direct
  K=32 run 11.6 s). `work/v4-k256-prep/role3-calib/smoke/check.json`: the truth is (ks[11], ks[12]) in all 3 records;
  `y_F` is 3 × 256 × 7 and finite; the in-run utilities equal `y_F @ w(v3)` to 2.8e-14; every array of
  `synr1-vb05-e32.npz` except `y_F` (25 arrays) equals the direct `--chain-k 32 --no-extra` run's, bit for bit; the e32
  `y_F` is the first 32 rows of the K=256 `y_F`; `x_e_src` = 0 throughout. Projection: 23.4 s / 3 groups = 7.8 s per
  group, 250 groups ≈ 33 min per set (PLAN.md: 35 min nominal, 45 upper).
- 17:35 Enabled C1 and C2 (one at a time in the single line-C slot).
- 17:36–17:41 Wrote `calib_apply.py` (C3). Light test (1.7 s CPU, no decoder) with the K=64 refit standing in for C256
  on the existing role-2/3 data: the fixup list it derives is vb05 [95], am02 [31], vb05-td3 [95], am02-td3 [31], equal
  to `work/v4-k64/wider/fixup-list.json`'s K=256 entries; the offline v3 pick on `y_F` equals the in-run pick in
  482/482, 482/482, 241/241, 500/500, 500/500, 250/250 records (vb05, vb05-td3, vb05-td2, am02, am02-td3, am02-td2),
  confidence difference 0.0. A second light test (no decoder) applied the existing refit fixups: every fixup role-2 pick
  equals the offline refit pick (asserted). These two tests ran outside the queue slot while C1 held line C's slot
  (light, a few seconds of CPU, no decoder; a minor deviation from "light jobs only inside a free slot", as line D also
  recorded).
- 17:41 Wrote `tie_audio_syn.py` (C4, PLAN.md's `tie_audio.py syn`; line D implemented only the `dev` mode) and
  `test_c4.py`; added job T4 (a test of C3's picks file and C4's decoder path on 12 groups, with the K=64 refit
  standing in for C256). T4 runs the decoder, so it is a queue job; it runs in line C's slot after C2.
- 17:45 Wrote `listen_run.py` (C5) and `calib_analyse.py` (C6). Readings of PLAN.md that its text leaves open, fixed
  here before any C3–C6 output exists (no C256 model exists yet; C1 is at group 60 of 250):
  - **Bootstrap.** Stratified group bootstrap (`sboot` in `calib_analyse.py`): units (set, gid), the multinomial draw
    made within each set, B = 10,000, seed 20261204, percentile 95%. This is line D's reading of "stratified by
    capture" (analyse.gboot itself is not stratified). Roles of one group (role 1 of the synr1 run, roles 2 and 3 of the
    normal run) share a unit, so Δ_r1 − Δ_3 has a joint interval.
  - **Matched groups.** Every record of the role in the joint files of gid 0–249 (each Δ_X over its own records); the
    role-1 and role-3 record sets need not coincide group for group.
  - **Mechanism.** The truth table rank is `x_truth_rank` of the run that gives B256 (for role 3: in the context of v3's
    K=256 role-2 pick). Role-3 records whose C256 context differs (fixed-up groups) are counted and reported.
  - **G3** is decided on the pooled point estimate (PLAN.md's G3 text); per-set values are reported, not used.
  - **G4** is decided per null run (vb05-td3, am02-td3 for role 3; vb05-td2, am02-td2 for role 2), each needing both
    conditions, as the K=64 round's (d) evaluated its synthetic nulls (`analyse.go_stop`); pooled figures reported.
  - **eSTOI** (descriptive): per set, the k256-c256 run with C256's DEV policy (audio scoring) minus k32-v3's
    solver_p_g at 0.7, 10-group blocks (analyse.gboot on gid // 10); pooled over sets with the stratified block
    bootstrap; the per-block standard deviation is the SD of the 10-group block means of that difference.
  - **f_C, l_C** are C256's role-3 fixed and lost counts over v3_32 (exact) on all role-3 records of the normal runs;
    p_f and p_l divide by 491 as PLAN.md writes them (the actual role-3 count is reported beside).
- 17:58 Machine load rose to about 9 (other workflows' jobs and recordings at nice 10, not this workflow's); C1 slowed
  from 7 to about 14 s per group. Nothing of theirs was touched.
- 18:00 Light code test of `calib_analyse.py` (21.7 s CPU, no decoder, outside the slot as above) on stand-in files in
  the scratch directory: the K=64 refit as "C256", vb05/am02 role-2 records relabelled as fake role-1 records, hits =
  exact, a stand-in D9 file with threshold 0.7. Every section ran. As a check of the plumbing, the stand-in reproduces
  the K=64 round's published K=256 readings: role-3 fixes over K=32 7/0 with truth table ranks 33–157, the refit's
  role-2 losses with truth at table rank 0 (vb05 gid 84, 95; am02 gid 31), v3's K=32 td3 acceptance 0.830 on vb05.
  None of these stand-in figures is a result of this round.
- 18:12 **C1 (synr1 vb05) done**, rc 0, wall 2,204 s, CPU 1,780 s (7.3 s per group; PLAN.md 35–45 min). 243 role-1
  records (7 of the 250 groups have no ACELP frame in role 1). `synr1/vb05/check.json` passes: truth (ks[11], ks[12])
  in every record; `y_F` 243 × 256 × 7, finite; in-run utilities = `y_F @ w(v3)` to 5.7e-14; the `x_e_` fields equal the
  K=32 emulate-out file; `x_e_F` and the e32 `y_F` are the first 32 rows of `y_F`; `top_keys` prefixes equal; its first
  3 records equal C0's smoke output on every array. C2 (am02) started 18:12. Line D: D8 (the C256 model) started 18:07.
- 18:23 **Line D's D8 failed its regression check** (`work/v4-k256-prep/dev-k256/model/check.json`): the K=256 refit's
  densities are not bit-identical to v3's. Line D diagnosed the cause as the BLAS thread count (PLAN.md's one-thread
  prefix against the multi-threaded environment v3 was fitted in) and stopped its line (D6 not started, so D9, C256's
  DEV threshold and policy, will not exist). Light comparison here (`calib_apply.density_diff`): the static GMM and the
  prior are bit-identical; the pair GMMs differ by at most 3.3e-11 absolute, 1.8e-12 relative (largest in
  `pair4.precisions_cholesky_`).
- 18:35 **Deviation (line C), decided before any C256 pick on synthetic data was computed.** PLAN.md's C3 needs D8,
  and relies on D8's check for the offline application softmax(`y_F` @ w_C256) to be exact (`y_F` was computed under
  v3's densities). The only C256 model that exists is D8's. Line C uses it, as produced (SHA-256 recorded in
  `calib/apply.json`), and replaces the failed bit-identity condition by a direct measurement: `calib_apply.py exact`
  runs integrated one-group C256 searches (C256's own densities inside the search, `lsf_joint_k.py ... --rerank C256
  --chain-k 256`) for every group whose offline C256 pick differs from v3_32's or B256's in the synr1 run (role 1) or
  the normal run (roles 2, 3), plus gids 0–2 of each set, and compares all 256 utilities, the pick and the confidence
  with the offline values; any record whose integrated pick differs is replaced by the integrated one and counted.
  `model()` now asserts only that the densities are v3's up to rounding (relative difference < 1e-9, prior identical).
  The reasons: a 1e-12 relative density difference moves utilities by about 1e-12, far below any pick margin, and the
  check measures this instead of assuming it; the calibration (prerequisite 3) is about the C256 recipe, which D8's
  weights are. What this does not change: line D's failure stands, no round outcome (section 9) follows from line C, and
  without D9 the DEV-threshold parts of section 6 (G3, G4, C5's k256-c256 eSTOI, the real-vs-synthetic comparison)
  cannot be computed as specified; `calib_analyse.py` then reports G3 and G4 as not evaluable (with descriptive
  figures at 0.7, not used for any decision) and skips C5.
- 18:43 **C2 (synr1 am02) done**, rc 0, wall 1,823 s, CPU 1,760 s; 250 role-1 records; `synr1/am02/check.json` passes
  (same checks as C1; utilities to 5.7e-14). **T4 passed** (CPU 37.7 s): the stand-in picks file builds with r1 runs;
  `tie_audio_syn.py`'s pre-check passes (truth-key PCM of the sweep build equals the stock decoder's, 19,200 samples, vb05
  gids 0–2); its context self-check passes for all 12 decoded keys and 12 truths (the chain score recomputed from each
  decode equals the saved `top_chain` up to whole BER terms); on the am02 tie groups (stand-in picks) it finds
  LSF-equivalent wrong picks, some PCM-identical and some not. C3 started 18:43.
- 19:02 **C3 done**, rc 0, wall 1,101 s, CPU 1,076 s (PLAN.md 5–15 min; the extra is the exactness check). Model:
  `work/v4-k256-prep/dev-k256/model/model-k256-signed-nostatic.pkl`, SHA-256 8911a0aa…9eab. Fixup list (groups where
  C256's role-2 pick differs from v3's in-run K=256 role-2 pick): vb05 [95, 190], am02 [6, 31], and the same groups in
  the td3 runs; all 8 one-group runs done, each run's role-2 pick equal to the offline C256 pick (asserted, confidence
  within 1e-9); 0 approximate records remain. **Exactness check:** 73 integrated one-group C256 runs (46 synr1, 27
  normal); 104 records compared (every role-1 and role-2 record of those groups, and each role-3 record whose context
  equals the K=256 run's): top-K lists identical in all; utilities differ by at most 3.3e-11, confidences by at most
  1.8e-12; **0 picks differ**. So the offline C256 application equals C256 with its own densities on every compared
  record. Offline v3 on `y_F` reproduces the in-run v3 pick and confidence exactly in every record of every run (482,
  482, 241, 243, 500, 500, 250, 250); for synr1 the offline v3 K=32 pick on the first 32 rows equals the emulated K=32
  pick and confidence in 243/243 and 250/250. C4 started 19:02.
- 19:02 **C4 done** (rc 0, CPU 12.5 s): 176 wrong picks decoded with 133 truth decodes; pre-check passes; context
  self-check 176/176 keys and 97/97 listed truths. **C6 done** (rc 0, CPU 21 s; D9 missing, so G3 and G4 not
  evaluable and no eSTOI section). Results in the sections below.
- 19:05 **Second deviation: a descriptive eSTOI run (C5d) and a re-run of the analysis (C6b).** PLAN.md's C5 runs C256
  at D9's threshold and policy, which do not exist. Section 7 needs C5's per-block standard deviation (for the
  non-inferiority sizing), so line C runs the same four syn_listen.py runs with C256 at v3's threshold 0.7 instead,
  under the tag `k256-c256-t0p7` (the `k32-v3` runs are PLAN.md's as specified and stay valid if D9 appears later),
  and compares C256's solver_p_g with v3's solver_p_g. It is descriptive and decides nothing. C6b re-runs
  `calib_analyse.py` to add that section and a descriptive reading of the usability rule for the secondary variants
  (v3_64 and B256; not a decision). Decided before any eSTOI output existed.
- 19:11 **C5d done** (rc 0, wall 361 s, CPU 356 s; all 8 commands rc 0). **C6b done** (rc 0, CPU 21 s): adds the
  descriptive eSTOI section and the descriptive usability reading of v3_64 and B256 (section 3). The queue reported
  "queue done; failed: []" at 19:11:49 after `calib/driver.stop` was touched; no line-C process remains. Line C
  used 5,101.6 s of queue CPU in total.
- 19:15 `make_results.py` wrote `results.json`. A first run stopped on a key name of `apply.json`, and the key was
  corrected in `make_results.py`. Every figure in it is copied from `calib/report.json`, `calib/apply.json`,
  `ties/syn.json`, the check files and `calib/jobs.jsonl`. Sections 1–7 of this file were written from the same files.
