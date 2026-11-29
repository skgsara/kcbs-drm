# Registered prospective scoring on session M (November 29)

This page reports the registered scoring of the four frozen mask methods
(params, learned-disc, rule-prior, acoustic) and the ModePrior and uniform
baselines on the sealed session-M sets `pro-M-A` and `pro-M-B`. The methods
were frozen at `f79d70f`, before any session-M recording existed.

- **Registration.** Run plan [`run_plan.json`](run_plan.json), SHA-256
  `d38df699…ac63`, committed in `6501803` at 01:28:15Z, before any method
  process touched either set. It fixes the commands, queue, subsamples,
  readings R1–R5 and scoring rules. It reuses the registration `a17a823a…cb13`,
  its thresholds (`2a19cf58…cdaf`) and the seals classA `d303c2e2…` and classB
  `ef06a382…`.
- **Run.** The 38 jobs ran from 01:31:58Z to 06:12:05Z, all rc=0, none skipped,
  stopped or retried. The plan's deadlines (no job start after 11:15Z, hard
  stop at 12:05Z) never came into play. Truth was first read at 06:12:48Z,
  after the last prediction file. All registered, seal and plan-listed hashes
  matched before the run, after it and after scoring (0 mismatches).
- **Review.** An adversarial reviewer re-derived every headline number from the
  saved predictions and the sealed truth with its own scorer, and checked that
  the plan was followed. Its verdict: *results stand, with corrections*. The
  corrections are folded in below; where a number changed, the page says so.
- **Not opened.** No sealed `test` / `syn-test` / `transfer` file was opened.
  Methods received only the `*.inputs.npz` files; no command named a truth,
  key, seed, provenance or msc file.

**Headline.** On pro-M-A, params scores top-1 **0.468 [0.451, 0.485]**, so R1
holds on its registered point-estimate rule (≥ 0.45). The interval is
anti-conservative: with 100-counter blocks it is [0.418, 0.520], and the result
is essentially one Edogawa 6140 capture. Params' called bytes and bits hold on
both sets. Learned-disc's byte claim and acoustic's bit claim are retracted on
A, both rule-mechanically. On pro-M-B, params scores 0.530; the gain is
composition. R4 flags one of 18 control rows, the pro-M-B acoustic wrong-key
control (0.0667 on 60 items).

## What was scored and how

| set | label class | groups in file | labelled groups | T1 items | captures |
|---|---|---:|---:|---:|---:|
| `pro-M-A` | A: fill crib at ≥15/16 | 5,976 | 1,555 | 7,775 | 6 |
| `pro-M-B` | B: carousel-recovered | 2,530 | 262 | 1,310 | 5 |

Each group has five T1 items: role 1, j0–j4 (ks[11..15]). The classes are
never pooled. Four groups are targets in both; their 20 items carry the same
truth byte in both sets.

**Readings, as registered.**

- **R1.** Params pooled tie-aware top-1 on pro-M-A: ≥ 0.45 holds (draft TEST
  line); 0.40–0.45 weakened, K6 not fired; < 0.40 K6 retraction. K6 is stage
  S's kill criterion; its params arm retracts at top-1 < 0.40.
- **R2.** Called-byte precision at T(bytes, 0.995). Holds if the two-sided CP95
  lower bound is ≥ 0.97; retracted if the point estimate is < 0.97 with ≥ 30
  calls; otherwise not evaluable. Acoustic is read on its subsample.
- **R3.** Called-bit precision at T(bits, 0.995). Holds if CP95 lower ≥ 0.99;
  retracted if the point estimate is < 0.99; otherwise not evaluable.
- **R4.** Leakage flag if any control (wrong-group `wg`, wrong-key `wk`,
  derangement) has top-1 > 0.05 on the items it actually predicted.
- **R5.** R1–R4 on pro-M-B separately.

**Thresholds.** The registered stage-0 cutoffs, unchanged from stage S. T995 is
primary, T98 secondary.

