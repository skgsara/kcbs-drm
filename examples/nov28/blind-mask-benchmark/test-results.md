# Sealed TEST run under amendment 1 (November 29)

This page reports the single sealed TEST run of the four frozen mask methods. The run followed
[`amendment-1.md`](amendment-1.md) (SHA-256 `f9389780…6605`, committed at `e8c5f55`).

- **Driver.** [`scripts/run_sealed_test.py`](../../../scripts/run_sealed_test.py).
- **Evaluator.** [`scripts/eval_mask_predictions.py`](../../../scripts/eval_mask_predictions.py) as patched.
- **Run.**
  - The run plan was written at 13:22:59Z (SHA-256 `184229d3…5531`, repository head `be71c06`). That was before
    any method ran and before truth was opened.
  - Truth was parsed once, by the scorer, at 21:00:29Z. At both preflights its bytes were only hashed, not
    parsed.
  - The complete report was written at 21:01:10Z.
- **Files.** The full aggregate report is [`test-run/report.json`](test-run/report.json) (SHA-256 `79e1eac0…5c5b`).
  The result tables below take their values from it.
  - The earlier-sets table cites its own sources.
  - The timeline comes from the run ledger.
  - [`test-run/tables.md`](test-run/tables.md) is the verbatim output of
    [`test-run/render_tables.py`](test-run/render_tables.py). It covers the decision, primary, secondary, leakage,
    row and audit tables.
  - The bootstrap-guard and control-calls tables cite their `report.json` paths where they appear.
- **What the report holds.** It has aggregate numbers only: no labels, no predictions and no per-item values. The
  prediction files, ledger and job logs stay in the untracked run directory
  `work/sealed-test/run-20261129T132258Z/`.
- **Scope.** This was the only sealed run under amendment 1, and it covers TEST T1 only.
  - Syn-test (TH), also named in protocol rule 4, was not run and stays sealed.
  - No method file, model, weight or threshold changed after the freeze.
  - Nothing was rescored.

## Result in brief

- **Params top-1.** Params scores tie-aware top-1 **0.426 [0.410, 0.442]** over all 9,015 TEST T1 items.
  - Under the fixed line this is **weakened**. 0.426 is below 0.45 but not below 0.40; the weakened band runs from
    0.40 to 0.45.
  - The outcome follows mechanically from the point estimate.
  - **The verdict is not robust to the capture mix.** The group-bootstrap interval [0.410, 0.442] resamples groups
    and ignores clustering by capture (amendment section 3.9). The per-capture rows are the guard, and there params
    runs from 0.198 to 0.728.
  - Post hoc, resampling the four captures themselves (all 256 item-weighted draws) gives a 95% range of about
    0.26–0.62. 37% of the draws fall below 0.40 and 44% reach 0.45. With a different mix of four captures, the
    same rule could as easily have given "retracted" or "holds".
- **Params called bits and bytes.** Both claims **hold** at T(·, 0.995).
  - Bits: 25,870 called, 25,796 correct; precision 0.9971, CP95 lower bound 0.9964.
  - Bytes: 1,229 called, 1,228 correct; precision 0.9992, CP95 lower bound 0.9955.
- **Learned-disc.** Its called-bit claim holds. Its byte line is inconclusive: 42 calls, 41 correct, CP95 lower
  bound 0.874.
- **Rule-prior.** Its called-bit claim holds. Its byte calls (33 of 33 correct on TEST) are reported as no claim,
  because of the live K6 retraction (8/10).
- **Acoustic.** Its called-bit line is inconclusive: 116/116 called bits correct, CP95 lower bound 0.969. Its byte
  calls are no claim: 69 of 76 correct.
- **Leakage.** No method is flagged. Every wrong-group, wrong-key and derangement control stays at top-1 ≤ 0.014 on
  the items it predicts, below the 0.05 flag.
- **Audit.** The audited-label check found no contradicted TEST label in any of the 4 captures.

## Decision lines (amendment section 4)

All lines apply at the primary threshold T(·, 0.995) on the primary readout. That readout is the frozen TEST
truth, pooled. For acoustic it is the completed-chunk subsample row: all 16 chunks, 400 groups, 2,000 items.

