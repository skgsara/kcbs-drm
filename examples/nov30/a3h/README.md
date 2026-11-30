# Receipts: plan steps 2–4 of the handoff review (2026-11-30)

These are the four development studies that followed the [review of the HQ blind-recovery
handoff](../../../docs/handoff-review-2026-11-30.md#results-of-plan-steps-24). Each was built by one agent and then
checked by a second agent whose job was to refute it. All four verdicts are **"partly"**. Most numbers reproduce and the main oracle conditions are labelled. But two claims were refuted (beam's smaller-beam "exact sub-simulation" rows; tcx20's "all 256 j10 values give identical \|x\|"), one figure was misreported (decoys' self 0.785, really 0.734), and some wording went further than the receipts. **Each study's `verify/report.md`
lists the corrections, and where it disagrees with the study README, the report holds.** None of this is a registered
or held-out result.

The scripts were written and run in `work/a3h/` (untracked scratch). They import the review's tools from
`work/handoff-check/`, whose receipts are in [../handoff-review](../handoff-review/README.md). To re-run, copy this
directory back to `work/a3h/` and the review's directory back to `work/handoff-check/`. Then:
- regenerate the patched reference copies from the diffs: `tcx20/probe/tools/apply_hooks.py`, and `patch -p1` with
  `hq_probe.diff` and `term.diff` for the HQ probes;
- rebuild the probes and `role0-labelled/libenvdec.so`;
- regenerate the syn-dev streams with `examples/nov30/common/prepare_streams.py`;
- regenerate the review's `.npz` intermediates, for example `synthetic/results/groups.npz` with
  `synthetic/select_groups.py`.

| Directory | Plan step | Question | Verdict and corrected headline | Main receipts |
|---|---|---|---|---|
| `decoys/` | 2 | After the exact gate, can a wrong prefix plus a wrong suffix outscore the truth on continuity? | Partly. The gate does not tell a wrong prefix from a wrong suffix (survivor ratio median 1.00). With the truth in the pool, select-on-prev / accept-if-self made 0 wrong accepts in 26 synthetic cases with competition (12 correct, 14 abstain). One one-byte-off survivor beat the truth on both statistics; the rule abstained. With the true prefix removed, it accepted a wrong key in 1–3 of 25–26 cases, depending on the pool. On 43752489, no nearby wrong-prefix survivor beats the claim. The synthetic results use an oracle front end (true j0..j3, context and role r−1 reference); the real group uses the claimed key in their place | `results/summary.json`, `verify/recompute.json`, `verify/report.md` |
| `beam/` | 2 | Can a pure-HQ pipeline with no GSC frames and no oracle prefix recover whole roles? | Partly. Not as specified. With an oracle previous role: 0/8 recovered, 8 abstentions. Stage 2 lost the truth in 9/9 roles, and in 4/4 reruns seeded with only the true Stage-1 prefix. The 0 wrong accepts in 24 decisions is not a false-accept rate. The README's smaller-beam "exact sub-simulation" rows are wrong | `results/summary.json`, `verify/recheck.json`, `verify/rerun_p1_vs_subsim.json`, `verify/report.md` |
| `a1-value/` | 3 | What do exact HQ bytes buy in A1's steady-state harness, and what do the unresolved fine-gain bits cost? | Partly. With concealment for every uncommitted frame, exact HQ commits cut music equivalent erasure by 5.2–9.5 points (four HQ-sparse sources) and 38.9 points (nov27, 56% HQ); CI above 0 in 5/5. The fine-gain fill costs 1–4% of the gain at frame level and 3–8% under whole-role output. The README's baseline label ("A1 no-recovery policy" for role-1 donor fill) is wrong | `results.json`, `results/rows.json`, `verify/gate_class.json`, `verify/rerun.json`, `verify/report.md` |
| `tcx20/` | 4 | Do HQ's two evidence types (exact termination; continuity on prefix-determined coefficients) exist for TCX20? | Partly. Both exist. Role 1 at L2: true byte first for j5–j8 in 0.78 / 0.87 / 0.82 / 0.68 of items, against A2's best L2 of 0.04 / 0.02 / 0.10 / 0.31. The verifier's blind sequential run got all of j5–j8 right in 50/100 (greedy) and 70/100 (beam width 5) syn-dev role-1 cases. The exact gate is a joint j4–j8 constraint on frames without ctx-HM, weak for j9, none for j10. "All 256 j10 values give identical \|x\|" fails on DEV broadcast (47% of frames) | `results/l2_test.json`, `results/layout_termination.json`, `verify/seq_role1.json`, `verify/j10_absx.json`, `verify/report.md` |

Each study directory has its own README (method, oracle conditions, limits, reproduce commands) and a `verify/`
folder holding the verifier's scripts, receipts, `report.md`, and the raw build and verifier returns in
`workflow_return.json`.

**Not in git:**
- `.npz` intermediates (73 files), among them the per-candidate survivor and score arrays, A1 per-frame metrics and
  the L2 per-item records. The verifier recounts were made from them; their summaries are in the JSON receipts.
- The built `tcx20/probe/tcx_probe` binary and its object files.
- The two patched ETSI files, `tcx20/probe/src/dec_prm.c` and `src/ACcontextMapping_dec.c`. `tcx20/probe/tools/apply_hooks.py`
  regenerates them from the reference source (`work/ref/evs/src/c-code`, TS 26.443); so does `patch -p1` with
  `tcx_probe.diff`. `tcx20/probe/build.py` then checks that they equal reference + diff before compiling. The harness `src/tcx_probe.c` and `src/tcx_probe_hooks.h` are our own code and are included.

The HQ probe harnesses that these scripts build against (`hq_pulse_probe.c`, `hq_probe_hooks.h`) were missing from
the review's receipts. They are now in `../handoff-review/probe/src/` and `../handoff-review/synthetic/probe_term/src/`.

**Sealed data.**
- No sealed task file, syn-test source or transfer data was read, and `build_mask_benchmark.py` was not run.
- `beam/` and `a1-value/` used syn-dev streams only. `tcx20/` used syn-dev streams and the DEV captures
  `nov25-0448+0457-3205-hik` and `nov25-1246-6140-merged` with their key files.
- `decoys/` part (b) read the spent TEST capture `nov26-0500-3205-hl5ntr` for group 43752489, as the review already
  had. Its dump and key file were each read three times: two parses through `load.py` and one SHA-256 hash, not the two
  reads its README lists. About 160 s of test runs are not itemised. It also read derived null statistics
  (`handoff-review/mdct/results/step3.json`).
- The census context figures quoted in `a1-value/` come from the review's census summary, which pooled all local
  archives, the TEST captures included. That is a derived-summary read, not a capture read.
