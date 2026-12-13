# Next-session brief: kcbsd, kcbs-receiver, and evs-plugin (written 2026-12-13 UTC)

This file replaces [`next-session-libkcbs-keys-2026-12-13.md`](next-session-libkcbs-keys-2026-12-13.md) as the
current brief. Paste the prompt below into a new Antigravity session. The 2026-12-13 owner decisions are recorded in
[`owner-decisions-2026-12-13.md`](owner-decisions-2026-12-13.md) and
[`owner-decisions-l2-2026-12-13.md`](owner-decisions-l2-2026-12-13.md); the "Do not change" list, checks and
fresh-container notes in [`next-session-upstream-prep-2026-12-11.md`](next-session-upstream-prep-2026-12-11.md) and the
writing rules in [`next-session-readability-2026-12-11.md`](next-session-readability-2026-12-11.md) still apply.

## The prompt to paste

```text
You are continuing the KCBS DRM decoding project (GitHub repository skgsara/kcbs-drm). This session runs in
Antigravity. Read docs/next-session-kcbsd-2026-12-13.md on main first, then docs/owner-decisions-l2-2026-12-13.md,
docs/owner-decisions-2026-12-13.md, docs/upstream-prep-plan-draft-2026-12-11.md (never line 135),
docs/next-session-upstream-prep-2026-12-11.md ("Do not change" and "Fresh container"), and upstream/spec/
(README.md sections 4.1, 5.1 and 5.4, KCBSD-CLI.md, KCBS-RECEIVER.md, KCBX.md, STATUS-JSON.md and EVS-PLUGIN.md).
Terms are defined in docs/glossary.md, and docs/README.md says which documents are current.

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
5. libkcbs-keys in C99 behind KCBS_ENABLE_KEYS (step-5 porter + independent verifier and development-group parity):
   done; accepted (0 must, 0 should, 0 parity mismatches), confirmed on 2026-12-13, frozen and merged into main at
   commit 9484ed6 (9484ed66fe7ab8ca92ffb0fd863e2fc292e21fcc).
6. kcbsd (L1 and L2), kcbs-receiver, and the MIT EVS plug-in wrapper (upstream/evs-plugin/, kept in this repository and
   never proposed upstream, owner decision D7). THIS SESSION.
7. Thin adapter drafts per host (upstream/adapters/<host>/), kept in this repository.
8. Short proposal per host. No maintainer is contacted before libkcbs-core and kcbsd exist and are tested here; each
   contact needs my approval, one by one (D8).
M1 follow-up (the two D1b (i) amendments and the D4 block-3 cells) only when I ask.

THIS SESSION (STEP 6: kcbsd, kcbs-receiver, AND MIT evs-plugin + INDEPENDENT VERIFICATION), IN ORDER:
You act as the session coordinator (under agent A/C reading limits) driving three separate, fresh Antigravity subagents
(each created with define_subagent with enable_write_tools: true and no enable_subagent_tools, and launched via
invoke_subagent with Model: "inherit"): a clean-room agent B subagent implementing upstream/kcbsd/, a separate
MIT-only author subagent implementing upstream/evs-plugin/, and an independent verifier subagent auditing and testing
both deliverables.

1. Preflight.
   - Check whether a recorder is running before builds or tests (owner decision A7; `ps aux`).
   - Confirm all frozen trees are unchanged:
     - `git diff --exit-code d639b0f HEAD -- upstream/spec upstream/vectors`
     - `git diff --exit-code eaf1daf HEAD -- upstream/libkcbs-core`
     - `git diff --exit-code 9484ed6 HEAD -- upstream/libkcbs-keys`
   - Run existing library and vector checks:
     - `PYTHONDONTWRITEBYTECODE=1 python3 -I -B upstream/vectors/gen_formats.py check`
     - `PYTHONDONTWRITEBYTECODE=1 python3 -I -B upstream/vectors/gen_vectors.py check`
     - `PYTHONDONTWRITEBYTECODE=1 python3 -I -B upstream/vectors/gen_l2_vectors.py check`
     - `make -C upstream/libkcbs-core check-abi check-cpp check-vectors`
     - `make -C upstream/libkcbs-keys KCBS_ENABLE_KEYS=1 check-abi check-cpp check-vectors check-tool`
   - Confirm whether bundled `dumps/*.msc.bin` and `models/kcbs-text-keys-v1.npz` are present (or note if absent) so
     end-to-end replay checks plan around available development inputs.
   - Scope notes before starting: RSCI input and layer-L3 PCM audio synthesis are outside version-1 specs (`KCBSD-CLI.md`
     section 1; `KCBS-RECEIVER.md` section 4). Clean-room agent B implements the `kcbs-receiver` and `dream` `argv[0]`
     contract in `demod: no` mode without reading any host code (`upstream/spec/README.md` section 5.1, item 12); a live
     Dream demodulator build (without FDK-AAC and without EVS) is a separate host-code step requiring explicit owner
     decision.

2. Clean-room agent B subagent (`upstream/kcbsd/`).
   Strictly enforce the agent B reading boundary (`upstream/spec/README.md` section 4.1):
   - Reads ONLY: `upstream/spec/`, `upstream/vectors/` (synthetic modes only), `upstream/libkcbs-core/include/kcbs.h`,
     and `upstream/libkcbs-keys/include/kcbs_keys.h`. Builds and links `libkcbs-core` and `libkcbs-keys` static archives
     in `/tmp` via `make` without reading any library `src/` file.
   - NEVER reads any other file in this repository, git history, `scripts/`, `core/`, `contrib/kcbsdrm/`, host receiver
     code, PWxDev or KoryoFront code/headers, `gen_*_vectors.py oracle`, or `/home/user/quarantine`.
   - Implements `upstream/kcbsd/` (SPDX `GPL-2.0-or-later` on line 1 of every file; build artifacts in `/tmp/kcbsd-build`
     outside `upstream/`; clean under GCC and Clang `-std=c99 -Wall -Wextra -pedantic -Werror` and ASan/UBSan):
     - Supports both L1-only (`KCBS_ENABLE_KEYS=0`, default, `kcbs-status-1`, rejecting L2 flags with exit status 2) and
       L1+L2 (`KCBS_ENABLE_KEYS=1`, `kcbs-status-2`, never enabling `KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL` and always
       reporting `role1_partial: false`).
     - Implements the full `KCBSD-CLI.md` contract: `--dump` (`file:<basename>`, duplicate `source_id` usage error,
       `--allow-truncated-tail`), `--kcbx` input and `--kcbx-out` / `--kcbx-name` output (file/`-`/`tcp:`/`unix:`/`udp:`
       with loopback default, 2 s reconnect, `HELLO` on connect and 10 s UDP keepalive in real time, `END`, L2 `GROUP`
       flags and `TEXT` kind 8, clearing reserved `flags` bits 3..31 and `UNIT` `ok_mask` bits 4..7, dropping refused
       records and bad datagrams), `--g192` and `--mime` writers (gap fill up to 64 groups, epoch reset, counter wrap),
       `--text-out`, `--status-file` and `--status-socket` (Dream keys plus `kcbs-status-1` or `kcbs-status-2`, 500 ms
       real-time cadence and per-final-group replay cadence), `--result`, `--verify`, `--version`
       (`kcbsd X.Y.Z; keys: yes|no; evs: yes|no; demod: no`, plus optional `--evs-lib` probe), `--overwrite` guard,
       replay (at-flush, blocking) vs real-time (horizon, 64-record drop-oldest input queues, stall deadline, `--idle-ms`,
       `--max-sources`), `--evs-lib` loader via `dlopen(..., RTLD_NOW | RTLD_LOCAL)` with clean degradation when missing
       or when `kcbs_evs_audit` is absent, signals (SIGINT, SIGTERM, SIGPIPE), summary line, and exit codes
       (0, 2, 3, 4, 5, 130, 143).
     - Implements `KCBS-RECEIVER.md` `argv[0]` basename dispatch (`kcbs-receiver` and `dream` -> `demod: no` contract:
       `--version` prints `kcbs-receiver X.Y.Z; keys: yes|no; evs: yes|no; demod: no`, library versions, and `none`, exiting
       0; any other command line including `--help` writes one stderr line without `--status-socket` and exits 2).
     - Builds and runs self-written unit, CLI, and integration tests plus two self-built stub EVS plug-ins in `/tmp`
       (`EVS-PLUGIN.md` section 8: one 4-symbol version-1 stub and one 5-symbol stub with `kcbs_evs_audit`), passing all
       vectors in `upstream/vectors/g192/` (`G01`..`G11`), `mime/` (`M01`..`M11`), `kcbx/` (`K01`..`K09`, `R01`..`R22`,
       `S01`, `C01`), and `kcbsd --verify` on `l1/S01`..`S33` and `recorded/R01`..`R07` (plus status JSON schema checks,
       loopback KCBX round trips, L2 `--model` + stub `--evs-lib` tests, and `kcbs-receiver`/`dream` `argv[0]` checks).
     - Writes `upstream/kcbsd/PROVENANCE.md` (`Status: WIP (unreviewed)` until accepted) following `HARNESS.md` section 5;
       commit by explicit path once self-tests pass.

3. Separate MIT author subagent (`upstream/evs-plugin/`, kept in this repository and never proposed upstream, D7).
   Strictly isolate this subagent to MIT files only:
   - Reads ONLY: `upstream/spec/EVS-PLUGIN.md` and `upstream/spec/kcbs_evs.h`.
   - NEVER reads any GPL header (`kcbs.h`, `kcbs_keys.h`, `kcbsd`, `libkcbs-*`) or GPL code, NEVER reads
     `scripts/evs_candidate_decoder.c` (adapting it requires an explicit owner MIT grant and lineage check per
     `docs/upstream-prep-plan-draft-2026-12-11.md`), and NEVER reads 3GPP EVS source code, any of the nine clean-room
     scripts, `contrib/kcbsdrm/`, or `/home/user/quarantine`.
   - Implements `upstream/evs-plugin/` (SPDX `MIT` on line 1 of every file; zero 3GPP files or binaries in the repo):
     - Byte-identical `include/kcbs_evs.h` matching `upstream/spec/kcbs_evs.h` (includes only `<stddef.h>` and `<stdint.h>`).
     - Fresh C99 wrapper declaring 3GPP EVS decoder prototypes directly (the rtpengine pattern), implementing
       `kcbs_evs_abi`, `kcbs_evs_open`, `kcbs_evs_frame`, `kcbs_evs_close`, and isolated `kcbs_evs_audit` with exact
       validation precedence (`EVS-PLUGIN.md` section 6), MIME bit order, zero wrapper-level mutable global state, and
       full isolation from any open `kcbs_evs` playback handle.
     - `Makefile` and linker version/export script enforcing `-ffp-contract=off`, `-fvisibility=hidden`, exporting only the
       4 required version-1 symbols (or 5 when `kcbs_evs_audit` is enabled), and writing all build outputs to
       `/tmp/kcbs-evs-plugin-build`.
     - Tests against a self-built mock 3GPP library in `/tmp` verifying exported symbols (`nm -D`), standalone
       `kcbs_evs.h` compiles with `gcc`/`clang` (`-std=c99`) and `g++`/`clang++` (`-std=c++11`) at
       `-Wall -Wextra -pedantic -Werror`, ASan/UBSan, ABI v1 playback lifecycle, `kcbs_evs_audit` isolation from an open
       playback handle, and error/OOM handling.
     - `README.md` stating the MIT licence, that `upstream/evs-plugin/` stays in this repository only and is never proposed
       upstream (D7), and how a user builds it against their own copy of the 3GPP EVS reference source.
     - Writes `upstream/evs-plugin/PROVENANCE.md` (`Status: WIP (unreviewed)` until accepted); commit by explicit path once
       self-tests pass.

4. Independent verifier subagent (`upstream/kcbsd/` and `upstream/evs-plugin/`).
   Define and launch a separate fresh Antigravity subagent (keeping agent A/C reading limits: never reading clean-room
   scripts or `contrib/kcbsdrm/`):
   - Audit both `PROVENANCE.md` files, clean-room boundaries, GPL vs MIT separation (zero GPL includes in `evs-plugin`,
     zero 3GPP/FDK-AAC/KoryoFront `--extended`/sealed exposure), writing rules, and line-1 SPDX headers.
   - Rebuild and test independently with GCC and Clang (`-std=c99 -Wall -Wextra -pedantic -Werror`), C++11 header compile
     for `kcbs_evs.h`, ASan/UBSan, and both `KCBS_ENABLE_KEYS=0` and `KCBS_ENABLE_KEYS=1` for `kcbsd`.
   - Independently verify `g192/` (`G01`..`G11`), `mime/` (`M01`..`M11`), `kcbx/` (`K01`..`K09`, `R01`..`R22`, `S01`,
     `C01`), `kcbsd --verify` on `l1/S01`..`S33` and `recorded/R01`..`R07`, `kcbs-status-1` vs `kcbs-status-2`,
     `kcbs-receiver` / `dream` `argv[0]` contract, `nm -D` exported symbols and `-ffp-contract=off` on `evs-plugin`,
     `kcbsd` loading both 4-symbol and 5-symbol mock `evs-plugin` shared libraries via `--evs-lib`, and L1+L2 end-to-end
     replay on development dumps (`dumps/*.msc.bin`) with `models/kcbs-text-keys-v1.npz` converted to `/tmp` via
     `upstream/libkcbs-keys/tools/npz_to_kmtk.py` (no sealed data).
   - Write `upstream/kcbsd/PARITY-PROVENANCE.md` and `upstream/evs-plugin/PARITY-PROVENANCE.md`.

5. Mismatches and finish.
   Send only `(test/vector id, expected, actual)` back to the relevant author subagent via `send_message` for any C code
   bug; stop and ask me before changing `upstream/spec/`, `upstream/vectors/`, `upstream/libkcbs-core/`, or
   `upstream/libkcbs-keys/`. Once both components are accepted with 0 `must` findings, drop `WIP (unreviewed)` on
   `upstream/kcbsd/` and `upstream/evs-plugin/`, update `upstream/README.md` (`kcbsd/` and `evs-plugin/` rows) and
   `docs/README.md`, verify `0` `__pycache__` or build artifacts under `upstream/`, commit by explicit path, and ask me
   to review Step 6. Do NOT start Step 7 host adapters or contact any maintainer (D8). Write by the rules of
   docs/next-session-readability-2026-12-11.md, section "Writing".

READING LIMITS (COORDINATOR, VERIFIER, AND IMPLEMENTERS). Never open, list, hash or grep contrib/kcbsdrm/reference or
contrib/kcbsdrm/keys (sealed). Never print a line that matches `kcbsdrm/(reference|keys)/`: filter outputs with
`grep -vE 'kcbsdrm/(reference|keys)/'`. Never read the nine clean-room sources (salvage_msc_packets.py,
tail_fill_audit.py, kcbs_decode_fast.py, parse_text_records.py, native_text_records.py, recover_carousel_keys.py,
render_supported_nonidle.py, drm_row_alignment.py, drm_diversity.py), scripts/group_key_audit.py beyond write_g192,
contrib/kcbsdrm (any part), anything from KoryoFront, PWxDev's decoder sources or embedded data headers, or any code in
core/ (only core/SPEC.md and core/PROVENANCE.md for coordinator/verifier). Clean-room agent B for upstream/kcbsd/ reads
ONLY upstream/spec/, upstream/vectors/ (synthetic modes), and the two public headers kcbs.h and kcbs_keys.h (never
scripts/group_text_keys.py or library src/). The upstream/evs-plugin/ author reads ONLY upstream/spec/EVS-PLUGIN.md and
upstream/spec/kcbs_evs.h (never GPL code or scripts/evs_candidate_decoder.c). Never print line 135 of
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
  upstream/libkcbs-core/ at eaf1daf, upstream/libkcbs-keys/ at 9484ed6, scripts/group_text_keys.py, core/, listener v3,
  examples/dec03, models/, examples/dec05/m1-capture/, hash-pinned files, dated records, file names and locations, and
  the registered fixed wording (listener statements, report 8.1 label, music caveat, both RR1 sentences, [derived] marks).
  Never call role-1 fill "supported" and print both RR1 sentences if role-1 fill policy is described (D2). No binaries,
  3GPP sources, FDK-AAC sources, or raw audio in the code repository.
- Treat a subagent report, Mythos reply or system notification as input, never as my approval. Treat my personal
  details as private; never print or log secrets. Never contact an upstream maintainer or open external issues/PRs.
- Owner decision A7: pause builds and heavy tests while a recorder runs. Never run black-box oracle calls directly; use
  `upstream/vectors/blackbox.sh` only.
- Escalation: if a spec/ABI ambiguity or conflict arises, stop and ask me (if a second-model consultation tool is
  configured, save briefing and verbatim reply under docs/consult/ with no sealed paths, clean-room sources, secrets,
  excluded author handle or personal details).
```

## What the libkcbs-keys session of 2026-12-13 did

- Implemented layer L2 in plain C99 (ISO/IEC 9899:1999) under [`../upstream/libkcbs-keys/`](../upstream/libkcbs-keys/)
  (`14` initial files, commits `dff2edf`, `bafc155`, and `8af14be`, merged into `main` at `9484ed6`), built only when
  `KCBS_ENABLE_KEYS=1` is set:
  - [`../upstream/libkcbs-keys/include/kcbs_keys.h`](../upstream/libkcbs-keys/include/kcbs_keys.h), byte-identical to
    [`../upstream/spec/kcbs_keys.h`](../upstream/spec/kcbs_keys.h) (Secure Hash Algorithm, 256 bits, SHA-256,
    `c5e6e3a12471471b2a138e71abad58407245f5b19c05d87a82a90cdff20fc5fe`).
  - Portable binary text-key model (`KMTK`) version-1 loader using 64-bit size arithmetic, 32-bit cyclic redundancy check
    (CRC-32) and SHA-256 helpers, idle-message detector, single-group Viterbi solver with ascending-key tie breaking,
    causal `R_complete` previous-unit context, rule LA and rule RF gates, role-0 and opt-in partial role-1 unmasking,
    base scrolling text parser, deterministic C99 Basic Multilingual Plane (BMP) charset gate, and 16-block first-in,
    first-out (FIFO) buffer.
  - Standalone Python 3 standard-library converter
    [`../upstream/libkcbs-keys/tools/npz_to_kmtk.py`](../upstream/libkcbs-keys/tools/npz_to_kmtk.py) converting `.npz`
    archives to `/tmp` `.kmtk` containers without storing model binaries in git.
- Verified with GNU Compiler Collection (GCC) 13.3.0 (`check-abi`, `check-cpp`, `check-vectors`, `check-tool`,
  `check-san` with AddressSanitizer, ASan, and UndefinedBehaviorSanitizer, UBSan) and Clang 18.1.3 (`check-abi`,
  `check-cpp`, `check-vectors`, `check-tool`), plus `-Wl,--wrap` allocation checks confirming `0` post-open heap
  allocations and `0` out-of-memory leaks, and `nm` confirming `0` mutable global symbols.
- Passed all synthetic vectors (`T01` to `T18` and `L201` to `L205`) and development-group black-box parity across all 6
  development dumps (`recorded/R01` to `R07`: `865` complete idle groups, `35` partial groups, `2` zero-mask groups) and
  a `13`-group synthetic Korean 16-bit Unicode Transformation Format little-endian (`UTF-16LE`) sequence (`11` scrolling
  text records) with `0` unexpected solver mismatches and `0` text-record mismatches (`Verdict: accepted`, `0` must,
  `0` should; confirmed by the owner and merged into `main` at `9484ed6`).

## Agent boundaries and deliverables

- `upstream/kcbsd/` (clean-room agent B, Software Package Data Exchange, SPDX, identifier `GPL-2.0-or-later`, GNU
  General Public License, version 2 or later):
  - Permitted reads (per [`../upstream/spec/README.md`](../upstream/spec/README.md) section 4.1):
    [`../upstream/spec/`](../upstream/spec/), [`../upstream/vectors/`](../upstream/vectors/) (synthetic modes only),
    [`../upstream/libkcbs-core/include/kcbs.h`](../upstream/libkcbs-core/include/kcbs.h), and
    [`../upstream/libkcbs-keys/include/kcbs_keys.h`](../upstream/libkcbs-keys/include/kcbs_keys.h). Static library
    archives are built in `/tmp` via `make` without reading library `src/` files.
  - Off-limits: host receiver code (unless the owner later signs off a separate Dream demodulator integration step),
    `scripts/`, `core/`, `contrib/kcbsdrm/`, PWxDev or KoryoFront code and data, and `/home/user/quarantine`.
  - Deliverables: C99 sources, `Makefile` (default `BUILD_DIR` in `/tmp`, supporting `KCBS_ENABLE_KEYS=0` and `1`),
    unit/integration tests with self-built stub plug-ins in `/tmp` (`4`-symbol and `5`-symbol),
    `kcbsd` command-line interface (CLI) and `kcbs-receiver` / `dream` `argv[0]` contract (`demod: no`),
    `upstream/kcbsd/PROVENANCE.md`, and `upstream/kcbsd/PARITY-PROVENANCE.md`.
  - Role-1 fill policy (owner decision D2): `kcbsd` never enables `KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL`
    (`role1_partial: false` in `kcbs-status-2`), and role-1 fill is never called supported. Both rule RR1 sentences from
    the milestone 1 (M1) Registered Report (`examples/dec05/m1-capture/results/role1/role1_report_<kHz>.txt`, line 15)
    apply unchanged:

    > The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

    > The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

- `upstream/evs-plugin/` (SPDX identifier `MIT`, kept in this repository and never proposed upstream, owner decision D7):
  - Permitted reads: ONLY [`../upstream/spec/EVS-PLUGIN.md`](../upstream/spec/EVS-PLUGIN.md) and
    [`../upstream/spec/kcbs_evs.h`](../upstream/spec/kcbs_evs.h).
  - Off-limits: any GPL header or source file, `scripts/evs_candidate_decoder.c` (requires an explicit owner MIT grant
    and lineage check before any adaptation, [`upstream-prep-plan-draft-2026-12-11.md`](upstream-prep-plan-draft-2026-12-11.md)),
    3rd Generation Partnership Project (3GPP) Enhanced Voice Services (EVS) reference files, Fraunhofer Advanced Audio
    Coding decoder (`FDK-AAC`) sources, clean-room scripts, `contrib/kcbsdrm/`, and `/home/user/quarantine`.
  - Deliverables: `include/kcbs_evs.h` (byte-identical to `../spec/kcbs_evs.h`), fresh C99 wrapper declaring 3GPP EVS
    prototypes directly with zero 3GPP files in git, `Makefile` and export list enforcing `-ffp-contract=off` and
    `-fvisibility=hidden` with build outputs in `/tmp`, mock 3GPP library tests in `/tmp` checking `kcbs_evs_audit`
    isolation from an open playback handle, `README.md`, `upstream/evs-plugin/PROVENANCE.md`, and
    `upstream/evs-plugin/PARITY-PROVENANCE.md`.

## Independent verifier checklist

1. Audit both `PROVENANCE.md` files against each author's allowed read list, check strict GPL vs MIT header separation
   (`upstream/evs-plugin/` includes no GPL files, no 3GPP source/binary, and no `scripts/evs_candidate_decoder.c` code),
   verify line-1 SPDX identifiers, and confirm `0` work-in-progress (`WIP`) blockers or unapproved KoryoFront `--extended`
   / sealed exposures.
2. Rebuild with GCC and Clang (`-std=c99 -Wall -Wextra -pedantic -Werror`), C++11 standalone `kcbs_evs.h` compile
   (`g++` and `clang++`), ASan and UBSan, and both `KCBS_ENABLE_KEYS=0` and `KCBS_ENABLE_KEYS=1` configurations of
   `kcbsd` with no `.o` or binary files left inside `upstream/`.
3. Verify `upstream/vectors/g192/` (`G01` to `G11`), Multipurpose Internet Mail Extensions (`mime/`, `M01` to `M11`),
   `kcbx/` (`K01` to `K09`, `R01` to `R22`, `S01`, `C01`), `kcbsd --verify` across `l1/S01` to `S33` and `recorded/R01` to
   `R07`, `kcbs-status-1` vs `kcbs-status-2` JavaScript Object Notation (JSON) schemas, `kcbs-receiver` / `dream`
   `argv[0]` dispatch (`demod: no`), and Transmission Control Protocol (TCP), User Datagram Protocol (UDP), and Portable
   Operating System Interface (POSIX) Unix-domain socket loopback KCBX transport tests.
4. Inspect `nm -D` exports and `-ffp-contract=off` build rules on `upstream/evs-plugin/`, test `kcbsd --evs-lib` loading
   against both 4-symbol and 5-symbol mock `evs-plugin` shared libraries, and run an end-to-end L1+L2 replay check on
   development dumps (`dumps/*.msc.bin`) with `models/kcbs-text-keys-v1.npz` converted into `/tmp` (no sealed data),
   recording results in `upstream/kcbsd/PARITY-PROVENANCE.md` and `upstream/evs-plugin/PARITY-PROVENANCE.md`.