| method | readout row | unit | called | correct | precision | CP95 lower | line | outcome |
|---|---|---|---|---|---|---|---|---|
| params | pooled | top-1 | — | — | (top-1) 0.4257 | — | ≥ 0.45 holds; < 0.40 retracted; between: weakened | **weakened** |
| params | pooled | bits | 25,870 | 25,796 | 0.9971 | 0.9964 | CP95 lower ≥ 0.99 | **holds** |
| params | pooled | bytes | 1,229 | 1,228 | 0.9992 | 0.9955 | CP95 lower ≥ 0.97 | **holds** |
| learned-disc | pooled | bits | 9,864 | 9,846 | 0.9982 | 0.9971 | CP95 lower ≥ 0.99 | **holds** |
| learned-disc | pooled | bytes | 42 | 41 | 0.9762 | 0.8743 | ≥ 30 calls, point ≥ 0.97, CP95 lower < 0.97 | **inconclusive** |
| rule-prior | pooled | bits | 10,412 | 10,383 | 0.9972 | 0.9960 | CP95 lower ≥ 0.99 | **holds** |
| rule-prior | pooled | bytes | 33 | 33 | 1.0000 | 0.8942 | K6 retraction (section 1) | not a claim |
| acoustic | acoustic_completed | bits | 116 | 116 | 1.0000 | 0.9687 | point ≥ 0.99, CP95 lower < 0.99 | **inconclusive** |
| acoustic | acoustic_completed | bytes | 76 | 69 | 0.9079 | 0.8194 | byte calls are not claims (section 1) | not a claim |

- **Leakage.** No method has a control above 0.05, so no outcome above is changed to "not established".
- **Verdict and claim.** For every row the claim equals the line's verdict (`report.json` → `decisions`).

## Numbers at the primary threshold T(·, 0.995)

- **Primary and secondary.** Under amendment section 3, only top-1 and bits per group (with precision) are
  primary numbers. Bytes, log2 loss and Δlog2 are secondary, even at this threshold.
  - The byte decision lines of section 4 still apply to bytes at T995.
- **Intervals.** The 95% intervals on top-1, log2 loss and bits per group are group-bootstrap intervals (2,000 resamples,
`default_rng(20261128)`, paired across methods).
  - The Δlog2 interval is the paired bootstrap of the per-item difference to ModePrior.
  - Precision is given with its two-sided Clopper-Pearson lower bound.

| method | readout row | items | top-1 [95% CI] | log2 loss [95% CI] | Δlog2 vs ModePrior [95% CI] | bits called/correct | precision (CP95 lower) | bits/group [95% CI] | bytes called/correct | precision (CP95 lower) |
|---|---|---|---|---|---|---|---|---|---|---|
| params | pooled | 9,015 | **0.426** [0.410, 0.442] | 3.697 [3.595, 3.798] | −4.191 [−4.348, −4.033] | 25,870/25,796 | 0.9971 (0.9964) | **14.35** [13.92, 14.79] | 1,229/1,228 | 0.9992 (0.9955) |
| learned-disc | pooled | 9,015 | 0.1608 [0.153, 0.168] | 5.640 [5.597, 5.683] | −2.249 [−2.353, −2.151] | 9,864/9,846 | 0.9982 (0.9971) | 5.47 [5.37, 5.58] | 42/41 | 0.9762 (0.8743) |
| rule-prior | pooled | 9,015 | 0.1605 [0.153, 0.168] | 5.816 [5.773, 5.857] | −2.073 [−2.178, −1.975] | 10,412/10,383 | 0.9972 (0.9960) | 5.77 [5.67, 5.88] | 33/33 | 1.0000 (0.8942) |
| acoustic | acoustic_completed | 2,000 | 0.099 [0.082, 0.119] | 7.242 [7.063, 7.416] | −0.866 [−1.139, −0.586] | 116/116 | 1.0000 (0.9687) | 0.29 [0.21, 0.39] | 76/69 | 0.9079 (0.8194) |
| ModePrior | pooled | 9,015 | 0.037 [0.033, 0.041] | 7.889 [7.798, 7.985] | — | 2,208/2,204 | 0.9982 (0.9954) | 1.22 [1.17, 1.28] | 0/0 | — |
| uniform | pooled | 9,015 | 0.004 | 8.000 | +0.111 [0.015, 0.202] | 0/0 | — | 0 | 0/0 | — |
| *ModePrior* | *acoustic_completed* | *2,000* | *0.039 [0.031, 0.047]* | *8.108 [7.892, 8.326]* | — | | | | | |

- **Acoustic's reference row.** Acoustic's Δlog2 is paired against ModePrior on the same 2,000 subsample items:
  ModePrior's log2 loss is 8.108 there (italic row), not the pooled 7.889.
