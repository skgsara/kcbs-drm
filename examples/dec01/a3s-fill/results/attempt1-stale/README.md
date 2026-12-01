# Superseded: first-attempt code-check outputs (not results)

These four files are the code-check outputs of the first attempt at this design. That attempt was killed by a container restart, and its scripts were edited afterwards. They are kept in the tree by the operator's decision, labelled superseded. Do not cite them as current checks.

- They are byte-identical to the files of the same names under `results/` in commit `0394a2a`. For example: `git show 0394a2a:examples/dec01/a3s-fill/results/codecheck_prior-speech-10g.json`.
- The second attempt's outputs were written over the old paths in `results/`, so git showed those paths as modified, not deleted.
- The current receipts are the `*-postreview.json` files in `results/` (see `protocol.md`, section 13).
- Their one remaining use is in `protocol.md` section 11. `codecheck_prior-speech-10g.json` is the earliest preserved code-check output, and its 59-row plan, the union class `j2hi_inab1` included, equals the current plan.
