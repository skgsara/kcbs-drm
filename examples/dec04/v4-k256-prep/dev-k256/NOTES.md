# v4-k256-prep, line D: the DEV proxy at K=256 (prerequisite 1, with D5 of prerequisite 2)

> **DRAFT: not frozen, not registered; needs the owner's go-ahead.** Development data only (the two DEV captures).
> Nothing here freezes a listener or registers a test.

## Running log (UTC)

- 17:08 Read PLAN.md (commit 19e222b), the v4-k64 README, critique.json `before_any_v4_freeze`, lsf_joint_k.py,
  rerank_k.py, analyse.py (gboot, band rule, cvfold, dev_analysis, dev_paired, go_stop), critique.py (boot, ece).
  Nothing else was running on the machine (load 1.65 falling; no `run_capture_eval2|run_check.sh|recover_carousel_keys`).
- 17:13 Wrote jobqueue.py, check.py, dev_run.py. Started the line-D driver (cap 2) with only D0 enabled.
- 17:15 **D0 pilot done** (rc 0, wall 131 s with checks, CPU 100.4 s; the search step alone 106 s wall, 100.3 s CPU
  for 20 roles; CPU is user + sys from wait4 of the job's process, which includes its EVS decoder children).
  Checks (`work/v4-k256-prep/dev-k256/pilot/check.json`), all pass:
  - the emulated K=64 pickle is byte-identical to `work/v4-k64/nullreg/after/dev1246-k64-cands.pkl`
    (both SHA-256 2855a697…); the pilot's emulated pickle was then deleted;
  - every non-`x_` array of `dev1246-e64.npz` (25 arrays) equals `nullreg/after/dev1246-k64.npz`'s;
  - the first 64 columns of `top_keys`, `top_S`, `top_chain` of all 20 K=256 records equal the K=64 file's.
  - **Projection for D1–D4:** 100.3 s / 20 roles = 5.02 s CPU per role at K=256. Truth-deleted overhead per role
    taken from the K=64 logs (`work/v4-k64/devtd64/dev1246.log` 1022 s vs `dev64/dev1246.log` 666 s at 280 groups:
    +1.27 s per role). D1+D2 = 490 × 5.02 = 2,459 s; D3+D4 = 490 × 6.29 = 3,082 s; total 5,541 s = **1.54 h CPU**,
    under the 4 h stop. Line D continues.
- 17:15 Enabled D1–D4; D1 and D2 started (2 heavy processes).
- 17:17 Job definitions moved to `dev_jobs.py` (reloaded by the queue every loop). The first driver (pid 10470) had
  imported the old definitions, so it keeps D1–D4 and also picked up D5, D8, D7, D6 when they were enabled (their
  definitions are unchanged, except that the new file adds a test job T5 that D5 needs; the first driver runs D5
  without T5). A second driver (dev_run.py from the new files) waits for the first to exit and then runs T5 (a test of
  tie_audio.py on the 20 pilot roles; redundant if D5 has passed) and D9. Only one driver runs jobs at a time, so line D
  never has more than 2 jobs.
- 17:19 Light test (7.5 s CPU, no EVS decoder) of `cvfold_k`'s feature path on 3 pilot roles with the v3 densities:
  256 finite rows, first 64 rows equal to a K=64 computation bit for bit, `v1_at_k` at 32/64/256 consistent.
- 17:21 Wrote `dev_analyse.py`. Light test (7.5 s CPU) on the K=64 round's fold features
  (`--kmax 64 --cv work/v4-k64/analyse --ties none`): A reproduces `rerank-cv-v3.json` field for field; C64, B64 and A
  reproduce `results.json` `dev_reranker.variants` C, B, A (per-capture top-1, band table, threshold, policy,
  truth-deleted acceptance at 0.7 and at the threshold, acceptance at 0.7, weights exactly); C64 − A pooled
  +0.0102 [−0.0041, +0.0245], 9/4, p 0.267, the K=64 round's figure. These two tests ran outside a queue slot while D1
  and D2 held line D's two slots and no line-C process was running (light, under 60 s CPU, no decoder; noted as a
  minor deviation from "light jobs only inside a free slot").
