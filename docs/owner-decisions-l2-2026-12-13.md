# Owner decisions, layer L2 confirmation, 2026-12-13

Decisions the owner made on 2026-12-13 after reviewing the layer-L2 specification batch and test vectors (step 4 of
[`upstream-prep-plan-draft-2026-12-11.md`](upstream-prep-plan-draft-2026-12-11.md)) on branch
`antigravity/upstream-l2-spec` at commit `d2d94c9`. Each entry records the owner's words and what they change.

## 1. Confirmation of the layer-L2 specification and section 5.4 defaults

- Asked: after the independent verifier accepted the layer-L2 specification and test vectors with zero `must` and zero
  `should` findings in L2 rounds 1 and 2 (`3ecb49b`, `02f66cc`, `d2d94c9`), whether the owner confirms the layer-L2
  specification and vectors and adopts all ten defaults in
  [`../upstream/spec/README.md`](../upstream/spec/README.md#L427-L468) section 5.4.
- Owner's words: `"I confirm and go ahead"`.
- Decided: the layer-L2 specification and test vectors under `upstream/spec/` and `upstream/vectors/` at commit `d2d94c9`
  are confirmed and frozen alongside the L1 baseline, adopting all ten section 5.4 defaults as written:
  1. Portable `KMTK` v1 little-endian sparse CSR (compressed sparse row) binary model container
     (`1,830,384` bytes for `models/kcbs-text-keys-v1.npz` vs `.npz`/zlib or dense 144 MB).
  2. Deterministic C99 BMP (Basic Multilingual Plane) charset gate tables (`27` printable ranges and `17` alphanumeric
     ranges excluding `U+00A0`, `U+00AD`, `U+3000`, `U+321F`, and `U+BBBB`), switchable off via `--no-text-charset-gate`.
  3. Callback-free two-step context API ([`kcbs_keys_begin_group()`](../upstream/spec/kcbs_keys.h#L192-L195) -> host
     EVS audit -> [`kcbs_keys_finish_group()`](../upstream/spec/kcbs_keys.h#L196-L204)) with zero dynamic loading or
     callbacks in `libkcbs-keys`.
  4. State-isolated [`kcbs_evs_audit()`](../upstream/spec/kcbs_evs.h#L59-L60) keeping `kcbs_evs_abi() == 1`
     (`KCBS_EVS_ABI_VERSION` remains 1, and prepared 60-slot buffers prevent `KCBS_EVS_E_ARG` from colliding with
     the `-1` "audit not run" sentinel).
  5. KCBX kind `8` for `TEXT`, keeping kind `7` reserved so version-1 reader vector `R08-unknown-kind` stays unknown.
  6. Additive `"kcbs-status-2"` JSON schema when compiled with `KCBS_ENABLE_KEYS`, leaving `"kcbs-status-1"` unchanged.
  7. Default causal `R_complete` `prev_unit` context inside `libkcbs-keys` without a wall-clock `150 ms` check
     (`--no-prev-unit` to disable).
  8. Opt-in partial role-1 unmasking (`KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL`, off by default and never enabled in `kcbsd`),
     preserving owner decision D2 and both RR1 rules from line 15 of
     [`role1_report_3205.txt`](../examples/dec05/m1-capture/results/role1/role1_report_3205.txt) and
     [`role1_report_6140.txt`](../examples/dec05/m1-capture/results/role1/role1_report_6140.txt) (role-1 fill is never
     called supported):

     > The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

     > The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

  9. Explicit exclusion of `KoryoFront` `--extended` grammar rules (`U+3000`, trailing fill after final records, and
     `0x45 0xFC` metadata remain excluded under D6, tested by `T12-koryofront-extended-excluded.json`).
  10. Extending `--version` with `kcbs_keys_version()` when `keys: yes` and allowing `--evs-lib PATH` alongside
      `--version` while keeping the 3-field first line unchanged.

## 2. Confirmation updates, merge to `main`, push and next session (`libkcbs-keys`)

- Asked: whether to start step 5 (`libkcbs-keys`) immediately or defer it after recording confirmation, merging to
  `main`, and pushing.
- Owner's words: `"no, but I want to leave it for next session, after the work, please update documentations, commit, merge, push and that's all for this session, write instruction for next antigravity session and I'll start a new session for next step, let the new session know the goal, roadmap, and the next step"`.
- Decided: update status lines and documentation to record owner confirmation on 2026-12-13, prepare
  [`next-session-libkcbs-keys-2026-12-13.md`](next-session-libkcbs-keys-2026-12-13.md) for the next Antigravity
  session (step 5: `libkcbs-keys` under `KCBS_ENABLE_KEYS`, independent verifier and development-group parity audit),
  merge branch `antigravity/upstream-l2-spec` into `main` with a merge commit (`--no-ff`), and push `main` to `origin`.

## What these decisions do not change

- Frozen L1 and M1 files (`scripts/group_text_keys.py`, `core/`, listener v3, `examples/dec03/`, `models/`,
  `examples/dec05/m1-capture/`, `upstream/libkcbs-core/`, and [`owner-decisions-2026-12-13.md`](owner-decisions-2026-12-13.md))
  stay unchanged.
- The role-1 fill policy row stays unchanged until amended under a fresh registration (D2).
- The pending D1b (i) amendments, D4 block-3 cells, and any upstream maintainer contact under D8 still wait for
  separate owner approval.
