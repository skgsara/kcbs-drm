# Protocol amendment 1: the one sealed TEST (T1) run

This amendment governs the single sealed run of the frozen mask methods on `test.T1`. It amends rules 3 and 4 of
[`protocol.md`](protocol.md) for that run only. It does not edit `protocol.md`, the splits, the tasks or any frozen file.

- **When it takes effect.** It takes effect when it is committed, before any sealed file is opened. The committed
  blob is identified by its SHA-256, which the operator passes to the driver
  ([`scripts/run_sealed_test.py`](../../../scripts/run_sealed_test.py)) as `--amendment-sha256`. The driver refuses to
  start if the working copy differs from the committed blob or still contains a `_TBD` placeholder. It checks this,
  and everything else that is not sealed, before it reads any byte of a sealed file (section 12).
- **Evaluator hash.** The evaluator hash below,
  `f207ff0e3135e4a99d8cce3167d7356f00c74dc81a7b978b96879b04c77fd3c5`, is the SHA-256 of
  `scripts/eval_mask_predictions.py` at the evaluator patch commit `8803d01`. It holds once that commit is merged
  unchanged. If the evaluator file changes again, the hash must be recomputed here and this file committed again;
  the driver refuses to start on a mismatch.
- **What it was written from.** The stage R draft (`work/catchup/next/R/draft_protocol_amendment.md`). Sections 1–8
  keep that draft's structure. The orchestrator decisions are in sections 9–12. Every change to the draft is listed
  in section 13 with its reason.
- **What was not opened.** No sealed file was opened, listed, stat-ed or hashed to write this amendment or its
  driver. Counts for TEST come only from `split.json` metadata. The driver's self-test runs on the live set
  (`live.T1`, not sealed TEST) and on DEV files.

**Basis.**

| item | file | SHA-256 |
|---|---|---|
| stage-0 registration | [`method-panel/registration/registration.json`](method-panel/registration/registration.json) | `a17a823a4f8baf507e832090c64767d1a1e1819828844ac4dd2b96b141c7cb13` |
| split registration | [`split.json`](split.json) | `b9708ca4c58bce9f4dddad8ce7d3311bfde53731808b186f25e68d7634bfebeb` |
| protocol | [`protocol.md`](protocol.md) | `b61ed0c51ad513fe74996ecff09f1613ff4e5c379e03d2a592fef8a808f32187` |
| item-4 thresholds (stage B) | `work/catchup/next/B/thresholds.json` | `2a19cf5800dddc730c4bfaa17e38b76c2692e49c6cd36d2eecefbc862347cdaf` |
| live seal (stage C/S) | `work/catchup/next/C/seal.json` | `18af89e83c3760c83e62df145812964bfadf5f4c419a01d43e8f88f0e113fdac` |
| live results | [`method-panel/live-results.md`](method-panel/live-results.md) | as committed at `0d9ef02` |

## 1. Methods and status going into TEST

| method | frozen at | TEST status | reason |
|---|---|---|---|
| params | `f79d70f`, hashes as registered | primary | DEV common subset top-1 0.647 (1,000 items); live 0.551 (2,275 items); bytes 459/461 and bits 0.9978 at the registered cutoffs on live |
| learned-disc (full) | same | secondary | live top-1 0.163, 16/16 bytes, bits 0.9970; its thresholds are in-sample on DEV |
| acoustic | same | secondary, bits only | the byte cutoff 0.696 gave 57/71 on live; byte calls are reported but are **not claims** |
| rule-prior | same | secondary, bits only | live byte precision 8/10, a K6 retraction; byte calls are reported but are **not claims** |
| ModePrior | evaluator baseline | reference row | the paired log-loss reference; no claim |

No method file, model, weight or threshold may change. A changed method is a new method and may not use this TEST run.

**K6 and acoustic bytes.** Rule-prior's byte claim is retracted under K6 (live byte precision 0.800 at its
T(bytes, 0.995), below 0.97). Its TEST byte calls are reported and carry no claim. Acoustic byte calls are reported
for the same reason (cutoff fitted on 26 DEV groups; 57/71 on live) and are not claims either. Only params and
learned-disc can hold a byte claim (section 4).

## 2. Thresholds (replaces "DEV-chosen thresholds from its DEV metrics")

The thresholds are the registered item-4 values in `work/catchup/next/B/thresholds.json`, block `primary.T`
(SHA-256 `2a19cf5800dddc730c4bfaa17e38b76c2692e49c6cd36d2eecefbc862347cdaf`). They were fixed before the live set
existed and were reproduced independently in stage R.

| method | bytes T(0.995) | bytes T(0.98) | bits T(0.995) | bits T(0.98) |
|---|---|---|---|---|
| params | 0.986280 | 0.758896 | 0.972385 | 0.900000 |
| learned-disc | 0.961676 | 0.961676 | 0.978243 | 0.914230 |
| acoustic | 0.696261 | 0.696261 | 0.997871 | 0.973719 |
| rule-prior | 0.979202 | 0.979202 | 0.975255 | 0.905347 |
| ModePrior | +inf (nothing called) | +inf | 0.99999999995 | 0.99999976 |

- An item is called iff confidence ≥ T. A threshold of +inf (JSON `null`) is passed to the evaluator as 2.0, which
  no confidence can reach.
