# Stage 2, step 8a (LISTEN generator, phase select): verification record (2026-12-06)

Status: accepted by an independent re-verifier after two fix rounds: the first re-verifier answered accept_with_changes (code correct, one major and several minor test gaps); a third, test-only round (workflow `wf_b4b544a9-b3d`) and a fresh independent re-verifier closed them. Workflow `wf_37dc27b2-c3c` (lane B, unit b8a: builder, verifier, fixer, re-verifier).
Files: `listen_session.py`, `m1lib/listen_constants.py`, `m1lib/listen_groups.py`, `m1lib/listen_span.py`, `m1lib/listen_inputs.py`, `m1lib/listen_select.py`, `m1lib/listen_dev.py`, `tests/step8a_support.py`, `tests/test_listen_select_eligibility.py`, `tests/test_listen_select_allocation.py`, `tests/test_listen_select_replacements.py`, `tests/test_listen_select_span.py`, `tests/test_listen_select_inputs.py`, `tests/test_listen_select_document.py`.

| item | value |
|---|---|
| re-verifier verdict after the first fix round | accept_with_changes |
| tests after the first fix round | 216 passed, 0 failed, 0 skipped |
| first verifier | accept_with_changes, 11 findings, mutation 195 planted / 146 caught |
| re-verifier mutation sampling after the first fix round | 246 planted / 219 caught; 27 survivors listed below |

Re-verifier summary: The four major findings of the first verification are closed, with one residual sibling test gap that stays open. The code needs no change, and I found no defect in it. 216 tests pass. The independent fixture re-derivation is byte-identical to the first one: FC6 257/109/11, FC7 196/21/16, allocation cases A, B and C. A new randomised differential against my own reference (150 nights, 1,930 excerpts, 214 programmes with n_p > a_p + 4) shows 0 mismatches, and it detects the planted span mutants.\n\nFinding 1 (6.7 values) is closed. All of D01 to D29 are now caught, almost all by the new by-value document test. Of 168 automatic value mutants of selection_document run against that test file alone, 167 are caught. The one miss is the pins_digest pass-through, whose fixture value is None.\n\nFinding 2 (span wiring) is closed for the stated cases. S41, S42, S43, N06, N07, N08 and P08 are caught. The opposite wrong reading, c_stop taken over every selectable window instead of chosen plus pool, still survives (R02). The fixtures never have n_p > a_p + 4, but real programmes mostly will. I rate this major, and the fix is one select-level test.\n\nFinding 3 (late rows, B6 on the units file) is closed: I05, I06, N01 and I18 are caught. Finding 4 (block_id and frequency tie-breaks) is closed: S04 and A06 are caught.\n\nOf the 195 earlier mutants, only the 8 judged equivalent survive (G07, G20, G29, G38, S44, I23, N04, N05). I checked G07, G20, G29, G38 and S44 by argument. I23 and N05 are equivalent only because the B6 margin8 text check exists, and that check is itself untested (X10). Of the 51 new mutants, 13 expose small untested branches, listed as minor findings, and 6 are equivalent or vacuous."

## Independent runs of the re-verifier

- pytest of the six step-8a files in the real repo (nice -n 19 ionice -c3): 216 passed, 0 failed, 0 skipped. Same 216 in a scratch copy: baseline for the mutation runs.
- derive_fixtures.py, the earlier independent re-derivation (imports nothing from m1lib.listen_*): FC6 dev0448 257 eligible / 109 gap>=60 / 11 selectable / fill 0 (C_NOT_TESTED), dev1246 no programme, FC7 196 eligible / 21 non-overlapping / 16 gap>=60 with all variants (sep 8/12/16/40, no S5, last S1, MIN_S1 3, first not required), allocation cases A, B, C. The output is byte-identical to the derived.json of the first verification.
- compare_builder.py (builder as black box vs the independent reference): 60 random eligibility cases (411 windows, every 6.3 field) and 1000 random allocation cases, 0 mismatches. FC6 and FC7 through the builder: 257/109/11 and 196/21/16.
- diff_select.py, new: a randomised end-to-end differential of phase select (files, inputs, pass 1, injected drops, replacements, selection.json) against a reference written here. 150 nights: 112 reached a selection and were compared field by field (1,930 excerpts, 404 replacements, 380 programmes with c_origin != c_start, 214 programmes with n_p > a_p + 4), 38 correctly exited 4 (below N_BUILD_MIN). 0 mismatches. It detects the planted R02, S42, X42 and X43 (and, as expected, not the equivalent X30).
- fieldmut.py, new: 168 automatic mutants of selection_document (every 'key: value' replaced by 0 and by None) run against test_listen_select_document.py alone. 167 caught. The one miss is pins_digest -> None, whose fixture value is None.
- mutation campaign in a scratch copy (originals never edited, restored and byte-compared afterwards): the 195 mutants of the first verification plus 51 new ones (R01 to R06 and 45 extras X01 to X45), 246 in all. 219 caught, 27 missed, no bad patterns.
- csvheld.py, staged.py, late_rows.py, det_same.py: input-stage checks with a csv held superset of admitted, staged-but-uncommitted edits (real code refuses them), late rows (identical group tables, True), and byte-determinism of one night. All behave as the spec says.
- Hygiene of the 14 unit files: ASCII, no tabs, no TODO. No sealed path opened and no file of the real tree edited by this run; nothing committed.

