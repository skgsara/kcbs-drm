# Protocol: A3.1-T blind TCX20 role-1 pipeline on syn-dev (development study)

Written 2026-11-30, before any evaluation-split case was run. Sections 1–6 were written before the calibration
run's results were looked at. Section 7 records the calibration outcome and the frozen values; it was written after
the calibration run and before the evaluation run. Nothing in sections 1–7 is changed after the evaluation run. If
anything has to change after that, both versions are reported in the README.

## 1. Question

Can role 1's hidden bytes j5..j9 be recovered blind from TCX20 frames, using only what a KCBS receiver has (role 0
and role-1 j0..j4 from the text side channel, clear mode bytes), and with what exact-role, false-accept and abstention
rates on held-out music sources?

## 2. Data and split (by source)

- Syn-dev music streams `work/phase1/streams/{eval,prior}` (stock EVS 13.2 kbps SWB encodes). One case = role 1 of
  one 60-frame group.
- **Calibration (tuning) sources:** the five `wjs-*` tracks and `wangjaesan-02-seashore` (all from the Wangjaesan
  album). **Evaluation sources:** `nov27-programme`, `librosa-vibeace`, `librosa-brahms`, `librosa-fishin`. The two
  sets share no source and no album.
- **Base pool (blind):** role 1 has n_tcx ≥ 4 TCX20 frames (mode byte 0xFC–0xFF), n_sc ≥ 2 scored cycles (role-1 and
  same-cycle role-0 frames both TCX20 and not ACELP→TCX transition frames; the transition flag is frame bit 8, the MSB
  of the text-known j0) and n_self ≥ 1 same-role pair (role-1 frames in cycles c and c+1 both non-transition TCX20).
  Mixed roles (TCX20 plus HQ/ACELP frames) are kept; only their TCX20 frames are used.
- **Sampling:** calibration 10 random base-pool cases per calibration source (60; seed 101). Evaluation: 100 random
  base-pool cases from the evaluation sources (seed 202). Null-reference control: 40 random cases of the evaluation
  sample (seed 303).

## 3. Pipeline (blind; `scripts/pipelib.py`, `scripts/run_cases.py`)

Simulation: each case draws a random true mask m5..m10; role-1 bytes j5..j10 are "encrypted" with it. Candidate mask
values are absolute bytes, so candidate indices carry no truth information. Unknown, not-yet-hypothesised bytes stay at
mask value 0. j10 is held at mask value 0 throughout (wrong with probability 255/256) and reported as unresolved.

1. **Eligibility:** base pool and n_tcx ≥ K (K chosen on calibration, section 6).
2. **Beam** j5 → j6 → j7, width k (k = 5 primary; k = 10 also reported). At byte j, each beam prefix is expanded with
   all 256 values; the score is the `det` score of `work/a3h/tcx20/scripts/l2_test.py`: mean over scored cycles of
   cos(smooth3(|x|·D), smooth3(|x_ref|·D)), D = the candidate's lines determined by bytes ≤ j, x_ref = the text-known
   role-0 frame of the cycle; a forced BER exit scores −2. The k best of all expansions (by that score) are kept.
3. **Gate:** for every final prefix, all 65,536 (j8, j9) values, the strict exact TCX20 gate
   (`tcxprobe.canonical(strict=True)`; ctx-HM overflow frames exempt) on every TCX20 frame of role 1, AND over frames
   (early exit; same survivor set as decoding everything).
4. **Classes and scores:** survivors with identical |x| on the level-10-determined lines (lines that do not depend on
   j10) of the used frames (scored cycles and same-role pair frames) form one evidence class.
   - Cross-role X: mean over scored cycles of cos(smooth3(|x|·D10), smooth3(|x_ref|·D10)).
   - Same-role S: mean over same-role pairs (c, c+1) of cos(smooth3(|x_c|·M), smooth3(|x_c+1|·M)), M = D10_c ∧ D10_c+1.
5. **Selection:** the class with the largest X. Classes that tie exactly for the largest X (|ΔX| ≤ 1e-12) are
   merged into one selection, and only bits constant across the merged set are committed. (Calibration-stage
   change, made after 8 calibration cases and before any evaluation case: the first draft abstained on X ties; one of
   the first 8 calibration cases was such a tie, between two classes with the same j5..j8. That partial run was
   discarded and calibration restarted from scratch with this rule.)
6. **Accept** only if (a) S ranks the selected class (or one of the merged tied classes) strictly above every other
   class of the pool, and (b) the floor
   z = (X_sel − μ0)/σ0 ≥ z*, where μ0, σ0 are the mean and SD of X over 400 random (v5..v9) keys of the same case (j10 at
   mask 0, same frames, same reference). Otherwise abstain. Empty pool: abstain.
7. **Output on accept:** j5..j8 of the selected class (if the class holds one j5..j8 combination; otherwise only the
   constant bytes are committed), j9 with the bits that vary within the class flagged unresolved (they change only signs,
   residual bits or lines outside the scored evidence), and j10 unresolved.

## 4. Metrics (evaluation split, frozen rule)

- Exact j5..j8: accepted, the selected class holds a single j5..j8 combination, equal to the truth.
- Correct j5..j9 (class): accepted and the truth is in the selected class (every committed bit right).
- Exact j5..j9 (unique): accepted and the selected class is exactly the truth.
- False accept: accepted and the truth is not in the selected class (some committed byte or bit is wrong).
- Abstain. Truth in the final beam. All by number of TCX20 frames (bins 4–7, 8–10, 11–13, 14–15) and by source.
- 95% Clopper–Pearson intervals; for zero counts, the one-sided 95% upper bound.