- **Bootstrap guard on called bits.** The CP95 bound treats bits as independent (section 7), so the group
  bootstrap of bit precision is reported beside it. At T(bits, 0.995) its 95% intervals are:

  | method | bootstrap 95% interval |
  |---|---|
  | params | [0.9959, 0.9982] |
  | learned-disc | [0.9971, 0.9991] |
  | rule-prior | [0.9957, 0.9986] |
  | acoustic | [1.000, 1.000] |

  - Each lower end is above 0.99.
  - Acoustic's interval is degenerate: 116 calls with no error give 1.0 in every resample. It says nothing beyond
    the CP bound, and its line stays inconclusive.
  - Source: `report.json` → `results.<method>.rows.<row>.bootstrap95["bits_precision@0.995"]`.
- **Acoustic outside its subsample.** Acoustic predicts only its 400-group subsample.
  - Its pooled row counts the other 7,015 items as missing, scored 1/256 and never called.
  - On all 9,015 items its top-1 is 0.0250 [0.0207, 0.0298], log2 loss 7.832 and Δlog2 vs ModePrior −0.057
    [−0.166, +0.042]. Its bits per group at T995 are 0.064.
  - The decision lines use its completed-chunk subsample row (amendment section 3.10).
- **Anomalies.** `report.json` lists exactly three, all abstentions by design:
  - `acoustic`: 7,015 of 9,015 items missing;
  - `wk:acoustic`: 8,515 missing (the wrong-key control covers 100 groups);
  - `derange:acoustic`: 7,015 missing.

  No other anomaly is listed: no scoring failure, ModePrior mismatch, audit failure or target mismatch.
  - Inputs and truth list the same target cells (`inputs_target_equals_truth_target` is true).
  - No prediction file has unused entries.
  - No other method has a missing item.
- **ModePrior check.** The ModePrior row was checked against the evaluator's own baseline file
  `test.T1.mode_prior.npz`. The items are the same and the largest |Δ log p| is 0.0.

## Secondary numbers (T(·, 0.98))

| method | readout row | bits called/correct | precision (CP95 lower) | bits/group | bytes called/correct | precision (CP95 lower) |
|---|---|---|---|---|---|---|
| params | pooled | 31,035/30,751 | 0.9908 (0.9897) | 17.21 | 2,152/2,074 | 0.9638 (0.9550) |
| learned-disc | pooled | 13,226/13,084 | 0.9893 (0.9874) | 7.34 | 42/41 | 0.9762 (0.8743) |
| rule-prior | pooled | 13,542/13,397 | 0.9893 (0.9874) | 7.51 | 33/33 | 1.0000 (0.8942) |
| acoustic | acoustic_completed | 577/559 | 0.9688 (0.9511) | 1.44 | 76/69 | 0.9079 (0.8194) |
| ModePrior | pooled | 3,033/3,001 | 0.9894 (0.9851) | 1.68 | 0/0 | — |

- **What the precisions mean here.** At T(·, 0.98) the target precision is 0.98.
  - Params bytes reach 0.964 against that target. That is a clear miss: CP95 [0.955, 0.971], upper end below 0.98.
    It is also the fourth set in a row to miss this target: live 0.976, pro-M-A 0.965, pro-M-B 0.963.
  - Acoustic bytes (0.908) are also clearly below the target.
  - Learned-disc bytes (41/42 = 0.976, one error, CP95 [0.874, 0.999]) cannot be told apart from 0.98.
  - Every bit row is at or above 0.98 except acoustic, which reaches 0.969.
  - T98 numbers carry no decision line.
- **Shared byte threshold.** Learned-disc, rule-prior and acoustic use the same byte threshold at both targets
  (section 2), so their byte rows repeat.

## Leakage controls

| method | control | items predicted | top-1 on predicted | flag (> 0.05) |
|---|---|---|---|---|
| params | wrong-group | 9,015 | 0.0045 | no |
| params | derangement | 9,015 | 0.0041 | no |
| learned-disc | wrong-group | 9,015 | 0.0040 | no |
| learned-disc | derangement | 9,015 | 0.0043 | no |
| rule-prior | wrong-group | 9,015 | 0.0039 | no |
| rule-prior | derangement | 9,015 | 0.0043 | no |
| acoustic | wrong-key (chunks 1–4, 100 groups) | 500 | 0.0140 | no |
| acoustic | derangement | 2,000 | 0.0060 | no |
| ModePrior | derangement | 9,015 | 0.0042 | no |

