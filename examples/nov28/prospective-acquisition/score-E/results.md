# Registered prospective scoring on session E (recorded November 29, scored November 29–30)

This page reports the registered scoring of the four frozen mask methods (params, learned-disc, rule-prior,
acoustic) and the ModePrior and uniform baselines on the sealed session-E sets `pro-E-A` and `pro-E-B`.

- **Methods.** The methods were frozen at `f79d70f`, before any session-E recording existed.
- **Sets.** Both sets come from one hour of the 6140 kHz broadcast (12:21–13:20 UTC on 2026-11-29), received at
  Edogawa and Yokohama.
- **Registration.** Run plan [`run_plan.json`](run_plan.json), SHA-256 `6aa4cc4c…9268`, committed in `5326b0d` at
  22:17:28Z, before any method process touched either set.
  - It fixes the commands, queue, subsamples, readings R1–R5 and scoring rules, and a descriptive counter-block
    bootstrap.
  - It reuses the registration `a17a823a…cb13` and its thresholds (`2a19cf58…cdaf`).
  - It uses the seals classA `8c383cb8…` and classB `1699c3f0…`, committed in `ac7732a`.
- **Run.** The 38 jobs ran from 22:18:01Z to 00:26:39Z. All ended with rc=0 and complete outputs; none was
  skipped, stopped or retried. The plan's deadline (06:00Z) and hard stop (07:00Z) never came into play.
- **Truth and hashes.** Truth was first read at 00:27:01Z, after every prediction file was hashed. All registered,
  seal and plan-listed hashes matched before the run, at runner start, after the run and after scoring, with 0
  mismatches.