- No threshold is refitted on live or TEST data. Section 10 shows that the audited DEV label does not move any
  of these 24 cutoffs.

## 3. Readout

1. **Headline.** The headline is the `frozen` block of the patched evaluator's full JSON
   (`metrics.method.bytes.frozen` / `metrics.method.bits.frozen`, pooled). The driver recomputes every number per item
   with the evaluator's own functions and refuses to report if the two disagree. The evaluator's printed short summary
   (empirical at-precision counts) is not a readout.
2. **Evaluator.** The scorer is the patched `scripts/eval_mask_predictions.py` with SHA-256
   `f207ff0e3135e4a99d8cce3167d7356f00c74dc81a7b978b96879b04c77fd3c5`. Section 12 sets out what the patch may change.
3. **Missing predictions are abstentions.** They are never called, enter log loss as uniform, score tie-aware top-1
   1/256, and are counted and reported. The driver asserts that no missing item is ever called.
4. **Primary numbers, per method.** Bits per group called at T(bits, 0.995), with achieved precision and its
   Clopper-Pearson 95% lower bound; tie-aware top-1 over all 9,015 T1 target items.
5. **Secondary numbers.** The same at 0.98; bytes called and correct with CP95 lower bound; mean log2 loss; paired
   log2 difference to ModePrior.
6. **CP95 lower bound.** This is the lower end of the two-sided 95% Clopper-Pearson interval, as in stage S
   (459/461 gives 0.984). The one-sided 95% bound is also stored, but it is not used by any decision line.
7. **Rows.** Every number is given in each of these rows:
   - pooled;
   - per TEST capture (4 captures);
   - per (role, j) (`r1j0` … `r1j4`);
   - on the strict-label subset;
   - with the copy-contradicted TEST groups excluded (secondary; section 11);
   - in the audited-label readout (secondary; section 10; reported as unavailable if the audit fails);
   - in each mode-class stratum (item 8);
   - on the acoustic subsample (section 6), and on its completed chunks.
8. **Pre-declared mode-class stratum.** A group is in the `0x5x` stratum when at least 50% of its present role-1
   frames have a mode byte in 0x50–0x5F (high nibble 5). All other groups are in `other`, including groups with no
   present role-1 frame. This is the stage S diagnostic definition. On live this class held 31% of items, and params
   scored 0.197 there against 0.713 elsewhere.
9. **Confidence intervals.** 2,000 group resamples, `default_rng(20261128)`, one index matrix per row shared by all
   methods (paired). Pooled intervals ignore clustering by capture; the per-capture rows are the guard.
10. **Acoustic readout row.** Acoustic predicts only its 400-group subsample, so its pooled row counts the other
    groups as missing. Its readout row is the acoustic-subsample row restricted to the completed chunks. This is
    the full subsample, 2,000 items, unless the deadline cut chunks. Every method is scored on the same items.

## 4. Decision lines, fixed now

These are the stage R draft's lines. The text in brackets completes cases that the draft left open (section 13).
All lines apply at the primary threshold T(·, 0.995) on the primary readout (frozen TEST truth, pooled; for acoustic,
its completed-chunk subsample row).

- **Params top-1.** The params top-1 claim holds if pooled TEST top-1 ≥ 0.45. It is retracted below 0.40. In
  between it is reported as weakened.
- **Called bits.** A called-bit claim holds if the CP95 lower bound of achieved precision is ≥ 0.99. It is retracted
  if the point estimate is < 0.99. [Point ≥ 0.99 with lower bound < 0.99: inconclusive. No bits called: not
  evaluable.]
- **Called bytes** (params and learned-disc only). A called-byte claim holds if the CP95 lower bound is ≥ 0.97. It
  is retracted if the point estimate is < 0.97 AND at least 30 bytes were called. With fewer than 30 calls the
  result is "not evaluable". (The live rule-prior retraction rested on 10 calls.) [At least 30 calls, point ≥ 0.97,
  lower bound < 0.97: inconclusive.]
- **Leakage flag.** The built-in wrong-group control (acoustic: wrong-key) or the within-capture derangement scoring
  top-1 > 0.05 flags that method's TEST numbers as leakage-suspect. [Top-1 is taken over the items the control
  predicts. The acoustic wrong-key control covers 100 groups, and a derangement leaves captures with a single target
  group unpredicted.] [A flagged method's claims that the lines above would give as holding, weakened or
  inconclusive are reported as **not established**; a retraction stands. The report keeps both the line's outcome
  (`verdict`) and the claim (`claim`).]

## 5. Sealing in practice

TEST labels can be derived from tracked files (`contrib/kcbsdrm/keys`, `contrib/kcbsdrm/reference`,
`work/benchmark/real`), so the seal is by convention. For the sealed run:

1. **One driver.** [`scripts/run_sealed_test.py`](../../../scripts/run_sealed_test.py) is committed with this
   amendment. It lists every input file with its SHA-256 and refuses to start on any mismatch (section 12 lists
   them). Hashes are rechecked after the run.