## Mutants that survived the re-verifier's sampling

- R01 same_as_head ignores the index (gap, minor)
- R02 span c_stop over all selectable windows (gap, major)
- R03 unused label of the first programme (gap, minor)
- R04 B1 compares only the first 7 statuses (gap, minor)
- X05 shortfall line at total == N_EX (gap, minor)
- X08 manifest frequencies not sorted (no spec statement, low value)
- X09 B6 status-accepted consistency dropped (gap, minor)
- X10 B6 margin8 text check dropped (gap, minor)
- X11 session manifest duplicate block ids (gap, minor)
- X12 session manifest empty blocks list (gap, minor)
- X13 listen manifest block listed twice (gap, minor)
- X14 listen manifest listed and omitted overlap (gap, minor)
- X16 report.json not-an-object check dropped (gap, minor)
- X23 programme minutes as int (equivalent: minutes are whole numbers; only the JSON spelling differs)
- X29 flo chosen reset for programme 0 (equivalent: n is already 0)
- X30 span_s1 over [c_start, c_stop] (equivalent: an S1 group always has an admitted unit, so none lies before c_origin or after c_last)
- X31 span_s1 over [c_origin, c_stop] (equivalent, same reason)
- X32 span_s1 over [c_start, c_last] (equivalent, same reason)
- X45 no-op edit in programmes_of (vacuous)
- G07 transform share as float quotient (equivalent: exact for words <= 480, 4/5 rounds to the same double)
- G20 e8f7 upper bound 0xF8 (equivalent: 0xF8 is class HQ)
- G29 rank second key gap boundary strict (equivalent: the total order is unchanged)
- G38 stratum reset removed (equivalent: every use is AND-ed with is_s1)
- S44 chosen not sorted by c0 in UsedProgramme (equivalent: consumers re-sort)
- I23 stratum from csv margin text (equivalent only while the B6 margin8 check exists, X10)
- N04 omitted block read anyway (vacuous mutation)
- N05 idle from empty csv margin (equivalent under the B6 margin8 check, X10)

## Residual findings of the re-verifier (all minor unless marked)

- (major) `tests/test_listen_select_span.py (select-level wiring tests); m1lib/listen_select.py build_pass1, line `c0s = [w.c0 for w in chosen + pool]``: The select-level pin of the c_stop input is still incomplete. The tests distinguish 'chosen + pool' from 'chosen only', but not from 'all selectable windows of L_p'. 7.1 step 2 says 'the chosen and pool windows', and L_p is much longer than a_p + POOL_MAX in the regime a real night will be in. The code is correct. The test gap is the sibling of the old S42. Change: Add one select-level test (like test_UT21_select_wiring_c_stop_counts_the_pool_windows...) with a programme where n_p > a_p + POOL_MAX, for example 14 to 16 tiles in two windows with a_p 3 to 8. Assert c_stop == 5 + max(c0 of chosen and pool) + 7, strictly below what a c_stop over all of L_p would give. Assert c_last, span_groups and span_s1 for that span.
- (minor) `tests/test_listen_select_inputs.py (UT18 committed-and-equal-to-HEAD tests); m1lib/listen_inputs.py GitView.same_as_head`: No test covers a manifest or spec edit that is staged (git add) but not committed. The code refuses it, but nothing would notice if same_as_head compared only the working tree to the index. Change: In the UT18 tests, after the edit run `git add` on the file and assert the same refusal.
- (minor) `tests/test_listen_select_replacements.py test_selection_json_is_deterministic_and_b1_rereads_the_statuses; m1lib/listen_select.py check_b1`: The B1 status comparison is exercised at one position of one excerpt, statuses[2] of excerpt 3. A comparison that skips the 8th group, or most excerpts, would pass. Change: Perturb statuses[7] of the last excerpt and statuses[0] of the first one, and assert BuildCheckFailed each time.
- (minor) `tests/test_listen_select_document.py; m1lib/listen_select.py build_pass1 (unused list) and allocation_lines`: The unused entries produced by the allocation (reasons no_selectable_window and beyond_P_MAX) are never compared by value in selection.json. The fixture's only unused entries are frequency_invalid, which come from a different code path. The printed shortfall line is also not asserted absent at total == N_EX. Change: Give the designed night one programme with no selectable window and one beyond P_MAX, assert doc['unused'] by value (block_id, frequency_khz, start_utc, label, minutes, reason), and assert no 'shortfall' line when the total is exactly 20.
- (minor) `m1lib/listen_inputs.py check_b6, read_session_manifest, read_listen_manifest, read_inputs; listen_session.py run_select (pins_digest)`: Defensive checks the builder added beyond the spec text have no test: B6 'status S1 iff csv accepted', B6 margin8 text equals the keys float32, session manifest with duplicate block ids or no blocks, listen manifest with a block listed twice or listed and omitted, report.json that is not an object, and the pass-through of a non-None pins_digest. The two accepted-equivalent mutants I23 and N05 (stratum from the csv text) are equivalent only because the untested margin8 check exists. Change: One refusal test per check (a handful of lines each), and one run_select call with pins_digest set, asserting the field in selection.json.
- (minor) `tests/step8a_support.py group_rows`: The fixture always writes the csv `held` column equal to `admitted`. Real replay output has held as a superset (a late unit exists but is not admitted). The step-8a code never reads csv `held` and passes B6 either way, but no test would notice a regression that did read it. Change: Write held = admitted | late bits for the groups that have `late` rows in at least one late-row test.
- (minor) `determinism evidence for B2`: No defect. Note for whoever writes the B2 gate: two runs on separately built nights differ in custody.json and stdout (HEAD of the temp repo, temp paths). selection.json and render_log.json are byte-identical. Change: State in the B2 test or spec that the comparison is on selection.json (as 7.3 B2 does).

