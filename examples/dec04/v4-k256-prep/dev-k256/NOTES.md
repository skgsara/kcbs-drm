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
- 17:24 Logic test of `tie_audio.py` with the decoder replaced by a stub (20 pilot roles; the real pre-check against the
  stock decoder ran on 3 groups and passed: 19,200 samples each, equal). Found 1 tie role (dev1246 gid 27: 7 listed keys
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