| method | bytes T995 | bytes T98 | bits T995 | bits T98 |
|---|---:|---:|---:|---:|
| params | 0.986 | 0.759 | 0.972 | 0.900 |
| rule-prior | 0.979 | 0.979 | 0.975 | 0.905 |
| learned-disc (in-sample on DEV) | 0.962 | 0.962 | 0.978 | 0.914 |
| acoustic (bytes fitted on 26 DEV groups) | 0.696 | 0.696 | 0.998 | 0.974 |
| ModePrior | never called | never called | > 0.9999 | > 0.9999 |

**Scoring.**

- A missing prediction is an abstention: never called, uniform (8 bits) in log
  loss.
- Precision intervals are two-sided Clopper–Pearson 95% (CP95). Top-1 and loss
  intervals use 2,000 group-bootstrap resamples (`default_rng(20261128)`),
  paired across rows; Δlog2 is the paired difference against ModePrior.
- `score_M.py` is stage S's `score_live.py` with per-set paths, the declared
  subsets and the derangement scope changed. `panel_lib.py` is byte-identical,
  and the evaluator is the HEAD copy (`2ed97232…55cb`).
- ModePrior (trained on DEV captures only) and uniform are written by the
  evaluator at scoring time.

**Deviations from stage S, registered in the plan.**

- Acoustic runs on a fixed 150 A + 50 B subsample; every row is also scored
  there.
- Params and learned-disc wrong-group controls run on 300 A + 100 B groups, via
  the scripts' own `--groups`/`--seed 20261130`.
- Acoustic wrong-key runs on 38 A + 12 B of the acoustic groups.
- Three worker queues instead of two, at `nice -n 5`.
- R4 is read on the items each control predicted (stage S diluted over all
  items). Acoustic is deranged only within its own groups.

**Procedural notes (not registered).**

- **Extra gate.** `verify_plan.py` checks the plan's 208 path/sha256 claims, its
  8 inline lists, the committed copy and the README hashes at `2154708` and
  `924ddd8`. The runner started only if it and `check_hashes.py` passed. Both
  were re-run after the jobs and after scoring.
- **Scorer timing.** `score_M.py` (01:37Z), `label_check_M.py` (01:39Z) and
  `build_report_M.py` (01:41Z) were written after the plan commit and after the
  first prediction files (01:32Z), but before truth was read. The plan
  describes but does not hash them. Their validation run scored only the
  stage-S live set and reproduced all 15 of its rows. No number depends on
  this.
- **Class-B label check.** Class B has no `best_phase`, so fill phases are those
  whose 16-byte tail decodes to 0xBB under the label key (stage S's rule for
  class A).
- **Runtime.** The runner shells ran at nice 0; method commands at
  `nice -n 5`. Another session shared the cores from about 05:00Z. Timing only.
- **Post hoc diagnostic.** `diag_wk_acoustic.py` was written at 06:14Z, after
  scoring.

## pro-M-A: class A, 1,555 groups, 7,775 T1 items

| row | top-1 [95% CI] | log2 loss | Δlog2 vs ModePrior [95% CI] | bytes @T995 called/correct (precision; CP95 lower) | bits @T995 called (precision; CP95 lower) | bits/group @T995 |
|---|---|---|---|---|---|---|
| **params** | **0.468 [0.451, 0.485]** | 3.464 | −4.949 [−5.122, −4.772] | **1291/1288 (0.998; 0.993)** | 24,311 (0.9974; 0.9966) | **15.634** |
| learned-disc | 0.162 [0.154, 0.170] | 5.703 | −2.710 [−2.829, −2.592] | 49/47 (0.959; 0.860) | 8,627 (0.9980; 0.9968) | 5.548 |
| rule-prior | 0.154 [0.146, 0.161] | 5.970 | −2.443 [−2.563, −2.329] | 41/41 (1.000; 0.914) | 8,998 (0.9951; 0.9934) | 5.787 |
| acoustic (150-group subsample) | 0.113 [0.081, 0.147] | 7.149 | −1.333 [−1.757, −0.913] | 27/25 (0.926; 0.757) | 35 (0.9714; 0.8508) | 0.233 |
| ModePrior | 0.029 [0.025, 0.033] | 8.412 | — | 0/0 | 2,138 (0.9935; 0.9890) | 1.375 |
| uniform | 0.004 | 8.000 | −0.412 [−0.523, −0.305] | 0/0 | 0 | 0 |

