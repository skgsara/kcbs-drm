# Stage 2, step 7 (orchestrator pieces X1a, X1b, X1c): verification record (2026-12-06)

Status: accepted by an independent re-verifier after one fix round. Workflow `wf_37dc27b2-c3c` (lane B, unit b7: builder, verifier, fixer, re-verifier).
Files: `m1lib/condition1_counter.py`, `m1lib/role0_hidden_truth.py`, `m1lib/three_point_clause.py`, `tests/test_step7_x1a_counter.py`, `tests/test_step7_x1b_role0.py`, `tests/test_step7_x1c_clause.py`.

| item | value |
|---|---|
| re-verifier verdict | accept |
| tests after the fix round | 145 passed, 0 failed, 0 skipped |
| first verifier | accept_with_changes, 8 findings, mutation 139 planted / 108 caught |
| re-verifier mutation sampling | 58 planted / 46 caught; 5 survivors listed below |

Re-verifier summary: I re-verified the three pieces in a scratch tree and found no blocker or major issue. The earlier numpy finding is closed, and I recommend accepting the unit with the minor notes below.

The tree is untouched by me. `git status` also shows `checks.py`, `drift.py` and the two step-4b tests as modified. Those belong to another lane and are not part of this unit.

**Tests**
- Default run: 144 passed, 1 skipped (96 for X1a and X1c in 1.25 s, 48 passed and 1 skipped for X1b in 45 s).
- With `M1_STEP7_FULL=1` (niced, alone): 145 passed in 707.82 s, including the real-decoder run on dev1246 with calibration.

**Earlier finding (numpy scalars in the clause): closed**
- On /usr/local/bin/python3 (numpy 2.5.3), `clause(np.float64(76), np.float64(30), None)` now returns the NOT MEASURED line.
- It does the same on work/venv311 (numpy 1.26.4).
- float64, float32, float16, int64, int32, int8 and uint8 measure like Python numbers and give JSON-dumpable results.
- A numpy bool, array, str, bytes, a Python bool, a Decimal and a complex number still raise TypeError; nan and inf read as NOT MEASURED.
- Re-planting the original defect (no reduction to a plain Python number) is killed by the new tests.

**Independent fixture re-derivation**
- X1a: I typed the reason names from `frame_policy.decide` and counted the five real decisions.csv files under work/store-wiring (77220 slots for the pair, 3060 for each of the four Edogawa files). I got 0 unnamed, 0 treatment mismatches and 0 slot gaps on all five. The reason counts equal the scheduler's own report.json, and the unit's CLI prints the same figures.
- X1b: I wrote my own float64 implementation on dev1246 (pinned `keyed_timeline`, own G.192 writer, stock EVS_dec, 3 draws, all 12 arms, calibration).
  - Against freetruth_role0.json (96 rows, development classes): n equal, esr within 6e-7 dB, LSD within 1.7e-6 dB, eq within 2.5e-5 percentage points, 90 inf values equal, calibration curves within 1.8e-6.
  - Against the unit's `run_truth` (128 rows, 4 classes): n equal, esr within 2.8e-7 dB, LSD within 1.7e-5 dB, 125 inf values equal, curves within 5e-6. The decoder cache served all 52 unit decodes from my own, so the unit fed the decoder exactly what my derivation did.
  - The largest eq deviation, 3.6e-3 percentage points, is on the 28-word 'other' class, whose lsd_hi curve is nearly flat. It is float32 against float64 amplification, not a defect.

**Mutation sampling (58 planted, 46 caught)**
- All 21 previously missed non-equivalent mutations and B27 are now killed, as is B38. B38 was earlier judged equivalent, but the decode-count test catches it.
- 19 new mutations (N01 to N19): 15 killed, 4 survive: N01, N03, N13 and N16. All four are real behaviours that no test checks, and none is a code defect.
- 8 of the 12 survivors are equivalent or unreachable. I verified B22, B33, B39, B44, B66 and X04 (the other two, B35 and X17, are covered by the equivalent or unreachable explanation in the field above). B33 was checked with a 280000-point comparison and found 0 differences.

