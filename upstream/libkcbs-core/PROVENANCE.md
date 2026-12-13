<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Provenance of libkcbs-core (agent B)

Status: reviewed and confirmed by the owner on 2026-12-13; verified by agent C (clean-room audit and black-box parity, 0 mismatches).

This is the implementer provenance file required by `../spec/HARNESS.md` section 5 and `../spec/README.md` section 4.

In session 1, specification review halted at section 3 ("Questions" Q1 to Q6) without guessing unspecified behavior. In session 2, after the spec side updated `upstream/spec/KCBS-ABI.md`, `upstream/spec/README.md`, and `upstream/spec/PROVENANCE.md` to commit `fc16e116864088d2bd551fa7c15c4143ce51fa76` (`fc16e11`) answering Q1 to Q6 (`Q1-A` through `Q6-A`), `libkcbs-core`, its batch harness (`HARNESS.md` section 1), and its test suites were implemented and verified.

## 1. Files read

All files read are strictly under `/home/antigravity/cleanroom-agent-b/upstream/spec/` and `/home/antigravity/cleanroom-agent-b/upstream/vectors/`. No files outside those two directories (and our own `upstream/libkcbs-core/`) were read, listed, searched, or opened.

### From `upstream/spec/`

- Commit `fc16e11` (`fc16e116864088d2bd551fa7c15c4143ce51fa76`):
  - `upstream/spec/README.md` (whole)
  - `upstream/spec/KCBS-ABI.md` (whole)
- Commit `4339b80`:
  - `upstream/spec/L1-FORMAT.md` (whole)
  - `upstream/spec/kcbs.h` (whole; copied verbatim to `upstream/libkcbs-core/include/kcbs.h`)
  - `upstream/spec/HARNESS.md` (whole)
  - `upstream/spec/KCBX.md` (whole)
  - `upstream/spec/KCBSD-CLI.md` (whole; session 1)
  - `upstream/spec/STATUS-JSON.md` (whole; session 1)
  - `upstream/spec/KCBS-RECEIVER.md` (whole; session 1)
  - `upstream/spec/EVS-PLUGIN.md` (whole; session 1)
  - `upstream/spec/PROVENANCE.md` (lines 1 to 2000; session 1)

### From `upstream/vectors/` (commit `4339b80`)

- `upstream/vectors/README.md` (whole)
- `upstream/vectors/gen_vectors.py` (whole)
- `upstream/vectors/l1/INDEX.json` (whole) and all 33 case files `S01`..`S33` (read/parsed via `tests/test_vectors.c`; directly inspected `S01`, `S02`, `S09`, `S12`, `S13`, `S16`, `S17`, `S18`, `S19`, `S21`, `S22`, `S24`, `S27`, `S29`, `S30`, `S32`, `S33`)
- `upstream/vectors/l1/sets/x3.json`, `x4.json`, `fuzz.json`, `pool.json` (read/parsed via `tests/test_vectors.c`; headers inspected in session 1)
- `upstream/vectors/detect/INDEX.json` (whole) and all 14 files `D01`..`D14` (read/parsed via `tests/test_vectors.c`; directly inspected `D01`, `D08`, `D09`, `D11`, `D12`, `D13`, `D14`)
- `upstream/vectors/words/INDEX.json` (whole) and all 5 files `W01`..`W05` (read/parsed via `tests/test_vectors.c`; directly inspected `W01`, `W02`, `W04`, `W05`)
- `upstream/vectors/recorded/INDEX.json` (read/parsed via `tests/test_vectors.c`)
- `upstream/vectors/kcbx/INDEX.json` (whole) and `upstream/vectors/kcbx/S01-source-ids.json` (whole)

## 2. Programs run

All commands were executed with working directory `/home/antigravity/cleanroom-agent-b`:

### Session 1
1. `ls -la /home/antigravity/cleanroom-agent-b/upstream/spec /home/antigravity/cleanroom-agent-b/upstream/vectors && which gcc clang g++ clang++ python3 make && gcc --version | head -n1 && clang --version | head -n1 && python3 --version`
2. `ls -la /home/antigravity/cleanroom-agent-b/upstream && ls /home/antigravity/cleanroom-agent-b/upstream/vectors/l1/sets`
3. `PYTHONDONTWRITEBYTECODE=1 python3 -I -B /home/antigravity/cleanroom-agent-b/upstream/vectors/gen_formats.py check && PYTHONDONTWRITEBYTECODE=1 python3 -I -B /home/antigravity/cleanroom-agent-b/upstream/vectors/gen_vectors.py check && ls /home/antigravity/cleanroom-agent-b/upstream/vectors/kcbx`