- Over all 1,555 groups, acoustic predicts 750 of 7,775 items and scores 0.014
  [0.011, 0.018] with the rest abstaining.
- At T98, params calls 2,160 bytes with 2,085 correct (0.965).
- On the 300-group wrong-group subsample, params scores 0.453 [0.415, 0.491]
  with 245/245 bytes, and learned-disc 0.160.

**Same items as acoustic (150 groups, 750 items).**

| row | top-1 [95% CI] | bytes @T995 called/correct (CP95 lower) | bits @T995 (precision) | bits/group |
|---|---|---|---|---|
| params | 0.495 [0.441, 0.552] | 123/123 (0.970) | 2,348 (0.9996) | 15.653 |
| rule-prior | 0.157 [0.132, 0.184] | 4/4 (0.398) | 865 (0.9954) | 5.767 |
| learned-disc | 0.147 [0.121, 0.175] | 3/3 (0.292) | 799 (1.0000) | 5.327 |
| acoustic | 0.113 [0.081, 0.147] | 27/25 (0.757) | 35 (0.9714) | 0.233 |
| ModePrior | 0.031 [0.019, 0.043] | 0/0 | 202 (1.0000) | 1.347 |

**Readings.**

| reading | row | result | verdict |
|---|---|---|---|
| R1 | params top-1 | 0.468 [0.451, 0.485] | **holds** on the point estimate (≥ 0.45); K6 not fired; see the interval correction below |
| R2 | params bytes | 1,288/1,291 = 0.998; CP95 [0.993, 0.9995] | **holds** |
| R2 | rule-prior bytes | 41/41; CP95 lower 0.914 | not evaluable |
| R2 | learned-disc bytes | 47/49 = 0.959; CP95 [0.860, 0.995] | **retracted** (rule-mechanical) |
| R2 | acoustic bytes (subsample) | 25/27 = 0.926; CP95 [0.757, 0.991] | not evaluable (< 30 calls) |
| R3 | rule-prior / params / learned-disc bits | 0.9951 / 0.9974 / 0.9980; CP95 lower 0.9934 / 0.9966 / 0.9968 | all **hold** |
| R3 | acoustic bits (subsample) | 34/35 = 0.971; CP95 lower 0.851 | **retracted** (one wrong bit) |
| R4 | 9 controls | highest 0.0158 (wk:acoustic) | no flag |

**Corrections from the review.**

- **R1 interval.** The R1 interval should not be read as clearing 0.45. The
  group bootstrap treats the 1,555 groups as independent, but 1,234 come from
  one 3.5 h capture.
  - Resampling blocks of 100 consecutive counters gives [0.418, 0.520], with
    23% of resamples below 0.45.
  - Blocks of 20 counters give [0.438, 0.498].
- **Learned-disc retraction.** 47/49 does not reject 0.97
  (P(≥ 2 errors | 49, 0.03) = 0.43).
- **Acoustic bit retraction.** It rests on one wrong bit in 35
  (P(≥ 1 | 35, 0.01) = 0.30).

## pro-M-B: class B, 262 groups, 1,310 T1 items

