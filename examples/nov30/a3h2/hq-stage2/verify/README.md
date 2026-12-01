# Adversarial verification of `work/a3h2/hq-stage2` (A3.H Stage-2 replacement and checkpointed enumeration)

Verifier directory: `work/a3h2/hq-stage2/verify/`. Date 2026-11-30, about 21:55–22:30 UTC. Nothing outside
this directory was written: the strace audit of the verifier's decoding runs shows writes only under
`verify/results/`, and `git status` stays clean. Every number below comes from a JSON receipt in
`verify/results/`. All data are syn-dev synthetic encodes.

## Question

Does the study's summary survive these checks?
1. Recompute every key number from its receipts and its per-case pools.
2. Rerun a central experiment with new seeds on roles the study did not run.
3. Look for oracle leakage, tuning/evaluation contamination, vacuous controls and bad denominators.
4. Check sealed-data and capture compliance.
5. Check whether the headline and the decision follow from the evidence.

## Answer: partly

**Confirmed:**
- **The receipts reproduce exactly.** An independent re-implementation of the decision on the stored pools
  gives 0 mismatches against the recorded outcomes (`recompute.json` → `mismatches_vs_recorded`). Every key
  number in the summary matches: survival curves, end-to-end tallies, the floor, the CP bounds, prev and self
  ranks, and timings.
- **The enum probe is bit-exact** on a new-seed slice built from condition-B inputs of 20 evaluation-source roles
  (`validate_slice.json`). This includes the 4-byte score mode (j5..j8 at H = 224) that d2's final ranking uses,
  which the study's own validation never covered:
  - 24,750 S224 scores, max absolute difference 0.0;
  - 8,250 S200 and 8,250 S176 scores, 0.0;
  - 21,480 gate and 21,480 pulse checks on random **wrong** (j5, j6, j7) prefixes, 0 mismatches;
  - 21,480 gate checks on the true prefix, 0 mismatches.
- **d2 beats the baseline on evaluation roles too.** The study never ran this control; I did
  (`summary.json` → `evaluation_baseline_control`). On the study's 14 evaluation roles, at N = 1/2/4/8/16:
  - baseline (control) survival 0/0/1/3/6, reaching 10 only at N = 256;
  - d2 10/10/11/11/11.
  - S176 (j5, j6) ranks were reproduced in 14/14 roles.
- **No oracle leakage into selection.** The tie-break key hashes the text-known j0..j4 and the candidate bytes
  only. The truth is used only to locate ranks, build the removed pools and set `j10_free` (label-side and
  disclosed).
- **The protocol freeze holds** (`freeze_check.json`):
  - The decision code and the binary match the freeze hashes.
  - Evaluation started at about 21:06:09. No evaluation output existed before about 21:08:51.
  - The only post-freeze change, to `summarize_e2e.py` at 21:06:45, is reporting-only, and my independent
    recomputation agrees with the as-run outcomes.

**Not supported:**
1. **"d2 fixes the Stage-2 search for role 1" does not generalize.**
   - I ran 6 new evaluation-source roles the study did not run (selection seed 9091, tie seed 7919·id + 104729,
     d2 re-implemented from protocol.md). d2 handed the truth on in only **2/6** (95% CI 0.04–0.78).
   - Pooled over 20 evaluation roles: **13/20** (CI 0.41–0.85).
   - All **5/5 librosa-brahms** roles are lost (83, 103, 97, 94, 100). Excluding that source, 13/15.
   - The new losses are 2 at the S176 cut (ranks 8,890 and 28,811) and 2 at the P = 16 cut (ranks 36 and 59).
   - d2 is clearly better than the baseline. It is not a fix.
2. **The "0 wrong accepts" controls are nearly vacuous for the frozen rule.** On evaluation
   (`recompute.json` → `e2e.evaluation.controls`):
   - Only 4 of the 11 truth-removed pools, and **0 of the 5 null runs** (selected prev 0.54–0.73), reach the
     floor at all.
   - All 4 pools that reach it hold at least about 127k classes, so "self first among all classes" passes by
     chance with probability about 1e-5. The expected number of chance accepts under the floored primary rule
     is about 0 (`expected_chance_accepts_primary_floor` = 0.0).
   - On tuning, the expected number of chance accepts is 0.0036 even without the floor.
   - So 0/11 and 0/5 are true counts, but the rule could practically not fail them. Only 5 small evaluation
     control pools (4–91 classes: removed 22, 15 and 12; absent 97; null 22) test the self check at all.
