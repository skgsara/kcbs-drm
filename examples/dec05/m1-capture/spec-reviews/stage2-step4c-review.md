# Stage 2, step 4c (replay glue and the Dec-4 dry run T12): verification record (2026-12-06)

Status: accepted by an independent re-verifier after one fix round. Workflow `wf_cb0ea6bc-6d4` (lane A, unit a4c: builder, verifier, fixer, re-verifier).
Files: `m1lib/replay.py`, `m1lib/dryrun.py`, `tests/step4c_support.py`, `tests/test_step4c_replay.py`, `tests/test_step4c_files.py`, `tests/test_step4c_inputs.py`, `tests/test_step4c_dryrun.py`.

| item | value |
|---|---|
| re-verifier verdict | accept |
| tests after the fix round | 273 passed, 0 failed, 1 skipped |
| first verifier | accept_with_changes, 12 findings, mutation 76 planted / 58 caught |
| re-verifier mutation sampling | 38 planted / 29 caught; 9 survivors listed below |

Re-verifier summary: Both earlier major findings are closed and no production file changed (replay.py, dryrun.py, step4c_support.py, test_step4c_dryrun.py are as committed in c13e75ae; only the three test modules are modified, ASCII, no tabs, no TODO).

TESTS. I ran tests/test_step4c_replay.py, _files.py, _inputs.py and _dryrun.py in a scratch tree with FRESH caches (own strace timing pass of the five Dec-4 cells, own solver and audit memo, own fresh batch run): 273 passed, 1 skipped in 313 s, identical to the fixer's report. The one skip is the bit-for-bit fresh batch test under numpy 2.5.3 / scipy 1.18.1. I re-ran the frozen solve_and_audit under work/venv311 (numpy 1.26.4, scipy 1.13.1) on work/store-wiring/pair-offline-merge: 818 groups, 552 complete, 506 accepted, output sha256 0485c427...3db56, array-equal and sha-equal to work/store-wiring/pair-offline-keyed/keys.npz. That corroborates the skip reason: the stored run is reproducible under the pinned versions only.

INDEPENDENT FIXTURE RE-DERIVATION (script that imports nothing from m1lib; only the frozen solver and audit as black boxes): pair, five cells and what-if all reproduce the previous round exactly. Pair: E sha256 equal to timing_E.csv, Kd 3690938743 / 3718185576 ns, 506 of 552 accepted, 136 without prev context, S1 506, S2 46, S5 266, S6 530, S7 152, drift histograms equal, worked examples 2.9 and 3.5 equal. Five cells: 757 complete, 693 = 693 accepted, 2 flips (44406761 replay only, 44407214 batch only), 691 of 692 identical in ks[0..10], 689 in 16 bytes, 252 without prev context. What-if: 0 status flips, worst arrival shift 56.2 ms.

FINDING 1 (C10 latency, was major): closed. New test test_C10_the_latency_of_a_group_... uses a sleeping solver (10 ms pass-2, 400 ms pass-1) and a sleeping audit (20 ms plus 30 ms per group on the top candidate, 400 ms on an alternative), with the oracle confirming exactly one alternative audit. Mutants R08 (solve only), R08b (all audits summed), R08c (audit only), N1 (last audit instead of first) and N2 (audit.calls not reset) are all caught. The bounds are floor <= latency < floor + 0.2 s. Measured excess over the floor is 0.4 to 1.3 ms, and 12 repeated runs under a loaded host all passed, so it will not flake without a 200 ms scheduler stall.

FINDING 2 (programmes, was major): closed. Three synthetic layouts (edge-N-N-edge gives one programme of two windows, edge-music then one music window gives none, one music window then edge-music gives none) compare labels.json programmes and coverage programme rows with an independent mode_mix.programmes() on the non-edge rows, plus S counts taken from raw events through the oracle. R22, R25, R28, N8 (edge rows fed to programmes), N9 (only the leading edge removed) and N10 (only the trailing edge removed) are all caught. Note that N8 to N10 are also stopped by the coverage layer's own guard (coverage.py:316), so the glue-level assertions are not the only line of defence.

