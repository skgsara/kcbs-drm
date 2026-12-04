# v4-k256-prep · prerequisite 2: how LSF-identical keys are scored

> **DRAFT: not frozen, not registered; needs the owner's go-ahead.** Development data only. Nothing here freezes
> a listener, registers a test or changes a decision rule of `../PLAN.md`.

**Role.** PLAN.md section 5, using existing outputs only: the v4-k64 round's DEV runs (`work/v4-k64/dev32`,
`dev64`, `devtd32`, `devtd64` and its fold-feature pickles) and its K=256 stage (`work/v4-k64/wider`). The role:
- count, per set and K, the wrong picks that decode to the truth's LSF vectors;
- recompute the band-rule threshold and v2's policy rule under each scoring convention;
- implement the convention the plan fixed, and report all of them.

**What was not done here.** No decoder was run and no heavy job was started. So the audio-identical convention
(PCM bit-identity) is not measured. It needs `tie_audio.py`, job D5 (line D) for DEV and job C4 (line C) for
synthetic data. Until then audio-identical is bounded role by role: exact ≤ audio ≤ lsf.

## Answer in brief

1. **What the LSF-identical keys are.**
   - On every role of these data, a role has keys LSF-equivalent to its truth exactly when every one of its ACELP
     frames is INACTIVE-coded (mode bytes 0x74–0x77). The rule holds both ways:
     - DEV: 47 roles out of 490;
     - am02: 4 role-2 and 4 role-3 roles out of 500 each;
     - vb05: none.
   - Each such class has exactly 8 keys, which differ only in the low 3 bits of k1.
   - On DEV, where the decodes are saved, the class members decode to identical LSF vectors on all 60 frames of the
     group, not only on the role's frames.
2. **Wrong picks that decode to the truth's LSF vectors.**
   - DEV: 30 of 84 (A, K=32), 30 of 80 (B, K=64) and 30 of 79 (C64, K=64). By capture: dev1246 10 of 47, 48 and 47;
     dev0448 20 of 37, 32 and 32.
   - vb05: 0 at every K.
   - am02, 500 groups at K=32 and K=64: 3 per role.
   - am02 at K=256 (first 250 groups): 2 per role. They are the same groups as at K=64.
   - No K resolves them: A and C64 make the same pick on 46 of the 47 DEV tie roles.
3. **Band-rule threshold and policy.**
   - **Exact scoring:** threshold 0.7 for A, B and C64. The policy is solver_p_g; correct among rejected is
     0.286 for A, 0.276 for B and 0.300 for C64.
   - **LSF-equivalent scoring:** threshold 0.0 for all three. Every role is accepted, so solver_p_g equals
     solver_all_p_g. If the rule were instead read at 0.7, correct among rejected would be 0.686, 0.645 and 0.650,
     which gives solver_all_p_g. This reproduces the critique's statement.
   - **Audio-identical scoring (the adopted convention for these rules):** pending D5. Its threshold lies between
     the two above. It is very sensitive to the PCM result:
     - for A, 2 PCM-identical tie picks (both in the 0.6–0.7 band) move it to 0.5, and 9 move it to 0.0;
     - for C64, 3 and 10.
4. **Consequence for the plan's fixed rules (descriptive dry run at K=64, with C64 standing in for C256).**
   - Every threshold below 0.7 fails (d): C64's truth-deleted acceptance is 0.663 at 0.6, 0.784 at 0.5 and 1.000 at
     0.0, against the Wilson upper bound 0.627 of A at 0.7.
   - If all ties are PCM-identical, (c) also fails: −0.024.
   - So unless D5 finds the ties almost all PCM-distinct, the audio-identical band rule will very likely lower the
     K=256 threshold, and (d256) will then fail by construction. That would make the round outcome STOP, whatever
     K=256 does to top-1. Nothing is changed here. The rules are as PLAN.md fixed them; this is a reading of how
     they interact.
5. **A pointer, not a measurement.**
   - The key byte k1 masks payload byte p3. `lsf_joint_k.decode_real` writes it at frame column 4, and column 0 is
     the mode byte.
   - A repository note states that the lowest bit of p3 in INACTIVE GSC frames is `IND_GSC_ATTACK`
     (`docs/received-hq-blind-recovery-handoff-2026-11-30.zh.md`, section 2.2, item 4).
   - The plaintext prior also differs inside every decoded class, which shows those bits are not uniformly
     distributed in real streams.
   - If the note is right, the tied keys change a decoded flag, and their PCM would differ, which would make audio
     equal exact. D5 decides.