## Specification gaps reported by the re-verifier

- No code-versus-spec deviation found. The independent differential and the fixture re-derivation agree with the code on 6.2 to 6.6, 7.1 step 2 and the 6.7 values.
- The fixer's 11 spec_issues stand and none blocks. I agree with the readings the code took: thin recomputed as final excerpts < MIN_PER, span_groups = c_last - c_origin + 1 with c_last the last admitted counter at or before c_stop, statuses as 'S1'/'S2'/'S5' strings, replacements processed in rank order with failing pool windows left unused.
- One addition: 6.7 says 'the unused list with reasons' but names no fields. The code writes block_id, frequency_khz, start_utc, label, minutes and reason, and the label and minutes of the no_selectable_window and beyond_P_MAX entries are not pinned by any test (finding R03).
- Test fixtures never write the csv held column as a superset of admitted (real replay does, 2.1). The code is correct for both (csvheld.py); the fixture is less realistic than the data.

## Deviations reported by the fixer

- No m1lib module and not listen_session.py was changed this round: the verifier found the code correct, the gaps were tests. Changed: tests/step8a_support.py (additive: grp(late=...), write_frequency emits late rows, units_edit/units_held/units_drop_row/csv_set, Night(untracked_listen=...)), four existing test files (additive tests only) and the new tests/test_listen_select_document.py.
- Carried over from the first round: the render dependency is the callable argument measure(pass1, inputs) -> Measurements (the render phase is not part of this step); selection.json, render_log.json and custody.json go under WORK/_internal/ and the custody path; pins_digest is null unless a caller passes one; dev adapters use a stand-in margin8 of 40.0 and never read the dev margin field; the Dec-4 tree is synthesised from the step-2 fixtures because no driver-produced Dec-4 replay output tree exists.
- The FC16 sample-level counts (window_samples_differing, floor_s_window_samples_differing) still need the EVS decoder, which is the render phase: not reproduced, arithmetic on indices only.
- In the mutation scratch repo the examples/dec04 and dec03 symlinks were first missing, which made the UT4 mode-byte test (it loads examples/dec04/scheduler/frame_policy.py) fail there and mark 8 equivalent mutants as caught; after adding the symlinks they are MISSED, as the verifier found. Harness only, no effect on the repository.

## Spec issues for the freeze commit (numbered text changes; none edited into the specs)

1. LISTEN 6.7 (selection.json) / 6.2 (blocking: False).
   Issue: The statuses field is described as '8 status letters'. It is ambiguous whether the value is a string such as '12115121', a list of letters, or a list of S-codes.
   Proposed text: statuses: a JSON array of 8 strings, each one of 'S1','S2','S5', in group order within the window.

2. LISTEN 6.5 / 6.6 (replacements) (blocking: False).
   Issue: Two points are open. (a) The order in which dropped excerpts take pool windows is not stated; I use the rank order of the dropped windows, each taking the first still-valid pool window. (b) If a window fails both near_silence and rail, the reason recorded is not specified; I record near_silence first. 'Thin' is also not defined for a programme left short after an empty pool.
   Proposed text: Dropped excerpts are processed in rank order; each takes the first unused pool window that is valid. If a window fails both tests the reason is near_silence. A programme is thin when its final excerpt count is below its a_p.

