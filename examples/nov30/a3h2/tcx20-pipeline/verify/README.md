# Adversarial verification of A3.1-T (blind TCX20 role-1 pipeline)

Verifier folder `work/a3h2/tcx20-pipeline/verify/`. Nothing in the study's own files was changed: the study's code
was only imported, and every output went to `verify/`. Synthetic development evidence only. Every number below
comes from a JSON receipt in `verify/results/`.

## Verdict: partly confirmed

**What holds.**
- Every key number recomputes exactly from the study's per-case records, using independent code.
- A fresh replication reproduces the main result: 76 evaluation-source roles the study never ran, with new masks.
- For roles with **n_gate ≥ 4**, the safety claim stands: no wrong j5..j8 commit, and no wrong prefix surviving the
  gate, in 170 natural roles (study 98 + fresh 72).

**What does not hold.**
- **The decision's eligibility scope (n_tcx ≥ 4, n_gate ≥ 2) is refuted at n_gate = 2–3.** Low-n_gate roles that meet
  the frozen eligibility rule produced wrong j5..j8 commits that passed both acceptance checks. The study's evaluation
  had only 2 such roles.
- Two related claims fail at n_gate 2–3 for the same reason:
  - "safety comes from the gate";
  - "keep n_tcx ≥ 4 with n_gate ≥ 2" is enough.

## 1. Recomputation of the key numbers (`results/recompute.json`)

All of these match the study's receipts:
- **Primary rule, k = 5:**
  - 72 accepted, 72 exact j5..j8, 68 correct class, 52 j9 fully pinned, 4 false accepts (all j9-only), 0 wrong j5..j8;
  - abstentions 19 / 4 / 5 / 0;
  - truth in beam 81.
- **k = 10:** 74 / 74 / 4.
- **Pre-declared rule:** 5 accepted, 0 false.
- **Wrong prefixes and controls:**
  - wrong beam prefixes 419 (k = 5) and 917 (k = 10), none with survivors;
  - neighbours: 308 prefixes, 0 survivors;
  - noTP 0/81 and 0/83, every pool empty;
  - noT 13/77 (1/77 under the pre-declared rule), all 13 j9-only;
  - null reference 0/40, every pool empty;
  - positive control 96/100.
- **The 4 false accepts:** X deficit 0.000176–0.000297, z 4.87–9.76.
- **Breakdowns:** by source, by n_tcx bin and by n_gate bin all match.
- **Calibration** (own reimplementation of protocol §6):
  - n_tcx: K = 4, z* = 10.1542, 14/60 accepted;
  - n_gate: K = 2, z* = 2.0, 50/58 accepted, 0 false.
- **DEV:** eligibility 866 of 1,689; transfer figures 0.627 / 0.855 and 0.377 / 0.667.
- **Stress test and widening:** the study's figures match.
- **Sampling:** the study's evaluation sample rebuilds exactly from its seed (202): the same 100 roles and case
  indices (`rerun_run.json` → `sampling_check`).

Small corrections:
- **"64 of the 72 pools held a single class" is wrong.** 62 held one class. The other 2 had several classes tied
  exactly in X, which were merged. The study's `single_class_pool` field counts pools with no runner-up, not pools
  with one class.
- **The 0/100 per-role rate counts 28 abstentions.** Per accept it is 0/72, with a one-sided 95% upper bound of 4.1%
  rather than 2.9%.
- **Among multi-class pools, X picks j9 no better than chance.** Of the 10 accepted pools with more than one class,
  X picked the truth's class in 6. It picked it in 4 of the 8 with a nonzero margin. Margins of correct picks
  (4e-5 to 5e-4) overlap those of wrong picks (1e-4 to 3e-4). Every one of the 62 single-class accepts was correct.
  So the j9 successes come from the gate, not from X, and the study's suggested "margin to the runner-up" rule
  amounts to the j9-cautious policy.
- **Calibration had already shown the j9 weakness** (`calibration.json`, in-sample). Its noT stress pools gave
  4 wrong j9 accepts out of 50 at z* = 2.0. The protocol excludes noT from calibration, and the README does not
  mention this.

## 2. Fresh replication (`results/rerun_summary.json`)

**Setup.**
- **Cases:** all 76 evaluation-source base-pool roles that are not in the study's sample.
- **Masks:** new (salt 9).
- **Rule:** the frozen primary rule (k = 5, z* = 2.0, neighbours on), run on the study's own pipeline code.
- **Decision rule:** reimplemented independently.

