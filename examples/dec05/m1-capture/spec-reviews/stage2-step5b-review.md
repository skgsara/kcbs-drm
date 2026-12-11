# Stage 2, step 5b (session manifest, M1 cross-block aggregation and R10 refusals): verification record (2026-12-08)

Status: accepted by a fresh independent re-verifier after two targeted fix rounds (lane A, unit 5b: builder, independent verifier `d26ed424f57c05c9e228ee3ce8f1bbe1`, fixer, fresh independent re-verifier `1369b762e96d95e98cc79075bed409a8` rounds 1-3).
Files: `m1lib/aggregate.py`, `session_manifest.py`, `aggregate_blocks.py`, `tests/step5b_support.py`, `tests/test_step5b_session_manifest.py`, `tests/test_step5b_aggregate.py`, `tests/test_step5b_cross_readers.py`.

| item | value |
|---|---|
| re-verifier final verdict | accept (Round 3) |
| tests after final fix round | 93 passed, 0 failed, 0 skipped (`test_step5b_*.py` + `test_listen_select_inputs.py`, 32.53 s under `work/venv313`) |
| first verifier (`d26ed424f57c05c9e228ee3ce8f1bbe1`) | revise, 4 major findings (incl. `held_units_s5` on `late_conflict`, dead `edge=True` coverage, `N1_hat`/`C11` assertions, 9 survived mutants), 4 minor notes; mutation 32 planted / 23 killed / 9 survived (`M01`, `M04`, `M05`, `M06`, `M10`, `M22`, `M25`, `M27`, `M32`) |
| fresh re-verifier Round 1 (`1369b762e96d95e98cc79075bed409a8`) | revise, 2 major (`REPO_DEFAULT = parents[3]`; 5 new test-gap mutants `N03`, `N04`, `N07`, `N08`, `N10`), 2 minor (residual schema hardening gaps; `c11_bias` assertion); 28/33 mutants killed (9/9 prior survived killed) |
| fresh re-verifier Round 2 (`1369b762e96d95e98cc79075bed409a8`) | revise (test-only gaps; production code unchanged and 0 oracle schema gaps); 35/37 mutants killed, 2 test-gap survivors (`N08`, `N13`) |
| fresh re-verifier Round 3 (`1369b762e96d95e98cc79075bed409a8`) | accept; 38 entries (`C00` control `CONTROL_PASS`, **37/37 mutants KILLED, 0 SURVIVED**), 93/93 tests passed, zero hygiene issues |

Re-verifier summary: All prior findings across the initial verifier and Rounds 1-2 (`held_units_s5 = wpart_sum // WORDS_PER_UNIT`, non-300s-aligned `edge=True` window exclusion, `REPO_DEFAULT = parents[4]`, strict JSON schema/bool/negative hardening mapped cleanly to `R10`, exact `N1_hat`/`C11`/`hq_share_frequency`/drift non-recomputation assertions, and all 37 mutants including `M01, M04, M05, M06, M10, M22, M25, M27, M32` and `N01..N14`) are closed. Zero non-ASCII characters, zero tabs, zero CRLF endings, and zero placeholder comment markers across all source and test files.

INDEPENDENT ORACLE & SCHEMA PROBE VERIFICATION (`scratch/stage2/reverify-5b/`):
- `oracle.py`:
  - `ORACLE_PASS_1`: genuine `mg.GroupMerge` `late_conflict` on `S1`/`S2` (`held_units < 3`, `Wpart = 0..60`, `Wrx = 60`, identity `Wpart + Wlost == Wrx` preserved, `held_units_s5 = wpart_sum // WORDS_PER_UNIT` exact without `units_held - 3 * s14` bug).
  - `ORACLE_PASS_2`: non-300s-aligned blocks with leading/trailing `edge=True` music windows excluded, exact `Fraction` sums for `N1`, `N1_rec`, `N1_unit`, `N1_late`, `N1_site`, `N2`, `N2_m8`, `N2_words`, `N1_hat`, `c11_bias`, `hq_share_frequency`, `music_qualified`, same-date nights counting unique UTC dates, 0-measured frequency (`partial`/`valid_false`/`stage != 'done'`), and per-block drift flag preservation without recomputing pooled drift tests.
  - `ORACLE_PASS_3` + `ORACLE_SCHEMA_GAPS: 0`: `R10` refusals on external `--spec` under `require_git=True`, `attempt=True`, `version=True`, same-date unsorted manifest, tampered `labels`/`drift`/`coverage`, and bool `constants['LAMBDA_MS']=False`.