3. LISTEN 4.1 / 7.1 step 2 (blocking: False).
   Issue: span_groups is not defined. I take c_last - c_origin + 1, with c_last = c_stop, but the spec does not say whether c_stop or the last counter with an admitted unit applies.
   Proposed text: span_groups = c_stop - c_origin + 1, where c_stop is the value from 4.1.

4. LISTEN 9 (render_log) vs B2 (blocking: False).
   Issue: render_log byte-identity across runs is implied by custody.json (render_log sha256) but B2 only addresses the selection. It is unclear whether render_log carries timestamps or host data.
   Proposed text: render_log.json is deterministic: sorted keys, no timestamps, no host names; B2 covers it.

5. LISTEN 9.3 / 6.7 (blocking: False).
   Issue: The location and name of the <session> work dir and of OUTROOT are not named. I place selection.json at WORK/_internal/selection.json and take OUTROOT and WORK as arguments.
   Proposed text: State: WORK = <outroot>/<session>/work; selection.json, render_log.json and custody.json live in WORK/_internal/.

6. LISTEN 9.3 (pins digest) (blocking: False).
   Issue: selection.json carries a pins_digest field but the digest is not defined (which files, which order, which hash).
   Proposed text: pins_digest = sha256 over the sorted list 'relpath sha256' lines of the pinned files named in section 9.3.

7. LISTEN exit codes (blocking: False).
   Issue: Exit codes are not named for refusal, internal error, NOT_MEASURED and 'no render'. I use 0 ok, 2 refusal, 3 internal, 4 NOT_MEASURED, 5 no render.
   Proposed text: Add table: 0 ok, 2 refusal, 3 internal error, 4 NOT_MEASURED (fewer than N_BUILD_MIN windows), 5 render not available.

8. LISTEN 2.3 (refusal ids) (blocking: False).
   Issue: Reason ids for item 2 and 4 failures (untracked or changed block manifest, hash vs listen-manifest, partition, session sha) are not named. I use manifest_mismatch with a `what` detail. margin8_missing and units_incomplete are named in the scope but not in the 2.3 list.
   Proposed text: List all per-frequency-block reason ids in 2.3 including margin8_missing and units_incomplete, and say item 2/4 failures are run-level manifest_mismatch.

9. LISTEN 6.5 (K) (blocking: False).
   Issue: A refused or partial frequency-block whose labels file is not listed contributes no programme to K, while a refused block with a listed labels file does. The spec says K counts refused frequency-blocks but not this case.
   Proposed text: K counts music programmes from every labels file listed in the session-manifest, including those whose frequency-block is refused; blocks with no listed labels file contribute nothing.

10. LISTEN FC7 / 6.4 (blocking: False).
   Issue: The gap rule in the FC7 fixture text and the 6.4 ranking key were reconciled by my reading (gap>=60 gate then -gap, -fill). The fixture's 16 with gap>=60 and 21 non-overlapping are reproduced, but zero-excerpt programmes (a_p computed 0) are not described.
   Proposed text: A programme with no selectable window is listed with reason no_selectable_window and a_p 0; it takes no reservation.

11. LISTEN 2 (labels_<kHz>.json) (blocking: False).
   Issue: The top-level keys of labels_<kHz>.json (windows, programmes, thresholds) are not specified; I assumed them from mode_mix.
   Proposed text: Name the labels_<kHz>.json schema: top-level keys windows, programmes, thresholds, as emitted by mode_mix.

12. LISTEN 13.1 item 4 (blocking: False).
   Issue: 13.1 item 4 refers to a 'Dec-4 dry-run replay output tree' as an existing development input. No driver output tree exists. I built it from the step-2 fixtures (keys_dec4merged.csv plus merged Dec-4 transports), which is not byte-identical to a real driver run.
   Proposed text: State the exact producer and path of the Dec-4 replay output tree, or say it is synthesised from the step-2 Dec-4 fixtures.

13. LISTEN 6.5 step 4 and 6.9 step 4 (thin) (blocking: False).
   Issue: 6.5 step 4 defines thin at allocation as n_p < MIN_PER; 6.9 step 4 says only 'recompute thin'. The code (and now a test at the boundary) reads it as: the printed allocation marks thin iff n_p < MIN_PER; selection.json thin = the number of FINAL excerpts < MIN_PER = 3 (3 excerpts: not thin, 2: thin). My round-1 proposed text ('final excerpts < a_p') contradicted the code and is withdrawn: it would flag a programme that lost one of 8 excerpts to an empty pool as thin. The reading is not stated in the spec; the owner should confirm it.
   Proposed text: thin: a programme with fewer than MIN_PER = 3 excerpts. It is flagged in pass 1 when n_p < MIN_PER and recomputed after the replacements of 6.6 as: final excerpts of the programme < MIN_PER.

