# Stage 2, step 8c (LISTEN generator, phase kit and kit --pilot: trial list, Rule RE, SALT/RNG, B9/B10/B11/B12/B16/B17/B18, custody, Attempt 2): verification record (2026-12-08)

Status: accepted by fresh independent closure verifier (`60de131bebb432868fbc512863f1a9c9`) after initial independent
verifier (`e7720bb46fe597935283e2b3776f01f8`).
Files: `listen_session.py`, `m1lib/listen_kit.py`, `m1lib/listen_pins.py`, `m1lib/listen_select.py`,
`tests/test_listen_kit_trials.py`, `tests/test_listen_kit_custody.py`, `tests/test_listen_kit_build.py`.

| item | value |
|---|---|
| final closure verifier verdict | **accept** (`60de131bebb432868fbc512863f1a9c9`) |
| Unit 8c test suite (`test_listen_kit_*.py`) | 21 passed, 0 failed, 0 skipped (181.39 s closure verifier; 149.93 s self-run; includes cached real dev-stream pilot build) |
| Step 8a + 8b regression (`test_listen_select_*.py`, `test_listen_render_*.py`) | 278 passed, 0 failed, 0 skipped (103.82 s closure verifier; 75.87 s self-run) |
| `venv311` CLI check (`listen_session.py --help` / `kit --help`) | exit 0 |
| `venv311` B14 import closure (`LP.check_import_closure` with `listen_session` + `m1lib.listen_kit`) | `B14_CLOSURE_OK 19` |
| Initial verifier (`e7720bb46fe597935283e2b3776f01f8`) | reject (0 production/spec bugs; 40/47 mutants killed; 4 test-masking/coverage gaps `M08`, `M17`, `M22`/`M23`, `M45` + `M39` isolation + 3 minor polish items; `M26` equivalent) |
| Closure re-verifier (`60de131bebb432868fbc512863f1a9c9`) | **accept** (10/10 (100%) closure mutants killed: `CM01`-`CM10` covering `M08`, `M17`, `M22`, `M23`, `M39`, `M45` plus the 4 tightened guards; `/tmp/mut-step8c-closure` deleted cleanly; pure ASCII/LF/no-tabs/no-placeholders/zero `.wav`/`.flac`/`.zip` under `examples/dec05/m1-capture/`) |

## Findings closed between initial review and closure

- **Three defensive polish updates in `m1lib/listen_kit.py`:**
  - Removed unused `from datetime import datetime` import and dead `progs_by_idx` loop in `extract_attempt1_exclusions`.
  - Expanded `FORBIDDEN_CUSTODY_ARM_KEYS` (`'ref_sha256'`, `'sdev_sha256'`, `'s_dev_sha256'`) and `_FORBIDDEN_CUSTODY_RE` (`r'^(arm|clip|decode|g192|span|s|c|e|floor|ref).*sha256$'`) so hidden reference hashes in `custody.json` are refused as `B17`.
  - Tightened `check_b10_trial_list` to verify `len(s1) + len(s2) == len(trials)` and `len(vfs_ids) == 4 and len(vi_ids) == 6` alongside `not (vfs_ids & vi_ids)`.
- **Six mutant-exposure & isolation updates across Unit 8c tests (`60de131b` 10/10 killed):**
  - `tests/test_listen_kit_trials.py`: verified exact `rng_for('testsalt', 'validity')` `perm`-before-`pp` draw IDs across FC11 structures A-H (`M08` / `CM01`); replaced sitting-imbalanced same-sitting mutation with a sitting-balanced opposite-sitting `T-E` excerpt ID swap (`M17` / `CM02`); added `sitting=3` and duplicate `VF-S` B10 refusal checks (`CM07`, `CM08`); added direct `_pilot_order_ok` boundary checks and multi-seed retry (`att_k > 1`) verification (`M45` / `CM06`, `CM10`).
  - `tests/test_listen_kit_custody.py`: kept `listen-manifest.json` untracked until after Amendment 1 in cases #6 and #7 so `B16(d)` passes and `B16(c)` executes cleanly for `add_commit` before Amendment 1 (`M23` / `CM04`) and same-commit Amendment 1 + `custody.json` (`M22` / `CM03`); added `ref_sha256` refusal check in case #1 (`CM09`).
  - `tests/test_listen_kit_build.py`: planted `32767` at sample `100` inside the 640-sample fade-in so pre-dither `B5` is isolated from post-dither `B5` (`M39` / `CM05`).

## Spec issues for the freeze commit (none edited into `LISTEN-SESSION-SPEC.md` yet)

1. `LISTEN 9.6 step 9 / 9.7 / 10` (blocking: False): Attempt 2 uses `answers-<session>-attempt2.csv` (unless `<session>` already ends with `-attempt2`) so committed Attempt-1 `answers-<session>.csv` does not block Attempt 2 rebuilds while Attempt-2 answers still block Attempt-2 rebuilds.
2. `LISTEN 7.3 B16(c)` (blocking: False): `check_b16_kit_custody` checks both the initial commit adding `custody.json` (`--diff-filter=A`) and the latest commit touching `custody.json` strictly follow Amendment 1 (`c_hash != amendment_commit`), and enforces `custody['attempt'] == --attempt`.