2. **Method processes get only `test.T1.inputs.npz`.**
   - While methods run, the driver sets the protected paths in the table below unreadable and restores them
     afterwards in a `finally` block. It logs both steps and keeps a journal of the original modes, so
     `--restore-permissions` can undo a hard kill. A journal that was never restored blocks any new protection,
     so mode 000 is never recorded as an original mode.
   - On SIGTERM, SIGINT or SIGHUP the driver stops starting jobs and cleans up. A further signal during the cleanup
     is recorded and cannot interrupt it. Every job process group (each job is started as its own session) gets
     SIGTERM, then SIGKILL after 30 s, and is reaped. Permissions are restored only when no process of any job is
     alive; otherwise they stay protected and the driver exits with status 3.
   - `--restore-permissions` and `--resume` refuse while any process started by the run is alive (every job pid is
     in the ledger; its process group and session are checked). This also covers a driver killed with SIGKILL,
     whose jobs outlive it. A lock on `RUN_DIR/driver.lock` keeps a second driver process off the same run.
   - The run is made as root, and mode 000 does not stop root. Every method process is therefore started without
     `CAP_DAC_OVERRIDE` and `CAP_DAC_READ_SEARCH` (dropped from its capability bounding set), so it is bound by file
     modes like an ordinary owner.
   - Before the first method starts, a canary child under the same restriction must fail to open every protected
     path and must succeed on the inputs and the DEV corpus. Otherwise the run stops before any method starts.
   - **Rehearsal.** After the canary and before any TEST job, the main command of every method and the ModePrior
     job run on a slice of `live.T1` (not sealed) with targets on 2 groups only, drawn with
     `default_rng(20261201)` from the target groups of `work/catchup/next/C/live.T1.inputs.npz` (SHA-256
     `7310a3fde315c2a33990278b2253d34283311d7464a51b03280c56d7f33c035c`). They run under the same capability drop,
     nice level and protected set, with the same DEV files readable, and each output must be complete for both
     groups. If any rehearsal job fails, the driver stops before any TEST job starts (exit status 3; no truth is
     read; the run stays resumable). The rehearsal jobs and the slice hash are in the run plan.
