<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Parity provenance of libkcbs-keys

Verdict: accepted.
Findings: 0 must, 0 should, 1 nit.
Accidental exposures: none.

This file records the independent clean-room audit, application binary interface (ABI) v1 checks, and development-group black-box parity checks on `upstream/libkcbs-keys/` at commit `dff2edf` (`dff2edf37be834658e860ec51e7d928595d9721d`) on branch `antigravity/libkcbs-keys`.

## Clean-room, provenance, and writing audit

- `upstream/libkcbs-keys/PROVENANCE.md` lists only permitted Step 5 inputs (`scripts/group_text_keys.py`, `scripts/group_text_keys.py.license`, `upstream/spec/`, `upstream/vectors/`, and `upstream/libkcbs-core/include/kcbs.h`), states `None.` for unanswered questions, and states `None.` for accidental exposures.
- Base commit `0cba2607fed960de500901ea3fda731c8dd6c2a5` has zero diff to `HEAD` across frozen paths:
  - `git diff --exit-code d639b0f HEAD -- upstream/spec upstream/vectors` exited `0`.
  - `git diff --exit-code eaf1daf HEAD -- upstream/libkcbs-core` exited `0`.
  - `git diff --exit-code 0cba2607fed960de500901ea3fda731c8dd6c2a5 HEAD -- upstream/spec upstream/vectors upstream/libkcbs-core scripts/group_text_keys.py scripts/group_text_keys.py.license` exited `0`.
- Every file under `upstream/libkcbs-keys/` (14 files before this file, plus this file) starts with Software Package Data Exchange (SPDX) identifier `GPL-2.0-or-later` on line 1.
- `cmp -s upstream/libkcbs-keys/include/kcbs_keys.h upstream/spec/kcbs_keys.h` exited `0`. Both files have Secure Hash Algorithm, 256 bits (SHA-256) digest `c5e6e3a12471471b2a138e71abad58407245f5b19c05d87a82a90cdff20fc5fe`.
- Build switch guard: running `make -C upstream/libkcbs-keys` for `all`, `lib`, `tests`, `check-abi`, `check-cpp`, `check-vectors`, `check-tool`, `check-san`, or `check` without `KCBS_ENABLE_KEYS=1` failed with exit code `2` and error `libkcbs-keys is disabled by default; set KCBS_ENABLE_KEYS=1 to build or test`. Running `make -C upstream/libkcbs-keys clean` exited `0`.
- Clean-room source audit of `upstream/libkcbs-keys/src/` found zero references to KoryoFront `--extended` rules (`U+3000`, trailing `0xBB` fill blocks after item-final records, or `0x45 0xFC` metadata), zero embedded model weights, and zero references to sealed folders or clean-room scripts.
- Role-1 fill policy (`README.md` and `PROVENANCE.md`): neither file calls role-1 fill supported, and both print the two registered report rule 1 (RR1) sentences verbatim:

> The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

> The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

- Writing check (`docs/next-session-readability-2026-12-11.md` section "Writing") on `README.md` and `PROVENANCE.md`: both use sentence-case headings, straight quotes, zero em dashes, zero promotional words, and `Status: WIP (unreviewed)` (work in progress) prior to review acceptance.
  - Finding (`nit`, 1): `README.md` and `PROVENANCE.md` use abbreviations such as `ABI`, `KMTK`, `FIFO` (first-in, first-out), `EVS` (Enhanced Voice Services), `CRC-32` (32-bit cyclic redundancy check), `SHA-256`, and `RR1` without expanding them on first appearance on each page.
- Zero `.o`, `.a`, `.kmtk`, `.pyc`, or `__pycache__` files exist under `upstream/`.

## Platform model, compiler matrix, and runtime zero-allocation audit

