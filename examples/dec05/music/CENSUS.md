# Experiment 1 — eligibility-ceiling census (result)

Pre-registered in `examples/dec05/music/PLAN.md`. Run: `census.py` → `census.json`.
Data: `work/devsets/{dev0448,dev1246}.npz` (DEV, clear per-frame modes + text/CRC keys) and
the December 4 merged 22:00 UTC transport (`work/reflabel/merged-2200/transport`, clear modes
only). The sealed `contrib/` tree is not touched.

## Question and metric

What share of **hidden music words** (roles 1–3, mode `0xF8..0xFF`) sits in a (role, codec
family) that clears its exact gate, so a perfect gate-accepted solver *could* in principle
commit it? A TCX20 gate (**T6/T8** = ≥6/≥8 gate frames, i.e. TCX20 frames without ctx-HM) makes
the role's **TCX20** words committable; an HQ gate (**H9/H13** = ≥9/≥13 LR frames) makes its
**HQ** words committable. The union counts each family's words under its own gate, over all
hidden music words.

- **est** column: roles 2–3 ctx-HM is not readable (its bits sit in masked `j0`), so gate frames
  there are estimated as `n_tcx × (1 − r)`, with `r` the group's roles-0–1 ctx-HM rate.
- **ceil** column: roles 2–3 assume no ctx-HM (`r = 0`); an upper bound.
- **HQ LR frames** use the clear `0xF8` count as a proxy (the HQ probe is not yet rebuilt); it
  **under-counts** true LR frames by ~2% (some LR frames are `0xF9/0xFA` non-transient — see
  controls), so the H-columns slightly under-count.

## Controls

| control | memo / MAP | here | gap |
|---|---|---|---|
| role 0 = share of music words | 25.0% (both) | 24.99% / 25.00% | exact to rounding |
| role-0 ≥6-gate role-fraction, all accepted groups | 49.3% / 25.3% (3205 / 6140) | 47.2% / 24.4% | ~2 pts / ~1 pt low |
| groups with ≥9 LR frames, accepted, roles 1/2/3 | 513 / 518 / 512 of 1,805 | 506 / 504 / 501 of 1,805 | ~2% low |

The role-0 share reproduces exactly; the gate-fraction and ≥9-LR controls land ~1–2% low. The `0xF8`
LR proxy lands ~2% below the probe-derived LR count because some LR frames are `0xF9/0xFA`
non-transient (the proxy **under-counts** — it is not a superset of LR, so the `CEIL` column is not a
strict upper bound on the HQ axis). Gate counting matches the MAP once the denominator is **all
accepted groups** (the MAP's), not TCX-bearing roles only.

## Result

Share of hidden music words in a gate-eligible (role, family), weighted by transform words:

| capture | band | hidden words | T6 | H9 | **T6 ∪ H9 (est)** | T6 ∪ H9 (ceil) | joint (≥4 gate & ≥5 LR) |
|---|---|---|---|---|---|---|---|
| dev0448 | 3205 | 44,082 | 0.517 | 0.343 | **0.860** | 0.889 | 0.123 |
| dev1246 | 6140 | 14,580 | 0.338 | 0.321 | **0.660** | 0.703 | 0.307 |
| Dec-4 merged 22:00 | 6140 | 3,467 | 0.264 | 0.271 | **0.535** | 0.576 | — |

(The Dec-4 22:00 hour is largely speech; its 3,467 music words make its ceiling indicative, not
decisive. T6 and H9 are disjoint by construction — T6 counts only TCX20 words, H9 only HQ words — so
the union is exactly their sum.)

**Base note (important).** These shares are **word-shares** (weighted by transform words). The commit
requirement they are compared against — the memo's "70–80% of hidden role-GROUPS exact" — is stated in
**role-groups**, a different base. Measured as a role-group fraction, eligibility is only ~47% (3205) /
~32% (6140) at ≥6 gate frames (the `control_role0_ge6gate_frac_allaccepted` control). The word-share is
higher because gate-eligible roles carry more music words than ineligible ones, and this base switch is
why the word-share ceiling overshoots the memo's ~45–65% / 30–45% forecast. Read the 86/66/53% as "share
of **audible music** that sits in an eligible role," and the ~47/32% as "share of **roles**." Both are
ceilings; neither is an achievable recovery rate.

**Harder-role ceiling.** For the roles-2–3-appropriate thresholds (T8 ∪ H13, ≥8 gate / ≥13 LR), the
word-share ceiling is 73% (3205) / 41% (6140) — so at 6140 even the ceiling for the hard thresholds is
below the 70% line. See `union_T8_H13` in `census.json`.

## Verdict against the pre-registered kill rule

Kill = **T6 ∪ H9 < 70% on both DEV captures** → M2 (the 25% line) declared out of reach for
gate-accepted IQ-only commits. **Not met:** dev0448 is 86.0% (est) / 88.9% (ceil). So M2 **stays a
research goal** — strongly for 3205 kHz content, marginally for 6140 (66.0% est / 70.3% ceil,
straddling the line; the second 6140 capture sits at 53.5%).

## What this does and does not say

- **Eligibility is not the binding constraint** for M2. Most hidden music words sit in
  role-families with enough gate/LR frames to make the exact gate usable. The ceiling is high.
- It is only a **ceiling**. It assumes a perfect gate-accepted solver with full `j0..j10`
  evidence. That solver does not exist: on TCX20, `j9` is barred on broadcast and `j10` has no
  evidence, so whole-role TCX20 exact commits are 0 today even in eligible roles; roles 2–3 have
  no demonstrated commit capability; HQ commits are 1/20 with the floor. The realistic IQ-only
  reach stays the memo's ~5–10% ever (memo §1).
- The census therefore **reframes** the remaining work: the gap is evidence and solver capability
  *inside* eligible groups (experiments 2–3, the `j9`/`j10` decode, E1-HQ), not eligibility
  headroom. It also shows the ceiling is band/content dependent (highest at 3205), which the
  registered M1 capture should take into account.