MISSED MUTANTS FROM THE PREVIOUS ROUND: all non-equivalent ones are now caught (R10, R20, R21, R44, D01, D02, D17, D20, D21, D22, D25 in addition to the above). R33, R43 and R45 survive and I confirmed each is equivalent by reading the code. Control C00 (no-op) survives as it must.

REGRESSION: the full earlier lists were re-planted. R01 to R50, X01 to X03 and D03 to D25 are all caught except the three equivalents; D16, D19 and D23 are caught only by the real-data dry-run file, as before. R36 and R37 (D = 3500, LAMBDA = 500) and X01 (D_MS 3999) are now caught on synthetic data by the literal-D equality test.

NEW MUTANTS (18 of mine, more than the 6 asked): 12 caught, 6 missed, all minor and listed in the findings (labels units_outside_block, only frequency 6140 exercised, one programme per block, late memo key and late reason).

SPEC CONFORMANCE: the fixer's seven spec_issues are plausible, non-blocking and consistent with the spec text I read (6.2 keys rows and groups rows, 0.5 step 3, 4.5, 6.9). The one open conformance duty is the labels-before-replay ordering (0.5 step 3, 4.5), which needs a labels-only entry point or an equivalent driver sequence in Step 5; it is not a defect of this unit.

## Independent runs of the re-verifier

- Full run of tests/test_step4c_replay.py, _files.py, _inputs.py, _dryrun.py in a scratch tree with fresh strace and memo caches: 273 passed, 1 skipped (313 s)
- Independent re-derivation script (no m1lib imports) for pair, five cells and C13 what-if: identical to the previous round and to spec 3.10 / 4.8 / 6.9 figures (506/552, 693/693 with 2 flips, 136 without prev context)
- Frozen solve_and_audit re-run under work/venv311 (numpy 1.26.4, scipy 1.13.1): output sha256 0485c427eea39097b07049f13130683748262c0481c51e1574654da43af3db56, equal to work/store-wiring/pair-offline-keyed/keys.npz
- Mutation runs one at a time in a scratch copy (R01-R50, D03-D25, X01-X03 regression, the 18 previously missed, 2 latency variants and 18 new mutants plus control C00), D16/D19/D23 against the dry-run file
- Latency test repeated 12 times under background load and its excess over the floor measured (0.4 to 1.3 ms against a 200 ms margin)
- Reading of coverage.group_rows, units.py and taxonomy.facts_from_group_keys to confirm R33, R43 and R45 are equivalent

## Mutants that survived the re-verifier's sampling

- R33_complete_in_group_table_late_accepted_empty (EQUIVALENT: group_rows takes late_accepted from g.late_accepted of the classified block, the argument is unused; confirmed by reading coverage.py:397-429)
- R43_unit_rows_unsorted (EQUIVALENT: units.py:42 sorts rows by (counter, phase))
- R45_facts_unsorted (EQUIVALENT: facts_from_group_keys returns a dict keyed by counter)
- N3_labels_units_outside_is_label_outside (minor)
- N6_late_hint_memo_key_truncated (minor, practically equivalent on real data)
- N7_labels_programmes_first_only (minor)
- N7b_coverage_programmes_first_only (minor)
- N14_late_context_reason_swapped (minor, in-memory field only)
- N19_labels_frequency_khz_const_6140 (minor)

## Residual findings of the re-verifier (all minor unless marked)

