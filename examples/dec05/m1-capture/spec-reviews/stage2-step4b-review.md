# Stage 2, step 4b (gate drift log, checks C1 to C13): verification record (2026-12-06)

Status: accepted by an independent re-verifier after one fix round. Workflow `wf_cb0ea6bc-6d4` (lane A, unit a4b: builder, verifier, fixer, re-verifier).
Files: `m1lib/drift.py`, `m1lib/checks.py`, `tests/step4b_support.py`, `tests/test_step4b_drift.py`, `tests/test_step4b_checks.py`, `tests/test_step4b_devdata.py`.

| item | value |
|---|---|
| re-verifier verdict | accept |
| tests after the fix round | 173 passed, 0 failed, 0 skipped |
| first verifier | accept_with_changes, 9 findings, mutation 165 planted / 145 caught |
| re-verifier mutation sampling | 40 planted / 35 caught; 5 survivors listed below |

Re-verifier summary: Both earlier major findings are closed and the unit is accepted. I found no code defect; only small test-strength gaps remain. I did not edit the code under review.

**Tests.** The 173 tests pass (drift 54, checks 94, devdata 25) in the real tree (54.3 s) and in my copy of the tree (53.2 s). The T10/T14/T22 gate subset gives 106 passed. The module imports are silent (0 bytes output). The six unit files have no non-ASCII, no tabs and no TODO. I re-ran tests/test_step1_cells.py (1 failed, 34 passed) but not test_step1_devdata, which was not re-run. Its failure is unrelated to this unit: the step-1 test pins 9 scout cells and work/m1-scout/raw now holds more.

**Independent fixture re-derivation** (my own code, which does not import m1lib.drift, m1lib.checks or tests/step4b_support):
- **Drift:** the dry-run block row, six windows, F1/F2 exact-rational p values, F3 chi-square/df/p and the F1 power points all match. This is the re-run of the earlier verifier's script indep_drift.py.
- **C1, C3, C13:**
  - All five C1 cells match.
  - All 240 step and 30 ramp injections match with 0 mismatches.
  - C3 gives -0.02754549 s.
  - C13 shifts are 27.143463 ms (own Kd) and 56.20472 ms (prior Kd), with 0 flips.
- **C2, new this round:** the nine D x LAMBDA rows (279 / 279 / 0) reproduce on the 623-counter overlap, counters 44406436 to 44407058.
- **F3 pooling:** an exact-rational oracle agrees with pool_hist for every n from 1 to 12000 (0 divergences). e_i is exactly 5 only at n = 86 (bin 10, below N_MIN, never evaluated) and n = 1118 (bins 3 and 13). eval_f3 matches the oracle on 100 histograms at n = 1117, 1118, 1119, 2236, 3354.

**Earlier findings closed.**
- **Major 1, hour wholeness:** D26 and D27 are now caught by test_T10_an_hour_is_whole_only_with_all_12_windows.
- **Major 2, F3 boundary:** D11 is now caught by the n = 1118 boundary test.
- **Other previously missed mutants, all now caught:** D41, K48, K83, L08, L17, L29, L30, L33.

**Mutation run.** I planted 40 mutants: 11 previously missed, the fixer's 3, and 26 new ones. 35 were caught. The 5 misses are listed in mutation_sampling.
- The new C2 denominator and flag-line frequency code is covered: both fixer mutants, the 3 with the C2 denominator and the 5 with the frequency (hour lines, block lines, text type) were all caught.
- R05 is an ineffective mutant, practically equivalent (it compares float(Fraction) with float 0.05). The real float variant S01 was caught.
- K74 is non-equivalent, contrary to the earlier label. A previous group that is complete_in but not complete_any, followed by a normal group 1.2 s later, gives a hint in the code and none in the mutant. The code is right.

