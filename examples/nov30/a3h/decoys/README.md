# A3.H decoys: Stage 4 on wrong prefixes

> **Verified 2026-11-30, verdict: partly.** Corrections are in [`verify/report.md`](verify/report.md).
>
> - The survivor that beats the truth on both statistics (case 69) has self 0.734, not 0.785. The 0.785 belongs to a different survivor of the same decoy.
> - The 0 false accepts with the truth in the pool are informative in 26 cases (12 correct, 14 abstain; 95% upper bound about 11%), not 31. In 5 more cases only the truth survived the gate.
> - The build summary's headline (not this README) said continuity "ranked the truth first among all candidates in 30 of 32" cases. That is prev rank among the pooled gate survivors only: 29 of 32 with the extension pools. The Stage-3 "30 of 32" below is a different figure and stands.
> - The truth-absent 0/25 for the full extended pool is on a different case set; on the same 26 cases it is 1/26. "The gate gives no protection against wrong prefixes" is too strong: at 11–15 LR frames it removed 29 of 35 Stage-3 decoy prefixes outright.
> - The TEST-capture read list undercounts. `real_decoys.py` also SHA-256-hashed both nov26-0500 files, so each was read three times (two parses, one hash), not twice.

Study directory: `work/a3h/decoys/` (untracked scratch). Date: 2026-11-30, repo HEAD `75d6fe1`. Nothing was committed
and no tracked file was edited. The tools in `work/handoff-check/` were imported read-only. Every number below
comes from a JSON file in `results/`; `results/summary.json` collects them.

## Question

After the exact canonical-termination gate, can a **wrong prefix** plus a wrong suffix outscore the truth on
continuity? The handoff review ([docs/handoff-review-2026-11-30.md](../../../../docs/handoff-review-2026-11-30.md),
plan step 2) names this as the main untested gap. Two pieces of evidence were open on it:

- the synthetic Stage-4 evidence (`work/handoff-check/synthetic`), which only ever enumerated late bytes behind the
  true prefix;
- the claimed key of group 43752489, which is only shown locally unique (`work/handoff-check/real_stage4.json`).

## Answer

- **Selection never picked a wrong-prefix key while the truth was in the pool.** The rule is: select on
  cross-role continuity ("prev"), and accept only if same-role continuity ("self") ranks the same candidate first.
  - Synthetic: 0 false accepts in 31 cases. The 32nd case has no self pairs, so the rule cannot run there.
  - Real group: the rule accepts the claimed key in all three roles. No decoy survivor beats the claim on
    either statistic.
- **A wrong prefix did beat the truth on both statistics at once, in one synthetic case out of 32.** That was
  1 survivor out of 108,006 wrong-prefix gate survivors.
  - The case has 5 LR frames, and the decoy is one byte off the truth (j7). The truth's own self value was low
    there, so the rule abstained instead of accepting.
- **On prev, the truth wins by wide margins against Stage-3 decoys and by narrow ones against one-byte-off decoys.**
  - Stage-3 decoys: the truth beat the best decoy survivor in 128 of 128 enumerations, by at least +0.023
    (median +0.096).
  - One-byte-off decoys: the truth lost on prev in 2 of 174 enumerations with survivors, by −0.003 and −0.017.
    Both were at 5 LR frames.
  - Real group: the margins over every decoy survivor are at least +0.075 on prev and +0.012 on self.
- **Self alone is weak at few LR frames.** The best survivor of a wrong prefix beat the truth on self in 107 of
  320 enumerations. This is why the rule abstains in 14 of 31 synthetic cases, mostly cases with 5 LR frames.
- **The rule is safe only while the true prefix is in the beam.** When we removed the truth's prefix from the
  pool, the rule accepted a wrong-prefix key in:
  - 2 of 26 synthetic cases (decoy pool);
  - 3 of 25 synthetic cases (one-byte-off pool);
  - role 3 of the real group, once the extra one-byte-off decoys were in the pool.

  A3.H therefore needs an absolute acceptance floor (a z-score against a random-key null). Even that only lowers
  the risk: the best wrong-prefix survivors reach z 5.4 in the synthetic cases, and 10 of the 32 truths score
  below that.