### Session 2
4. `ls -la /home/antigravity/cleanroom-agent-b /home/antigravity/cleanroom-agent-b/upstream /home/antigravity/cleanroom-agent-b/upstream/spec /home/antigravity/cleanroom-agent-b/upstream/vectors /home/antigravity/cleanroom-agent-b/upstream/libkcbs-core`
5. `ls -la /home/antigravity/cleanroom-agent-b/upstream/vectors/detect /home/antigravity/cleanroom-agent-b/upstream/vectors/words /home/antigravity/cleanroom-agent-b/upstream/vectors/l1 /home/antigravity/cleanroom-agent-b/upstream/vectors/l1/sets /home/antigravity/cleanroom-agent-b/upstream/vectors/recorded`
6. `which gcc clang g++ clang++ python3 make && gcc --version | head -n1 && clang --version | head -n1 && python3 --version`
7. `PYTHONDONTWRITEBYTECODE=1 python3 -I -B /home/antigravity/cleanroom-agent-b/upstream/vectors/gen_formats.py check && PYTHONDONTWRITEBYTECODE=1 python3 -I -B /home/antigravity/cleanroom-agent-b/upstream/vectors/gen_vectors.py check`
8. `mkdir -p /home/antigravity/cleanroom-agent-b/upstream/libkcbs-core/include /home/antigravity/cleanroom-agent-b/upstream/libkcbs-core/src /home/antigravity/cleanroom-agent-b/upstream/libkcbs-core/harness /home/antigravity/cleanroom-agent-b/upstream/libkcbs-core/tests && cp /home/antigravity/cleanroom-agent-b/upstream/spec/kcbs.h /home/antigravity/cleanroom-agent-b/upstream/libkcbs-core/include/kcbs.h`
9. Direct C99 and C++11 header compilation checks into `/tmp/kcbs-build-check` (`gcc -std=c99 -Wall -Wextra -pedantic -Werror`, `clang -std=c99 -Wall -Wextra -pedantic -Werror`, `g++ -std=c++11 -Wall -Wextra -pedantic -Werror`, `clang++ -std=c++11 -Wall -Wextra -pedantic -Werror`) and `nm` global-state verification.
10. `PYTHONDONTWRITEBYTECODE=1 python3 -I -B /home/antigravity/cleanroom-agent-b/upstream/vectors/gen_vectors.py inputs {x3,x4,fuzz,pool} /tmp/kcbs-sets-inputs/{x3,x4,fuzz,pool}`
11. `make -C /home/antigravity/cleanroom-agent-b/upstream/libkcbs-core BUILD_DIR=/tmp/kcbs-build-gcc VEC_TMP=/tmp/kcbs-vec-tmp SETS_DIR=/tmp/kcbs-sets-inputs CC=gcc CXX=g++ check-abi check-cpp check-san check-sets`
12. `make -C /home/antigravity/cleanroom-agent-b/upstream/libkcbs-core BUILD_DIR=/tmp/kcbs-build-clang VEC_TMP=/tmp/kcbs-vec-tmp SETS_DIR=/tmp/kcbs-sets-inputs CC=clang CXX=clang++ check-abi check-cpp check-sets`
13. `make -C /home/antigravity/cleanroom-agent-b/upstream/libkcbs-core BUILD_DIR=/tmp/kcbs-build-san VEC_TMP=/tmp/kcbs-vec-san SETS_DIR=/tmp/kcbs-sets-inputs CC=gcc CFLAGS="-std=c99 -Wall -Wextra -pedantic -Werror -fsanitize=address,undefined -fno-omit-frame-pointer -O1 -g" check-abi check-sets`
14. `diff -u /home/antigravity/cleanroom-agent-b/upstream/spec/kcbs.h /home/antigravity/cleanroom-agent-b/upstream/libkcbs-core/include/kcbs.h` and `find /home/antigravity/cleanroom-agent-b/upstream -maxdepth 4 \( -name '__pycache__' -o -name '*.pyc' -o -name '*.o' -o -name '*.a' \)`

