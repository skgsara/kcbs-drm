# Stage 2, step 4a (taxonomy, word accounting, the three numbers, coverage rows, programme parity): verification record (2026-12-06)

Status: accepted by an independent re-verifier after one fix round. Workflow `wf_cb0ea6bc-6d4` (lane A, unit a4a: builder,
verifier, fixer, re-verifier). Files: `m1lib/taxonomy.py`, `m1lib/words.py`, `m1lib/coverage.py`, `tests/step4a_support.py`,
`tests/test_step4a_{taxonomy,words,coverage,devdata}.py`.

| item | value |
|---|---|
| re-verifier verdict | accept |
| tests | 198 passed (11 s with a warm cache; the 11 dev-data tests alone 75 s with a fresh cache) |
| first verifier | accept_with_changes, 9 findings, mutation 140 planted / 125 caught |
| re-verifier mutation sampling | 58 planted / 51 caught; survivors: 4 equivalent, 1 guarded in the step-1 merge tests, 2 minor test gaps (N07, N14) |

Independent re-derivation (no import of m1lib): window rows of table 4.8, totals S = 506/46/0/0/266/530/152, site-alone
249/341, mixed 1, word totals, label rows, 2,029 held units, 818 groups with data; programme parity over 120 random
blocks (263 programmes, 1,318 music windows) equals an independent loop.

## Residual minor findings

- (minor) `m1lib/taxonomy.py classify_group in_time_units; tests/test_step4a_coverage.py window row in_time.units`: The in-time unit count of a window row (in_time.units) is not pinned for a group with a conflict among the admitted copies. Change: Add one assertion to the GC or random-block tests: a conflict_in group counts its conflict-dropped unit in in_time.units but not in the admitted bits. Optional.
- (minor) `m1lib/coverage.py group_rows prev_used; tests`: A KeyFacts with prev_used None is written as an empty prev_used field, and no test pins that. Change: None needed. If wanted, add an assertion that facts built without prev_used write an empty field.
- (minor) `tests/test_step4a_coverage.py test_GC_a_tie_of_arrival_is_ordered_by_receiver_then_stem...`: The test name claims the stem tie-break is checked, but the GC sources are passed in stem order, so removing the stem key is invisible there. Change: Optionally pass the GC sources in a shuffled order, or rename the test. No code change.
- (minor) `tests/test_step4a_coverage.py GC fixture (edge_of)`: The edge column's expected value comes from clock.block_windows (accepted step-1 code) rather than from an independent loop. Change: None.

## Spec issues for the freeze commit (numbered text changes; none edited into the specs)

1. Section 4.7 toy, g5 (blocking: False).
   Issue: The text says g5 = S3 'complete but phase 2 later than cutoff'. By 3.3 t_ref is the earliest phase-2 copy and cutoff = t_ref + D, so a phase 2 that is held is always in time. Only phase 0 or phase 1 can be beyond the cutoff.
   Proposed text: g5 = S3 (all three phases held, phase 0 or phase 1 arrives later than the cutoff)

