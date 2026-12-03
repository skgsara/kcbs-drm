# B0 addenda

Notes written at or after the freeze. `protocol.md` is immutable from the registration commit.

**Freeze, 2026-12-03.** The registration is the commit that adds `MANIFEST.sha256`, which also adds this file.
- The manifest was written with `scripts/preflight.py --write`: 17 entries, SHA-256 `ae02f5b0…`.
- The registered files are byte-identical to the files hashed in the round-3 code-check receipt, `results/codecheck_postreview.json`, dated 2026-12-01: protocol, scripts and tests, all seven match. They are also identical to the last unregistered snapshot, `56a521d`.
  - Like the earlier drafts the protocol names (`0394a2a`, `0394c66`, `e1fb858`, `141b14e`), `56a521d` registers nothing.
- The repository owner approved the freeze and the B0 run "after E1".
- E1 finished at 09:21:55 UTC. Its summarizer then wrote the completion receipt, `examples/dec01/a3t-v2-e1/results/dev_summary.json`, committed in `3f1fdfe`.
- **Clarifying the E1 guard (no change to it).** E1's summarizer writes the receipt after E1's driver exits. An absent receipt can therefore also mean that E1's run has ended but its summarizer has not yet run. The guard refuses in that case too, which is the intended behaviour.