## 3. Questions

All questions Q1 to Q6 from session 1 were answered in spec commit `fc16e116864088d2bd551fa7c15c4143ce51fa76` (`fc16e11`, updating `upstream/spec/KCBS-ABI.md`, `upstream/spec/README.md`, and `upstream/spec/PROVENANCE.md`). No new ambiguities or inconsistencies were encountered during implementation.

### Q1. Fixed memory in `kcbs_open()` (`max_held_groups > 0`) vs. unbounded unpolled events and deferred assembly

- **Spec references:** `KCBS-ABI.md` section 1 ("Platform model"), section 2 ("Opening a context"), section 4.6, section 4.7, section 4.8, section 7.2 ("Order"), section 11 ("Return values").
- **Exact question:** When `max_held_groups > 0`, what is the required event-queue capacity / polling contract, and what must happen if a mutating call (`kcbs_push_*`, `kcbs_finalize_through`, `kcbs_flush`) occurs while unpolled events or finalized-but-unpolled groups remain (does the spec require a fixed pre-allocated event queue size and an error return such as `KCBS_E_LIMIT`/`KCBS_E_STATE`, a rule requiring the host to drain `kcbs_poll()` before pushing/finalizing, or may the event queue grow dynamically)?
- **Answer / spec revision:** Answered in commit `fc16e11` (`Q1-A`, `KCBS-ABI.md` sections 1, 7.2, 11; `README.md` section 5). With `max_held_groups > 0`, `kcbs_open()` pre-allocates fixed space for `max_held_groups` held groups, per-coordinate `max_sources`-bit bitsets, and worst-case pending output of one call (`max_held_groups + 2` finalized groups, 1 `KCBS_EV_EPOCH` event, 12 `KCBS_EV_LATE` events); the host must drain `kcbs_poll()` until `KCBS_OK` before calling `kcbs_push_msc()`, `kcbs_push_unit()`, `kcbs_finalize_through()`, or `kcbs_flush()`, and calling any of those four while unpolled events remain returns `KCBS_E_STATE` and changes nothing (`kcbs_end_source()`, `kcbs_poll()`, `kcbs_get_stats()`, `kcbs_get_source_stats()`, `kcbs_close()` remain allowed). With `max_held_groups == 0`, queues grow dynamically and allocation failure returns `KCBS_E_NOMEM` without changing state.

### Q2. Fixed memory (`max_held_groups > 0`) vs. `n_sources` and `units_contributed` across `kcbs_end_source()` and slot reuse