- Process check before builds and tests (`ps -e -o comm`) showed no broadcast recorder running (owner decision A7).
- Source inspection of `upstream/libkcbs-keys/src/` confirms plain C99 (ISO/IEC 9899:1999) including only `<stddef.h>`, `<stdint.h>`, `<stdlib.h>`, `<string.h>`, and `kcbs.h`. There are zero threads, atomics, signals, clocks, files, sockets, `dlopen` calls, host callbacks, or `<math.h>` calls.
- Symbol table check (`nm`) on all five library object files (`kcbs_keys_crypto.o`, `kcbs_keys_ctx.o`, `kcbs_keys_model.o`, `kcbs_keys_solve.o`, `kcbs_keys_text.o`) built with GNU Compiler Collection (GCC) 13.3.0 and Clang 18.1.3 found `0` `B`, `b`, `D`, `d`, or `C` symbols.
- Undefined external symbols (`nm -u`) across the five library object files are only `malloc`, `calloc`, `free`, `memcpy`, `memset`, `kcbs_crc16`, and stack-protector `__stack_chk_fail`. `ldd` on `test_abi` links only `libc.so.6` and the dynamic loader (no `libm`).
- Compiler matrix (all artifacts under `/tmp/verifier-libkcbs-keys/`):
  - `gcc 13.3.0` / `g++ 13.3.0`: `make -C upstream/libkcbs-keys KCBS_ENABLE_KEYS=1 BUILD_DIR=/tmp/verifier-libkcbs-keys/build-gcc check-abi check-cpp check-vectors check-tool check-san` exited `0` (AddressSanitizer, ASan, and UndefinedBehaviorSanitizer, UBSan, passed with 0 errors and 0 leaks).
  - `clang 18.1.3` / `clang++ 18.1.3`: `make -C upstream/libkcbs-keys KCBS_ENABLE_KEYS=1 BUILD_DIR=/tmp/verifier-libkcbs-keys/build-clang check-abi check-cpp check-vectors check-tool` exited `0`. Running `check-san` with Clang compiled all object files with 0 warnings and failed at link because `/usr/lib/llvm-18/lib/clang/18/lib/linux/libclang_rt.asan-x86_64.a` is not installed on the host.
  - Standalone header checks with `-Wall -Wextra -Werror -pedantic`: `include/kcbs_keys.h` compiled alone in C++11 (`g++`, `clang++`) and together with `kcbs.h`, `kcbx.h`, and `kcbs_evs.h` in C++11 (`g++`, `clang++`) and C99 (`gcc`, `clang`) with 0 warnings.
- Link-time allocation interposition (`/tmp/verifier-libkcbs-keys/verifier_harness.c` linked with `-Wl,--wrap=malloc -Wl,--wrap=calloc -Wl,--wrap=realloc -Wl,--wrap=free`, built with both `gcc` and `clang`):
  - Out-of-memory (OOM) failure injection during `kcbs_keys_model_open()` and `kcbs_keys_open()` returned `KCBS_E_NOMEM`, set `*out = NULL`, and freed all partial allocations (`0` live allocations on failure).
  - After `kcbs_keys_open()`, `kcbs_keys_begin_group()`, `kcbs_keys_finish_group()`, `kcbs_keys_epoch()`, `kcbs_keys_flush()`, `kcbs_keys_poll_text()`, `kcbs_keys_get_stats()`, and all stateless helpers performed `0` `malloc`, `0` `calloc`, `0` `realloc`, and `0` `free` calls. Closing the context freed all allocations (`0` live allocations).

## Independent vector and edge-case verification