**Remaining open items**, all minor test gaps listed in the findings.
- K74: no test for a previous group that is complete_in but not complete_any.
- R04: covered_groups over edge windows is not pinned.
- R07: the n/accepted cross-check in row_from_window is not pinned.
- R09: the zero-pair prefix boundary, unreachable in practice.

**Hand-off:** the driver must pass frequency_khz to drift_report, because the default writes no frequency into the flag lines.

Scratch files are in /tmp/claude-0/s/620788846405/scratchpad/stage2/reverify-a4b/:
- Mutation results: mut_run.log, mut_run2.log.
- Mutant tables: mutants3.py, mutants4.py.
- Harness: run_mut.py.
- Re-derivation and scenario scripts: pool_oracle.py, indep_c2.py, indep_checks.log, k74_scenario.py.

## Independent runs of the re-verifier

- pytest tests/test_step4b_drift.py tests/test_step4b_checks.py tests/test_step4b_devdata.py in the real tree: 173 passed in 54.29 s (nice/ionice, M1_STEP1_CACHE=.../step4b/cache2); same 173 passed in 53.24 s in the mutation copy; gate subset -k 'T10 or T14 or T22': 106 passed
- indep_drift.py (own exact rationals, no m1lib.drift/checks): dryrun block row, six windows, F1/F2 p, F3 chi2/df/p, F1 power points all OK
- indep_checks.py: C1 five cells, 240 step + 30 ramp injections 0 mismatches, C3 lower median -0.02754549 s, C13 shifts 27.143463 ms / 56.20472 ms with 0 flips
- indep_c2.py: the nine D x LAMBDA rows of sensitivity_D_lambda.csv (279/279/0) reproduced with own code on the 623-counter overlap
- pool_oracle.py: exact-rational F3 pooling vs drift.pool_hist for n = 1..12000, 0 divergences; e_i exactly 5 only at n = 86 and 1118; eval_f3 vs oracle on 100 histograms at the boundary sizes
- run_mut.py: 34 mutants (11 previously missed, 3 fixer, 20 new R01-R20) then 6 more (K74, S01-S05): 35 caught, 5 survived (R04, R05, R07, R09, K74); logs mut_run.log and mut_run2.log
- k74_scenario.py: shows K74 is not equivalent (c-1 complete_in and not complete_any gives hint True in the module, False in the K74 variant)
- tests/test_step1_cells.py re-run: 1 failed (T15 scout cell count, unrelated), 34 passed

## Mutants that survived the re-verifier's sampling

- K74_prev_ctx_no_complete_in (non-equivalent, earlier label 'equivalent' was wrong; corner c-1 complete_in and not complete_any; minor)
- R04_c12_covered_includes_edge (covered_groups over edge windows not pinned; minor)
- R07_cross_check_dropped (row_from_window n/accepted cross-check unpinned; minor)
- R09_c5_short_lt0 (short == 0 boundary, unreachable; nit)
- R05_c11_float_compare (INEFFECTIVE mutant, practically equivalent: float(Fraction) compared with float(0.05) cannot differ for realistic word counts; the real float variant S01, b_k computed in floats, was CAUGHT)

## Residual findings of the re-verifier (all minor unless marked)

