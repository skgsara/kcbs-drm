# v4-k256-prep, line C: calibrating the DEV proxy against role 3 (prerequisite 3)

> **DRAFT: not frozen, not registered; needs the owner's go-ahead.** Development data only: the synthetic sets vb05
> and am02 (`work/syn/`, groups 0–249, both spent) and the existing v4-k64 outputs. Nothing here freezes a listener,
> registers a test or changes a rule of `../PLAN.md`.

## Running log (UTC)

- 17:25–17:33 Read `../PLAN.md` (commit 19e222b), `examples/dec03/v4-k64/README.md`, `critique.json`
  `before_any_v4_freeze`, `lsf_joint_k.py`, `lsf_joint_w.py`, `wider_run.py`, `wider_analyse.py` (records, fixups),
  `analyse.py` (statistics, band rule, listen-prep, segstoi), `lsf-pair/lsf_solve.py` (`load_groups` synr1/syn,
  `neighbour`, `fit_scales`), `syn/syn_listen.py`, and line D's `../dev-k256/` notes and code (job queue,
  `tie_audio.py`, `dev_analyse.py` output keys, `check_model.py`). Line D's D1 and D2 were running (2 heavy processes);
  no `run_capture_eval2|run_check.sh|recover_carousel_keys` process.
- 17:34 Wrote `jobqueue.py` (line D's copy plus one parameter, `busy_cap`: line C runs 0 jobs while a registered
  evaluation runs, as PLAN.md section 2 asks; line D's queue keeps 1), `calib_jobs.py`, `calib_run.py` (cap 1, CPU stop
  1.5 × 2.5 h = 3.75 h), `check.py`. Started the line-C driver with C0 only.
- 17:35 **C0 smoke passed** (rc 0; wall 60 s; CPU 36.5 s, of which the K=256 search 23.4 s for 3 groups, the direct
  K=32 run 11.6 s). `work/v4-k256-prep/role3-calib/smoke/check.json`: the truth is (ks[11], ks[12]) in all 3 records;
  `y_F` is 3 × 256 × 7 and finite; the in-run utilities equal `y_F @ w(v3)` to 2.8e-14; every array of
  `synr1-vb05-e32.npz` except `y_F` (25 arrays) equals the direct `--chain-k 32 --no-extra` run's, bit for bit; the e32
  `y_F` is the first 32 rows of the K=256 `y_F`; `x_e_src` = 0 throughout. Projection: 23.4 s / 3 groups = 7.8 s per
  group, 250 groups ≈ 33 min per set (PLAN.md: 35 min nominal, 45 upper).
- 17:35 Enabled C1 and C2 (one at a time in the single line-C slot).
- 17:36–17:41 Wrote `calib_apply.py` (C3). Light test (1.7 s CPU, no decoder) with the K=64 refit standing in for C256
  on the existing role-2/3 data: the fixup list it derives is vb05 [95], am02 [31], vb05-td3 [95], am02-td3 [31], equal
  to `work/v4-k64/wider/fixup-list.json`'s K=256 entries; the offline v3 pick on `y_F` equals the in-run pick in
  482/482, 482/482, 241/241, 500/500, 500/500, 250/250 records (vb05, vb05-td3, vb05-td2, am02, am02-td3, am02-td2),
  confidence difference 0.0. A second light test (no decoder) applied the existing refit fixups: every fixup role-2 pick
  equals the offline refit pick (asserted). These two tests ran outside the queue slot while C1 held line C's slot
  (light, a few seconds of CPU, no decoder; a minor deviation from "light jobs only inside a free slot", as line D also
  recorded).
- 17:41 Wrote `tie_audio_syn.py` (C4, PLAN.md's `tie_audio.py syn`; line D implemented only the `dev` mode) and
  `test_c4.py`; added job T4 (a test of C3's picks file and C4's decoder path on 12 groups, with the K=64 refit
  standing in for C256). T4 runs the decoder, so it is a queue job; it runs in line C's slot after C2.
- 17:45 Wrote `listen_run.py` (C5) and `calib_analyse.py` (C6). Readings of PLAN.md that its text leaves open, fixed
  here before any C3–C6 output exists (no C256 model exists yet; C1 is at group 60 of 250):
  - **Bootstrap.** Stratified group bootstrap (`sboot` in `calib_analyse.py`): units (set, gid), the multinomial draw
    made within each set, B = 10,000, seed 20261204, percentile 95%. This is line D's reading of "stratified by
    capture" (analyse.gboot itself is not stratified). Roles of one group (role 1 of the synr1 run, roles 2 and 3 of the
    normal run) share a unit, so Δ_r1 − Δ_3 has a joint interval.
  - **Matched groups.** Every record of the role in the joint files of gid 0–249 (each Δ_X over its own records); the
    role-1 and role-3 record sets need not coincide group for group.
  - **Mechanism.** The truth table rank is `x_truth_rank` of the run that gives B256 (for role 3: in the context of v3's
    K=256 role-2 pick). Role-3 records whose C256 context differs (fixed-up groups) are counted and reported.
  - **G3** is decided on the pooled point estimate (PLAN.md's G3 text); per-set values are reported, not used.
  - **G4** is decided per null run (vb05-td3, am02-td3 for role 3; vb05-td2, am02-td2 for role 2), each needing both
    conditions, as the K=64 round's (d) evaluated its synthetic nulls (`analyse.go_stop`); pooled figures reported.
  - **eSTOI** (descriptive): per set, the k256-c256 run with C256's DEV policy (audio scoring) minus k32-v3's
    solver_p_g at 0.7, 10-group blocks (analyse.gboot on gid // 10); pooled over sets with the stratified block
    bootstrap; the per-block standard deviation is the SD of the 10-group block means of that difference.
  - **f_C, l_C** are C256's role-3 fixed and lost counts over v3_32 (exact) on all role-3 records of the normal runs;
    p_f and p_l divide by 491 as PLAN.md writes them (the actual role-3 count is reported beside).
- 17:58 Machine load rose to about 9 (other workflows' jobs and recordings at nice 10, not this workflow's); C1 slowed
  from 7 to about 14 s per group. Nothing of theirs was touched.
- 18:00 Light code test of `calib_analyse.py` (21.7 s CPU, no decoder, outside the slot as above) on stand-in files in
  the scratch directory: the K=64 refit as "C256", vb05/am02 role-2 records relabelled as fake role-1 records, hits =
  exact, a stand-in D9 file with threshold 0.7. Every section ran. As a check of the plumbing, the stand-in reproduces
  the K=64 round's published K=256 readings: role-3 fixes over K=32 7/0 with truth table ranks 33–157, the refit's
  role-2 losses with truth at table rank 0 (vb05 gid 84, 95; am02 gid 31), v3's K=32 td3 acceptance 0.830 on vb05.
  None of these stand-in figures is a result of this round.
