# Registered scoring on the release-sample set `s28-new` (November 29)

This page reports the registered scoring of the four frozen mask methods
(params, learned-disc, rule-prior, acoustic) and the ModePrior and uniform
baselines on the sealed release-sample set `s28-new` (class A). The methods
were frozen at `f79d70f`. The set was sealed in `4cc27a7`, before any method
read it.

- **Registration.** Run plan [`run_plan.json`](run_plan.json), SHA-256
  `dea1e3ab…af7c`, committed in `09efef1666c0f5e7b4b665ec493386dff915ec4f` at
  06:57:43Z. The first prediction file was written at 07:01:50Z. The plan fixes
  the commands, queue, lists, readings R1–R4, strata and scoring rules. It
  reuses the registration `a17a823a…cb13` and its thresholds `2a19cf58…cdaf`.
- **Seal.** [`seal.json`](../seal.json), `129f73db…c295`. All 17 sealed files
  were hashed at the plan, at runner start, before the run, after it and after
  scoring: 0 mismatches. The README's "Scoring rules" section is binding and is
  followed below.
- **Run.** The runner started at 07:01:44Z. All 17 jobs ran from 07:01:46Z to
  08:19:00Z with rc=0. None was skipped, retried or stopped. The last job
  started at 08:08:23Z.
- **Timing.** The IQ recording needs the CPU from 12:10Z, and the sealed TEST
  run starts at 13:22Z. The plan allowed no job start after 11:00Z unless
  now + 1.5 × estimate ≤ 11:55Z, and a hard stop at 11:55Z. Neither came into
  play. The plan also says that jobs which never started resume only after the
  sealed TEST report exists. No job was left to resume.
- **Truth.** Truth was first read at 08:19:19Z, when the evaluator wrote the
  baselines. That was after all 17 prediction files were hashed (08:19:00Z) and
  after the post-run hash check passed (08:19:19Z). This order rests on the logs
  and file mtimes; file access times are uninformative on this mount.
- **Review.** An adversarial reviewer re-derived every headline number from the
  saved predictions and the sealed truth with its own scorer, which imports none
  of the run's scoring code. It also checked that the plan was followed. Its
  verdict: *results stand, with corrections*. The corrections are folded in
  below; where a number changed, the page says so.
- **Not opened.** No sealed `test` / `syn-test` / `transfer` file and no
  TEST/transfer label file was opened. The quarantine was not read.
  `scripts/run_sealed_test.py` was imported for two functions and not run in
  any mode; `work/sealed-test/` was not touched. Methods received only
  `work/s28new/s28-new.T1.inputs.npz` and group-id exclude files.
- **Evaluator.** HEAD carries the amendment-1 patched evaluator
  `scripts/eval_mask_predictions.py`, `f207ff0e…c5`, merged in `ca8332b`. The
  registered blob is `2ed97232…55cb`. The patch leaves every old output key
  unchanged and the method-facing API identical. The plan records both hashes.
  - API identity was checked against the registered blob with
    `evaluator_api_identity()`, imported from `scripts/run_sealed_test.py`.
    12 names were compared; all are identical.
  - The scorer was validated by re-scoring the stage-S live set exactly as
    session M did. All 15 rows equal `work/catchup/next/S/scored_final.json`.
  - Every other registered method, model, decoder and DEV-file hash matches,
    as in session M's `check_hashes.py`. The evaluator row is the only
    difference, and the patch explains it.

**Headline.** Params scores top-1 **0.292 [0.252, 0.334]** on s28-new. That is
below 0.40, so R1 is **retracted** under the registered rule. The
capture-block interval, [0.236, 0.372], is also below 0.40. Two things lower
the score. 68% of the groups are 0x5x groups, where params scores 0.216, as on
every earlier set. Outside 0x5x it scores 0.454, against 0.64–0.73 on earlier
sets; that figure rests on 52 groups, 41 of them from one capture. No method
has enough called bytes for R2. Called bits hold (R3) for rule-prior, params
and learned-disc. Acoustic's bit claim is retracted on 11 calls with one error.
R4 raises no flag. The label check points to no wrong label.

## What was scored and how

| set | label class | groups in file | labelled groups | T1 items | captures | time sessions |
|---|---|---:|---:|---:|---:|---:|
| `s28-new` | A: fill crib at ≥15/16 | 580 | 163 | 815 | 5 | 3 |

| capture | time session | labelled groups | T1 items |
|---|---|---:|---:|
| `s28-f8min-s01` | `2026-11-27T07:55Z..08:03Z` | 106 | 530 |
| `s28-kiwi-120034-6140-s01` | `2026-11-27T12:00Z..12:25Z` | 48 | 240 |
| `s28-kiwi-121122-3205-s01` | `2026-11-27T12:00Z..12:25Z` | 6 | 30 |
| `s28-kiwi-121502-3205-10min-s01` | `2026-11-27T12:00Z..12:25Z` | 2 | 10 |
| `s28-cs8-173139-s01` | `2026-11-19T09:35Z..09:35Z` | 1 | 5 |

Each labelled group has five T1 items: role 1, j0–j4 (key bytes 11–15). The
set is never pooled with DEV, live set C, `pro-M-A` or `pro-M-B`. It was not
used to score the `origin/main` receiver workstream.

**Readings, as registered.**

- **R1.** Params pooled tie-aware top-1: ≥ 0.45 holds; 0.40–0.45 weakened;
  < 0.40 retracted (the stage-S K6 line).
- **R2.** For each method, called-byte precision at T(bytes, 0.995). Holds if
  the two-sided CP95 lower bound is ≥ 0.97; retracted if the point estimate is
  < 0.97 with ≥ 30 calls; otherwise not evaluable. Read on pooled. Acoustic
  finished all its chunks, so it is read on pooled too.
