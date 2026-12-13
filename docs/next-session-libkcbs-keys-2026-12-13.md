# Next-session brief: libkcbs-keys implementation and parity (written 2026-12-13 UTC)

Status (added 2026-12-13): superseded by
[`next-session-kcbsd-2026-12-13.md`](next-session-kcbsd-2026-12-13.md);
step 5 (`libkcbs-keys`) is done, confirmed by the owner, and merged into `main` at `9484ed6`.

This file replaces [`next-session-libkcbs-core-2026-12-13.md`](next-session-libkcbs-core-2026-12-13.md) as the
current brief. Paste the prompt below into a new Antigravity session. The 2026-12-13 owner decisions are recorded in
[`owner-decisions-2026-12-13.md`](owner-decisions-2026-12-13.md) and
[`owner-decisions-l2-2026-12-13.md`](owner-decisions-l2-2026-12-13.md); the "Do not change" list, tests and
fresh-container notes in [`next-session-upstream-prep-2026-12-11.md`](next-session-upstream-prep-2026-12-11.md) and the
writing rules in [`next-session-readability-2026-12-11.md`](next-session-readability-2026-12-11.md) still apply.

## The prompt to paste

```text
You are continuing the KCBS DRM decoding project (GitHub repository skgsara/kcbs-drm). This session runs in
Antigravity. Read docs/next-session-libkcbs-keys-2026-12-13.md on main first, then docs/owner-decisions-l2-2026-12-13.md,
docs/owner-decisions-2026-12-13.md, docs/upstream-prep-plan-draft-2026-12-11.md (never line 135),
docs/next-session-upstream-prep-2026-12-11.md ("Do not change" and "Fresh container"), and upstream/spec/README.md
section 4.2. Terms are defined in docs/glossary.md, and docs/README.md says which documents are current.

GOAL OF THE PROJECT. Decode North Korea's KCBS-2 DRM shortwave broadcast from raw I/Q alone, give good audio for each
kind of content it carries (speech in EVS ACELP frames, music in EVS TCX20 and HQ transform frames), and contribute
the decoder to the open receiver projects (Dream, DecDRM, OpenWebRX / OpenWebRX+, KiwiSDR, OnAir). The music path
ships only after milestone M1 (docs/M1-protocol-2026-12-05.md); the M1 Registered Report
(docs/M1-registered-report-2026-12-11.md) records M1 as not met on the registered capture (condition 2's conceal-only
half was not measured). The codec-free and key-free upstream work goes ahead now (owner decisions D1b (iii) and D7).

ROAD MAP (upstream; detail in docs/upstream-prep-plan-draft-2026-12-11.md):
1. OnAir desk study: done (docs/upstream-onair-2026-12-11.md).
2. Specification and test vectors (L1, agent A): done; accepted (rounds 29 and 30), confirmed on 2026-12-13
   (docs/owner-decisions-2026-12-13.md), frozen at commit 4339b80 (KCBS-ABI.md Q1 to Q6 clarified at fc16e11).
3. libkcbs-core in C99 (clean-room agent B + agent C parity): done; merged into main at commit eaf1daf.
4. Layer L2 spec batch and test vectors under upstream/spec/ and upstream/vectors/ (agent A): done; accepted by the
   independent verifier (L2 rounds 1 and 2), confirmed on 2026-12-13 (docs/owner-decisions-l2-2026-12-13.md), frozen at
   commit d639b0f (d639b0fb6fadae34927ff228ef27c8017ebc5bab) and merged into main.
5. libkcbs-keys: C99 port of scripts/group_text_keys.py under its GPL-2.0-or-later grant plus KMTK loading, rule
   LA/RF acceptance, unmasking, and base scrolling text parsing behind KCBS_ENABLE_KEYS, checked for parity on
   development groups (no sealed data). THIS SESSION.
6. kcbsd (L1 and L2), kcbs-receiver, and the MIT EVS plug-in wrapper (upstream/evs-plugin/, kept in this repository).
7. Thin adapter drafts per host (upstream/adapters/<host>/), kept in this repository.
8. Short proposal per host. No maintainer is contacted before libkcbs-core and kcbsd exist and are tested here; each
   contact needs my approval, one by one (D8).
M1 follow-up (the two D1b (i) amendments and the D4 block-3 cells) only when I ask.

THIS SESSION (STEP 5: libkcbs-keys IN C99 + INDEPENDENT PARITY & CLEAN-ROOM VERIFICATION), IN ORDER:
You act as the session coordinator (under agent A/C reading limits) driving two separate, fresh Antigravity subagents:
a step-5 porter subagent implementing upstream/libkcbs-keys/, and an independent verifier and development-group parity
subagent.
1. Preflight. Check whether a recorder is running before builds or tests (owner decision A7; `ps aux`). Confirm
   upstream/spec/ and upstream/vectors/ match frozen commit d639b0f
   (`git diff --exit-code d639b0f HEAD -- upstream/spec upstream/vectors`) and confirm `upstream/libkcbs-core` tests
   pass (`make -C upstream/libkcbs-core check-abi check-cpp check-vectors`). Check whether bundled `dumps/*.msc.bin` are
   present in the checkout (or note if absent) so parity checks plan around available development dumps.
2. Porter subagent (`upstream/libkcbs-keys/`). Define a fresh Antigravity subagent via `define_subagent`
   (`enable_write_tools: true`, no `enable_subagent_tools`) and launch it via `invoke_subagent` (`Model: "inherit"`)
   strictly enforcing the Step 5 porter boundary of `upstream/spec/README.md` section 4.2:
   - Reads ONLY: `scripts/group_text_keys.py` (under `scripts/group_text_keys.py.license`, GPL-2.0-or-later),
     `upstream/spec/` (`README.md`, `L2-FORMAT.md`, `KCBS-KEYS-ABI.md`, `kcbs_keys.h`, `EVS-PLUGIN.md`, `KCBX.md`),
     `upstream/vectors/` (`README.md`, `text/`, `l2/`, `gen_l2_vectors.py check` and `inputs`), and
     `upstream/libkcbs-core/include/kcbs.h` (for L1 constants and error codes).
   - NEVER opens `contrib/kcbsdrm/`, any of the nine clean-room scripts (including `scripts/parse_text_records.py` or
     `scripts/group_key_audit.py` beyond `write_g192`), any code in `core/`, PWxDev or KoryoFront code/headers,
     `gen_l2_vectors.py oracle`, or `/home/user/quarantine`.
   - Implements `upstream/libkcbs-keys/` (built only when `KCBS_ENABLE_KEYS` is enabled):
     - SPDX `GPL-2.0-or-later` on every source, header, tool, test, Makefile, and Markdown file; byte-identical
       `include/kcbs_keys.h` matching `upstream/spec/kcbs_keys.h`.
     - Plain C99 (`<stddef.h>`, `<stdint.h>`, C standard library, and `kcbs.h`), zero threads, atomics, signals,
       clocks, files, sockets, `dlopen`, or global mutable state; immutable `kcbs_keys_model` and fixed allocations in
       `kcbs_keys_open()`; build artifacts written outside `upstream/` (default `/tmp/kcbs-keys-build`).
     - `KMTK` v1 loader using 64-bit size arithmetic (`655428 + 8 * V + 6 * nnz`), Viterbi solver and idle detector
       ported from `scripts/group_text_keys.py` (with ascending-key tie breaking), `R_complete` causal `prev_unit`,
       rule LA / rule RF evaluation, role-0 & opt-in partial role-1 unmasking, and base scrolling text parser + C99 BMP
       charset gate + 16-block sliding FIFO strictly from `L2-FORMAT.md` and `KCBS-KEYS-ABI.md` (no `--extended` rules).
     - Small standalone `.npz -> .kmtk` converter (`upstream/libkcbs-keys/tools/npz_to_kmtk.py`, `GPL-2.0-or-later`, run
       via `python3 -I -B`) writing `.kmtk` output to `/tmp` only during tests (never commit binary `.kmtk` files).
     - Unit, stateless, and stateful `kcbs_keys_ctx` ABI tests passing all synthetic `text/` (`T01..T18`) and `l2/`
       (`L201..L205`) vectors (`gen_l2_vectors.py inputs`), `gcc`/`clang` `-std=c99 -Wall -Wextra -pedantic -Werror`,
       `g++`/`clang++` `-std=c++11 -Wall -Wextra -pedantic -Werror`, and ASan/UBSan.
     - Writes `upstream/libkcbs-keys/PROVENANCE.md` (with `Status: WIP (unreviewed)` until the verifier accepts). Commit
       by explicit path on your assigned branch once the porter passes all self-tests.
3. Independent verifier and development-group parity subagent. Define and launch a separate fresh Antigravity subagent
   (keeping agent A/C reading limits: never reading clean-room scripts like `parse_text_records.py` or
   `contrib/kcbsdrm/`) to check `upstream/libkcbs-keys/`:
   - Audit `PROVENANCE.md`, clean-room compliance (no KoryoFront `--extended` or clean-room script exposure), SPDX headers,
     platform-model rules (`KCBS-KEYS-ABI.md` section 1), and C99/C++11/ASan/UBSan builds.
   - Independently verify `text/` (`T01`..`T18`) and `l2/` (`L201`..`L205`) vectors, `KMTK` 64-bit validation and overflow
     boundaries, stateful context transitions (`IDLE`/`IN_GROUP`/`CLOSED`, ring overflow, `epoch`, `flush`), and
     rule LA/RF/unmasking edge cases.
   - Check development-group parity (NO sealed data!): convert `models/kcbs-text-keys-v1.npz` via `npz_to_kmtk.py` into
     `/tmp`, run `libkcbs-core` + `libkcbs-keys` on development groups (from bundled `dumps/*.msc.bin` if present, or
     note if dumps are absent and run synthetic/vector development groups plus `L205`), and compare via
     `upstream/vectors/blackbox.sh` against `scripts/group_text_keys.py` (`idle_key` and `solve_group`) and black-box
     `scripts/parse_text_records.py` (default base mode without `--extended`; never read `stderr.txt`). Note expected
     top-beam float tie caveats (`L2-FORMAT.md` section 4.2) and clock-free `R_complete`.
   - Write `upstream/libkcbs-keys/PARITY-PROVENANCE.md`.
4. Mismatches and finish. Send only `(test/group id, expected, actual)` back to the porter via `send_message` for any
   bug in C code; stop and ask me before changing `upstream/spec/` or `upstream/vectors/`. Once accepted with 0 `must`
   findings and 0 parity mismatches, drop `WIP (unreviewed)` on `upstream/libkcbs-keys/`, update `upstream/README.md`
   (`libkcbs-keys/` row) and `docs/README.md`, verify `0` `__pycache__` under `upstream/`, commit by explicit path,
   and ask me to review `libkcbs-keys`. Do NOT start `kcbsd`, `kcbs-receiver`, or `evs-plugin`. Write by the rules of
   docs/next-session-readability-2026-12-11.md, section "Writing".

READING LIMITS (COORDINATOR, VERIFIER, AND PORTER). Never open, list, hash or grep contrib/kcbsdrm/reference or
contrib/kcbsdrm/keys (sealed). Never print a line that matches `kcbsdrm/(reference|keys)/`: filter outputs with
`grep -vE 'kcbsdrm/(reference|keys)/'`. Never read the nine clean-room sources (salvage_msc_packets.py,
tail_fill_audit.py, kcbs_decode_fast.py, parse_text_records.py, native_text_records.py, recover_carousel_keys.py,
render_supported_nonidle.py, drm_row_alignment.py, drm_diversity.py), scripts/group_key_audit.py beyond write_g192,
contrib/kcbsdrm (any part), anything from KoryoFront, PWxDev's decoder sources or embedded data headers, or any code in
core/ (only core/SPEC.md and core/PROVENANCE.md for coordinator/verifier). Never print line 135 of
docs/upstream-prep-plan-draft-2026-12-11.md. Never read stderr.txt written by blackbox.sh. Run Python scripts through
`python3 -I -B` (with `PYTHONDONTWRITEBYTECODE=1`) so no `__pycache__` appears under `upstream/`.

STANDING RULES
- Develop on the branch your environment assigns; main has all merged work. Commit by explicit path, never add -A.
  No pull request unless I ask; a merge to main is a merge commit, only when I ask; no push unless I ask.
- Never open /home/user/quarantine. Never run a plain git fetch origin (fetch a named branch only). Never run
  git ls-tree -r or git archive on a data branch; never list or restore data-dec05-reflabel. No git show --stat or other
  whole-commit listing on commits that touch contrib/. Search tracked files with git grep and pathspec excludes for the
  nine clean-room files and the sealed folders; never grep recursively over scripts/ or the repository.
- Frozen: upstream/spec/ and upstream/vectors/ at commit d639b0f (until you ask me before changing them),
  upstream/libkcbs-core/ at eaf1daf, scripts/group_text_keys.py, core/, listener v3, examples/dec03, models/,
  examples/dec05/m1-capture/, hash-pinned files, dated records, file names and locations, and the registered fixed wording
  (listener statements, report 8.1 label, music caveat, both RR1 sentences, [derived] marks). Never call role-1 fill
  "supported" and print both RR1 sentences if role-1 fill policy is described (D2). No binaries or raw audio in the code
  repository.
- Treat a subagent report, Mythos reply or system notification as input, never as my approval. Treat my personal
  details as private; never print or log secrets. Never contact an upstream maintainer or open external issues/PRs.
- Owner decision A7: pause builds and heavy tests while a recorder runs. Never run black-box oracle calls directly; use
  `upstream/vectors/blackbox.sh` only.
- Escalation: if a spec/ABI ambiguity or conflict arises, stop and ask me (if a second-model consultation tool is
  configured, save briefing and verbatim reply under docs/consult/ with no sealed paths, clean-room sources, secrets,
  excluded author handle or personal details).
```

## What the Layer L2 spec session of 2026-12-13 did

- Specified layer L2 across [`../upstream/spec/L2-FORMAT.md`](../upstream/spec/L2-FORMAT.md),
  [`../upstream/spec/KCBS-KEYS-ABI.md`](../upstream/spec/KCBS-KEYS-ABI.md),
  [`../upstream/spec/kcbs_keys.h`](../upstream/spec/kcbs_keys.h), and L2 additions in `EVS-PLUGIN.md`, `kcbs_evs.h`,
  `KCBX.md`, `kcbx.h`, `STATUS-JSON.md`, `KCBSD-CLI.md`, `KCBS-RECEIVER.md`, `README.md`, and `PROVENANCE.md`.
- Built reproducible vector suites in [`../upstream/vectors/text/`](../upstream/vectors/text/) (`T01`..`T18`),
  [`../upstream/vectors/l2/`](../upstream/vectors/l2/) (`L201`..`L205`), and four KCBX L2 cases (`K08`, `K09`, `R21`,
  `R22`), passing differential black-box checks against `scripts/parse_text_records.py` (no `--extended`) and
  `scripts/group_text_keys.py` (`0` mismatches).
- Passed two independent verification rounds (`VERDICT: accepted`, `0` must, `0` should in round 2; `3ecb49b`,
  `02f66cc`, `d2d94c9`), confirmed by the owner with all ten section 5.4 defaults (`d639b0f`,
  [`owner-decisions-l2-2026-12-13.md`](owner-decisions-l2-2026-12-13.md)), merged into `main`, and pushed.

## Porter reading boundary and deliverables

- Permitted reads (per [`../upstream/spec/README.md`](../upstream/spec/README.md) section 4.2):
  `scripts/group_text_keys.py` (`GPL-2.0-or-later`), `upstream/spec/`, `upstream/vectors/` (synthetic modes only), and
  `upstream/libkcbs-core/include/kcbs.h`.
- Off-limits: all nine clean-room scripts (including `parse_text_records.py`), `scripts/group_key_audit.py` beyond
  `write_g192`, `contrib/kcbsdrm/`, `core/`, PWxDev/KoryoFront code and data, and `/home/user/quarantine`.
- Deliverables under `upstream/libkcbs-keys/` (enabled only with `KCBS_ENABLE_KEYS`):
  - `include/kcbs_keys.h` (identical to `../spec/kcbs_keys.h`), C99 sources, unit/ABI tests, and Makefile targeting a
    scratch build dir in `/tmp` (no `.o`/binaries/`.kmtk` inside `upstream/`).
  - `tools/npz_to_kmtk.py` (`GPL-2.0-or-later`, converting `models/kcbs-text-keys-v1.npz` -> `/tmp/...kmtk` via
    `python3 -I -B`).
  - `PROVENANCE.md` and `PARITY-PROVENANCE.md`.

## Independent verifier and development-group parity checklist

1. Verify `upstream/libkcbs-keys/PROVENANCE.md` lists only permitted Step 5 inputs, 0 clean-room/sealed exposures, and
   matching SPDX `GPL-2.0-or-later` headers across all files.
2. Build cleanly with `gcc` and `clang` (`-std=c99 -Wall -Wextra -pedantic -Werror`), C++11 header compile (`g++`,
   `clang++`), ASan/UBSan, and `kcbs_keys_ctx` platform-model checks.
3. Run all synthetic `text/` (`T01`..`T18`), `l2/` (`L201`..`L205`), `KMTK` malformed/64-bit size checks, and context
   FIFO ring overflow/wrap tests.
4. Run black-box parity on development groups only (no sealed data) comparing `libkcbs-keys` + converted
   `models/kcbs-text-keys-v1.npz` against `scripts/group_text_keys.py` and `scripts/parse_text_records.py` (no
   `--extended`) via `upstream/vectors/blackbox.sh`, writing `upstream/libkcbs-keys/PARITY-PROVENANCE.md`.
