# hq-beam: finding a hidden role's HQ envelope bytes, and envelope evidence for its speech key (2026-12-04)

This is the descriptive record for the study planned in [PLAN.md](PLAN.md) (commit `03ac03d`), built
in [BUILD.md](BUILD.md), and measured in [q1-exact/NOTES.md](q1-exact/NOTES.md) and
[q2-evidence/NOTES.md](q2-evidence/NOTES.md). It started from a question about issue #6's HQ music
direction: *the role-2/3 music-beam work is deferred — could it be done at the same time?* The
critique of the two measurement write-ups is checked in [REVIEW.md](REVIEW.md); its corrections are
folded in below.

**Status.** Development data only. Nothing is registered, frozen or held out, and this decides
nothing. It decodes no PCM and measures no dB; it measures only how often j0..j3 of a hidden role's
HQ frames can be found from envelope plausibility, and whether that plausibility is useful evidence
for the role's speech key bytes.

**Data.** `work/devsets/dev0448.npz` and `dev1246.npz` (role 1 pseudo-hidden, its exact j0..j4 the
truth), the nine `work/h3/syn` synthetic music streams (roles 2–3 hidden behind seeded keys), and the
saved v4-k64 DEV LSF runs. Nothing under `contrib/` was touched; no capture recording and no session E
or November 27–28 data was read. Nothing was downloaded, committed or pushed.

## Answer

1. **What was deferred.** The deferred item is stage ii of issue #6's music route: *searching* each
   hidden role 2–3's j0..j3 so that its HQ frames can be envelope-shaped by the decoder's own
   concealment, the way H3 shapes role 1's frames from role 1's known bits. H3 built and closed the
   role-1 half; the role-2/3 search half was never built ([H3](../../dec03/h3/README.md), line 57).

2. **Why it was deferred — and it still is.** Two reasons, both unchanged. (a) Value: exact envelopes
   on every hidden HQ frame would close only about 0.2 dB, 3–5% of the music gap. (b) The music
   application would need its own registered protocol and a reference, and November 27's programme is
   spent for the keyed music numbers. This study touches neither: it is a development measurement, not
   the music application, so the music beam stays deferred — for its value, not for compute.

3. **Could the search part run alongside the other work? Yes, and it did.** The SYN arms are exactly
   the roles-2–3 key search, run back to back with the DEV arms and Q2 under the one-heavy-process
   rule (`flock`, `nice -n 19`): 0.39 CPU-h for the three SYN arms, 1.03 CPU-h for the three DEV arms,
   1.87 CPU-h for the whole study of the 4.0 h budget. So the *search* is cheap and concurrent; the
   deferred *music application* is a separate, registered piece of work and is not reopened here.

4. **Q1 — issue #6's claim is not reproduced on our synthetic music (rule 7.1: NOT REPRODUCED).**
   The claim is "a Stage-1 beam over j0..j3 for roles 2 and 3 reaches 90.3% exact on 186 groups, using
   a gate calibrated against wrong-anchor music". With our gate (G6, out of fold) the beam commits 287
   of 1,082 SYN roles and only 72 are envelope-exact: **25.1% [20.2, 30.5]**, far below the 0.85 line.
   Read as "(j0, j1) exact" it is 75.6%. This describes this synthetic music under our score model, not
   issue #6's code or data (their denominator and definition of "exact" are unknown), so it is the
   closest analogue we can build, not a like-for-like figure. SYN roles are HQ-poor (3.2 searched
   frames each, 55% with 1–2) and, even matched to DEV's frame-count mix, weaker than DEV (top-1 42%
   vs 70%; G6 exactness 61% vs 85%).

5. **Q1 on real broadcast words (DEV, role 1 pseudo-hidden) is borderline and reading-dependent.**
   The same G6 rule commits 713 of 950 roles with 605 envelope-exact: **84.85% [82.0, 87.4]**, just
   under the line → INCONCLUSIVE under the plan's fixed rule. It turns CONSISTENT under two of three
   readings of a point the plan left open — the runner-up→+∞ reading (86.5%) and calibrating the gate
   on *anchored* wrong-anchor roles only (92.9%). DEV is role 1 with role-0 anchors, not roles 2–3,
   and it is not music.