3. **Truth is opened once, by the scorer**, after every prediction file has been written and hashed and the
   pre-truth gate (section 6) has passed. The driver reads the truth file twice in all:
   - at preflight stage 2 (also at a resume's preflight), to check its SHA-256 against `split.json`. The bytes are
     hashed and never parsed. Stage 2 runs only when stage 1, which opens no sealed file, has no blocker;
   - in the scoring step, where the bytes are read once, re-hashed and parsed. Every evaluator call reads a
     private copy of those bytes, and the copy is deleted after scoring.
   A `--rescore` (section 12) reads truth once more in the same way, after truth has already been opened, and is
   logged.
4. **Every sealed run is logged**, including refused, failed or killed ones, in `work/sealed-test/runs.jsonl` and
   the run's own `ledger.jsonl`.
5. **Resume.** A killed or stopped run may resume until truth is opened. A job output counts as complete when it is
   complete per group: every group present in the file has exactly its five T1 items, each a valid 256-way
   distribution (no NaN or +inf, at least one finite value), and the file has no group or item outside the job's
   expected target groups. A target group that a completed output leaves out entirely counts as missing
   (abstention: uniform, never called), is counted in the ledger (`groups_missing`) and in `predictions.json`, and
   is not rerun. (The methods write their output file once, at the end, so a file left by a killed attempt is a
   finished output.) A job with a complete recorded output is never rerun.
   - Params, learned-disc and rule-prior run as single whole-file jobs, exactly as in stage S, because their
     wrong-group donors depend on the selected group list. A killed whole-file job has written no predictions, so
     it is rerun from the start.
   - Acoustic runs in chunks, as in stage S. A completed chunk is never rerun.

| protected path during method runs | mode | why |
|---|---|---|
| `work/benchmark/tasks/test.T1.truth.npz` | 000 | the truth file |
| every other sealed task file named in `split.json` (`test.T0.*`, `syn-test.*`, `transfer.*`) | 000 | sealed; T0 inputs are barred for a T1 method (rule 1) |
| `work/benchmark/synthetic/syn-test.npz` (the syn-test source named in `split.json`) | 000 | syn-test plaintext and mask |
| `work/benchmark/tasks/` (directory) | 0111 | no listing; files are opened by name only |
| `contrib/kcbsdrm/keys/`, `contrib/kcbsdrm/reference/` | 000 | contributed keys and the text-bearing superframes |
| `work/benchmark/real/` TEST and transfer label files named in `split.json`, and `receipt.json` | 000 | TEST labels |
| `work/benchmark/real/` (directory) | 0111 | no listing; the two DEV label files stay readable (below) |
| `work/benchmark/salvage/`, `work/benchmark/diagnostics/` | 000 | salvaged data units with text tails |
| `dumps/` | 000 | March transfer source |
| `work/acquire/label-M/` | 000 | prospective labels |
| `work/quarantine/`, `work/acquire/quarantine/`, `work/catchup/quarantine/` | 000 if present | quarantined keys; logged as absent otherwise |
| `work/carousel-port/` (whole directory, including its `quarantine/`, `runs/` and `cache/`) | 000 if present | carousel-recovered keys and comparison tooling |
| `.claude/worktrees/` | 000 if present | git worktrees hold tracked copies of `contrib/kcbsdrm/keys` and `reference`; remove them after merging, or they are unreadable for the run |

The two DEV label files `work/benchmark/real/nov25-0448+0457-3205-hik.npz` and `…/nov25-1246-6140-merged.npz` stay
readable. They are rule-prior's frozen training corpus and the DEV prior that learned-disc and ModePrior read
through `split.json`, which rule 2 allows. The syn-dev and DEV task files that learned-disc reads also stay readable.

## 6. Compute plan (4 CPUs, two method processes, `--jobs 2` each, as in stage S)

TEST has 2,649 groups (800 + 507 + 575 + 767), of which 1,803 carry targets (597 + 221 + 386 + 599). The methods
predict target groups only. On live the rates were measured per target group (455 targets among 1,675 groups).

| job | live measurement | TEST estimate |
|---|---|---|
| params main | 4,171 s / 455 = 9.2 s per group | 1,803 groups: 4.6 h |
| learned-disc main | 3,156 s / 455 = 6.9 s | 3.5 h |
| params wrong-group | 3,877 s / 455 = 8.5 s | 4.3 h |
| learned-disc wrong-group | 3,120 s / 455 = 6.9 s | 3.4 h |
| rule-prior main, wrong-group | 10 s and 9 s for 1,675 groups | under a minute each |
| acoustic main | 25–39 s per group (mean 31.5) | 400 groups: 2.8–4.4 h |
| acoustic wrong-key | 23–36 s per group | 100 groups: 0.7–1.0 h |

That is about 20 worker-hours, or 10–11 h of wall time on two workers. If cost instead scaled with all 2,649 groups
(the draft's basis), params would take 6.8 h and the total would be about 28 worker-hours.

- **Methods and groups.** Params, learned-disc and rule-prior run on all target groups. ModePrior is computed from
  the inputs by the evaluator's own `ModePrior` class.
- **Acoustic subsample.** Acoustic runs on a fixed random subsample of 100 labelled groups per TEST capture (400
  groups). The driver draws it before any run:
  - one `numpy.random.default_rng(20261130)`;
  - captures in sorted order;
  - per capture, `rng.choice(n, 100, replace=False)` over that capture's target rows in file order, sorted;
  - then `rng.permutation(400)` sets the chunk order: 16 chunks of 25 groups.
  The subsample is written into the run plan, which is hashed before the first method starts. Acoustic is compared
  with every other method on the same items.
- **Built-in controls.**
  - Rule-prior, params and learned-disc run their wrong-group control on all target groups.
  - Acoustic runs its wrong-key control on the first 4 chunks in chunk order (100 of the 400 groups). The donor is
    computed over all target groups before `--exclude`, so chunking does not change it.
  - The derangement control is applied to every method's predictions and to ModePrior: a single-cycle derangement
    across target groups within each capture, `default_rng(20261128)`, captures in sorted order (stage S
    `derange()`).
- **Order and deadline.** After the rehearsal (section 5.2), jobs start in this order on two workers: rule-prior
  main and wrong-group; ModePrior; params main; learned-disc main; acoustic main chunks 1–16; params wrong-group;
  learned-disc wrong-group; acoustic wrong-key chunks 1–4.
  - **Deadline:** no job starts later than 30 h after the run starts (`deadline_hours` below; the absolute time is
    written into the plan). Running jobs finish.
  - An acoustic chunk set that is incomplete at the deadline is scored on its completed chunks. The rest count as
    missing, and the acoustic-subsample row is reported on the completed chunks as well.
  - A method whose main job did not finish is reported as failed, with all its items missing. It is never dropped.
- **Pre-truth gate.** After the method phase and before truth is opened, the driver stops with exit status 3, and
  opens no truth, if:
  - params main (the primary method) has no complete output, whatever the reason; or
  - any job (main or control) ended in failure (nonzero exit or invalid output) in its first attempt.
  The run then stays resumable: `--resume` reruns the failed jobs under the same plan and deadline. A job other
  than params main that fails again in a resumed attempt, or that the deadline keeps from (re)starting, is reported
  as failed with all its items missing (above). A job killed because the driver was interrupted does not count as a
  failed attempt. If params main cannot complete before the deadline, the run cannot reach truth; it is logged as
  stopped before truth, and because no truth was read, a new run under this amendment may then be started.
  Resume promptly: a resume after the deadline starts no job.

## 7. Known limits to state with the result

- A method's confidence does not detect ciphertext that belongs to another group: params called 98 bytes (1 correct)
  on the live wrong-group control. Calls are meaningful only for complete, CRC-valid groups.
- learned-disc thresholds are in-sample on DEV.
- TEST is out-of-capture, not out-of-time, for the byte-prior corpora of rule-prior and ModePrior. On DEV these
  priors were checked only leave-capture-out.
- The called-bits decision line uses a Clopper-Pearson bound with n = called bits. It treats bits as independent.
  The 8 bits of one byte come from one predicted distribution, and the bytes of a group share frames, so the bound is
  optimistic under within-byte and within-group correlation. The group-bootstrap interval (section 3.9) is the guard
  and is reported beside it. The decision line itself is unchanged.
- The audited-label readout (section 10) can only remove labels that a confirmed carousel copy contradicts in two or
  more of key units 4–7. Wrong labels without such a copy stay in. A single wrong unit at the record CRC is
  indistinguishable from the pass-to-pass toggle and is deliberately not counted.

## 8. Not part of this amendment

- **Fill-crib groups at 14/16.** Admitting fill-crib groups that score 14/16, with the two implausible units at the
  structural positions (the unit before and the unit after a middle-phase fill). Stage R found that 196 of 196 such
  live groups decode role 0 with zero flags, but this needs its own registration and applies only to prospective
  sets.
- **Carousel-repeat check as a label requirement.** Using the check as a requirement for labels (it confirmed bytes
  8–15 of the key in 374 of 455 live groups) is proposed for future live sets. Here it is used only for the
  secondary audited readout (section 10).
- **Carousel-recovered TEST labels.** No carousel-recovered TEST label class is part of this amendment (section 9).

## 9. The 474 carousel-recovered keys for TEST-capture groups

On November 28, before the quarantine, a KoryoFront-style carousel recovery produced 474 keys for groups of the
TEST captures.

- They were deleted without any method or evaluator reading them. Only their hashes were kept. This amendment
  records the orchestrator's account; the hash record is not in this repository, and nothing in this run depends
  on it.
- TEST truth remains exactly the frozen benchmark truth, `work/benchmark/tasks/test.T1.truth.npz`, SHA-256
  `49de165cf6a90bf78505f7361569a1b23e753f1363b33ee8630877a35cc5f47e` (content SHA-256
  `8bfa9e108ae314ddbd893f18d761e45cf650e100f66adda4e15bd32983e2ded3`), from `split.json`.
- The 474 keys are not used in this TEST run. No carousel-recovered TEST label class is part of this amendment.
  Any such class needs its own later registration and is reported separately.

## 10. Label audit and the secondary audited-label readout

**What the audit found on DEV.**

- **A wrong label that `split.json` does not drop.** Counter 43679847 in `nov25-0448+0457-3205-hik` (labelled,
  strict, copy-confirmed in the builder) carries a wrong label.
  - The supplied key is a CRC-16 collision: under it the record is CRC-valid but reads as garbage.
  - The carousel key reads the same sentence as the copies one period before and after (counters 43679524 and
    43680170, 969 blocks away).
  - Decrypted with the label, units 0, 4 and 5 of every block differ from both copies, so key bytes 0–1 and 8–11 are
    wrong. Byte 11 is the T1 target r1j0.
- **A phase swap.** Supplied keys at one `nov25-0448` carousel position carry a phase 0/1 swap in every copy. The
  carousel audit drops them.

**Decision: the frozen thresholds are not refitted.** One label in about 1,686 labelled DEV groups cannot move them
materially. The bound was computed without opening TEST (`run_sealed_test.py --threshold-bound`). The item-4 rule was
refitted on DEV with that group removed, using the same stage-B prediction files (hash-checked), the committed
common subset and `dev.T1.truth.npz`.

- The refit reproduces all 24 registered cutoffs exactly.
- Removing the group changes **none** of them: the difference is 0 for every method, unit and target.
- The group is in the threshold fit only for rule-prior and ModePrior, and for the supplementary learned-disc ctx
  variant, which is not run on TEST (5 items each). Its byte confidences there (≤ 0.60 for rule-prior) lie far below
  every cutoff. It is in no fit set of params, learned-disc (full) or acoustic.

**TEST primary readout.** The primary readout uses the frozen TEST truth unchanged.

**TEST secondary audited-label readout (pre-declared).** After all predictions are written and hashed, the scorer
applies the carousel-repeat text check of the stage R review (`work/catchup/next/R/attack_text.py`) to the TEST labels.
It then reports every row again with the items whose labels the check contradicts excluded. It never changes a primary
number: the scorer writes `report.json` with every primary number first and runs this check afterwards inside a guard.
If the check fails (for example a re-salvage error), the report records `audit failed` with the error, the audited
row is marked unavailable, and every primary number stands. The check is defined as follows:

1. **Inputs.**
   - Labels: key bytes 0–10 come from the inputs' visible role-0 bytes, and key bytes 11–15 from TEST truth.
   - Data units: the TEST capture's superframe files named in `split.json` (SHA-256 checked) are re-salvaged with
     `scripts/salvage_msc_packets.py` (`transport_only`). Only CRC-valid data units are used.
   - On DEV, re-salvage reproduces the benchmark's salvage output exactly.
2. **Blocks.** Each labelled group's tail block for each phase is `du[698:714]` XOR its 16-byte label, read as 8
   UTF-16LE units.
3. **Confirmed.** A block's units 4–7 (key bytes 8–15) must form an informative 4-gram: at least 3 distinct units
   and at least 2 Hangul syllables. The block is confirmed when that 4-gram occurs anywhere in the capture's
   label-decrypted text, at any unit offset, at a counter at least 20 away. A group is **confirmed** if any of its
   blocks is.
4. **Contradicted.** A group is **contradicted** when all of the following hold:
   - none of its informative blocks is confirmed;
   - at least one of its blocks has a witness: the block exactly k carousel periods away (k = 1, 2, 3, either side)
     in another labelled group;
   - the witness's own units 4–7 are informative and confirmed by a counter other than the tested group;
   - the witness differs from the tested block in at least 2 of units 4–7.
5. **Carousel periods.** The periods are those in `protocol.md`: 700 blocks for 22:42, 05:00 and 06:42, and 878 for
   10:08. The scorer also estimates the period from the TEST labels and reports it.
6. **What is excluded.** All 5 T1 items of a contradicted group. All 5 come from the same 16-byte text key.

**DEV calibration** (the same code, `--calibrate-audit-dev`):

| capture | labelled | confirmed | contradicted | unconfirmed, no witness | no informative block |
|---|---|---|---|---|---|
| nov25-0448+0457-3205-hik | 1,104 | 1,064 | 1 (43679847) | 6 | 33 |
| nov25-1246-6140-merged | 582 | 556 | 0 | 9 | 17 |

**Why two units.** With a one-unit rule, four more DEV groups were flagged: 43679537, 43703592, 43703739 and
43703779. Each differs from its copies only in unit 7, and also by 0x80 in byte 0 of a header block. This is the
pass-to-pass item toggle, which also changes the record's CRC; the copies on both sides, two passes apart, agree with
each other. These are not label errors.

## 11. The copy-contradicted TEST groups

The stage R draft asked for a row with "the 32 copy-contradicted TEST T1 items excluded". From `split.json` metadata
alone:

- The builder's carousel copy check contradicted **14** TEST groups: 2 in 22:42, 0 in 05:00, 1 in 06:42, 11 in
  10:08 (`label_check.copy_contradicted_counters`).
- All 14 were **dropped**: in every capture `labelled = candidates − dropped` (597 = 599 − 2, 221, 386 = 387 − 1,
  599 = 610 − 11). `test.T1` has 1,803 target groups = 597 + 221 + 386 + 599, so none of the 14 is in the frozen
  truth.
- The figure of 32 items comes from `protocol.md`: it is the disputed role-1 bytes of those dropped groups (of their
  14 × 5 = 70 T1 items). `split.json` records counters, not per-byte counts, so the 32 itself cannot be checked from
  metadata. What can be checked is that none of those items is scored.

**Decision.** The pre-declared secondary row stays. It excludes every item whose group counter is in a TEST
capture's `copy_contradicted_counters`. Its expected exclusion is **0 items**, so it equals the primary row. The
scorer reports the number excluded. A nonzero count is an anomaly that is reported, because truth would then disagree
with `split.json`.

## 12. Driver, hashes and the evaluator patch

**Hashes checked before any method starts** (refuse on any mismatch). Stage 1 checks everything except the two
sealed files and refuses there; stage 2 hashes the two sealed files only when stage 1 has no blocker:

- this amendment: the committed blob equals the working copy, its SHA-256 equals `--amendment-sha256`, and no
  `_TBD` placeholder remains;
- the driver: the working copy equals the committed blob;
- `split.json`, `protocol.md`, the stage-0 registration and the four `*.freeze.json` files, against the hashes
  registered in the stage-0 registration;
- every file in registration item 1: method scripts, decoders and imports, method models and runs, DEV task files
  and DEV label files. Sealed paths are excluded from this list. The registered evaluator hash is replaced by the
  patched one;
- each method script against its freeze;
- `B/thresholds.json`;
- the rehearsal inputs `work/catchup/next/C/live.T1.inputs.npz` (section 5.2);
- the patched evaluator against `f207ff0e3135e4a99d8cce3167d7356f00c74dc81a7b978b96879b04c77fd3c5`;
- stage 2: `test.T1.inputs.npz` and `test.T1.truth.npz` against `split.json` (real run only; deferred in
  `--dry-run`).

The scorer additionally checks the TEST superframe files it re-salvages (section 10) against `split.json` before using
them.

**Evaluator patch and the methods.**

- Learned-disc imports `eval_mask_predictions` at prediction time (`ModePrior`, `default_prior_files`,
  `PREDICTION_FORMAT`). So do rule-prior's ModePrior variants and the ModePrior row.
- The patch is therefore accepted for this run only if the method-facing part of the module is unchanged: the source
  of `ModePrior`, `default_prior_files`, `normalise_logp`, `load_npz`, `file_record` and `sha256_file`, and the values
  of `PREDICTION_FORMAT`, `KEYED`, `BITS`, `PRIOR_ALPHA`, `MASK_BYTES` and the `split.json` location.
- The driver compares these with the registered evaluator blob (`2ed97232f2a8e3cadb7ff0c32de380a24ea732c039ce20a5bfb0bc0e2af955cb`,
  taken from git history) and refuses to start if any differs. The patch may change scoring and reporting code only.

**Commands.** These are the frozen CLIs exactly as in the freezes and in stage S `runner.sh` / `run_plan.json`, with
the TEST inputs in place of the live inputs (`IN` = `work/benchmark/tasks/test.T1.inputs.npz`; outputs go under the
run directory):

| job | command |
|---|---|
| rule-prior main | `python3 scripts/mask_method_rule_prior.py --inputs IN --out OUT` |
| rule-prior wrong-group | `… --inputs IN --control wrong-group --out OUT` |
| params main | `python3 scripts/mask_method_params.py --inputs IN --jobs 2 --out OUT --features FEAT` |
| params wrong-group | `… --inputs IN --jobs 2 --control wrong-group --out OUT` |
| learned-disc main | `python3 scripts/mask_method_learned_disc.py --inputs IN --jobs 2 --model work/methods/learned-disc/model.npz --features FEAT --out OUT` |
| learned-disc wrong-group | `… --model work/methods/learned-disc/model.npz --control wrong-group --features FEAT_WG --out OUT` |
| acoustic main, chunk NN | `python3 scripts/mask_method_acoustic.py --inputs IN --jobs 2 --exclude chunkNN.exclude.txt --out OUT` |
| acoustic wrong-key, chunk NN | `… --jobs 2 --control wrong-key --exclude chunkNN.exclude.txt --out OUT` |
| ModePrior | the driver's `--internal-modeprior`: the evaluator's `ModePrior` on the inputs' target items |

**Modes.**

- `--dry-run` prints the plan and every hash check for the real run without opening sealed files. Sealed-file checks
  are listed as deferred.
- `--self-test` runs the whole pipeline end to end on 10 labelled groups of `live.T1`, with rule-prior and
  ModePrior, including the rehearsal and the pre-truth gate (reported, not enforced). Sandbox copies stand in for
  the protected paths, so no sealed or label path is touched. `--self-test-methods all` also runs params,
  learned-disc and acoustic (chunked) under the same sandbox. The live slice has split `live`, which the evaluator
  does not treat as sealed, so the self-test also repeats the scorer's evaluator calls (frozen readouts and the
  ModePrior baseline equivalence) on copies relabelled split `test`. It exits non-zero if any planned or rehearsal
  job did not complete, the gate would stop a real run, a prediction file failed to score, the ModePrior
  equivalence was not established, the audit failed, or the sealed-split check failed.
- Both modes run under an in-process guard that raises on any open, stat, listing or chmod of a sealed path named
  in `split.json`. This covers the sealed task files and the TEST and transfer label files, keys, superframes and
  salvage directories.
- **After the evaluator patch is merged, run `--self-test` again before the sealed run.** It exercises the same
  scoring code, including the frozen-block recomputation, against the patched evaluator.
- `--calibrate-audit-dev` and `--threshold-bound` reproduce the DEV numbers in section 10. They read DEV files
  only and run under the same guard.
- `--run --amendment-sha256 H --confirm-sealed-run` is the one sealed run.
- `--resume RUN_DIR` continues a killed or stopped run under the same plan hash. It is refused once truth has been
  opened, and while any process of the run is alive.
- **Report and `--rescore`.** The scorer scores every prediction file and writes `report.json` before it runs the
  audited-label check, then rewrites it with the audited row. A failure in one prediction file, in the ModePrior
  equivalence check or in the audit is recorded in the report under `anomalies` and does not stop the other
  numbers. A disagreement between the evaluator's frozen block and the per-item recomputation is recorded as a
  refusal for that file (section 3.1). If scoring nevertheless fails after truth was opened, `--rescore RUN_DIR`
  finishes it. A rescore runs no method. It checks `predictions.json` against `predictions.sha256` and the ledger,
  every prediction file against `predictions.json`, the plan against `plan.sha256`, and that the constants and the
  evaluator are those of the run, so it can change no prediction. It reads truth as in section 5.3, writes
  `RUN_DIR/rescore-N/report.json`, leaves `report.json` as it is, and is logged in the ledger and in
  `work/sealed-test/runs.jsonl`. Its report records the driver hash and whether it differs from the run's driver;
  a rescore with a changed driver is a deviation and is reported with the result. The result of the run is its
  `report.json` when that is complete, otherwise the first complete rescore report; all reports are kept.
- The ModePrior equivalence check calls the evaluator's baseline mode with the ModePrior frozen thresholds
  (`--frozen-thresholds`, key `method`), which the patched evaluator requires on a sealed split. A check that does
  not run, or does not find the two equal, is listed under `anomalies` in the report and its printed summary.

The constants below are machine-read by the driver. The driver refuses to run if they differ from its built-in values
in any field other than `evaluator.sha256`.

```json sealed-run-constants
{
 "format": "kcbs-sealed-run-constants/1",
 "amendment": 1,
 "split": "test",
 "task": "T1",
 "inputs": "work/benchmark/tasks/test.T1.inputs.npz",
 "truth": "work/benchmark/tasks/test.T1.truth.npz",
 "evaluator": {
  "path": "scripts/eval_mask_predictions.py",
  "sha256": "f207ff0e3135e4a99d8cce3167d7356f00c74dc81a7b978b96879b04c77fd3c5",
  "registered_sha256": "2ed97232f2a8e3cadb7ff0c32de380a24ea732c039ce20a5bfb0bc0e2af955cb"
 },
 "registration": {
  "path": "examples/nov28/blind-mask-benchmark/method-panel/registration/registration.json",
  "sha256": "a17a823a4f8baf507e832090c64767d1a1e1819828844ac4dd2b96b141c7cb13"
 },
 "split_json": {
  "path": "examples/nov28/blind-mask-benchmark/split.json",
  "sha256": "b9708ca4c58bce9f4dddad8ce7d3311bfde53731808b186f25e68d7634bfebeb"
 },
 "thresholds": {
  "path": "work/catchup/next/B/thresholds.json",
  "sha256": "2a19cf5800dddc730c4bfaa17e38b76c2692e49c6cd36d2eecefbc862347cdaf",
  "block": "primary",
  "inf_code": 2.0
 },
 "methods": ["rule-prior", "params", "learned-disc", "acoustic"],
 "byte_claim_methods": ["params", "learned-disc"],
 "acoustic_subsample": {"seed": 20261130, "per_capture": 100, "chunk_size": 25, "wrong_key_chunks": 4},
 "bootstrap": {"seed": 20261128, "resamples": 2000},
 "derangement_seed": 20261128,
 "deadline_hours": 30,
 "workers": 2,
 "decoder_jobs": 2,
 "decision": {
  "params_top1_holds": 0.45,
  "params_top1_retracted_below": 0.40,
  "bits_precision": 0.99,
  "bytes_precision": 0.97,
  "bytes_min_calls": 30,
  "leakage_top1": 0.05,
  "precision_target": "0.995"
 },
 "mode_stratum": {"high_nibble": 5, "min_share": 0.5, "role": 1},
 "audit": {
  "periods": {"nov25-2242-3205-hl5ntr": 700, "nov26-0500-3205-hl5ntr": 700, "nov26-0642-merged": 700, "nov26-1008-merged": 878},
  "dev_periods": {"nov25-0448+0457-3205-hik": 969, "nov25-1246-6140-merged": 700},
  "min_separation": 20,
  "min_differing_units": 2,
  "lags": [1, 2, 3]
 },
 "protected": {
  "dirs_000": ["contrib/kcbsdrm/keys", "contrib/kcbsdrm/reference", "work/benchmark/salvage",
               "work/benchmark/diagnostics", "dumps", "work/acquire/label-M"],
  "optional_dirs_000": ["work/quarantine", "work/acquire/quarantine", "work/catchup/quarantine",
                        "work/carousel-port", ".claude/worktrees"],
  "dirs_search_only": ["work/benchmark/tasks", "work/benchmark/real"]
 },
 "rehearsal": {
  "inputs": "work/catchup/next/C/live.T1.inputs.npz",
  "sha256": "7310a3fde315c2a33990278b2253d34283311d7464a51b03280c56d7f33c035c",
  "groups": 2,
  "seed": 20261201
 }
}
```

## 13. Changes to the stage R draft, with reasons

1. **Section 3.4, the copy-contradicted row.** The row is kept. Its expected exclusion is 0 items, because
   `split.json` shows those groups were dropped from the frozen truth (section 11).
2. **Section 4, decision lines.** The thresholds and wording are unchanged. Three things are made explicit:
   - the cases the draft left open: inconclusive, not evaluable, and no calls;
   - that the lines apply at T(·, 0.995) on the primary readout;
   - which CP95 bound is used: the lower end of the two-sided interval.
   No line was internally inconsistent, so none was changed.
3. **Section 5.2, `work/benchmark/real` made unreadable.** As written, this would stop rule-prior, learned-disc and
   ModePrior, which read the two DEV label files there by design (rule 2). Instead the TEST and transfer label files
   are mode 000 and the directory cannot be listed.
4. **Section 5.2, mode 000.** Mode 000 alone does not stop a root process, so the method processes run without the
   two DAC-override capabilities, and a canary check runs first.
5. **Section 5, sealed paths.** Added to the protected list: the other sealed task files, salvage and diagnostics,
   `work/acquire/label-M`, and quarantine paths.
6. **Section 5.3, opening truth.** The preflight SHA-256 read of truth is stated separately. The draft's "opened
   once" refers to the single parse, in the scoring step.
7. **Section 6, compute plan.** The draft multiplied per-group rates measured per target group by all 2,649 groups.
   The estimate now uses the 1,803 target groups, and the 2,649-group figure is given as an upper bound. A 30 h
   deadline, the job order and the chunk layout are fixed.
8. **Evaluator patch.** The draft did not consider that learned-disc imports the evaluator. The method-facing
   identity check is added (section 12).
9. **Sections 9–12** are new orchestrator decisions: the 474 carousel-recovered keys, the label audit and audited
   readout, the copy-contradicted row, and the driver and hashes.
10. **Review of the driver before the sealed run** (stage R2). No decision line, threshold, method, row or seed of
    sections 1–4 changed. Changed:
    - Section 5.2: a second signal can no longer cut the cleanup short. Job process groups are killed and reaped
      before permissions are restored, and `--restore-permissions` / `--resume` refuse while a job process is
      alive. (A second SIGINT during the 30 s SIGTERM wait used to restore modes while a SIGTERM-ignoring job was
      still running.)
    - Section 5.2: the rehearsal on two live groups under the real protection, so an environmental failure of a
      method shows before any TEST job.
    - Sections 5.3 and 12: preflight in two stages, so a refused run has read no sealed byte.
    - Section 6: the pre-truth gate. Before, a crashed primary job or a resume after the deadline went on to open
      truth with that method failed.
    - Sections 10 and 12: the primary report is written before the audit, the audit is guarded, and `--rescore`
      finishes a run whose scoring failed after truth was opened.
    - Section 12: the ModePrior equivalence call passes the ModePrior frozen thresholds. Without them the patched
      evaluator refuses a sealed split, and the check would silently not have run on TEST. The self-test now
      exercises the sealed-split path.
    - Section 5, table: `syn-test.npz`, the whole of `work/carousel-port/` and `.claude/worktrees/` added.
    - Section 5.5: the resume wording now matches the driver (missing whole groups are abstentions).
    - Section 4: what a leakage flag does to a claim. Section 7: the independence assumption of the bit-level CP
      bound.
    - The evaluator hash is filled in (patch commit `8803d01`).
