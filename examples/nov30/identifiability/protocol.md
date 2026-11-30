# A2 · Identifiability of the hidden mask bytes under stated evidence types (registered 2026-11-30, before the scoring run)

**Question.** Can one mask byte be singled out from the 15 frames that share it? This is measured for named evidence types, at increasing levels of realism. With A1's sensitivity map, the answer decides whether the bit-exact 60/60 milestone stays, is redefined, or gives way to a perceptual milestone.

**What this measures (inference is asymmetric).**
- The measurement is *achievability* with the listed scores: a lower bound on the true identifiability ceiling.
  - A low result means these evidence types cannot reach bit-exact operationally.
  - A high result means the next step is a whole-role method. It does not mean the milestone is attainable.
- The only upper-bound statement concerns candidates that decode to bit-identical output and identical decoder state over the window. Audio-based evidence cannot separate those.
- The byte-level confusability tables (below) bound what statistics of single bytes can do. They do not bound field-level or contextual models.

**Status at registration.**
- `oracle.py` was revised after the advisor review: role coverage, a tie-aware top-1, controls, the oracle ladder and the confusability tables.
- The cross-fitted prior/weight fit (`oracle.py fit`) is running on the prior pool only. No eval-pool score exists yet.
- A params field-level scorer for oracle mode is being rebuilt from public and DEV-only data (`params_bridge/`). It is reported as a separate score when it passes its own review.

## Data and conditions

**Data.**
- The eval pool is the nine syn-dev sources (557 groups), the same as A1.
- Priors and weights come from the prior pool (`mask_method_params.TRAIN_SOURCES`), fitted leave-one-source-out.
- Known overlaps: the prior pool shares a reader with eval `librivox-ko-hyun-01` and an album with eval `wangjaesan-02-seashore`.
- Sealed syn-test sources are asserted absent.

**Items.**
- Target groups are every 4th group, from the 3rd group to the second-to-last.
- In every 4th target group all four roles are scored, which gives the joint metrics; otherwise role = target index mod 4.
- All 11 bytes j are scored for each selected role.

**Conditions.**

| Condition | What is known | When it is run |
|---|---|---|
| L0 | Every other byte of the stream; exact history and following frames | Every item |
| L1 | Operational. History and following frames decoded with roles 1–3 erased. In the target group, the frames of roles other than 0 and r are erased; the target role's other bytes are known | Every item |
| L2 | As L1, but the target role's bytes after j are unknown (prefix knowledge) | Every 2nd target group |

**Candidates.**
- All 256 values per item, decoded at 32 kHz with the fork-snapshot candidate decoder over the group plus 8 frames.
- A concealment reference (the role's frames erased) is decoded in the same batch.

## Scores and metrics

**Scores.** No clean reference audio is used.
- `flags`: decoder flags.
- `prior`: a contextual byte prior with Dirichlet back-off (exact mode, j, neighbouring clear bits).
- `diag`: plausibility of `next_bit_pos`, `clas_dec` and `coder_type` given the mode byte.
- `acoustic`: log-spectral jumps at the role frames' boundaries.
- `combined`: a conditional logit per core family (ACELP, TCX, HQ), fitted leave-one-source-out.
- `params`: field-level likelihood, if the bridge passes review.

**Metrics, per (family, j, condition).**
- Tie-aware top-1, as in `scripts/eval_mask_predictions.py`, and the mean log2 tie-aware rank.
- The number of provably equivalent candidates.
- The share of wrong values that are better than concealment.
- The damage of the best-scoring wrong value, relative to concealment.

**Joint metrics, per condition.**
- All 11 bytes of a role at strict rank 1.
- All 27 hidden bytes of a group at strict rank 1, on groups scored in all four roles.

**Confusability.** The contextual byte prior is compared with its XOR-shifted copies.
- For each role of every eval group, D(d) is the sum over the role's 15 frames of −ln BC.
- The table reports min over d ≠ 0 of D(d), and the number of near-invariant directions (D < 1 nat).
- The invalid "frames needed = 8/(8−H)" formula of the draft is not used.

**n-frame curves.** Per-frame score components are stored, so curves for n = 3, 5, 8, 11 and 15 frames can be computed post hoc. This also covers missing frames.

## Controls (each gates the output)

1. **Null.** The target column is replaced by uniform random bytes per frame (every 3rd target group, L0). The prior score's mean log2 rank must lie within 0.5 of the uniform value (≈ 6.56) and its top-1 must be ≤ 0.02. Otherwise the output is withdrawn.
2. **Planted positive.** `truth_audio`, minus the ESR against the truth decode, must give truth top-1 = 1/(1 + identical candidates) in every item. This checks candidate construction and ranking.
3. **Cells.** A cell with fewer than 30 items or fewer than 3 sources is reported as not evaluable.
4. **Sanity against the existing method.** If the params bridge passes review, its oracle-L1 top-1 on the hidden bytes is compared with the published non-oracle TH figure (0.219). If no oracle score reaches 0.219, the scores are declared inadequate and no ceiling statement is made.

## Decision rules (fixed now)

These apply to census-reweighted figures at L0 with the best score.

| Outcome | Condition | Action |
|---|---|---|
| Retire | Fewer than 5% of groups have all 27 hidden bytes at rank 1, **and** families covering ≥ 25% of broadcast frames show near-invariant XOR directions (median min-D < 1) or a median ≥ 1 provably equivalent candidate | Retire the per-group bit-exact milestone as "not attainable from codec redundancy with these evidence types". This is conditional on the key sweep (C) staying null |
| Keep | More than 50% of groups have all 27 at rank 1, **and** L2 keeps all 11 bytes of a role at rank 1 above 30% | Keep the milestone and fund a whole-role method |
| In between | Neither of the above | If the unidentifiable cells are those A1 classes as *guess acceptable*, redefine the target modulo equivalence classes. Otherwise move to the perceptual milestone, and list the (family, j) cells that are both sensitive and unidentifiable |

A hit in the key sweep (C) voids these rules.