- **Chance level.** Uniform top-1 is 1/256 = 0.0039.
- **Acoustic wrong-key.** This control scores 0.014 (7 of 500 items), above uniform but below the 0.05 flag.
  - The same control scored 0.015 on live and 0.0158 on pro-M-A.
  - On pro-M-B it flagged at 0.0667 on 60 items.
  - The session-M write-up found it tracks params, and at those counts could not separate a floor of about 1.5%
    from leakage.
  - Acoustic's "no flag" on TEST is therefore rule-mechanical. It is not strong evidence against a key-independent
    channel.

## Rows

All numbers are tie-aware top-1 unless stated otherwise.

- **Acoustic in these tables.** Acoustic is shown on the items it predicts, as "(top-1 on n)". Every other method
  is scored on all items of the row.
- **Full rows.** Every row, with bootstrap intervals, is in `report.json` → `results.<method>.rows`.
- **Δlog2 per row.** The paired Δlog2 vs ModePrior for each row is in `results.<method>.vs_modeprior.<row>`.

### Per TEST capture

| capture | items | params | learned-disc | rule-prior | acoustic | ModePrior | params bits/group @T995 (precision) | params bytes @T995 called/correct | params Δlog2 vs ModePrior |
|---|---|---|---|---|---|---|---|---|---|
| nov25-2242-3205-hl5ntr | 2,985 | 0.536 | 0.199 | 0.199 | (0.114 on 500) | 0.042 | 17.18 (0.9971) | 613/612 | −5.372 |
| nov26-0500-3205-hl5ntr | 1,105 | 0.728 | 0.235 | 0.214 | (0.160 on 500) | 0.044 | 22.90 (0.9976) | 328/328 | −6.936 |
| nov26-0642-merged | 1,930 | 0.435 | 0.134 | 0.134 | (0.094 on 500) | 0.033 | 15.22 (0.9986) | 276/276 | −4.306 |
| nov26-1008-merged | 2,995 | **0.198** | 0.113 | 0.120 | (0.028 on 500) | 0.032 | 7.81 (0.9949) | 12/12 | −1.928 |

### Per (role, j)

| role, j | items | params | learned-disc | rule-prior | acoustic | ModePrior | params bits/group @T995 (precision) | params bytes @T995 called/correct | params Δlog2 vs ModePrior |
|---|---|---|---|---|---|---|---|---|---|
| r1j0 | 1,803 | 0.424 | 0.364 | 0.422 | (0.198 on 400) | 0.109 | 4.34 (0.9941) | 165/164 | −3.267 |
| r1j1 | 1,803 | 0.516 | 0.050 | 0.038 | (0.113 on 400) | 0.006 | 2.34 (0.9972) | 314/314 | −4.883 |
| r1j2 | 1,803 | 0.461 | 0.156 | 0.170 | (0.107 on 400) | 0.033 | 4.27 (0.9992) | 253/253 | −6.837 |
| r1j3 | 1,803 | 0.478 | 0.146 | 0.118 | (0.072 on 400) | 0.010 | 2.38 (0.9986) | 470/470 | −4.083 |
| r1j4 | 1,803 | 0.250 | 0.087 | 0.055 | (0.005 on 400) | 0.028 | 1.02 (0.9978) | 27/27 | −1.886 |

### Strict labels, audit, mode-class strata, acoustic subsample

| row | items | params | learned-disc | rule-prior | acoustic | ModePrior | params bits/group @T995 (precision) | params bytes @T995 called/correct | params Δlog2 vs ModePrior |
|---|---|---|---|---|---|---|---|---|---|
| strict-label subset | 7,290 | 0.405 | 0.156 | 0.159 | (0.096 on 1,560) | 0.039 | 13.81 (0.9971) | 926/926 | −3.980 |
| copy-contradicted groups excluded | 9,015 | 0.426 | 0.161 | 0.161 | (0.099 on 2,000) | 0.037 | 14.35 (0.9971) | 1,229/1,228 | −4.191 |
| audited-label readout | 9,015 | 0.426 | 0.161 | 0.161 | (0.099 on 2,000) | 0.037 | 14.35 (0.9971) | 1,229/1,228 | −4.191 |
| stratum `0x5x` | 4,545 | **0.202** | 0.101 | 0.104 | (0.034 on 920) | 0.026 | 8.01 (0.9978) | 25/25 | −2.113 |
| stratum `other` | 4,470 | **0.653** | 0.221 | 0.218 | (0.155 on 1,080) | 0.048 | 20.79 (0.9969) | 1,204/1,203 | −6.304 |
| acoustic subsample (= completed chunks) | 2,000 | 0.497 | 0.168 | 0.175 | 0.099 | 0.039 | 16.31 (0.9982) | 347/347 | −4.846 |

