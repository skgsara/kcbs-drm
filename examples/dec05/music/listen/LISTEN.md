# Music listening gate — anchor arms for the owner (2026-12-05)

> **Owner verdict (2026-12-05).** By ear: **exact ≈ `commit_f1` ≈ `commit_f0.5` (good) > `conceal`
> (acceptable) > `hybrid` (bad) > `estimator` (worst).** Both metrics mis-ranked the fallbacks (they put
> `hybrid` best, `conceal` worst). Per Mythos's Q8 rule the ear wins → the **estimator is dropped as the
> default** gap fill.
>
> **Mythos caveat (do not over-read this listen).** It does not *retire* the estimator: this excerpt is
> syn-dev with an imposed pattern, whereas the estimator's real test is estimator-vs-conceal on *real*
> broadcast content, **gap stretches only**, run **blind** (hidden reference + a deliberately damaged
> anchor + a second excerpt). "exact ≈ f1 ≈ f0.5" may mean the listen was not discriminating. And the
> `commit_f1/f0.5` arms are the **idealized** committer (all roles) — the **deployable** arm (role-1-only,
> f ≈ 0.10–0.15) has not been heard. The blind re-listen with those proper anchors is Mythos's next step.
> Follow-ups: [`../../../../docs/gap-strategy-2026-12-05.md`](../../../../docs/gap-strategy-2026-12-05.md),
> [`../../../../docs/consult/mythos-keying-reply-2026-12-05.md`](../../../../docs/consult/mythos-keying-reply-2026-12-05.md).

Mythos's #1 next step ([`mythos-evening-reply-2026-12-05.md`](../../../../docs/consult/mythos-evening-reply-2026-12-05.md),
Q8): **no music go/no-go should rest on the equivalent-erasure scale until a human has heard the anchor arms and
confirmed the scale orders them the way the ear does.** Neither Claude nor Mythos can listen — this is for the
owner. Harness [`listen_render.py`](listen_render.py); metrics [`metrics.json`](metrics.json). Development data;
syn-dev source `wangjaesan-02-seashore`; descriptive. Raw WAVs are sent to you, not committed (audio stays out of
the repo).

The clips are a **25 s excerpt (20–45 s)** of the scored 150 s source. Two sets, both against the same exact
truth.

## Set A — what hidden-byte knowledge buys (no coverage gaps)

Same content throughout, so you can hear whether the equivalent-erasure numbers are graded the way the ear is.

| clip | what it is | eq-erasure % (LSD) | raw LSD | **MBLSD dB** (2nd metric) |
|---|---|---|---|---|
| `1_exact_truth` | full decode — the ceiling | 0.0 | 0.00 | 0.00 |
| `2_commit_f1_idealized` | every hidden role committed (`j0..j8` exact, tail random) — *idealized* span, not deployable | 35.0 | 5.03 | 2.36 |
| `3_commit_f0.5` | half the hidden roles committed | 50.1 | 6.81 | 3.44 |
| `4_conceal` | role 0 exact, all hidden roles concealed (today's output) | 65.4 | 9.31 | 4.97 |

## Set B — what the coverage fills buy (real Dec-4 gap pattern imposed)

The adopted gap policy vs the alternatives, on the same source with a real reception pattern (coverage 0.98,
keyed 0.82 — a light-gap night).

| clip | what it is | eq-erasure % (LSD) | raw LSD | **MBLSD dB** (2nd metric) |
|---|---|---|---|---|
| `5_gap_conceal` | role 0 exact + hidden concealed, PLC in missing (arm a) | **∞ (saturated)** | 16.44 | 13.95 |
| `6_gap_estimator` | music estimator everywhere (arm b) | **∞ (saturated)** | 12.43 | 12.50 |
| `7_gap_hybrid` | **adopted**: role 0 exact + estimator in received-unkeyed + PLC in missing (arm c) | 71.9 | 10.37 | **6.90** |

## Why two metrics

Equivalent erasure **saturates above ~75%** — in Set B it reads ∞ for both conceal and estimator, so it cannot
tell them apart or show how much the hybrid helps. The second metric, **MBLSD** (mel-band log-spectral distance in
dB, non-saturating), stays finite and orders them: hybrid **6.9** ≪ estimator **12.5** < conceal **13.95**. That is
the gap the saturating scale hides.

## What to listen for, and the rule

1. **Set A gradation.** Does `exact → f1 → f0.5 → conceal` sound as evenly spaced as 0 → 35 → 50 → 65 claims, or
   does a step sound much bigger/smaller than its number? (If the numbers mis-rank what you hear, the scale is not
   trustworthy for go/no-go.)
2. **Set B — the real question.** Does `7_gap_hybrid` clearly beat `6_gap_estimator` and `5_gap_conceal`, the way
   MBLSD says but equivalent erasure cannot? The hybrid is the policy we adopted; your ear is the check on it.
3. **`2_commit_f1` is the idealized span, not the deliverable.** The deployable TCX20 committer is role-1-only and
   worth only ~2–3 points at the stream ([`TCX20-POLICY.md`](../ea/TCX20-POLICY.md)); `f1` here is "what a perfect
   solver across all roles would sound like," included only to bracket the range.

**Mythos's rule (adopted):** no music go/no-go on differences **under 5 points** until a listen confirms the scale
orders the anchor arms the way the ear does. This listen is that check.

**Not yet rendered (fast follow-up):** the real Dec-4 excerpt — a keyed vs hybrid A/B against the actual broadcast
reference (`work/reflabel/ref/kcbs3-2145-2233.wav`), aligned with `examples/dec05/stream-test/align_fast.py`. Say
the word and it's next.