- **The gate cannot tell a wrong prefix from the true one.** Wrong prefixes leave as many gate survivors as the
  true prefix: the median ratio of survivor counts is 1.00 (p10 0.69, p90 1.40).
  - At 10 or fewer LR frames, 122 of 125 Stage-3 decoy prefixes leave at least one survivor.
  - At 11–15 LR frames, 6 of 35 do.

## Data and sealed-data statement

- **Synthetic.** The 212 labelled syn-dev role cases are in `work/handoff-check/synthetic/results/groups.npz` and
  `groups.json`. The streams were built by `examples/nov30/common/prepare_streams.py` from the syn-dev eval and
  prior pools. The cases used here are 32 of the 80 Stage-3 cases: the first 16 per role (roles 2 and 3) in
  `stage3.pick_rows(rows, 40, seed 7)` order. They span 10 sources.
  - By LR frames per role: 5 frames: 10 cases; 6: 2; 7: 4; 8: 3; 9–10: 6; 11–15: 7.
- **Real.** Group 43752489, from the TEST capture `nov26-0500-3205-hl5ntr`. The task explicitly allows it for this
  test. **This is development evidence only.** Every TEST-capture read:
  - `real_decoys.py` and `near_ext.py --real` call `work/handoff-check/load.py`. It parses
    `contrib/kcbsdrm/reference/sf_2026-11-26_0500KST_3205_hl5ntr.bin` (the whole dump is parsed; only group
    43752489 is used). It also loads `contrib/kcbsdrm/keys/keys_2026-11-26_0500KST_3205_hl5ntr.npz`, which is not
    used further. Each of the two runs read both files once.
  - `analyze.py` reads `work/handoff-check/mdct/results/step3.json`: the null means and standard deviations for
    group 43752489 computed earlier from the same capture. That is derived statistics, not a new read.
- **No sealed material.** No `work/benchmark/tasks/*` sealed file, no `syn-test.npz`, no `build_mask_benchmark.py`,
  and no other TEST capture.
- **CPU and time.** At most 2 probe workers at any time (`term_pool(2)`). Total compute was about 52 minutes of
  wall time:
  - synthetic main run: 1,811 s;
  - real group: 301 s;
  - null check: 35 s;
  - near extension: 681 s (synthetic) + 108 s (real);
  - about 160 s of test runs.

## Method

**Enumeration and gate (`decoylib.enumerate_gate`).** For a candidate mask (prefix bytes fixed), all 65,536 values
of (j8, j9) = (p24, p27) are decoded on every LR-MDCT frame of the role:
- exact LIGHT decoding with `stop_at_pulses`, using the termination-capturing probe;
- each frame is tested with `synthetic/common.canonical_termination`, whose positive control is 11,158/11,158
  genuine frames.

The gate is applied frame by frame with early exit: a candidate is decoded on frame k only if it passed frames
0..k-1. Because the gate is an AND over frames, the surviving set is identical to the full decode. The work drops
about fivefold, to about 6.5 s per enumeration. On a 36,864-frame sample, `stop_at_pulses` gave the same gate
result and the same pulses as the full decode. With this saving the study ran 471 enumerations instead of the
budgeted 60–90.

**Statistics** (as in `real_stage4.py`):
- **prev**: the mean smooth3 cosine of a candidate's |pulses| against the same-cycle role r-1 frame, over pairs in
  which both frames are stationary F8.
- **self**: the same cosine between the candidate's own role-r frames in consecutive cycles, both stationary F8.

Pairs and the LR frame set come from the true (or claimed) decode. They are fixed by j0 and the mode byte, which
are true or at the claim in every candidate.

