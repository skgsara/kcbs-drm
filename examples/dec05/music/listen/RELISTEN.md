# Blind re-listen — scoring sheet for the owner (2026-12-05)

Mythos's step 1. The first listen wasn't blind and may not have been discriminating ("exact ≈ f1 ≈ f0.5"
could mean the ear couldn't separate near-exact clips, not that they're truly equal). This one is **blind**
and built to check that, and to put the **deployable** committer arm in front of you (the first listen's
"good" arms were the idealized committer, not anything shippable). Harness
[`blind_relisten.py`](blind_relisten.py). Development data; syn-dev music; two excerpts, 25 s each
(wangjaesan-02-seashore and nov27-programme); descriptive; decides nothing — your ear decides.

## What you have

**Two excerpts, five clips each, in random order with opaque names** (`clip_1_1…clip_1_5` for excerpt 1,
`clip_2_1…clip_2_5` for excerpt 2). Within each excerpt the same five things appear, shuffled, and I'm
**not telling you which is which** until you've scored. In each group of five, one is an exact reference,
one is near-exact with a light degradation, one is the real shippable decoder arm, one is today's default
fallback, and one is deliberately broken.

## Your task

For **each excerpt separately** (compare only within the same excerpt — same music):

1. **Rank all five, best → worst.** e.g. `clip_1_3 > clip_1_1 > clip_1_5 > clip_1_2 > clip_1_4`.
2. **Mark any pair you genuinely can't tell apart** with an `≈` (e.g. `clip_1_3 ≈ clip_1_1`). This is the
   most important signal — be honest about ties.
3. One line on **where the first *clearly* bad step is** — which clip is the first that sounds obviously
   degraded, not just subtly.

Then open [`mapping_SPOILER.json`](mapping_SPOILER.json) — or just send me your two rankings and I'll
reveal and interpret. **Don't open the spoiler first.**

## What it checks (so you know why, not which)

- **Fine discrimination.** Two of the five are very close to perfect. If you can separate them, your ear is
  fine enough that the earlier "exact ≈ f0.5" was a real result; if you can't, that earlier non-separation
  just means the listen is coarse at the top end, and we shouldn't lean on it.
- **The decision that matters.** Two of the five are the real question — is the shippable decoder arm
  *audibly* better than today's fallback? The metric gap between them is small (< 5 points), which is
  exactly the case Mythos's rule says only a listen may settle.
- **Floor sanity.** One is deliberately broken and should land clearly last. If it doesn't, the whole
  listen is too coarse to trust.

No metrics are shown on purpose — they'd bias you, and the point of this exercise is precisely that the
metrics mis-rank these arms. Rank by ear alone.

**Next after your rankings:** the real-content gap-only estimator-vs-conceal listen (Mythos point 3 — the
one that actually decides whether the estimator ever comes back), then the M1 protocol freeze.

## Results (owner, blind, 2026-12-05)

Scored blind, mapping revealed after. Raw rankings and metrics: [`relisten_results.json`](relisten_results.json).

| | owner's ranking, decoded | metric order (LSD) |
|---|---|---|
| Excerpt 1 (seashore) | **near = ref** > commit (≥?) conceal **>>>** broken | ref 0 < near 2.15 < commit 8.68 < conceal 9.43 < broken 24.4 |
| Excerpt 2 (nov27) | **near (≥?) ref** > conceal > commit **>>>** broken | ref 0 < near 2.24 < commit 8.82 < conceal 9.02 < broken 19.26 |

1. **Floor: passed.** `broken` clearly last both times, and the near-perfect pair clearly above the fallback
   pair. The listen resolves coarse differences.
2. **Fine end: not resolved.** `ref` vs `near` (exact vs 12 % scattered single-frame erasure with EVS PLC)
   was a tie in excerpt 1 and leaned *toward* `near` in excerpt 2. Either such losses are inaudible or the
   listen is coarse there; either way, differences of that size are below this listen's resolution. The
   first listen's "exact ≈ f1 ≈ f0.5" therefore cannot be read as perceptual equivalence.
3. **Deployable committer vs conceal: no reliable audible benefit.** Excerpt 1 slight, uncertain preference
   for `commit`; excerpt 2 a preference for `conceal`. The metric favoured `commit` by < 1 LSD both times.
   Consistent with the pricing (~2–3 points). **The committer stays off by default for M1.**
4. **Pattern (hypothesis, two listens):** the ear prefers clean concealment to partly-wrong content — the
   estimator (guessed content) ranked worst in listen 1, the committer (exact early bytes + random tail)
   ranked ≤ conceal in excerpt 2. To be tested on real content, gap stretches only, before the estimator is
   retired.

**Consequences for the M1 freeze:** every listening check must embed a hidden reference and a floor anchor
as a validity check, "not worse" passes on `≈`, and the fine end is out of scope for listening. Limitations:
one listener, two excerpts, syn-dev content.