| row | top-1 [95% CI] | log2 loss | Δlog2 vs ModePrior [95% CI] | bytes @T995 called/correct (precision; CP95 lower) | bits @T995 called (precision; CP95 lower) | bits/group @T995 |
|---|---|---|---|---|---|---|
| **params** | **0.530 [0.489, 0.569]** | 3.033 | −5.199 [−5.594, −4.821] | **284/283 (0.996; 0.981)** | 4,692 (0.9964; 0.9942) | **17.908** |
| learned-disc | 0.198 [0.178, 0.221] | 5.452 | −2.780 [−3.079, −2.502] | 5/5 (1.000; 0.478) | 1,551 (0.9955; 0.9907) | 5.920 |
| rule-prior | 0.191 [0.171, 0.211] | 5.747 | −2.485 [−2.781, −2.207] | 7/7 (1.000; 0.590) | 1,620 (0.9969; 0.9928) | 6.183 |
| acoustic (50-group subsample; R4 leakage-suspect) | 0.112 [0.060, 0.168] | 7.264 | −1.437 [−2.425, −0.502] | 12/8 (0.667; 0.349) | 13 (1.0000; 0.7529) | 0.260 |
| ModePrior | 0.035 [0.026, 0.045] | 8.232 | — | 0/0 | 400 (0.9975; 0.9862) | 1.527 |
| uniform | 0.004 | 8.000 | −0.232 [−0.545, 0.060] | 0/0 | 0 | 0 |

- Over all 262 groups, acoustic predicts 250 of 1,310 items and scores 0.025
  [0.014, 0.037].
- At T98, params calls 455 bytes with 438 correct (0.963).
- On the 100-group wrong-group subsample, params scores 0.544 [0.480, 0.610]
  with 105/104 bytes, and learned-disc 0.188.

**Same items as acoustic (50 groups, 250 items).**

| row | top-1 [95% CI] | bytes @T995 called/correct (CP95 lower) | bits @T995 (precision) | bits/group |
|---|---|---|---|---|
| params | 0.580 [0.488, 0.672] | 61/61 (0.941) | 943 (0.9979) | 18.860 |
| rule-prior | 0.212 [0.164, 0.260] | 3/3 (0.292) | 330 (0.9939) | 6.600 |
| learned-disc | 0.208 [0.156, 0.260] | 1/1 (0.025) | 323 (1.0000) | 6.460 |
| acoustic | 0.112 [0.060, 0.168] | 12/8 (0.349) | 13 (1.0000) | 0.260 |
| ModePrior | 0.036 [0.016, 0.060] | 0/0 | 89 (0.9888) | 1.780 |

**Readings (R5).**

| reading | row | result | verdict |
|---|---|---|---|
| R1 analogue | params top-1 | 0.530 [0.489, 0.569] | ≥ 0.45 |
| R2 | params bytes | 283/284 = 0.996; CP95 [0.981, 0.9999] | **holds** |
| R2 | rule-prior / learned-disc bytes | 7/7, 5/5; CP95 lower 0.590 / 0.478 | not evaluable |
| R2 | acoustic bytes (subsample) | 8/12 = 0.667; CP95 [0.349, 0.901] | not evaluable (< 30 calls) |
| R3 | rule-prior / params / learned-disc bits | 0.9969 / 0.9964 / 0.9955; CP95 lower 0.9928 / 0.9942 / 0.9907 | all **hold** |
| R3 | acoustic bits (subsample) | 13/13; CP95 lower 0.753 | not evaluable |
| R4 | wk:acoustic | 0.0667 on 60 items | **flag**: acoustic's pro-M-B numbers are leakage-suspect |

## Controls

R4 reads top-1 on the items each control predicted; the bar is 0.05. `wg` is
wrong-group and `wk` wrong-key; the wg and wk lists are their registered
subsamples.