- **Copy-contradicted row.** The builder's copy check contradicted 14 TEST groups (amendment section 11). None of
  them is in the frozen truth, so this row excludes 0 items, as expected, and equals the pooled row.
- **Audited rows.** The audit contradicted no group, so every audited row equals its primary row.
  - That holds per capture, per (role, j), strict, by stratum and on the subsample.
  - `report.json` stores only the pooled audited row.
- **Params on the acoustic subsample.** Params scores 0.497 there, against 0.426 pooled.
  - The subsample gives each capture equal weight (100 groups). That lowers the weight of nov26-1008-merged
    (params 0.198) and doubles that of nov26-0500-3205-hl5ntr (params 0.728).
  - Equal weights applied to the per-capture scores predict about 0.474.
  - The remaining ~0.02 comes from which groups were drawn. The report cannot break it down further.
  - This is descriptive only.

## Audited-label check (amendment section 10)

| capture | period declared / estimated (matches) | data units | labelled groups | confirmed | no informative block | unconfirmed (no witness) | contradicted |
|---|---|---|---|---|---|---|---|
| nov25-2242-3205-hl5ntr | 700 / 700 (749) | 2,345 | 597 | 568 | 19 | 10 | 0 |
| nov26-0500-3205-hl5ntr | 700 / 700 (99) | 1,291 | 221 | 177 | 10 | 34 | 0 |
| nov26-0642-merged | 700 / 700 (330) | 1,613 | 386 | 341 | 14 | 31 | 0 |
| nov26-1008-merged | 878 / 878 (944) | 2,290 | 599 | 581 | 12 | 6 | 0 |

- **Result.** 1,667 of the 1,803 labelled groups are confirmed in the sense of amendment section 10.3, and none
  is contradicted.
  - Confirmed means an informative 4-gram of key bytes 8–15 recurs elsewhere in the capture's label-decrypted
    text, at a counter at least 20 away.
  - This is consistency with other labels, not independent ground truth.
- **Period.** The period estimated from the TEST data equals the declared period in every capture.

## Reading the result

This section is descriptive and post hoc. It changes no outcome above.

- **Params' byte and bit calls held on TEST.** Precision at T(·, 0.995) held for params on new captures.
  - Bytes: 1,228 of 1,229 correct.
  - Bits: 0.9971.
  - Precision at a fixed cutoff is what the cutoffs were fitted for. A holding line does not show that the
    confidences are calibrated in general.
  - Only the T995 cutoffs held. Params' T98 byte cutoff misses its 0.98 target (0.964, CP95 upper 0.971), as it
    did on every earlier set.
- **Params top-1 against earlier sets.**

  | set | params top-1 |
  |---|---|
  | DEV common subset | 0.647 |
  | live, out-of-time | 0.551 |
  | session-M prospective pro-M-A | 0.468 |
  | session-M prospective pro-M-B | 0.530 |
  | sealed s28-new set | 0.292 |
  | **sealed TEST** | **0.426** |

  - **Sources.** [`method-panel/live-results.md`](method-panel/live-results.md),
    [`../prospective-acquisition/score-M/results.md`](../prospective-acquisition/score-M/results.md) and
    [`../release-sample-set/score/results.md`](../release-sample-set/score/results.md).
  - **Not pooled.** These sets are reported separately and are not pooled.
- **Mode class.** Descriptively, the pre-declared `0x5x` stratum accounts for much of the gap to live.
  - On TEST, params scores 0.202 on `0x5x` groups and 0.653 elsewhere. On live it scored 0.197 and 0.713.
  - Most of the difference is the mix. `0x5x` groups are 50.4% of TEST items (4,545 of 9,015), against 31% on
    live.
  - Reweighting the live per-stratum scores to the TEST mix gives about 0.453 (0.504 × 0.197 + 0.496 × 0.713).
    That leaves about 0.03 of the drop to lower scores in the `other` stratum.
  - That residual is not specific to TEST. On TEST, `other` scores 0.653. That matches session M (0.636 and
    0.658), not live (0.713). Session M already found that the "mix only" reading did not carry over.
  - This is a descriptive decomposition, not a registered test.