- **R3.** Called-bit precision at T(bits, 0.995). Holds if CP95 lower ≥ 0.99;
  retracted if the point estimate is < 0.99; otherwise not evaluable.
- **R4.** Leakage flag if any control (wrong-group `wg`, wrong-key `wk`,
  derangement) has top-1 > 0.05 on the items it predicted.
- Per-capture, per-session and strata rows are descriptive. The readings are
  pooled.

**Thresholds.** The registered stage-0 cutoffs, unchanged from stage S and
session M. T995 is primary, T98 secondary.

| method | bytes T995 | bytes T98 | bits T995 | bits T98 |
|---|---:|---:|---:|---:|
| params | 0.986 | 0.759 | 0.972 | 0.900 |
| rule-prior | 0.979 | 0.979 | 0.975 | 0.905 |
| learned-disc (in-sample on DEV) | 0.962 | 0.962 | 0.978 | 0.914 |
| acoustic (bytes fitted on 26 DEV groups) | 0.696 | 0.696 | 0.998 | 0.974 |
| ModePrior | never called | never called | > 0.9999 | > 0.9999 |

**Scoring.**

- A missing prediction is an abstention: never called, uniform (8 bits) in log
  loss. No main row had a missing item.
- Precision intervals are two-sided Clopper–Pearson 95% (CP95).
- Group bootstrap: 2,000 resamples over groups, `default_rng(20261128)`,
  paired across rows. Δlog2 is the paired difference against ModePrior.
- Capture-block bootstrap (declared; it decides nothing). Each resample draws
  captures with replacement. A draw of the dominant capture `s28-f8min-s01`
  draws its 20-counter blocks with replacement. Same seed, paired. It is
  degenerate for a subset that is a single non-dominant capture.
- Log loss uses the evaluator's floor `PROB_FLOOR` = 1e-12, so one item costs at
  most 39.9 bits.
- `score_S28.py` is session M's `score_M.py` with the evaluator hash, the single
  set, the subsets, the capture-block bootstrap and the all-group wrong-group
  rows changed. `panel_lib.py` is byte-identical to stage S and session M.
- ModePrior (trained on DEV captures only) and uniform are written by the
  evaluator at scoring time. That is the first truth read.

**Deviations from session M, registered in the plan.**

- One set instead of two, reported per capture and per time session with the
  pooled total beside them.
- Evaluator: the HEAD file is now the patched `f207ff0e…c5`. Session M used the
  pre-patch `2ed97232…55cb`. See the preamble.
- Acoustic covers all 163 labelled groups, in 9 random-order chunks of 18–19.
  Session M used a 150 + 50 subsample in chunks of 10.
- Params and learned-disc wrong-group controls cover all labelled groups
  (`--groups 163 --seed 20261130` selects every candidate). Session M used 300-
  and 100-group subsamples.
- Acoustic wrong-key runs on a fixed `default_rng(20261131)` draw of 40 groups.
  Session M drew 38 + 12.
- Deadlines: no start after 11:00Z unless now + 1.5 × estimate ≤ 11:55Z; hard
  stop at 11:55Z. Session M had 11:15Z and 12:05Z. Jobs that never start resume
  only after the sealed TEST report.
- The capture-block bootstrap is new.
- Strata: 0x5x vs rest (inputs), gate score 16 vs 15 (provenance, read by the
  scorer only after truth), within 750 counters of live set C vs rest.
- `score_S28.py`, `check_hashes.py` and `eval_api_check.py` were written, run
  and hashed before the plan. Session M wrote its scorer after its plan commit.

**Procedural notes (not registered).**

- Every command equals session M's apart from paths and `--groups 163`: same
  scripts, models and flags, `--jobs 2`, `nice -n 5`, at most 3 method
  processes.
- **Gate.** `verify_plan.py` checks 156 path and hash claims, 5 inline lists,
  the committed plan copy and the README hash. The runner started only if it
  and `check_hashes.py` passed. Both were re-run after the jobs and after
  scoring.
- **Scripts written after the plan.** `label_check_S28.py` (07:02Z),
  `build_report_S28.py` (07:03Z) and `score_all.sh` (07:04Z) were written after
  the plan commit and after the first prediction file, but before truth was
  read. `runner.sh`, `job_record.py`, `verify_plan.py` and
  `verify_predictions.py` were also written after the plan commit
  (07:00Z–07:01Z), before the runner started. All seven were hashed at
  07:04:36Z in `run_stage_machinery.json`; the runner log records the hashes
  of `runner.sh` and `job_record.py` at its start. The plan describes these
  scripts but does not hash them. `label_check_S28.py --validate-live`
  reproduces session M's stage-S output byte for byte.
- **Runtimes.** The makespan was 1 h 17 min; the plan projected 1.26 h at
  contention factor 1.0.

  | job | measured (s) | plan estimate (s) |
  |---|---:|---:|
  | rule-prior.main / .wg | 4 / 4 | 30 / 30 |
  | params.main | 1,593 | 1,754 |
  | learned-disc.main | 1,293 | 1,206 |
  | acoustic.main c01–c09 | 555–711 | 608–642 |
  | params.wg | 1,597 | 1,907 |
  | learned-disc.wg | 1,329 | 1,553 |
  | acoustic.wk c01 / c02 | 832 / 636 | 655 / 655 |

## Main table: pooled, 163 groups, 815 T1 items

Every row provided all 815 items. "cb" is the capture-block interval.