| control | subset | A: groups | A: top-1 | A: bytes @T995 called/correct | B: groups | B: top-1 | B: bytes @T995 called/correct |
|---|---|---:|---:|---|---:|---:|---|
| wg:rule-prior | all labelled | 1,555 | 0.0030 | 23/0 | 262 | 0.0038 | 8/0 |
| wg:params | wg list | 300 | 0.0020 | 52/0 | 100 | 0.0060 | 23/0 |
| wg:learned-disc | wg list | 300 | 0.0060 | 10/0 | 100 | 0.0060 | 4/0 |
| wk:acoustic | wk list | 38 | 0.0158 | 0/0 | 12 | **0.0667** | 1/0 |
| derange:ModePrior | deranged | 1,554 | 0.0044 | 0/0 | 262 | 0.0053 | 0/0 |
| derange:rule-prior | deranged | 1,554 | 0.0036 | 41/0 | 262 | 0.0084 | 7/0 |
| derange:params | deranged | 1,554 | 0.0046 | 1290/4 | 262 | 0.0046 | 284/1 |
| derange:learned-disc | deranged | 1,554 | 0.0033 | 49/0 | 262 | 0.0046 | 5/0 |
| derange:acoustic | acoustic groups | 149 | 0.0027 | 27/0 | 50 | 0.0080 | 12/0 |

Subsample, chunk and derangement lists re-derive from their seeds and equal the
plan. Derangements are fixed-point-free bijections within each capture. On A
each skips one group that is alone in its capture there. The one learned-disc
self-donor group is not in the wg list. R4 does not flag on pro-M-A and flags
once on pro-M-B.

**The pro-M-B acoustic wrong-key flag.**

- **What fired.** 4.004 hits on 60 items in 12 groups (4 exact hits plus a tie
  at 1/256): top-1 0.0667 > 0.05. The flag is rule-mechanical and small-sample,
  one of 18 control rows.
- **p-values, corrected.** The run quoted p = 0.003 against the ModePrior rate
  on the same items. That is P(X ≥ 5), because `diag_wk_acoustic.py` rounds
  4.004 up to 5. For 4 hits, p is 0.018 against the ModePrior rate on the
  same items (itself 1 hit in 60) and 0.015 against the pro-M-A wrong-key rate.
  Against uniform it is 9.5e-5, not 4.2e-6. On pro-M-A, p against uniform is
  likewise 0.039, not 0.0069.
- **The control has a floor.** It is about 1.5% elsewhere: 0.0158 on pro-M-A
  (ModePrior 0.0213 on the same items) and 0.015 in stage S.
- **It tracks params.** Its top guess equals params' on 4/190 (A) and 3/60 (B)
  items, against about 0.7 and 0.2 by chance. This suggests a key-independent
  channel that the control does not remove. At these counts it cannot be
  separated from leakage.
- **No truth reached a method.** All 38 commands were checked. The wrong-key
  control only swaps the target group's known bytes.
- **Post hoc.** The diagnostic was written after scoring and changes no
  reading. None of the 60 predictions equals the ModePrior argmax. One of the 4
  exact hits equals the main acoustic argmax. Two hits fall in one group.

The flag stands as registered. No conclusion here rests on acoustic's pro-M-B
numbers.

## Label check of wrong called bytes

Each wrong byte call at T995 was checked with stage S's logic: decrypt the
non-fill phases with the label key and with the predicted key, and see which
gives plausible text.

| set | method | called | wrong | prediction looks wrong | label looks wrong | undecided |
|---|---|---:|---:|---|---|---|
| A | rule-prior | 41 | 0 | — | — | — |
| A | params | 1,291 | 3 | 2 (43969904, 43977467) | 0 | 1 (43974023, both plausible) |
| A | learned-disc | 49 | 2 | 2 (43969693, 43969716) | 0 | 0 |
| A | acoustic | 27 | 2 | 0 | 0 | 2 (both plausible; a phase with alt-plausible rate 1.0) |
| B | rule-prior / learned-disc | 7 / 5 | 0 | — | — | — |
| B | params | 284 | 1 | 1 (43968061) | 0 | 0 |
| B | acoustic | 12 | 4 | 2 (43968086 j1, j2) | 0 | 2 (43970439 j3, j4) |

