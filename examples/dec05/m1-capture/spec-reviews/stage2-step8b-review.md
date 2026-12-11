# Stage 2, step 8b (LISTEN generator, phase render: arms, solver scheduling, EVS C decoder, audio LR1/fades/dither, pins and closure): verification record (2026-12-08)

Status: accepted by a fresh independent closure verifier (`0fc9ee4483bbff21f268b7355f422a59`) after targeted fix and
test-only closure rounds (`222d619c7cdfa3a4feebea58f14481ad`, `343d5fc99b9d229fb9996bf3c62d59dc`,
`c82428e5d2d1db2df62237e34bfec7ee`, `0fc9ee4483bbff21f268b7355f422a59`).
Files: `listen_session.py`, `m1lib/listen_audio.py`, `m1lib/listen_panel.py`, `m1lib/listen_pins.py`,
`m1lib/listen_render.py`, `tests/test_listen_render_pins.py`, `tests/test_listen_render_audio.py`,
`tests/test_listen_render_panel.py`, `tests/test_listen_render_arms.py`.

| item | value |
|---|---|
| final closure verifier verdict | **accept** (`0fc9ee4483bbff21f268b7355f422a59`) |
| Unit 8b test suite | 32 passed, 0 failed, 0 skipped (53.83 s final verifier; 54.20 s self-run; 20 pins + 3 audio + 3 panel + 6 arms) |
| Isolated `test_UT16` (`receiver_m8` import isolation) | 1 passed, 5 deselected (35.31 s final verifier; 37.02 s self-run) |
| Batch B regression (`test_listen_select_*.py` + `test_step3_*.py`) | 358 passed, 1 skipped (`c82428e5`, 97.53 s; skip is Dec-4 `work/reflabel/keyed` absence); Step 8a alone 246 passed (`0fc9ee44`, 27.86 s) |
| `venv311` CLI check (`listen_session.py --help` / `select --help` / `render --help`) | exit 0 |
| First verifier (`222d619c7cdfa3a4feebea58f14481ad`) | accept_with_changes (4 major, 5 minor findings; 31 planted / 20 killed / 11 survived) |
| First fresh re-verifier (`343d5fc99b9d229fb9996bf3c62d59dc`) | accept_with_changes (0 production defects; 10/11 prior + 13/14 new killed; 4 test-only gaps in `test_listen_render_arms.py`) |
| Second test-only re-verifier (`c82428e5d2d1db2df62237e34bfec7ee`) | accept_with_changes (0 production defects; 16/20 killed; 2 test gaps `M20-b`, `MUT-17` + shadowed `MUT-12` + info `MUT-19`) |
| Final closure verifier (`0fc9ee4483bbff21f268b7355f422a59`) | **accept** (0 production defects; unchanged SHA-256 across all 5 production files; **7/7 (100%)** closure mutants killed) |

Final closure summary (`0fc9ee44`): All Unit 8b tests (`32 passed` across `test_listen_render_{pins,audio,panel,arms}.py`),
isolated `-k test_UT16` (`1 passed`), Step 8a (`246 passed`), and `work/venv311/bin/python listen_session.py --help`
pass with exit 0. Production file hashes are bit-exact unchanged relative to the prior review round. All 9 files are pure
ASCII, zero tabs, zero placeholder comment markers, LF line endings with trailing LF, and zero tracked audio/binaries under
`examples/dec05/`. All 7 targeted closure mutants (`M20-b`, `MUT-17`, `MUT-12`, `M20-a`, `M20-c`, `N12`, `N05`) were
killed in `/tmp/mut-step8b-final`.

## Findings closed across verification rounds

- **Initial verifier (`222d619c`) 4 major + 5 minor production/test fixes:**
  - `m1lib/listen_pins.py`: `_SITECUSTOMIZE_CODE` stderr error logging and self-skip; parameterized `verify_closure_dir(..., min_reports=...)` (`min_reports=4` in `run_solver_chain`, `1` in `schedule_s_and_c`/`render_arm_e`); added `B16Status`, `check_b16_start`, and `check_b16_render_log`.
  - `listen_session.py`: wired `LP.check_b16_start`, `b16.message` output, `LP.check_b16_render_log`, and defensive `WrapperRefusal` handling on `measure(p1, inputs)`.
  - `m1lib/listen_audio.py`: enforced `LR1_PEAK_CAP` (32000) in `apply_lr1` even when `n_act == 0`; hardened `_assert_canonical_header` RIFF size, byteRate, and blockAlign checks.
  - `m1lib/listen_render.py`: converted `WrapperRefusal -> contract.Refusal` in `_schedule_in_process`; normalized `check_b7_b8_window` `M8LO` refusal reason strings, S1 kept-count check, and B8 converse check; enforced `est_dir` precedence over CWD in `assemble_e_pcm`; synced `_ensure_sys_paths` before `ThreadPoolExecutor` in `make_measure_hook`.
- **First re-verifier (`343d5fc9`) 4 test-only gaps closed in `tests/test_listen_render_arms.py`:**
  - Added B6 `units held phases` vs CSV `admitted`-bit test (`Negative B6 check 2`, killing `M20-c`).
  - Added CWD decoy test confirming `assemble_e_pcm` prioritizes `est_dir` (`N12` killed).
  - Added end-to-end CLI Amendment 1 / B16 integration check (`night_a1`, killing `N05` and `M20-a`).
  - Isolated `receiver_m8` imports so `pytest -k test_UT16` runs standalone cleanly.
- **Second re-verifier (`c82428e5`) residual test gaps closed before final closure (`0fc9ee44` 7/7 killed):**
  - `M20-b`: replaced constant `utc_now` in `night_a1` invalid-timestamp run (`rc_a1_bad`) with two-programme sequence `iter(['2026-12-08T19:00:00Z', '2026-12-08T18:00:00Z'])` and added `assert len(rlog_a1) == 2` on `rc_a1_ok` (`tests/test_listen_render_arms.py`).
  - `MUT-17`: added Failure 5 (`r_same_lm`) in `test_B16_amendment_order_and_ancestry` committing Amendment 1 and `listen-manifest.json` together in the same commit (`lm_sha == amend_sha`, `tests/test_listen_render_pins.py`).
  - `MUT-12`: updated `rows_bad_ex` to clear `keep_bad_ex[0] = False` and assert `'EXACT'` in `B7` detail (`tests/test_listen_render_arms.py`), isolating `n_exact != 15` (`listen_render.py:530`).

## Informational notes

- `MUT-19` (`listen_session.py:139-143`): raw `WrapperRefusal` fallback catch inside `run_select` is defensive against custom injected `measure` callables; the real `make_measure_hook` -> `_schedule_in_process` path wraps `WrapperRefusal` into `contract.Refusal` (verified by `MUT-05`, killed).

## Spec issues for the freeze commit (none edited into `LISTEN-SESSION-SPEC.md` yet)

1. `LISTEN 7.3 B16 / render_log.json` (blocking: False): `check_b16_start` enforces `lm_sha != amend_sha` (so `listen-manifest.json` must be committed strictly after Amendment 1, never in the same commit) and `make_measure_hook` records one ISO-8601 UTC timestamp per rendered programme in `render_log.json` for `check_b16_render_log`. Document the per-programme `render_log.json` schema and strict strictly-later-commit requirement in the freeze text.
2. `LISTEN 7.3 B7 (M8LO group slots)` (blocking: False): `check_b7_b8_window` checks `n_exact != 15` before the `M8LO` zero-fill/zero-solved check and requires all 15 exact slots kept (`n_kept == 15`). Confirm this ordering in the freeze spec text.