**Minor items for the orchestrator to take or defer**
- `constants.draws` in a run record is always 3, even with `--draws 1` (reproduced).
- `--block` with no report.json ends in a traceback and exit 1 instead of a NOT MEASURED line (reproduced).
- Untested paths: CLI flag value 0, a blank treatment cell, a csv field over 131072 characters, an empty class in the calibration, and the `keyed_timeline` consistency guard.

The three spec issues the fixer listed stand as non-blocking. Their proposed texts are in `spec_conformance_gaps`.

Scratch files are under /tmp/claude-0/s/620788846405/scratchpad/stage2/reverify-b7/ (mutate.py, indep_x1a.py, indep_x1b.py, the result logs).

## Independent runs of the re-verifier


## Mutants that survived the re-verifier's sampling

- N01 (CLI flag value 0 treated as absent; real, non-equivalent, untested)
- N03 (blank-treatment bucket spelling; real, untested)
- N13 (csv.Error not caught; real, reachable with a field over 131072 chars, untested)
- N16 (empty class kept in calibration with NaN; real, untested)
- Equivalent or unreachable (8), judged by me: B22 (held implies in_time, enforced by units.build_units_arrays and on read); B33 (280000-point property comparison against the original: 0 differences); B35 (guard unreachable with the pinned keyed_timeline and role1=conceal); B39 (the keep copy is already False off the role-0 set); B44 (active threshold is non-integer, the float32 sums near it are exact integers, equality unreachable); B66 (interface.pad_keys makes the counters the sorted union, so every unit counter is present and side=right minus 1 gives the same index); X04 (repr and str of an int or float are the same in Python 3); X17 (fe >= 0 is always true)

## Residual findings of the re-verifier (all minor unless marked)

- (minor) `examples/dec05/m1-capture/m1lib/role0_hidden_truth.py: constants() / run_truth() (the 'constants' record of a run)`: The run record states draws=3 whatever --draws was; the draws actually run are only in summary[class][strategy]['draws']. Change: Give constants() a draws argument and call constants(draws) in run_truth; add a test with draws=1 or 2 that checks constants.draws. Optional, report-only metadata.
- (minor) `examples/dec05/m1-capture/m1lib/role0_hidden_truth.py main(): --block route`: A block directory without report.json (and no --report), or an unparsable report, ends in an uncaught traceback with exit status 1 instead of a NOT MEASURED line and exit 2; only Refusal is caught. Change: Read the report inside a try that turns OSError and json.JSONDecodeError into Refusal(['report_missing'] or ['report_unreadable']), and add a CLI test. Optional.
- (minor) `tests/test_step7_x1c_clause.py (CLI flags); mutation N01`: No test passes a flag with value 0; replacing 'if flag is not None' by 'if flag' in main() survives. Change: Add a CLI test with --estimator-alone 0 (with and without a --numbers file holding another value).
- (minor) `tests/test_step7_x1a_counter.py; mutation N03`: The by_treatment bucket of a row with a blank treatment (spelled '<empty>') is not asserted. Change: One analyse_file test with a blank treatment cell that asserts by_treatment and that the row is inconsistent but named.
- (minor) `tests/test_step7_x1a_counter.py; mutation N13`: The csv.Error branch of analyse_file (-> Refusal unreadable) has no test. Change: Add a refusal test with an oversized field.
- (minor) `tests/test_step7_x1b_role0.py; mutation N16`: The omission of a class with no active role-0 frame from the calibration curves is untested. Change: One run_truth test on a stream with role-0 words in a single class, asserting list(res['calibration']) equals that class.
- (minor) `role0_hidden_truth.py build_stream consistency guard (mutation B35)`: The ValueError guard 'keyed_timeline kept a slot that is not a role-0 word' has no test. Change: Optional test that monkeypatches _repo.import_script to return a stub keyed_timeline with an extra kept slot.
- (minor) `independent re-derivation, UNIT vs PHASE1, class 'other' (28 role-0 words)`: Information only, not a defect: the largest eq deviation between the unit (float32 frame metrics) and my float64 derivation is 3.6e-3 percentage points. Change: None.

