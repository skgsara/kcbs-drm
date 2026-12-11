# Stage 2, step 8d (LISTEN generator, phase score and score --pilot: CSV validation, validity gates G1/G2/G3, verdicts, Appendix F split pairs, CONDITION2_LISTEN, P_noise_fail/Clopper-Pearson, custody/publication): verification record and Stage 2 LISTEN inventory (2026-12-09)

Status: **accept** by fresh independent closure verifier (`ae46e38637c223d4162eba7466640399`) after Round 1 initial audit (`5fc5c7d1f7243b63168735d31bd26c0a`), Round 2 closure audit (`ee7d96333d5befc7e5801b12471ce34d`), and Round 3 closure audit (`ea57a8d382f5e39b59703380457fc174`).
Unit 8d files: `listen_session.py`, `m1lib/listen_pins.py`, `m1lib/listen_score.py`, `tests/test_listen_score_gates.py`, `tests/test_listen_score_verdicts.py`, `tests/test_listen_score_custody.py`.

| item | value |
|---|---|
| final closure verifier verdict | **accept** (`ae46e38637c223d4162eba7466640399`) |
| Unit 8d test suite (`test_listen_score_*.py`, `venv313`) | `145 passed, 0 failed, 0 skipped` (`199.61 s` self-run; `203.35 s` Round 4 verifier) |
| Full Stage 2 LISTEN suite (`test_listen_{select,render,kit,score}_*.py`, `test_step3_{wrapper,scheduler}.py`, `venv313`) | `555 passed, 1 skipped` in `488.53 s` (`test_solver_records_regenerate_from_the_pinned_solver_chain` skipped unless `M1_STEP3_RUN_SOLVER` set) |
| Step 8a + 8b + 8c regression (`test_listen_select_*.py`, `test_listen_render_*.py`, `test_listen_kit_*.py`, `venv313`) | `299 passed, 0 failed, 0 skipped` (`220.65 s` Round 1 verifier) |
| `venv311` CLI & parity (`Python 3.11.18`, `numpy 1.26.4`, `scipy 1.13.1`, pinned without `pytest`) | `listen_session.py --help` / `score --help` exit `0`; `VENV311_PARITY_OK 126` (`fc8-aggregation-rule.csv`, `<= 5.5e-5` 4-dp CSV tolerance; `max_abs_diff = 0.0` vs `venv313` `scipy 1.18.1`; `score_pilot_answers` `24` trials OK) |
| `venv311` B14 import closure (`LP.check_import_closure` + subprocess `sitecustomize` hook) | `B14_CLOSURE_OK 20` (`m1lib/listen_score.py` registered in `LP.GENERATOR_OWN_FILES` with all 22 generator-own paths) |
| Independent math & spec-evidence re-derivation (`5fc5c7d1`) | Exact match: `57` Clopper-Pearson cases (`<= 1e-15`, binomial tail `< 1e-12`); `gate-exact.json` (`7` listener models x `14` gates, `< 1e-12` + `tol2_session_level_and_power`); `fc8-aggregation-rule.csv` (`126` rows, `< 1e-15` vs exact `Fraction` sums); `fc11-builder-scorer.json` (`56` runs: `8` structures x `6` listeners + `8` no-null) |
| Hygiene & workspace cleanliness | Pure ASCII, LF-only, zero tabs, zero placeholder markers, zero `.wav`/`.flac`/`.zip` under `examples/dec05/m1-capture/`, zero `/tmp/mut-step8d*` leftovers |

## Four-round independent verification and mutation closure history

- **Round 1 initial audit (`5fc5c7d1f7243b63168735d31bd26c0a`, reject):**
  - Audited `listen_score.py`, `listen_session.py`, `listen_pins.py`, and `test_listen_score_*.py` line by line against `LISTEN-SESSION-SPEC.md` sections 9.6-9.7, 10, 11.1-11.8, 12, 13.2-13.3, Appendices B, C, D, F and `wf-steps-4-8.js` (`b8d`). Reported zero `blocker` findings.
  - Mutation sampling in `/tmp/mut-step8d`: `46 / 52` non-equivalent killed (`M31` sort omission equivalent on canonical `build_trial_list` order; `46 / 53` total).
  - Identified 5 `major` test gaps (`M08` sitting mismatch masked by `'3'`, `M33` uncommitted file-side `trial-order.json`, `M35` `spec_sha256` masked by `key_doc['selection_sha256']`, `M37` dirty `custody.json` masking forbidden arm hash, `M45`/`M45a` `pilot_key_in_registered_score` reason unchecked) and 3 `minor` production polish points.
