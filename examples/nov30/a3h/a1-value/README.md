# A3.H value study: what HQ-role recovery buys in A1's steady-state harness

> **Verified 2026-11-30, verdict: partly.** Corrections are in [`verify/report.md`](verify/report.md).
>
> - The baseline called "A1 no-recovery policy" here is A1's role-1 donor fill, which A1 found worse than concealment for music. With concealment on both sides the gain is 5.2–9.5 and 38.9 points (CI above 0 in 5/5). Against today's all-conceal receiver with donor fill kept, only 3/5 CIs exclude zero.
> - The fine-gain cost here uses the pulse-identical class only. A wrong value from the full gate-passing class, about 6 times larger, costs 0.16–0.37 points (1–4% of the gain).
> - Under whole-role output, the pulse-identical fill costs 3–8% of the whole-role gain, and a random j10 on all 15 frames 7.7–14.4%. "At most 1.2 points" holds for HQ frames only.
> - The 25% line is passed only in nov27 with whole-role output, as an LSD point estimate (21.2%, CI 11.2–33.4; ESR-equivalent 38.7%). Frame-level HQ commits stay above it (29.2%).

**Status: a development measurement under A1's steady-state harness. It is not a registered A1 re-run.** It is plan step 3 of [docs/handoff-review-2026-11-30.md](../../../../docs/handoff-review-2026-11-30.md). Date 2026-11-30, repo HEAD `75d6fe1`. Directory: `work/a3h/a1-value/` (untracked; no tracked file edited, nothing committed).

## Bottom line

1. **Exact HQ bytes help in every music source, and the gain grows with the HQ share.** The comparison is A1's no-recovery policy against the same policy with every HQ hidden-role frame decoded from exact bytes. Equivalent i.i.d. frame erasure on LSD below 8 kHz (A1's music metric) falls by:
   - 4.4–8.7 points in the four sources where 9–18% of hidden-role frames are HQ;
   - 39.6 points in `nov27-programme`, where 56% are HQ (68.9% → 29.2%).
   - The paired 95% interval excludes zero in 5/5 sources. The gain works out to 4.8–7.1 points per 10 percentage points of HQ share.
2. **The fine-gain bits can be filled rather than resolved.** Setting the unresolvable bits of mask[r,10] to a wrong value that still passes the gate costs 0.05–0.40 points (median 0.09). That is 1.0–2.1% of the HQ gain in each source.
   - On a clean background, where the scale is fine-grained, the same error costs 0.2–0.9 points (whole-stream error −37 to −46 dB).
   - Even a fully random j10 byte on HQ frames costs only 0.2–1.2 points.
3. **HQ recovery alone does not reach A1's 25% line.** It gets close only in HQ-heavy material, and only with whole-role output (`nov27`: 21.2%). Elsewhere it moves music from about 62–71% (no recovery) to about 55–65%. It is one component of the music answer; TCX20 is the other.
4. **Decision.**
   - **Is HQ recovery worth building into the receiver?** Yes, on two conditions:
     - its false-accept rate is near zero (this study prices exact commits only);
     - it is paired with concealment, not donor fill, for the remaining music frames.
     The payoff is large in HQ-heavy programmes (about 40 points here) and modest in HQ-sparse music (about 3–10 points).
   - **Can the fine-gain bits be filled?** Yes. Any gate-passing value costs about 1–2% of the gain. A3.H should report these bits as unresolved and fill them, not search for them.

## Question

What does recovering the hidden bytes of HQ (LR-MDCT) role frames buy in listening terms? And what does it cost to leave the about 3 fine-gain bits wrong, given that pulse-domain evidence cannot resolve them? The answer decides whether A3.H output is worth building into the receiver.

## Method

**Harness.** This is A1's steady-state design, imported from [steady.py](../../byte-sensitivity/steady.py) and not modified. Its `strategy_frames` supplies the baselines and the erasure calibration (with A1's own seeds), and its `decode` and `metrics` are used as is.
- Whole streams are decoded from reset by stock `EVS_dec -q 32`.
- Every group is in the receiver's knowledge state: role 0 exact, role 1 j0..j4 exact, role 3 j10 clear.
- Damage is measured against the clean decode.
- The common unit is A1's equivalent i.i.d. frame-erasure rate. A1 used LSD below 8 kHz for music, and it is the primary metric here. LSD above 8 kHz and ESR are secondary. eSTOI is speech-only and is not used.