- No call came out "label looks wrong".
- All six params and learned-disc errors are at j0 (ks[11]). Five differ from
  the label only in the lowest bit (label/prediction 176/177, 183/182, 173/172,
  16/17, 107/106); the sixth (43977467) differs in more bits. This is a
  systematic low-bit ambiguity at j0. A label error cannot be excluded for
  43974023.
- For pro-M-B 43970439, the label decodes to U+0000 in one phase. That looks
  like zero padding, but `plausible()` rejects it. The label is plausible in
  the other phases; the prediction is not.
- The reviewer confirmed which calls are wrong but did not re-run the
  plausibility judgement.

## What the results mean

1. **Params holds prospectively on R1's point estimate, but the margin is
   thin.** It scores 0.468 against 0.45. Block resampling gives
   [0.418, 0.520], with 23% below 0.45. The pooled figure is in effect one
   capture: Edogawa 6140 supplies 1,234 of 1,555 groups and scores 0.465.
2. **Stage S's "item mix only" explanation does not carry over.**

   | | DEV (stage S) | stage-S live | pro-M-A | pro-M-B |
   |---|---:|---:|---:|---:|
   | share of 0x5x groups | 15.5% | 31% | 39.4% | 29.0% |
   | params top-1, 0x5x | 0.219 | 0.197 | 0.210 | 0.216 |
   | params top-1, rest | 0.725 | 0.713 | 0.636 | 0.658 |
   | params top-1, all | 0.647 | 0.551 | 0.468 | 0.530 |

   The 0x5x class is stable at about 0.21, but accuracy outside it fell on
   pro-M-A: 0.633 in Edogawa 6140 and 0.564 in jl1edu s03, against 0.715–0.717
   in the two 3205 s01 captures. Standardised to the live mix, pro-M-A params
   would be about 0.50, not 0.55.
3. **Params' called bytes and bits hold on both sets.** Bytes are 1,288/1,291
   (A) and 283/284 (B); bits 0.9974 and 0.9964. The secondary T98 byte target
   is missed again: 0.965 (A) and 0.963 (B), against 0.976 in stage S.
4. **Both retractions are rule-mechanical.** Learned-disc's 47/49 bytes
   (P = 0.43 under 0.97) and acoustic's 34/35 bits (P = 0.30 under 0.99) follow
   the registered wording, but neither rejects its target.
5. **Acoustic's byte cutoff is poor again.** It gives 25/27 (A) and 8/12 (B);
   stage S gave 57/71. Each set is not evaluable under the 30-call rule.
   Descriptively, pro-M-B's 8/12 rejects 0.97 (P(≥ 4 errors | 12, 0.03) =
   0.0003), while pro-M-A's 25/27 does not (P = 0.19). With stage S's 57/71,
   its byte calls should not be used.
6. **pro-M-B's higher params score is composition, not label class.**
   - Within capture and mode class the sets agree. jl1edu s01 rest scores 0.722
     (B) vs 0.717 (A), jl1edu s03 rest 0.580 vs 0.564, and 0x5x 0.216 vs 0.210.
   - The 195 class-B groups that class A scored at ≤ 11/16 score 0.530, with
     209/210 called bytes correct.
   - Confident-wrong rates do not differ: 8/388 vs 22/1,761 at confidence
     ≥ 0.9 (Fisher p = 0.23). Wrong called bits are 17/4,692 vs 64/24,311
     (p = 0.23).
   - There is no sign of class-B label errors.
7. **Rule-prior and learned-disc sit at their stage-S levels.** On A they score
   0.154 and 0.162, against 0.150 and 0.163 on stage-S live. Rule-prior's byte
   calls are all correct here (41/41, 7/7), after its stage-S retraction at
   8/10, but there are too few to evaluate.
