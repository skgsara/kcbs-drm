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