## Specification gaps reported by the re-verifier

- ANALYSIS-SPEC 0.6 (b), A2 sentence 'listed NOT MEASURED with block id and reasons': the X1b NOT MEASURED line carries the run name (block-<khz> by default) and the reasons, not the manifest block_id, because the runner reads one frequency-block and not the manifest. Not a blocker. Proposed text: 'The driver names each run <block_id>-<khz> with the block_id of blocks/<block_id>/manifest.json (runner option --name); the NOT MEASURED line of a refused frequency-block is then: role-0-as-hidden truth ...: <block_id>-<khz>: NOT MEASURED (<reasons>).'
- ANALYSIS-SPEC 0.6 (c), protocol 3: two-sided reading abs(end_to_end - max(inside_keyed, estimator_alone)) <= 3 as implemented against the one-sided ceiling reading end_to_end - worse <= 3 that the source sentence (docs/consult, condition 3) may mean. The signed difference is printed so either reader sees it. Spec decision. Proposed text: '0.6 (c): the clause is within 3 points when abs(end_to_end - max(inside_keyed, estimator_alone)) <= 3 (boundary included), figures in percent of equivalent erasure, lower is better; the signed difference is printed; it is a report line, not a gate, and reads NOT MEASURED in M1 because no estimator-alone figure exists.' (or the ceiling form, end_to_end - max(...) <= 3).
- ANALYSIS-SPEC 0.6 (a)/(b), unchanged from the first round: the --block route of X1b is tested on synthetic blocks only (no registered capture exists); the spec names no decisions.csv input for a registered block and defines 'named rule' only through the 23-name registry; the plan row 'count of slots with no named rule' leaves rows whose named reason disagrees with their cell (reported as information, inconsistent) out of the count. None blocks the build; the first report's proposed texts stand.

## Deviations reported by the fixer

- No file other than the four listed was changed. condition1_counter.py and role0_hidden_truth.py are untouched in this round; only three_point_clause.py gained code (_coerce and its use in clause()).
- clause() now returns the three figures as plain Python int or float (a numpy scalar is reduced). Before, it returned them as given. Python int, float and None inputs give identical results as before (the earlier tests pass unchanged).
- The mutations were re-created by hand from the one-line labels of the verifier's list, so each of my mutations is my reading of its label. I could not use the verifier's exact patches.
- test_step7_x1c_clause.py now imports numpy at module level (the other unit tests already need it). The module under test does not import numpy.
- Not changed, because they are not blocker or major findings and not in this task's finding list: (a) in run_truth the 'constants' record always carries draws=3 (the default), even when --draws asked for fewer; the draws actually run are in summary[class][strategy]['draws']; (b) `--block` without a report.json in the block directory and without `--report` ends with an uncaught FileNotFoundError instead of a NOT MEASURED line. Both are noted so the owner can decide.

## Spec issues for the freeze commit (numbered text changes; none edited into the specs)

1. ANALYSIS-SPEC 0.6 (a) and 3.6 / plan row 1, protocol 1 (condition 1: every decided slot carries a named rule) (blocking: False).
   Issue: The counter is specified as 'slots whose reason names no rule of the plan', but neither the plan nor the protocol lists the rule names. I used the 23 reasons that the pinned code can emit (20 from frame_policy.decide, 3 from receiver_m8 rule RF), hand-written as the registry, with each name's treatment and cell. If the owner means a different list (for example only the plan's rule numbers), the count changes.
   Proposed text: 0.6 (a): 'A rule of the plan is a reason string in the registry NAMED_RULES of m1lib/condition1_counter.py (23 names: the 20 reasons of frame_policy.decide and m8lo_role1_fill, m8lo_role2_solved, m8lo_role3_solved of receiver_m8 rule RF). A reason absent from the registry, including a reason that differs by whitespace or case, is unnamed. A named reason whose row disagrees with the rule's role, class, received or keyed cell, or treatment is reported as information and is not counted.'