- **Bootstrap choice, fixed here before any K=256 result exists.** PLAN.md asks for "the group bootstrap of
  analyse.gboot (B = 10,000, seed 20261204, units (capture, gid), stratified by capture, percentile intervals)", but
  analyse.gboot is not stratified. The decisions use `sboot` (gboot's statements with the multinomial draw made within
  each capture, same B and seed). analyse.gboot's unstratified interval and the 10-group-block bootstrap (units
  (capture, gid // 10), stratified) are reported beside it. On the K=64 round's data the stratified and unstratified
  intervals of C64 − A are identical (−0.0041, +0.0245): with one role per group and 490 units per resample the
  statistic lives on a 1/490 lattice.
- 17:24 Logic test of `tie_audio.py` with the decoder replaced by a stub (20 pilot roles; the stub also stood in for
  the pre-check, so no decoder ran and the test says nothing about the audio). Found 1 tie role (dev1246 gid 27: 7 listed keys
  LSF-equivalent to the truth, XOR 1–7 = the low 3 bits of k1, every ACELP frame INACTIVE-coded). Wrote `recompute.py`
  (R) and `make_results.py`; added R to the job list (needs D9).
- Coordination: the prerequisite-2 role (`examples/dec04/v4-k256-prep/lsf-identical/`) reads
  `work/v4-k256-prep/ties/dev.json`; this line writes D5 to `work/v4-k256-prep/dev-k256/ties/`. Once D5 passes, links
  are made at the plan's path. Likewise for the D8 model at `work/v4-k256-prep/model/` (line C's C3 needs it).
- 17:33 **D2 done** (dev0448 normal, 197 roles): rc 0, wall 1,081 s, CPU 1,000 s (5.08 s per role; plan 13–25 min).
  Checks pass: emulated K=64 pickle byte-identical to `work/v4-k64/dev64/cands-dev0448-r1.pkl` (SHA-256 49443f1d…,
  then deleted); emulated npz equal on every non-`x_` array; first 64 columns of the K=256 records equal. D3 started.
- 17:42 **D1 done** (dev1246 normal, 293 roles): rc 0, wall 1,592 s, CPU 1,476 s (5.04 s per role; plan 20–37 min).
  Checks pass: emulated K=64 pickle byte-identical to `work/v4-k64/dev64/cands-dev1246-r1.pkl` (SHA-256 81a5dd9b…,
  then deleted); emulated npz equal on every non-`x_` array; first 64 columns equal. D4 started (D3 and D4 running).
- 17:45–18:07 The machine was loaded (load average 5–7 on 4 cores: another workflow's `hq-beam` job and a recording
  ran beside this line's 2 jobs and line C's 1), so wall times stretched; CPU per role stayed ~5 s (normal) and
  ~5.0–5.1 s (truth-deleted).
- 18:06 **D4 done** (dev0448 truth-deleted, 197 roles): rc 0, wall 1,463 s, CPU 980 s (4.97 s per role; plan
  17–28 min). Checks pass against `work/v4-k64/devtd64/` (pickle byte-identical, SHA-256 3ff7609f…, deleted; npz equal
  on non-`x_` arrays; first 64 columns equal).
- 18:07 **D3 done** (dev1246 truth-deleted, 293 roles): rc 0, wall 2,015 s, CPU 1,506 s (5.14 s per role; plan
  25–42 min). Checks pass (pickle SHA-256 8948b386…, deleted). Truth-deleted sanity on both K=256 files: no pick and
  no v1 pick equals the truth, the truth is never listed, `x_td_full_eq_slots` = 0 everywhere, and every removed key
  decodes to the truth's LSF vectors (`x_td_removed_not_full_eq_slots` = 0); 47 roles (14 + 33) had an 8-key class
  removed, 443 only the truth.
  D1–D4 together: 4,961 s CPU = 1.38 h (pilot projection 1.54 h; plan nominal 1.25 h, upper 2.2 h).
