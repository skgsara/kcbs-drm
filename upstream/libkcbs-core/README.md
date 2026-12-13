<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# libkcbs-core

Status: reviewed and confirmed by the owner on 2026-12-13; verified by agent C (clean-room audit and black-box parity, 0 mismatches).

Clean-room C99 implementation of `kcbs.h` (ABI v1), per [`../spec/KCBS-ABI.md`](../spec/KCBS-ABI.md) and [`../spec/L1-FORMAT.md`](../spec/L1-FORMAT.md), together with the batch test harness described in [`../spec/HARNESS.md`](../spec/HARNESS.md) and live ABI and vector tests.

## Layout

- `include/kcbs.h`: public header (copied verbatim from `../spec/kcbs.h`).
- `src/`: library sources (`kcbs_crc.c`, `kcbs_pool.c`, `kcbs_ctx.c`, `kcbs_internal.h`).
- `harness/`: batch test harness (`kcbs_harness.c`, `sha256.c`, `sha256.h`).
- `tests/`: live ABI v1 tests (`test_abi.c`), C99 vector runner (`test_vectors.c`), and C++11 header check (`test_cpp11.cpp`).
- `Makefile`: reproducible build into `$(BUILD_DIR)` (defaults to `/tmp/kcbs-build` so no build artifacts are placed inside `upstream/`).
- `PROVENANCE.md`: clean-room provenance log per `../spec/HARNESS.md` section 5.
- `PARITY-PROVENANCE.md`: independent clean-room audit, ABI v1 verification, and black-box parity record by agent C.

## Building and testing

```sh
make CC=gcc check-abi check-cpp check-vectors
make CC=clang check-abi check-cpp check-vectors
make CC=gcc check-san
```

To run the generated sets (`x3`, `x4`, `fuzz`, `pool`), generate synthetic inputs outside `upstream/` and run `check-sets`:

```sh
rm -rf /tmp/kcbs-sets-inputs && mkdir -p /tmp/kcbs-sets-inputs
for s in x3 x4 fuzz pool; do
    PYTHONDONTWRITEBYTECODE=1 python3 -I -B ../vectors/gen_vectors.py inputs "$s" "/tmp/kcbs-sets-inputs/$s"
done
make check-sets SETS_DIR=/tmp/kcbs-sets-inputs
```
