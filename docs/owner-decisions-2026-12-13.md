# Owner decisions, 2026-12-13

Decisions the owner made on 2026-12-13 during the continuation session for upstream preparation (spec side, step 2 of
[`upstream-prep-plan-draft-2026-12-11.md`](upstream-prep-plan-draft-2026-12-11.md)). Each entry records the owner's
words and what they change.

## 1. Simplification of `KCBSD-CLI.md` section 3.3

- Asked: whether to replace the derived `n + x` and held-groups prose in
  [`../upstream/spec/KCBSD-CLI.md`](../upstream/spec/KCBSD-CLI.md#L158-L185) section 3.3 with direct horizon-replay
  statements pointing to [`../upstream/spec/KCBS-ABI.md`](../upstream/spec/KCBS-ABI.md) sections 3.4, 4 and 5,
  resolving the round-28 findings (`SIM28-1`, `SIM28-2`, `L128-2`, and the nits on section 3.3).
- Owner's words: "Yes, I approve".
- Effect: agent A simplified section 3.3 as proposed (`7ae5182`), which the independent verifiers accepted with zero
  findings in all three technical lenses of round 29.

## 2. Transcript audit waiver in the Antigravity continuation session

- Asked: after round 29's `writing-cleanroom` verifier raised `WR29-1` because the Antigravity remote runtime does not
  write `.system_generated/logs/transcript.jsonl` to disk and the verifier lacked `sha256sum`-only permission for the
  five scratch check scripts, whether to take option A (waive the programmatic transcript audit for this continuation
  session, record it in [`../upstream/spec/README.md`](../upstream/spec/README.md) section 5.2 and
  [`../upstream/spec/PROVENANCE.md`](../upstream/spec/PROVENANCE.md), apply `WR29-2` to `WR29-4`, and re-run the
  writing and clean-room lens in round 30).
- Owner's words: "yes, let's go ahead with option A".
- Effect: item 31 was added to `upstream/spec/README.md` section 5.2 (`84713af`), `WR29-2` to `WR29-4` were applied,
  and round 30 accepted `writing-cleanroom` with zero must findings, zero should findings and two nits (`WR30-1` and
  `WR30-2`). The WIP labels were dropped at commit `69f27a5`.

## 3. Confirmation of the upstream specification and open-question defaults

- Asked: after rounds 29 and 30 accepted the specification and vectors at commit `69f27a5` (with round-30 nits `WR30-1`
  and `WR30-2` left unapplied per the brief), whether the owner confirms all defaults in
  [`../upstream/spec/README.md`](../upstream/spec/README.md#L130-L352) section 5 and the open design points named for
  review, in particular item 14 (`[documented beyond permission]`), item 18 and stereo output in
  [`../upstream/spec/KCBS-RECEIVER.md`](../upstream/spec/KCBS-RECEIVER.md#L27-L60), item 23 (closed counters and the
  old band), items 3, 7, 22, 24, `IN7-4`, `IN8-1`, per-offer `max_held_groups`, items 26 and 29, and keeping item 17
  deferred.
- Owner's words: "I confirm and I agree with your position", "yes, I confirm", "Sure", and
  "yes, go ahead with the defaults".
- Decided: the L1 specification and test vectors in `upstream/spec/` and `upstream/vectors/` at commit `69f27a5` are
  confirmed as written, with the following points settled for ABI v1:
  - Item 14 (`[documented beyond permission]`): the reading from Dream 2.2.4 and OpenWebRX+ listed in
    `upstream/spec/PROVENANCE.md`, section "Outside sources", is confirmed; no further verification round is needed.
  - Item 18 and stereo output in `KCBS-RECEIVER.md`: keep stereo `COMPLEX_SHORT` output at 48 kHz, keep `demod: yes|no`
    in `--version`, propose a dedicated OpenWebRX+ mode upstream when step 8 reaches that host, and keep the `dream`
    link name for local testing.
  - Item 23 (closed counters and old band in `KCBS-ABI.md`): keep the current ABI v1 rules as written rather than
    adding options (a) to (d); `reserved[0]` in `kcbs_config` remains free if a configurable band width is needed later.
  - Items 3, 7, 22, 24, `IN7-4`, `IN8-1` and per-offer `max_held_groups`: keep as written (`W = 4`, `E = 512`,
    `T = 512`, `N = 4`; 64-group gap fill limit and per-previous-group comparison; bit masking and dropping refused
    records in `kcbsd`; KCBX trust and resource limits; section 7.2 eviction order excluding the added group;
    record-then-packet offer order; per-offer limit checks).
  - Remaining section 5.1 items (1, 2, 4 to 6, 8 to 13, 15, 16 and 19 to 21) and section 5.2 items (25 to 31, including
    GPL-2.0-or-later vector tools with MIT KCBX/EVS vectors in item 26 and agent B running the vector generators in
    synthetic modes in item 29): keep as written.
  - Item 17 (role-1 fill and treatment inside music): remains deferred to layers L2 and L3 and the pending D1b (i)
    amendments; L1 defines no fill policy and `libkcbs-core` does not depend on it. Under owner decision D2, the two
    RR1 sentences from line 15 of
    [`role1_report_3205.txt`](../examples/dec05/m1-capture/results/role1/role1_report_3205.txt) and
    [`role1_report_6140.txt`](../examples/dec05/m1-capture/results/role1/role1_report_6140.txt):

    > The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

    > The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

  - Round-30 nits `WR30-1` and `WR30-2` in `upstream/spec/PROVENANCE.md` stay unapplied.

## 4. Status update, merge to `main`, push and next session (`libkcbs-core`)

- Asked: whether to update the `"not yet reviewed by the owner"` status lines, merge branch
  `antigravity/upstream-spec-r29` into `main` as a merge commit, push `main` and draft the agent B handoff brief for
  step 3 (`libkcbs-core` in C99).
- Owner's words: "Yes, sure, so after this session, please update documentations, commit and merge and push if
  applicable, and give me the prompt for next session. make sure the agent understand the goal of this project, the
  roadmap, the next step, and I'll use antigravity for next session." and "yes, let it updated and merge into main, and
  let's draft the agent B handoff brief next".
- Decided: update the documentation and spec status lines to record owner confirmation on 2026-12-13, merge into `main`
  as a merge commit without a pull request, push `main` to `origin`, and prepare
  `docs/next-session-libkcbs-core-2026-12-13.md` for the next Antigravity session (step 3: agent B implements
  `libkcbs-core` in C99 from `upstream/spec/` and `upstream/vectors/` only, followed by agent C parity against the
  black-box oracle on `dumps/*.msc.bin` and the vectors).

## What these decisions do not change

- Frozen and hash-pinned M1 files (`scripts/group_text_keys.py`, `core/`, listener v3, `examples/dec03/`, `models/`,
  `examples/dec05/m1-capture/`) and all registered M1 numbers stay unchanged.
- The role-1 fill policy row stays unchanged until amended under a fresh registration (D2).
- The pending D1b (i) amendments, D4 block-3 cell recovery, and any upstream maintainer contact under D8 still wait for
  separate owner approval.
