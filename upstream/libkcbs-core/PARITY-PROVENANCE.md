<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Parity provenance of libkcbs-core (agent C)

Verdict: accepted.

This file records the independent clean-room audit, application binary interface (ABI) v1 checks, and black-box oracle differential parity checks on `upstream/libkcbs-core/` against `upstream/spec/` at commit `fc16e116864088d2bd551fa7c15c4143ce51fa76` (`fc16e11`) and `upstream/vectors/` at commit `4339b80`.

## Clean-room and PROVENANCE.md audit

- `upstream/libkcbs-core/PROVENANCE.md` contains all five sections required by `upstream/spec/HARNESS.md` section 5: `Files read`, `Programs run`, `Questions`, `Accidental exposures`, and `Results`.
- Its `Files read` section lists only files inside `upstream/spec/` (commits `4339b80` and `fc16e11`) and `upstream/vectors/` (commit `4339b80`).
- Its `Questions` section records spec revision `fc16e116864088d2bd551fa7c15c4143ce51fa76` (`fc16e11`) and answers `Q1-A` through `Q6-A` for questions `Q1` to `Q6`, with no unanswered questions.
- Its `Accidental exposures` section states `none`.
- `upstream/libkcbs-core/README.md` states `Status: WIP (unreviewed)` from agent B prior to this review and documents only the clean-room layout and build targets.
- `git diff --exit-code fc16e116864088d2bd551fa7c15c4143ce51fa76 HEAD -- upstream/spec upstream/vectors` exited `0`.
- `git diff --exit-code 4339b80 HEAD -- upstream/spec/kcbs.h upstream/spec/L1-FORMAT.md upstream/vectors` exited `0`.
- `git status --short -- upstream/spec upstream/vectors` printed no untracked or modified files, and `find upstream -name '__pycache__'` returned empty.
- `PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -I -B upstream/vectors/gen_formats.py check` exited `0` (5 words, 11 G.192, 11 Multipurpose Internet Mail Extensions (MIME), 14 detect, 29 KCBX vectors; 0 differences).
- `PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -I -B upstream/vectors/gen_vectors.py check` exited `0` (33 cases, 4 sets of 712 total runs, 37 entries in `l1/INDEX.json`; 0 differences).

## Software Package Data Exchange (SPDX), header, and platform-model audit

- Every file under `upstream/libkcbs-core/` starts with `SPDX-License-Identifier: GPL-2.0-or-later` (`include/kcbs.h`, `Makefile`, `PROVENANCE.md`, `README.md`, `src/kcbs_crc.c`, `src/kcbs_ctx.c`, `src/kcbs_internal.h`, `src/kcbs_pool.c`, `harness/kcbs_harness.c`, `harness/sha256.c`, `harness/sha256.h`, `tests/test_abi.c`, `tests/test_cpp11.cpp`, `tests/test_vectors.c`, and this file).
- `cmp -s upstream/spec/kcbs.h upstream/libkcbs-core/include/kcbs.h` exited `0`; both files have Secure Hash Algorithm, 256 bits (SHA-256) digest `6d34d63819e9b3bf80012db492697265e05813933026158f07d32db5d9e324dc`.
- No object files, archives, compiled binaries, `.pyc` files, or `__pycache__` directories exist under `upstream/libkcbs-core/`.
- Source audit of `upstream/libkcbs-core/src/` shows plain C99 with only standard headers `<stddef.h>`, `<stdint.h>`, `<stdlib.h>`, and `<string.h>`. There are no threads, atomics, signals, dynamic loading, file input/output, sockets, clocks, or host callbacks (`KCBS-ABI.md` section 1).
- Running `nm` on `kcbs_crc.o`, `kcbs_pool.o`, and `kcbs_ctx.o` in both GNU Compiler Collection (GCC) and Clang builds showed zero `B`, `b`, `D`, `d`, or `C` symbols. The library has no mutable global or static state.
- Fixed memory after `kcbs_open()` for `max_held_groups > 0` holds by inspection (`kcbs_ctx.c` pre-allocates `max_held_groups + 2` groups, per-coordinate contributor bitsets, `max_held_groups + 15` event queue items, and tombstone tables once) and was confirmed at run time with link-time `malloc`/`calloc`/`realloc`/`free` interposition (`0` allocations and `0` frees across pushes, `kcbs_finalize_through()`, `kcbs_flush()`, `kcbs_end_source()`, and `kcbs_poll()`).
- Rollback on `KCBS_E_NOMEM` for `max_held_groups == 0` holds by inspection (`kcbs_reserve_for_push()` and `kcbs_reserve_for_finalize()` perform all growth before mutating state) and was confirmed by allocation-failure injection tests.
- All counter and sequence comparisons in `src/` use unsigned 32-bit modular arithmetic without signed conversion (`KCBS-ABI.md` section 3.4).
- Per `upstream/spec/README.md` section 5.1 item 1 and `upstream/spec/L1-FORMAT.md` section 8, unit-level merge (`scripts/merge_transports.py`, `scripts/group_store.py`) has no ABI v1 API, report fields, or counters in `libkcbs-core`.