- **The drop is concentrated in one capture.**
  - Params scores 0.198 on nov26-1008-merged and 0.435–0.728 on the other three.
  - Leaving that capture out gives 0.539.
  - That figure is leave-worst-out, chosen after seeing the outcome. Live kept its own low-scoring session
    (s03, 0.154), so it does not show that the rest of TEST matches live.
  - This overlaps with the `0x5x` account above, and the two are not additive. The report has no
    capture × stratum row to separate them.
  - nov26-1008-merged is also the only TEST capture whose declared carousel period is 878; the other three have
    700. With a single such capture, this is an observation, not an explanation.
  - On nov26-1008-merged params calls only 12 bytes, all correct.
    - That is too few to say anything about byte precision on this capture (CP95 lower 0.735). The decision lines
      apply only to the pooled row.
    - Its called-bit precision there, 0.9949 (CP95 lower 0.992), is the lowest of the four captures.
- **Learned-disc and rule-prior.** Both are far below params on top-1, at 0.161.
  - Their called bits hold with large margins: bootstrap lower ends 0.997 and 0.996.
  - Learned-disc's byte line is inconclusive, not retracted: 41 of 42 correct, with a lower bound below 0.97 on
    so few calls.
- **Acoustic.** It is the weakest method on its own subsample (0.099). It beats ModePrior in log loss there
  (Δ −0.87).
  - ModePrior's log loss on this subsample is 8.108, 0.11 bits above uniform. The paired 95% CI is −0.33 to +0.11,
    which cannot be told apart from zero.
  - Against uniform, acoustic gains 0.76 bits.
  - With 116 calls its bit line could only be inconclusive or retracted: 116/116 gives a CP95 lower bound of
    0.969.
  - At T98 its bit precision is 0.969, below that target, as on live (0.955).
  - Its byte calls (69/76 correct) agree with the live finding (57/71) that its byte cutoff is not calibrated.

## Known limits (amendment section 7)

- **Confidence and foreign ciphertext.** A method's confidence does not detect ciphertext that belongs to another
  group. On the live wrong-group control params called 98 bytes, of which 1 was correct. Calls are meaningful only
  for complete, CRC-valid groups.
  - The TEST controls show the same thing. On ciphertext from the wrong group, every method still calls bytes,
    and nearly all of those calls are wrong:

    | control | bytes called @T995 | correct | bits called @T995 | correct |
    |---|---|---|---|---|
    | params wrong-group | 273 | 3 | 12,186 | 6,033 |
    | learned-disc wrong-group | 42 | 0 | 9,864 | 4,984 |
    | rule-prior wrong-group | 39 | 0 | 10,076 | 5,066 |
    | acoustic wrong-key | 2 | 0 | 4 | 4 |

  - The derangement control moves each method's predictions onto another group's truth. It keeps the same calls,
    for example params' 1,229 bytes, of which 12 are then correct.
  - Called bits on the wrong-group and derangement controls are right 0.48–0.51 of the time, which is chance for
    a bit. Acoustic's wrong-key control called only 4 bits.
  - The precision figures therefore apply only to predictions on the group's own ciphertext. Amendment section 7
    further limits calls to complete, CRC-valid groups.
  - Source: `results["wg:*" | "wk:acoustic" | "derange:*"].rows.pooled["0.995"]`.
- **Learned-disc thresholds.** They are in-sample on DEV.
- **Out-of-capture, not out-of-time.** TEST is out-of-capture, not out-of-time, for the byte-prior corpora of
  rule-prior and ModePrior. On DEV these priors were checked only leave-capture-out.
- **Bit bound under correlation.** The CP95 bound on called bits treats bits as independent, so it is optimistic
  under within-byte and within-group correlation.
  - The group bootstrap above is the guard. For params, learned-disc and rule-prior its lower end is also above
    0.99.
  - The decision line itself is unchanged.
- **Audit scope.** The audit can only remove labels that a confirmed carousel copy contradicts in two or more of
  key units 4–7.
  - Wrong labels without such a copy stay in.
  - A single wrong unit at the record CRC cannot be told from the pass-to-pass toggle, and is deliberately not
    counted.

## How the run went