14. LISTEN 7.1 step 2 and 6.7 (span_groups) (blocking: False).
   Issue: span_groups is used in 6.7 but never defined. The code uses c_last - c_origin + 1, where c_last is the last counter at or before c_stop that has an admitted unit (consistent with 4.1: the transport ends at the last admitted counter; lost frames between are written). My round-1 proposal (c_stop - c_origin + 1) contradicted the code and is withdrawn. The two differ whenever the last counters before c_stop have no admitted unit; a select-level test now pins the code's reading (block csv ending with S7 rows).
   Proposed text: span_groups = c_last - c_origin + 1, where c_last is the last counter at or before c_stop with an admitted unit (a held row of units_<kHz>.npz); c_stop is the bound of 7.1 step 2.

15. LISTEN 6.7 (statuses) (blocking: False).
   Issue: 'the 8 status letters' does not say whether the value is a string, a list of letters or a list of S-codes. The code writes a JSON array of 8 strings 'S1', 'S2' or 'S5'; the document test pins it.
   Proposed text: statuses: a JSON array of 8 strings, each one of 'S1', 'S2', 'S5', in group order c0 .. c0 + 7.

16. LISTEN 6.6 (order, precedence, thin after an empty pool) (blocking: False).
   Issue: Not stated: (a) the order in which dropped excerpts take pool windows; (b) the reason recorded when a window fails both near_silence and rail; (c) whether a pool window that fails a test itself is skipped silently and stays unused. The code and tests: dropped chosen windows are processed in rank order and each takes the first pool window, in rank order, that is not used and passes both tests; a window failing both is recorded as near_silence; a pool window that fails stays unused (used false in selection.json). Spec text is still needed.
   Proposed text: Dropped excerpts are processed in rank order; each takes the first pool window, in rank order, that is not yet used and passes both tests. A window that fails both tests is recorded with the reason near_silence. A pool window that fails a test is never used (used false).

17. LISTEN 2.2 item 4 and 2.3 (reason ids of run-level refusals) (blocking: False).
   Issue: The spec names no reason id for a missing or malformed results/session/session-manifest.json, nor for a manifest that is untracked, differs from HEAD, or differs from the hash another file names. The code uses session_manifest_missing and session_manifest_malformed (its own ids) and manifest_mismatch with a `what` detail for the rest. margin8_missing and units_incomplete are block-level reasons that appear in the scope but not in the 2.3 list. The spec working-tree check of 9.3 and the committed-and-equal-to-HEAD checks of both manifests are now tested.
   Proposed text: List in 2.3 every refusal id: run level: session_manifest_missing, session_manifest_malformed, manifest_mismatch (with a detail `what`: not committed, differs from HEAD, hash differs, not a partition, spec differs from HEAD, replay files contradict each other), constants_mismatch; per frequency-block: valid_false, partial, legacy_choice, missing_column_<name>, margin8_missing, units_incomplete.

18. LISTEN 6.5 step 7 and 11.6 (K when a labels file is not readable) (blocking: False).
   Issue: K counts the programmes of refused frequency-blocks, but a refused or partial frequency-block whose labels file is not listed in report.json, or cannot be read, contributes no programme, and nothing in selection.json records that. The code counts the programmes of every listed, readable labels file; the reader of the session line cannot see which refused blocks were not counted.
   Proposed text: K = the number of music programmes in the labels files listed in report.json of the blocks of listen-manifest.json, refused frequency-blocks included; a frequency-block with no listed or readable labels file contributes none and is recorded in selection.json under `refused` with labels_available false.

19. LISTEN 6.7 (per-programme sums) (blocking: False).
   Issue: 4.2 item 4 says selection.json prints fill_m8lo, m8lo_removed_fill, m8lo_removed_solved and S1_m8hi/S1_idle/S1_m8lo per programme, but not over which excerpts. The code writes, per programme, the sums over its FINAL excerpts (after the replacements), and also n_final, c_start, c_stop, c_origin and c_last, which 6.7 does not list. The document test pins these values.
   Proposed text: Per programme: n_final (final excerpts), c_start, c_stop, c_origin, c_last, and fill_m8lo, m8lo_removed_fill, m8lo_removed_solved (by role), S1_m8hi, S1_idle, S1_m8lo as sums over the final excerpts of the programme.