2. ANALYSIS-SPEC 0.6 (b), protocol 6 ('Truth: role-0-as-hidden at minimum') (blocking: False).
   Issue: Protocol 6 defines only the truth sentence. Not defined anywhere: the arms to run, the class split, the activity floor, the metrics, the draws and seeds, the calibration sweep and the definition of equivalent erasure, the decoder, the output format, whether a figure is per frequency-block or pooled, and any pass or fail bound. I built the method of examples/dec05/music/ea/FREETRUTH.md literally (arms exact, conceal, randomfill_0..9; contract classes; -60 dBFS floor; ESR and LSD 50-8000 Hz and 8-16 kHz; sweep 0, 2, 5, 10, 25, 50, 75 percent with 3 draws; seed [20261205, 1, draw, name code]; stock EVS_dec; per-run output, never pooled; report only). The development script's erasure-aware ea_k arms are not built.
   Proposed text: 0.6 (b): 'The runner is m1lib/role0_hidden_truth.py. Truth: the exact decode of the role-0 words of accepted groups (ks[0..10] cover all 11 masked bytes), all other slots erased. Arms: exact, conceal, randomfill_k for k = 0..9. Scores per class of C-6 over active role-0 frames (truth energy above -60 dBFS): ESR, LSD 50-8000 Hz, LSD 8-16 kHz, and the equivalent i.i.d. erasure from a sweep of 0, 2, 5, 10, 25, 50, 75 percent, 3 draws, inf above the 75 percent point. One run per frequency-block, never pooled. The figures are report only; no bound and no gate. The erasure-aware arms of the development script are not part of M1.'

3. ANALYSIS-SPEC C-6 (classes) against examples/dec05/music/ea/freetruth_role0.py (blocking: False).
   Issue: The development script's 'acelp' class is mode < 0xF8 (ACELP plus every other mode below 0xF8), while C-6 and mode_mix.classify separate ACELP (0x50-0x9F) from other. The runner follows C-6, so its acelp and other rows do not equal the development 'acelp' row; the test recombines them. A spec that says 'the development numbers' must say which split.
   Proposed text: 0.6 (b): 'Classes are those of C-6 (ACELP 0x50-0x9F, HQ 0xF8-0xFB, TCX20 0xFC-0xFF, other). The development script's class acelp (mode < 0xF8) is acelp plus other; numbers are compared with it only after recombination.'

4. ANALYSIS-SPEC 0.6 (b), definition of the equivalent erasure (blocking: False).
   Issue: freetruth_role0.py reads the equivalent erasure with numpy interp on the running maximum of the calibration curve. On a class so small that 2 or 5 percent erases no word the curve is flat and interp on repeated abscissae is undefined (an interim version here returned 5.0 for a perfect decode). On a registered block a class can be that small (other had 34 words on dev1246). The runner returns the first point of a flat stretch (a perfect decode reads 0 percent); this is identical to the dev script wherever the curve rises strictly.
   Proposed text: 0.6 (b): 'The equivalent erasure of a score is read on the running maximum of the calibration curve by linear interpolation; on a flat stretch of the curve it is the first calibration point of the stretch; above the last point (75 percent) it is inf.'

5. ANALYSIS-SPEC 0.6 (b), registered-block cost and defaults (blocking: False).
   Issue: The development script runs one 40-minute capture. A registered block is a timeline of 6 h in which gaps are erased frames, so one decode costs about 6 min and a full run (1 truth, 30 randomfill, up to 18 calibration decodes per run) several hours per frequency-block. The spec does not say which arms, how many draws, or whether the calibration is required on a registered block. The runner offers --arms, --draws and --no-calibration and defaults to everything; the choice for registered blocks is the owner's.
   Proposed text: 0.6 (b): 'On a registered frequency-block the runner is run with the arms and draws listed in the capture plan (default: exact, conceal, randomfill_4, randomfill_8, 1 draw, calibration on); a full 12-arm, 3-draw run is a development-capture measure.'