| time (UTC) | event |
|---|---|
| 13:22:58 | driver start (`--run`) |
| 13:22:59 | Preflight: 95 manifest entries matched, no blocker. Sealed files, truth included, were hashed (not parsed) only after a clean stage 1. Run plan written: 27 jobs plus 5 rehearsal jobs; deadline 2026-11-30 19:22:59Z. Canary pass: 44 denied, 3 absent, 21 readable. |
| 13:23:55 | rehearsal pass on the 2-group `live.T1` slice; TEST jobs start |
| 13:24:36 | rule-prior main and wrong-group, and ModePrior, complete |
| 15:14:37 | learned-disc main complete (6,601 s) |
| 15:57:24 | params main complete (9,168 s; the estimate was 4.6 h) |
| 15:14–16:34 | acoustic main chunks 1–16 complete (410–454 s each) |
| 16:33:00, 16:34:30 | params and learned-disc wrong-group controls start |
| after 16:34:30 | the cloud container was restarted, killing the driver and both wrong-group jobs. The ledger has no event between 16:34:30 and 18:24:35. From the session (not from the run records): the session's keep-alive watcher ended at 17:18, and the restart was found at 18:23. |
| 18:24:35 | `--restore-permissions`: the journal restored all 30 recorded modes |
| 18:24:40 | `--resume`. Preflight is again clean (truth hashed again at 18:25:04) and the canary passes. The 5 rehearsal jobs and the 21 completed TEST jobs are skipped as complete. The two killed attempts are moved aside and rerun from the start (section 5.5). The driver names the moved directories `*.failed-attempt-1`, but the gate counts them as interrupted, not failed (failures = 0). |
| 20:22:36 | learned-disc wrong-group complete (7,050 s) |
| 20:22–20:52 | acoustic wrong-key chunks 1–4 complete |
| 21:00:25 | params wrong-group complete (9,318 s); permissions restored (30 modes) |
| 21:00:29 | 15 prediction files hashed; post-run input hash check clean; pre-truth gate pass; truth opened (SHA-256 matches `split.json`) |
| 21:01:08 | primary report written |
| 21:01:10 | audit complete; report rewritten with the audited row; private truth copy deleted |

- **Deviations.**
  - The container kill and the resume are the only events outside the plan.
  - Amendment section 6 says a job killed because the driver was interrupted is not a failed attempt. The
    pre-truth gate therefore saw no failure.
  - Truth was not parsed before scoring. Its bytes were only hashed, at preflight stage 2 (13:22:59) and again
    in the resume's preflight (18:25:04), as amendment section 5.3 allows. It was opened for scoring once, at
    21:00:29.
  - Every job's last attempt ended with rc 0 and a complete, validated output.
  - No job output left out any of its expected groups: `groups_missing` is 0 in every job-end record.
  - Acoustic's abstentions outside its subsample are by design.
- **Unrelated change.** `examples/nov28/release-sample-set/README.md` had an append-only results section committed
  in `be71c06`, before this run's plan was written. That file belongs to the s28-new set's own plan, not to this
  run.

## Hashes

| file | SHA-256 |
|---|---|
| run plan `plan.json` | `184229d39d4517bd37315ec2d4e2a2197cfce0f9bab9c385ef25e140dc8f5531` |
| truth `work/benchmark/tasks/test.T1.truth.npz` | `49de165cf6a90bf78505f7361569a1b23e753f1363b33ee8630877a35cc5f47e` |
| evaluator `scripts/eval_mask_predictions.py` | `f207ff0e3135e4a99d8cce3167d7356f00c74dc81a7b978b96879b04c77fd3c5` |
| driver `scripts/run_sealed_test.py` | `c8ecf3104c7bcc8f97b5d9daf864dea6b95856dedb7cb504a7493d3baab71172` |
| amendment `amendment-1.md` | `f9389780408139c125cc009e798b74f097076999b5a1f42a6b12d652421e6605` |
| all 15 prediction files (combined manifest) | `b453e9afcd4f8e21376a090a164a1ec23a3d792f2e484719ce96d0de0569f5f2` |
| `test-run/report.json` | `79e1eac0125dd09aac7b068567500c1f1210eb21c2b9b84b653745548f285c5b` |

Per-file prediction hashes are in [`test-run/tables.md`](test-run/tables.md) and `report.json`.

## What follows

Under amendment 1, no method file, model, weight or threshold may change, and a changed method is a new method
that may not use this TEST run. These numbers are the TEST result for the four frozen methods.