**Data.** A1's five syn-dev music sources (`work/phase1/streams/eval`, built by `examples/nov30/common/prepare_streams.py`; receipt SHA-256 `8d730078…`):
- `librosa-brahms`
- `librosa-fishin`
- `librosa-vibeace`
- `nov27-programme`, a broadcast programme decoded and re-encoded with the stock encoder
- `wangjaesan-02-seashore`

Together: 314 complete 60-frame groups, 18,840 frames (377 s), 14,130 hidden-role frames.

**HQ frames.** An HQ frame is a hidden-role frame (roles 1–3) that the decoder runs through `hq_lr_dec` with TCQ pulses: probe kind 1 in `work/handoff-check/synthetic` `term_probe`, LIGHT chain over the clean stream.
- On these streams this is exactly the set of frames with clear mode byte F8–FB, in 5/5 sources. A blind receiver can therefore see it.
- All 2,944 clean LR-MDCT frames pass canonical termination.

**Fine-gain free bits.** For each group and role r ∈ {1, 2}, the free bits are the bits of mask[r,10] (frame bits 248–255) at positions ≥ the **largest** TCQ block end among the role's LR-MDCT frames in that group. Those bits lie after the TCQ block in every LR frame of the role, so no pulse depends on them, and canonical termination does not test them. Role 3 j10 is clear on air.
- The task text says "after the role's smallest TCQ block end". Bits between the smallest and the largest block end change the pulses of some frame, so the evidence can resolve them.
- The largest-end rule reproduces the real group's j10 classes: role 1 ends all at 254 give e0–e3; role 2, with one end at 255, gives 42/43 (`work/handoff-check/j10_class_check.json`).
- Of 384 role-groups (roles 1–2 with at least one LR frame):

  | Free bits | Role-groups | Why |
  |---|---|---|
  | 2 | 288 | All TCQ blocks end at 254 |
  | 1 | 14 | Largest block end 255 |
  | 0 | 80 | Some TCQ block reaches bit 256 or later |
  | 8 | 2 | The role's only LR frame is an FA switching frame (block end 189) |

**Wrong values** (`plan.py`). Ten seeded draws per condition, with an independent value per (draw, group, role):
- **fg:** a uniform nonzero XOR restricted to the free bits. This is a wrong value inside the canonical-termination class.
  - Verified with the probe in the true context: all **10,030 / 10,030** modified LR frames keep identical raw and restored pulses and pass canonical termination (3,040 / 3,040 role-groups).
- **low3:** a nonzero XOR on the low 3 bits, the fallback when the class is not computed. 5,844 / 14,560 frames (40.1%) still pass the gate.
- **j10:** a uniform nonzero XOR on the whole byte. 2,659 / 14,560 frames (18.3%) pass the gate, and 329 / 3,840 role-groups (8.6%) pass on every frame.