6. ANALYSIS-SPEC 0.6 (b), exactness of the truth (blocking: False).
   Issue: The role-0 exact decode is the truth only as far as the accepted key is right (a group accepted with margin5 >= 5.0 after the isolated role-0 audit). A wrongly accepted key makes a role-0 'truth' wrong and shifts every arm's score without any flag in the runner. ROLE1-TRUTH-SPEC reports CRC witnesses for this, but the runner does not consume them.
   Proposed text: 0.6 (b): 'The runner reports the number of role-0 words per class and per run next to each score; it does not audit the keys. A run over groups that ROLE1-TRUTH-SPEC marks as suspect is reported with that note.'

7. ANALYSIS-SPEC 0.6 (c), protocol 3 (3-point clause) (blocking: False).
   Issue: 'Within 3 points of the worse of inside-keyed and estimator-alone' leaves open (i) two-sided or one-sided (does an end-to-end figure better than both by more than 3 fail?), (ii) the scale (the source sentence in docs/consult/mythos-music-strategy.md condition 3 speaks of a figure where lower is better, read here as equivalent erasure in percent, so the 'worse' is the larger), and (iii) where the three numbers come from (no spec produces an estimator-alone number, so the line is NOT MEASURED in M1 whatever the other two are). Built: literal two-sided abs(end_to_end - max(inside_keyed, estimator_alone)) <= 3, boundary included, signed difference printed.
   Proposed text: 0.6 (c): 'The clause is within 3 points when abs(end_to_end - max(inside_keyed, estimator_alone)) <= 3, all three figures in percent of equivalent erasure (lower is better), the boundary included. It reads NOT MEASURED when any figure is missing; in M1 the estimator-alone figure never exists, so the line reads NOT MEASURED. It is a report line, not a gate.'

8. ANALYSIS-SPEC interface paragraph (A2) / 0.6 (b): 'listed NOT MEASURED with block id and reasons' (blocking: False).
   Issue: The X1b NOT MEASURED line carries the run name (block-<khz> by default) and the reasons, but no block id. The runner reads one frequency-block of one block output tree and does not see the manifest, whose block_id (START as YYYYMMDDTHHMMSSZ) the A2 sentence means. The runner's --name option lets a driver pass '<block_id>-<khz>'. Not a blocker. Which of the two (driver passes --name, or the runner reads the manifest) is the spec's choice.
   Proposed text: 0.6 (b): 'The driver names each run <block_id>-<khz> with the block_id of blocks/<block_id>/manifest.json (runner option --name); the NOT MEASURED line of a refused frequency-block is then: role-0-as-hidden truth ...: <block_id>-<khz>: NOT MEASURED (<reasons>).'

9. ANALYSIS-SPEC 0.6 (c), protocol 3 (3-point clause) (blocking: False).
   Issue: Unchanged from the first report: two-sided reading (abs(end_to_end - worse) <= 3) against the ceiling reading (end_to_end - worse <= 3) suggested by the source sentence. The line prints the signed difference so either reader sees the value. A spec decision, not an implementation error.
   Proposed text: 0.6 (c): 'The clause is within 3 points when abs(end_to_end - max(inside_keyed, estimator_alone)) <= 3 (boundary included), all three figures in percent of equivalent erasure, lower is better; the signed difference is printed. It is a report line, not a gate, and reads NOT MEASURED in M1 because no estimator-alone figure exists.' (or, for the ceiling reading, end_to_end - max(...) <= 3)

10. ANALYSIS-SPEC 0.6 (b), registered-block use (finding 5/6/7 of the verifier, unchanged) (blocking: False).
   Issue: Spec gaps already listed in the first report remain open and are not fixed in code: (1) the --block route is tested on synthetic blocks only (no registered capture exists); (2) the spec names no decisions.csv input for a registered block and defines 'named rule' only through the builder's 23-name registry; (3) the plan row reads 'count of slots with no named rule' while rows whose named reason disagrees with their cell are reported as information (inconsistent) and left out of the count. The proposed texts of the first report (0.6 (a), 0.6 (b)) cover them.
   Proposed text: See the proposed_text of the 0.6 (a) and 0.6 (b) entries of the first report.

Step 7 was committed earlier as WIP (unreviewed); this record is the acceptance that drops that label.