20. LISTEN 9 (render_log) and B2 (blocking: False).
   Issue: custody.json holds the sha256 of render_log, but B2 (byte-identical reruns) names only the selection. It is not stated whether render_log may carry timestamps or host data.
   Proposed text: render_log.json is deterministic: sorted keys, no host names; its entries are the UTC start times of the span renders (6.7); B2 covers it as far as the render times are inputs of the run.

21. LISTEN 9.3 and 6.7 (pins digest, work dir, OUTROOT) (blocking: False).
   Issue: selection.json has a pins_digest field but the digest is not defined (which files, which order, which hash); the location of the <session> work dir and of OUTROOT is not named. The code places selection.json, render_log.json and custody.json under WORK/_internal/ with OUTROOT and WORK as arguments, and leaves pins_digest null unless the caller passes one.
   Proposed text: pins_digest = sha256 over the sorted lines 'relpath sha256' of the pinned files of 9.3. State: WORK = <outroot>/<session>/work; selection.json, render_log.json and custody.json live in WORK/_internal/.

22. LISTEN exit codes (blocking: False).
   Issue: The exit codes of the entry point are not named. The code uses 0 done, 2 refusal of 2.2 or a failed build check (B1, B15), 3 internal error, 4 NOT_MEASURED (total below N_BUILD_MIN in pass 1 or after the last replacement, B18), 5 pass 1 done and no render phase available. Tests pin 0, 2, 3, 4 and 5.
   Proposed text: Add a table: 0 ok, 2 refusal or failed build check, 3 internal error, 4 NOT_MEASURED (fewer than N_BUILD_MIN excerpts), 5 render phase not available.

23. LISTEN 2 (labels_<kHz>.json) and 13.1 item 4 (blocking: False).
   Issue: The top-level keys of labels_<kHz>.json (windows, programmes, thresholds) are not specified (assumed from mode_mix); 13.1 item 4 refers to a Dec-4 dry-run replay output tree that no driver has produced: the tests synthesise it from the step-2 fixtures (keys_dec4merged.csv plus the merged Dec-4 transports), which is not byte-identical to a real driver run.
   Proposed text: Name the labels_<kHz>.json schema (top-level keys windows, programmes, thresholds as emitted by mode_mix) and state the producer and path of the Dec-4 replay output tree, or say it is synthesised from the step-2 Dec-4 fixtures.



## Third round (tests only) and the final re-verification (2026-12-06)

| item | value |
|---|---|
| final re-verifier verdict | accept |
| tests (six step-8a files) | 246 passed, 0 failed, 0 skipped (216 before, 30 new tests) |
| final re-verifier mutation sampling | 82 planted / 81 caught; survivors: 1 |

Fixer summary: Tests only: 30 new tests (216 -> 246, all pass); m1lib/listen_*.py and listen_session.py are untouched and no defect turned up. Every new test was checked against mutants in a scratch mirror of the tree (the live code was never edited) and fails on each of them.

