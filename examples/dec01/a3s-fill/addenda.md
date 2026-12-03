# Addenda: mode-aware role-1 fill and A3.S Stage 1 (a3s-fill)

Notes written after the freeze. This file is not pinned by `MANIFEST.sha256` (`protocol.md`, "How the freeze works"). The operator writes the entries, starting with the freeze entry.

## 1. Freeze (2026-12-01, about 06:30 UTC)

- **The freeze commit** is the commit that adds `MANIFEST.sha256` (SHA-256 `06fe0ed34177d7ee84a7fd073855d592763350e73dddbc575d86ddcb41a150a8`, 24 entries).
  - `preflight.py --write` ran on HEAD `56a521d`, with every pinned tracked file committed and unmodified.
  - The strict `preflight.py` check afterwards reported no mismatch.
  - `protocol.md` is `90d73032…`.
- **The last pre-freeze snapshot** is `56a521d`, a work-in-progress commit without a manifest. Its files are byte-identical to the frozen ones. The protocol header lists the earlier snapshots (`0394a2a`, `0394c66`, `e1fb858`, `141b14e`); none of them has a manifest.
- **Section 11 disclosure accepted.** The operator accepts the disclosure that the design phase reproduced A1 on two whole eval streams (`nov27-programme` and `librivox-en-spc160-duringmusic`). The reproduction used only strategies whose values A1 had already published, and it matched `steady.json` to within 1.4e-14. No new strategy was decoded on an eval stream.
- **How the freeze was reached:**
  1. an adversarial design review (`design_review.json`);
  2. three fix rounds, each followed by an independent check;
  3. the final check found all round-3 points addressed, the receipts recording the final hashes of all 24 pinned entries, and its reruns reproducing every receipt.
- **Three nits were left open on purpose.** Fixing any of them would change a pinned file:
  - (a) For a source with a construction FAILED file, the INVALID summary's `failing` lists strategy names, not the failing properties. A write-up cites the FAILED file's own construction report.
  - (b) The refusal messages in `results/codecheck_static-postreview.json` list four scripts as modified since HEAD. That was true when the receipt was made, before `56a521d`.
  - (c) The protocol header does not name `56a521d`; this entry does.
- **The run** waits for three things:
  - E1 has finished: its driver has exited and `examples/dec01/a3t-v2-e1/results/dev_summary.json` exists;
  - the user's go-ahead (protocol header and section 5);
  - no other registered job, B0 included, that would take the total above 3 workers.

**Registered run, 2026-12-03.** E1 finished at 09:21:55 UTC, and its receipt was committed in `3f1fdfe`. Two environment repairs came first. The manifest and the code were not changed.
- **Streams.** The nine eval streams were rebuilt with `examples/nov30/common/prepare_streams.py work/phase1/streams`. Each matches its pinned SHA-256.
- **pystoi.** pystoi 0.4.1 was installed into the system Python with `--no-deps`, so numpy 2.5.3 and scipy 1.18.1 stayed as pinned.
- **Preflight.** Strict preflight then passed, with no mismatches.

`run_fill.py --registered --workers 1` started at 09:30 UTC, beside B0's registered run (1 worker). The total of 2 workers stayed within the memo's cap of 3. All 9 sources finished on their first attempt, by 09:52 UTC. There were no departures and no reruns. `summarize_fill.py --registered` ran once: **valid**, with control C1 at a maximum deviation of 1.4e-14.
- **Part (i): SHIP.**
  - Dm = 3.70, Sa = 0.490 (mode-blind 0.490).
  - Mode-aware is better on 4 of 5 music sources.
  - Cm = +0.34. The A1-style difference of medians is 4.39.
  - Headline flags:
    - ROBUSTNESS: the bootstrap 95% interval of Dm is [−1.76, 5.87] and includes 0 and 3;
    - the dense calibration grid gives a different outcome (NO_SHIP_MUSIC, Dm 2.27) from A1's grid.
  - What SHIP recommends: replacing `role1_donor` with the mode-aware fill, on near-pure content only. `role1_smooth` was not compared. The receiver change is a separate, reviewed change.
- **Part (ii): DROP_J0TO4_ONLY.**
  - No memo small class reaches 0.60 with the donor fill. The best is `j0j2`, at 0.593. Only full `j0to4` reaches it, at 0.747.
  - Consequence: under the memo, speech hidden-byte recovery is dropped and A3.S closes. Reopening it needs a new registration.
  - The December 3 hidden-role listeners (`examples/dec03/live*`) are separate registrations, each with its own freeze and held-out rule.