## Method

### Conventions (`conventions.py`)

| convention | a pick is right iff | used for (PLAN.md section 5, fixed) |
|---|---|---|
| exact | (k0, k1) = truth | key recovery: (b256), fixed/lost counts, synthetic top-1, section-7 endpoint |
| lsf | exact, or the whole-group decode gives the truth's LSF vectors on every ACELP frame of the role | reported only |
| audio | exact, or lsf-equivalent and int16 PCM bit-identical to the truth's over all 60 frames, same context | listening rules: band-rule threshold, policy, correct among accepted/rejected, (c256); and (b256)'s second reading |

- `pick_audio_ok` returns None while a tie has no PCM comparison.
- `audio_sensitivity` gives the band rule under none or all ties PCM-identical, and the fewest PCM-identical tie
  picks per reachable threshold.
- The band table, band rule (floor 0.40, scanned from the top), `prop` (Wilson), `gboot`, `diff_prop` and
  `mcnemar` are the frozen `examples/dec03/v4-k64/analyse.py` functions, imported read-only. The policy rule is
  analyse.py's: solver_all_p_g iff at least half of the roles rejected at the band threshold are right; with
  nothing rejected it returns solver_p_g, which then equals solver_all_p_g.

### DEV (`lsf_identical.py dev`)

**Variants.**
- A, B and C64 are recomputed with analyse.py's own fold code (`cv_rows`, `fit_w`, `apply_w`) from
  `work/v4-k64/analyse/cvfold-{dev1246,dev0448}.pkl`:
  - A is the v3 recipe at K=32;
  - B uses the K=32 weights on K=64 lists;
  - C64 is the K=64 refit on K=64 lists, the round's chosen C.
- Checks, all true:
  - A's per-role confidences and hits equal `work/dec03-rerank/rerank-cv-v3.json` exactly, for both captures;
  - for A, B and C, pooled top-1, band-rule threshold and truth-deleted acceptance at 0.7 equal
    `examples/dec03/v4-k64/results.json`;
  - the picks equal the critique's `work/v4-k64/critique/dev-per-role.npz` role for role.

**Classes.**
- The decoded class of each role is taken from the K=64 candidate pickles. A listed key is in the class iff
  `real[:, slots]` equals the truth's, with NaN equal to NaN (the critique's `lsf_ok` test).
- Checks over the 490 roles:

  | check | result |
  |---|---|
  | truth listed at K=64 / K=32 | 470 / 462 |
  | K=32 pickle class equals the first 32 of the K=64 class | 462 of 462 |
  | class members (truths included) | 792 = 470 + 46 × 7 |
  | members equal to the truth on all 60 frames | 792 of 792 |
  | members tied with the truth in table score | 792 of 792 |
  | `x_td_n_equiv` of the truth-deleted run equals the decoded class size | 470 of 470 |
  | `x_td_n_flagdiff` = 0 | every role |
  | truth-deleted candidates decoding to the truth's LSF vectors | 0 in 470 roles (pickle check) |
  | in-run `x_td_full_eq_slots` | 0 in every role |

**Per-pick LSF decision.**
1. Exact: right.
2. Truth listed: decoded class.
3. Truth-deleted class size 1: not equivalent.
4. Table score different from the truth's: not equivalent. This is valid here because every class member ties in
   table score and no flag differs.
5. Otherwise undecidable.

For A, the 490 picks were decided as follows: 406 exact, 64 decoded, 19 by class size 1, 1 by table score, 0
undecidable. B and C64 also have 0 undecidable.

### Synthetic data (`lsf_identical.py syn`)

**No pickles.** The synthetic candidate pickles were deleted after the critique (their hashes are in
`critique.json`), so the classes are inferred: a listed key is in the class iff its table score equals the truth's
and its feature row equals the truth's in the columns that come from the decode alone (chain, static, pair, nber,
ninv). The prior column differs inside a class and is not compared. The rule was checked four ways:
- on DEV it equals the decoded class in 470 of 470 roles;
- the inferred class size equals the truth-deleted runs' `x_td_n_equiv` in every role with the truth listed:

  | data | vb05 | am02 |
  |---|---|---|
  | K=64 round, 500 groups | 942 of 942 | 990 of 990 |
  | K=256 stage, K=64 | 465 of 465 | 496 of 496 |
  | K=256 stage, K=256 | 471 of 471 | 497 of 497 |