- 18:07 **D5 done** (tie audio, DEV): rc 0, wall 21 s, CPU 14 s, 819 decodes (490 truths + 329 keys).
  - Pre-check passes: on dev1246 gids 2, 3, 6 the sweep build's PCM for the truth key equals the stock decoder's
    (`work/evs_gcc_independent/EVS_dec`), 19,200 samples each.
  - Self-checks pass: all 490 truth decodes and all 329 key decodes equal their saved chains in the K=256 pickles
    bit for bit (the decoding context is reproduced exactly).
  - **47 roles** (dev1246 14, dev0448 33) list keys LSF-equivalent to the truth, **7 keys each** (329 keys), the 8-key
    classes the critique found; every one is LSF-equal on every frame of the group, not only the role's ACELP frames;
    every tie role's ACELP frames are all INACTIVE-coded; the 7 keys differ from the truth in the low 3 bits of k1
    (XOR 1–7).
  - **Audio: in every tie role exactly one key is PCM-identical to the truth: the one that differs in the lowest bit of
    k1 (XOR 1), 47 of 47.** The other six (XOR 2–7, 282 keys) all decode to different PCM: SNR 11.9–63.0 dB against the
    truth, 35–59 of the 60 frames differ. So no tie role has all its ties PCM-identical, and none has none:
    audio-identical scoring sits strictly between exact and LSF-equivalent scoring.
  - None of the 12 natural misses (truth not in the K=256 list) lists a key LSF-equivalent to its truth.
  - Linked at the plan's path for the prerequisite-2 role: `work/v4-k256-prep/ties/dev.{json,npz}` →
    `dev-k256/ties/`.
- 18:07 D8 (both-capture fit, K=256) and D7 (fold features, test dev1246) running; D6 queued.
- 18:23 **D8 FAILED its regression check.** The fit itself ran (rc 0, CPU 960 s; weights table 0.1022, chain 0, prior
  0.9148, static 0, pair 0.3912, nber −0.0052, ninv −2.6069), but `check_model.py` found that its densities are
  **not** equal to v3's (`model/check.json`: `densities_equal_v3` false; options equal; prior equal). Detail
  (light comparison of the two pickles): the static GMM is bit-identical (same 42 EM iterations, same lower bound);
  the pair GMMs (lags 1, 3, 4; lag 2 is lag 3) differ in the last bits: weights up to 5.6e−14, means up to 4.0e−13
  absolute (relative ≤ 2.2e−13), covariances ≤ 1.3e−13 absolute, same iteration counts (45, 68, 49), lower bounds
  equal to ~2e−14. **Diagnosed cause: the BLAS thread count.** PLAN.md's prefix sets OMP/OPENBLAS/MKL_NUM_THREADS=1;
  v3's model and the K=64 round's refit and fold features were made without that setting (analyse.py `run` and
  measure_run.py set only PYTHONDONTWRITEBYTECODE), and the K=64 refit reproduced v3's densities bit for bit there.
  OpenBLAS (scipy-openblas 0.3.34, 4 cores) splits large matrix products across threads, which changes the
  floating-point summation order; the 32-dimensional pair fits are large enough to be threaded, the 16-dimensional
  static fit evidently is not. No other input differs (D1/D2's inputs passed their byte checks; same data, seed and
  options).
  **Action, per PLAN.md section 2 ("a failed check stops its line; the line reports and does not work around it"):**
  line D stops. The queue started nothing after the failure (D6 not started); D7, already running, is left to finish
  so that its own check is on record; the waiting second driver was cancelled (it would have re-run D8). No K=256
  outcome is computed. Rerunning D6–D8 in the reference environment would need 4 BLAS threads per job (OpenBLAS caps
  its threads to the CPUs a process may use, so pinning to one core does not reproduce the 4-thread result), which
  breaks the plan's one-core-per-job rule; that, or an amended check, is the owner's decision.
- 18:34 **D7 done and FAILED its check** (fold features, test dev1246: rc of the search step 0, CPU 1,578 s; the
  `cvfold_k.py check` step exits 1). `cv/check-dev1246.json`: folds and blocks match, but `F[:64]` is not bit-equal to
  `work/v4-k64/analyse/cvfold-dev1246.pkl` for any of the 293 + 197 + 293 roles. The first driver then exited
  (failed: D8, D7; line CPU 7,614 s = 2.12 h). `enabled.txt` was reset to D0–D5 so that a restart of `dev_run.py`
  cannot re-run D6–D8 under the same prefix by accident.