8. **Params confidence still does not detect foreign ciphertext.** On
   wrong-group inputs it calls 52 (A) and 23 (B) bytes, all wrong. Deranged, it
   calls 1,290 and 284, of which 4 and 1 are right. A params call means
   something only for the group's own complete ciphertext.

## Caveats

- **One capture dominates.** Edogawa 6140 supplies 79% of pro-M-A groups. Among
  multi-group captures, params ranges from 0.190 (jl1edu s02, 20 groups) to
  0.658 (7l4iou-3205-s01, 45 groups).
- **pro-M-B is one stream.** Every group is complete in Yokohama 3205; 11 also
  decode in Edogawa 6140 and 29 in Edogawa 3205.
- **Clustering.** Pooled CIs resample groups and ignore clustering by capture
  and counter.
- **Tiny strata.** CIs are degenerate for jl1edu s04 (1 group), class-B opening
  (3), XOR-link (4) and A-overlap (4).
- **Weak baseline.** ModePrior's log2 loss (8.41 on A, 8.23 on B) is worse than
  uniform (8.00). Δlog2 vs ModePrior is therefore measured against a baseline
  weaker than uniform.
- **Label check.** It tests text plausibility at one code unit of the non-fill
  phases. It cannot resolve "undecided" rows, and it rejects the U+0000 that
  zero padding produces.
- **Acoustic.** Its pooled rows are diluted by design. Read it on its
  subsample.

## Strata (descriptive, never used to choose anything)

Cells are top-1; params adds its 95% CI, bytes called/correct at T995 and log2
loss. Per-stream groups come from provenance `complete_in_streams`, so a group
complete in two streams counts in both (64 on A, 40 on B). A group is 0x5x if
at least half its present role-1 frames carry a mode byte in 0x50–0x5F
(pre-declared).

**pro-M-A**

| subset | groups | ModePrior | rule-prior | learned-disc | params [95% CI] | params bytes | params log2 |
|---|---:|---:|---:|---:|---|---|---:|
| 7l4iou-3205-s01 | 45 | 0.053 | 0.218 | 0.187 | 0.658 [0.57, 0.74] | 65/65 | 2.29 |
| 7l4iou-6140-s01 | 1,234 | 0.029 | 0.145 | 0.157 | 0.465 [0.45, 0.48] | 1015/1012 | 3.50 |
| jl1edu-3205-s01 | 101 | 0.043 | 0.271 | 0.265 | 0.628 [0.57, 0.69] | 133/133 | 2.36 |
| jl1edu-3205-s02 | 20 | 0.010 | 0.100 | 0.080 | 0.190 [0.11, 0.27] | 0/0 | 5.38 |
| jl1edu-3205-s03 | 154 | 0.013 | 0.135 | 0.127 | 0.368 [0.32, 0.41] | 77/77 | 4.01 |
| jl1edu-3205-s04 | 1 | 0.000 | 0.400 | 0.800 | 0.800 | 1/1 | 1.67 |
| stream Edogawa 6140 | 1,234 | 0.029 | 0.145 | 0.157 | 0.465 [0.45, 0.48] | 1015/1012 | 3.50 |
| stream Yokohama 3205 | 317 | 0.025 | 0.172 | 0.168 | 0.435 [0.40, 0.47] | 222/222 | 3.62 |
| stream Edogawa 3205 | 68 | 0.056 | 0.238 | 0.224 | 0.653 [0.58, 0.72] | 97/97 | 2.30 |
| 0x5x | 613 | 0.023 | 0.074 | 0.084 | 0.210 [0.19, 0.23] | 19/19 | 5.05 |
| rest | 942 | 0.033 | 0.205 | 0.212 | 0.636 [0.62, 0.66] | 1272/1269 | 2.43 |
| gate 16/16 | 187 | 0.029 | 0.153 | 0.167 | 0.517 [0.47, 0.56] | 160/160 | 3.21 |
| gate 15/16 | 1,368 | 0.029 | 0.154 | 0.161 | 0.462 [0.44, 0.48] | 1131/1128 | 3.50 |

