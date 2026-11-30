# Adversarial verification of the A3.H value study (`work/a3h/a1-value`)

Date 2026-11-30. The verifier wrote only to this `verify/` directory; none of the study's files were edited. Compute: about 2.5 minutes in all, at most 2 worker processes.

## Verdict: partly confirmed

The numbers reproduce exactly, and no unlabelled oracle leakage was found in the headline conditions. The data handling complies with the sealed-data rules. Five problems remain in how the results are framed and how far they are carried:

- The headline does not name its baseline.
- The study calls `r1_donor` "A1's no-recovery policy". A1 found that policy worse than concealment for music.
- "1–2% of the gain" and "at most 1.2 points" hold only for frame-level HQ commits. The study itself recommends whole-role output, and under it both costs are higher.
- The priced "fine-gain" class is about 6 times smaller than the real gate-passing class.
- The claim that HQ recovery reaches the 25% line rests on one source, a point estimate and one metric.

## What was checked

| # | Check | Result | Receipt |
|---|---|---|---|
| 1 | Point equivalent erasure for 13 conditions × 5 sources, recomputed with A1's own `steady.equivalent_erasure` (not the study's `eq_map`) | max abs deviation 0.005 points (mean of per-draw eq vs eq of mean) | `recompute.json` |
| 2 | HQ gain vs `r1_donor`: 8.68 / 4.43 / 6.93 / 39.64 / 6.25 | confirmed | `recompute.json` |
| 3 | Fine-gain cost 0.18 / 0.05 / 0.09 / 0.40 / 0.08, share of gain 1.0–2.1% | confirmed (0.999–2.06%) | `recompute.json` |
| 4 | Intervals: independent bootstrap written from scratch (blocks and draws resampled, curve fixed) | within about 0.1–1 point of the study's CIs; the same sources exclude zero for every difference | `recompute.json` |
| 5 | Re-decode 10 study rows (nov27: conceal, r1_donor, hq_exact, hq_exact_conceal, hq_fg_wrong ×2, hq_j10_random, hq_role_k5, hq_role_k5_fg; fishin hq_fg_wrong) | 10/10 identical (max abs diff 0.0) | `rerun.json` |
| 6 | A1 reproduction control | 115/115 rows identical | (inline check) |
| 7 | Receipt totals: HQ share 2,189/14,130; fg verification 10,030/10,030; j10 gate 2,659/14,560; K5 groups 35/314; eligible HQ 1,188/2,189; clean-bg ESR −37.1 to −45.6 dB | all confirmed | `recompute.json` |
| 8 | Plan structure: HQ set = clear mode F8–FB (5/5); fg XOR inside the free mask and nonzero iff mask nonzero; role 0/3 never perturbed | confirmed | `recompute.json` |
| 9 | Input hashes (five npz files, stream receipt, steady.py, steady.json) | match | (inline check) |
| 10 | 10-seed calibration sensitivity of the gain and fg cost | gain 4.3–40.3, fg 0.05–0.41: unchanged | `results.json` |

## Findings that qualify the summary

### 1. Baseline framing