## Compiler, C++11, and sanitizer checks

Toolchains used in verification:
- `gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`
- `Ubuntu clang version 18.1.3 (1ubuntu1)`
- `g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`
- `Python 3.12.3` (`/usr/bin/python3`)

All builds ran outside the repository under `/tmp/agent-c-verify/`:
- `gcc -std=c99 -Wall -Wextra -pedantic -Werror -O2`: built library, `kcbs_harness`, `test_abi`, `test_vectors` with 0 warnings and 0 errors (`/tmp/agent-c-verify/build-gcc`).
- `clang -std=c99 -Wall -Wextra -pedantic -Werror -O2`: built library, `kcbs_harness`, `test_abi`, `test_vectors` with 0 warnings and 0 errors (`/tmp/agent-c-verify/build-clang`).
- `g++ -std=c++11 -Wall -Wextra -pedantic -Werror` and `clang++ -std=c++11 -Wall -Wextra -pedantic -Werror`: compiled `upstream/libkcbs-core/include/kcbs.h` alone, `tests/test_cpp11.cpp`, and `kcbs.h` together with `upstream/spec/kcbx.h` and `upstream/spec/kcbs_evs.h` with 0 warnings and 0 errors.
- AddressSanitizer (ASan) and UndefinedBehaviorSanitizer (UBSan) build (`gcc -std=c99 -Wall -Wextra -pedantic -Werror -fsanitize=address,undefined -fno-omit-frame-pointer -O1 -g` and matching `g++` flags for `test_cpp11`): built and ran `test_abi`, `test_cpp11`, `test_vectors` (including all 4 generated sets), `check-san`, and `/tmp/agent-c-verify/test_abi_parity.c` with 0 sanitizer findings.

## Files read

- Permitted docs: `docs/next-session-readability-2026-12-11.md`.
- `upstream/libkcbs-core/`: `Makefile`, `PROVENANCE.md`, `README.md`, `include/kcbs.h`, `src/kcbs_internal.h`, `src/kcbs_crc.c`, `src/kcbs_pool.c`, `src/kcbs_ctx.c`, `harness/kcbs_harness.c`, `harness/sha256.h`, `harness/sha256.c`, `tests/test_abi.c`, `tests/test_cpp11.cpp`, `tests/test_vectors.c`.
- `upstream/spec/`: `README.md`, `KCBS-ABI.md`, `L1-FORMAT.md`, `HARNESS.md`, `KCBX.md`, `PROVENANCE.md` (lines 1 to 250), `kcbs.h`, `kcbx.h`, `kcbs_evs.h`.
- `upstream/vectors/`: `README.md`, `blackbox.sh`, `oracle_convert.py`, `gen_vectors.py`, `gen_formats.py`, `kcbsvec.py`, `l1/INDEX.json`, `l1/S01..S33`, `l1/sets/{x3,x4,fuzz,pool}.json`, `detect/INDEX.json`, `detect/D01..D14`, `words/INDEX.json`, `words/W01..W05`, `recorded/INDEX.json`, `recorded/R01..R07`, `kcbx/S01-source-ids.json`.
- Recorded dump files `dumps/*.msc.bin` (hashed and passed as binary inputs to `kcbs_harness`, `test_abi_parity`, and `blackbox.sh`), plus `blackbox.sh` `status.txt`, `stdout.txt`, and oracle output files `report.json`, `data_units.npz`, `packets.npz`.
- No sealed folder under `contrib/kcbsdrm`, no clean-room script source, no file in `contrib/kcbsdrm` or code in `core/`, no line 135 of `docs/upstream-prep-plan-draft-2026-12-11.md`, no `/home/user/quarantine`, and no `stderr.txt` file from `blackbox.sh` was read.