3. **On fresh roles, the no-floor rule made a wrong accept, and the floor caught it.**
   - Case 100 (librosa-brahms, 15 LR frames): the truth was not handed on, and the 16 wrong prefixes left
     **7 classes**. The prev-first class was also self-first, so the primary rule without the floor accepted a
     key wrong in all six hidden bytes (`case100.json`).
   - Its prev was 0.6825, far below the floor of 0.85152, so the frozen rule abstained.
   - `top100` without the floor also wrong-accepted case 62 (a pool of 100,989 classes).
   - So the study's recommendation to drop the absolute floor, because it "only removes true keys", is
     contradicted. The floor is the only guard that stopped a wrong accept in a small, prefix-absent pool.
   - Pooled over 20 evaluation roles (`summary.json` → `pooled_evaluation_outcomes`):
     - primary rule with the floor: **1 exact / 0 wrong / 19 abstain** (95% upper bound 0.14 on wrong accepts per
       role);
     - without the floor: **4 exact / 1 wrong / 15 abstain**.
4. **The exact accepts cluster by source.**
   - 3 of the 4 no-floor exacts are the 3 nov27-programme roles with 11–15 LR frames and pools of 5–99 classes.
   - The only floored exact (57) is from wangjaesan-02-seashore. That is track 02 of the same archive.org album
     as all five tuning tracks (01, 04, 07, 10, 13).
   - On new nov27 roles, 36 (5 LR frames, 125,713 classes) and 28 (15 LR frames, 32 classes; truth self rank 9)
     both abstained.

**Minor inaccuracies in the study:**
- "Baseline reaching 10/14 only at N = 256": the baseline already reaches 10 at N = 128.
- "35–40x per prefix": the measured wall ratios are 35.2–42.0, and 70–84 in process-seconds.
- "Truth first on prev 8/11": the truth was actually *selected* in 7/11. Case 75's top-prev tie went to the other
  class, which did not change the outcome.
- The README says d2 tuning "reused stored S176/S200". The stored `stage2/case*.npz` files have no `c7`, so
  everything was recomputed. This is harmless.

## Method

- **`recompute.py`**:
  - recomputes the survival curves from `stage2_tuning.jsonl` and `stage2_d2_tuning.jsonl`;
  - recomputes the floor from W and the CP bounds;
  - re-decides every main, truth-removed, prefix-absent and null pool from `results/e2e/*.npz` with its own code
    (primary and `top100`, with and without the floor);
  - checks that every member of a pulse class has the same prev and self (maximum deviation 0.0);
  - measures how informative each control is: the number of classes, the selected class's self rank, whether it
    can pass the floor, and the chance acceptance level (1/n classes, or 1/min(n, 100) for `top100`);
  - checks the probe timing receipts against the beam study's `e2e_B*.jsonl`.
- **`rerun.py base`**: the baseline (control) Stage 2 on the study's 14 evaluation roles. It takes the children of
  the top 256 (j5, j6) by S176, ranked by S200, as in the study's `stage2.py`, with the study's tie seed.
- **`rerun.py new`**:
  - 6 unrun evaluation-source role-1 cases, chosen round-robin by a new seed (9091), with a new tie seed;
  - d2 and the baseline re-implemented from protocol.md (B6 = 4096, P = 16, N = 16);
  - the study's `stage4.stage4_prefix` (enum probe);
  - the decision re-implemented with the frozen floor 0.85152;
  - truth-removed pools.
  - Thresholds and rules are the study's frozen ones. Nothing was tuned on these roles.
- **`validate_slice.py`**: the enum probe against the term probe's full LIGHT decode plus `det_cont` and
  `canonical_termination`, on condition-B frames (ciphertext with j0..j4 applied, role-0 context and reference),
  seed 4711.