6. **Whatever the reading, a wrong-anchor-calibrated gate does not control false commits when the
   truth is absent.** Under N2 (the truth's envelope class deleted), G6 commits 26.2% of SYN roles and
   49.4% of DEV roles, and every one is false; under the two CONSISTENT readings DEV is still 31–40%.
   So even if the 90% were reproduced, it would say nothing about false-commit control. This is the
   failure mode v4-k64 found in v3's 0.7 gate. The gate calibrated against *both* nulls (G-both) is
   clean on DEV (99.1% exact, N2 4.3%) but commits too few SYN roles at too low an exactness to be
   usable (rule 7.2: NOT USABLE, SYN fails).

7. **Q2 — HQ envelope plausibility is real evidence for the (j0, j1) speech bytes, but costly
   (rule 7.3: REAL BUT COSTLY).** The flag side is perfect: of the 28 truth-deleted picks v3 accepts
   at 0.7, envelope evidence flags **28/28 [0.877, 1]**, and it flags every wrong normal pick (43/43).
   The false-flag side fails on its point estimate: among the 49 correct accepted picks it flags
   **6/49 = 12.2% [4.6, 24.8]** (limit 10%; the upper bound passes). All 6 false flags are
   few-HQ-frame roles; with 5+ frames there are 0/27. Agreement with the LSF pick is 46/101, and when
   the LSF pick is wrong the envelope-best (j0, j1) is the truth in 40/43 — agreement is low because
   the LSF pick is often wrong here, not because the envelope is.

8. **How many roles Q2 reaches.** The P2 population is 101 of the 542 DEV role-1 roles with at least 4
   ACELP frames (18.6%), and 54 of the 490 roles in v3's DEV population (11.0%). Rejecting flagged
   picks there would move v3's DEV truth-deleted acceptance from 286/490 = 0.584 to 267/490 = 0.545,
   removing 5 of 34 accepted wrong picks and 6 of 386 accepted right ones. "Worth adding" would mean
   worth carrying into a future pre-registered gate design — not a change to v3 or any registered
   test — and the label is two false flags short of it.

9. **The music value is unchanged (restated from H3, not re-measured).** Exact envelopes on every
   hidden HQ frame would close about 0.2 dB, 3–5% of the gap (8.92 dB estimator, 3.52 dB target),
   because 7.6 of the 8.6 dB per frame is fine structure that no envelope can supply. A positive Q1
   does not reopen the music target; its value is for the speech keys (Q2) and for recording what
   issue #6's claim is worth on our data.

10. **What is not shown.** The exactness of *live* broadcast roles 2–3 (unmeasured; DEV is a role-1
    proxy, SYN is synthetic music). Why SYN is weaker than DEV at equal frame count (its envelopes are
    less stationary across slots; this study does not pin it down). Any dB, decode or concealment
    result (none run). G264 as a discriminating gate (it has no power here, as the source predicted).
    And anything registered or frozen — this is development measurement only.

## Q1 in a little more detail

**Exactness rises steeply with HQ frames per role.** No-gate top-1 envelope-exact:

| searched frames | SYN | DEV |
|---|---|---|
| 1 | 0.6% | 1.6% |
| 2 | 3.9% | 7.4% |
| 3–4 | 9.6% | 30.7% |
| 5–9 | 26.6% | 70.9% |
| 10–15 | 67.5% | 96.4% |

SYN roles have 3.2 searched frames on average and DEV roles 9.0. Almost every SYN top-1 failure is a
model error — a wrong envelope scores at least as high as the truth's own score (963 of 966 wrong
top-1s; 3 are beam losses) — so a wider beam would not help. The best any in-sample margin threshold
could do on SYN is 36 roles at ≥ 85% exact.