| row | top-1 [95% CI] | top-1 cb CI | log2 loss [95% CI] | Δlog2 vs ModePrior [95% CI] | Δlog2 cb CI | bytes @T995 called/correct (precision; CP95 lower) | bits @T995 called (precision; CP95 lower) | bits/group @T995 [95% CI] |
|---|---|---|---|---|---|---|---|---|
| **params** | **0.292 [0.252, 0.334]** | [0.236, 0.372] | 4.383 [4.147, 4.615] | −2.972 [−3.313, −2.634] | [−3.700, −2.051] | 39/39 (1.000; 0.910) | 1,687 (0.9959; 0.9915) | **10.350 [9.448, 11.270]** |
| learned-disc | 0.163 [0.137, 0.190] | [0.100, 0.215] | 5.594 [5.447, 5.741] | −1.760 [−2.014, −1.525] | [−2.219, −1.243] | 3/3 (1.000; 0.292) | 861 (0.9977; 0.9916) | 5.282 [4.945, 5.657] |
| rule-prior | 0.139 [0.115, 0.163] | [0.081, 0.187] | 5.874 [5.740, 6.013] | −1.480 [−1.738, −1.236] | [−1.911, −0.869] | 1/1 (1.000; 0.025) | 919 (0.9989; 0.9940) | 5.638 [5.307, 6.000] |
| acoustic (all 9 chunks) | 0.094 [0.070, 0.120] | [0.017, 0.125] | 7.116 [6.943, 7.294] | −0.238 [−0.535, 0.059] | [−0.676, 0.689] | 5/3 (0.600; 0.147) | 11 (0.9091; 0.5872) | 0.067 [0.018, 0.129] |
| ModePrior | 0.031 [0.021, 0.042] | [0.000, 0.041] | 7.354 [7.160, 7.567] | — | — | 0/0 | 160 (0.9875; 0.9556) | 0.982 [0.810, 1.178] |
| uniform | 0.004 | — | 8.000 | +0.646 [0.433, 0.840] | [0.359, 1.051] | 0/0 | 0 | 0 |

- Acoustic bits/group is 0.067 (11/163). The run printed 0.068 because of
  double rounding; the review's value is used.
- **The Δlog2 columns depend on the floor.** Two f8min items have ModePrior
  p(truth) of 2e-22 and 4e-23 and are capped at 39.9 bits. Without the floor
  ModePrior is 7.436, and every Δlog2 vs ModePrior moves by about −0.08 bit.
  Acoustic's interval includes 0 either way.
- Here ModePrior beats uniform (7.354 vs 8.000). On stage-S live and session M
  it was worse than uniform.

**Secondary T98, pooled.**

| method | bytes called/correct | precision | CP95 lower | bits called/correct | precision | CP95 lower | bits/group |
|---|---|---:|---:|---|---:|---:|---:|
| params | 93/85 | 0.914 | 0.838 | 2,125/2,103 | 0.9896 | 0.9844 | 13.037 |
| learned-disc | 3/3 | 1.000 | 0.292 | 1,154/1,148 | 0.9948 | 0.9887 | 7.080 |
| rule-prior | 1/1 | 1.000 | 0.025 | 1,190/1,187 | 0.9975 | 0.9927 | 7.301 |
| acoustic | 5/3 | 0.600 | 0.147 | 78/75 | 0.9615 | 0.8917 | 0.479 |

Acoustic bits/group at T98 is 0.479 (78/163); the run printed 0.478.

**Readings.**

| reading | row | result | verdict |
|---|---|---|---|
| R1 | params top-1 | 0.292 (238/815); group CI [0.252, 0.334]; cb [0.236, 0.372] | **retracted** (< 0.40, the stage-S K6 line); both intervals lie below 0.40 |
| R2 | params bytes | 39/39; CP95 [0.910, 1.000] | not evaluable (CP95 lower < 0.97, point ≥ 0.97) |
| R2 | rule-prior / learned-disc bytes | 1/1, 3/3; CP95 lower 0.025 / 0.292 | not evaluable |
| R2 | acoustic bytes | 3/5 = 0.600; CP95 [0.147, 0.947] | not evaluable (< 30 calls) |
| R3 | rule-prior / params / learned-disc bits | 918/919, 1,680/1,687, 859/861 = 0.9989 / 0.9959 / 0.9977; CP95 lower 0.9940 / 0.9915 / 0.9916 | all **hold** |
| R3 | acoustic bits | 10/11 = 0.909; CP95 lower 0.587 | **retracted** (rule-mechanical, see below) |
| R4 | 9 controls | highest 0.0250 (wk:acoustic, 200 items) | no flag |

**Corrections from the review.**