- The headline says "Exact HQ bytes cut music equivalent erasure by 4.4–8.7 … 39.6 points" without naming the baseline. The baseline is `r1_donor`, which the study calls "A1's no-recovery policy". A1 does not use that term. A1 found `r1_donor` worse than concealment for music (68% vs 64%) and suggested concealing TCX/HQ role frames. The plan step (handoff review, step 3) says "compare with concealment".
- **Against today's receiver** (`conceal` − `hq_exact`, donor fill kept), the gain is 4.6 [−0.6, 11.0] / 3.8 / 9.3 / 36.1 / 0.4 [−1.5, 2.4]. The CI excludes zero in only **3/5** sources.
- **With concealment as the fill on both sides** (`conceal` − `hq_exact_conceal`, the cleanest version of the plan's comparison), the gain is 9.5 / 5.2 / 8.3 / 38.9 / 7.1, with the CI above 0 in 5/5. The qualitative claim therefore survives, but the headline should state its baseline.

### 2. The fine-gain cost of "1–2% of the gain" applies to frame-level commits only

The study's own `hq_role_k5_fg` row prices the fill under the whole-role output it recommends. There the cost is 0.29 / 0.14 / 0.50 / 1.32 / 0.20 points, which is **2.8–8.3%** of the whole-role gain (median 4.0%).

### 3. "Even a fully random j10 byte costs at most 1.2 points" applies to HQ frames only

Verifier condition `hq_role_k5_j10`: `hq_role_k5` with the study's own random j10 XOR applied to all 15 frames of the role, as a wrong mask[r,10] acts. It costs:

- 0.85 / 0.32 / 0.86 / **3.69** / 0.54 points, 7.7–14.4% of the whole-role gain (5 draws; `rerun.json`);
- in nov27, whole-role output moves from 21.2% to 24.9%.

### 4. The priced "free-bit" class is not the gate-passing class

The study's fg values are restricted to bits after the role's largest TCQ block end, so every pulse stays identical. Its recommendation, however, says to fill "with any gate-passing value".

The verifier enumerated all 255 nonzero j10 XORs on every LR frame of roles 1–2. The conditions were the true context with all other bytes exact, the same ORACLE as the study's own verification: 371,280 probe calls (`gate_class.json`).

- **Class sizes.** The nonzero XORs that pass canonical termination on every LR frame of the role total **8,066** over 384 role-groups. Only **1,388 (17%)** lie in the study's free-bit class, and **6,198 (77%)** change pulses in at least one frame.
- **Spread.** 265/384 role-groups admit pulse-changing gate-passers. The median class size per source is 7–37, except nov27 at 1.5.
- **Cost.** A uniform wrong fill drawn from the real gate-passing class (`hq_gatefill`, 5 draws) costs 0.22 / 0.17 / 0.26 / 0.37 / 0.16 points. That is **0.9–3.9%** of the HQ gain, against the study's 1.0–2.1%. Paired 95% CIs: [0.11, 0.35], [0.12, 0.23], [0.19, 0.33], [0.19, 0.55], [0.12, 0.20].
- **Conclusion.** The conclusion "cheap to fill" survives at frame level, but the stated numbers belong to a narrower class than the one a gate-only A3.H would face.
- **Oracle labelling.** The study's oracle note says the free bits are "available to a receiver that already has the rest of the role exact". That holds only if A3.H has already resolved the pulse-changing alternatives, and the gate alone does not resolve them in 265/384 role-groups.

### 5. Overstated wording

| Wording | Problem |
|---|---|
| "reaches A1's 25% line … (nov27: 21.2%)" | One source; the CI is [11.2, 33.4] and straddles 25; ESR-equivalent is 38.7%, and A1's line is "ESR or LSD". With the fine-gain fill it is 22.5%; with a random j10 under whole-role output, 24.9% (verifier) |
| "about 40 points in HQ-heavy material" | n = 1 source (nov27) |
| "gain grows with the HQ share" | 5 sources, monotone in rank; HQ share is confounded with content; descriptive only |
| "CI excludes zero in 5 of 5 sources, which works out to about 5–7 points per 10 points of HQ share" | Non sequitur: CI exclusion does not imply the ratio. The ratio itself (4.75–7.05) is correct |
| "Fine-gain cost on a clean background (all other hidden bytes exact)" | `clean_bg_fg_wrong` applies the wrong bits to HQ frames only, and the role's TCX/ACELP frames keep the true j10. No single mask byte produces that state, so it underestimates a realizable receiver. The study's README does describe the construction |

### 6. Minor

The bootstrap drops replicates that map beyond 75% (0.1–0.35% for the gain differences). This makes the gain CIs slightly conservative, which is harmless.

## Oracle leakage and controls

- **Labelling.** Every headline condition's truth use is labelled: committed bytes, all_exact/clean_bg, free-bit identification, wrongness of draws, and the clean reference.
- **Blind inputs.** HQ selection equals the clear mode byte F8–FB (verified 5/5). K5 uses clear F8 counts, and donor fill uses role-0 plaintext. All three are blind.
- **Unlabelled leakage.** None found. The one understatement is the free-bit "available to a receiver" note (finding 4).
- **Controls.** Every headline number has a paired baseline (`r1_donor` or `hq_exact`) plus the bit-identical `all_exact` and A1-reproduction controls. The adequacy problem is the choice of baseline (finding 1), not a missing control.

## Sealed data

- **What the study read.** The study's code reads only the five syn-dev eval npz files (pool `eval` in the receipt, hashes match), the stream receipt, A1's steady.py/json and the probe binary.
- **Sealed paths.** A grep of its scripts and logs finds no reference to `work/benchmark`, syn-test, transfer, contrib or `build_mask_benchmark`.
- **nov27-programme.** It comes from `examples/nov27/programme.192.gz`, a syn-dev source and not a TEST capture.
- **Census figures.** The census context numbers (22.5%, 0.3–80.7%, 26.1%) are hard-coded from `work/handoff-check/census/summary.json`. That census pools all local archives, including the TEST Nov 26 10:08 session. This is a derived-summary read, not a capture read. It is not a violation, but those context figures are not TEST-free.
- **Verifier reads.** The verifier read no TEST capture, DEV capture, contrib dump or sealed file.
- **Verifier writes.** Importing the study's `run.py` left a bytecode cache, `__pycache__/run.cpython-313.pyc`, in the study directory. The verifier deleted it, so the directory is back to its original contents. The verifier wrote no other file outside `verify/`.

## Files

- `recompute.py` → `recompute.json`: point and bootstrap recomputation, receipt totals, plan-structure checks
- `rerun.py` → `rerun.json`: 10-row re-decode, plus verifier condition `hq_role_k5_j10` (25 decodes)
- `gate_class.py` → `gate_class.json`: gate-passing j10 class enumeration, plus verifier condition `hq_gatefill` (25 decodes)

Reproduce: `python3 work/a3h/a1-value/verify/recompute.py; python3 work/a3h/a1-value/verify/rerun.py --workers 2 --draws 5; python3 work/a3h/a1-value/verify/gate_class.py --workers 2 --draws 5`