- **Round 2 closure audit (`ee7d96333d5befc7e5801b12471ce34d`, reject):**
  - Applied the 3 `minor` cleanups in `m1lib/listen_score.py`: passed `prog_metas` to `_families_summary` on `INCOMPLETE`/`DISCARD` (L1053, L1124), conditionally emitted `C_ONLY=%d` in `_format_session_line` when `hc['c_only'] > 0` (L888), and checked `publish_dir` for `unsealed_artifact_present` before creating `out_dir` or writing files in `publish_or_withhold` (L1513-1521).
  - Re-verifier confirmed `M33`, `M35`, `M37`, `M45`, `M45a`, `F02`, `F03`, `F04`, `F05`, `F06`, `F08` all KILLED (`11 / 14` killed), leaving 1 `major` (`M08`: `'3'` still present in same `bad_blob`) and 2 `minor` test assertion gaps (`F01` `families`, `F07` `trial_order_outside_repo`).
- **Round 3 final closure audit (`ea57a8d382f5e39b59703380457fc174`, reject):**
  - Fixed `M08`, `F01`, and `F07` in tests (`145 passed in 193.31 s`), killing `M08`, `F01a`, `F01b`, `F07`, `F07b`, `F10`, `F12`, `F13`, `F14` (`9 / 11` killed).
  - Caught 2 remaining test assertion gaps on newly planted mutants: `F11` (`major`: `position_bias` `first` vs `second` swap) and `F09` (`minor`: `sit_val not in valid_sit_set` in `parse_answers_csv`).
- **Round 4 final test-only closure (`ae46e38637c223d4162eba7466640399`, VERDICT: accept):**
  - Added direct `parse_answers_csv(valid_raw, trials, valid_sittings=(1,))` check in `test_listen_score_gates.py` and exact numeric + asymmetric `VALID` `position_bias` checks in `test_listen_score_verdicts.py`, with zero changes to production code (`m1lib/listen_score.py`, `listen_session.py`, `m1lib/listen_pins.py`).
  - Confirmed `145 passed in 203.35 s` and `5 / 5` targeted closure mutants (`F09`, `F11`, `M08`, `F01a`, `F01b`) KILLED in `/tmp/mut-step8d-final2`.

## Stage 2 LISTEN specification unit-test inventory (UT1 - UT24)