- **R1 is not a like-for-like drop.** The retraction stands under the registered
  rule. Part of it is composition; the rest is a drop outside 0x5x that rests
  on 52 groups, 41 of them from one capture. See
  [What the results mean](#what-the-results-mean).
- **Params' 39/39 byte calls are clustered.** The CP95 lower bound 0.910
  assumes independent calls and overstates the evidence. R2 stays not
  evaluable either way. One wrong prediction sits 8e-5 below the cutoff.
- **The wrong-key acoustic control is not at chance on key byte 11.** All 5 of
  its hits are there. This fits prior-level information, not leakage; the R4
  reading stands. See [Controls and R4](#controls-and-r4).
- **Acoustic's R3 retraction is rule-mechanical.** One error in 11 calls does
  not reject 0.99: P(≥ 1 error | 11, 0.01) = 0.10.
- **The nearC stratum carries no information beyond capture.** Its 57 groups are
  exactly the non-f8min groups.
- **Log loss depends on the floor** (see above).
- **Rounding.** The report builder double-rounded a few printed values. The page
  uses the review's values: acoustic bits/group 0.067 and 0.479 (run: 0.068,
  0.478); derange:ModePrior bits/group 0.975 (0.976); learned-disc log2 5.493 on
  f8min (5.492) and 5.677 on kiwi-121122 (5.678); derange:rule-prior Δlog2
  +7.148 (+7.149). The two derange values appear only in `report_S28.json`,
  not on this page.
- **Final check of this page.** A last pass against the outputs fixed three
  things: acoustic's Δlog2 on kiwi-121502 (+1.267, not +1.268), the block
  count of params' byte calls (9 blocks, not 10), and the wording on
  composition, which an earlier draft called "most of" the drop.
- **Label check, extended.** The reviewer checked 22 confident wrong
  predictions, not only wrong byte calls. None points to a wrong label. See
  [Label check](#label-check).

## Per capture and per time session

These rows are registered (README: per capture and per time session, with the
pooled total beside them). They are descriptive. Uniform is left out: its
top-1 is 0.004 and its log2 loss 8.000 everywhere, with no calls.

- The `2026-11-27T07:55Z..08:03Z` session is the f8min capture alone, and the
  `2026-11-19T09:35Z..09:35Z` session is the cs8 capture alone. Their rows equal
  the capture rows, so only the `12:00Z..12:25Z` session is listed separately.
- "cb" gives the capture-block interval where it is not degenerate. The
  12:00–12:25 session has only three capture clusters, of 48, 6 and 2 groups, so
  its cb intervals are coarse.

**Top-1 [group 95% CI].**

| subset | groups / items | ModePrior | rule-prior | params | learned-disc | acoustic |
|---|---|---|---|---|---|---|
| pooled | 163 / 815 | 0.031 [0.021, 0.042] cb [0.000, 0.041] | 0.139 [0.115, 0.163] cb [0.081, 0.187] | **0.292 [0.252, 0.334] cb [0.236, 0.372]** | 0.163 [0.137, 0.190] cb [0.100, 0.215] | 0.094 [0.070, 0.120] cb [0.017, 0.125] |
| `s28-f8min-s01` | 106 / 530 | 0.036 [0.023, 0.051] cb [0.023, 0.050] | 0.166 [0.132, 0.198] cb [0.119, 0.216] | 0.319 [0.268, 0.372] cb [0.235, 0.409] | 0.187 [0.153, 0.221] cb [0.138, 0.240] | 0.109 [0.077, 0.143] cb [0.073, 0.150] |
| `s28-kiwi-120034-6140-s01` | 48 / 240 | 0.025 [0.004, 0.050] | 0.083 [0.050, 0.113] | 0.233 [0.179, 0.292] | 0.113 [0.075, 0.154] | 0.075 [0.042, 0.113] |
| `s28-kiwi-121122-3205-s01` | 6 / 30 | 0.000 | 0.133 [0.067, 0.200] | 0.267 [0.133, 0.400] | 0.233 [0.133, 0.333] | 0.033 [0.000, 0.100] |
| `s28-kiwi-121502-3205-10min-s01` | 2 / 10 | 0.000 | 0.100 [0.000, 0.200] | 0.300 [0.000, 0.600] | 0.000 | 0.000 |
| `s28-cs8-173139-s01` | 1 / 5 | 0.000 | 0.000 | 0.400 | 0.000 | 0.000 |
| session `12:00Z..12:25Z` | 56 / 280 | 0.021 [0.007, 0.043] cb [0.000, 0.025] | 0.089 [0.064, 0.118] cb [0.083, 0.133] | 0.239 [0.186, 0.293] cb [0.233, 0.300] | 0.121 [0.086, 0.164] cb [0.000, 0.233] | 0.068 [0.036, 0.104] cb [0.000, 0.075] |

**Mean log2 loss; Δlog2 vs ModePrior [group 95% CI].** The pooled cb
intervals are in the main table.

| subset | ModePrior | rule-prior | params | learned-disc | acoustic |
|---|---|---|---|---|---|
| pooled | 7.354 | 5.874; −1.480 [−1.738, −1.236] | 4.383; −2.972 [−3.313, −2.634] | 5.594; −1.760 [−2.014, −1.525] | 7.116; −0.238 [−0.535, 0.059] |
| `s28-f8min-s01` | 7.497 | 5.801; −1.696 [−2.068, −1.371] cb [−2.164, −1.278] | 4.135; −3.362 [−3.841, −2.908] cb [−4.116, −2.663] | 5.493; −2.004 [−2.373, −1.676] cb [−2.483, −1.560] | 7.013; −0.483 [−0.975, −0.047] cb [−0.967, −0.058] |
| `s28-kiwi-120034-6140-s01` | 7.112 | 6.018; −1.095 [−1.358, −0.844] | 4.837; −2.275 [−2.719, −1.864] | 5.801; −1.312 [−1.617, −1.014] | 7.258; +0.146 [−0.135, 0.408] |
| `s28-kiwi-121122-3205-s01` | 7.003 | 5.755; −1.248 [−1.938, −0.507] | 5.029; −1.974 [−2.756, −1.246] | 5.677; −1.326 [−1.983, −0.686] | 7.428; +0.425 [−0.304, 1.227] |
| `s28-kiwi-121502-3205-10min-s01` | 6.891 | 5.850; −1.041 [−1.519, −0.563] | 4.798; −2.093 [−3.318, −0.869] | 5.362; −1.530 [−1.575, −1.485] | 8.159; +1.267 [0.919, 1.616] |
| `s28-cs8-173139-s01` | 6.899 | 7.509; +0.610 | 4.091; −2.808 | 6.399; −0.500 | 7.225; +0.326 |
| session `12:00Z..12:25Z` | 7.093 | 5.984; −1.109 [−1.351, −0.883] cb [−1.248, −1.041] | 4.856; −2.236 [−2.604, −1.874] cb [−2.275, −1.974] | 5.772; −1.321 [−1.595, −1.074] cb [−1.530, −1.312] | 7.309; +0.216 [−0.031, 0.461] cb [0.146, 1.267] |

Learned-disc log2 on f8min (5.493) and kiwi-121122 (5.677) are the review's
values; the run printed 5.492 and 5.678. Acoustic's Δlog2 on kiwi-121502 is
+1.267 (exact 1.26749), not the 1.268 that 8.159 − 6.891 suggests.

**Calls at T995: bytes called/correct · bits called (precision) · bits/group.**

| subset | ModePrior | rule-prior | params | learned-disc | acoustic |
|---|---|---|---|---|---|
| pooled | 0/0 · 160 (0.9875) · 0.982 | 1/1 · 919 (0.9989) · 5.638 | 39/39 · 1,687 (0.9959) · 10.350 | 3/3 · 861 (0.9977) · 5.282 | 5/3 · 11 (0.9091) · 0.067 |
| `s28-f8min-s01` | 0/0 · 119 (0.9832) · 1.123 | 1/1 · 615 (0.9984) · 5.802 | 38/38 · 1,237 (0.9968) · 11.670 | 3/3 · 589 (0.9966) · 5.557 | 5/3 · 11 (0.9091) · 0.104 |
| `s28-kiwi-120034-6140-s01` | 0/0 · 37 (1.000) · 0.771 | 0/0 · 257 (1.000) · 5.354 | 1/1 · 373 (0.9920) · 7.771 | 0/0 · 224 (1.000) · 4.667 | 0/0 · 0 · 0 |
| `s28-kiwi-121122-3205-s01` | 0/0 · 3 (1.000) · 0.500 | 0/0 · 34 (1.000) · 5.667 | 0/0 · 49 (1.000) · 8.167 | 0/0 · 35 (1.000) · 5.833 | 0/0 · 0 · 0 |
| `s28-kiwi-121502-3205-10min-s01` | 0/0 · 0 · 0 | 0/0 · 7 (1.000) · 3.500 | 0/0 · 22 (1.000) · 11.000 | 0/0 · 7 (1.000) · 3.500 | 0/0 · 0 · 0 |
| `s28-cs8-173139-s01` | 0/0 · 1 (1.000) · 1.000 | 0/0 · 6 (1.000) · 6.000 | 0/0 · 6 (1.000) · 6.000 | 0/0 · 6 (1.000) · 6.000 | 0/0 · 0 · 0 |
| session `12:00Z..12:25Z` | 0/0 · 40 (1.000) · 0.714 | 0/0 · 298 (1.000) · 5.321 | 1/1 · 444 (0.9932) · 7.929 | 0/0 · 266 (1.000) · 4.750 | 0/0 · 0 · 0 |

- Params ranks first in every capture. Its top-1 runs from 0.233
  (kiwi-120034, 48 groups) to 0.319 (f8min, 106 groups); the one-group cs8
  capture scores 0.400 (2/5).
- 38 of params' 39 byte calls and all 11 acoustic bit calls are in f8min.
- Acoustic's Δlog2 is below 0 only in f8min. In every Kiwi capture and in cs8
  it is above 0, meaning worse than ModePrior.
- The full per-subset rows, including uniform and every control, are in
  `scored/s28-new.json` and `report_S28.json` (`per_capture_session_table`).

## Controls and R4

R4 reads top-1 on the items each control predicted; the bar is 0.05. `wg` is
wrong-group and `wk` wrong-key.

| control | reading subset | groups / items provided | top-1 on provided items | bytes @T995 called/correct | bytes @T98 called/correct | bits @T995 called/correct (precision) | R4 |
|---|---|---|---:|---|---|---|---|
| wg:rule-prior | all labelled | 163 / 815 | 0.0049 | 2/0 | 2/0 | 877/425 (0.485) | ok |
| wg:params | all labelled | 163 / 815 | 0.0049 | 18/0 | 26/0 | 895/447 (0.499) | ok |
| wg:learned-disc | `wg-sub-ld` | 162 / 810 | 0.0037 | 3/0 | 3/0 | 855/391 (0.457) | ok |
| wk:acoustic | `wk-sub` | 40 / 200 | 0.0250 | 1/0 | 1/0 | 3/3 (1.000) | ok |
| derange:ModePrior | deranged | 162 / 810 | 0.0037 | 0/0 | 0/0 | 159/89 (0.560) | ok |
| derange:rule-prior | deranged | 162 / 810 | 0.0062 | 1/0 | 1/0 | 913/525 (0.575) | ok |
| derange:params | deranged | 162 / 810 | 0.0025 | 39/0 | 93/0 | 1,681/886 (0.527) | ok |
| derange:learned-disc | deranged | 162 / 810 | 0.0062 | 3/0 | 3/0 | 855/477 (0.558) | ok |
| derange:acoustic | acoustic groups, deranged | 162 / 810 | 0.0037 | 5/0 | 5/0 | 11/6 (0.545) | ok |

- R4 does not flag. The highest control is wk:acoustic at 0.0250 (5.004 hits
  on 200 items).
- **Lists.** The acoustic order, the wrong-key list, the chunk files and the
  donor maps re-derive from their seeds and equal the plan. The chunk files
  equal the groups in the prediction files.
- **Derangements** are fixed-point-free bijections within each capture over
  162 groups. The cs8 group is alone in its capture and is skipped.
- **Learned-disc self-donor.** In the one-group cs8 capture, learned-disc's
  donor is the group itself, so that group is not a control. It is left out of
  the wg:learned-disc reading (`wg-sub-ld`). On all 163 groups wg:learned-disc
  scores 0.004 [0.000, 0.009], with 861 bits called (0.461).
- No control calls a correct byte. Wrong-group bit calls are at chance
  (0.46–0.50).

**The wrong-key acoustic control, by byte.** The pooled reading stays under
the bar, but the control is not at chance on every byte.

- All 5 hits are at j0 (key byte 11): 5 of 40 = 0.125. Under 1/256 that has
  P = 5e-7.
- Their confidences are 0.04–0.10.
- This fits prior-level information on that byte. ModePrior's pooled j0 top-1
  is 0.074, and P(≥ 5 of 40) at that rate is 0.17.
- The wrong-key control swaps only the visible key bytes, so no truth reaches
  it. This is not leakage, and the R4 reading stands. The concentration is
  reported, as session M reported its pro-M-B wrong-key flag.

## Label check

Each wrong byte call at T995 was checked with stage S's logic: decrypt the
non-fill phases with the label key and with the predicted key, and see which
gives plausible text.

| method | called | wrong | prediction looks wrong | label looks wrong | undecided |
|---|---:|---:|---|---|---|
| rule-prior | 1 | 0 | — | — | — |
| params | 39 | 0 | — | — | — |
| learned-disc | 3 | 0 | — | — | — |
| acoustic | 5 | 2 | 1 (f8min 43860105, key byte 15, confidence 0.756) | 0 | 1 (f8min 43859985, key byte 12, confidence 0.882; both plausible) |

The reviewer confirmed this and went further.

- It ran the same plausibility check on all 22 wrong predictions, over the four
  methods, that have confidence ≥ 0.75 or a wrong called bit at T995. The
  result: 15 "prediction looks wrong", 7 undecided, 0 "label looks wrong".
- No (item, bit) is called wrong by two methods.
- Every labelled group has exactly one pure-fill phase under its key.
- Params' near-miss, f8min 43859898 key byte 12 (see
  below), is undecided: both keys give plausible text. The same item holds one
  of params' 7 wrong bit calls at T995.
- **The 15/16 gate groups.** In 53 of the 142 groups that scored 15/16, the one
  implausible unit is unit 7 (key bytes 14–15, both T1 targets) of a non-fill
  phase. In 35 of those 53, the decrypted value recurs in other groups under
  other keys, across f8min and the Kiwi captures. A wrong key byte would not
  repeat a value across groups. So the 15/16 score there most likely reflects
  a non-text field, not a wrong label.
  The other 18 values are singletons and are not independently confirmed.
- Key byte 15 is params' weakest target here (top-1 0.074), as on session M
  (0.27 and 0.25).

No call or prediction came out "label looks wrong".

## What the results mean

Each set below is scored separately. The columns are compared side by side;
no number is pooled across sets.

1. **R1 is retracted, and the retraction is robust under the registered rule.**
   Params scores 0.292; the group and capture-block intervals both lie below
   0.40. Leaving out one capture at a time gives 0.242–0.317. The mean over
   captures with equal weight is 0.304. No capture reaches 0.40 except the
   one-group cs8 capture (2/5).
2. **The retraction is part composition, part a drop outside 0x5x.** It is not
   a like-for-like drop.

   | | DEV (stage S) | stage-S live | pro-M-A | pro-M-B | s28-new |
   |---|---:|---:|---:|---:|---:|
   | share of 0x5x groups | 15.5% | 31% | 39.4% | 29.0% | 68% (111/163) |
   | params top-1, 0x5x | 0.219 | 0.197 | 0.210 | 0.216 | 0.216 |
   | params top-1, rest | 0.725 | 0.713 | 0.636 | 0.658 | 0.454 |
   | params top-1, all | 0.647 | 0.551 | 0.468 | 0.530 | 0.292 |

   - Within 0x5x params scores 0.216, the same as on every earlier set
     (0.197–0.219).
   - Outside 0x5x it scores 0.454, below DEV (0.725), live (0.713) and
     session M (0.636, 0.658). That figure rests on 52 groups: 41 from f8min
     (0.522), 10 from kiwi-120034 (0.22) and 1 from kiwi-121122.
   - Standardised to the stage-S live mix, s28-new params would be about 0.38
     (CI [0.32, 0.44]; about 25% of resamples at or above 0.40). Standardised
     to the DEV mix it would be about 0.42.
   - The other way round, stage-S live's class scores at this set's mix would
     give about 0.36.
   - So against stage-S live (0.551), composition accounts for 0.09–0.19 of
     the 0.26 drop, and the lower score outside 0x5x for 0.07–0.17. The split
     depends on which of the two is changed first. Either change alone would
     put the point estimate below 0.40.
   - The drop outside 0x5x rests on 52 groups, 41 of them from one capture.
3. **Params' byte calls are few and clustered.** 39/39 at T995 is not
   evaluable.
   - 38 of the 39 calls are in f8min, 36 of them in its non-0x5x groups. 26 are
     on key byte 14. The 39 calls are in 32 groups. The 38 f8min calls lie in
     9 of that capture's 20 blocks (blocks 3–10 and 12), 34 of them in blocks
     4–9. The CP95 lower bound of 0.910 assumes independent calls and
     overstates the evidence.
   - Near-miss: f8min 43859898, key byte 12, is wrong at
     confidence 0.98620, against T995 = 0.98628. It is not called, so 39/39 is
     correct. A cutoff 8e-5 lower would give 39/40.
   - At T98 params calls 93 bytes with 85 correct (0.914; CP95 lower 0.838).
     That misses the 0.98 secondary target by more than before: stage S gave
     0.976, session M 0.965 and 0.963.
4. **Called bits hold for the three non-acoustic methods.** Params gives 10.35
   bits/group at precision 0.9959, fewer than on the earlier sets (live 17.6,
   pro-M-A 15.6, pro-M-B 17.9). Rule-prior gives 5.64 and learned-disc 5.28.
5. **Rule-prior and learned-disc sit near their earlier out-of-time levels.**

   | | DEV common subset | stage-S live | pro-M-A | pro-M-B | s28-new |
   |---|---:|---:|---:|---:|---:|
   | rule-prior top-1 | 0.309 | 0.150 | 0.154 | 0.191 | 0.139 |
   | learned-disc top-1 | 0.198 (in-sample) | 0.163 | 0.162 | 0.198 | 0.163 |
   | acoustic top-1 | 0.156 (50 groups) | 0.105 | 0.113 (subsample) | 0.112 (subsample) | 0.094 |
   | rule-prior bytes @T995 | 99/99 | 10/8 | 41/41 | 7/7 | 1/1 |
   | learned-disc bytes @T995 | 13/13 | 16/16 | 49/47 | 5/5 | 3/3 |
   | acoustic bytes @T995 | 19/19 | 71/57 | 27/25 | 12/8 | 5/3 |

   Rule-prior and learned-disc call too few bytes here to read (1/1, 3/3).
6. **Acoustic adds little on this set.** Its top-1 is 0.094, and its Δlog2 vs
   ModePrior, −0.238 [−0.535, 0.059], includes 0. Its byte cutoff is poor
   again: 3/5 here, after 57/71 on live and 25/27 and 8/12 on session M. Its
   bit retraction rests on one error.
7. **Params confidence still does not detect foreign ciphertext.** On
   wrong-group inputs it calls 18 bytes at T995 (26 at T98), all wrong, and its
   called bits are at chance (447/895). A params call means something only for
   the group's own complete ciphertext.
8. **s28-new is not independent of live set C.** The 57 non-f8min groups lie
   within 750 counters of a live-set-C capture. The 12:00–12:25 session (params
   0.239) shares broadcast content with live set C and is not an independent
   sample of that hour.

## Caveats

- **One capture dominates.** f8min supplies 106 of 163 groups. Within it,
  params top-1 by 20-counter block ranges from 0.08 to 0.84, and all blocks
  above 0.5 are contiguous (blocks 4–9).
- **Clustering.** Group intervals treat groups as independent. The
  capture-block interval is wider: [0.236, 0.372] for R1. The reviewer's own
  capture-block bootstrap, with a different random stream, gives
  [0.235, 0.366].
- **Tiny captures.** cs8 has 1 labelled group, kiwi-121502 has 2 and
  kiwi-121122 has 6. Their intervals are wide or degenerate.
- **Composition.** 68% of the groups are 0x5x, against 15.5–39.4% on earlier
  sets. Pooled numbers do not compare across sets without standardisation.
- **Log-loss floor.** Every log-loss row depends on `PROB_FLOOR` = 1e-12. The
  Δlog2 vs ModePrior values move by about −0.08 bit without it.
- **Thresholds.** Learned-disc's cutoffs are in-sample on DEV. Acoustic's byte
  cutoff came from 26 DEV groups and failed on live (57/71).
- **Few calls.** Every R2 cell is not evaluable, and acoustic's R3 retraction
  rests on one error in 11 calls.
- **Label check.** It tests text plausibility at one code unit of the non-fill
  phases. It cannot resolve "undecided" rows, and it rejects the U+0000 that
  zero padding produces.
- **nearC.** The stratum duplicates the capture split. It cannot separate
  closeness to live set C from capture, receiver or mode mix.

## Strata (descriptive, never used to choose anything)

Pre-declared in the plan. Each cell reads: top-1 [group CI] cb[capture-block
CI] / mean log2 / Δlog2 vs ModePrior / B bytes @T995 called:correct / b bits
@T995 called (precision).

| stratum (groups/items) | ModePrior | rule-prior | params | learned-disc | acoustic |
|---|---|---|---|---|---|
| 0x5x: 5x (111/555) | 0.032 [0.02, 0.05] cb[0.00, 0.05] / 7.14 / B 0:0 / b 44 (1.000) | 0.083 [0.06, 0.10] cb[0.07, 0.11] / 6.18 / Δ −0.97 / B 0:0 / b 532 (0.998) | 0.216 [0.18, 0.25] cb[0.18, 0.33] / 4.89 / Δ −2.25 / B 3:3 / b 896 (0.998) | 0.105 [0.08, 0.13] cb[0.08, 0.16] / 5.93 / Δ −1.22 / B 0:0 / b 488 (0.998) | 0.067 [0.04, 0.09] cb[0.02, 0.09] / 7.31 / Δ +0.17 / B 1:0 / b 3 (1.000) |
| 0x5x: rest (52/260) | 0.027 [0.01, 0.05] cb[0.00, 0.06] / 7.80 / B 0:0 / b 116 (0.983) | 0.258 [0.22, 0.30] cb[0.14, 0.31] / 5.23 / Δ −2.57 / B 1:1 / b 387 (1.000) | 0.454 [0.37, 0.53] cb[0.00, 0.57] / 3.29 / Δ −4.51 / B 36:36 / b 791 (0.994) | 0.288 [0.25, 0.33] cb[0.20, 0.40] / 4.89 / Δ −2.91 / B 3:3 / b 373 (0.997) | 0.154 [0.10, 0.21] cb[0.00, 0.20] / 6.70 / Δ −1.10 / B 4:3 / b 8 (0.875) |
| nearC: within 750 (57/285) | 0.021 [0.01, 0.04] cb[0.00, 0.02] / 7.09 / B 0:0 / b 41 (1.000) | 0.088 [0.06, 0.12] cb[0.07, 0.13] / 6.01 / Δ −1.08 / B 0:0 / b 304 (1.000) | 0.242 [0.19, 0.30] cb[0.23, 0.33] / 4.84 / Δ −2.25 / B 1:1 / b 450 (0.993) | 0.119 [0.08, 0.16] cb[0.00, 0.21] / 5.78 / Δ −1.31 / B 0:0 / b 272 (1.000) | 0.067 [0.04, 0.10] cb[0.00, 0.07] / 7.31 / Δ +0.22 / B 0:0 / b 0 |
| nearC: rest (106/530) | 0.036 [0.02, 0.05] cb[0.02, 0.05] / 7.50 / B 0:0 / b 119 (0.983) | 0.166 [0.13, 0.20] cb[0.12, 0.22] / 5.80 / Δ −1.70 / B 1:1 / b 615 (0.998) | 0.319 [0.27, 0.37] cb[0.24, 0.41] / 4.13 / Δ −3.36 / B 38:38 / b 1237 (0.997) | 0.187 [0.15, 0.22] cb[0.14, 0.24] / 5.49 / Δ −2.00 / B 3:3 / b 589 (0.997) | 0.109 [0.08, 0.14] cb[0.07, 0.15] / 7.01 / Δ −0.48 / B 5:3 / b 11 (0.909) |
| gate: 16/16 (21/105) | 0.029 [0.00, 0.08] cb[0.00, 0.05] / 7.53 / B 0:0 / b 22 (1.000) | 0.171 [0.10, 0.23] cb[0.13, 0.23] / 5.83 / Δ −1.70 / B 0:0 / b 117 (1.000) | 0.352 [0.24, 0.48] cb[0.26, 0.50] / 4.30 / Δ −3.23 / B 9:9 / b 240 (0.988) | 0.200 [0.12, 0.28] cb[0.10, 0.30] / 5.59 / Δ −1.94 / B 1:1 / b 119 (0.992) | 0.105 [0.04, 0.18] cb[0.03, 0.17] / 7.33 / Δ −0.20 / B 0:0 / b 0 |
| gate: 15/16 (142/710) | 0.031 [0.02, 0.04] cb[0.00, 0.04] / 7.33 / B 0:0 / b 138 (0.986) | 0.134 [0.11, 0.16] cb[0.06, 0.18] / 5.88 / Δ −1.45 / B 1:1 / b 802 (0.999) | 0.283 [0.24, 0.32] cb[0.22, 0.36] / 4.39 / Δ −2.93 / B 30:30 / b 1447 (0.997) | 0.158 [0.13, 0.18] cb[0.06, 0.21] / 5.59 / Δ −1.73 / B 2:2 / b 742 (0.999) | 0.093 [0.07, 0.12] cb[0.00, 0.13] / 7.08 / Δ −0.24 / B 5:3 / b 11 (0.909) |

- **0x5x.** A group is 0x5x if at least half its present role-1 frames carry a
  mode byte in 0x50–0x5F. The stratum was recomputed from the inputs at scoring
  and equals the plan list (111 / 52). The 52 "rest" groups are 41 from f8min,
  10 from kiwi-120034 and 1 from kiwi-121122.
- **nearC** uses the plan list (57 / 106). The 57 groups are exactly the
  non-f8min labelled groups, so "nearC: rest" is the f8min capture row and
  "within 750" is the cs8 group plus the 12:00–12:25 session.
- **Gate** was computed from `work/s28new/provenance.json` (`7a504b85…`, which
  matches the seal), read only after truth was opened: 21 groups at 16/16 and
  142 at 15/16, no other value.
- **Other subsets.** `acoustic-sub` equals pooled (163 groups) because acoustic
  finished. `wg-sub-ld` has 162 groups, `wk-sub` 40, and the two deranged
  subsets 162 each.

## Files

The working outputs are untracked and live under `work/acquire/score-S28/`:

- `report_S28.json` (all tables, strata, readings), `scored/s28-new.json`,
  `scored/s28-new/*.metrics.json` (evaluator output per row),
  `label_check.s28-new.json`
- `logs/runner.log` (start, end, rc and prediction hash per job),
  `logs/score.log`; hash records `predictions.sha256.json`,
  `predictions.verify*.json`, `hash_check.*.json` (plan, runner start, pre,
  post, final), `verify_plan.*.json`, `eval_api_identity.json`,
  `run_stage_machinery.json`
- scripts `runner.sh`, `job_record.py`, `check_hashes.py`, `verify_plan.py`,
  `verify_predictions.py`, `score_all.sh`, `score_S28.py`, `panel_lib.py`,
  `label_check_S28.py`, `build_report_S28.py`, `make_plan.py`,
  `eval_api_check.py`; the registered evaluator copy in `eval_registered/`;
  group lists in `lists/`, `chunks/`, `derange/`; the stage-S reproduction and
  the synthetic end-to-end test in `validate/`
- predictions in `{rule-prior,params,learned-disc,acoustic}/`, baselines in
  `modeprior/`, merged and deranged files in `derived/`
- `review/`: the reviewer's `rscore.py` (independent scorer), `attack.py`
  (strata, block bootstrap, control probes), `checks.py` (hash and plan
  re-checks) and `labelprobe.py`. The label probe imports the run's
  `check_call` for the plausibility test only; no headline number depends on
  it. `items.pkl` is the reviewer's per-item scratch file.

Committed: [`run_plan.json`](run_plan.json) and `run_plan.sha256` (in
`09efef1`) and this page. The seal README gained a "Scoring results" section
after scoring. Its earlier text, including "Scoring rules", is unchanged, but
its SHA-256 now differs from the `6aeff293…6c65` the plan recorded. A re-run of
`verify_plan.py` would report that in its README check. All its runs during
the workflow (last at 08:19:41Z) passed.