- `oracle_extra.py`: `ORACLE_EXTRA_PASS` (`7494/15000` borderline rounding vs exact unrounded test, `other_e8_f7=20`, unfinished `attempt=2` supplementary summary omitting window/N1/N2 totals, `supplementary_equals_first_report`, `unknown_supplementary_block`).
- `oracle_schema_probe.py`: 13/13 `OK_R10` across all adversarial malformed JSON / bool-as-int / negative / type-mismatch inputs (`0` leaked exceptions, `0` silent passes).
- `oracle_default_cli.py`: `DEFAULT_REPO_ROOT_CLI_PASS` (both `session_manifest.py` and `aggregate_blocks.py` resolve `REPO_DEFAULT` when `--repo-root` and `--spec` are omitted) and 4/4 `SUPP_NON_DICT_*` `OK_R10`.

## Findings closed across fix rounds

- Initial Major 1 (`_window_account_from_row`, `m1lib/aggregate.py:451-456`): derived `held_units_s5 = wpart_sum // wd.WORDS_PER_UNIT` instead of `units_held - 3 * s14` so `late_conflict` groups on `S1`/`S2` pass `cv._check_identities`.
- Initial Major 2-4 & Minor 1-4: exercised true `edge=True` exclusion on non-300s-aligned spans, verified all `N1*`/`N2*`/`N1_hat`/`c11_bias`/`hq_share_frequency`/drift/supplementary fields, refused external `--spec` under `require_git=True`, printed `windows=...,N1=...,N2=...` on finished supplementary lines, checked element-wise programme order in `_check_labels_alignment`, and killed `M01, M04, M05, M06, M10, M22, M25, M27, M32`.
- Round 1 Finding 1 (`REPO_DEFAULT`, `m1lib/aggregate.py:25`): fixed `parents[3]` -> `parents[4]` matching repository root, and added default `--repo-root` / `--spec` CLI tests for both `session_manifest.py` and `aggregate_blocks.py`.
- Round 1 Findings 2-4 & Round 2 Findings 1-2: hardened JSON schema, bool-as-int, finite float, negative count, `tx.PartitionError`, and `drift['flags']` validation to `R10`; enforced canonical sorted JSON bytes on `session-manifest.json`; verified exact `wd.n1_hat` and `c11_bias` consistency; added SHA-consistent semantic tampering tests covering `labels` window `start_utc`/`edge`/`label` (`N08`), `labels` programme alignment (`N04`), `drift` `valid=False` (`N07`) and malformed `flags` (`N14`), `attempt=True` (`N03`), `constants['LAMBDA_MS']=False` (`N12`), and sum-preserving `bool`/`negative` status counts (`N13`).

## Mutation summary (Round 3 final: 37/37 killed, 0 survived)

- `C00`: `CONTROL_PASS` (`8 passed in 17.85s`).
- Prior survived (9/9 killed): `M01`, `M04`, `M05`, `M06`, `M10`, `M22`, `M25`, `M27`, `M32`.
- Regression sample (14/14 killed): `M02`, `M07`, `M11`, `M14`, `M17`, `M18`, `M20`, `M21`, `M24`, `M26`, `M28`, `M29`, `M30`, `M31`.
- New Round 1 & Round 2 mutants (14/14 killed): `N01` (`held_units_s5` formula), `N02` (external `--spec`), `N03` (bool guard in `_is_int`), `N04` (programme element alignment), `N05` (finished supplementary summary fields), `N06` (drift flag preservation without pooled recomputation), `N07` (`drift` `valid=True` check), `N08` (`labels` `start_utc` check), `N09` (`aggregate_blocks` default `require_git`), `N10` (`write_session_manifest` canonical JSON sorting), `N11` (`REPO_DEFAULT` `parents[4]`), `N12` (bool constants check in `_check_report_safe`), `N13` (nonneg/non-bool `S` counts in `_window_account_from_row`), `N14` (`drift['flags']` list-of-dicts check).

## Deviations recorded

None (`m1lib/aggregate.py`, `session_manifest.py`, and `aggregate_blocks.py` match `ANALYSIS-SPEC.md` 4.9, 6.1-6.4, 6.9-6.10 R10, T18, T26, A2, A15, and cross-reader contracts with `m1lib.listen_inputs` and `role1_audit`).

## Spec issues / notes for the freeze commit (non-blocking; specs untouched)

1. `mode_mix.programmes` writes `minutes` as a Python float (`len(run) * window_s / 60`, e.g. `10.0`), whereas `interface.check_report` compares `constants` by equality (`False == 0` in Python for `LAMBDA_MS`). `m1lib/aggregate.py` accepts finite positive non-bool numeric `minutes` in `_check_labels_alignment` and explicitly rejects `bool` constants in `_check_report_safe`.
2. Committed placeholder entries in `results/session/recorded-blocks.txt` must correspond to committed block manifests under `blocks/` when running `session_manifest.py` and `aggregate_blocks.py` on live M1 blocks.