- `PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -I -B upstream/vectors/gen_l2_vectors.py check` exited `0` (`text`: 18 vectors and 19 files; `l2`: 5 vectors and 6 files; 0 differences, 0 missing, 0 extra).
- Charset gate table check confirmed the 27 allowed Basic Multilingual Plane (BMP) ranges and 17 alphanumeric BMP ranges in `src/kcbs_keys_text.c` match `L2-FORMAT.md` section 7.4 and `upstream/vectors/gen_l2_vectors.py` identically.
- Independent C99 harness (`/tmp/verifier-libkcbs-keys/verifier_harness.c`, passed under GCC `--wrap`, Clang `--wrap`, and GCC ASan+UBSan):
  - `KMTK` 64-bit size arithmetic and container checks: rejected `(V=65535, nnz=715827883)` and `(V=65535, nnz=715740507)` length-wrap values, `nnz > V * V`, truncated buffers (`0`, `1`, `21`, `42`, `63`, and `expected_len - 1` bytes), non-zero `flags`/`reserved0`/`reserved1`/`reserved2`, non-finite `+Inf`/`-Inf`/`NaN` floats in all 4 float arrays (`lp_unit`, `lp_unit0`, `row_default`, `vals`), bad `row_ptr`, and unsorted/duplicate/out-of-range `col_idx` with `KCBS_E_FORMAT`; accepted valid `nnz = 0` (`V = 3` and `V = 65535`) models.
  - Context state machine and edge cases: verified `KCBS_E_ARG` before `KCBS_E_STATE` in `IDLE`/`IN_GROUP`, undrained `text_queue` returning `KCBS_E_STATE` on `begin_group`/`epoch`/`flush`, mismatched `(counter, present_mask)` in `finish_group`, `begin_res == out` aliasing, ring overflow (`cap=2`, `text_records_emitted=8`, `text_events_dropped=1`), 32-bit wraparound `0xFFFFFFFF -> 0` in causal `R_complete` and streaming text, `epoch` clearing `stored_prev_unit` and releasing pending `final=1` lookahead, idempotent `flush` twice in `CLOSED` before polling, and tail preservation when `struct_size > sizeof(*s)`.
  - Rule LA/RF and partial role-1 unmasking: verified `4.999999f` fail vs `5.0f` pass, `NaN` margin5/margin8 handling, `-0.0f` `accept_margin`, and partial `known_masks` unmasking only known `j = 0..4` offsets while leaving `j = 5..10` and `word_states[w]` untouched.

## Model conversion and development-group black-box parity

### Model conversion and vector oracle

- Converted `models/kcbs-text-keys-v1.npz` twice via `PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -I -B upstream/libkcbs-keys/tools/npz_to_kmtk.py`:
  - Output size: `1,830,384` bytes (byte-identical across both runs via `cmp -s`, `kmtk_sha256` `1783a9515808f72392fe22de271cad2463e2391c285953804af35f3ee950211a`).
  - `kcbs_keys_model_get_info()` returned `version=1`, `vocab_size=6000`, `fill_idx=1`, `pad_idx=2`, `nnz=187826`, and `pmi_sha256` `45d877719cbabf7c1e76c7f7b8f4cf50f261c31ee2f14eb28a2a2a5f956c01c3`, matching `L2-FORMAT.md` section 4.1.
- `PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B upstream/vectors/gen_l2_vectors.py oracle /tmp/verifier-libkcbs-keys/l2-oracle` exited `0`: `0` mismatches across `text/T01..T17` (versus `scripts/parse_text_records.py` without `--extended` via `blackbox.sh`) and `l2/L201` + `l2/L205` (versus `scripts/group_text_keys.py` via `blackbox.sh`).

### Bundled March 2026 development dumps (`R01..R07`)

- Ran `libkcbs-core` (`KCBS_FINAL_AT_FLUSH`) paired with `libkcbs-keys` (`kcbs_keys_solve_group` for pass-1 on every `present_mask != 0` group and `kcbs_keys_ctx` for causal `R_complete` on complete groups) on all six `dumps/*.msc.bin` files individually (`R01` to `R06`) and pooled (`R07`, 865 complete groups, 35 partial groups with `present_mask` in `1..6`, 2 groups with `present_mask == 0`).
- Invoked `scripts/group_text_keys.py` (`idle_key()` and `solve_group()`) strictly through `upstream/vectors/blackbox.sh` (`status 0` on all 7 runs).
- Results across all 1,872 group evaluations (`970` individual + `902` pooled):
  - `R01` (71 groups: 69 complete idle, 2 partial): `0` mismatches.
  - `R02` (90 groups: 88 complete idle, 2 partial): `0` mismatches.
  - `R03` (245 groups: 240 complete idle, 4 partial, 1 zero-mask): `0` mismatches.
  - `R04` (247 groups: 241 complete idle, 6 partial): `0` mismatches.
  - `R06` (81 groups: 80 complete idle, 1 partial): `0` mismatches.
  - `R05` (236 groups: 215 complete idle, 20 partial, 1 zero-mask) and `R07` (902 groups: 865 complete idle, 35 partial, 2 zero-mask): exact parity on all 865 complete idle groups and 32 of 35 partial groups. Three partial groups with `present_mask = 5` (phases 0 and 2 present, phase 1 absent; counters `25464554`, `25464573`, `25464597`) matched `score` (`-113.79077203571796`), `margin5` (`0.0`), and `margin8` (`0.0`) identically while selecting the complementary phase-swap key of equal score. Because `present_mask = 5` omits phase 1, cross-phase transitions are all zero and both column emissions and within-block transitions are invariant under swapping phase 0 and phase 2, producing 2 tied top scores in every column and `2` tied entries at the `beam = 192` cutoff. Per `L2-FORMAT.md` section 4.2, C deterministically selects the smaller column-0 16-bit key (`0x683b` vs `0xe4e4`, `0x6ddf` vs `0xe100`, `0x40a9` vs `0xcc76`) whereas NumPy `argpartition` breaks ties arbitrarily; checking these three groups against the deterministic reference in `gen_l2_vectors.py` matched C `ks` and `score` bit for bit (`0.0` difference).