- the inferred wrong-but-equivalent counts equal the critique's decoded counts (`critique/lsfeq.json`): vb05
  [0, 0, 0] for both roles and am02 [3, 3, 3] for both roles, for v3 at K=32, v3 at K=64 and the refit at K=64;
- the table-score tie counts equal `wider.json` `wrong_pick_table_tie_with_truth` (am02 2 per role, vb05 0).

**Picks.**
- K=32 and K=64: `work/v4-k64/{set}/joint64.npz`, where K=32 is the in-run exact emulation `x_e_*`, plus the
  critique's `feat-{set}.npz` (the refit at K=64).
- K=256: `wider_analyse.records`, with v3 in-run and the refit offline, fixups applied (0 approximate roles left).
- Mode bytes are `work/syn/{set}/syn.npz` `plain[g, r::4, 0]`.

### Statistics

- Paired differences: `analyse.gboot` (B = 10,000, seed 20261204, units (capture, gid)). PLAN.md asks for
  stratification by capture, which `analyse.gboot` does not do, so a stratified copy (`gboot_strat`) is reported
  beside it. The two agree to 4 decimals here.
- Exact McNemar test; Wilson intervals.

### CPU and slots

- In the final runs: dev 8.3 s, syn 3.8 s, report 0.4 s. That is light by the plan's definition (under 60 s, no
  decoder).
- Each run waited until fewer than 3 processes of this workflow were running (1 while a registered evaluation
  runs). Line D's two K=256 jobs were running throughout, and the first run waited 20 s for a third process to end.
  The log is `work/v4-k256-prep/lsf-identical/jobs.jsonl`.

## Results

### 1. Tie classes

| | dev1246 | dev0448 | vb05 r2 / r3 | am02 r2 / r3 |
|---|---|---|---|---|
| roles | 293 | 197 | 487 / 487 | 500 / 500 |
| truth-deleted class size 8 (tie roles) | 14 | 33 | 0 / 0 | 4 / 4 |
| tie roles with truth at table rank < 32 / < 64 / < 256 | 14 / 14 / 14 | 32 / 32 / 33 | – | 4 / 4 / 4 |
| roles whose ACELP frames are all INACTIVE | 14 | 33 | 0 / 0 | 4 / 4 |
| of those, tie roles | 14 | 33 | – | 4 / 4 |
| key XOR truth of class members | 0x0001–0x0007, once each per class | same | – | same |
| prior feature differs inside the class | 14 of 14 (decoded) | 32 of 32 (decoded) | – | 4 of 4 / 4 of 4 (inferred; 5 distinct values among the 8 keys in each) |

- **Mode bytes.** The ACELP frames of the DEV tie roles carry 0x74, 0x75, 0x76 and 0x77. By frame:
  - dev1246: 0x76 157, 0x77 22, 0x74 15, 0x75 2;
  - dev0448: 0x76 380, 0x77 69, 0x74 28, 0x75 1.
- **Synthetic tie roles.** These are am02 gids 17, 18, 363 and 364, roles 2 and 3, with mode bytes 0x74–0x77.
  - Their classes are the 8 keys sharing the truth's high 13 bits, e.g. 2864–2871 for gid 17 role 2.
  - v3 at K=32 and K=64 and the refit at K=64 make the same picks there:
    - gid 17: role 2 picks 2865 (truth 2867, conf 0.556), role 3 picks 24771 (truth 24773, conf 0.417);
    - gid 18: role 2 2530 (2528, 0.404), role 3 39169 (39171, 0.647);
    - gid 363: both roles right (conf 0.640 and 0.608);
    - gid 364: role 2 9145 (9151, 0.464), role 3 44759 (44757, 0.627).
  - None of them reaches 0.7.
- **The one DEV tie role with the truth beyond K=64** is dev0448 gid 965 (table rank 88). It is listed at K=256,
  so at K=256 all 47 DEV tie roles will have their class listed.

### 2. Wrong picks that decode to the truth's LSF vectors