| id | spec requirement | covering test(s) (all passing in `555 passed, 1 skipped` run) |
|---|---|---|
| UT1 | Window eligibility & transform share edge | `test_listen_select_eligibility.py::test_UT1_*` (4 tests) |
| UT2 | Window ranking, `MIN_SEP=25` & `gap>=60` class order | `test_listen_select_allocation.py::test_UT2_*` (4 tests) |
| UT3 | Programme allocation, reservation, thin, cap 8, ties | `test_listen_select_allocation.py::test_UT3_*` (11 tests), `test_listen_select_replacements.py::test_UT3_*` |
| UT4 | Gap words, fill slots, padding, float32 `margin8` strata | `test_listen_select_eligibility.py::test_UT4_*` (3 tests) |
| UT5 | Pilot/Attempt-2 panel clip regeneration byte-equality | `test_listen_render_panel.py::test_UT5_regenerate_panels_byte_equal_to_committed_fixtures` |
| UT6 | Timeline adapter, group padding, Step 3 wrapper | `test_listen_render_arms.py::test_UT6_B6_B7_B8_toy_timeline_adapter_padding_and_wrapper` |
| UT7 | `E` placement, gaps, `dev0448` partition invariance | `test_listen_render_arms.py::test_UT7_B9_e_placement_gaps_and_dev0448_partition_invariance` |
| UT8 | LR1 exact gains, clamp, peak cap, silent `S` | `test_listen_render_audio.py::test_UT8_lr1_exact_gains_clamp_peak_cap_and_silent_s` |
| UT9 | Fade, dither, redraws, WAV output, kit ZIP | `test_listen_render_audio.py::test_UT9_fade_dither_redraw_wav_and_kit_zip` |
| UT10 | Rule RE & blinded trial list `B10`/`B18` invariants | `test_listen_kit_trials.py::test_UT10_rule_re_and_b10_b18_enforcement` |
| UT11 | CSV validation, void limit `>3` & precedence, G1/G2/G3 gates | `test_listen_score_gates.py::test_UT11_*` (4 tests) + `test_gate_exact_fixture_parity` |
| UT12 | Halves verdicts, null exclusion, Appendix F split pairs, `N_C_MIN=20`, session line, readouts, FC11, determinism | `test_listen_score_verdicts.py::test_UT12_*` (4 tests) + `test_FC11_all_8_structures_and_6_simulated_listeners` |
| UT13 | Exact multinomial `P_noise_fail`, `fc8-aggregation-rule.csv`, Clopper-Pearson upper 95% | `test_listen_score_gates.py::test_UT13_*` (3 tests) |
| UT14 | Full `select+render -> kit -> commit answers -> score` round trip | `test_listen_score_custody.py::test_UT14_end_to_end_round_trip` (4 modes) |
| UT15 | Missing/modified `pins.json` & interpreter mismatch refusals | `test_listen_render_pins.py::test_UT15_*` (2 tests) |
| UT16 | `render` bit-exact determinism (`jobs=1` vs `jobs=2`) | `test_listen_render_arms.py::test_UT16_B2_listen_session_render_determinism_jobs_1_vs_2` |
| UT17 | Kit & score custody, hash bindings, git commits, anti-leak refusals (`B16`/`B17`) | `test_listen_kit_custody.py::test_UT17_*`, `test_listen_score_custody.py::test_UT17_B17_score_custody_refusals` (16 cases) |
| UT18 | Input/manifest/spec custody, int32 counters, provenance | `test_listen_select_inputs.py::test_UT18_*` |
| UT19 | Printed constants & pins match spec tables (incl. `score`) | `test_listen_render_pins.py::test_UT19_*` (2 tests), `test_listen_score_verdicts.py::test_UT19_score_constants_and_cli_parity` |
| UT20 | Pool replacements, `flo_index` preservation, thin cutoff | `test_listen_select_replacements.py::test_UT20_*` (6 tests) |
| UT21 | Span origin, `c_stop`, `FC16` arithmetic & sample-level shift vs pad | `test_listen_select_span.py::test_UT21_*` (14 tests), `test_listen_render_arms.py::test_UT21_FC16_sample_level_shift_vs_pad_matches_fixture` |
| UT22 | `B14` real solver chain & runtime import closure | `test_listen_render_arms.py::test_UT22_*`, `test_listen_render_pins.py::test_UT22_*` |
| UT23 | Step 3 `m8lo` wrapper slot/bit invariance on concealed slots | `test_step3_scheduler.py::test_UT23_*` (4 tests) |
| UT24 | Attempt 1 -> Attempt 2 lifecycle, exclusions, panel 5.3, Attempt 3 refused, gate/void/incomplete disposition | `test_listen_kit_custody.py::test_UT24_*` (4 tests), `test_listen_score_custody.py::test_UT24_*` (3 tests) |
| Pilot (13.3) | `kit --pilot` & `score --pilot` (24 trials, no verdict, zero registered data) | `test_listen_kit_trials.py::test_pilot_trial_list_spec_compliance`, `test_listen_kit_build.py::test_kit_pilot_*`, `test_listen_score_custody.py::test_pilot_score_13_3` |

## Stage 2 LISTEN build-gate inventory (B1 - B18)

