# Stage 2, step 5a (manifest, canary, single-block driver and refusals R1-R9/R11): verification record (2026-12-08)

Status: accepted by a fresh independent re-verifier after one fix round (lane A, unit 5a: builder, independent verifier, fixer, fresh independent re-verifier).
Files: `m1lib/dryrun.py`, `m1lib/manifest.py`, `m1lib/canary.py`, `m1lib/driver.py`, `analyze_block.py`, `tests/step5a_support.py`, `tests/test_step5a_refusals.py`, `tests/test_step5a_driver.py`, `tests/test_step5a_contract.py`, `tests/test_step5a_dryrun.py`.

| item | value |
|---|---|
| re-verifier verdict | accept |
| tests after the fix round | 79 passed, 0 failed, 0 skipped (`test_step5a_*.py` + `test_step4c_inputs.py`) |
| first verifier | revise, 5 major findings (incl. 4 non-equivalent survived mutants), 4 minor notes; mutation 32 planted / 25 caught / 3 equiv / 4 missed (`M03`, `M06`, `M21`, `M32`) |
| re-verifier mutation sampling | 36 planted (+ C00 control): 32 caught, 2 equivalent (`M28`, `M31` with `M28b`/`M31b` caught), 2 minor unit-test gaps (`N04`, `N08`, both verified by independent oracle) |

Re-verifier summary: All prior findings (`REANALYSIS_MAX=1` auto-discovery and `hard_pins` in `check_r11`, `M03`, `M06`, `M21`, `M32`, `_timed_audit` `*rest` forwarding, `_cell_wav_record` `repo_root` forwarding) are closed. Zero non-ASCII characters, zero tabs, and zero placeholder comment markers across all source and test files.

TESTS. Re-verifier ran `test_step5a_refusals.py`, `test_step5a_driver.py`, `test_step5a_contract.py`, `test_step5a_dryrun.py`, and `test_step4c_inputs.py` under `work/venv313` with `M1_STEP5A_CACHE` pointing to the cached Dec-4 CLI dry-run output (`dryrun_2926ab9bba6d9c32` for the current source digest): 79 passed, 0 failed, 0 skipped in 39.93 s. Earlier, running `analyze_block.py --dry-run-dec4` directly under `work/venv311` (`numpy 1.26.4`, `scipy 1.13.1`, pinned `EVS_dec_traced` SHA-256 `7d3027dbee47b36ac668b0adadbdf449086929be3055db3a0461df1b06f834ce`) exited 0 in 588.75 s and populated `dryrun_2926ab9bba6d9c32`.

INDEPENDENT ORACLE VERIFICATION (`scratch/stage2/reverify-5a/oracle.py`):
- R11 (`REANALYSIS_MAX=1`) without `existing_second_reports`: confirmed `driver.run_block(..., attempt=2)` and CLI `analyze_block.py --attempt 2` (`work/venv311`, exit 2 `REFUSED R11,reanalysis_limit`) refuse a second re-analysis across sibling `out_dir`, targeting the existing attempt-2 `out_dir`, and separate parent directories (`first_report_path.resolve().parent.parent`).
- R11 `hard_pins` mismatch: confirmed altered or missing `hard_pins` in attempt-1 `report.json` raises `Refusal(['R11', 'pin_mismatch'], run_level=True)` in both `run_block` and CLI `work/venv311`.
- Cached Dec-4 CLI dry-run (`dryrun_2926ab9bba6d9c32`): confirmed strict separation of `report.json` and `runtime.json` (`total_wall_s=581.44 s`, `total_wall_excl_c9_s=348.70 s`, `c9_wall_s=232.74 s`), exact `dryrun_keys.csv` (552/552), `dryrun_words.json`, `dryrun_table_4_8.csv`, `dryrun_drift_reference.json`, `worked_examples.json`, `kd_cells.csv` (`3690938743` / `3718185576` ns), `timing_E.csv`, `merged_pair_comparison_3_10.json`, and full cross-reader compatibility (`m1lib.interface`, `m1lib.listen_inputs`, `role1_audit`).

## Findings closed in the fix round