- R02 (major), tests/test_listen_select_span.py. Two select-level tests, both through the replay files and run_pass1, with expectations worked by hand from the tile design.
  - Single programme: 16 tiles in two windows, a_p 8, pool of 4, four windows left over. The rank order is not the c0 order, and the pool's largest c0 sits at its last rank. c_stop is c_lo+312, i.e. 5 + max c0 of chosen and pool + 7. It is asserted strictly above the chosen-only (+237) and pool-one-short (+262) values and strictly below the pool-one-long (+337) and all-of-L_p (+387) values. c_last (+307), span_groups (308) and span_s1 (67, against 87 over all of L_p) are asserted too.
  - Six programmes of 10 tiles each, a_p 4,4,3,3,3,3, each with its own rank permutation: c_stop, c_last, span_groups, span_s1, c_start (clamped to the block's first counter for P0, c_lo-25 for the rest) and c_origin per programme. In P5 a chosen window holds the largest c0, which catches a pool-only bound.
  - Caught: R02 (c0s over p.L), S42 (chosen only), pool only, pool one short, pool one long, X43 (chosen = last a_p).
- R01, test_listen_select_inputs.py. New test, parametrized over the block manifest, session manifest and listen manifest, each edited, staged with git add but not committed: refused with 'differs from HEAD'. The existing spec test gets a 'staged' case. The premise is asserted (index differs from HEAD, working file equals the index). Caught: git diff --quiet without HEAD.
- R04, test_listen_select_replacements.py.
  - New test: one status flipped at each of the 8 positions of each of the 20 excerpts. It asserts BuildCheckFailed with exactly that excerpt's detail, and that the unchanged document passes.
  - New test: status lists of the wrong length and a shifted c0, on the first and last excerpt.
  - Caught: got[:7], got[1:], skipping the last excerpt, and taking the 8th status from the document.
- R03 and X05, test_listen_select_document.py. A designed night with eight programmes in file order (first one HQ, 55 min), one with no selectable window, two beyond P_MAX (one in another block) and one frequency_invalid.
  - doc['unused'] is compared whole, by value (block_id, frequency_khz, start_utc, label, minutes, reason), together with the printed '  unused' lines.
  - The total is exactly N_EX = 20, so there must be no 'shortfall' or 'SUPPLEMENTARY' line.
  - A boundary test shows the shortfall line at 19 and none at 20, on synthesized programmes.
  - Caught: R03 (label or minutes of programmes[0]), X05 (<=), swapped reasons.
- Defensive checks, test_listen_select_inputs.py:
  - B6 status S1 iff csv accepted, both directions (X09). New fixture helper with_accepted_bit makes keys row and csv agree with each other but contradict the status.
  - B6 csv margin8 text equals the keys float32, six cases (X10). They include the stratum-flipping texts of I23 and N05, so those two now stay equivalent because this check is tested.
  - Session manifest: blocks [] and duplicate block ids (X11, X12).
  - Listen manifest: block listed twice, listed and omitted, omitted twice (X13, X14), and an omitted block the session manifest does not have.
  - report.json as a list, string, null, number, non-JSON text, or an object without report members (X16).
  - pins_digest pass-through: non-None in selection.json, and None when not given (test_listen_select_document.py).
  - Caught: every mutant above, including each half of the status-iff-accepted rule.
- csv held superset, step8a_support.py and test_listen_select_inputs.py. grp(..., csv_held_late=True) writes held = admitted | late bits; defaults are unchanged. The new test makes held differ from admitted in exactly the five late-row groups (7, 7, 7, 7, 4 against 0, 1, 5, 0, 0). It shows B6 accepts it and that tables, admitted counters, windows, spans and the allocation are identical to the held = admitted night. Caught: two mutants that read the csv held column.
- B2 note: the docstring of test_selection_json_is_deterministic_and_b1_rereads_the_statuses now says the comparison is on selection.json, and render_log.json is asserted byte-identical as well. custody.json and stdout are explicitly not compared, because HEAD and paths can differ between separately built nights. I could not assert that HEAD always differs: two temporary repos built within the same second give the same commit hash, so the docstring says 'can differ'.
- Nothing weakened or deleted. The only lines removed are signatures and option extensions of late_row_groups, late_row_night, grp and group_rows, plus the one spec test's parametrize list gaining a case. The diff is confined to the five test files, with no tabs, non-ASCII or TODO. One heavy process at a time, always under nice -n 19 ionice -c3.

Final re-verifier summary: Accept. Every gap the previous re-verifier listed is now caught by a test: the R02 major, R01, R03, R04, X05, X09, X10, X11 to X14, X16, the pins_digest pass-through, and the csv held superset. The suite is 246 passed, 0 failed, 0 skipped in the real tree.

1. Re-planted mutants. I ran R01 to R04 and X05, X09 to X14, X16, PIN and two held-reading mutants, each with variants, 29 in all, in a scratch mirror of the tree, and all 29 are caught. R02 ('c_stop over all selectable windows', c0s = [w.c0 for w in p.L]) now fails exactly two tests: the sixteen-tile single-programme wiring test and the six-programme test. The pool-one-short and pool-one-long variants and the chosen-only and pool-only readings are also caught. I re-derived the single-programme expectations by hand from 7.1 step 2 (+237 / +262 / +312 / +337 / +387), and they match the design values.

2. Nothing weakened or deleted. In the diff against HEAD for the five test files, the removed lines are only: signature and call-site edits of late_row_groups, late_row_night and grp, one `shas = []` line, a docstring line, and the UT18 spec parametrize line, which only gains a 'staged' case. All 106 test function names in HEAD are still present: 70 added test functions over the 76 in HEAD, none removed. The only files modified in the repo are the five test files, and there are no untracked files. There are no tabs, no non-ASCII and no TODO in any step-8a file.

3. All six step-8a files pass in the real tree under nice -n 19 ionice -c3.

4. The code files m1lib/listen_*.py and listen_session.py are unchanged against HEAD (empty diff). No deviation is claimed or needed.

5. Fresh mutants. I planted 53 mutants of my own across span, allocation, tie-breaks, rank and eligibility, the B1 and B6 checks, the input stage and the replacements. 52 are caught. The one survivor, B26, is equivalent. In total 81 of 82 planted mutants are caught and the one miss is equivalent.

No spec issues were found, and the code needs no change.

Independent runs of the final re-verifier:

- Real tree: the six step-8a files pass, 246 passed, 0 failed, 0 skipped, in 13 s, under nice -n 19 ionice -c3. Count is 216 + 30 as reported.
- Scratch mirror under /tmp/claude-0/s/620788846405/scratchpad/stage2/verify-b8a-r3/tree (copy of m1-capture; symlinks to scripts, models, core, examples/dec04 and work/{devsets,reflabel,streams,dec04-pack,phase1}; work/m1-blocks and work/m1-scout not linked): 246 passed. A runner (mut.py) applies one text mutant at a time, runs the six files with -x, and restores the file. It asserts the scratch file equals the real file before each mutation. After all runs the scratch m1lib and listen_session.py are identical to the real tree.
- Set A (29 mutants, the previous round's gaps and their variants): all caught. R01 and R01b (same_as_head without HEAD, and with --cached) by the new staged-edit test and the old differs-from-HEAD test. R02, R02b, R02c, R02d and R02e (c_stop over p.L; over p.L[:a+POOL+1]; over p.L[:a+POOL-1]; chosen only; pool only) by the two new select-level span tests and older ones. R03 and R03b (label or minutes of programmes[0] in unused) by the by-value unused test. R04, R04b and R04c (B1 compares 7 statuses; skips the first status; skips the last excerpt) by the all-8-positions B1 test. X05 (shortfall line at total == N_EX) by the unused/20 test. X09a, X09b and X09c (B6 status-iff-accepted dropped; each half dropped separately) by the parametrized S2-accepted and S1-not-accepted test. X10 and X10b (B6 margin8 text check dropped or partial). X11 and X12 (session manifest duplicate ids; empty blocks). X13, X13b and X14 (listen manifest listed twice; omitted twice; listed and omitted). X16 (report.json not an object). X17unk and X17miss (partition check halves). PIN (pins_digest forced to None). HELD1 and HELD2 (generator reads the csv held column) by the new superset test and the late-row test.
- R02 specifically: with c0s = [w.c0 for w in p.L] planted, the full six-file run gives exactly 2 failures, test_UT21_select_wiring_c_stop_is_over_the_chosen_and_pool_windows_not_over_every_selectable_window and test_UT21_select_wiring_c_stop_over_six_programmes_with_a_p_three_and_four. 244 pass. I re-derived the single-programme expectations by hand from 7.1 step 2: tile indices of ranks 0..11 have max 12, so c_stop = c_lo + 25*12 + 12 = c_lo + 312; chosen only gives +237, pool one short +262, pool one long +337, all of L_p +387. These match the test's design values, and the test's expectations come from span_by_design (spec arithmetic), not from the code.
- Set B (53 fresh mutants of mine, none taken from the earlier lists): 52 caught, 1 equivalent survivor (B26). Span (13): c_start without the first-counter clamp; c_stop without the last-counter bound; +WG instead of +WG-1; c_hi+SPAN_TAIL-1; c_last = c_stop; span_s1 counting S1-or-S2; span_s1 excluding c_last; flo chosen order by rank; flo pool reversed; flo reset to 0 before the pool. Allocation and tie-breaks (10): n_p > MIN_PER in the candidate key; tie-break order start/block/frequency swapped; P_MAX off by one; step-5 pick = last of the minimum; opts ignoring n_p; unused reason n_p < MIN_PER; reservation without break; used in input order; K without the refused programmes; thin programmes dropped from a_p. Rank and eligibility (9): c0 tie-break reversed; MIN_SEP > instead of >=; 'both' with or; the GAP_MIN comparison; MIN_S1 > instead of >=; n_s5 <= 2; gap using the S5 group count instead of admitted units; fill counted in the M8LO stratum; stratum_of > instead of >=. B1/B6 and inputs (10): B1 sha check dropped; B6 accepted check dropped; B6 row_set check dropped; B6 held_has_row dropped; untracked check dropped; the two spec-sha pins dropped; the block manifest and report sha checks dropped; the session/listen hash pair check halved. Replacements and final (11): chosen drop order by c0; pool order by c0; ids by rank; N_BUILD_MIN < to <= in both places; SILENCE boundary <=; rail_c ignoring null_c; thin <=; C_TESTED >; supplementary <=; n_best line <=; n_best counting null excerpts; dropped/pool pairing reversed; check_b1 call skipped in the command.
- B26 (rank_key second element, '>=' to '>' on GAP_MIN) is equivalent, shown by argument and by a 20,000-case brute-force comparison of the two sort keys on random windows (0 order differences).

Survivors and residual findings of the final re-verifier:

- B26 rank_key second element GAP_MIN '>' instead of '>=' (equivalent: the element is monotone in gap_words and -gap_words follows it; brute-force 0 order differences)
- (minor) `m1lib/listen_groups.py rank_key, second tuple element (0 if gap_words >= GAP_MIN else 1)`: No gap. The one surviving mutant of my 53 fresh ones (B26, '>=' to '>' in that element) is equivalent, not a test hole. Change: None.