- 18:36 **Diagnosis of D7** (`diag_blas.py`, light, 1 process in a free line-D slot; `cv/diag-blas.json`): keys, truths,
  v1 picks and v1 accept flags are identical; the NaN pattern is identical; six of the seven feature columns (table,
  chain, prior, static, nber, ninv) are **bit-identical**; only `pair` differs: max |Δ| 1.8e−10, max relative
  5.6e−9. Fitting A (K=32 recipe) and C64 (K=64 refit) on each pass's training rows and applying them to the test
  rows gives, on this fold, **identical picks, hits and top-1 (A 246/293, C64 246/293), identical band tables,
  thresholds (0.7 for both) and truth-deleted acceptance at 0.7 (A 175/293, C64 164/293)**; confidences differ by at
  most 2.9e−12 and weights by at most 7.4e−11 relative. A's hits equal `rerank-cv-v3.json`'s dev1246 `per_role.hit`;
  its confidences differ from the frozen ones by ≤ 9.2e−13, so a field-for-field reproduction of `rerank-cv-v3.json`
  (the D9 check) would fail on the floats. Also checked (light): OpenBLAS reports 4 threads by default and 1 under
  `taskset -c 0` even with OPENBLAS_NUM_THREADS=4, so the reference result cannot be reproduced on one core.

## Outcome of line D

**Line D stopped on a regression check, as PLAN.md section 2 requires.** D0–D5 completed and passed every check. D8
(both-capture fit) and D7 (fold features) failed their bit-identity checks; D6, D9 and R did not run. **No decision rule
was evaluated: (b256), (c256) and (d256) are "not evaluated"**, and no K=256 threshold or policy was derived.

Under PLAN.md section 9 the failure is explained by a configuration cause, not by a difference in the computation:
the plan's own job prefix (OMP/OPENBLAS/MKL_NUM_THREADS=1) against reference artefacts fitted with OpenBLAS's default
4 threads. Everything that does not pass through a threaded matrix product (the K=256 searches, the emulated K=64
outputs, the candidate decodes, the prior, the static density, six of seven features, every key and v1 field) is
bit-identical, and the regression variants' decisions are identical on the one fold measured. The owner's decision is
needed for one of:
1. **Rerun D8, D7, D6 without the thread override** (OpenBLAS default threads, one job at a time, so the density fits
   briefly use up to 4 cores), then D9 and R. About 1.2 h CPU (D8 0.27 h, D7 0.44 h, D6 ~0.38 h, D9 + R ~0.1 h); the
   K=256 search outputs (D1–D4) and D5 are reused unchanged. This keeps every check of the plan as written but breaks
   the one-core-per-job rule during the fits.
2. **Amend the D7/D8/D9 checks** to "keys, truths, v1 fields and six feature columns bit-identical; `pair` within
   1e−8 relative; densities within 1e−12 relative; A's and C64's picks, hits, band tables, thresholds, policies and
   truth-deleted acceptance identical to the K=64 round's", and continue with the existing D7 output plus D6, D9
   and R (about 0.5 h CPU). This keeps the CPU rule but changes a check after a failure.

Prerequisite 2's measurement (D5) is complete and not affected (no BLAS fit).

## Key numbers that are final