2. Section 6.2 window row (blocking: False).
   Issue: 'A window row additionally carries label, edge, start_utc and the in-time counts' does not say what the in-time counts are.
   Proposed text: in_time: {complete_in: S1 + S2 of the window, units: the units with a copy at or before their group's cutoff}

3. Section 6.2 row / 4.4 label_caveat (blocking: False).
   Issue: label_caveat is listed in every row, but 4.4 defines the caption only for music rows (the music row, the label rows of the three music classes, programme rows) and says music_qualified is 'music rows only'. Non-music rows (speech, too-few-words, total, windows) have no defined caption.
   Proposed text: label_caveat is the 4.4 caption with N and M on the music row, the three music label-class rows and every programme row, together with music_qualified {n, m}; on every other row it is the empty string and music_qualified is absent

4. Section 4.6 N1_hat flag rule (blocking: False).
   Issue: The rule does not say what to do when Wrx[k] >= 500 but the row has no held word in an S5 group, so b_k does not exist (the S5 class mix is undefined). A window with nothing delivered has no class mix and so no imputed airtime; the text does not say it contributes nothing.
   Proposed text: If Wrx[k] >= 500 and b_k cannot be computed (no held S5 word in the row) N1_hat_k is reliable = false with reason bias_untestable. A window with sum Wany = 0 adds nothing to the imputed airtime words.

5. Section 6.2 groups_<kHz>.csv columns (blocking: False).
   Issue: Three points are unspecified: the separator of tiers (the text allows A1/A2/A3 or '-' per phase); prev_used, prov, margins and choice for a group that is not complete_in; and late_accepted for a group that is not late.
   Proposed text: tiers = the three phase tiers written one after the other, 'A1A2A2' or '-' per absent phase (e.g. 'A2-A2'); prev_used, prov, margin5, margin8, choice, alt_choice and t_complete_ns are empty for a group that is not complete_in (accepted 0, rescue 0); late_accepted is 1 or 0 for S3/S4 and empty otherwise

6. Section 4.2 / 4.3 held and words of a complete_in group with a late conflict (blocking: False).
   Issue: 4.3 requires 60 words per S1/S2 group, but held in 4.2 is merged_any, from which a conflict-dropped unit is absent. A complete_in group with a later conflicting copy has only 2 held units yet 60 words, and 4.3 does not say which bytes the words come from.
   Proposed text: The 60 words of an S1/S2 group are read from the merged_in units (the bytes the key was solved from). The words of S3, S4 and S5 groups are read from the merged_any units. N1_unit counts merged_any units (held).

7. Section 4.4 N2 / S1_m8 over S1 (blocking: False).
   Issue: 'Beside N2 the output prints N2_m8 = S1_m8 / (S1 + S2) and S1_m8 / S1' leaves S1_m8 / S1 without a field in the 6.2 row.
   Proposed text: S1_m8 / S1 is the pair (S1_m8, S.S1) of the row; no separate field is written

8. Section 4.2 / 3.9 late layer (blocking: False).
   Issue: S3 and S4 need an offline acceptance of the late group, but 4.2 names no producer for it. The Dec-4 pair has no late group, so it cannot be tested on real data.
   Proposed text: The scorer takes the offline acceptance of each late group as an input mapping {counter: bool} from the late layer of 3.9 and refuses a flag for a group that is not late or a late group without a flag

9. Section 6.2 groups_<kHz>.csv columns (blocking: False).
   Issue: Unspecified: the separator of tiers (the text allows A1/A2/A3 or '-' per phase; the code writes the names one after the other, e.g. A3A1-); prev_used, prov, margins and choice for a group that is not complete_in; late_accepted for a group that is not late.
   Proposed text: tiers = the three phase tiers written one after the other, 'A1A2A2' or '-' per absent phase (e.g. 'A2-A2'); prev_used, prov, margin5, margin8, choice, alt_choice and t_complete_ns are empty for a group that is not complete_in (accepted 0, rescue 0); late_accepted is 1 or 0 for S3/S4 and empty otherwise

10. Section 6.2 groups_<kHz>.csv tiers (which copy, conflict-dropped phase) (blocking: False).
   Issue: A phase can have several copies (one per cell, with different arrival tiers) and can have copies that are all dropped by a conflict. The spec does not say which copy's tier is written nor whether a conflict-dropped phase is '-'. The accepted merge (step 1) writes the tier of the earliest copy by (t_a, receiver order, source) of 3.2, whether or not the unit survives the conflict rule, and '-' only for a phase with no copy at all. The new groups tests pin exactly that.
   Proposed text: tiers: the arrival tier (2.5) of the earliest copy of each phase in the order of 3.2 (t_a, receiver order, source), '-' for a phase with no copy; a phase whose copies are all dropped by a conflict is written with the tier of its earliest copy

11. Section 4.4 last paragraph / 6.2 row (blocking: False).
   Issue: 4.4 says the Clopper-Pearson intervals 'assume independent groups, which fades violate, and are labelled so', but the 6.2 row shape ({num, den, value, ci95}) and the top-level key list have no place for the label, so no output carries it (only the module docstring says it).
   Proposed text: coverage_<kHz>.json carries the string ci95_label = 'Clopper-Pearson 95 percent interval, informational; independent groups assumed, which fades violate' as a top-level key, and the status table caption prints the same sentence

## Conformance gaps listed by the re-verifier

- 4.4: the Clopper-Pearson intervals 'are labelled so' (independent groups assumed, fades violate), but 6.2 has no slot for the label, so no output carries it. The code docstring says it; the fixer reported this as a spec issue and did not add a key.
- 6.2 'in-time counts' of a window row are undefined; the code writes in_time {complete_in, units}. Reported by the fixer.
- 6.2 tiers: which copy's tier is written, and whether a conflict-dropped phase is '-', is unspecified. The code and tests pin the earliest copy by (t_a, receiver, source), with '-' only when a phase has no copy.
- 6.2 prev_used, prov, margins and choice for a group that is not complete_in, and late_accepted for a group that is not late, are written empty; the spec does not say.
- 4.6: no rule for Wrx >= 500 with no held S5 word. The code uses reason bias_untestable (tested), and a window with nothing delivered adds no imputed airtime.
- 4.7 toy g5: 'phase 2 later than cutoff' cannot happen, since t_ref is the earliest phase-2 copy; only phase 0 or 1 can be beyond the cutoff.
- 4.2 and 4.3: the words of a complete_in group with a late conflict are read from the merged_in bytes (60 words) while held is merged_any. The text is silent; the code and tests pin merged_in for S1 and S2.
- 3.9 / 4.2: no producer is named for the offline acceptance of late groups (S3, S4); it is an input mapping here. Late groups exist only in synthetic tests.
- None of these blocks acceptance.

## Deviations declared by the builder and fixer

- The spec's 6.1 names coverage.py in examples/dec05/m1-capture/. It is built as m1lib/coverage.py beside the other stage-2 library modules, with two supporting modules, m1lib/words.py and m1lib/taxonomy.py. The driver can import it as it is.
- N1_site entries and every other ratio carry a decimal 'value' next to num and den. 6.2 lists only {num, den} for N1_site, but 4.4 says every ratio is written as an integer pair and a decimal.
- music_qualified {n, m} and label_caveat are written on the music row, on the three music label-class rows and on every programme row. Every other row has label_caveat '' and no music_qualified key (see spec_issues).
- The offline acceptance of a late group (S3/S4, 3.9) is an input to classify_block. The layer never solves or audits anything, so the late layer itself is not part of this step.
- No accepted earlier file was edited: m1lib/*.py of steps 1 to 3, receiver_m8.py, tests/test_step1_* to test_step3_*, start_block.sh and the three specs are untouched, as git diff shows. One defect in my own new coverage.py was fixed during the step: clopper_pearson now range-checks x before returning None for n = 0. Test: test_clopper_pearson_none_without_trials_and_refuses_x_outside_0_n.
- No source change in this pass: m1lib/words.py, taxonomy.py, coverage.py and tests/step4a_support.py are byte-identical to what the verifier saw (checked by diff after every mutation run). The fixes are tests only.
- All new tests were appended to the existing test_step4a_coverage.py, test_step4a_taxonomy.py and test_step4a_devdata.py, so the unit's test command is unchanged except for the cache directory (M1_STEP1_CACHE=.../step4a/cache2).
- The earlier strace cache (step4a/cache) was invalid for these paths (logs embed the builder1 cache path, so E parsed empty and every unit was tier A3 with no own Kd). Replaced by a freshly generated cache2; the earlier report's dev-data numbers were produced on the invalid cache and are re-established on the valid one in this pass (all fixture tests still green, tiers A2).
- The Dec-4 groups-row test asserts the tier of every held unit is A2, which is only true with a valid strace cache; with a broken cache it fails by design (the step-1 tier test fails in the same way).
- test_GC_* use a seeded random block (random.Random(20261206)); everything is deterministic, no wall clock, nothing written outside tmp dirs.
- R08 to R10 (called equivalent by the verifier) are tested by calling the private cv._check_identities on a tampered WindowAccount. They stay unreachable through account_classes, so this is a direct test of a defensive check, not a behaviour change.
- G06 (t_complete written from t_ref) survives the Dec-4 groups test because every Dec-4 group completes at t_ref (completion lag 0 in the fixture); it is killed by the synthetic GC tests.
