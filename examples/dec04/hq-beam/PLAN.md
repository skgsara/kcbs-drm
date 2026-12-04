# HQ envelope beam over j0..j3 for hidden roles: plan and decision rules (2026-12-04)

**Status.** Written and committed before any run of this study. Development data only. Nothing is
registered, frozen or held out. Every deviation from this plan goes into the README's
"Deviations" list, with its reason and with the result under the planned rule where that can still
be computed.

## 1. What is asked, and what is not

The value of exact HQ envelopes for the music target is already measured. Exact envelopes on every
hidden HQ frame would close about 0.2 dB, 3–5% of the gap (8.92 dB estimator, 3.52 dB target),
because 7.6 of the 8.6 dB per frame is fine structure ([H3](../../dec03/h3/README.md)). This study
does not re-argue that, and it decodes no PCM. It asks two questions:

- **Q1.** Can j0..j3 of a hidden role's HQ frames be found exactly, and at what false-commit rate?
  This checks issue #6's external, unreproduced claim: "a Stage-1 beam over j0..j3 for roles 2
  and 3 reaches 90.3% exact on 186 groups, using a gate calibrated against wrong-anchor music"
  ([handoff](../../../docs/handoff-2026-12-03-evening.md), Issue #6). The claim is treated as
  data to check, not as a method description.
- **Q2.** In roles that mix HQ and ACELP frames, is HQ envelope plausibility useful evidence for
  the role's key bytes? Does it agree with the LSF solver's (j0, j1) pick? Does it flag wrong
  picks, in particular the wrong picks that v3's 0.7 gate accepts under a truth-deleted null
  ([v4-k64](../../dec03/v4-k64/README.md))?

A positive Q1 does not reopen the music target. It matters for Q2 (speech-key evidence) and for
recording what issue #6's claim is worth on our data.

## 2. Facts the design rests on

From the sources, not re-measured here:

- **Layout.** A word is 264 bits. Key byte j masks word bits 8+24j..15+24j. The 16 bits between
  masked bytes are clear. With j0..j3 known, every bit below 104 is known. Bits 104–111 (j4) and
  128–135 (j5) stay unknown, and bits 112–127 are clear.
- **j0 is the HQ header** of an 0xF8/0xF9 word ([Stage 0](../../dec03/hq-stage0/README.md),
  `hq_lr_dec.c`, `hq_env_dec.c`):
  - word bit 8 (j0 bit 7): the low class bit. On 0xF8 it selects NORMAL or TRANSIENT; on 0xF9 it
    must be 0, since class 3 is never written at 13.2 kb/s (the crib);
  - bit 9: `deng_cmode` (1 in 93% of words);
  - bit 10: the Huffman mode `LCmode`;
  - bits 11–15: the first differential index, which shifts every band energy by the same amount.
- **The envelope (cmode 1)** is 21 Huffman-coded MSB differentials from bit 16, then 22 raw LSB
  bits, one per band. Band energy k is L_qint · (bq0 + Σ_{i≤k} qbidx_i), about 0.6 log2 units
  per index step. A band's energy is therefore final only once its LSB is read. This is why the
  earlier role-0 beam found almost no band "determined" at bits 32 and 56 (0.03% and 0.33%;
  [nov30 role-0 test](../../nov30/handoff-review/role0-labelled/README.md)).
- **Envelope end.** On DEV role-0 words the envelope ends by bit 104 in 84.3% of words. The p2a
  and shortening flags end by bit 104 in 66.4%.
- **The earlier role-0 beam** (nov30; data we may not read, numbers only): with a fill heuristic
  and B = 64, the truth survived in 42/48 groups and was #1 in 34/48. With the true (j2, j3)
  given, the true (j0, j1) was #1 in 48/48. With the true (j0, j1) given, the true (j2, j3) was #1
  in only 35/48. Lessons kept: no hard validity prune on guessed bits, B of at least 256, and bands
  past bit 104 handled explicitly.
- **The pointer-at-264 check is expected to have little power against wrong keys.** In
  `hq_lr_dec`, the TCQ budget is the word's remaining bits minus the side bits. The extension's lag
  bits for a band whose p2a flag is 1 go to TCQ instead of being read, and `hq2_bit_alloc()` charges
  them back when it clears a flag. So for any parse that does not fail, the bit accounting closes at
  264 by construction. The check can reject a key only through the
  band-energy range test [−6.7, 45], a budget below 2 before or below 0 after `hq2_bit_alloc()`,
  a class change, or a read past the word. It stays in the design as an exact necessary condition,
  but its power is measured first (P0), and no result may describe it as a discriminating gate
  unless P0 shows that it is one.
- **v3's confidence does not detect an absent truth.** With the truth's key class deleted, the 0.7
  gate still accepts 58% of DEV roles; the v1 rule accepts 8–12% (v4-k64).

## 3. Data

Read:
- `work/devsets/dev1246.npz` and `work/devsets/dev0448.npz`, accepted groups only. Role 1 is
  pseudo-hidden, and its exact j0..j4 (`ks[11..15]`) are the truth. Role 0 is exact. Roles 2 and 3
  are unknown and never used.
- The nine synthetic development music streams `work/h3/syn/*.npz` (as in H3). All words are known
  plaintext. Roles 2 and 3 are hidden by seeded random keys (§4.1).
- The saved v4-k64 DEV LSF runs `work/v4-k64/dev32`, `devtd32` and `analyse/`, read-only, for Q2.
- EVS source in `work/h3/src` (read and copied, never modified), `envdec.c` and the
  `lsf-pair`/`v4-k64` tools (imported read-only).

Not read: anything under `contrib/kcbsdrm/reference/` or `contrib/kcbsdrm/keys/` (not listed,
stat'ed, hashed or opened), session E, November 27 or 28, `work/cap-dec03`, and any sealed or test
set. Nothing is downloaded. The speech sets in `work/syn` are not used.

## 4. Design

### 4.1 Hidden-role words

- **DEV.** The role-1 ciphertext as recorded (`group_words(du)`). j0..j3 are searched. j4..j10
  stay ciphertext and are treated as unknown.
- **SYN.** Roles 2 and 3 get a random 11-byte key per (stream, group, role), drawn from a seed fixed
  in code (master seed 20261204). j0..j10 are masked, as on air. Role 0 is exact. Role 1 has j0..j4
  known (only its envelope is used, and only where every band horizon is ≤ 128).
- **Searched frames.** 0xF8 and 0xF9 words. 0xFA/0xFB switch words (about 0.6%) are excluded.

### 4.2 Envelope parser (C, `envbeam.c` → `work/hq-beam/libenvbeam.so`)

- An incremental re-implementation of the HQ_NORMAL header and envelope decode (cmode 1 and 0),
  built from the validated `envdec.c` logic and tables. It is resumable: a beam state stores each
  frame's parse position, so extending a prefix by one byte parses only the new bits.
- **Unknown bits.** It knows which word bits are known (clear, or masked by an assigned key byte).
  - A Huffman or fixed-width read that touches an unknown bit stops the MSB parse. Later bands are
    unscored.
  - An LSB at an unknown position becomes a nuisance bit (below).
  - It returns each band's horizon and flags bands whose energy is final.
- **HARMONIC (0xF9) envelopes** are scored only if P0 shows the parser exact on every DEV HARMONIC
  word. Otherwise 0xF9 frames contribute only the class crib.
- **Validation (P0), a hard gate before any study run.** The parser must agree with `envdec.c`
  exactly (energies, env_start, env_end, horizons, range exit) on every DEV role-0/1 HQ word and on
  10,000 seeded random 0xF8 words. Incremental parses must equal one-shot parses. Any mismatch:
  stop and fix before going on.

### 4.3 Envelope plausibility score

- **Anchors.** For each searched frame, the nearest exact HQ envelope on each side within 3 slots.
  "Exact" means a role-0 word, or a role-1 word whose band horizons are all ≤ 128.
  - DEV role 1 has role-0 anchors at lags −1 and +3.
  - SYN role 2: left role 1 (−1), else role 0 (−2); right role 0 (+2), else role 1 (+3).
  - SYN role 3: left role 1 (−2), else role 0 (−3); right role 0 (+1), else role 1 (+2).
  - Anchors are compared only between frames with the same band layout.
- **Per-band log-likelihood ratio.** For a candidate band energy E and anchor energy A,
  d = E − A and LLR_b = log Lap(d; σ_{L,b}) − log Lap(d; σ_bg,b).
  - σ_{L,b}: the mean |d| of true pairs at |lag| L.
  - σ_bg,b: the mean |d| between anchors and the same frames' envelopes under uniform random j0..j3.
  - **Nuisance.** A band whose cumulative sum contains u unknown LSBs uses d − 0.5·u·step and scale
    σ + 0.5·step·√u.
  - Unparsed bands contribute 0.
- **Frame score.** The sum over its anchors and parsed bands, plus a header LLR:
  log P(class, cmode, LCmode) from calibration words minus log(1/8).
  - On 0xF8, a candidate that makes the class TRANSIENT gets log P(TRANSIENT | 0xF8) from
    calibration and no anchor term.
  - On 0xF9, class 3 is −∞.
  - A **final** band energy outside [−6.7, 45] is −∞. This is the decoder's own BER rule, and the
    truth never breaks it. Bands still subject to nuisance are never pruned on range.
- **Role score.** S(k) = Σ over the role's searched frames.
- **Fits.** The LSF-solver convention: every density for a DEV capture is fitted on the other
  capture; every density for a SYN fold is fitted on the other SYN fold (§4.7). On DEV, lag 2 is not
  observable; its scale is the geometric mean of the lag-1 and lag-3 scales.

### 4.4 Beam

| stage | assigned | known bits | candidates scored | kept |
|---|---|---|---|---|
| 1 | (j0, j1), exhaustive | < 56 | 65,536 | B1 = 1024 |
| 2 | j2 | < 80 | B1 × 256 = 262,144 | B2 = 1024 |
| 3 | j3 | < 104 | B2 × 256 = 262,144 | B_final = 64 |

- Ranking at every stage is by S(k), with ties broken by a seeded order.
- **Truth survival** (truth's rank after each stage) is recorded but never used. A truth lost by the
  beam counts as a failure of the method.
- **Identifiable bits.** For each role, the key bits read by at least one frame's parse. The rest
  cannot be identified from envelopes and are reported, not scored.

### 4.5 Truth-deleted arm (N2) inside the beam

Two keys give identical envelopes on all of a role's frames exactly when they agree on every key
bit that any parse reads (prefix codes plus raw LSBs).

- **Where the deletion happens.** At stage 3 only. Every candidate whose final parse (bits < 104)
  equals the truth's on every frame is removed before the top 64 are kept. This deletes the truth's
  envelope class exactly: the true key and everything indistinguishable from it on these frames.
- **Stages 1 and 2 are unchanged.** Near misses (the true (j0, j1) with a wrong j2 or j3) stay
  available, as the LSF truth-deleted null keeps them. Deleting the true prefix earlier would remove
  the strongest wrong competitors and make the null too easy.

### 4.6 The pointer-at-264 gate (G264)

- **Harness.** `build_gate.py` copies `work/h3/src` to `work/hq-beam/src-gate` and adds one hook
  mode. At a lost HQ frame of a fixed 13.2 kb/s SWB priming stream, the hook runs the H3 parse
  (class, envelope, flags, `hq2_bit_alloc`, TCQ skip by post-allocation budget, extension) on a
  snapshot of the state for every word in a candidate batch file. It logs reason, class,
  ptr_after_env, ptr_after_flags, budget_after_alloc and ptr_end, and restores the state.
  - The binary is `work/hq-beam/EVS_dec_gate`. Its SHA-256 and the patch's go into
    `build-gate.json`.
  - `work/h3/EVS_dec_h3` and `work/h3/src` are not touched.
- **Unknown bits in the gate.** Candidate words carry the candidate j0..j3. j4..j10 stay ciphertext
  (random fill).
- **G264 passes** for a candidate when every searched frame has reason ok and ptr_end = 264. Its
  state dependence (prev_SWB_peak_pos, used only by band shortening, 0.24% of words) is
  approximated by the priming state, and the affected frames are listed.
- **P0 measures:**
  1. truth pass rate with ciphertext j4..j10, on every DEV role-1 HQ word;
  2. pass rate of 200 seeded random j0..j3 per word on 500 seeded words;
  3. pass rate of 32 near misses per word (truth with one byte replaced);
  4. pass rate of beam runners-up (measured in the main runs).
- **Fixed rule.** If (1) is below 99%, G264 is redefined before the main runs as "passes for at
  least one of the 256 j4 values", evaluated on the top 8 candidates only.
- G264 is applied to the B_final candidates. Candidates that fail are removed before the decision.

### 4.7 Commit or abstain (role level)

- **best** = the top G264-passing candidate. **runner-up** = the best G264-passing candidate whose
  envelope differs from best's on at least one frame.
- **Statistics:**
  - n_a = the number of searched frames with at least one anchor;
  - margin Δ = (S(best) − S(runner-up)) / n_a;
  - fit F = the mean of |d| / σ_{L,b} over best's anchored frames and final bands.
- **Commit** iff n_a ≥ 1, G264 passed, Δ ≥ τ_Δ and F ≤ τ_F. Otherwise abstain.
- **τ_F** = the 95th percentile of the truth's F in the calibration fold.
- **τ_Δ** is chosen on the grid 0, 0.25, …, 20 as the smallest value that meets its gate's null
  criterion in the calibration fold. If no grid value meets it, nothing is committed.
  - **G6** (issue #6 style): false-commit rate under the wrong-anchor null N1 ≤ 0.05.
  - **G-both** (ours): false-commit rate ≤ 0.05 under both N1 and the truth-deleted null N2.
- **Folds.**
  - DEV: by capture (calibrate on dev0448, test on dev1246, and the reverse).
  - SYN: fold A = {seashore, vibeace, brahms, fishin}, fold B = {wjs01, wjs04, wjs07, wjs10,
    wjs13}.
  - All reported Q1 numbers are out of fold, pooled over both folds.
  - Sensitivity, not a decision: DEV-calibrated thresholds applied to SYN.

## 5. Q1 measurement

### 5.1 Populations (counted from mode octets)

| set | roles with ≥ 1 searched HQ frame | HQ frames | roles with ≥ 5 |
|---|---|---|---|
| DEV role 1, dev1246 (622 accepted groups) | 346 | 2,513 | 234 |
| DEV role 1, dev0448 (1,183 accepted groups) | 604 | 6,056 | 486 |
| SYN roles 2–3, 9 streams (789 groups) | 1,082 | 3,464 | 239 |

DEV's role-1 proxy has anchors only at −1 and +3, both role 0. That is weaker than live roles 2–3,
which also have role-1 anchors. SYN is the condition of issue #6's claim and the primary set for
the reproduction rule. DEV is the check on real broadcast words.

### 5.2 Arms

- **Main.** True anchors, true ciphertext.
- **N1, wrong anchors** (issue #6's calibration null). Each role's anchors are replaced by the
  same slots of the group ⌊G/2⌋ positions away, cyclically. G counts the accepted groups of the
  same DEV capture, or the groups of the same SYN stream. A commit is false when it is not
  envelope-exact.
- **N2, truth-deleted** (§4.5). Every commit is false.
- **N3, random mask** (roles with ≥ 2 searched frames only). Each frame's j0..j3 get an independent
  seeded XOR, so no single key fits the role. A commit is false unless it is envelope-exact on
  every frame against that frame's own truth. N3 is the first arm dropped under budget pressure
  (§8).

### 5.3 Metrics, per set, out of fold, for G6 and G-both

**Exactness, defined.**
- **Envelope-exact** (primary): the committed key gives the true class and the true final band
  energies (bits < 104) on every searched frame. Equivalently, it agrees with the truth on every
  identifiable key bit.
- **Key-exact**: all 32 bits equal the truth.
- **Near-exact**: every final band within one index step of the truth.
- Also reported: the mean absolute band error in dB of committed envelopes.

**Reported.**
- Commit rate.
- Envelope-exact among committed, with its Clopper–Pearson 95% interval.
- False-commit rate among committed (1 − envelope-exact) and its 95% upper bound.
- Key-exact and near-exact among committed.
- False-commit rates under N1, N2 and N3, as a share of all roles, each with its 95% upper bound.
- Without a gate: top-1 envelope-exact over all roles, the truth in the final 64, and truth ranks
  per stage. Each is broken down by the number of searched frames (1, 2, 3–4, 5–9, 10–15) and by
  n_a.
- Per frame: the share whose envelope is final by bit 104, and the identifiable share of the 32 key
  bits.
- G264 power (§4.6).

## 6. Q2 measurement

### 6.1 Population

- **P2**: DEV role 1, accepted groups, with at least 2 searched (0xF8/0xF9) HQ frames and at least 4
  ACELP frames: 73 roles in dev1246 and 28 in dev0448, **101** in all. Every one has at least 2
  anchored HQ frames.
- Strata:
  - 54 roles have at least 8 ACELP frames and are in the saved v4-k64 DEV runs;
  - 47 have 4–7 ACELP frames, outside v3's training range. They are reported separately and
    pooled only as fixed below.

### 6.2 LSF picks

- **Method.** The frozen v1 table and K = 32 chain search with v3's re-ranker (v4-k64 variant A =
  the v3 recipe). Confidence is out of fold: the fold model is fitted on the other capture.
- **Normal and truth-deleted runs.** The truth-deleted run removes the truth's key class and every
  LSF-equivalent key, as in v4-k64.
- **The 54 saved roles** reuse `work/v4-k64/dev32` and `devtd32`.
- **The 47 others** are solved by a wrapper that imports `v4-k64/lsf_joint_k.solve_role` unchanged,
  for those group ids only, in normal and truth-deleted mode.
- **Regression checks, before any envelope result is looked at:**
  - the wrapper on 5 saved roles reproduces k0, k1 and top_keys exactly in both modes;
  - out-of-fold confidences for the saved roles reproduce v4-k64's variant-A confidences to 1e-12;
  - truth-deleted acceptance at 0.7 over all 490 roles reproduces 0.584.

### 6.3 Envelope evidence for a (j0, j1)

- **Scoring.** The §4.3 score, fitted on the other capture.
  - E(k0, k1) = max over all 65,536 (j2, j3) of S(k0, k1, j2, j3), on the role's searched HQ
    frames.
  - S* = max(the Q1 main beam's best for the role, E over the LSF top-32 list's (j0, j1), and
    E(pick)).
  - D(k0, k1) = (S* − E(k0, k1)) / n_a ≥ 0.
- **Flag** a pick when D(pick) > τ_D. τ_D is the 95th percentile of D(truth) over the Q1 DEV roles
  of the other capture that are not in P2.
- **The truth-deleted pick** is scored against the envelope search over the full key space. This
  is the live situation: the truth exists, only the LSF list lacks it.
- **Secondary, descriptive.** "Double-deleted": the envelope search with the truth's envelope class
  also deleted, so flagging must rest on fit F.

### 6.4 Metrics

- **Agreement.** The share of P2 roles where the envelope-best (j0, j1) (S*'s) equals the LSF pick.
  Also: LSF accuracy when the two agree and when they disagree, and how often the envelope-best is
  the truth when the LSF pick is wrong.
- **Normal run.**
  - Among roles accepted at 0.7 whose pick is exactly right: the false-flag rate (95% interval).
  - Among accepted wrong picks: the flag rate. Small n, descriptive.
  - LSF-equivalent wrong picks (same LSF as the truth): reported separately. Flagging one costs
    nothing for HQ frames but rejects a correct speech decode.
- **Truth-deleted run.**
  - Among picks with confidence ≥ 0.7: the flag rate (95% interval).
  - Also among picks that also pass the v1 rule. Descriptive.
- **Combined gate view.** "v3 ≥ 0.7 and not flagged" against "v3 ≥ 0.7":
  - truth-deleted acceptance;
  - the number of correctly accepted roles in the normal run.
  - Reported pooled and per stratum.
- **Descriptive only.** Envelope rank of the LSF pick and of the truth within the top-32 list,
  computed if budget allows.

## 7. Decision rules (fixed now)

### 7.1 Q1: does issue #6's claim reproduce? (SYN, gate G6, out of fold)

| outcome | condition |
|---|---|
| **CONSISTENT** | envelope-exact among committed ≥ 0.85, with 95% lower bound ≥ 0.80, on ≥ 93 committed roles (half of the claim's 186) |
| **NOT REPRODUCED** | envelope-exact among committed has 95% upper bound < 0.85, or G6 commits fewer than 93 roles |
| **INCONCLUSIVE** | otherwise |

- The same rule is computed on DEV and reported as the real-word check. The headline label comes
  from SYN.
- The no-gate top-1 rates by stratum are reported beside it, since the claim's denominator is
  unknown. They do not change the label.

### 7.2 Q1: is it usable as a commit rule? (gate G-both, out of fold)

**USABLE** only if, on both DEV and SYN:
- the false-commit rates under N1 and N2 are each ≤ 0.05, with 95% upper bound ≤ 0.10;
- envelope-exact among committed is ≥ 0.95, with 95% lower bound ≥ 0.90;
- the commit rate is ≥ 0.25.

Otherwise **NOT USABLE**. The README names the failing condition.

If G6 is CONSISTENT but its N2 false-commit rate exceeds 0.10, the README must say plainly: a gate
calibrated against wrong-anchor music does not control false commits when the truth is absent.
This is the failure mode v4-k64 found in v3.

### 7.3 Q2: is envelope evidence worth adding to a future gate? (P2, all 101 roles)

Let n_td be the number of truth-deleted roles with v3 confidence ≥ 0.7, and C the normal-run roles
accepted at 0.7 with an exactly right pick.

| outcome | condition |
|---|---|
| **INSUFFICIENT DATA** | n_td < 20 |
| **WORTH ADDING** | flag rate among the n_td roles ≥ 0.50 with 95% lower bound ≥ 0.30, **and** false-flag rate among C ≤ 0.10 with 95% upper bound ≤ 0.25 |
| **REAL BUT COSTLY** | the flag condition holds but the false-flag condition fails |
| **NOT WORTH ADDING** | the flag condition fails |

- The ≥ 8-ACELP stratum (54 roles) is reported with the same quantities but carries no label.
- "Worth adding" means worth carrying into a future pre-registered gate design. It is not a change
  to v3 or to any registered test.
- Coverage is known from H3: such roles are 13.7–22.7% of roles with at least 4 ACELP frames.

## 8. Order of work, CPU estimate, hard stop

**Machine rules.**
- One heavy process at a time for the whole workflow, under `nice -n 19`, serialized by `flock` on
  `work/hq-beam/heavy.lock`.
- Single-threaded builds and drivers.
- No process this study did not start is signalled or reniced.
- CPU time (user + sys, children included) of every job is appended to `work/hq-beam/cpu.jsonl`.
  The budget counts that log.

**Order.**
1. P0: parser build and validation, G264 harness build and power, timing pilot on 20 DEV and 20 SYN
   roles.
2. Q1-SYN: main, N1, N2.
3. Q1-DEV: main, N1, N2.
4. Q2.
5. N3.
6. Analysis.

**Estimate.** It assumes about 0.5 µs per stage-1 parse and 0.3 µs per incremental byte step, per
frame, in C. Mean searched frames per role: DEV 9.0, SYN 3.2.

| step | estimate (CPU-h) |
|---|---|
| P0: builds, validation, gate power, pilot | 0.15 |
| Q1-SYN main (1,082 roles, about 0.6 s each) | 0.2 |
| Q1-SYN N1 + N2 | 0.4 |
| Q1-DEV main (950 roles, about 1.7 s each) | 0.45 |
| Q1-DEV N1 + N2 | 0.9 |
| G264 sweeps over final candidates, all arms | 0.1 |
| Q2: LSF wrapper (47 roles × 2 modes, plus regression), envelope evidence and the τ_D calibration | 0.2 |
| N3 (≥ 2-frame roles, at most 400 per set) | 0.2 |
| analysis | 0.05 |
| **total** | **about 2.7** |

**Budget.** At most **4.0 CPU-hours** in total for this study, including builds and the Q2 LSF runs.

- **After the pilot**, project the total. If it exceeds 3.5 h, apply these reductions in order
  until it fits, and log each one:
  1. drop N3;
  2. run N1 and N2 on a seeded subsample of 400 roles per set, stratified by fold;
  3. use B1 = B2 = 512 in every arm, re-running anything already done, so that all arms match.
- **Hard stop.** When the logged total reaches 4.0 h, stop all jobs. Report:
  - **STOPPED AT BUDGET**;
  - the arms completed, with their metrics;
  - each decision rule as either evaluated or **NOT EVALUATED** with its reason. No label is
    claimed from partial arms;
  - the CPU log.
- The budget is not extended inside this workflow.

## 9. Files

- **Code**, in `examples/dec04/hq-beam/`: `envbeam.c`, `build_gate.py` (plus the hook patch),
  `data.py`, `validate.py` (P0), `beam.py` (Q1 arms), `q2.py`, `analyse.py`, and a README written at
  the end.
- **Outputs** go to `work/hq-beam/` (not committed): the parser library, the gate binary and
  `build-gate.json` with SHA-256, per-role results, the CPU log and `results.json`.
- No tracked file and nothing pinned by a `MANIFEST.sha256` is modified. Nothing is pushed.