- **Review.** Three reviewers checked this page before it was committed.
  - An independent re-score, with its own scorer, worked from the 38 hash-verified prediction files and the two
    truth files. It reproduced every table value, reading, control and counter-block interval on both sets.
  - A numbers and plan-compliance check found every number matches the scorer outputs, and the readings follow
    the plan.
  - An interpretation review asked for corrections:
    - add the sealed s28-new set to the comparisons;
    - replace a "mode class explains most of it" claim with the actual decomposition;
    - use disjoint groups for the receiver comparison;
    - describe the counter-block interval as descriptive.

  Those corrections are folded in below. A final check of the revised page then fixed the live decomposition
  (live's exact 0x5x share, and ranges over both decomposition orders), the weak-baseline note, the wrong-key
  history and the class-B evidence tally. Numbers marked *post hoc* were computed during the review and are not
  registered readings.
- **Not opened.** No sealed `test` / `syn-test` / `transfer` file was opened. Methods received only the
  `*.inputs.npz` files; no command named a truth, key, seed, provenance or msc file.

## Headline

- **pro-E-A: params top-1 0.456 [0.426, 0.487], so R1 holds on its registered point-estimate rule (≥ 0.45).**
  - The margin is 0.006, or 15 of 2,460 items (1,122 hits against 1,107 needed).
  - The counter-block interval is [0.358, 0.548]. It is registered as descriptive, and no reading uses it.
  - *Post hoc,* 45% of the registered block resamples fall below 0.45 and 13% below 0.40. The data do not
    separate "holds" from "weakened".
- **pro-E-B: params scores 0.484 [0.456, 0.512]; the counter-block interval is [0.388, 0.577].**
  - pro-E-B is the same hour and broadcast as pro-E-A, labelled another way, so it is not an independent
    confirmation.
- **Called bytes and bits.**
  - Params' called bytes hold on both sets: 351 of 352 on A and 431 of 433 on B at T995.
  - The called bits of params, learned-disc and rule-prior hold on both sets.
  - Every other byte line, and acoustic's bit line, is not evaluable: too few calls.
- **Controls.** No control is flagged on either set. The highest is the acoustic wrong-key control, at 0.016.

## Readings, as registered

The readings are those of the plan, unchanged from session M:

- **R1.** Params pooled tie-aware top-1 on pro-E-A: ≥ 0.45 holds; 0.40–0.45 weakened; below 0.40 the K6
  retraction applies.
- **R2.** Called-byte precision at T(bytes, 0.995):
  - holds if the CP95 lower bound is ≥ 0.97;
  - retracted if the point estimate is < 0.97 with ≥ 30 calls;
  - otherwise not evaluable.
- **R3.** Called-bit precision at T(bits, 0.995):
  - holds if the CP95 lower bound is ≥ 0.99;
  - retracted if the point estimate is < 0.99;
  - otherwise inconclusive.
- **R4.** A control (wrong-group, wrong-key or derangement) with top-1 > 0.05 on the items it predicted flags its
  method's numbers on that set as leakage-suspect.
- **R5.** R1–R4 on pro-E-B, separately.

Acoustic is read on its 100-group subsample, and every other method on all labelled groups.

## pro-E-A: class A, 492 groups, 2,460 T1 items

| row | items (provided) | top-1 [group 95% CI] | top-1 counter-block 95% CI | log2 loss | Δlog2 vs ModePrior [95% CI] | bytes @T995 called/correct (precision; CP95 lower) | bits @T995 called (precision; CP95 lower) | bits/group @T995 |
|---|---|---|---|---|---|---|---|---|
| params | 2,460 (2,460) | 0.456 [0.426, 0.487] | [0.358, 0.548] | 3.498 | −5.047 [−5.363, −4.725] | 352/351 (0.997; 0.984) | 7,504 (0.9960; 0.9943) | 15.252 |
| learned-disc | 2,460 (2,460) | 0.158 [0.144, 0.173] | [0.133, 0.182] | 5.732 | −2.813 [−3.049, −2.577] | 10/10 (1.000; 0.692) | 2,751 (0.9993; 0.9974) | 5.591 |
| rule-prior | 2,460 (2,460) | 0.142 [0.128, 0.155] | [0.116, 0.168] | 6.061 | −2.483 [−2.724, −2.257] | 14/14 (1.000; 0.768) | 2,990 (0.9950; 0.9917) | 6.077 |
| acoustic (acoustic-sub) | 500 (500) | 0.094 [0.060, 0.132] | [0.056, 0.134] | 7.204 | −1.123 [−1.736, −0.545] | 13/11 (0.846; 0.546) | 27 (1.0000; 0.8723) | 0.270 |
| ModePrior | 2,460 (2,460) | 0.036 [0.028, 0.043] | [0.022, 0.050] | 8.544 | — | 0/0 | 734 (0.9946; 0.9861) | 1.492 |
| uniform | 2,460 (2,460) | 0.004 [0.004, 0.004] | [0.004, 0.004] | 8.000 | −0.544 [−0.784, −0.312] | 0/0 | 0 | 0.000 |

- **Acoustic's Δlog2.** It is paired against ModePrior on the same 500 items, where ModePrior's log loss is
  8.327. It is not paired against the pooled ModePrior row above.
- **Acoustic over all groups.** Over all 492 groups, acoustic predicts 500 of 2,460 items. With the rest
  abstaining, it scores 0.022 [0.015, 0.030].
- **At T98.** Params calls 624 bytes with 607 correct (0.973; CP95 [0.957, 0.984]).
  - The point estimate is below the 0.98 secondary target, as on every earlier set: live 0.976, pro-M-A 0.965,
    pro-M-B 0.963, s28-new 0.914, TEST 0.964.
  - The interval here still includes 0.98.

| reading | row | result | verdict |
|---|---|---|---|
| R1 | params top-1 | 0.456 [0.426, 0.487]; counter-block [0.358, 0.548] (descriptive) | **holds** on the point estimate (≥ 0.45); K6 not fired |
| R2 | params bytes | 351/352 = 0.997; CP95 [0.984, 0.99993] | **holds** |
| R2 | learned-disc / rule-prior bytes | 10/10, 14/14; CP95 lower 0.692 / 0.768 | not evaluable |
| R2 | acoustic bytes (subsample) | 11/13 = 0.846; CP95 [0.546, 0.981] | not evaluable (< 30 calls) |
| R3 | params / learned-disc / rule-prior bits | 0.9960 / 0.9993 / 0.9950; CP95 lower 0.9943 / 0.9974 / 0.9917 | all **hold** |
| R3 | acoustic bits (subsample) | 27/27; CP95 lower 0.872 | inconclusive |
| R4 | 9 controls | highest 0.016 (wrong-key acoustic) | no flag |

## pro-E-B: class B, 540 groups, 2,700 T1 items

| row | items (provided) | top-1 [group 95% CI] | top-1 counter-block 95% CI | log2 loss | Δlog2 vs ModePrior [95% CI] | bytes @T995 called/correct (precision; CP95 lower) | bits @T995 called (precision; CP95 lower) | bits/group @T995 |
|---|---|---|---|---|---|---|---|---|
| params | 2,700 (2,700) | 0.484 [0.456, 0.512] | [0.388, 0.577] | 3.313 | −5.188 [−5.498, −4.890] | 433/431 (0.995; 0.983) | 8,640 (0.9971; 0.9957) | 16.000 |
| learned-disc | 2,700 (2,700) | 0.159 [0.146, 0.173] | [0.129, 0.187] | 5.655 | −2.846 [−3.076, −2.624] | 11/11 (1.000; 0.715) | 3,029 (0.9990; 0.9971) | 5.609 |
| rule-prior | 2,700 (2,700) | 0.159 [0.145, 0.174] | [0.126, 0.190] | 5.914 | −2.587 [−2.820, −2.362] | 17/17 (1.000; 0.805) | 3,241 (0.9951; 0.9920) | 6.002 |
| acoustic (acoustic-sub) | 500 (500) | 0.112 [0.076, 0.152] | [0.063, 0.173] | 7.125 | −0.878 [−1.384, −0.380] | 15/14 (0.933; 0.681) | 20 (1.0000; 0.8316) | 0.200 |
| ModePrior | 2,700 (2,700) | 0.030 [0.024, 0.036] | [0.023, 0.037] | 8.501 | — | 0/0 | 848 (0.9976; 0.9915) | 1.570 |
| uniform | 2,700 (2,700) | 0.004 [0.004, 0.004] | [0.004, 0.004] | 8.000 | −0.501 [−0.731, −0.292] | 0/0 | 0 | 0.000 |

- **Acoustic's Δlog2.** It is paired against ModePrior on the same 500 items, where ModePrior's log loss is
  8.003.
- **Acoustic over all groups.** Over all 540 groups, acoustic predicts 500 of 2,700 items and scores 0.024
  [0.017, 0.032].
- **At T98.** Params calls 762 bytes with 741 correct (0.972; CP95 [0.958, 0.983]).

**Readings (R5).**

| reading | row | result | verdict |
|---|---|---|---|
| R1 analogue | params top-1 | 0.484 [0.456, 0.512]; counter-block [0.388, 0.577] (descriptive) | ≥ 0.45 |
| R2 | params bytes | 431/433 = 0.995; CP95 [0.983, 0.9994] | **holds** |
| R2 | learned-disc / rule-prior bytes | 11/11, 17/17; CP95 lower 0.715 / 0.805 | not evaluable |
| R2 | acoustic bytes (subsample) | 14/15 = 0.933; CP95 [0.681, 0.998] | not evaluable (< 30 calls) |
| R3 | params / learned-disc / rule-prior bits | 0.9971 / 0.9990 / 0.9951; CP95 lower 0.9957 / 0.9971 / 0.9920 | all **hold** |
| R3 | acoustic bits (subsample) | 20/20; CP95 lower 0.832 | inconclusive |
| R4 | 9 controls | highest 0.016 (wrong-key acoustic) | no flag |

*Post hoc,* 25% of the registered block resamples fall below 0.45 and 4.5% below 0.40.

## Same items as acoustic (100 groups, 500 items per set)

| row | pro-E-A top-1 | pro-E-A bytes @T995 | pro-E-B top-1 | pro-E-B bytes @T995 |
|---|---|---|---|---|
| params | 0.456 [0.388, 0.526] | 68/68 | 0.436 [0.374, 0.500] | 69/68 |
| learned-disc | 0.160 [0.134, 0.188] | 2/2 | 0.132 [0.104, 0.160] | 1/1 |
| rule-prior | 0.124 [0.098, 0.152] | 3/3 | 0.152 [0.122, 0.184] | 3/3 |
| acoustic | 0.094 [0.060, 0.132] | 13/11 | 0.112 [0.076, 0.152] | 15/14 |
| ModePrior | 0.032 [0.018, 0.046] | 0/0 | 0.031 [0.017, 0.046] | 0/0 |

## Controls

Each control is read on the items it predicted, as registered.

**pro-E-A**

| control | reading subset | items provided | top-1 on provided | bytes @T995 called/correct | bits @T995 called (precision) |
|---|---|---|---|---|---|
| wg:rule-prior | pooled | 2,460 | 0.0041 | 4/0 | 2504 (0.514) |
| wg:params | wg-sub | 1,250 | 0.0040 | 44/0 | 1853 (0.482) |
| wg:learned-disc | wg-sub-ld | 1,250 | 0.0016 | 7/0 | 1404 (0.492) |
| wk:acoustic | wk-sub | 125 | 0.0160 | 1/0 | 5 (1.000) |
| derange:ModePrior | deranged-full | 2,460 | 0.0053 | 0/0 | 734 (0.492) |
| derange:rule-prior | deranged-full | 2,460 | 0.0028 | 14/0 | 2990 (0.494) |
| derange:params | deranged-full | 2,460 | 0.0020 | 352/0 | 7504 (0.500) |
| derange:learned-disc | deranged-full | 2,460 | 0.0037 | 10/0 | 2751 (0.490) |
| derange:acoustic | deranged-acoustic | 500 | 0.0100 | 13/0 | 27 (0.481) |

**pro-E-B**

| control | reading subset | items provided | top-1 on provided | bytes @T995 called/correct | bits @T995 called (precision) |
|---|---|---|---|---|---|
| wg:rule-prior | pooled | 2,700 | 0.0037 | 4/0 | 2811 (0.522) |
| wg:params | wg-sub | 1,250 | 0.0096 | 66/2 | 2100 (0.504) |
| wg:learned-disc | wg-sub-ld | 1,250 | 0.0024 | 2/0 | 1347 (0.492) |
| wk:acoustic | wk-sub | 125 | 0.0160 | 0/0 | 0 (—) |
| derange:ModePrior | deranged-full | 2,700 | 0.0019 | 0/0 | 848 (0.487) |
| derange:rule-prior | deranged-full | 2,700 | 0.0041 | 17/0 | 3241 (0.472) |
| derange:params | deranged-full | 2,700 | 0.0030 | 433/3 | 8640 (0.493) |
| derange:learned-disc | deranged-full | 2,700 | 0.0041 | 11/0 | 3029 (0.478) |
| derange:acoustic | deranged-acoustic | 500 | 0.0040 | 15/0 | 20 (0.550) |

- **Bytes on foreign ciphertext.** Params, learned-disc and rule-prior still call bytes on another group's
  ciphertext, and nearly all of those calls are wrong.
  - Wrong-group params called 44 bytes on A (0 correct) and 66 on B (2 correct). Chance expects 0.26 correct on
    66 calls, so P(≥ 2) = 0.03: small counts, noted.
  - The derangement controls keep the methods' own calls. Params' 352 and 433 calls give 0 and 3 correct.
  - Called bits on these controls are at chance: 0.47–0.52, or 0.55 on the 20 bits of acoustic's derangement on
    B. Acoustic's wrong-key control called only 5 bits on A and none on B.
- **Where calls mean something.** As amendment 1 states, calls are meaningful only on a group's own complete,
  CRC-valid ciphertext.
- **The acoustic wrong-key control.**
  - It sits at 2 of 125 items on each set (0.016), above uniform, as on every earlier set:
    - stage S 0.015;
    - pro-M-A 0.0158;
    - s28-new 0.0250 on 200 items, all hits on key byte 11;
    - TEST 0.014.
  - On pro-M-B it was 0.0667 on 60 items and flagged.
  - ModePrior scores 0.024 (A) and 0.020 (B) on the same items, so the control is at or below the content-prior
    level. Under uniform chance, P(≥ 2 of 125) = 0.086 per set.
  - The pro-M-B flag did not recur.

## Label check of wrong called bytes

The registered plausibility check (`label_check_E.py`) asks, for each wrong called byte, whether the label or the
prediction decodes to implausible text in the non-fill phases.

**pro-E-A**

| method | called @T995 | wrong | checked | prediction looks wrong | label looks wrong | undecided (both plausible) | undecided (both implausible) | not checkable |
|---|---|---|---|---|---|---|---|---|
| rule-prior | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| params | 352 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| learned-disc | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| acoustic | 13 | 2 | 2 | 0 | 0 | 2 | 0 | 0 |

**pro-E-B**

| method | called @T995 | wrong | checked | prediction looks wrong | label looks wrong | undecided (both plausible) | undecided (both implausible) | not checkable |
|---|---|---|---|---|---|---|---|---|
| rule-prior | 17 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| params | 433 | 2 | 2 | 1 | 0 | 0 | 1 | 0 |
| learned-disc | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| acoustic | 15 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |

No wrong call points to a label error.

## What the results mean

This section is descriptive. It changes no reading above.

1. **Params holds R1 on its point-estimate rule only.**
   - The margin is 0.006, or about 15 items of 2,460.
   - The counter-block interval spans the weakened and retraction bands. *Post hoc,* about 45% of block
     resamples fall below 0.45.
   - Session M was similar: it held by 0.018, with 23% of block resamples below 0.45.
2. **0x5x groups score about 0.22, as on every set. The score outside 0x5x fell again.** The pre-declared `0x5x`
   stratum holds 36% of groups in both sets (176 of 492 and 193 of 540).

   | set | share of 0x5x groups | params top-1, 0x5x | params top-1, rest | params top-1, all |
   |---|---:|---:|---:|---:|
   | DEV (stage S) | 15.5% | 0.219 | 0.725 | 0.647 |
   | live (stage S) | 31% | 0.197 | 0.713 | 0.551 |
   | pro-M-A | 39.4% | 0.210 | 0.636 | 0.468 |
   | pro-M-B | 29.0% | 0.216 | 0.658 | 0.530 |
   | s28-new (sealed) | 68% | 0.216 | 0.454 | 0.292 |
   | TEST (sealed) | 50.4% | 0.202 | 0.653 | 0.426 |
   | **pro-E-A** | 35.8% | 0.224 | 0.585 | 0.456 |
   | **pro-E-B** | 35.7% | 0.230 | 0.626 | 0.484 |

   - **Stable inside 0x5x.** Params' top-1 on 0x5x groups is 0.197–0.230 on every set. Rule-prior and
     learned-disc also drop there: 0.074 and 0.095 on A, 0.075 and 0.089 on B, against 0.180 / 0.193 and
     0.206 / 0.198 elsewhere.
   - **Moving outside it.** The rest moves between 0.454 (s28-new) and 0.725 (DEV).
   - **Against live, which has a similar mix, the drop is mostly outside 0x5x.** These figures use live's exact
     share, 143/455 = 0.314.
     - pro-E-A is 0.095 lower. The mix accounts for −0.016 to −0.022, the 0x5x score for +0.008 to +0.010, and
       the lower rest score for −0.082 to −0.088.
     - Standardised to the live mix, pro-E-A would score 0.472 and pro-E-B 0.502.
   - **Against DEV both parts matter.** pro-E-A is 0.191 lower: −0.073 to −0.103 from the mix and −0.090 to
     −0.118 from the rest.
   - **Order.** Each range spans the two orders of the decomposition (mix first or rates first). The decomposition
     is descriptive.
3. **Called-byte precision is the stable property.** Params' T995 byte calls held on every set with enough calls:
   - live: 459/461;
   - pro-M-A: 1,288/1,291;
   - pro-M-B: 283/284;
   - TEST: 1,228/1,229;
   - pro-E-A: 351/352;
   - pro-E-B: 431/433.

   On s28-new there were too few calls to judge: 39/39, CP95 lower 0.910, not evaluable. No set gave a
   wrong-side result.
4. **No sign of class-B label errors.**
   - Within mode class, the two sets agree: params scores 0.224 against 0.230 on 0x5x groups, and 0.585 against
     0.626 elsewhere.
   - *Post hoc,* confident-but-wrong predictions (confidence ≥ 0.9) are 7/508 on A and 7/610 on B (Fisher
     p = 0.79). Wrong called bits are 30/7,504 and 25/8,640 (p = 0.28).
   - Every class-B provenance stratum's interval contains the pooled B estimate (0.484). The lowest is XOR-link,
     0.406 [0.315, 0.497] on 33 groups.
   - The B-only and A-overlap strata say little here: they hold 536 and 4 groups.
   - The 5 weakest fill labels are too few to read separately.
5. **Yokohama groups are too few to compare receivers.**
   - The per-stream rows overlap: 40 (A) and 45 (B) of the Yokohama-row groups are also in the Edogawa row.
   - *Post hoc,* on disjoint groups: Yokohama-only 0.394 on 34 groups (A) and 0.320 on 5 (B), against
     Edogawa-only 0.465 on 418 and 0.480 on 490.
   - On A the difference is −0.071, with an interval of [−0.19, +0.06].

## Caveats

- **One broadcast.** Both sets come from one hour of one broadcast received twice. They share time, content and
  carousel, but hold almost entirely different groups (4 of B's 540 groups are also in A), labelled by different
  routes.
  - pro-E-B is in effect one receiver: 535 of its 540 groups are in the Edogawa capture.
- **Which interval to read.** The group-bootstrap intervals treat groups as independent. The counter-block
  intervals are registered as descriptive, are much wider, and no reading uses them.
- **Byte and bit bounds.** The CP95 bounds treat calls as independent. The calls come from one hour, and almost
  all come from groups outside 0x5x: 340 of 352 on A and 421 of 433 on B.
- **Weak baseline.** ModePrior's log loss is worse than uniform's (8.544 and 8.501, against 8.000), as on session
  M. Its top-1 is about 8–9 times uniform, so the loss reflects overconfidence.
  - Every pooled-row Δlog2 vs ModePrior on this page is therefore about 0.54 (A) or 0.50 (B) bits more
    favourable than the same difference against uniform.
  - On acoustic's subsample rows the gap is 0.33 (A) and 0.003 (B).
  - Params gains 4.50 and 4.69 bits over uniform.
- **Class-B evidence.** The verifier's tally (README seal section, corrected) places every label once:
  - 495 of 540 class-B labels sit inside the CRC span of a recurring record;
  - 1 sits in a non-recurring CRC span;
  - 15 rest on zero padding or the mandatory fill block of a record. The 5 that rest on the mandatory fill block
    alone are the weakest labels in the set.
  - 25 rest on two-displacement XOR agreement;
  - 4 rest on a 16-byte block equal to a class-A-keyed copy.

  The Yokohama class-B run's period (4,685) passed its confirmation rule only at the minimum.
- **Tiny strata.** Strata of 2 to 12 groups have degenerate or very wide intervals. These include the Yokohama
  captures of pro-E-B, A-overlap and B-opening.
- **Thresholds.** Learned-disc's thresholds are in-sample on DEV, and acoustic's byte threshold failed on live.

## Strata (descriptive, never used to choose anything)

Params by subset and stratum. The per-method strata for every row are in `report_E.json` (`strata_table`).

**pro-E-A**

| stratum | groups | params top-1 [group CI] | counter-block CI | ModePrior top-1 | params bytes @T995 |
|---|---|---|---|---|---|
| pooled | 492 | 0.456 [0.426, 0.487] | [0.358, 0.548] | 0.036 | 352/351 |
| pro-E-7l4iou-6140-s01 | 458 | 0.461 [0.430, 0.492] | [0.363, 0.550] | 0.036 | 334/333 |
| pro-E-jl1edu-6140-s01 | 10 | 0.600 [0.400, 0.800] | [0.360, 0.867] | 0.110 | 12/12 |
| pro-E-jl1edu-6140-s02 | 24 | 0.308 [0.183, 0.442] | [0.160, 0.760] | 0.000 | 6/6 |
| acoustic-sub | 100 | 0.456 [0.388, 0.526] | [0.360, 0.553] | 0.032 | 68/68 |
| wg-sub | 250 | 0.434 [0.394, 0.476] | [0.347, 0.520] | 0.034 | 179/178 |
| wk-sub | 25 | 0.584 [0.440, 0.712] | [0.458, 0.717] | 0.024 | 24/24 |
| stream:Edogawa 6140 | 458 | 0.461 [0.430, 0.492] | [0.363, 0.550] | 0.036 | 334/333 |
| stream:Yokohama 6140 | 74 | 0.405 [0.322, 0.492] | [0.246, 0.639] | 0.031 | 42/42 |
| 0x5x:5x | 176 | 0.224 [0.192, 0.255] | [0.196, 0.256] | 0.018 | 12/12 |
| 0x5x:rest | 316 | 0.585 [0.549, 0.622] | [0.484, 0.660] | 0.045 | 340/339 |
| gate:16/16 | 69 | 0.446 [0.368, 0.528] | [0.325, 0.571] | 0.046 | 53/53 |
| gate:15/16 | 423 | 0.458 [0.426, 0.490] | [0.363, 0.550] | 0.034 | 299/298 |

**pro-E-B**

| stratum | groups | params top-1 [group CI] | counter-block CI | ModePrior top-1 | params bytes @T995 |
|---|---|---|---|---|---|
| pooled | 540 | 0.484 [0.456, 0.512] | [0.388, 0.577] | 0.030 | 433/431 |
| pro-E-B-7l4iou-6140-s01 | 535 | 0.486 [0.459, 0.514] | [0.389, 0.579] | 0.030 | 432/430 |
| pro-E-B-jl1edu-6140-s01 | 2 | 0.400 [0.400, 0.400] | [0.400, 0.400] | 0.000 | 0/0 |
| pro-E-B-jl1edu-6140-s02 | 3 | 0.267 [0.000, 0.600] | [0.100, 0.600] | 0.033 | 1/1 |
| acoustic-sub | 100 | 0.436 [0.374, 0.500] | [0.346, 0.526] | 0.031 | 69/68 |
| wg-sub | 250 | 0.486 [0.445, 0.528] | [0.384, 0.583] | 0.032 | 214/213 |
| wk-sub | 25 | 0.472 [0.336, 0.608] | [0.344, 0.600] | 0.020 | 19/18 |
| stream:Edogawa 6140 | 535 | 0.486 [0.459, 0.514] | [0.389, 0.579] | 0.030 | 432/430 |
| stream:Yokohama 6140 | 50 | 0.524 [0.436, 0.608] | [0.329, 0.705] | 0.026 | 31/31 |
| 0x5x:5x | 193 | 0.230 [0.199, 0.260] | [0.201, 0.263] | 0.022 | 12/12 |
| 0x5x:rest | 347 | 0.626 [0.594, 0.656] | [0.533, 0.695] | 0.034 | 421/419 |
| Bprov:phrase | 344 | 0.477 [0.441, 0.512] | [0.372, 0.577] | 0.034 | 282/281 |
| Bprov:fill | 151 | 0.515 [0.464, 0.566] | [0.417, 0.612] | 0.023 | 125/125 |
| Bprov:opening | 12 | 0.533 [0.350, 0.717] | [0.345, 0.709] | 0.017 | 7/6 |
| Bprov:xorlink | 33 | 0.406 [0.315, 0.497] | [0.293, 0.515] | 0.018 | 19/19 |
| B-only | 536 | 0.485 [0.457, 0.513] | [0.387, 0.579] | 0.030 | 433/431 |
| A-overlap | 4 | 0.450 [0.250, 0.700] | [0.200, 0.600] | 0.000 | 0/0 |

## Procedural notes (not registered)

- **Scripts written after scoring.** `tables_E.py`, which only formats this page's tables from the scored files,
  was written at 00:28Z, after scoring. The scorer, label check and report builder predate the plan commit, and
  their hashes are in the plan.
- **Not run.** `diag_wk_acoustic.py`, copied from session M, was not run.

## Files

The run directory is `work/acquire/score-E/` (untracked):

- `report_E.json` and `scored/pro-E-{A,B}.json`;
- the prediction files and `predictions.sha256.json`;
- the hash checks before the run (`hash_check.pre.json`), at runner start, after the run (`hash_check.post.json`)
  and after scoring (`hash_check.final.json`);
- the matching `verify_plan.*.json` records;
- `logs/`;
- `review/` (the reviewers' scripts and outputs).