**Results** (shown against the study's 100 roles):

| | Fresh 76 | Study 100 |
|---|---|---|
| Accepted / exact j5..j8 | 61 / 61 (69.5–88.5%) | 72 / 72 |
| False accepts (all j9-only) | 2 (0.3–9.2%); among accepts 2/61 | 4; among accepts 4/72 |
| Wrong j5..j8 commits | 0/76 (upper bound 3.9%) | 0/100 |
| Truth in beam | 68 | 81 |
| Positive control | 74/76 | 96/100 |
| Abstentions: beam lost / truth fails gate / S disagrees / floor | 7 / 2 / 6 / 0 | 19 / 4 / 5 / 0 |
| noT stress | 11/66 wrong accepts, all j9-only | 13/77 |
| j9-cautious policy (post hoc in the study; a fresh test here) | 56 j9 commits, 0 false accepts (upper bound 3.9%) | 64, 0 |

Pooled with the study's 100: 0/176 wrong j5..j8 commits (upper bound 1.7%), or 0/133 per accept (upper bound 2.2%).

**But the gate did not remove every wrong prefix.** In `nov27-programme` group 18 (n_tcx = 8, n_gate = 2, eligible
under the frozen rule), the beam lost the truth.
- One wrong beam prefix kept 21 gate survivors.
- Two wrong neighbour prefixes kept 2 and 61 survivors.
- Under the true prefix, 68 classes with a wrong j8 survived (`wrong_prefix_survivor_cases`).
- The pipeline selected a wrong j7/j8 at z = 5.39, well above z* = 2.0. Only the same-role S check disagreeing
  stopped it.

So in the fresh data, wrong prefixes survived the gate in 1 of the 4 roles with n_gate 2–3, and in none of the 72
roles with n_gate ≥ 4.

## 3. Low n_gate roles that meet the frozen eligibility (`results/stress_eligible_summary.json`)

**Why this test.** The study's stress test waived n_tcx ≥ 4: 22 of its 24 roles at m = 2 would not have been eligible.
Its README says the one wrong-j5..j8 accept "is excluded by n_tcx ≥ 4". It leaves out one of the two eligible m = 2
roles in its own records, `librosa-fishin` 9 (n_tcx = 4, n_hm = 2). That role had 144 wrong-prefix survivors and a wrong
selection at z = 2.2 ≥ z*, stopped only by S (`recompute.json` → `study_stress_frozen_eligible_rows`).

**Setup.**
- 30 evaluation-source roles with at least 2 ctx-HM frames.
- Each was cut to a contiguous block with exactly m gate frames and **at least 4 TCX20 frames** in total, so every run
  meets n_tcx ≥ 4, n_sc ≥ 2, n_self ≥ 1 and n_gate ≥ 2.
- Frozen primary rule, k = 5, new masks.

**Results:**

| m (= n_gate) | Runs | Wrong-prefix survivors | Accepted | False accepts | Wrong j5..j8 accepts |
|---|---|---|---|---|---|
| 2 | 28 | 4 roles | 10 | 3 | 1 (`fishin` 30: z = 4.03, S agrees, 640 wrong-prefix survivors) |
| 3 | 30 | 1 role | 12 | 3 | 1 (`fishin` 9: z = 3.45, S agrees, 5 wrong-prefix survivors) |

- Pooled: **2/58 wrong j5..j8 commits (95% CI 0.4–11.9%)**, from 2 distinct roles; 2 of 22 accepts.
- The m = 2 and m = 3 runs reuse the same roles, so they are not independent.
- Both wrong commits passed the floor and the S check.
- On DEV, 42 of the 866 eligible roles (4.8%) have n_gate 2–3 (`recompute.json` → `dev`).

**Reading.**
- The decision's "Go for j5..j8 on n_tcx ≥ 4, n_gate ≥ 2" is not supported below n_gate = 4. The data supports it
  only for n_gate ≥ 4.
- At n_gate 2–3, ctx-HM frames add almost no gate power: the pipeline then leans on S agreement, which can fail.

## 4. Leakage, contamination, controls

**Oracle leakage: none found.**
- Truth is used only for labels, the noTP / noT / ext_noTP control pools, `truth_gate` and the truth ranks.
- Selection, ties, the null and the beam use only absolute mask values under a random mask.
- Case fields (`build_cases`) use role-0 decodes, the mode byte and the j0 MSB, all known to a receiver.
- **The ctx-HM flag is blind.** Its value never changed when j5..j10 were XORed with random masks: 0 changes over
  2,167 evaluation-source and 7,915 calibration-source role-1 TCX20 frames, in each of 3 draws
  (`results/ctxhm_check.json`).

**Tuning vs evaluation.**
- **Sources** are disjoint between calibration and evaluation.
- **The eligibility change happened after calibration** (n_tcx to n_gate). It did not change which evaluation roles
  were eligible: none of the 100 has n_gate < 2. Its only effect was to lower z* from 10.15 to 2.0, a floor that never
  binds (the smallest z of any non-empty selection is 4.70).
- **The freeze cannot be verified independently.** protocol.md was rewritten after the evaluation (mtime 20:33), and
  there is no hash of §1–7 from before the evaluation. File times fit the stated order but leave little room:
  calibration ended at 19:28:23 and the evaluation started at about 19:30:31. pipelib.py and run_cases.py date from
  19:19, before both runs. evalib.py dates from after the evaluation (the disclosed metric fix). My independent rule
  gives the same decisions.

**Controls.**
- **Several controls never reached the accept rule, because every one of their pools was empty:** noTP (81),
  ext_noTP (77) and the null reference (40). They test the gate only.
- The accept rule (S agreement plus the floor) was exercised by:
  - the noT stress, where it accepted 13 of 15 non-empty wrong pools;
  - the stress tests.
- The floor never acted in the evaluation, in the fresh rerun, or in the eligible stress test. The study states this
  itself.

**Post-hoc claims.** These are all labelled as post hoc in the study: the j9-cautious policy, widening and the stress
test. The fresh rerun supports the j9-cautious policy on new roles from the same sources.

## 5. Sealed data and TEST captures

- **Code.** A grep of the study's scripts finds no reference to `work/benchmark`, syn-test, March dumps, TEST captures
  or keys, or `build_mask_benchmark.py`, and no directory listing or glob of `reference/`.
- **DEV captures.** Only `dev_broadcast.py` reads them: 5 files, each read once to parse and once to hash. That
  matches `dev_broadcast.json` → `capture_reads`.
- **Imported helpers.** `pair_analyze.py` and `evs_candidates.py` do no file reading when imported.
- **This verifier** read no capture file, no key file and no sealed data. Its only data inputs were the study's
  receipts, `work/phase1/streams/{eval,prior}` (the 4 evaluation sources plus, for the ctx-HM check, the 6
  calibration sources), and the study's `results/dev_broadcast.json` receipt (not the captures).

## Corrected headline

On 100 held-out syn-dev roles, plus a fresh replication on the 76 remaining evaluation-source roles:
- the frozen pipeline committed exact j5..j8 in 72% and 80%, with no wrong j5..j8 commit (0/176; 0/170 at
  n_gate ≥ 4, upper bound 1.75%);
- 6 of 133 accepts had a wrong j9;
- the z-floor never acted.

Safety comes from the exact gate, but only when there are enough frames without ctx-HM. At n_gate = 2–3, roles that
meet the frozen eligibility let wrong prefixes through the gate (1 of 6 natural roles, study 2 + fresh 4; 5 of 58
truncated runs), and
produced wrong j5..j8 commits that passed every acceptance check (2/58). So the Go applies to n_gate ≥ 4, not
n_gate ≥ 2.

## Reproduce

```
export PYTHONDONTWRITEBYTECODE=1
python3 work/a3h2/tcx20-pipeline/verify/scripts/recompute.py          # recomputation (seconds)
python3 work/a3h2/tcx20-pipeline/verify/scripts/rerun.py              # fresh 76 roles + sampling + ctx-HM checks (~11 min, 2 probes)
python3 work/a3h2/tcx20-pipeline/verify/scripts/stress_eligible.py    # eligible low-n_gate stress (~5 min, 2 probes)
python3 work/a3h2/tcx20-pipeline/verify/scripts/summarize_rerun.py    # summaries
```

Compute: rerun 667 s and stress test about 290 s, each with 2 probe processes. A third-party study (hq-stage2) was
running 2 probes at the same time.

## Files

- `protocol.md`: the verifier's rerun plan, written before the rerun.
- Scripts:
  - `scripts/recompute.py`
  - `scripts/rerun.py`
  - `scripts/stress_eligible.py`
  - `scripts/summarize_rerun.py`
- Results:
  - `results/recompute.json`
  - `results/rerun_records.jsonl`, `results/rerun_run.json`, `results/rerun_summary.json`
  - `results/ctxhm_check.json`
  - `results/stress_eligible_records.jsonl`, `results/stress_eligible_summary.json`
  - logs