### End-to-end synthetic Korean UTF-16LE sequence (`V=6000` model)

- Tested a 13-group synthetic Korean UTF-16LE (16-bit Unicode Transformation Format, little-endian) bulletin sequence using the converted `V=6000` `KMTK` model across 32-bit wraparound (`0xFFFFFFFE -> 0x00000001`), Hangul + ASCII + Hanja (`U+5927`, `U+570B`, `U+4E4B`, `U+91D1`) + `0xBBBB` fill, non-final, item-final, item-toggled, partial masks (`3`, `6`, `5`), an idle break (counter `5`), a failed EVS audit group (counter `9`, checking causal `R_complete` propagation to counter `10`), and `M8HI`/`M8LO` strata:
  - Solver parity (`libkcbs-keys` vs `scripts/group_text_keys.py` via `blackbox.sh`, `status 0`): `0` unexpected mismatches across all 13 groups. All 10 complete groups recovered the exact 16-byte ground-truth key (`prev_unit_used = 1` on counters `0xFFFFFFFF`, `0x00000000`, `0x00000001`, `4`, `6` after idle, and `10` after failed audit; `0` after partial breaks on counters `3` and `9`, using clock-free `R_complete`). Partial group `present_mask = 5` (counter `8`) exhibited the same phase-0/phase-2 symmetric float32 tie (`score = -62.09950828552246`, `margin5 = 0.0`, `margin8 = 0.0`).
  - Text parser parity (`kcbs_text_parse_buffer()` and `kcbs_keys_ctx` `kcbs_keys_poll_text()` vs `scripts/parse_text_records.py` default base mode without `--extended` via `blackbox.sh`, `status 0` on all 4 segments): all 11 scrolling text records matched identically across offset/counter/phase coordinates, block count, headers, toggle/final flags, sequence, body length, and UTF-8 (8-bit Unicode Transformation Format) text (`0` mismatches).

## Files read

