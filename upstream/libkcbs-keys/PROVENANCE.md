<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Provenance: libkcbs-keys (Step 5 port)

Status: reviewed and confirmed by the owner on 2026-12-13; verified by independent verifier (clean-room audit and development-group parity, 0 mismatches).

## 1. Files read

Base commit: `0cba2607fed960de500901ea3fda731c8dd6c2a5`.

- `upstream/spec/`:
  - `README.md`
  - `L2-FORMAT.md`
  - `KCBS-KEYS-ABI.md`
  - `kcbs_keys.h`
  - `EVS-PLUGIN.md`
  - `KCBX.md`
  - `HARNESS.md`
- `upstream/vectors/`:
  - `README.md`
  - `kcbsvec.py`
  - `gen_l2_vectors.py`
- `upstream/vectors/text/`:
  - `INDEX.json`
  - `T01-single-nonfinal.json` through `T18-streaming-groups.json` (all 18 files)
- `upstream/vectors/l2/`:
  - `INDEX.json`
  - `L201-idle-message.json` through `L205-tiny-model-solve-and-prev-unit.json` (all 5 files)
- `scripts/`:
  - `group_text_keys.py`
  - `group_text_keys.py.license`
- `upstream/libkcbs-core/include/`:
  - `kcbs.h`

No files in `contrib/`, `core/`, `models/`, `dumps/`, `docs/`, `examples/`, `scripts/group_key_audit.py`, the nine clean-room scripts, `upstream/libkcbs-core/` outside `include/kcbs.h`, `upstream/vectors/blackbox.sh`, or `/home/user/quarantine` were read or executed.

## 2. Programs run

- `PYTHONDONTWRITEBYTECODE=1 python3 -I -B upstream/vectors/gen_l2_vectors.py check`
- `make -C upstream/libkcbs-core BUILD_DIR=/tmp/kcbs-keys-probe/core lib` (to locate compiled archive output path in `/tmp`)
- `make -C upstream/libkcbs-keys clean`
- `make -C upstream/libkcbs-keys all` (verified disabled-by-default guard when `KCBS_ENABLE_KEYS` is not `1`)
- `make -C upstream/libkcbs-keys KCBS_ENABLE_KEYS=1 CC=gcc check` (runs `check-abi`, `check-cpp`, `check-vectors`, `check-tool`, `check-san`)
- `make -C upstream/libkcbs-keys KCBS_ENABLE_KEYS=1 CC=clang BUILD_DIR=/tmp/kcbs-keys-build-clang check-abi check-cpp check-vectors check-tool`
- `make -C upstream/libkcbs-keys KCBS_ENABLE_KEYS=1 CC=clang BUILD_DIR=/tmp/kcbs-keys-build-clang check-san` (compiled all sources with zero warnings; link failed because `/usr/lib/llvm-18/lib/clang/18/lib/linux/libclang_rt.asan-x86_64.a` is not installed on the host)
- `nm` and `ldd` checks on `/tmp/kcbs-keys-build/obj/*.o`, `/tmp/kcbs-keys-build-clang/obj/*.o`, and `/tmp/kcbs-keys-build/test_abi`
- `cmp -s upstream/libkcbs-keys/include/kcbs_keys.h upstream/spec/kcbs_keys.h`
- `PYTHONDONTWRITEBYTECODE=1 python3 -I -B` synthetic helper checks (32-bit cyclic redundancy check, CRC-32, nibble table generation, `T18` synthetic model margin verification, and `SPDX-License-Identifier`, Software Package Data Exchange, line-1 check)

## 3. Questions

None.

## 4. Accidental exposures

None.

## 5. Results

- `gen_l2_vectors.py check`: passed (`text` 18 vectors / 19 files, `l2` 5 vectors / 6 files, 0 differences).
- Disabled build guard: `make all` without `KCBS_ENABLE_KEYS=1` failed as specified; `make clean` succeeded without `KCBS_ENABLE_KEYS=1`.
- GNU Compiler Collection (`gcc 13.3.0`, `g++ 13.3.0`, `-std=c99 -Wall -Wextra -Werror -pedantic -ffp-contract=off`, `-std=c++11 -Wall -Wextra -Werror -pedantic`):
  - `check-abi`: passed (`test_abi: PASS`).
  - `check-cpp`: passed (C99 syntax check, C++11 syntax check, `test_cpp11`).
  - `check-vectors`: passed (`T01..T17`, `T18`, `L201..L205`).
  - `check-tool`: passed (synthetic `.npz` converted by `tools/npz_to_kmtk.py` matched `gen_l2_vectors.py inputs` `tiny-model.kmtk` byte for byte; malformed NaN, not a number, `.npz` rejected with exit code 1).
  - `check-san` (AddressSanitizer and UndefinedBehaviorSanitizer, `-fsanitize=address,undefined -fno-sanitize-recover=all`): passed (`test_abi_san`, `test_cpp11_san`, `test_vectors_san`).
- Clang (`clang 18.1.3`, `clang++ 18.1.3`, `-std=c99 -Wall -Wextra -Werror -pedantic -ffp-contract=off`, `-std=c++11 -Wall -Wextra -Werror -pedantic`):
  - `check-abi`, `check-cpp`, `check-vectors`, `check-tool`: all passed.
  - `check-san`: C99/C++11 sanitizer object compilation succeeded with zero warnings; final link failed due to missing host `libclang_rt.asan-x86_64.a`.
- Static/global symbol audit (`nm`): 0 `B`, `b`, `D`, `d`, or `C` symbols across all library `.o` files (GCC and Clang).
- Shared library linkage audit (`ldd`): `test_abi` links only `libc.so.6` (no `libm`).
- Header identity: `include/kcbs_keys.h` is byte-identical to `upstream/spec/kcbs_keys.h`.
- Role-1 fill policy (`L2-FORMAT.md` section 1): role-1 fill is not supported, and `libkcbs-keys` keeps all role-1 words `KCBS_WORD_MASKED_UNKNOWN` by default. Both sentences of rule RR1 from the M1 (milestone 1) Registered Report (`examples/dec05/m1-capture/results/role1/role1_report_3205.txt` and `role1_report_6140.txt`, line 15) apply:

> The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

> The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).