**pro-M-B**

| subset | groups | ModePrior | rule-prior | learned-disc | params [95% CI] | params bytes | params log2 |
|---|---:|---:|---:|---:|---|---|---:|
| B-7l4iou-6140-s01 | 5 | 0.040 | 0.200 | 0.320 | 0.880 [0.80, 0.96] | 5/5 | 1.86 |
| B-7l4iou-6140-s02 | 6 | 0.033 | 0.433 | 0.167 | 0.700 [0.53, 0.87] | 10/10 | 1.59 |
| B-jl1edu-3205-s01 | 115 | 0.052 | 0.226 | 0.237 | 0.652 [0.59, 0.71] | 196/195 | 2.26 |
| B-jl1edu-3205-s02 | 25 | 0.008 | 0.128 | 0.144 | 0.232 [0.15, 0.32] | 1/1 | 5.11 |
| B-jl1edu-3205-s03 | 111 | 0.023 | 0.155 | 0.168 | 0.445 [0.39, 0.50] | 72/72 | 3.50 |
| stream Yokohama 3205 | 262 | 0.035 | 0.191 | 0.198 | 0.530 [0.49, 0.57] | 284/283 | 3.03 |
| stream Edogawa 3205 | 29 | 0.034 | 0.228 | 0.255 | 0.614 [0.51, 0.71] | 43/42 | 2.56 |
| stream Edogawa 6140 | 11 | 0.036 | 0.327 | 0.236 | 0.782 [0.65, 0.89] | 15/15 | 1.71 |
| 0x5x | 76 | 0.024 | 0.089 | 0.097 | 0.216 [0.17, 0.26] | 6/6 | 4.99 |
| rest | 186 | 0.040 | 0.232 | 0.240 | 0.658 [0.62, 0.70] | 278/277 | 2.23 |
| provenance phrase | 186 | 0.039 | 0.191 | 0.201 | 0.523 [0.47, 0.57] | 196/195 | 3.13 |
| provenance fill | 69 | 0.026 | 0.200 | 0.197 | 0.530 [0.45, 0.61] | 78/78 | 2.92 |
| provenance opening | 3 | 0.000 | 0.067 | 0.200 | 0.600 | 3/3 | 1.58 |
| provenance XOR-link | 4 | 0.050 | 0.100 | 0.100 | 0.800 | 7/7 | 1.66 |
| B-only | 258 | 0.035 | 0.190 | 0.198 | 0.526 [0.48, 0.57] | 280/279 | 3.06 |
| A-overlap | 4 | 0.050 | 0.250 | 0.250 | 0.800 | 4/4 | 1.48 |

The 11 groups in `B-7l4iou-6140-*` captures got their keys from the Yokohama
run; per-stream rows use each group's own streams.

## Files

The working outputs are untracked and live under `work/acquire/score-M/`:

- `report_M.json` (all tables, strata, readings), `scored/pro-M-{A,B}.json`,
  `label_check.pro-M-{A,B}.json`, `diag_wk_acoustic.{json,py}` (post hoc; its
  p-values are corrected above)
- `logs/runner.log` (start, end, rc and prediction hash per job),
  `logs/score.log`; hash records `predictions.sha256.json`,
  `hash_check.*.json`, `verify_plan.*.json`
- scripts `runner.sh`, `check_hashes.py`, `verify_plan.py`, `score_M.py`,
  `panel_lib.py`, `label_check_M.py`, `build_report_M.py`; group lists in
  `lists/`, `chunks/`, `derange/`; stage-S reproduction in `validate/`
- predictions in `{rule-prior,params,learned-disc,acoustic}/`, baselines in
  `modeprior/`, merged and deranged files in `derived/`
- `review/`: the reviewer's `rscore.py` (independent scorer), `attack.py`
  (strata, block bootstrap, control probes) and hash re-checks