## Black-box commands, hashes, and exit codes

Recorded SHA-256 digests:
- `scripts/salvage_msc_packets.py`: `de976480dc1ba2fa6fc10352c1b8bd40a9a3cf7c9fb8a362f05dfa61754bf77e`
- `upstream/vectors/blackbox.sh`: `5f28b6cf759b28fb958bfb3f01b13e6c394ed35c59ab3d99ab7b4e55c6246edd`
- `upstream/vectors/oracle_convert.py`: `1a6f9134b184b7d39981b38a714b51c6dc4e98163c26944129c6d334dadd37cf`
- `upstream/vectors/gen_vectors.py`: `de3b4ca249f484ecce1ac8acb09343d75f38ac88dae6e34e40b94d88793e69fa`
- `upstream/vectors/gen_formats.py`: `5ed4dc565ee95ea9046171583fb84c3176a32c9c8d1a1c5d3c21e64f938f6ae5`
- `upstream/vectors/kcbsvec.py`: `8fe2fcbf900b52c92e08480c7acafed6503a161a2702034a227cf2b3aeef896f`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin`: `e3b85c6538c9aaf9084edf3730ed2164e48bfc3f4634db944f693050ae1ce5a9`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_51_14Z_3205.000__c000.msc.bin`: `425c1366475179195a193a28b8b3bde0eb2cdf43544344000274ff42e96712f5`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c000.msc.bin`: `f25a3e9fbfb88bde3e80748638236982f8911ea6e1e27075dc263a8aacc0505b`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c001.msc.bin`: `241d63a6fa5b3b62b6eb6aaafc4b242d12f4db12f089861e74199161da9c778d`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c002.msc.bin`: `1abe947ad2a5d3db5b0b5cb6015edb0129ce176a9af0c0e78d3aeab8a85d799a`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c003.msc.bin`: `73add720cfd7d1644a3cfa5d53d0abd208f87a4c5954916049b3ec0e4b34d465`

Invocation note on `-I`: passing `/usr/bin/python3 -I -B scripts/salvage_msc_packets.py` to `upstream/vectors/blackbox.sh` failed with `status 1` and exception line `ModuleNotFoundError: No module named 'tail_fill_audit'` because `-I` omits `scripts/` from `sys.path`. All oracle runs through `blackbox.sh` therefore used `PYTHONDONTWRITEBYTECODE=1` and `/usr/bin/python3 -B` (matching `gen_vectors.py` invoking `blackbox.sh` with `sys.executable`), while `gen_vectors.py`, `gen_formats.py`, and `oracle_convert.py` ran with `PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -I -B`.