- (minor) `m1lib/checks.py prev_context_used() (tests: tests/test_step4b_checks.py, C13/T14 prev-context tests)`: Mutant K74 (prev context taken from complete_any and t_complete not None instead of complete_in) survives, and the earlier verifier's label 'equivalent' for it was wrong. It differs in one corner: group c-1 is complete_in but not complete_any (a late conflict dropped one of its in-time units) and group c completes 1.2 s later. The code is right (rule R_complete, 3.5 and m1lib/context.py: c-1 complete_in); only the test is missing. The opposite corner (c-1 complete_any but not complete_in, no hint) is tested. Change: Add a test to test_step4b_checks.py: build the late-conflict group of test_C2_the_late_share_denominator (c-1 complete_in, not complete_any, (c-1,1) in late_conflicts) followed by an ordinary complete_in group c, and assert prev_context_used(res)[c] is True. A C13 variant would also show solver_input_differences context [] there.
- (minor) `m1lib/checks.py c12() 'covered' line (tests: tests/test_step4b_checks.py::test_C12_fewer_than_three_programmes_or_a_missing_family_is_reported_not_failed_and_edge_windows_are_not_counted)`: The recorded minutes are built from the covered counters of the non-edge windows only (the fixer's reading, a spec_issue). The edge-window test pins airtime_groups (4 x 250) but not covered_groups or minutes, so counting edge windows' covered groups goes unnoticed. Change: In the edge-window test also assert out['recorded']['covered_groups'] == the number of covered groups of the 4 non-edge windows (from d['truth'] with window edge false) and minutes == covered * 1.2 / 60.
- (minor) `m1lib/drift.py row_from_window(), first cross-check (n, accepted vs account.S)`: The defensive cross-check between the window's classified groups and the window account (n = S1 + S2, accepted = S1) has no test that makes it fire. Same kind as D41, which this round pinned. The second cross-check (sub-counts) is covered. Change: Add a row_from_window test with an account whose S dict differs from the classes (for example S1 + 1) and assert DriftError.
- (minor) `m1lib/checks.py c5_spot_check(), 'if short <= 0'`: The boundary short == 0 (E[r] exactly 640 pairs) is not pinned; code is right (a zero-pair prefix is no prefix). Practically unreachable (E[0] is about 119040, steps about 19200 pairs), so this is a nit. Change: One test with E[r] = READ_QUANTUM_PAIRS asserting reason prefix_not_positive and ok False.
- (minor) `tests/test_step1_cells.py::test_T15_real_scout_cells_that_did_not_lock_are_no_lock_and_the_others_ok (outside this unit)`: Not a defect of step 4b, hand-off only: the step-1 test pins 9 scout cells, but work/m1-scout/raw now holds more (Dec-6 scout csvs). The fixer's reported 2 failures (test_step1_cells, test_step1_devdata) are therefore unrelated to drift.py and checks.py. Change: The owner of step 1 re-pins the expected scout counts; nothing to do in 4b.

## Specification gaps reported by the re-verifier

- Closed this round: 5.4 'a flag is a line with window, frequency, statistic, p, direction' (flag_lines and drift_report take frequency_khz; each line then carries the integer kHz; with it left out the lines have no frequency and the top-level keys do not change). Mutants F2, F3, R02, R17, R19 are caught. Hand-off: the driver (step 5) must pass frequency_khz, because the default None writes no frequency into report.json flag lines.
- Closed this round: 7 C2 late share = (S3 + S4) / (S1 + S2 + S3 + S4) = late / (complete_in + late). The status table of 4.2 and mg.summarize agree with that reading. Mutants F1, R01, R16 are caught.
- Still open, documented by the builder, none blocking: a fourth status NOT_APPLICABLE (7 says 'PASS, FAIL or INFO'); the C1 text on sigma 0.10 s and 0.085 s does not match fixture c1_spread.json (jitter seed not recorded, those rows are not reproducible); 5.4 'binomtest method exact' (the function has no such argument); C3 median for an even count, C4 denominator, C12 recorded minutes, C7 interval sidedness, strictness of the 'within LAMBDA' and 0.5 s/1.0 s counts (all fixed by the builder with a proposed spec text); C9 batch solver stubbed (the real frozen solver is not run); C10 wall parts in runtime.json only; 7 C5 spot check has a 640-pair read-quantum resolution.
- Rule 5.1 'wholly inside the block span' is now pinned in code and tests: a whole hour has 12 windows and none an edge window; an edge row sums every window of the hour, is shown, never evaluated and carries no flag line. D26, D27, R10, R11, R12, R18, S03, S05 are caught.

## Deviations reported by the fixer

- This round only m1lib/drift.py, m1lib/checks.py, tests/test_step4b_drift.py and tests/test_step4b_checks.py changed. No earlier accepted file was edited. The unrelated working-tree modifications of m1lib/three_point_clause.py and tests/test_step7_x1*.py are not mine and were left alone. Nothing is committed; the four files above need an explicit-path commit together with the earlier step-4b files.
- Additive API change in drift.py: flag_lines(window, evaluation, frequency_khz=None) and drift_report(wdrifts, *, valid, reasons, frequency_khz=None). Without the argument the output is byte-identical to before.
- Behaviour change in checks.py c2_table: the late-share denominator is complete_in + late (S1 + S2 + S3 + S4 as written in section 7) instead of complete_any. All values on the existing tests and fixtures are unchanged.
- Carried forward from the first report: fourth status NOT_APPLICABLE (statuses enforced per check by assemble() against SCOPE); CheckScopeError when any check other than C1 carries valid or void; C11 FAIL only on bias, few_words is a flag; C10 wall-clock parts live in c10_wall() for runtime.json only; additive JSON keys in the drift rows and the C13 report; the real Dream prefix runner lives in tests/step4b_support.py; eval helpers named eval_f1/eval_f2/eval_f3; definitions fixed where the spec is silent (lower median, nearest-rank percentile, C4 denominator = E-based units, recorded minutes, strict LAMBDA counts, two-sided C7 interval, flag statistic x/n or chi-square, block row = non-edge windows).
- Tests that need real inputs use the cache M1_STEP1_CACHE=/tmp/claude-0/s/620788846405/scratchpad/stage2/step4b/cache2; the devdata file takes about 45 s.
- The full tests/ run from the first report (916 passed, 2 skipped, 2 failed in test_step1_cells and test_step1_devdata because work/m1-scout/raw now also holds Dec-6 scout csvs) was not repeated: only the step-4b tests import drift or checks. The 2 failures are unrelated to this unit and need those step-1 expected counts re-pinned by their owner.

## Spec issues for the freeze commit (numbered text changes; none edited into the specs)

1. 5.4 (F1, F2) (blocking: False).
   Issue: 'scipy.stats.binomtest, method exact': binomtest has no method argument (method belongs to proportion_ci). Its only p value is the exact two-sided one ('minlike').
   Proposed text: Two-sided exact binomial test of x ~ Bin(n, P_REF_ACCEPT): scipy.stats.binomtest(x, n, p, alternative='two-sided').pvalue (the exact minimum-likelihood p value).

2. 5.4, 6.2 (flag lines) (blocking: False).
   Issue: The spec says a flag line holds (window, frequency, statistic, p, direction) but not what statistic is for each rule.
   Proposed text: statistic = x / n for F1 and F2 (x = accepted, x = #(margin_all8 >= 20)) and the Pearson chi-square for F3; direction is low/high for F1 and F2 and null for F3.

3. 5.1, 6.2 (drift windows and block row) (blocking: False).
   Issue: Not stated what the block row sums and how an edge hour is shown. Built: the block row is the sum of the NON-EDGE 5-minute windows; a UTC hour that is not wholly inside the block (fewer than 12 windows, or any of its 12 windows an edge window) is an edge row whose sum includes its edge windows, shown and never evaluated.
   Proposed text: The block row of drift_<kHz>.json is the sum of the non-edge windows of the block. A drift window (UTC hour) is whole iff all 12 of its 5-minute windows belong to the block and none is an edge window; every other hour that holds a window is an edge row: it sums every window of the block in that hour, edge windows included, is printed, and is never evaluated or flagged.

4. 6.2 (drift label_classes row) (blocking: False).
   Issue: The row shape has no 'insufficient' marker and no word-class rates, although 5.3 asks for both. Added additively: insufficient, word_classes, tests, flags (and windows, prev_rate, Wrx, Wkeyed, Waf, Wmf on every row).
   Proposed text: Each label_classes row of drift_<kHz>.json repeats the row fields of 6.2 and adds insufficient (n < N_MIN), word_classes (the four-class table of 5.3) and, when evaluated, tests and flags.

5. 7 C1 (and fixture c1_spread.json) (blocking: False).
   Issue: The text says random scatter with sigma 0.10 s fails and 0.08 s gives 0.085 s. Sigma 0.10 s is the limit itself, so the verdict depends on the sample; the fixture has the jl1edu 22:21:05 case at sigma 0.10 with spread 0.094 and fails=true although 0.094 <= 0.10, and 0.08 s gives 0.0771 to 0.0779 there, not 0.085. The jitter seed is not recorded, so the numbers cannot be reproduced.
   Proposed text: Random scatter with sigma 0.12 s or more fails the spread test and sigma 0.08 s or less passes; sigma 0.10 s is the limit itself and no verdict is claimed for it. Record the seed of the jitter injection in c1_spread.json.

6. 7 C3 (blocking: False).
   Issue: 'median over the shared units' is not defined for an even count.
   Proposed text: the lower median (index (n - 1) // 2 of the sorted values) of t_a(jl1edu) - t_a(edo) over the shared units, taking the first copy of each key in each cell.

7. 7 C4 (blocking: False).
   Issue: 'outliers <= 0.5 percent of units': the denominator is not named.
   Proposed text: outliers (n_outlier) <= 0.5 percent of the E-based units of the cell (the unit set of the Kd of 2.4), decided as 1000 * n_outlier <= 5 * n_units.

8. 7 C12 (blocking: False).
   Issue: 'recorded minutes' is not defined.
   Proposed text: recorded minutes = (covered counters of the non-edge windows) x 1.2 s / 60, i.e. airtime counters minus S7.

9. 7 C2, C10 (blocking: False).
   Issue: 'within LAMBDA of their cutoff' and 'inside the last 0.5 s and 1.0 s': strictness not stated. Built strict: cutoff - t_complete < LAMBDA (a group at exactly cutoff - LAMBDA is still admitted when the budget is taken from the cutoff); the same for the 0.5 s and 1.0 s counts.
   Proposed text: S1 groups with cutoff - t_complete < LAMBDA (strictly), and for C10 cutoff - t_complete < 0.5 s and < 1.0 s.

10. 7 C10, 6.3 (blocking: False).
   Issue: C10 asks for measured wall seconds (solver p50/p99, total wall) but report.json is deterministic (6.3).
   Proposed text: report.json holds only the deterministic part of C10 (completion-lag p50/p99/max over complete_in groups, S1 counts in the last 0.5 s and 1.0 s); the solver latency distribution and the total wall are written to runtime.json (nearest-rank percentiles, sorted[ceil(p/100 n) - 1]).

11. 7 (status column), 7.1 (blocking: False).
   Issue: Statuses are PASS/FAIL/INFO but several checks are 'not applicable' by the spec's own words (C1 cell below 20 units or a frequency with none, C5 without a timing pass or dump, C9 outside the first block, C11 with no class of 500 words). Built: a fourth status NOT_APPLICABLE. C1 reports FAIL for a spread failure whether the frequency is void or only the cell is flagged (the offset band is INFO).
   Proposed text: Allowed statuses: PASS, FAIL (only C1, C5, C11), INFO (C2-C4, C6-C8, C10, C12, C13, and C9 when it applies) and NOT_APPLICABLE. C9 is NOT_APPLICABLE outside the first block of a frequency.

12. 7 C9 (blocking: False).
   Issue: The accept-set difference compares the batch (no cutoff) with the replay (complete_in only), so a group complete_any but not complete_in (late) counts as an accept-set difference; the text does not say so. Also the batch accepts are taken over the complete rows only, so an 'accept' of an incomplete row never counts.
   Proposed text: Accept-set differences include groups the batch accepts that were late or never complete_in in the replay (time admission); the lists only_batch and only_replay are reported side by side; only batch rows with all three phases are compared.

13. 7 C11 (blocking: False).
   Issue: 'a class below it is flagged few_words' vs the column header: it is unclear whether few_words fails the check. Built: few_words is a flag (not a failure); C11 is FAIL only when a tested class has abs(b_k) > 0.05, NOT_APPLICABLE when no class has 500 words; the comparison is exact (Fractions), so 0.05 exactly passes (0.55 - 0.5 is 0.05000000000000004 as floats).
   Proposed text: C11 fails only when a class with Wrx >= 500 has abs(b_k) > 0.05 (exact rational comparison); a class below 500 words is flagged few_words and does not fail the check.

14. 7 C7 (blocking: False).
   Issue: '99.9 percent Clopper-Pearson interval': one- or two-sided is not stated. Built: two-sided, 0.0005 in each tail (cv.clopper_pearson(x, n, 0.999)).
   Proposed text: a two-sided 99.9 percent Clopper-Pearson interval (0.0005 in each tail) of the pooled accept rate, with ref_inside = (lower <= 0.90 <= upper).

15. 7 C13 (blocking: False).
   Issue: 'number of groups whose complete_in or complete_any membership differs': in this what-if complete_any can never differ (the held units, conflict-dropped ones included, do not depend on arrival times), so only complete_in flips are possible. 'The cell's own Kd' is also undefined for a cell with fewer than 20 units. The 'identical solver input' claim of T14 needs the R_complete context flag as well as the merged bytes; built so (solver_inputs_identical is false when the context flag of any common group differs).
   Proposed text: a3_flips = the number of groups whose complete_in or complete_any membership differs (complete_any cannot, so in practice complete_in); the cell's own Kd is the Kd resolved by 2.4 (own, sibling, block or 3.72 s); the solver input of a group is its merged_in bytes and its R_complete context flag.

16. 7 C5 (spot check) (blocking: False).
   Issue: Observation: 'E[r] - 640 pairs gives r records, E[r] gives r + 1' has the resolution of the 640-pair read quantum; an E that is 0 to 639 pairs too late passes, one pair too early or 640 too late fails (tested). The two checked records are r = min(100, n - 1) and n // 2.
   Proposed text: Add: 'the check detects an E that is early by one pair or more or late by 640 pairs or more (the read quantum); a smaller lateness is not detected and has no effect on the 0.25 s outlier rule.'

17. 5.4 vs 6.2 (flag lines) (blocking: False).
   Issue: 5.4 says a flag is a line in report.json (window, frequency, statistic, p, direction); the 6.2 shape of drift_<kHz>.json lists flags: [{window, rule, statistic, p, direction}] with no frequency, and the file is already per frequency. Built: the frequency is written into each line only when the driver hands it in (frequency_khz); the key is 'frequency' and the value the kHz as an integer.
   Proposed text: flags: [{window, rule, frequency, statistic, p, direction}] where frequency is the kHz of the file (integer) and statistic = x / n for F1 and F2 (x = accepted, x = #(margin_all8 >= 20)) and the Pearson chi-square for F3; direction low/high for F1 and F2, null for F3.

18. 7 C2 (late share) (blocking: False).
   Issue: The text (S3 + S4) / (S1 + S2 + S3 + S4) equals late / (complete_in + late) by the status table of 4.2, not late / complete_any: they differ when a late conflict drops a unit of an in-time group (complete_in, not complete_any). Built literally as written, so the column header 'complete_any' of the D x LAMBDA table and the denominator of the late share are different numbers in that case.
   Proposed text: late share = late / (complete_in + late), with late = complete_any and not complete_in; the table columns complete_in, complete_any and late are printed beside it.

The builder's and fixer's own reports are the source of the spec issues above; the review verdicts are those of the independent verifier and re-verifier agents.
