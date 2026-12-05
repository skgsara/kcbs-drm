# TCX20 j5–j8 solver, priced as music (2026-12-05)

What the A3.1-T solver ([`examples/nov30/a3h2/tcx20-pipeline`](../../../nov30/a3h2/tcx20-pipeline)) is *worth* as music,
which no earlier study measured. Development data; syn-dev music streams (`work/phase1/streams/eval`); descriptive;
sealed TEST untouched; v3 frozen.

> **Correction (2026-12-05, Mythos reply — [`docs/consult/mythos-evening-reply-2026-12-05.md`](../../../../docs/consult/mythos-evening-reply-2026-12-05.md)).**
> The first pricing ([`policy_price.py`](policy_price.py) → the "64.0 → 40.6 → 28.2 %" table below, kept for the
> record) priced an **idealized** policy: it committed roles 1, 2 **and** 3 and left the HQ/ACELP words of a
> committed role **exact** — crediting a roles-2–3 solver that E2 stopped, free exact HQ, and syn-dev's
> near-universal eligibility. **None of that exists.** The deployable policy is role-1-only, with the role's
> non-TCX words concealed, at broadcast eligibility; it is re-priced in
> [`policy_price_r1.py`](policy_price_r1.py) → [`policy_price_r1.json`](policy_price_r1.json) and reads **~62 %
> equivalent erasure — about 2–3 points off concealment (64.6 %)**, not 40.6 %. **Finding 3 of this memo is
> withdrawn** (see below). The 40.6 %/28.2 % figures are **not deployable** and must not be cited; nor is
> f≈0.78 / 36–37 %.

## The two halves of the question

**Is the solver correct?** Measured, and settled, on syn-dev — the only data that can answer it. The solver commits
exact `j5..j8` on hidden role-1 TCX20 roles and abstains otherwise; on syn-dev it committed exact in **72/100** roles
and committed **0** wrong bytes (at `n_gate ≥ 4`: 0/170 wrong `j5..j8`, Rule-of-Three upper bound **1.75 %**).

**Correction to an earlier overstatement (Mythos correction 3):** the wrong-commit rate is **not** "unmeasurable on
real DEV." E1 measured exactly it on real DEV with **role 0 posed as role 1** (role 0 has free text-tail truth):
**738/738 adapter decisions exact at `m = 5–7`** (`examples/dec01/a3t-v2-e1/results/dev_summary.json`). The real
limits are *freshness* (that pose reuses DEV TCX20 role-0 content) and the *80 ms pose geometry* (which makes recall
conservative while leaving the gate statistics exact), **not** an absence of truth. So the registered real-broadcast
wrong-commit bound (M1 condition 4) needs **a fresh capture under a frozen protocol — nothing more.** (`dev_broadcast.json`
is eligibility-only only for the *live broadcast solver run*, a different thing from this accuracy measurement.)

**Is the solver worth it?** This is the new measurement. The solver's output is a per-role *decision* — commit or
abstain — so its music value is set by two things: how often it commits, and what a committed role buys. We price the
decided TCX20 tail policy (commit → `j0..j8` exact, `j9`/`j10` random-filled, since erasure-aware decode was killed;
abstain → conceal the whole hidden role) across the commit fraction `f`, decoding through `tcx_ea` against the exact
decode as truth and reading equivalent i.i.d. erasure off each source's calibration.

## Result — the deployable figure (role-1-only, non-TCX concealed)

[`policy_price_r1.py`](policy_price_r1.py) prices only what exists: a **role-1** `j5..j8` committer. A committed
role-1 group gets its TCX20 words at `j0..j8` exact + `j9/j10` random-filled; the role's **non-TCX (HQ/ACELP) words
are concealed** (no solver); roles 2 and 3 are always concealed; role 0 is exact. The commit fraction of role-1
groups is read at the broadcast operating point — census eligibility `T6` (**0.52** at 3205 / **0.34** at 6140 kHz,
the DEV mode-byte pattern) times the solver recall **≈0.78**, i.e. `f1 ≈ 0.27–0.41`.