**The null arms (false commits as a share of all arm roles).**

| arm | SYN G6 | DEV G6 | SYN G-both | DEV G-both |
|---|---|---|---|---|
| N1 (wrong anchors) | 6.4% | 2.3% | 0.6% | 0.0% |
| N2 (truth deleted) | 26.2% | 49.4% | 4.3% | 4.3% |
| N3 (random mask, 400 roles) | 3.5% [1.9, 5.8] | 2.25% [1.0, 4.2] | 0.0% | 0.0% |

N1 is a lenient null as defined (many of its roles have no anchor and abstain for free). N3 scrambles
each frame's j0..j3 independently, so a key that is envelope-exact on *every* frame almost never
exists and the gate mostly abstains — the dangerous null is N2, where a coherent near-miss of the
truth does exist. N3 was run during synthesis (see "Deviations").

## Q2 in a little more detail

- **Flagging** rests on D(pick) = (S* − E(pick)) / n_a exceeding a threshold τ_D set out of fold on
  the non-P2 calibration roles (τ_D = 0.911 / 0.759).
- **The 6 false flags** are all roles with 2–4 searched HQ frames in the mostly-ACELP stratum; in 4 of
  6 only j1 differs from the truth. The planned τ_D is calibrated on roles with 8–10 frames and is too
  low for P2's few-frame roles.
- **No pre-specifiable τ_D fixes the cost:** the 95th percentile gives 6/49 false flags and the 99th
  5/49, both above 10%. A *post-hoc, in-sample* τ_D of about 4.4–6.5 would meet rule 7.3 (4/49 =
  8.2% false flags, 26/28 truth-deleted flagged) — reported as a description, not a decision.
- **The ≥ 8-ACELP stratum** (54 roles) carries no label by the plan; it alone gives 19/19 truth-
  deleted flags and 6/33 false flags.

## Deviations and corrections

- **N3 was run during synthesis**, later than PLAN 8's order (which places it after Q2 and drops it
  only under budget pressure). There was no budget pressure — the study stood at 1.672 CPU-h when Q2
  finished — so this is a deviation not forced by budget. The run used the exact commands in
  q1-exact/NOTES; its analysis (`work/hq-beam/q1-exact/results-n3.json`) reproduced every main-arm
  number and added the N3 row above.
- **Out of fold, with one weak dependence.** A test fold's calibration records are scored with the
  model fitted on that same (test) fold, so τ_F, τ_Δ and τ_D depend very weakly on the tested fold's
  truth envelopes through σ. This holds for both Q1 and Q2 (q2-evidence/NOTES discloses it; it applies
  to Q1 as well).
- **G-both "DEV passes" is a pooled result.** The dev1246 test fold alone has an N2 false-commit share
  of 38/346 = 11.0% [7.9, 14.8] against 2.6% in calibration, so it fails the per-fold N2 condition; the
  pooled rule passes as the plan specifies, and the overall 7.2 label is NOT USABLE because SYN fails.
- All other build and analysis choices are those of PLAN / BUILD / the two NOTES, unchanged here. The
  per-finding verification is in [REVIEW.md](REVIEW.md).

## Files

New in this synthesis step:

| file | what |
|---|---|
| `README.md` | this record |
| `REVIEW.md` | per-finding check of the adversarial critique, and what was changed |
| `work/hq-beam/q1-exact/runs/syn-n3.jsonl`, `dev-n3.jsonl` (+ `.meta.json`) | the N3 (random-mask) arm, 400 roles per set, not committed |
| `work/hq-beam/q1-exact/results-n3.json` | analysis including N3 (written to a new path; the committed `results.json` is untouched), not committed |

Unchanged: PLAN.md, BUILD.md, the two NOTES.md, all study code and its committed `results.json`,
`work/h3/EVS_dec_h3` and `work/h3/src`, and everything pinned by a `MANIFEST.sha256`.