| data | role | K | variant | roles | wrong (exact) | of which LSF-equivalent |
|---|---|---|---|---|---|---|
| dev1246 | 1 | 32 | A | 293 | 47 | 10 |
| dev1246 | 1 | 64 | B | 293 | 48 | 10 |
| dev1246 | 1 | 64 | C64 | 293 | 47 | 10 |
| dev0448 | 1 | 32 | A | 197 | 37 | 20 |
| dev0448 | 1 | 64 | B | 197 | 32 | 20 |
| dev0448 | 1 | 64 | C64 | 197 | 32 | 20 |
| DEV | 1 | 256 | any | 490 | not available yet (PLAN.md D1–D4, line D) | – |
| vb05, 500 groups | 2 / 3 | 32 | v3 | 487 | 24 / 40 | 0 / 0 |
| vb05, 500 groups | 2 / 3 | 64 | v3 | 487 | 25 / 35 | 0 / 0 |
| vb05, 500 groups | 2 / 3 | 64 | refit | 487 | 25 / 35 | 0 / 0 |
| vb05, first 250 | 2 / 3 | 64 | v3 | 241 | 16 / 17 | 0 / 0 |
| vb05, first 250 | 2 / 3 | 256 | v3 | 241 | 15 / 13 | 0 / 0 |
| vb05, first 250 | 2 / 3 | 256 | refit | 241 | 16 / 13 | 0 / 0 |
| am02, 500 groups | 2 / 3 | 32 | v3 | 500 | 19 / 10 | 3 / 3 (gids 17, 18, 364) |
| am02, 500 groups | 2 / 3 | 64 | v3 | 500 | 19 / 9 | 3 / 3 |
| am02, 500 groups | 2 / 3 | 64 | refit | 500 | 19 / 9 | 3 / 3 |
| am02, first 250 | 2 / 3 | 64 | v3 | 250 | 10 / 5 | 2 / 2 (gids 17, 18) |
| am02, first 250 | 2 / 3 | 256 | v3 | 250 | 10 / 4 | 2 / 2 |
| am02, first 250 | 2 / 3 | 256 | refit | 250 | 11 / 4 | 2 / 2 |

- **DEV gids of the LSF-equivalent wrong picks** (the same 30 in A, B and C64):
  - dev1246: 177, 178, 179, 411, 425, 512, 513, 598, 672, 674;
  - dev0448: 351, 353, 355–358, 360–362, 364, 365, 691, 706, 783, 854, 878, 888, 936, 966, 972.
- **DEV tie roles (47) by variant:**
  - A: 14 exact, 30 LSF-equivalent wrong, 3 wrong outside the class (dev1246 27 and 52; dev0448 965, truth
    unlisted). B and C64 have the same counts.
  - Confidence of A's tie-role picks: minimum 0.229, quartiles 0.416, 0.507 and 0.649, maximum 0.778.
  - 6 tie-role picks are accepted at 0.7. Two of them are LSF-equivalent wrong picks: dev1246 gid 178 (0.778) and
    dev0448 gid 353 (0.774 in A, 0.776 in C64).
- **Synthetic tie picks:** none is accepted at 0.7. So synthetic correct among accepted at 0.7 is the same under
  every convention.
  - am02 role 3 at K=256 (v3): 245 of 247 = 0.992 under exact, lsf and audio alike.
  - vb05 role 3 at K=256 (v3): 227 of 233 = 0.974.

### 3. Band-rule threshold and policy rule (DEV, pooled 490 roles)

Bands, fraction correct (n):

| variant, scoring | ≥ 0.9 | 0.8–0.9 | 0.7–0.8 | 0.6–0.7 | 0.5–0.6 | < 0.5 | threshold | policy at threshold (correct among rejected) | policy if read at 0.7 |
|---|---|---|---|---|---|---|---|---|---|
| A exact | 0.953 (385) | 0.500 (12) | 0.565 (23) | **0.318** (22) | 0.400 (15) | 0.212 (33) | **0.7** | solver_p_g (20/70 = 0.286) | solver_p_g |
| A lsf | 0.953 | 0.500 | 0.652 | 0.727 | 0.667 | 0.667 | **0.0** | solver_p_g = solver_all_p_g (none rejected) | solver_all_p_g (48/70 = 0.686) |
| B exact | 0.974 (379) | 0.500 (18) | 0.647 (17) | **0.318** (22) | 0.333 (21) | 0.212 (33) | **0.7** | solver_p_g (21/76 = 0.276) | solver_p_g |
| B lsf | 0.974 | 0.500 | 0.765 | 0.727 | 0.524 | 0.667 | **0.0** | solver_p_g = solver_all_p_g | solver_all_p_g (49/76 = 0.645) |
| C64 exact | 0.969 (383) | 0.500 (16) | 0.727 (11) | **0.308** (26) | 0.474 (19) | 0.200 (35) | **0.7** | solver_p_g (24/80 = 0.300) | solver_p_g |
| C64 lsf | 0.969 | 0.500 | 0.909 | 0.654 | 0.684 | 0.629 | **0.0** | solver_p_g = solver_all_p_g | solver_all_p_g (52/80 = 0.650) |
| any, audio | pending D5 | | | | | | 0.7 ≥ thr ≥ 0.0 | | |

