# B0 addenda

Notes written at or after the freeze. `protocol.md` is immutable from the registration commit.

**Freeze, 2026-12-03.** The registration is the commit that adds `MANIFEST.sha256`, which also adds this file.
- The manifest was written with `scripts/preflight.py --write`: 17 entries, SHA-256 `ae02f5b0…`.
- The registered files are byte-identical to the files hashed in the round-3 code-check receipt, `results/codecheck_postreview.json`, dated 2026-12-01: protocol, scripts and tests, all seven match. They are also identical to the last unregistered snapshot, `56a521d`.
  - Like the earlier drafts the protocol names (`0394a2a`, `0394c66`, `e1fb858`, `141b14e`), `56a521d` registers nothing.
- The repository owner approved the freeze and the B0 run "after E1".
- E1 finished at 09:21:55 UTC. Its summarizer then wrote the completion receipt, `examples/dec01/a3t-v2-e1/results/dev_summary.json`, committed in `3f1fdfe`.
- **Clarifying the E1 guard (no change to it).** E1's summarizer writes the receipt after E1's driver exits. An absent receipt can therefore also mean that E1's run has ended but its summarizer has not yet run. The guard refuses in that case too, which is the intended behaviour.

**Registered run, 2026-12-03.** One start, at 09:25 UTC, ran `run_b0.py --registered` beside a3s-fill's registered run (1 worker), within the memo's cap of 3. It finished at 09:32 UTC: 138 of 138 runs, every one rc = 0. There were no halts, no retries and no departures. `summarize_b0.py` ran once.
- **Overall: PASS** (reproduction REPRODUCED_I1).
  - v1 reproduces 623/623 (3205) and 365/365 (6140) seedless.
  - R1 equals R1b, and both captures are deterministic.
  - No run made a wrong key.
  - B0 certifies v1's seedless path only.
- **Edit arm: EDIT_NOT_HANDLED** (binding for the v2 decision).
  - 48 of 48 cells are evaluable: 24 HANDLED, 14 FAILED, 10 ONE_SIDED.
  - All 8 decisive cells are evaluable.
  - The predictions agree 31 of 31, where they were definite and evaluable.
- **Session-M signature: REPRODUCED.** It appears in 6 of 6 decisive cells at k ≤ 3.
- **Split arm (descriptive):** 8 SPLIT_HANDLED, 5 SPLIT_FAILED, 3 SPLIT_ONE_SIDED.
- **Consequence (section 5.2):** the memo's order stands.
  - First comes the zero-code per-segment v1 run on session M. It needs the user's OK for the rebuild: network access, a multi-GB restore and the Dream build.
  - If no segment confirms a period, the next step is the one minimal v2. B0's planted-edit captures are then v2's development data.
