# TCX20 j5–j8 solver, priced as music (2026-12-05)

What the A3.1-T solver ([`examples/nov30/a3h2/tcx20-pipeline`](../../../nov30/a3h2/tcx20-pipeline)) is *worth* as music,
which no earlier study measured. Development data; syn-dev music streams (`work/phase1/streams/eval`); descriptive;
sealed TEST untouched; v3 frozen. Harness [`policy_price.py`](policy_price.py) → [`policy_price.json`](policy_price.json).

## The two halves of the question

**Is the solver correct?** Measured, and settled, on syn-dev — the only data that can answer it. The solver commits
exact `j5..j8` on hidden role-1 TCX20 roles and abstains otherwise; on syn-dev it committed exact in **72/100** roles
and committed **0** wrong bytes (at `n_gate ≥ 4`: 0/170 wrong `j5..j8`, Rule-of-Three upper bound **1.75 %**). Real
captures carry **no truth for role-1 `j5+`** (the text tail reveals only `j0..j4` of role 1), so the wrong-commit rate
is *unmeasurable on real DEV* — `results/dev_broadcast.json` is eligibility-only (874 base-eligible groups, ~10 276
TCX20 frames; first-step continuity top-1 0.627 / top-5 0.855). This is the same free-truth limit the role-0 pose
works around for quality: hidden bytes have no on-air truth, so correctness is a syn-dev claim and stays one.

**Is the solver worth it?** This is the new measurement. The solver's output is a per-role *decision* — commit or
abstain — so its music value is set by two things: how often it commits, and what a committed role buys. We price the
decided TCX20 tail policy (commit → `j0..j8` exact, `j9`/`j10` random-filled, since erasure-aware decode was killed;
abstain → conceal the whole hidden role) across the commit fraction `f`, decoding through `tcx_ea` against the exact
decode as truth and reading equivalent i.i.d. erasure off each source's calibration.

## Result — end-to-end music equivalent erasure %, mean over 5 sources × 3 draws

| commit fraction `f` | 0.00 | 0.25 | 0.50 | **0.72** | 1.00 |
|---|---|---|---|---|---|
| **e2e** (whole stream a listener hears) | 64.0 | 57.0 | 48.5 | **40.6** | 28.2 |
| hidden-role TCX20 frames only | 68.9 | 62.2 | 55.6 | 50.2 | 41.4 |

- `f = 0` is conceal-all — it reproduces the A1 baseline (64 %), the check that the harness is calibrated.
- `f = 0.72` is the verified syn-dev role-1 commit rate. At it the stream sits at **40.6 %** equivalent erasure, down
  **23 points** from concealment.
- `f = 1.0` (every hidden role committed) reaches **28.2 %** — the floor this policy can reach, and it matches the
  free-truth `j8` ceiling (`randomfill_8` TCX20 29.8 %, [`FREETRUTH.md`](FREETRUTH.md)): with `j0..j8` known and the
  tail random, ~28–30 % is all TCX20 gives.

## Findings

1. **The commit rate is the bottleneck, not per-role quality.** Going from the verified 72 % commit to a perfect
   100 % commit moves the stream only 40.6 → 28.2 %; the per-role content is already near its `j8` ceiling. So the
   lever for better TCX20 music is *committing more roles safely*, i.e. raising the solver's recall at zero wrong —
   not a better concealment or a cleverer tail.

2. **Even perfect commit does not reach good music on its own.** `f = 1.0` lands at 28.2 %, just above the ~25 %
   good-music threshold, because `j9`/`j10` stay random-filled — and `j9` is *barred* (41 % arithmetic-coded, 56 %
   signs), not merely unsolved. Free truth shows the prize behind it (`randomfill_9` TCX20 18.6 %), so good TCX20
   music needs **both** a high-recall `j5..j8` commit **and** a route to `j9` — consistent with the roadmap's TCX20
   row. The `j5..j8` solver is necessary, and by itself gets the stream to the ~28–40 % band, not under 25 %.

3. **The solver's measured operating point is honest and useful.** At 72 % commit / 0 wrong it halves the
   concealment gap (64 → 40.6 %) with a 1.75 %-bounded wrong rate. That is a real, bounded improvement to deploy now;
   the remaining distance to good music is the `j9` barrier, not solver accuracy.

## Status

- **Solver correctness:** verified on syn-dev (0/170 wrong `j5..j8` at `n_gate ≥ 4`, bound 1.75 %); unmeasurable on
  real DEV for lack of hidden-byte truth. No new run needed — this is the established bar.
- **Solver music value:** measured here for the first time (64 → 40.6 % at the verified rate; 28.2 % at full commit).
- **Next for TCX20 good music:** (a) raise commit recall at zero wrong (more gate frames / better continuity model),
  (b) the `j9` barrier — the barred-byte study (`examples/dec05/music`), which is the real gate under 25 %.