- **`freeze_check.py`**: hashes against `protocol_freeze.json`, plus file mtimes.
- **`case100.py`**: details of the wrong accept.
- **`summarize.py`**: writes `summary.json`, and audits the strace logs of the decoding runs.

## Oracle conditions

These are the same as the study's:
- The true mask j5..j10 is a **label**. It is used only to locate the truth in rankings, to build the
  truth-removed pools, to set `j10_free` (label-side) and to score outcomes.
- Role-1 j0..j4 take their true values, standing in for the text side channel.
- Role-0 plaintext (text key) gives the reference and the decoder context.
- Clear mode bytes define the frame sets.
- The verifier's new-role selection uses only case ids and sources, no labels.

## Controls

- **Baseline Stage 2 on evaluation roles.** The study lacked it. Here: 6/14 at N = 16, against d2's 11/14.
- **New-role truth-removed pools.** 2 roles: 0 wrong accepts under every rule.
- **Chance-level analysis** of the study's controls (see Answer, item 2).

## Limits

- Only 6 new roles (about 17 minutes of wall time with 2 probe workers), drawn from the 3 evaluation sources with
  unrun roles (librosa-fishin and librosa-vibeace were already exhausted). Pooled rates have wide intervals.
- No null runs were rerun. The 2 null runs the study cut (103 and 109) were not attempted.
- The study's own runs cannot be audited for file access after the fact. Only its code (grep) and the verifier's
  runs (strace) were checked.
- The chance-level figures assume self is exchangeable among the compared classes. This is a yardstick for how
  much power a control has, not a measured false-accept rate.
- Timings (0.71 µs and 81.4 µs) were taken from the receipts and not re-timed. The new-role Stage-4 prefixes took
  5.8–9.3 s each.

## Data read (test_capture_reads)

- **Capture files read: none.** No DEV or TEST capture, no key file, no March dump. Nothing under
  `work/benchmark`, no syn-test file, and `build_mask_benchmark.py` was not run.
- The strace audit (`summary.json` → `data_access_audit`) found 0 accesses to `contrib/kcbsdrm/{reference,keys}`,
  `work/benchmark`, syn-test or dump paths. The only `contrib` paths touched are code in `contrib/kcbsdrm/scripts`,
  pulled in by the read-only import chain a3hlib → role0-labelled/common.py.
- **Read (syn-dev and code):**
  - `work/a3h2/hq-stage2/{results,scripts,src,protocol.md,README.md}`;
  - `work/a3h/beam/results/{cases.npz,cases.json,e2e_*.jsonl,picked.json,tune_stage2.json}`;
  - `work/a3h/beam/{a3hlib,pipeline}.py`;
  - `work/handoff-check/{probe,synthetic,role0-labelled}` code;
  - `work/phase1/streams/receipt.json`.

## Reproduce

From the repository root, with `export PYTHONDONTWRITEBYTECODE=1`:

```
python3 work/a3h2/hq-stage2/verify/recompute.py
python3 work/a3h2/hq-stage2/verify/rerun.py base --ids 83,106,80,22,63,103,109,74,15,57,97,75,12,59
python3 work/a3h2/hq-stage2/verify/rerun.py new --k 6          # 94,36,56,100,28,62
python3 work/a3h2/hq-stage2/verify/validate_slice.py
python3 work/a3h2/hq-stage2/verify/case100.py
python3 work/a3h2/hq-stage2/verify/freeze_check.py
python3 work/a3h2/hq-stage2/verify/summarize.py <strace logs>  # runs were wrapped in strace -f --seccomp-bpf -e trace=%file
```

## Files

- **Scripts:** `recompute.py`, `rerun.py`, `validate_slice.py`, `case100.py`, `freeze_check.py`, `summarize.py`.
- **Results (`results/`):**
  - `recompute.json`, `summary.json`, `validate_slice.json`, `case100.json`, `freeze_check.json`;
  - `rerun_base.jsonl`, `rerun_new.jsonl`, `rerun/new_case*.npz` (pools);
  - logs: `*.log`, `rerun_started.txt`.