| `f1` = role-1 groups committed | 0.00 | **0.27** | **0.41** | 0.50 | 0.78 | 1.00 |
|---|---|---|---|---|---|---|
| e2e equivalent erasure % (LSD 50–8 kHz) | 64.6 | **63.0** | **61.9** | 61.3 | 59.6 | 57.9 |

**Deployable e2e equivalent erasure ≈ 61.9–63.0 %** at the broadcast operating point — **about 2–3 points off
concealment (64.6 %)**, not the 23 points the first pricing implied. (ESR eq-erasure is off-scale at these
near-conceal operating points — the stream is >75 %-equivalent even in ESR; raw ESR is in the JSON. Mythos
correction 2: read equivalent erasure only in its 0–50 % range.) This matches Mythos's independent estimate of
~59–61 %.

*For the record,* the first harness ([`policy_price.py`](policy_price.py) → [`policy_price.json`](policy_price.json))
swept an idealized policy (roles 1+2+3 committable, HQ/ACELP left exact, syn-dev eligibility) and read 64.0 → 40.6
(f=0.72) → 28.2 (f=1.0); those numbers are retained only to show the size of the correction and **are not cited**.

## Findings

1. **The role-1 TCX20 committer is worth ~2–3 points of equivalent erasure at the stream, at broadcast
   eligibility** — a small, real improvement, not a halving of the concealment gap. The ceiling is set by how
   little of the stream a role-1-only committer touches (one hidden role in three, times broadcast eligibility
   times recall → an effective `f ≈ 0.10–0.15` over the three hidden roles), *and* by the barred tail.

2. **Per-role quality is near its `j8` ceiling; the stream-level lever is reach, not the tail.** With `j0..j8`
   known and `j9/j10` random, a committed role is about as good as this policy can make it; what limits the stream
   is that roles 2–3 have no solver (stopped) and `j9` cannot be verified (below). A cleverer tail does not help —
   erasure-aware decode is out (`README.md`).

3. *(withdrawn — Mythos correction 1).* ~~"At 72 % commit / 0 wrong it halves the concealment gap (64 → 40.6 %)…
   a real, bounded improvement to deploy now."~~ The 40.6 % rested on the idealized policy; the deployable figure is
   ~62 % (≈2–3 points). The solver's correctness bound (0/170 wrong, 1.75 %) stands; only the *music-value* claim
   is corrected.

4. **`j9` is unverifiable with today's evidence (not absent), and it caps the cheap IQ-only path.** `j9` is ~41 %
   arithmetic-coded magnitude + ~56 % signs; on broadcast the exact gate supplies no `j9` evidence (a wrong `j9`
   passes 60–72 % of frames) and `j10` is blind. Free truth *orders* the prize behind it (`randomfill_9` below
   `randomfill_8`), but those are per-class pose numbers, not stream absolutes. A same-performance **reference**
   recovers the signs (257/259, Nov 27), so the escape hatch is a new evidence type or the optional non-IQ-only
   two-signal mode — not brute search.

## Status

- **Solver correctness:** verified on syn-dev (0/170 wrong `j5..j8` at `n_gate ≥ 4`, bound 1.75 %); **also measured
  on real DEV** via the role-0-posed-as-role-1 adapter (738/738 exact at `m = 5–7`). The registered on-air bound
  (M1 cond 4) needs only a fresh capture under a frozen protocol.
- **Solver music value:** ~62 % e2e equivalent erasure at broadcast eligibility (≈2–3 points off concealment);
  the earlier 40.6 %/28.2 % are retracted as non-deployable.
- **Disposition (Mythos Q0):** TCX20 is **not** an M2 (25 %) path IQ-only this winter — `j9` barred-to-verification,
  roles 2–3 stopped. Keep the committer only as an opportunistic **M1** committer, off by default; stop further
  TCX20 solver spend. The barred-byte / second-metric work moves to the Q8 listening gate and the M1 protocol
  freeze, not more search here.