**Comparison.** For each enumeration we compare the best survivor's prev and self with the truth's (or claim's).
The margin is truth minus best survivor. "Beats" means ≥, so ties count against the truth. Survivors
pulse-identical to the truth are excluded; none occurred for a wrong prefix.

**Decision-rule simulation.** For each case the pool holds the truth, the truth-prefix wrong survivors and every
decoy survivor of the case. The rule selects argmax prev and accepts only if the same candidate is argmax self;
otherwise it abstains. We also run it with the truth's prefix removed from the pool, where any acceptance is a
false accept.

### (a) Synthetic (`syn_decoys.py`)

Per case:
1. **Stage 3, recomputed with the unchanged `stage3.py` functions** (`build_candidates`, `metrics`, `zsum`).
   - j0..j3 true; j7..j10 replaced by the 4 probe suffixes (role 3: j7..j9).
   - Pool: the truth plus 2,000 random (j4, j5, j6) triples (seed 1000 + case id).
   - The truth ranked first in 22 of 32 cases. The earlier handoff-check run, with a different random pool,
     agrees on top-1 status in 30 of 32.
2. **Decoy prefixes (`decoy`)**: the 5 top-ranked wrong triples by z-sum, 160 in all. In 151 of them no byte of
   j4..j6 matches the truth; in 9, one byte does.
   - j7 stays true, j10 stays true for role 2, and role 3 j10 is clear.
3. **`decoy_j7`**: for the first 8 cases per role, the top-2 decoys with j7 also wrong (uniform over the 255 wrong
   values). 32 enumerations.
4. **One-byte-off decoys (`near_j6`, `near_j7`).** These are not in the task's list. We added them because a
   byte-by-byte beam (the plan's proposed no-GSC Stage 2) would contain exactly these.
   - All 256 values of j6 (or j7) are ranked by the same Stage-3 metrics. Earlier bytes are true; later bytes are
     probed.
   - The top wrong value becomes the decoy. The truth's own byte ranked first of 256 in only 9 of 32 cases for
     j6 and 9 of 32 for j7 (medians 4 and 7.5).
5. **Truth-prefix enumeration**: the baseline (local uniqueness, as in the old Stage 4 mode A).

**Extension (`near_ext.py --syn`).** For the 25 cases whose truth-prefix enumeration left survivors (and that have
self pairs), the 2nd–4th best wrong j6 and j7 values were added (2nd–3rd at 7 or more LR frames): 122 more
enumerations.

**Absolute floor (`nullz.py`).** Per case: 2,000 random draws of j4..j10 (role 3: j4..j9), j0..j3 true, no gate.
The null's mean and standard deviation of prev and self give z-scores for the truth and for the best wrong-prefix
survivor.

### (b) Real group 43752489 (`real_decoys.py`, `near_ext.py --real`)

The decode model is that of `real_stage4.py`: the claimed plaintext, decoded with LIGHT as a chain, gives each
frame's context. Per role:
- **Stage-3-like score** on the role's prev-pair frames, against the claimed role r-1 pulses (role 0 is exact,
  text-keyed). Pool: the claim plus 10,000 random triples (seed 20261130).
  - Varied bytes: (j5, j6, j7) for role 1, whose j0..j4 are text-known; (j4, j5, j6) for roles 2–3.
  - Later unknown bytes are probed: role 1 j8..j10, role 2 j7..j10, role 3 j7..j9.
- **Decoys**: the 10 top wrong triples. 1 of the 30 shares one byte with the claim. Remaining prefix bytes and j10
  stay at the claim.
- **Further decoys**:
  - `decoy_j7`: the top-2 decoys with j7 also wrong, roles 2–3 only;
  - `near_j6` and `near_j7`: the best wrong value of 256 in the main run, the 2nd–4th in the extension.
- **Control**: the claim-prefix enumeration.

58 wrong-prefix enumerations in all, plus 3 controls.

### Oracle conditions (information a blind decoder would not have)

- **Synthetic:**
  - j0..j3 are true in every Stage-3 pool and every enumeration.
  - j7 is true in `decoy` and `near_j6`; j0..j5 or j0..j6 are true in the one-byte-off decoys; j10 is true for
    role 2.
  - Every candidate frame is decoded with the true in-stream LIGHT context.
  - The prev reference is the true role r-1 pulses.
  - The LR frame set and the stationary-F8 pairs come from the true decode.
  - The null in `nullz.py` uses true j0..j3.
- **Real:**
  - The claimed key stands in for the truth. It is a hypothesis; there is no ground truth.
  - The prev reference is the claimed role r-1 (role 0 is exact).
  - Candidates use the claimed context.
  - Non-enumerated bytes are held at the claim.
  - The z-scores use the `mdct/step3.json` nulls: claimed j0..j3, random j4..j10; role 1 with j0..j4 known.

## Results

### (a) Synthetic: best gate survivor per enumeration against the truth

Margins are the truth's value minus the best survivor's: positive means the truth wins.

| decoy family | enumerations | ≥ 1 survivor | best beats truth on prev | on self | one survivor beats truth on both | prev margin min / median | self margin min / median |
|---|---|---|---|---|---|---|---|
| `truth` prefix, wrong (j8,j9) (baseline) | 32 | 26 | 1 | 12 | 0 | −0.011 / +0.031 | −0.080 / +0.003 |
| `decoy`: Stage-3 top-5 wrong (j4,j5,j6) | 160 | 128 | **0** | 35 | **0** | +0.023 / +0.096 | −0.109 / +0.030 |
| `decoy_j7`: same, plus wrong j7 | 32 | 25 | **0** | 4 | **0** | +0.023 / +0.095 | −0.120 / +0.029 |
| `near_j6`: one byte off at j6 | 32 | 26 | **0** | 9 | **0** | +0.021 / +0.079 | −0.117 / +0.024 |
| `near_j7`: one byte off at j7 | 32 | 26 | **1** | 7 | **1** | −0.003 / +0.053 | −0.106 / +0.013 |
| extension: 2nd–4th best `near_j6` / `near_j7` | 122 | 122 | **1** | 52 | **0** | −0.017 / +0.058 | −0.131 / +0.012 |
| **all wrong-prefix families** | **378** | **327** | **2** | **107** | **1** | −0.017 / +0.077 | −0.131 / +0.021 |

Receipts: `results/syn_decoys.json`, `results/near_ext_syn.json`, `results/summary.json` (`syn.enum_*`,
`syn_near_ext`).

- **By count of survivors.** Of the 108,006 wrong-prefix gate survivors, 2 beat the truth on prev, 6,134 on self
  and 1 on both. The truth-prefix baseline has 7,873 survivors: 1 beats the truth on prev, 475 on self, 0 on both.
- **The two prev losses.** Both are one-byte-off j7 decoys at 5 LR frames:
  - case 69 (role 3, librosa Fishin'): −0.0032;
  - case 70 (role 2, librosa Fishin', the 4th-best wrong j7): −0.0171.

  All 10 margins below 0.015 belong to one-byte-off decoys in cases with 5–6 LR frames.
- **The one survivor that beat the truth on both statistics.** Case 69, `near_j7` with j7 = 0xd7. Its prev is
  0.8385 against the truth's 0.8353, and its self 0.785 against 0.693.
  - The truth's self there is low: its z is 0.0 against the random-key null. 227 survivors of that decoy, and 259
    truth-prefix survivors, also beat it on self.
  - The truth's own Stage-3 rank in that case is 13, and its j6 ranks 163rd of 256.
- **Dependence on the number of LR frames** (`decoy` family):

  | LR frames | enumerations with ≥ 1 survivor | median survivors per wrong prefix | best beats truth on self | prev margin min / median |
  |---|---|---|---|---|
  | 5 | 50/50 | 610 | 20 | +0.023 / +0.077 |
  | 6 | 8/10 | 303 | 3 | +0.042 / +0.053 |
  | 7 | 20/20 | 87 | 0 | +0.090 / +0.127 |
  | 8 | 14/15 | 20 | 4 | +0.048 / +0.095 |
  | 9–10 | 30/30 | 18 | 8 | +0.064 / +0.100 |
  | 11–15 | 6/35 | 0 | 0 | +0.117 / +0.144 |

  The truth-prefix baseline has the same survivor counts: median 634 at 5 frames, 0 at 11–15. Per-bucket numbers
  for every family are in `summary.json` (`by_n_lr`).

### (a) Synthetic: decision rule

Receipt: `summary.json` → `syn.decision_rule`, `syn.truth_prefix_absent_rule`, `syn_near_ext`, `syn_nullz`.

| pool | cases | correct accept | false accept | abstain | no self pairs |
|---|---|---|---|---|---|
| truth + truth prefix + `decoy` | 32 | 17 | **0** | 14 | 1 |
| + `decoy_j7` + `near_j6` + `near_j7` | 32 | 17 | **0** | 14 | 1 |
| + extension (25 cases with truth-prefix survivors) | 25 | 10 | **0** | 15 | 0 |

- **Abstentions by LR frames** (main pool):
  - 5 frames: 8 of 10 cases (plus 1 with no self pairs);
  - 6 frames: 1 of 2;
  - 7 frames: 0 of 4;
  - 8 frames: 2 of 3;
  - 9–10 frames: 3 of 6;
  - 11–15 frames: 0 of 7.
- **Where a wrong candidate topped prev**, the rule abstained every time.
  - A wrong-prefix candidate was argmax prev in 1 of 32 cases (main pools) and 2 of 25 (with the extension).
  - A wrong suffix behind the true prefix was argmax prev in 1 case.
- **Truth's prefix absent** (pool = wrong-prefix survivors only):

  | wrong-prefix pool | false accepts |
  |---|---|
  | `decoy` | 2 of 26 cases (cases 35 and 197, at 11 and 15 LR frames) |
  | all main-run families | 2 of 26 |
  | one-byte-off only | 3 of 25 |
  | with the extension | 0 of 25 |

  The accepted keys had prev 0.685–0.777. The missing truth had prev 0.80–0.84.
- **Absolute floor** (`nullz.json`, z against a per-case random-key null with true j0..j3):
  - The truth's prev z is median 6.0 (range 1.1–10.5, 32 cases).
  - The best wrong-prefix survivor's prev z is median 3.9 (range 1.5–5.4, 27 cases).
  - The distributions overlap: 10 truths score below 5.4.
  - The two lowest truth scores are librosa Brahms cases (z 1.1 and 3.8), the source the review already
    flagged as weak.

  | floor on prev z | truths passing (of 32) | best wrong-prefix survivors passing (of 27) | prefix-absent false accepts passing |
  |---|---|---|---|
  | ≥ 4 | 30 | 12 | 1 |
  | ≥ 5 | 23 | 2 | 0 |
  | ≥ 6 | 18 | 0 | 0 |

  These floors were chosen after seeing the data and are illustrations, not calibrated thresholds.

### (b) Real group 43752489, around the claimed key

Receipts: `results/real_decoys.json`, `results/near_ext_real.json`, `summary.json` → `real`, `real_near_ext`,
`real_claim_prefix_absent_rule_main`.

| | role 1 | role 2 | role 3 |
|---|---|---|---|
| claim prev / self | 0.8508 / 0.7923 | 0.8533 / 0.7968 | 0.8499 / 0.8001 |
| control: claim-prefix wrong survivors (margins prev / self) | 30 (+0.060 / +0.033) | 9 (+0.057 / +0.055) | 5 (+0.055 / +0.051) |
| Stage-3-like rank of the claim's triple | 1 / 10,001 | 1 / 10,001 | 2 / 10,001 |
| wrong-prefix enumerations (main + extension) | 18 | 20 | 20 |
| with ≥ 1 gate survivor | 18 | 20 | 10 |
| wrong-prefix gate survivors | 603 | 205 | 59 |
| survivors beating the claim on prev / self / both | **0 / 0 / 0** | **0 / 0 / 0** | **0 / 0 / 0** |
| smallest prev margin (decoy family) | +0.078 (`near_j7` 3rd; best Stage-3 decoy +0.078 too) | +0.075 (`near_j7` 2nd) | +0.077 (`near_j7` 3rd) |
| smallest self margin (decoy family) | +0.012 (`near_j7` 2nd) | +0.039 (`near_j6` 4th) | +0.050 (`near_j7` 3rd) |
| best wrong-prefix prev, z | 0.773, z 3.8 | 0.778, z 4.4 | 0.773, z 4.4 |
| best wrong-prefix self, z | 0.781, z 3.7 | 0.758, z 2.6 | 0.750, z 2.4 |
| claim z (prev / self) | 7.2 / 4.1 | 7.75 / 4.2 | 7.9 / 4.15 |
| rule, full pool (634 / 215 / 65 candidates) | accepts the claim | accepts the claim | accepts the claim |
| rule with the claim's prefix removed | abstain | abstain | **accepts a wrong key** (prev 0.773, z 4.4; self 0.750, z 2.4) |

- **The control reproduces `real_stage4.json` mode A exactly:** 30/9/5 distinct survivors and the same margins.
- **Wrong prefixes stay further from the claim than wrong suffixes do.** On prev, every wrong-prefix survivor is
  at least 0.075 below the claim, while claim-prefix survivors come within 0.055. On self, wrong prefixes come
  as close as 0.012 (role 1).
- **The claim's lead over random keys is large.** Its prev z of 7.2–7.9 is far above the best wrong-prefix z of
  3.8–4.4 seen anywhere in these 58 enumerations.
- **One limit on this conclusion.** The claim was itself selected on prev, and its decoys were built from its own
  bytes. The decoys therefore test "is there a better nearby completion", not "is the claim true".

## Interpretation

1. **The gate gives no protection against wrong prefixes.** A wrong prefix is as likely to leave termination-clean
   completions as the true one. Wherever the true prefix leaves survivors, wrong prefixes leave about as many.
   Uniqueness comes from the continuity statistics alone.
2. **Prev separates the truth from Stage-3 decoys with room to spare,** with a minimum margin of +0.023 over 153
   enumerations. Close decoys (one byte off at j6 or j7) narrow it to about 0.01 and sometimes reverse it, at 5–6
   LR frames. Those decoys are what a byte-by-byte beam produces.
3. **Self is the weaker statistic, but it is what keeps the rule safe.** It disagreed with the truth often enough
   to cause abstentions. In every case where a wrong candidate topped prev, self pointed elsewhere and the rule
   abstained. Requiring both statistics to agree turned the one double-beat into an abstention, not an error.
4. **That protection holds only while the true prefix is in the pool.** Without it, the rule sometimes accepts the
   best wrong key: 2–3 of about 25 synthetic cases, and real role 3 in the extended pool. A3.H's false-accept
   rate will therefore be set by how often Stage 3 or the beam drops the truth, together with whatever absolute
   floor is used.

## Recommendations for A3.H

1. **Add an absolute acceptance floor.** Require a z-score against a per-group random-key null on prev, and
   probably on self. Calibrate it on held-out synthetic data, not on these cases. The overlap seen here (truth z
   down to 1.1 and 3.8 on librosa Brahms; wrong-prefix z up to 5.4) means the floor will cost coverage. Measure
   that cost.
2. **Treat cases with 5–6 LR frames as abstain by default,** unless the margin to the runner-up is large.
   Abstentions, survivor counts and both prev losses all concentrate there.
3. **Put one-byte-off neighbours of the selected key into Stage 4 explicitly,** at minimum the top 4 wrong values
   of j6 and of j7. Require a runner-up margin over all of them. They are the closest competitors observed, and a
   blind pipeline produces them for free.
4. **Report the runner-up margins (prev and self) with every accepted role.** On the real group the smallest
   are +0.055 on prev (role 3, a claim-prefix survivor) and +0.012 on self (role 1, a one-byte-off decoy).
5. **Before any freeze, rerun this test with a fully blind front end:**
   - no oracle j0..j3;
   - a beam-generated pool (top 32) instead of 5–15 decoys;
   - an envelope-stage (j0..j3) decoy set.

   That run measures the end-to-end false-accept rate the plan asks for.

## Limits and what was dropped

- **Sample.** 32 of the 80 Stage-3 cases, 5 Stage-3 decoys per case (the task suggested 4–8), and the `decoy_j7`
  variant on 16 cases with 2 decoys each. The near extension covers only the 25 cases whose true prefix left
  survivors. Cases with 11–15 LR frames rarely have survivors at all, so they test little.
- **Oracle prefix.** j0..j3 are true everywhere in (a), and j7 is true in most families. Decoys in the envelope
  bytes, and wrong j0..j3 combined with wrong later bytes, were not tested.
- **Pool size.** The decision rule saw at most 15 wrong prefixes per case. A real beam of 32 or more would give
  more chances to beat the truth.
- **Only (j8, j9) were enumerated.** j10 for role 2 (and role 1 on the real group) was held true or at the claim.
  A three-byte search has about 256 times more survivors per prefix (old Stage-4 extrapolation).
- **No full-group 48 kHz flag or clip re-check of decoy survivors.** In the old Stage 4 it removed 11 of 7,270
  survivors.
- **Ties in argmax resolve toward the truth.** No exact ties between wrong-prefix and truth scores were seen.
  Pulse-identical candidates are excluded.
- **Real-group evidence is circular in part.** The claimed key was selected on prev, and no ground truth exists.
  This is one group from the spent TEST capture: development evidence only.

## Files

| file | what |
|---|---|
| `decoylib.py` | early-exit gated enumeration, prev/self scoring, comparison helpers |
| `syn_decoys.py` | part (a): Stage 3 recompute, decoys, enumerations, decision rule → `results/syn_decoys.json`, `_rows.jsonl`, `_scores.npz`, `.log` |
| `real_decoys.py` | part (b): Stage-3-like decoys around the claim → `results/real_decoys.json`, `_scores.npz`, `.log` |
| `near_ext.py` | one-byte-off extension, both parts → `results/near_ext_syn.json`, `near_ext_real.json`, `_scores.npz`, `near_ext.log` |
| `nullz.py` | per-case random-key nulls, absolute-floor check → `results/nullz.json`, `.log` |
| `analyze.py` | aggregation → `results/summary.json` |

Commands, in order, at most 2 workers each:

```
python3 work/a3h/decoys/syn_decoys.py                 # 32 cases, 288 enumerations, 30 min
python3 work/a3h/decoys/real_decoys.py                # 43 enumerations, 5 min
python3 work/a3h/decoys/nullz.py                      # 35 s
python3 work/a3h/decoys/near_ext.py --real --syn      # 140 enumerations, 13 min
python3 work/a3h/decoys/analyze.py
```

Input hashes (SHA-256) are stored in `results/syn_decoys.json` (`meta.inputs_sha256`: `groups.npz`, `groups.json`,
`stage3.py`, `common.py`, the termination probe) and in `results/real_decoys.json` (the dump, the key file, `load.py`,
the probe). The termination probe is `work/handoff-check/synthetic/probe_term/hq_pulse_probe_term`, SHA-256
`1a7563c8…f0864`, as recorded in the synthetic README.