## 5. Controls and failure-mode tests

- (i) **Truth-prefix removed** (noTP): in cases whose final beam holds the truth prefix, its survivors are removed and
  the rule re-applied. Every accept there is wrong. Also reported: the natural cases where the beam lost the truth.
  Stress variant noT: only the truth's own class removed (truth prefix kept), as when the truth fails the gate.
- (ii) **One-byte-off neighbours** (ext): the two highest-det j6 values and the two highest-det j7 values that differ
  from the selected prefix in that byte only, and are not already in the final beam, are enumerated with the gate;
  their survivors join the pool and the rule is re-applied (also with the truth prefix removed, ext_noTP).
- (iii) **Null reference:** the whole k=5 pipeline, including its own random-key null, rerun with role-0 reference
  frames from a group of another source of the same split. The accept rate should be near zero.
- Positive control: the truth (with j10 at mask 0) is checked against the gate on every TCX20 frame.

## 6. Calibration procedure (decided before looking at calibration results)

On the 90 calibration cases (k = 5):
- For each K in 4..15, over calibration cases with n_tcx ≥ K, collect W(K) = the z values of every **wrong**
  selection that passes (a), from the main, noTP, ext and ext_noTP pools.
- z*(K) = max(2.0, max W(K) + 0.5).
- CA(K) = number of correct main-pool selections that pass (a) with z ≥ z*(K).
- K = argmax CA(K); ties go to the smaller K. z* = z*(K).
- The noT stress pools are not used for calibration (their natural frequency, the truth failing the gate, is part of
  the main pools); they are reported.
- k = 10 uses the same K and z* (not separately calibrated).

## 7. Calibration outcome and frozen values (written after the calibration run, before any evaluation case ran)

Receipts: `results/cal_records.jsonl` (sha256 `fc1b0e180d7a00c6…`), `results/calibration.json` (sha256 `ab18c4caa320c13e…`),
`results/cal_run.json`.

**What calibration showed.** 60 calibration cases, k = 5. Section 6's procedure on n_tcx gives K = 4,
z* = 10.1542: two would-be false accepts (wrong selections passing (a)) had z = 9.654, both from one case
(wangjaesan-02 group 68, truth prefix removed, in the noTP and ext_noTP pools). With that floor only 14 of the 51
correct selections would be accepted. That case, and the only main-pool wrong selection (wangjaesan-02 group 39,
which (a) rejected), have 15 and 12 TCX20 frames but only **one** frame without ctx-HM. The strict gate exempts most
of what it tests on ctx-HM frames (work/a3h/tcx20: a wrong byte passes 0.85–0.97 of ctx-HM frames against
0.03–0.06 without ctx-HM), so n_tcx is the wrong eligibility variable: no other calibration case had a single
wrong-prefix gate survivor.

**Refinement (made here, before evaluation).** The eligibility variable becomes **n_gate = number of role-1 TCX20
frames without ctx-HM**. It is blind: the ctx-HM flag lies in text-known bytes (j2 region and clear bytes). Section
6's procedure, unchanged otherwise, run on n_gate over K = 0..15, gives **K = 2, z* = 2.0** (no would-be false accept
at n_gate ≥ 2, so z* sits at its pre-declared minimum and the floor is not binding on calibration). The base-pool
requirements (n_tcx ≥ 4, n_sc ≥ 2, n_self ≥ 1) stay.

**Frozen rules.**
- **Primary:** base pool, n_gate ≥ 2, beam k = 5, sections 3.2–3.7 with z* = 2.0.
- **Secondary (as pre-declared in section 6):** base pool, n_tcx ≥ 4, k = 5, z* = 10.1542.
- k = 10 is reported under both rules with the same K and z*.
- All metrics of section 4 and all controls of section 5 are reported for both rules; the README leads with the
  primary rule and states that its eligibility variable was changed after the calibration run.

In-sample calibration figures (optimistic by construction): primary 50 accepted of 58 eligible, 50 correct, 0 false
accepts, 8 abstentions (all empty pools after the beam lost the truth); secondary 14 accepted of 60, all correct.

## 8. Post-evaluation record (added after the evaluation run; sections 1–7 unchanged since 19:30 UTC)

- The evaluation run started at about 19:30 UTC, after section 7 was written. The frozen rules (K, z*) were not
  changed afterwards, and both rules are reported.
- **Metric bug fixed after evaluation.** `scripts/evalib.py outcome()` had computed "exact j5..j8" as
  "truth in the selected class and a single j5..j8 combination". Section 4 defines it as "a single j5..j8 combination,
  equal to the truth". The code now follows section 4. This moves the 4 j9-only false accepts into exact j5..j8.
  No accept/abstain decision depends on it.
- **`results/calibration.json` was regenerated twice after the evaluation,** with the bug fix and with added
  diagnostics (wrong-prefix survivor counts). Its sha256 therefore differs from the one quoted in section 7. The chosen
  values are unchanged: primary n_gate ≥ 2 with z* = 2.0, pre-declared n_tcx ≥ 4 with z* = 10.1542.
- **Added after evaluation, descriptive only (no rule change):**
  - false accepts split into j5..j8 and j9-only;
  - abstention reasons;
  - wrong-prefix survivor counts;
  - an exploratory "j9-cautious" output policy (commit j9 only when no other gate-surviving class shares the selected
    j5..j8);
  - a low-n_gate stress test (`scripts/stress_lowgate.py`);
  - an exploratory beam-widening rerun of empty-pool cases (`scripts/widen.py`);
  - a per-frame gate pass-count diagnostic (`scripts/gate_diag.py`).
  None of these was frozen before the evaluation, and the README labels them as such.