- (minor) `m1lib/replay.py labels_document (units_outside_block); tests/test_step4c_files.py:test_labels_json_lists_every_window_with_the_edge_flag_programmes_and_thresholds`: The units_outside_block member of labels_<kHz>.json is only ever asserted to be 0, so a value taken from the wrong quantity is not seen. Change: In the outside-window test (or a copy that calls write_outputs), assert labels_6140.json['units_outside_block'] == 3 (the raw-event count) and not 1.
- (minor) `tests/test_step4c_replay.py, tests/test_step4c_files.py (every replay_frequency call uses frequency_khz=6140)`: No test replays or writes a frequency other than 6140, so a hard-coded 6140 anywhere in the glue's labels or file naming survives. Change: Parametrise one built block (for example the 'built' fixture or the programmes case) over a second frequency value and assert the file names labels_/coverage_/drift_/keys_/units_/groups_<khz>, the frequency_khz member of the three json files and the sidecar.
- (minor) `tests/test_step4c_files.py programmes_case layouts (at most one programme per block)`: The glue tests never produce two programmes in one block, so truncation or reordering of the programmes list on its way into labels_<kHz>.json or coverage_<kHz>.json is unasserted. Change: Add a 6-window layout with two programmes separated by a speech or edge window and assert both files list them in start order, equal to the independent mode_mix.programmes() call.
- (minor) `m1lib/replay.py late_layer (hint_from memo, late_contexts reason); tests/test_step4c_replay.py late-layer tests`: The late-layer memo key and the 'absent' versus 'partial' reason of a late context are only weakly asserted. Change: Optional: a late group whose predecessor is absent and one whose predecessor is partial, asserting late_contexts[c].reason; optional memo test with two predecessors that differ only in the phase-1 and phase-2 tails.
- (minor) `m1lib/replay.py replay_frequency / labels_document (spec 0.5 step 3 and 4.5: labels.json written and hashed before the replay runs)`: There is no labels-only entry point: labels_document needs a ReplayResult, so the Step 5 driver cannot write and hash labels before the forward pass without recomputing them itself. Change: Carry it into the Step 5 checklist: either call merge, clock.label_rows and clock.programmes_non_edge before the forward pass and write and hash labels there, or add a labels-only function that labels_document and replay_frequency both use, with a test that the two give the same file.

## Specification gaps reported by the re-verifier

- 0.5 step 3 and 4.5: labels.json 'written and hashed BEFORE step 4 runs'. replay.replay_frequency computes label rows and programmes after the forward pass and labels_document needs a ReplayResult, so the Step 5 driver has no labels-only entry point (open duty for Step 5, content is keying-independent so no number is wrong).
- 6.2: content of labels_<kHz>.json and of the coverage 'span' member is not given by the spec; the glue's choice ({frequency_khz, windows, programmes, thresholds, units_outside_block} and {start_utc, end_utc, b0_ms, b1_ms}) is now asserted by tests but needs the proposed spec text from the fixer's spec_issues.
- 6.2 keys rows versus groups rows: a complete_in or late group outside every window is neither keyed nor given a groups row; this is the glue's reading and is now asserted for both layers, but the spec text should say it (fixer's proposed wording is adequate).
- 6.9 and 6.10: no reason ids for a missing or differing development input (dev_input_missing, dev_input_mismatch chosen by the unit) and no span given for the five-cell comparison; both are spec gaps reported by the fixer, not defects.
- 6.9 (C9 numbers): the stored merged batch run is bit-reproducible only under numpy 1.26.4 / scipy 1.13.1 (confirmed by my pinned re-run); the spec should say the C9 numbers and the bit-for-bit comparison are for the pinned versions.

## Deviations reported by the fixer