- **Spec references:** `KCBS-ABI.md` section 1, section 3.1 ("Metadata"), section 7.1 ("Event types"), section 8 ("Counters").
- **Exact question:**
  1. When `max_held_groups > 0` and more than `max_sources` distinct `source_id`s contribute pooled packets to one held coordinate via `kcbs_end_source()` and slot reuse, how should `n_sources` be tracked in fixed memory (e.g., only over currently slotted sources, up to some fixed limit, or is dynamic allocation permitted for contributor sets)?
  2. If source `S` contributes a pooled packet to held coordinate `(c, p)`, ends, has its slot reused by another source (forgetting `S`'s counters), and later `S` opens a slot again before `(c, p)` becomes final, does `S`'s new slot increment `units_contributed` when `(c, p)` emits `KCBS_EV_UNIT`?
- **Answer / spec revision:** Answered in commit `fc16e11` (`Q2-A`, `KCBS-ABI.md` sections 3.1, 7.1, 8; `README.md` section 5). Each held (and finalized unpolled) coordinate tracks a `max_sources`-bit bitset plus a `departed_sources` counter; when a source slot is reused by a different `source_id`, that slot's bit is cleared on every held and not-yet-polled finalized coordinate where it was set and `departed_sources` increments by 1. At emission, `n_sources` is popcount(bitset) + `departed_sources` (a reopened `source_id` after slot reuse starts a new source lifetime), and only source slots whose bit is still set increment `units_contributed` when `kcbs_poll()` emits `KCBS_EV_UNIT`.

### Q3. Behaviour of `KCBS_META_SEQ_NOT_FRAME_ACCURATE` (flag bit 2) when mixed within a Rule-B window

- **Spec references:** `KCBS-ABI.md` section 3.3 ("Source flags"), `L1-FORMAT.md` sections 5.4 and 6.5.
- **Exact question:** If bit 2 (`KCBS_META_SEQ_NOT_FRAME_ACCURATE`) is set on `r0` or `r1` and clear on `r2` in a consecutive intact `(0, 1, 2)` sequence `(r0, r1, r2)`, is the entire Rule-B window suppressed (assigning none of `r0`, `r1`, `r2` via Rule B and not marking `counter(r0)` as a baseline group), or does Rule B still apply to the remaining records and mark `counter(r0)` as a baseline group?
- **Answer / spec revision:** Answered in commit `fc16e11` (`Q3-A`, `KCBS-ABI.md` section 3.3; `README.md` section 5). Window-wide suppression: Rule B does not apply to any three-record window `(r0, r1, r2)` in which any of `r0`, `r1`, or `r2` has bit 2 set (Rule B assigns none of the three records and does not mark `counter(r0)` as a baseline group; Rules A and C still apply).

### Q4. Rule B matching an already-closed counter (`baseline_groups`, `missing_baseline`, `extra_groups`)

- **Spec references:** `L1-FORMAT.md` section 6.5 ("Groups"), `KCBS-ABI.md` sections 5.1 ("What is late"), 7.1 ("Event types"), and 8 ("Counters").
- **Exact question:** When a Rule-B window matches a counter `c` that is already closed (final or closed without being held), is the baseline designation ignored (leaving `baseline_groups`, `missing_baseline`, and `extra_groups` unchanged), or does `baseline_groups` (and `missing_baseline` / `extra_groups`) change?
- **Answer / spec revision:** Answered in commit `fc16e11` (`Q4-A`, `KCBS-ABI.md` section 5.1; `README.md` section 5). Rule B marks a counter as a baseline group only when that counter is not closed at the time of the offer; when a Rule-B window matches an already-closed counter, its packets are offered as late and `baseline_groups`, `extra_groups`, and `missing_baseline` remain unchanged.

### Q5. Timing of updates to finality-dependent L1 counters (`kcbs_stats` and `units_contributed`) relative to `kcbs_poll()`

- **Spec references:** `KCBS-ABI.md` section 1 ("Platform model"), section 6 ("Parity with the batch rules"), section 8 ("Counters"), `L1-FORMAT.md` section 11.
- **Exact question:** Should `kcbs_stats` finality counters (`units`, `packet_rows`, `conflicts`, `reassembly_failures`, `complete_groups`, `baseline_groups`, `extra_groups`, `missing_baseline`, `words_*`) and `kcbs_source_stats.units_contributed` update when the group becomes final (before `kcbs_poll()`), or only as `kcbs_poll()` assembles and emits the corresponding events?
- **Answer / spec revision:** Answered in commit `fc16e11` (`Q5-A`, `KCBS-ABI.md` sections 1 and 8; `README.md` section 5). `groups_held`, `groups_final`, `groups_final_by_limit`, `epochs`, `horizon`, `horizon_set`, `counters_confirmed`, `packets_*`, `late_*`, `records_*`, `rejected_*`, and `seq_*` update during `kcbs_push_*()`, `kcbs_finalize_through()`, and `kcbs_flush()`; assembly-derived finality counters (`units`, `packet_rows`, `conflicts`, `reassembly_failures`, `complete_groups`, `baseline_groups`, `extra_groups`, `missing_baseline`, `words_*`, and per-source `units_contributed`) update only as `kcbs_poll()` assembles and emits each finalized group.

### Q6. Minor edge cases in `kcbs_push_*`, `kcbs_finalize_through`, `kcbs_open`, and `kcbs_poll`

- **Spec references:** `KCBS-ABI.md` sections 2, 3.1, 3.2, 4.5, 4.7, 7, 11, and `kcbs.h`.
- **Exact questions:**
  1. On the `resync_backward`-th consecutive backward record, does `seq_backward` also increment for that N-th record?
  2. Should non-zero `meta->reserved0`/`reserved1` return `KCBS_E_UNSUPPORTED`, and do non-standard `meta->robustness` values pass through unchanged?
  3. Does `kcbs_finalize_through(ctx, c)` still record `F = c` (subject to monotonicity and after-call forget check) when no held groups exist at or before `c`?
  4. What is the precedence between multiple error conditions in `kcbs_open()`, `kcbs_push_*()`, etc.?
- **Answer / spec revision:** Answered in commit `fc16e11` (`Q6-A`, `KCBS-ABI.md` sections 3.1, 3.2, 4.5, 11; `README.md` section 5):
  1. Yes: the N-th backward record increments `seq_backward` by 1 as well as `seq_resyncs` by 1 and `records_read` by 1.
  2. Yes: non-zero `meta->reserved0` or `meta->reserved1` returns `KCBS_E_UNSUPPORTED` and changes nothing; `meta->robustness` passes through unchanged without error.
  3. Yes: any call not ignored by monotonicity updates `F = c` even when no held group exists at or before `c`, then runs the after-call forget check.
  4. Exact 6-step precedence specified in `KCBS-ABI.md` section 11 (1: NULL `ctx`/`cfg`/`out` -> `KCBS_E_ARG`; 2: `KCBS_E_STATE` on valid `ctx`; 3: other NULL pointer arguments -> `KCBS_E_ARG`; 4: unsupported ABI/`kcbs_config.struct_size` below v1/flags/finality/reserved fields -> `KCBS_E_UNSUPPORTED`; 5: value/range errors -> `KCBS_E_ARG`; 6: `KCBS_E_LIMIT` / `KCBS_E_NOMEM`).

## 4. Accidental exposures

none

## 5. Results

- Vector self-checks (`upstream/vectors/`):
  - `gen_formats.py check`: passed (`words` 5, `g192` 11, `mime` 11, `detect` 14, `kcbx` 29; 0 differ, 0 missing, 0 extra).
  - `gen_vectors.py check`: passed (33 `l1/` cases, `x3` 33 runs, `x4` 79 runs, `fuzz` 300 runs, `pool` 300 runs, `l1/INDEX.json` 37 entries; 0 differ, 0 missing, 0 extra).
- `libkcbs-core` test results (verified with `gcc -std=c99 -Wall -Wextra -pedantic -Werror`, `clang -std=c99 -Wall -Wextra -pedantic -Werror`, `g++ -std=c++11 -Wall -Wextra -pedantic -Werror`, `clang++ -std=c++11 -Wall -Wextra -pedantic -Werror`, and `gcc -fsanitize=address,undefined` with 0 warnings and 0 errors):
  - `detect/` (`D01`..`D14`): 14 passed, 0 failed.
  - `words/` (`W01`..`W05`): 5 passed, 0 failed.
  - `l1/` (`S01`..`S33`, via `kcbs_harness` through `libkcbs-core` in `KCBS_FINAL_AT_FLUSH` mode): 33 passed, 0 failed.
  - `l1/sets/` (`x3`, `x4`, `fuzz`, `pool`, via `kcbs_harness` on inputs generated with `gen_vectors.py inputs`):
    - `x3`: 33 passed, 0 failed, 0 changed inputs.
    - `x4`: 79 passed, 0 failed, 0 changed inputs.
    - `fuzz`: 300 passed, 0 failed, 0 changed inputs.
    - `pool`: 300 passed, 0 failed, 0 changed inputs.
  - `recorded/` (`R01`..`R07`): 7 skipped (bundled dumps absent per `HARNESS.md` section 4.3).
  - Total vectors: 764 passed, 0 failed, 7 skipped, 0 changed inputs.
  - Live ABI v1 test suite (`tests/test_abi.c`, covering `KCBS-ABI.md` sections 2–11, invariants 1–3, `Q1`–`Q6`, wraparound, epochs, old band, tombstones, slot reuse, `kcbs_push_unit`, and stress conservation): 16 passed, 0 failed.
  - C++11 header check (`include/kcbs.h` + `tests/test_cpp11.cpp`): passed with both `g++` and `clang++`.
- Code commit: working tree under `/home/antigravity/cleanroom-agent-b/upstream/libkcbs-core/` (no commit created by agent B).