| item | value | how computed |
|---|---|---|
| D0 pilot | 20 roles, 100.3 s CPU (5.02 s/role); emulated K=64 pickle byte-identical to nullreg/after | `pilot/check.json`, wait4 CPU |
| D1–D4 | 490 normal + 490 truth-deleted roles at K=256; 4,961 s CPU (1.38 h) | jobs.jsonl `cpu_s` |
| emulated K=64 vs v4-k64 dev64 / devtd64 | all 4 pickles byte-identical, all npz equal on non-`x_` arrays, all first-64 prefixes equal | D1–D4 check JSONs |
| DEV truth in the table top-32 / 64 / 128 / 256 | 462 / 470 / 475 / 478 of 490 (dev1246 277/280/282/284, dev0448 185/190/193/194) | `x_truth_rank` of the K=256 joints |
| truth ranks entering between 64 and 256 | dev1246 87, 93, 183, 218; dev0448 88, 105, 126, 240 | same |
| truth-deleted K=256 sanity | 0 picks = truth, truth never listed, `x_td_full_eq_slots` 0, removed keys all decode equal | devtd256 joints |
| D5 tie roles | 47 (14 + 33), 7 LSF-equivalent keys each (329), all LSF-equal on every frame, all INACTIVE-only, XOR 1–7 in k1 | `ties/dev.json` |
| D5 audio | per role exactly 1 of 7 PCM-identical (XOR 1); 282 keys (XOR 2–7) differ: SNR 11.9–63.0 dB, 35–59 of 60 frames | `ties/dev.json`, `ties/dev.npz` |
| D5 checks | stock-decoder pre-check 3/3 equal; 490 truth and 329 key decodes equal the saved chains | `ties/dev.json` |
| D8 weights (K=256, both captures, OMP=1 fit; failed check) | table 0.1022, chain 0, prior 0.9148, static 0, pair 0.3912, nber −0.0052, ninv −2.6069 | `model/check.json` |
| line D CPU | 7,614 s = 2.12 h (stop at 6.6 h) | jobs.jsonl |

## Deviations from PLAN.md (all recorded above with their times)

1. Outputs under `work/v4-k256-prep/dev-k256/` instead of `$P/` (this role's instruction); code under
   `examples/dec04/v4-k256-prep/dev-k256/`. D5's outputs were linked at `work/v4-k256-prep/ties/` for the
   prerequisite-2 role. The D8 model was **not** linked at `$P/model/` because it failed its check.
2. `queue.py` is named `jobqueue.py` (a file named `queue.py` would shadow the standard-library module for the scripts
   in this directory).
3. Job definitions were moved to a reloadable `dev_jobs.py` after the first driver had started; that driver kept the
   original definitions (identical for D5–D8) and ran D5 without the added test job T5. The job order differed from
   the slot diagram (D4 before D5; D7 before D6); the cap of 2 was never exceeded.
4. Budget stop at 2 × the nominal line-D estimate (6.6 h), stricter than the plan's 1.5 × upper (7.95 h). Not reached.
5. Several short light tests and inspections (each ≤ 8 s CPU, no decoder: the feature path, check_model.py on the
   K=64 refit, dev_analyse.py on the K=64 folds, tie_audio.py with a stub decoder, the K=256 truth ranks, the OpenBLAS
   thread count) ran outside a queue slot, the first four while both line-D slots were busy.
6. Bootstrap: PLAN.md names analyse.gboot and "stratified by capture", which gboot is not; `dev_analyse.py` uses a
   stratified copy as primary and reports gboot and the 10-group-block bootstrap beside it (fixed before any K=256
   result; unused because D9 did not run).
7. `tie_audio.py` implements only the `dev` mode (C4 belongs to line C); it decodes every role's truth (a self-check
   of the decoding context), and selects ties on the role's ACELP frames (the plan's LSF-equivalent definition)
   rather than the critique's whole-group test; here both give the same 329 keys.
8. After D8 failed, D7 (already running) was allowed to finish and a light diagnosis (`diag_blas.py`) was run. No
   K=256 outcome was computed.

## Files

- Code: `examples/dec04/v4-k256-prep/dev-k256/` — `jobqueue.py`, `dev_run.py`, `dev_jobs.py`, `check.py`,
  `check_model.py`, `cvfold_k.py`, `tie_audio.py`, `dev_analyse.py` (tested on the K=64 round's folds: A, B64, C64
  reproduce; unused at K=256), `recompute.py` (R; unused), `diag_blas.py`, `make_results.py`, `results.json`, this file.
- Outputs (not committed): `work/v4-k256-prep/dev-k256/` — `pilot/`, `dev256/` and `devtd256/` (K=256 joints and
  candidate pickles, ~1 GB), `dev64e/` and `devtd64e/` (emulated K=64 joints and check JSONs), `ties/`, `model/`
  (failed-check model and `check.json`), `cv/` (`cvfold-dev1246.pkl` from the OMP=1 pass, `check-dev1246.json`,
  `diag-blas.json`), `dev/` (`jobs.jsonl`, `driver.log`), `logs/`.
