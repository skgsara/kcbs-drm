# Stage 2, Freeze Path Milestone F1 (`update_pins.py`, contract C-3 single-source pin & manifest script): verification record (2026-12-09)

Status: **accept** by fresh independent closure re-verifier (`6111203d5580ba820d2c28d22bd0b4d4`) after Round 1 initial audit (`def333d2cc18b6a7762e97118c074649`).
Milestone F1 files (strictly additive pre-freeze deliverable; zero existing files modified): `examples/dec05/m1-capture/update_pins.py`, `examples/dec05/m1-capture/tests/test_update_pins.py`, `examples/dec05/m1-capture/spec-reviews/stage2-pin-script-review.md`.

| item | value |
|---|---|
| final closure re-verifier verdict | **accept** (`6111203d5580ba820d2c28d22bd0b4d4`) |
| `update_pins.py` test suite (`tests/test_update_pins.py`, `venv313`) | `51 passed, 0 failed, 0 skipped` (`85.44 s` self-run; `82.52 s` Round 2 re-verifier) |
| `venv311` CLI verification (`update_pins.py --check`) | exit `0` (`UPDATE_PINS_CHECK_OK targets=11 pin_wrapper=False files=50 evs_c=406`); `--help` exit `0` |
| `venv313` CLI verification (`update_pins.py --check`) | exit `0` (`UPDATE_PINS_CHECK_OK targets=11 pin_wrapper=False files=50 evs_c=406`) |
| `venv311` B14 import closure (`listen_session` + `LP.check_import_closure`) | `B14_CLOSURE_OK count=20` (`update_pins.py` stdlib-only, excluded from closure and `GENERATOR_OWN_FILES`) |
| Pre-freeze repo parity on disk (`targets=11`) | Byte-exact match across `ANALYSIS-SPEC.md` 6.5, `ROLE1-TRUTH-SPEC.md` 3.12, `LISTEN-SESSION-SPEC.md` 3.1/3.2/3.5, `analysis/pins.json`, `listen/pins.json`, `evs-c-tree.csv`, `role1_audit.py`, `m1lib/canary.py`, and all 3 `MANIFEST.json` files |
| Hygiene & workspace cleanliness | Pure ASCII, LF-only, zero tabs, zero placeholder markers, `LP.check_no_tracked_audio` OK, zero `/tmp/mut-pins*` leftovers |

## Two-round independent verification and mutation closure history

- **Round 1 initial audit (`def333d2cc18b6a7762e97118c074649`, reject):**
  - Audited `update_pins.py` and `test_update_pins.py` against `ANALYSIS-SPEC.md` 6.5, `ROLE1-TRUTH-SPEC.md` 3.12, `LISTEN-SESSION-SPEC.md` 3.1/3.2/3.5, `role1_audit.py`, `m1lib/canary.py`, `m1lib/listen_pins.py`, `analysis/pins.json`, `listen/pins.json`, `listen/evs-c-tree.csv`, and all three `MANIFEST.json` files. Reported `0` blockers.
  - Executed `32` single-point mutants in isolated `/tmp/mut-pins` (`27` killed, `4` non-equivalent/test-gap survivors `M05`/`M06`/`M13`/`M15`, `1` semantically equivalent `M32` where `head` is independently validated in `render_listen_pins_json` and `refresh_manifest_doc`).
  - Identified `2` majors and `4` minors:
    1. `[Major, M13]` `test_traced_mode_mix_and_evs_c_tree_updates_propagate` checked `lp_doc['evs_c_tree']['file_count'] == 407` without asserting `'listing: 407 files (*.c and *.h)'` and the new `tree_sha256` in `LISTEN-SESSION-SPEC.md` prose.
    2. `[Major]` Null JSON sub-objects (`"hard_pins": null`, `"pins": null`, `"files": null`) raised unhandled `TypeError` instead of `PinError` -> `PIN_ERROR:` exit `1` in `_infer_pin_wrapper` and `refresh_manifest_doc`.
    3. `[Minor, M05/M06/M15]` Missing non-64-hex test case and missing `write_all` rejection assertions on malformed/reordered inputs.
    4. `[Minor]` `ANALYSIS-SPEC.md` 6.5 `verified YYYY-MM-DD` date could drift from `analysis/pins.json` `verified_utc` when `--date` was omitted.
    5. `[Minor]` `render_listen_pins_json` kept non-canonical `not_yet_pinned.reason` text when `pin_wrapper=False`.
    6. `[Minor]` `test_invalid_cli_flags_fail_cleanly` checked `returncode != 0` rather than exact exit codes (`1` vs `2`) and `'PIN_ERROR:'` on stderr.
- **Round 1 fixes applied before Round 2:**
  - Enforced dict/list `isinstance` guards raising `PinError` in `refresh_manifest_doc` and `_infer_pin_wrapper`.
  - Synced `ANALYSIS-SPEC.md` 6.5 `verified YYYY-MM-DD` to `ap_new_doc['verified_utc']` inside `build_target_plan` even when `--date` is omitted.
  - Normalized `not_yet_pinned = dict(DEFAULT_NOT_YET_PINNED)` unconditionally in `render_listen_pins_json` when `pin_wrapper=False`.
  - Expanded `test_update_pins.py` from `38` to `51` tests covering `'listing: 407 files (*.c and *.h)'` + `tree_sha256` prose verification, `non_64_hex_analysis`, `analysis_row_reorder`, `analysis_date_drift`, `null_hard_pins_json`, `null_listen_pins_json`, `null_manifest_files`, `test_write_all_rejects_structural_corruption` (6 vectors), `test_prefreeze_not_yet_pinned_tamper_caught_and_normalized`, and exact CLI exit code + `'PIN_ERROR:'` stderr checks.
- **Round 2 closure re-verification (`6111203d5580ba820d2c28d22bd0b4d4`, VERDICT: accept):**
  - Note: An earlier closure attempt (`229c271fdec8ea24350ecf64f52a8ada`) stopped mid-run with an executor model error (`not_found`), had its temporary artifacts cleaned cleanly, and was replaced by fresh re-verifier `6111203d5580ba820d2c28d22bd0b4d4`.
  - Audited all Round 1 fixes (`0` blockers, `0` majors, `0` minors), confirmed `51 passed in 82.52 s`, confirmed `UPDATE_PINS_CHECK_OK` (`venv311`), `B14_CLOSURE_OK count=20`, hygiene clean, and killed `13 / 13` targeted closure mutants (`M05`, `M06`, `M13`, `M15`, `C05`-`C12`) in isolated `/tmp/mut-pins-closure` (removed after run).

## Scope boundary & Milestone F2 notes

- Strictly zero existing files were altered in Milestone F1 so committed pre-freeze test suites (`test_step3_wrapper.py`, `test_listen_render_pins.py`, `test_role1_audit.py`) remain green on disk.
- Running `update_pins.py --write --pin-wrapper` belongs to Milestone F2 (freeze commit prep), alongside updating pre-freeze count assertions in `tests/test_step3_wrapper.py` (L755-760) and `tests/test_listen_render_pins.py` (`len(doc['pins']) == 43`).