**Audio sensitivity.** These are the fewest PCM-identical tie picks, placed where they help most, that move the
audio band-rule threshold. Each band below 0.40 needs ⌈0.4 n⌉ − (exact right) of its own LSF-equivalent wrong
picks.

| variant | LSF-equivalent wrong picks by band (0.7–0.8 / 0.6–0.7 / 0.5–0.6 / < 0.5) | to reach 0.5 | to reach 0.0 |
|---|---|---|---|
| A | 2 / 9 / 4 / 15 | 2 | 9 |
| B | 2 / 9 / 4 / 15 | 0.6 needs 2, 0.5 needs 4 | 11 |
| C64 | 2 / 9 / 4 / 15 | 3 | 10 |

### 4. Accept statistics (DEV, pooled)

- **At 0.7, exact scoring.** Correct among accepted is 386/420 = 0.919 for A, 389/414 = 0.940 for B and
  387/410 = 0.944 for C64.
- **At 0.7, lsf scoring.** 388/420 = 0.924, 391/414 = 0.944 and 389/410 = 0.949.
- **At the lsf band threshold 0.0.** Accepted 490/490. Correct among accepted is 436/490 = 0.890 (A),
  440/490 = 0.898 (B) and 441/490 = 0.900 (C64).
- **Truth-deleted acceptance (fold model, out of sample).**
  - At 0.7, under every convention: A 286/490 = 0.584, B 268/490 = 0.547, C64 276/490 = 0.563.
  - At the lsf threshold 0.0: 490/490 for all three.
  - Null picks are wrong under all three conventions: no truth-deleted candidate decodes to the truth's LSF
    vectors.
- **Natural misses accepted (truth not listed).**
  - At 0.7: A 21/28, B 11/20, C64 10/20.
  - At the lsf threshold 0.0: all of them.
- **Top-1 by capture:**

  | variant | exact | lsf |
  |---|---|---|
  | A | 246/293 and 160/197 = 0.829 pooled | 256/293 and 180/197 = 0.890 |
  | B | 245 and 165 = 0.837 | 255 and 185 = 0.898 |
  | C64 | 246 and 165 = 0.839 | 256 and 185 = 0.900 |

### 5. Paired comparisons (DEV, pooled)

| comparison | exact | lsf |
|---|---|---|
| C64 − A | +0.0102 [−0.0041, +0.0245], 9 fixed / 4 lost, p 0.27 | identical: +0.0102 [−0.0041, +0.0245], 9 / 4 |
| B − A | +0.0082 [−0.0061, +0.0224], 8 / 4, p 0.39 | identical |
| C64 − B | +0.0020 [0.0000, +0.0061], 1 / 0, p 1.0 | identical |

- The stratified bootstrap gives the same bounds.
- The scoring convention does not change any top-1 difference at K ≤ 64, because the variants pick the same keys
  on the tie roles (A and C64 on 46 of the 47). The exact and audio readings of (b) therefore cannot disagree at
  K=64.

### 6. Dry run of PLAN.md section 4 at K=64 (descriptive; C64 stands in for C256)

| scenario | C64 threshold | (b) exact and audio lower bounds | (c) C64 at threshold − A at 0.7 | (d) C64 td acceptance at threshold vs A's Wilson upper 0.627; paired C64 − A |
|---|---|---|---|---|
| no tie PCM-identical (audio = exact) | 0.7 | −0.0041 and −0.0041: fails | 0.944 − 0.919 = +0.025: passes | 0.563; −0.020 [−0.055, +0.016]: passes |
| all ties PCM-identical (audio = lsf) | 0.0 | −0.0041 and −0.0041: fails | 0.900 − 0.924 = −0.024: fails | 1.000; +0.416 [+0.371, +0.459]: fails |

