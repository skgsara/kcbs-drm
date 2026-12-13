<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# libkcbs-keys

Status: reviewed and confirmed by the owner on 2026-12-13; verified by independent verifier (clean-room audit and development-group parity, 0 mismatches).

`libkcbs-keys` implements layer L2 of the KCBS-2 (Korean Central Broadcasting Station Digital Radio Mondiale, DRM, service) decoder in plain C99 ([`KCBS-KEYS-ABI.md`](../spec/KCBS-KEYS-ABI.md) and [`L2-FORMAT.md`](../spec/L2-FORMAT.md)).
It is built only when `KCBS_ENABLE_KEYS=1` is set.

## Scope

- [`include/kcbs_keys.h`](include/kcbs_keys.h): byte-identical copy of [`../spec/kcbs_keys.h`](../spec/kcbs_keys.h).
- `src/`: KMTK (portable binary text-key model) version-1 loader (`kcbs_keys_model.c`), 32-bit cyclic redundancy check (CRC-32) and Secure Hash Algorithm, 256 bits (SHA-256) helpers (`kcbs_keys_crypto.c`), idle-message detector and single-group Viterbi solver (`kcbs_keys_solve.c`), base scrolling text parser and 16-block first-in, first-out (FIFO) buffer (`kcbs_keys_text.c`), and two-step streaming context, rule LA/RF gates, unmasking, and counters (`kcbs_keys_ctx.c`).
- [`tools/npz_to_kmtk.py`](tools/npz_to_kmtk.py): Python 3 standard-library converter from `.npz` model archives to `KMTK` v1 binary files.
- `tests/`: C99 application binary interface (ABI) tests (`test_abi.c`), synthetic vector checks (`test_vectors.c`), and C++11 header check (`test_cpp11.cpp`).

No Enhanced Voice Services (EVS) decoder code, model weights, or `--extended` text grammar rules are included in this folder.

## Role-1 fill policy

Role-1 `j = 5..10` fill is outside layer L2, and role-1 fill is not supported. By default all 15 role-1 words stay `KCBS_WORD_MASKED_UNKNOWN`. Only an explicit host opt-in flag (`KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL`) unmasks `j = 0..4` on `M8-usable` (`I` or `M8HI`) groups while keeping role-1 word states `KCBS_WORD_MASKED_UNKNOWN`. Both sentences of rule RR1 from the M1 (milestone 1) Registered Report (`examples/dec05/m1-capture/results/role1/role1_report_3205.txt` and `role1_report_6140.txt`, line 15) apply:

> The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

> The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

## Build and tests

Build outputs go to `/tmp/kcbs-keys-build` by default (`BUILD_DIR`):

```sh
make KCBS_ENABLE_KEYS=1 check
make KCBS_ENABLE_KEYS=1 CC=clang BUILD_DIR=/tmp/kcbs-keys-clang check
```

Targets: `all`, `lib`, `tests`, `check-abi`, `check-cpp`, `check-vectors`, `check-tool`, `check-san`, `check`, and `clean`.