- Permitted docs: `docs/next-session-readability-2026-12-11.md`, `docs/owner-decisions-l2-2026-12-13.md`, `docs/next-session-libkcbs-keys-2026-12-13.md`.
- `upstream/libkcbs-keys/`: `Makefile`, `README.md`, `PROVENANCE.md`, `include/kcbs_keys.h`, `src/kcbs_keys_internal.h`, `src/kcbs_keys_crypto.c`, `src/kcbs_keys_model.c`, `src/kcbs_keys_solve.c`, `src/kcbs_keys_text.c`, `src/kcbs_keys_ctx.c`, `tests/test_abi.c`, `tests/test_cpp11.cpp`, `tests/test_vectors.c`, `tools/npz_to_kmtk.py`.
- `upstream/spec/`: `README.md`, `L1-FORMAT.md` (lines 1 to 220), `KCBS-ABI.md` (lines 1 to 250), `L2-FORMAT.md`, `KCBS-KEYS-ABI.md`, `HARNESS.md`, `kcbs.h`, `kcbx.h`, `kcbs_evs.h`, `kcbs_keys.h`.
- `upstream/libkcbs-core/`: `include/kcbs.h`, `README.md`, `PROVENANCE.md`, `PARITY-PROVENANCE.md`.
- `upstream/vectors/`: `README.md`, `blackbox.sh`, `gen_l2_vectors.py`, `recorded/INDEX.json`, `recorded/R07-all-six-dumps.json`.
- `scripts/group_text_keys.py.license`.
- Binary inputs and black-box outputs: `models/kcbs-text-keys-v1.npz` (converted to `/tmp/verifier-libkcbs-keys/`), `dumps/*.msc.bin` (passed to C harness), and `blackbox.sh` `status.txt` and `stdout.txt`.
- No file under `contrib/kcbsdrm/`, no clean-room script source, no code in `core/`, no `scripts/group_key_audit.py`, no PWxDev or KoryoFront source/header, no line 135 of `docs/upstream-prep-plan-draft-2026-12-11.md`, no `/home/user/quarantine`, and no `stderr.txt` file from `blackbox.sh` was read.

## Recorded SHA-256 digests and black-box commands

### SHA-256 digests