**Conditions** (`run.py`). Each hidden-role frame is decoded from exact bytes, donor-filled (role 1 j5..j10 copied from the preceding role-0 frame, as in A1's `r1_donor`), or erased. The j10 XOR is applied only to exact frames of roles 1–2.

| Condition | Hidden-role frames | Role |
|---|---|---|
| `conceal` | roles 1–3 erased (A1 code) | today's receiver |
| `r1_donor` | role 1 donor, roles 2–3 erased (A1 code) | A1 no-recovery policy |
| `hq_exact` | HQ frames exact; others as `r1_donor` | primary |
| `hq_fg_wrong` ×10 | `hq_exact`, free bits of mask[r,10] wrong (fg) | primary |
| `hq_j10_random` ×10 | `hq_exact`, whole mask[r,10] random on HQ frames | primary (worst case) |
| `all_exact` | clean stream | upper bound and zero-change control |
| `hq_fg_low3` ×10 | `hq_exact`, low 3 bits random | secondary (fallback fill) |
| `hq_exact_conceal` | HQ frames exact; all other hidden frames erased | secondary (fill policy) |
| `hq_exact_k5` | HQ frames exact only in roles with ≥ 5 F8 frames in the group | secondary (A3.H scope, census rule) |
| `hq_role_k5` | all 15 frames exact in roles with ≥ 5 F8 frames | secondary (whole-role A3.H output) |
| `hq_role_k5_fg` ×10 | `hq_role_k5`, free bits wrong in all 15 frames of the role | secondary |
| `clean_bg_fg_wrong` ×10 | every hidden frame exact except the free bits on HQ frames | sensitivity (fine scale) |
| `clean_bg_j10_random` ×10 | every hidden frame exact except a random j10 on HQ frames | sensitivity |
| `erasure_p` | p ∈ {0, 2, 5, 10, 25, 50, 75}%, seeds 0–9 | calibration |

**Calibration.** The equivalent-erasure mapping is A1's own: mean curve over seeds, monotone envelope, linear interpolation, and "> 75%" beyond the last level. The primary curve uses A1's three seeds (0–2, A1's RNG). The 10-seed curve is a sensitivity check in `results.json`.

**Intervals** (`analyze.py`, 2,000 replicates).
- **Per source:** a 95% percentile bootstrap that jointly resamples 1.2 s blocks of 60 output frames, the condition's draws and the three calibration seeds. Differences are paired, with the same resample on both sides.
- **Pooled:** the median over sources, as A1 reports, plus a hierarchical bootstrap of the mean over sources. With five sources this pooled interval is coarse.

## Controls

| Control | Result |
|---|---|
| `all_exact` decode is bit-identical to the clean decode | 5 / 5 sources |
| Harness reproduces A1's own `steady.json` rows: `conceal`, `r1_donor` and all erasure-calibration rows, same seeds | 115 / 115 rows identical (max abs diff 0.0 on ESR, LSD lo/hi, segSNR) |
| Builder with no HQ frames equals A1's `r1_donor` / `conceal` frames and erasure flags | identical (smoke test before the run) |
| Per-frame aggregation used by the bootstrap equals A1's metric | max abs diff 0.0 (LSD lo) |
| Calibration curve monotone (LSD lo, LSD hi, ESR), 3-seed and 10-seed | 5 / 5 sources, all metrics |
| fg wrong values stay in the canonical class (identical pulses, gate passes) | 10,030 / 10,030 frames |

## Results

### Equivalent erasure per condition (% i.i.d. frame erasure; LSD < 8 kHz; 95% CI)

| Condition | brahms | fishin | vibeace | nov27 | seashore | median |
|---|---|---|---|---|---|---|
| hidden-frame HQ share | 17.7% | 9.3% | 13.6% | 56.3% | 11.1% | (pooled 15.5%) |
| `conceal` (today) | 64.3 [61.9, 66.8] | 63.2 [61.7, 64.8] | 64.1 [61.8, 66.5] | 65.4 [62.2, 68.8] | 65.6 [64.2, 67.1] | 64.3 |
| `r1_donor` (no recovery) | 68.3 [65.2, 71.6] | 63.8 [62.2, 65.7] | 61.7 [59.7, 63.9] | 68.9 [65.5, 72.7] | 71.5 [69.5, 73.8] | 68.3 |
| **`hq_exact`** | 59.6 [53.8, 65.3] | 59.4 [57.5, 61.3] | 54.8 [52.4, 57.3] | 29.2 [21.7, 37.9] | 65.2 [63.0, 67.8] | 59.4 |
| **`hq_fg_wrong`** | 59.8 [54.1, 65.4] | 59.4 [57.6, 61.4] | 54.9 [52.5, 57.3] | 29.6 [22.0, 38.2] | 65.3 [63.1, 67.9] | 59.4 |
| **`hq_j10_random`** | 60.0 [54.3, 65.5] | 59.6 [57.8, 61.5] | 55.2 [52.8, 57.6] | 30.4 [22.8, 38.8] | 65.5 [63.2, 68.0] | 59.6 |
| `all_exact` | 0 | 0 | 0 | 0 | 0 | 0 |
| `hq_fg_low3` | 59.8 | 59.5 | 54.9 | 29.9 | 65.3 | 59.5 |
| `hq_exact_conceal` | 54.7 [49.3, 59.4] | 58.0 [56.4, 59.7] | 55.7 [53.1, 58.5] | 26.5 [19.7, 34.5] | 58.6 [56.8, 60.4] | 55.7 |
| `hq_exact_k5` | 61.5 [55.5, 67.3] | 62.8 [60.9, 64.8] | 59.5 [57.1, 62.0] | 37.7 [26.5, 48.3] | 69.3 [66.9, 72.0] | 61.5 |
| `hq_role_k5` | 58.5 [50.5, 66.0] | 60.7 [57.8, 63.6] | 55.8 [51.6, 59.8] | 21.2 [11.2, 33.4] | 66.4 [63.0, 70.0] | 58.5 |
| `hq_role_k5_fg` | 58.8 | 60.9 | 56.3 | 22.5 | 66.6 | 58.8 |
| `clean_bg_fg_wrong` | 0.48 [0.34, 0.66] | 0.21 [0.17, 0.27] | 0.93 [0.69, 1.17] | 0.68 [0.46, 0.99] | 0.70 [0.59, 0.82] | 0.68 |
| `clean_bg_j10_random` | 0.67 [0.47, 0.94] | 0.38 [0.30, 0.49] | 1.07 [0.82, 1.31] | 1.22 [0.96, 1.63] | 0.82 [0.69, 0.96] | 0.82 |

For context, A1's own oracle rows on the same sources and metric (`steady.json`) are: role 1 exact 47–48%, roles 1–2 exact 26–28%, prefix j ≤ 9 exact 6–14%.

### Gains and costs (paired differences in equivalent-erasure points; LSD < 8 kHz; 95% CI)

| Difference | brahms | fishin | vibeace | nov27 | seashore | median | sources with CI > 0 |
|---|---|---|---|---|---|---|---|
| **HQ gain: `r1_donor` − `hq_exact`** | 8.7 [4.4, 14.3] | 4.4 [3.3, 5.7] | 6.9 [5.3, 9.0] | 39.6 [29.9, 49.1] | 6.3 [4.9, 7.8] | 6.9 (mean 13.2, hier. CI [5.3, 27.0]) | 5/5 |
| HQ gain vs today: `conceal` − `hq_exact` | 4.6 [−0.6, 11.0] | 3.8 [2.3, 5.4] | 9.3 [7.0, 11.9] | 36.1 [26.4, 45.6] | 0.4 [−1.5, 2.4] | 4.6 | 3/5 |
| HQ gain, conceal fill: `conceal` − `hq_exact_conceal` | 9.5 [5.0, 15.7] | 5.2 [3.8, 6.7] | 8.3 [6.2, 10.9] | 38.9 [29.7, 47.5] | 7.1 [5.5, 8.8] | 8.3 | 5/5 |
| **Fine-gain cost: `hq_fg_wrong` − `hq_exact`** | 0.18 [0.08, 0.32] | 0.05 [0.03, 0.09] | 0.09 [0.06, 0.13] | 0.40 [0.20, 0.61] | 0.08 [0.06, 0.11] | 0.09 (mean 0.16 [0.07, 0.32]) | 5/5 |
| fine-gain cost as share of HQ gain | 2.1% | 1.1% | 1.3% | 1.0% | 1.3% | 1.3% | – |
| Low-3-bit fill cost: `hq_fg_low3` − `hq_exact` | 0.18 [0.09, 0.31] | 0.08 [0.05, 0.12] | 0.10 [0.07, 0.14] | 0.62 [0.44, 0.80] | 0.08 [0.05, 0.10] | 0.10 | 5/5 |
| **j10 random cost: `hq_j10_random` − `hq_exact`** | 0.38 [0.19, 0.62] | 0.22 [0.15, 0.31] | 0.36 [0.26, 0.49] | 1.20 [0.92, 1.48] | 0.24 [0.17, 0.31] | 0.36 | 5/5 |
| Fine-gain cost, clean background | 0.48 [0.34, 0.66] | 0.21 [0.17, 0.27] | 0.93 [0.69, 1.17] | 0.68 [0.46, 0.99] | 0.70 [0.59, 0.82] | 0.68 | 5/5 |
| j10 random cost, clean background | 0.67 [0.47, 0.94] | 0.38 [0.30, 0.49] | 1.07 [0.82, 1.31] | 1.22 [0.96, 1.63] | 0.82 [0.69, 0.96] | 0.82 | 5/5 |
| Fine-gain cost, whole-role K5 (`hq_role_k5_fg` − `hq_role_k5`) | 0.29 [0.10, 0.55] | 0.14 [0.01, 0.31] | 0.50 [0.15, 0.93] | 1.32 [0.70, 2.15] | 0.20 [0.09, 0.33] | 0.29 | 5/5 |
| A3.H scope, HQ frames only: `r1_donor` − `hq_exact_k5` | 6.8 [2.6, 12.5] | 1.0 [0.4, 1.9] | 2.3 [1.0, 3.8] | 31.2 [19.6, 43.2] | 2.2 [1.0, 3.5] | 2.3 | 5/5 |
| A3.H scope, whole roles: `r1_donor` − `hq_role_k5` | 9.8 [3.8, 17.7] | 3.1 [1.1, 5.6] | 6.0 [2.6, 10.2] | 47.7 [34.9, 58.3] | 5.1 [2.5, 8.0] | 6.0 | 5/5 |
| Whole-role bonus: `hq_exact_k5` − `hq_role_k5` | 3.0 [0.7, 6.2] | 2.0 [0.7, 3.7] | 3.7 [1.5, 6.3] | 16.5 [10.6, 22.0] | 2.9 [1.4, 4.6] | 3.0 | 5/5 |
| Donor vs conceal fill: `hq_exact` − `hq_exact_conceal` | 4.9 [3.6, 6.5] | 1.4 [0.7, 2.1] | −0.9 [−1.8, −0.1] | 2.8 [1.3, 4.3] | 6.7 [5.7, 7.8] | 2.8 | 4/5 (donor worse); vibeace donor better |

**Secondary metrics agree.**
- **LSD above 8 kHz:** the HQ gain is 7.3 / 4.2 / 8.8 / 34.1 / 6.3 points, all CIs above 0. The fine-gain cost is 0.61 / 0.02 / 0.18 / 0.42 / 0.07; in fishin and nov27 the CI touches 0.
- **ESR:** every hidden-role condition except `nov27`'s HQ conditions (about 62%) is beyond the 75% calibration end, so ESR cannot rank them.
- **Clean background:** the whole-stream ESR of the fine-gain error is −37 to −46 dB (equivalent 1.6–1.7%), and of a random j10 −27 to −35 dB. The review's single-group difference SNR was about 33 dB.

### HQ share: these sources against the broadcast census

| | brahms | fishin | vibeace | nov27 | seashore | these 5 pooled | broadcast census |
|---|---|---|---|---|---|---|---|
| HQ share of hidden-role frames (LR-MDCT = F8–FB) | 303 / 1,710 = 17.7% | 315 / 3,375 = 9.3% | 313 / 2,295 = 13.6% | 633 / 1,125 = 56.3% | 625 / 5,625 = 11.1% | 2,189 / 14,130 = 15.5% | 22.5% of all frames pooled (F8 21.9%); per session 0.3–80.7% |
| Role-groups with ≥ 5 F8 frames (roles 1–3) | 23 / 114 | 15 / 225 | 20 / 153 | 52 / 75 | 33 / 375 | 143 / 942 = 15.2% | 27.3% per role |
| Groups with all three hidden roles ≥ 5 F8 (Track A) | 7 / 38 | 2 / 75 | 4 / 51 | 13 / 25 | 9 / 125 | 35 / 314 = 11.1% | 26.1% pooled; per session 0–87% |
| HQ gain per 10 points of HQ share | 4.9 | 4.75 | 5.1 | 7.05 | 5.6 | – | – |

Census figures are from `work/handoff-check/census/summary.json` and its README. The census share counts all four roles and all content, speech sessions included; the roles are content-equivalent, so the hidden-role share should be close.

- **The pooled HQ share here (15.5%) is below the broadcast's pooled 22.5%.** Four of the five sources are HQ-sparse.
- **`nov27-programme` is the one source like the HQ-heavy broadcast sessions.** It is broadcast audio, re-encoded.
- **Rough extrapolation.** The gain per 10 points of HQ share is fairly stable (4.8–7.1). Taken linearly, it implies about 11–16 points at the census-pooled 22.5% and about 40 points in sessions near 56% HQ. The scale is nonlinear and sources differ in content, so treat this only as an order of magnitude.

## What this shows

- **HQ commits are a real, consistent improvement.** The gain is large where HQ is common. Its roughly proportional growth with HQ share is what one would expect if each exact HQ frame simply replaces a concealed or donor-garbled frame. That reading is not tested here.
- **The fine-gain bits matter little.** A wrong gate-passing fill moves equivalent erasure by about 0.1 point in the operational state and below 1 point on a clean background. Even a random whole j10 byte costs at most 1.2 points. This fits A1's impulse tier for HQ j10 (median 1 equivalent erased role frame, "guess acceptable"). The pulse-domain blind spot is therefore not a listening-level problem.
- **The fill policy around the commits matters more than the fine gains.** The A1 no-recovery policy donor-fills role 1, which hurts music in 4 of 5 sources: 1.4–6.7 points worse than concealing those frames. A receiver that commits HQ roles should conceal the remaining TCX and HQ music role frames.
- **Whole-role output is worth more than HQ frames alone.** Once a role's mask is known, its TCX frames decode too. In the K5 scope this adds 2.0–16.5 points.
- **A3.H's realistic scope recovers less than the frame-level upper bound.** Restricting to roles with ≥ 5 F8 frames keeps 1,188 of 2,189 HQ frames (54%). In HQ-sparse sources the frame-level gain drops to 1.0–6.8 points, and whole-role output brings it back to 3.1–9.8.

## Oracle conditions (what a blind receiver would not have)

- **HQ conditions:** true bytes on the committed frames, so A3.H is assumed exact with zero false accepts. ORACLE.
- **`clean_bg_*` and `all_exact`:** every hidden byte true. ORACLE, an upper-bound operating point.
- **Fine-gain free bits:** read from the true TCQ block ends. ORACLE, but available to a receiver that already has the role's other bytes exact.
- **The truth guarantees each wrong value is wrong** (a nonzero XOR). The fg verification decodes in the true context.
- **Blind-available inputs:**
  - HQ frame selection: clear mode byte F8–FB, equal to the decoder's LR-MDCT path here.
  - K5 eligibility: count of clear F8 mode bytes.
  - Donor fill: the role-0 plaintext is known.
  - Concealment.
- **Reference:** every metric is measured against the clean decode (truth), as in A1.

## Limits

- **Five synthetic stock-encoder music streams** (314 groups, 377 s), the same as A1's music set. The pool is HQ-sparse except `nov27`. There are too few sources for a population interval; the per-source CIs cover content, draw and calibration-seed variation only.
- **The equivalent-erasure scale is coarse where most conditions sit.** In four sources every hidden-role condition is at 55–72%, where A1's calibration has only the 50% and 75% levels (linear interpolation). Small differences there are under-resolved. The clean-background conditions measure the fine-gain cost where the scale is fine.
- **Frame-level `hq_exact` commits every HQ frame.** A3.H needs several HQ frames per role, so this is an upper bound for frame-level commits. The K5 variants model A3.H's scope with the census rule.
- **Only exact commits and j10 errors are priced.** Wrong earlier bytes (a wrong prefix or wrong j8/j9, A3.H false accepts) are not. A1's impulse map shows those are worse than concealment for HQ.
- **Metrics:** LSD and ESR are energy and spectrum measures, with no listening test. ESR saturates. Music has no eSTOI.
- **No census reweighting by family** was attempted beyond the per-source HQ share and the per-10-point ratio.
- **Nothing was dropped for compute.** The study used 685 full-stream decodes: 585 main plus 100 sensitivity, 10 draws per random condition and 10 calibration seeds. That took 383 s + 71 s with 2 worker processes; the probe pass took 5 s and the analysis 3 s.

## Recommendations

1. **Build HQ commits into the receiver, gated on A3.H's measured false-accept rate.** The value is about 40 points of equivalent erasure in HQ-heavy music and about 3–10 in HQ-sparse music. Before relying on it, price A3.H's actual failure mode in this harness: wrong-prefix and wrong-j8/j9 commits that pass the gate.
2. **Fill the fine-gain bits; do not resolve them.** A wrong member of the gate-passing class costs about 1–2% of the HQ gain. A fixed fill, such as zero mask bits, leaves an error that is uniformly random over the class (correct 1 time in 4 for 2 free bits), so its expected cost is at most the cost priced here. A3.H should report them as unresolved and spend no search on them. For HQ frames, j10 as a whole is a low-value byte.
3. **Commit whole roles and conceal the rest of the music frames.** Decode all 15 frames of a recovered role. Replace A1's role-1 donor fill with concealment for TCX and HQ role frames: a mode-aware policy, keeping donor or guessed late bytes for ACELP as A1 found for speech.
4. **For a registered version:**
   - use held-out, HQ-heavier music sources resembling the broadcast;
   - add calibration levels at 55, 60, 65 and 70% to resolve the region where these conditions sit;
   - include the A3.H false-accept conditions.

## Reproduce

```bash
python3 work/a3h/a1-value/plan.py --draws 10                          # probe pass, wrong values, verification -> plan.npz/json
python3 work/a3h/a1-value/run.py --workers 2 --draws 10 --cal-seeds 10   # 585 decodes -> results/rows.json, perframe.npz
python3 work/a3h/a1-value/run.py --workers 2 --draws 10 --extra          # 100 clean-background decodes -> results/*_extra.*
python3 work/a3h/a1-value/analyze.py --boot 2000                       # -> results.json
```

## Receipts

| File | Content |
|---|---|
| `plan.json` | HQ shares, mode-byte counts, eligibility, block-end and free-bit histograms, gate verification of every wrong value |
| `results/rows.json`, `results/rows_extra.json` | A1 aggregate metrics for each of the 685 decodes, with bit-identity flags and frame counts |
| `results/perframe.npz`, `results/perframe_extra.npz` | per-20-ms error energy and LSD lo/hi, for the bootstrap |
| `results.json` | equivalent erasure per condition and source (3- and 10-seed curves, CIs), paired differences, pooled summaries, controls, census comparison, A1 context rows |

Input SHA-256:

| Input | SHA-256 |
|---|---|
| `examples/nov30/byte-sensitivity/steady.py` | `f09b2cd1d23d189f0b98e0a99082190a03a80431997d7fb1400e90cf9cc287f3` |
| `examples/nov30/byte-sensitivity/steady.json` | `b75a93fa30a32034f9162dd39c9f4caaaaafa2b354a9843f20e2861879371f2f` |
| `work/phase1/streams/receipt.json` (per-npz hashes inside; the five npz hashes are repeated in `plan.json`) | `8d7300786b053e28bc3b2ed289d0053916ce4927587ff347269bc6cd5837c7cc` |
| `work/evs_gcc_independent/EVS_dec` | `3e81f98289a5083dbacb93ffb23524519974d5a68083f31d0d823c05ede60872` |
| `work/handoff-check/synthetic/probe_term/hq_pulse_probe_term` | `1a7563c8b809cfba3f36202146d3a73d619cb820dcf797929e92934bf42f0864` |
| `work/handoff-check/synthetic/common.py` | `72bdeab4059137f3e70776d687da1100dcf4d6d2adff45d2a0a0ec46d8f25acc` |

## Data hygiene

- **Read:** only the five syn-dev eval music streams, their receipt, A1's `steady.py` and `steady.json`, and census summary numbers.
- **Not read:** no TEST capture, DEV capture or contrib dump, no sealed task file, no syn-test source and no transfer data. `scripts/build_mask_benchmark.py` was not run.
- **Untouched:** `work/handoff-check` was only imported, and the A1 files were not modified.