Commands and exit codes:
- `PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -I -B upstream/vectors/gen_vectors.py oracle /tmp/agent-c-verify/gen-oracle`: exited `0`; `0 of 33 cases differ from the intent` (25 cases had `oracle status 0`, 8 error cases `S24` to `S26`, `S28`, `S30` to `S32` had `oracle status 1`).
- For each run `TAG` over `INPUT...` (and `--allow-truncated-tail` when set):
  - `PYTHONDONTWRITEBYTECODE=1 upstream/vectors/blackbox.sh /tmp/agent-c-verify/blackbox/TAG/log /usr/bin/python3 -B scripts/salvage_msc_packets.py INPUT... --transport-only --save-packets --out /tmp/agent-c-verify/blackbox/TAG/out`
  - When `status.txt` was `0`: `PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -I -B upstream/vectors/oracle_convert.py /tmp/agent-c-verify/blackbox/TAG/out INPUT...` (exited `0`).
- Recorded `R01` to `R07` (`7` runs): all `7` exited `status 0` (`blackbox.sh` exited `0` and `status.txt` held `0`).
- Sampled `fuzz` runs (`37` runs):
  - `19` runs exited `status 0`: `fuzz-1002`, `fuzz-1003`, `fuzz-1009`, `fuzz-1019`, `fuzz-1038`, `fuzz-1046`, `fuzz-1047`, `fuzz-1048`, `fuzz-1057`, `fuzz-1066`, `fuzz-1073`, `fuzz-1088`, `fuzz-1102`, `fuzz-1103`, `fuzz-1105`, `fuzz-1112`, `fuzz-1114`, `fuzz-1148`, `fuzz-1173`.
  - `18` error runs exited `status 1`: `fuzz-1013`, `fuzz-1015`, `fuzz-1080`, `fuzz-1085`, `fuzz-1096`, `fuzz-1138`, `fuzz-1142`, `fuzz-1144`, `fuzz-1154`, `fuzz-1160`, `fuzz-1166`, `fuzz-1212`, `fuzz-1217`, `fuzz-1219`, `fuzz-1226`, `fuzz-1230`, `fuzz-1280`, `fuzz-1292`.
- Sampled `pool` runs (`36` runs): all `36` exited `status 0`: `pool-2000`, `pool-2001`, `pool-2002`, `pool-2003`, `pool-2004`, `pool-2005`, `pool-2006`, `pool-2007`, `pool-2009`, `pool-2010`, `pool-2020`, `pool-2021`, `pool-2022`, `pool-2023`, `pool-2024`, `pool-2027`, `pool-2028`, `pool-2029`, `pool-2035`, `pool-2040`, `pool-2044`, `pool-2045`, `pool-2046`, `pool-2053`, `pool-2054`, `pool-2055`, `pool-2056`, `pool-2061`, `pool-2073`, `pool-2075`, `pool-2076`, `pool-2081`, `pool-2086`, `pool-2093`, `pool-2100`, `pool-2102`.

## Test results

- `detect/` (`D01` to `D14`): 14 passed, 0 failed (GCC, Clang, ASan+UBSan).
- `words/` (`W01` to `W05`): 5 passed, 0 failed (GCC, Clang, ASan+UBSan).
- `l1/` synthetic cases (`S01` to `S33`) via `kcbs_harness`: 33 passed, 0 failed (GCC, Clang, ASan+UBSan; exact JavaScript Object Notation (JSON) equality on all top-level keys in `expected`).
- `l1/sets/` generated sets via `gen_vectors.py inputs` and `kcbs_harness`:
  - `x3`: 33 passed, 0 failed, 0 changed inputs (GCC, Clang, ASan+UBSan).
  - `x4`: 79 passed, 0 failed, 0 changed inputs (GCC, Clang, ASan+UBSan).
  - `fuzz`: 300 passed, 0 failed, 0 changed inputs (GCC, Clang, ASan+UBSan).
  - `pool`: 300 passed, 0 failed, 0 changed inputs (GCC, Clang, ASan+UBSan).
  - Note: `test_vectors` reported 7 skipped in clean-room `check-sets` runs (`764 passed, 0 failed, 7 skipped, 0 changed_inputs`) because `test_vectors.c` skips `recorded/` by design per `HARNESS.md` section 4.3.