- No production code changed in this round; only three test modules were extended (test_step4c_replay.py, test_step4c_files.py, test_step4c_inputs.py). replay.py, dryrun.py, step4c_support.py and test_step4c_dryrun.py are unchanged and committed.
- The new synthetic dry-run glue tests live in test_step4c_inputs.py (a MiniCell builder under tmp_path); they need no development data, no Dream and no network, so they run everywhere and are not marked devdata.
- test_step4c_files.py now imports mode_mix (the frozen file of this directory) directly, as the independent reference for programmes; the glue itself still uses clock._mode_mix().
- The latency test is wall-clock based by design (sleeping stubs); its bounds are one-sided at the bottom (cannot flake) and 0.2 s above the floor at the top, against 0.4 s extra costs, so a 0.2 s scheduler stall inside a measured stub call is needed to flake it.
- R33, R43 and R45 are reported as equivalent mutants as stated by the verifier and are not given tests; the dead late_accepted parameter of coverage.group_rows is in an earlier accepted file and was not touched.
- Mutation checks ran in a scratch copy of the tree under /tmp/claude-0/s/620788846405/scratchpad/stage2/4c-fix/mut (symlinks to scripts, models, work); nothing in the repository was mutated.
- The two earlier-step failures of the whole tests/ directory (test_step1_cells T15 and test_step1_devdata T1, caused by Dec-6 scout cells now in work/m1-scout/raw) were not touched and not re-run this round.

## Spec issues for the freeze commit (numbered text changes; none edited into the specs)

1. 6.2 / 3.4 (keys and units rows for groups outside every window) (blocking: False).
   Issue: A complete_in group whose counter lies in no window of the block (for example a unit that arrives in the block but whose counter belongs to the neighbouring half hour) is not covered: 6.2 gives units rows for every (counter, phase) with a copy, but keys rows only for 'complete_in groups', and groups_<kHz>.csv has one row per counter on air of the block windows. Keying such a group would give a keys row with no groups row, which interface.keys_groups_mismatches reports as row_set.
   Proposed text: 6.2: 'keys rows are the complete_in groups whose counter lies in a window of the block; a complete_in group outside every window is not keyed, has no groups row, still supplies prev_unit to its successor and keeps its units rows (counted in units_outside_block).' (This is what replay.py does.)

2. 6.2 (labels_<kHz>.json and the span member of coverage_<kHz>.json) (blocking: False).
   Issue: The content of labels_<kHz>.json is only named ('per window the mode_mix row, programmes, thresholds, edge flag') and the content of the coverage `span` member is not given. The glue writes names and values that step 7 reads; they are now asserted by tests.
   Proposed text: labels_<kHz>.json = {frequency_khz, windows: [mode_mix row + start_epoch, start_utc, edge], programmes, thresholds: {MUSIC_SHARE, FAMILY_SHARE, MIN_WORDS, MIN_PROGRAMME_WINDOWS, WINDOW_S}, units_outside_block}; coverage span = {start_utc, end_utc, b0_ms, b1_ms} of the committed manifest block span.

3. 6.9 / 6.10 (reason ids for a missing or differing development input) (blocking: False).
   Issue: 6.9 says inputs are checked against dev_inputs.json but names no refusal or skip reason for a missing or differing file.
   Proposed text: 6.9: 'a development input that is absent makes T12 skip with reason dev_input_missing naming the file and what could not be reproduced; one whose sha256 or wav size differs fails with reason dev_input_mismatch.'

4. 6.2 (sidecar manifest_commit for the dry run) (blocking: False).
   Issue: The dry-run manifest is never committed, so the sidecar's manifest_commit has no 40-hex value; the step-2 sidecar allows null, which is used.
   Proposed text: 6.9: 'the dry run writes manifest_commit null in the units sidecar.'