| gate | enforcement scope | covering test(s) |
|---|---|---|
| B1 | All 8 replay statuses & counter match per excerpt | `test_listen_select_replacements.py::test_B1_*` (3 tests) + `test_selection_json_is_deterministic_and_b1_rereads_the_statuses` |
| B2 | Bit-exact determinism across runs, jobs, SALT | `test_listen_render_arms.py::test_UT16_B2_*`, `test_listen_kit_build.py::test_kit_e2e_b2_*`, `test_kit_pilot_zero_registered_data_b2_b5` |
| B3 | Exact audio sample length `SAMPLES_PER_EXCERPT` | `test_listen_kit_build.py::test_kit_e2e_b2_b3_b4_b5_b9_b12_and_dry_run` |
| B4 | Sealed clip hashes & non-leakage across blinded bundle | `test_listen_kit_build.py::test_kit_e2e_b2_b3_b4_b5_b9_b12_and_dry_run` |
| B5 | Int16 rail guard & dither redraw bounds | `test_listen_render_panel.py::test_5_render_panel_clips_and_b5_rail_guard`, `test_listen_kit_build.py::test_kit_*_b5_*` (3 tests) |
| B6 | Units file vs CSV held/admitted & float32 `margin8` agreement | `test_listen_select_inputs.py::test_B15_b6_*` (7 tests), `test_listen_render_arms.py::test_UT6_B6_B7_B8_*` |
| B7 | Timeline alignment & exact sample boundary mapping | `test_listen_render_arms.py::test_UT6_B6_B7_B8_*` |
| B8 | Step 3 wrapper invocation & concealed-slot zeroing | `test_listen_render_arms.py::test_UT6_B6_B7_B8_*` |
| B9 | `E` placement & post-SALT estimator verification | `test_listen_render_arms.py::test_UT7_B9_*`, `test_listen_kit_trials.py::test_salts_and_b9_rng_match_spec`, `test_listen_kit_build.py::test_kit_*_b9_*` (2 tests) |
| B10 | Blinded trial list balance, sitting counts, Rule RE | `test_listen_kit_trials.py::test_UT10_rule_re_and_b10_b18_enforcement` |
| B11 | No tracked audio, dirty worktree & disk-space guard | `test_listen_render_pins.py::test_B11_no_tracked_audio_and_guard_and_disk_check`, `test_listen_kit_build.py::test_kit_dither_redraws_b5_rail_b9_fail_and_b11_guards` |
| B12 | Kit ZIP manifest, blinded filenames, zero leaked truth | `test_listen_kit_build.py::test_kit_e2e_b2_b3_b4_b5_b9_b12_and_dry_run` |
| B13 | Pinned scheduler + Step 3 wrapper `FC18` equivalence | `test_step3_scheduler.py::test_B13_*` (6 tests) |
| B14 | Runtime import closure across pinned modules (`LP.GENERATOR_OWN_FILES`) | `test_listen_render_arms.py::test_UT22_B14_*`, `test_listen_render_pins.py::test_UT22_B14_*`, `venv311` closure check (`B14_CLOSURE_OK 20`) |
| B15 | Input validation, `n_best`, `N_C_MIN`, Dec-4 fixture products | `test_listen_select_inputs.py::test_B15_*` (7 tests), `test_listen_select_replacements.py::test_B15_*` (2 tests) |
| B16 | Amendment 1 commit order & custody ancestry | `test_listen_render_pins.py::test_B16_amendment_order_and_ancestry`, `test_listen_kit_custody.py::test_UT17_B16_B17_*` |
| B17 | Custody hashes, `trial-order.json` blinding sha256, anti-leak HEAD & publish checks | `test_listen_kit_trials.py::test_trial_order_blinding_and_b17_verification`, `test_listen_kit_custody.py::test_UT17_B16_B17_*`, `test_listen_score_custody.py::test_UT17_B17_score_custody_refusals` |
| B18 | `N_BUILD_MIN = 10` minimum excerpts across `pass 1` and `kit` | `test_listen_select_replacements.py::test_B18_*` (3 tests), `test_listen_kit_trials.py::test_UT10_rule_re_and_b10_b18_enforcement` |

## Spec issues for the freeze commit (none edited into `LISTEN-SESSION-SPEC.md` yet)

1. `LISTEN 11.6 / Appendix C` (`halves` / `halves_count`, blocking: False): sections `11.6` and `Appendix C` enumerate only `"BOTH" | "E_ONLY" | "NEITHER"` and `{both, e_only, neither}`, omitting `"C_ONLY"` / `c_only` when a `C_TESTED` programme has all `T-E` trials voided (`NOT_MEASURED`) while at least one non-null `T-C` trial is non-void (`PASS`/`FAIL`). Implemented cleanly in `listen_score.py` and reported in `session_line` when non-zero.
2. `LISTEN 11.1 vs 13.2 UT17` (custody hash/order mismatch handling, blocking: False): section `11.1` lists custody hash mismatches alongside CSV structure errors under `"Else status INCOMPLETE"`, whereas `13.2 UT17` explicitly requires a run-level refusal (`EXIT_REFUSAL = 2`) on any custody, hash, order, or anti-leak mismatch; the implementation follows `UT17`.