- `recorded/` (`R01` to `R07`) verified directly against `dumps/*.msc.bin` via `kcbs_harness`: 7 passed, 0 failed, 0 skipped (GCC, Clang, ASan+UBSan; all dump SHA-256 hashes verified).
- Agent B unit tests (`test_abi` and `test_cpp11`):
  - `test_abi`: 16 passed, 0 failed (GCC, Clang, ASan+UBSan, `check-san`).
  - `test_cpp11`: passed (`g++`, `clang++`, `g++` ASan+UBSan).
- Independent live ABI v1 parity and spec edge-case suite (`/tmp/agent-c-verify/test_abi_parity.c`):
  - Self-tests under ASan+UBSan (`gcc`): 8 passed, 0 failed. Covers `kcbs_crc16("123456789") == 0xD64E`, `kcbs_source_id` on `upstream/vectors/kcbx/S01-source-ids.json`, `kcbs_version()`, `kcbs_strerror()`, `kcbs_open` error codes and larger `struct_size` tail preservation, `kcbs_close(NULL)`, 6-step validation precedence (`KCBS-ABI.md` section 11), post-flush push returning `KCBS_E_STATE` regardless of other arguments, `Q1` `KCBS_E_STATE` and worst-case pre-allocated queue capacity (`epoch + Rule C + 12 LATE`), `IN7-4`, `IN8-1`, `Q2` bitset + `departed_sources` + `units_contributed` across `kcbs_end_source()` and slot reuse (both held and finalized unpolled coordinates), `Q3` bit-2 suppression on `r0`/`r1`/`r2` with Rules A and C intact, `Q4` late Rule B on closed counters, `Q5` `kcbs_poll()` counter timing, `Q6` `seq_backward` on N-th resync, `meta->reserved0/1 -> KCBS_E_UNSUPPORTED`, `meta->robustness` pass-through, empty `kcbs_finalize_through()`, `s + 2^31` gap, duplicate inside backward run, 4 confirmation conditions, epoch and old band (`2L` drop, `< W` exclusion, kept tombstones), late classification with 64-bit Fowler-Noll-Vo, variant 1a (FNV-1a), `kcbs_push_unit()` equivalence, Invariant 2 horizon parity, and Invariant 3 conservation.
  - Self-tests under Clang (`-std=c99 -Wall -Wextra -pedantic -Werror -O2`): 8 passed, 0 failed.
  - Self-tests with link-time `--wrap=malloc`/`calloc`/`realloc`/`free` (`-DWRAP_ALLOC`): 9 passed, 0 failed (verified 0 post-open allocations for `max_held_groups > 0` and `KCBS_E_NOMEM` state rollback for `max_held_groups == 0`).
  - Invariant 1 (`KCBS_FINAL_AT_FLUSH`) live parity (`test_abi_parity --emit-inv1` vs `expected` and `kcbs_harness`): 33 passed, 0 failed on `S01` to `S33`; 7 passed, 0 failed on `R01` to `R07`; `R07` 4-way check (`sequential` vs `interleaved` round-robin record order, `post-flush` vs `mid-run` polling): passed (3,574 events, 2,646 units, 2,672 packet rows, 865 complete groups, identical `kcbs_stats`).
- Black-box differential parity (`blackbox.sh` + `oracle_convert.py` vs `kcbs_harness` and `test_abi_parity --emit-inv1`):
  - Synthetic `S01` to `S33`: 33 passed, 0 failed.
  - Recorded `R01` to `R07`: 7 passed, 0 failed (exact match of `report`, `units`, `packet_rows`, and `digests`).
  - `fuzz` sample: 37 passed, 0 failed (19 non-error runs including 18 truncated-tail runs and 2 conflict runs; 18 container-error runs).
  - `pool` sample: 36 passed, 0 failed (16 conflict runs, 10 reassembly-failure runs, 9 extra-group runs, 12 missing-baseline runs).

## Accidental exposures

none