5. 6.9 and 6.10 R8 (numpy 1.26.4 / scipy 1.13.1 vs the installed 2.5.3 / 1.18.1; check C9) (blocking: False).
   Issue: The frozen solve_and_audit is numerically version-sensitive. Measured on the merged Dec-4 pair (818 groups): under numpy 1.26.4 / scipy 1.13.1 it reproduces the stored merged batch run bit for bit; under 2.5.3 / 1.18.1 it differs in 14 ks rows, 4 choices, 21 margin5 and 16 margin8 values. The accept set stays equal (506 = 506), but 44406886 changes from accepted via an alternative candidate to accepted as the top candidate, so the 6.9 expectation '1 key difference in ks[0..10]' holds only under the pinned versions or against the stored run. The replay itself matched every fixture under 2.5.3. A T12 run on a machine with unpinned versions cannot reproduce the C9 numbers from a fresh batch run.
   Proposed text: 6.9: 'the C9 numbers (1 key difference in ks[0..10], 2 in role-1 bytes) are those of the batch run under numpy 1.26.4 and scipy 1.13.1; T12 compares with the stored merged batch run work/store-wiring/pair-offline-keyed/keys.npz and, under the pinned versions, also requires a fresh run to equal it bit for bit.' Also: 'the step-5 driver runs C9 only under the versions of R8.'

6. 6.9 (span of the five-cell comparison) (blocking: False).
   Issue: 6.9 gives the span [22:00, 22:30) for the pair but says nothing about the span used when the five cells are replayed separately; three of the cells (21:47:52, 22:21:05, 22:28:02) are outside it or extend beyond it, and a manifest cannot hold them (1.6 rule 1, now asserted at both boundaries).
   Proposed text: 6.9: 'the five cells are replayed one at a time over [2026-12-04T21:45:00Z, 2026-12-04T22:50:00Z) with the literal cutoff; this span is a test parameter, not a manifest.'

7. 6.2 / 3.4 (keys and units rows for groups outside every window) (blocking: False).
   Issue: A complete_in group whose counter lies in no window of the block is not covered: 6.2 gives units rows for every (counter, phase) with a copy but keys rows only for 'complete_in groups', and groups_<kHz>.csv has one row per counter on air of the block windows. Keying such a group would give a keys row with no groups row (interface.keys_groups_mismatches reports row_set). The late-layer twin (a late group outside every window) is now also asserted.
   Proposed text: 6.2: 'keys rows are the complete_in groups whose counter lies in a window of the block; a complete_in or late group outside every window is not keyed, has no groups row, still supplies prev_unit to its successor and keeps its units rows (counted in units_outside_block).' (This is what replay.py does.)

8. 6.9 and 6.10 R8 (numpy 1.26.4 / scipy 1.13.1 vs the installed 2.5.3 / 1.18.1; check C9) (blocking: False).
   Issue: The frozen solve_and_audit is numerically version-sensitive: under numpy 1.26.4 / scipy 1.13.1 it reproduces the stored merged batch run bit for bit, under 2.5.3 / 1.18.1 it differs in 14 ks rows, 4 choices, 21 margin5 and 16 margin8 values (accept set still equal, 506 = 506, but 44406886 changes from accepted via an alternative to accepted as top candidate). The replay itself matched every fixture under 2.5.3. A T12 run on unpinned versions cannot reproduce the C9 numbers from a fresh batch run.
   Proposed text: 6.9: 'the C9 numbers (1 key difference in ks[0..10], 2 in role-1 bytes) are those of the batch run under numpy 1.26.4 and scipy 1.13.1; T12 compares with the stored merged batch run work/store-wiring/pair-offline-keyed/keys.npz and, under the pinned versions, also requires a fresh run to equal it bit for bit.' Also: 'the step-5 driver runs C9 only under the versions of R8.'

9. 0.5 step 3 and 4.5 (labels.json written and hashed before the replay runs) (blocking: False).
   Issue: replay_frequency computes the label rows and programmes after the forward pass and write_outputs writes labels last; there is no labels-only entry point. The content is independent of keying, so only the ordering duty is open; it is a duty of the Step 5 driver, not a defect of the spec.
   Proposed text: No spec change. Step 5 must write and hash labels_<kHz>.json (merge, clock.label_rows, clock.programmes_non_edge on the merged_any units) before it calls the forward pass, or the unit must gain a labels-only function in that step.

The builder's and fixer's own reports are the source of the spec issues above; the review verdicts are those of the independent verifier and re-verifier agents.