By threshold, for C64 (A's td acceptance at 0.7 is 0.584):

| threshold | accepted | correct among accepted, exact / lsf | (c) diff, exact / lsf | td acceptance | paired td C64 − A | (d) |
|---|---|---|---|---|---|---|
| 0.7 | 410 | 0.944 / 0.949 | +0.025 / +0.025 | 0.563 | −0.020 [−0.055, +0.016] | passes |
| 0.6 | 436 | 0.906 / 0.931 | −0.013 / +0.007 | 0.663 | +0.080 [+0.041, +0.118] | fails |
| 0.5 | 455 | 0.888 / 0.921 | −0.031 / −0.003 | 0.784 | +0.200 [+0.161, +0.241] | fails |
| 0.0 | 490 | 0.839 / 0.900 | −0.080 / −0.024 | 1.000 | +0.416 [+0.371, +0.459] | fails |

The band rule's 0.40 floor and the null criterion (d) pull in opposite directions. Lower bands full of
audio-correct tie picks pass the floor, and the threshold they then set accepts more null roles. This is recorded
for the round's decision, not acted on.

### 7. Truth-deleted nulls

- In the K=64 round's synthetic nulls (vb05-td2, vb05-td3, am02-td2, am02-td3; 487, 487, 500 and 500 roles) and in
  the K=256 stage's nulls, no truth-deleted candidate decodes to the truth's LSF vectors (in-run
  `x_td_full_eq_slots` = 0), and no flag differs.
- Null acceptance therefore depends on the convention only through the threshold.

## Decision rules of the plan that concern prerequisite 2

| rule (PLAN.md) | status |
|---|---|
| Exact scoring for key recovery | implemented (`conventions.py`). At K ≤ 64 the top-1 differences are the same under every convention |
| Audio-identical scoring for threshold, policy, correct among accepted/rejected, (c256) | implemented. **Value pending D5** (DEV) and C4 (synthetic); bounded by exact (threshold 0.7, solver_p_g) and lsf (threshold 0.0, accept all) |
| All three conventions reported for every figure | exact and lsf: done. Audio: pending, with bounds and the sensitivity table |
| Share of DEV tie roles whose ties are PCM-identical; SNR and differing frames of the others | pending D5. `lsf_identical.py dev --with-pcm` reads line D's `work/v4-k256-prep/dev-k256/ties/dev.npz` once it exists. The DEV decode context does not depend on K, so D5's K=256 decodes cover the K=32/64 picks |
| Whether the differing bits sit only on INACTIVE-coded roles | **yes**: 47 of 47 DEV tie roles and 8 of 8 synthetic tie roles have only INACTIVE ACELP frames; conversely every INACTIVE-only role is a tie role; the bits are the low 3 of k1 |
| (b256), (c256-DEV), (d256-DEV) | not evaluable here: no K=256 DEV output existed. A K=64 dry run is in section 6 |

## Deviations and choices

1. **Synthetic LSF equivalence was inferred, not decoded.** PLAN.md has C4 decide it by decoding. This role must
   not run the decoder, so the inference rule was used and validated four ways (Method). C4 is still needed for
   PCM, for the C256 picks and for the `synr1` role-1 picks. `syn-ties.json` lists every synthetic tie class for
   that use.
2. **No PCM.** The audio convention is pending throughout, by the role's no-heavy-compute rule. `--with-pcm` is
   off for every output here.
3. **Log location.** The jobs log to `work/v4-k256-prep/lsf-identical/jobs.jsonl`, not `$P/dev/` or
   `$P/calib/jobs.jsonl`. These light jobs are not run by either queue driver, and writing into the drivers' logs
   could interleave with them.
4. **Bootstrap.** `analyse.gboot` is not stratified, although PLAN.md section 4 describes it as stratified. Both
   are reported, and they are equal here.
5. **Policy at threshold 0.0.** The rule as analyse.py codes it returns solver_p_g, which PLAN.md section 4 notes
   equals solver_all_p_g. The critique's "flips the policy rule" is the same rule read at 0.7. Both are reported.
6. **Slot discipline.** These light jobs were counted as workflow processes and started only with fewer than 3
   running. PLAN.md assigns light jobs to a free D or C slot, and line C was idle while they ran.

## Files

- Code:
  - `examples/dec04/v4-k256-prep/lsf-identical/conventions.py` (importable by `dev_analyse.py` and
    `calib_analyse.py`);
  - `examples/dec04/v4-k256-prep/lsf-identical/lsf_identical.py` (`dev`, `syn`, `report`; `--with-pcm`).
- Results: `examples/dec04/v4-k256-prep/lsf-identical/results.json`, with input SHA-256s.
- Outputs, not committed:
  - `work/v4-k256-prep/lsf-identical/dev.json` and `dev-per-role.npz` (per role: pick, confidence, exact,
    lsf, tie flag, decision path);
  - `syn.json` and `syn-ties.json`;
  - `jobs.jsonl`.