- Major 1 (`REANALYSIS_MAX=1` & `pins` in `check_r11`, `driver.py:86-186`): added `_candidate_second_reports` auto-discovery scanning `out_dir/report.json` and sibling directories under `out_dir.parent` and `first_report_path.resolve().parent.parent` without requiring `existing_second_reports`, and enforced `hard_pins` equality against `pins_info` in `check_r11`.
- Major 2 (`M32`, `driver.py:1038-1047`): added `test_T25_attempt2_hash_mismatch_detected_and_one_arg_audit` exercising `rerun_hash_match['ok'] is False` when attempt-2 outputs diverge from attempt-1.
- Major 3 (`M03`, `manifest.py:147`): added `cell_at_end_utc` (`stamp == end_utc` -> `R1`) to `test_T16_R1_manifest_malformed_variants`.
- Major 4 (`M06`, `manifest.py:187`): added hash-matched `end_hhmm` and `start_utc` mismatch tests to `test_T16_R1_start_end_txt_checks`.
- Major 5 (`M21`, `driver.py:76`): added `test_T16_cli_rejects_dry_run_with_manifest_or_block`.
- Minor 1 (`driver.py:880-886`): changed `_timed_audit(items, *rest)` to forward `*rest` cleanly for 1-arg `role0_flags(items)` callables.
- Minor 2 (`driver.py:352-359`, `535`): forwarded `repo_root` into `_cell_wav_record(..., dry_run=True, repo_root=repo_root)`.

## Residual minor notes

- `N04` (`m1lib/driver.py:356`, `_cell_wav_record` `repo_root` forwarding) and `N08` (`m1lib/driver.py:1066`, `runtime.json` host key isolation from `report.json`) survived the synthetic fast pytest suite because tests use `dryrun.REPO` / 1 host; both properties are verified by `oracle.py`.
- Symlinked-`work` scratch sandboxes resolve `expected_msc` through the symlink while replacing `repo_root`, so full `test_T12` dry-run checks run directly against the real checkout rather than symlinked sandboxes.
- Pre-freeze `canary.py` defaults (`check_spec_sha256` hardcoded freeze commit hash and `pins.json` freeze hash) remain parameterized until the freeze commit is created.

## Deviations recorded

- `examples/dec05/m1-capture/m1lib/dryrun.py`: added `CANONICAL_REPO_ROOT = '/home/user/kcbs-drm'` and `_provenance_matches_canonical` (tested in `test_step5a_dryrun.py`) because `scripts/receive_drm_iq.py` (`salvage_msc_packets.py`) embeds the absolute checkout path of `msc.bin` into `rx/transport/provenance.json`. The binary `rx/transport/data_units.npz` and `rx/rf/msc.bin` files reproduce `dev_inputs.json` bit-for-bit across all five Dec-4 cells; `_provenance_matches_canonical` accepts `provenance.json` only after verifying JSON structure, exact `expected_msc` paths across every entry, and SHA-256 identity after canonical path substitution.
- `examples/dec05/m1-capture/m1lib/driver.py` (`timing/timing.json` vs `runtime.json`): timing-pass wall seconds are written to `runtime.json` (`timing_wall_s`) rather than `timing/timing.json`, so all non-`runtime.json` outputs satisfy 6.3 / T11 byte determinism.

## Spec issues for the freeze commit (non-blocking; specs untouched)

1. `6.9` / `dev_inputs.json` (`provenance.json` absolute-path portability): `rx/transport/provenance.json` stores `realpath` of `msc.bin`, so checkouts outside `/home/user/kcbs-drm` produce a path-shifted `provenance.json` while `data_units.npz` and `msc.bin` remain bit-identical. Proposed text: allow canonical-checkout substitution of the `msc.bin` prefix when checking `provenance.json` in `check_inputs`, or store paths relative to `rx/`.
2. `6.9` / `3.10` (check `C9` `solve_and_audit` cross-CPU incomplete-group ties): under pinned `numpy 1.26.4` / `scipy 1.13.1` on this VM (without AVX-512), `solve_and_audit` breaks ties differently on incomplete groups (`44406877` / `44406878`) entering the shared `EVS_dec_traced` state before `44406886`, giving `ks0_10_differences = 0` (`key_differences = [[44406372, [14]], [44407189, [14, 15]]]`) instead of `1` while `accept_set_differences = 0` (`506 = 506`) and replay `keys_6140.npz` reproduces all 552 rows of `dryrun_keys.csv` bit-for-bit.
3. `6.10` (`R4` / `R6` freeze commit hashes): at the freeze commit, pin `EXPECTED_SPEC_SHA256` and require `pins.json` to match git `HEAD`.