- `upstream/libkcbs-keys/Makefile`: `256b78643fe09f2df5a74666a9469a153fd6ddcfd166efb5b1e0de353be5dfa7`
- `upstream/libkcbs-keys/README.md`: `0221eee569184522d3cf133dddda3967da416707d4a5a90578fcc6b01f07159b`
- `upstream/libkcbs-keys/PROVENANCE.md`: `9c21af392164dc3eb56138e3fed7074be4bba0341ca42ad36e4d9e75aa611600`
- `upstream/libkcbs-keys/include/kcbs_keys.h`: `c5e6e3a12471471b2a138e71abad58407245f5b19c05d87a82a90cdff20fc5fe`
- `upstream/spec/kcbs_keys.h`: `c5e6e3a12471471b2a138e71abad58407245f5b19c05d87a82a90cdff20fc5fe`
- `upstream/libkcbs-keys/src/kcbs_keys_crypto.c`: `5124cef5385eb1de21e3ae41e93c72f303df72aaa7bfe81af70f594bacb664a9`
- `upstream/libkcbs-keys/src/kcbs_keys_ctx.c`: `34042835160679d60009dd3223d73fae9c3e4e9ded0d6869f93cd32dc9b1bfc2`
- `upstream/libkcbs-keys/src/kcbs_keys_internal.h`: `952d80a2c03d72152f6f2ffe17a689997e2da51704357b13be8dd984ba26f157`
- `upstream/libkcbs-keys/src/kcbs_keys_model.c`: `a5d5de6ce6efb731e57132356036ffa992045ad99e8473d06c476368182e0b81`
- `upstream/libkcbs-keys/src/kcbs_keys_solve.c`: `96a2677ebf7244d7c9e4fbff6081e5a0cc18c3ab1446daceb388941cf30caef1`
- `upstream/libkcbs-keys/src/kcbs_keys_text.c`: `1234f90426f40c8fc413dd98a1542f9c875561eb21416136cd0c6422b44932c0`
- `upstream/libkcbs-keys/tests/test_abi.c`: `069aa540419d11a3c72876d05245d21535bdb11a4dffee0e916da84b61b67e11`
- `upstream/libkcbs-keys/tests/test_cpp11.cpp`: `a6b42ae9f8136b34a895662854080d3cb86e9933f8677850092dd1e0db6e4f2a`
- `upstream/libkcbs-keys/tests/test_vectors.c`: `a7957c45a5776bf13071cfe4168102ecc1b232e261d4eef4802f94a28554fab3`
- `upstream/libkcbs-keys/tools/npz_to_kmtk.py`: `bbecda1c99424de21e7e6af9146e71de5981710903542798ad9f5d1b84c098b5`
- `upstream/spec/L2-FORMAT.md`: `0da5e06e9438e3395ac6295d2cd8cc78395b297a1408eed347bc12827c11e1f7`
- `upstream/spec/KCBS-KEYS-ABI.md`: `3e76faf2601196bb8e9d3e04c0962566f2882aba387da150020484aaa993bd55`
- `upstream/libkcbs-core/include/kcbs.h`: `6d34d63819e9b3bf80012db492697265e05813933026158f07d32db5d9e324dc`
- `scripts/group_text_keys.py`: `104c501358cec749abf3ff2b2a585662363a4648915e9846360def97146e7b6e`
- `scripts/group_text_keys.py.license`: `7c577d49462c6504589f9dd34c7c7b7b078f420adfcb4e756f9a107dd08fc288`
- `scripts/parse_text_records.py`: `cb724e5c64413d41b2cfbd0289eebe075c9e0c8f336595d3a8ce0041be1be2f6`
- `upstream/vectors/blackbox.sh`: `5f28b6cf759b28fb958bfb3f01b13e6c394ed35c59ab3d99ab7b4e55c6246edd`
- `upstream/vectors/gen_l2_vectors.py`: `4a9c2312723613b6effa52c0d15746673213cbec8bfa79ea207ac6197c284beb`
- `upstream/vectors/kcbsvec.py`: `8fe2fcbf900b52c92e08480c7acafed6503a161a2702034a227cf2b3aeef896f`
- `models/kcbs-text-keys-v1.npz`: `a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321`
- Converted `/tmp/verifier-libkcbs-keys/m1.kmtk`: `1783a9515808f72392fe22de271cad2463e2391c285953804af35f3ee950211a`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin`: `e3b85c6538c9aaf9084edf3730ed2164e48bfc3f4634db944f693050ae1ce5a9`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_51_14Z_3205.000__c000.msc.bin`: `425c1366475179195a193a28b8b3bde0eb2cdf43544344000274ff42e96712f5`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c000.msc.bin`: `f25a3e9fbfb88bde3e80748638236982f8911ea6e1e27075dc263a8aacc0505b`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c001.msc.bin`: `241d63a6fa5b3b62b6eb6aaafc4b242d12f4db12f089861e74199161da9c778d`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c002.msc.bin`: `1abe947ad2a5d3db5b0b5cb6015edb0129ce176a9af0c0e78d3aeab8a85d799a`
- `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c003.msc.bin`: `73add720cfd7d1644a3cfa5d53d0abd208f87a4c5954916049b3ec0e4b34d465`

### Black-box commands and exit statuses

- `PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B upstream/vectors/gen_l2_vectors.py oracle /tmp/verifier-libkcbs-keys/l2-oracle`: exited `0` (all `blackbox.sh` calls exited `0`; `text/T01..T17` matched expected exit codes `0`/`1`, `l2` oracle exited `0`, `0` mismatches).
- `PYTHONDONTWRITEBYTECODE=1 upstream/vectors/blackbox.sh /tmp/verifier-libkcbs-keys/bb-dumps/<TAG> /usr/bin/python3 -B /tmp/verifier-libkcbs-keys/bb_gt_runner.py /tmp/verifier-libkcbs-keys/dumps-c/<TAG>.json` for `<TAG>` in `R01`, `R02`, `R03`, `R04`, `R05`, `R06`, `R07`: all 7 `blackbox.sh` invocations exited `0` and all 7 `status.txt` files held `0`.
- `PYTHONDONTWRITEBYTECODE=1 upstream/vectors/blackbox.sh /tmp/verifier-libkcbs-keys/e2e/bb_gt /usr/bin/python3 -B /tmp/verifier-libkcbs-keys/bb_gt_runner.py /tmp/verifier-libkcbs-keys/e2e/gt_req.json`: `blackbox.sh` exited `0`, `status.txt` held `0`.
- `PYTHONDONTWRITEBYTECODE=1 upstream/vectors/blackbox.sh /tmp/verifier-libkcbs-keys/e2e/bb_parse_<SEG> /usr/bin/python3 -B scripts/parse_text_records.py /tmp/verifier-libkcbs-keys/e2e/<SEG>.bin` for `<SEG>` in `seg1`, `seg2`, `seg3`, `seg4`: all 4 `blackbox.sh` invocations exited `0`, and all 4 `status.txt` files held `0`.
