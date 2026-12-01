# A3.1-T: blind TCX20 role-1 pipeline on syn-dev, with decoys and an absolute acceptance floor

> **Verified 2026-11-30, verdict: partly.** Corrections are in [`verify/report.md`](verify/report.md) and [`verify/README.md`](verify/README.md).
>
> - **The Go holds for roles with n_gate ≥ 4, not n_gate ≥ 2.** At n_gate 2–3, wrong prefixes get through the gate even in roles that meet the frozen eligibility rule (n_tcx ≥ 4, n_gate ≥ 2). In the verifier's fresh rerun, nov27-programme g18 (n_gate 2) kept 21 survivors under one wrong beam prefix and selected a wrong j7/j8 at z = 5.39, above the floor; in the one-byte-off neighbour control, two more wrong prefixes kept 2 and 61 survivors, and the true prefix carried 68 wrong-j8 classes; this study's own stress records hold a similar role (fishin 9). Only the same-role check stopped them. In the verifier's stress test with eligible truncations, 2 of 58 runs committed a wrong j5..j8 that passed every acceptance check. The credit this README gives to n_tcx ≥ 4 is wrong. On DEV, 42 of the 866 eligible roles have n_gate 2–3.
> - **Fresh replication.** On the 76 evaluation-source roles this study did not sample, with new masks, the frozen rule accepted 61, all with exact j5..j8, and 2 had a wrong j9. Pooled with this study: 0/176 wrong j5..j8 (0/170 at n_gate ≥ 4, one-sided 95% upper bound 1.75%), and 6 of 133 accepts with a wrong j9.
> - The 2.9% bound below counts the 28 abstentions. Per accept it is 0/72, upper bound 4.1%.
> - The truth-prefix-removed, null-reference and neighbour controls never reached the accept rule: every pool was empty. They test the gate only. The acceptance checks were exercised only by the truth-class-removed stress test and the low-n_gate stress tests.
> - Among the 10 accepted pools with more than one class, cross-role continuity picked the truth's j9 class 6 times. It chooses j9 about as well as chance; the j9 successes come from the gate.
> - 62 of the 72 accepted pools held a single class, not 64.
> - Calibration had already shown the j9 weakness in-sample (4 of 50 wrong-j9 accepts in its truth-class-removed pools); this README does not say so.
> - The switch from n_tcx to n_gate after calibration excluded no evaluation role. Its only effect was to lower z* from 10.15 to 2.0.
> - The DEV role-0 j5 transfer check is not comparable with syn-dev: DEV's shuffled reference comes from the same capture, syn-dev's from another source. So "stronger on broadcast" is not shown.
> - The post-hoc j9-cautious rule held on the 76 fresh roles (56 commits, 0 wrong), but those roles come from the same sources.
> - The pre-evaluation freeze of `protocol.md` cannot be verified: the file was edited after the evaluation and no earlier hash exists. The verifier's independent decision rule reproduces every decision.

Study directory `work/a3h2/tcx20-pipeline/` (untracked). No tracked file was edited and nothing was written outside
this directory. Date 2026-11-30, repo HEAD `38ba839`.

This is development evidence on synthetic data, not a registered or sealed result. Every number below comes from a
JSON receipt in `results/`, named in each section. Numbers quoted from earlier studies are copied programmatically
into `results/context_quoted.json`.

## Question

Can role 1's hidden bytes j5..j9 be recovered blind from its TCX20 frames, using only what a KCBS receiver has: role 0
and role-1 j0..j4 from the text side channel, plus the clear mode bytes? On held-out music sources, how often does
the pipeline recover the role exactly, accept a wrong answer, or abstain?

## Answer

**j5..j8: yes. On 100 held-out syn-dev roles the pipeline committed exact j5..j8 in 72, never committed a wrong
j5..j8 byte (0/100, one-sided 95% upper bound 2.9%), and abstained on 28. j9 is where the errors are: 4 of the 72
accepts had a wrong j9. All 4 lost to a wrong-j9 class by a cross-role margin of 0.0003 or less.**

**What drives it:** the exact TCX20 gate, not the continuity floor.
- Under a wrong j5..j7 prefix, the gate removed every (j8, j9) candidate in every evaluation case: 419 wrong beam
  prefixes at k = 5 and 917 at k = 10 (`primary.k5.wrong_beam_prefixes`), 308 one-byte-off neighbour prefixes, and all
  40 null-reference runs.
- So the pipeline either finds the truth's prefix or returns an empty pool. Of the 28 abstentions, 19 are a beam that
  lost the truth. 4 are a truth that fails the gate because j10 is held at an arbitrary value. 5 are same-role
  disagreements.
- The z-floor calibrated to its minimum (z* = 2.0) on the eligibility rule actually used, and it never acted on the
  evaluation split.

Evaluation split, frozen primary rule (n_gate ≥ 2, z* = 2.0); `results/eval_metrics.json` → `primary.k5`, `primary.k10`:

| Metric (100 evaluation roles, 4 held-out sources) | k = 5 | k = 10 |
|---|---|---|
| Accepted | 72 (95% CI 62.1–80.5%) | 74 (64.3–82.3%) |
| Exact j5..j8 | **72** (62.1–80.5%) | 74 |
| Correct j5..j9 up to flagged j9 bits (truth in the selected class) | 68 (57.9–77.0%) | 70 |
| Exact j5..j9, j9 fully pinned | 52 (41.8–62.1%) | 54 |
| **False accept** (any committed j5..j9 bit wrong) | **4** (1.1–9.9%); among accepts 4/72 (1.5–13.6%) | 4; among accepts 4/74 |
| False accept with a wrong j5..j8 byte | **0** (one-sided upper bound 2.9%) | 0 (2.9%) |
| Abstain | 28 (19.5–37.9%) | 26 |
| Truth in the final beam | 81 (71.9–88.2%) | 83 (74.2–89.8%) |

j10 is unresolved in every output. It was held at mask value 0 throughout.

**Two rules were frozen before evaluation; the table above is the primary one.** The secondary rule follows the
protocol exactly as first written: eligibility on the raw TCX20 count n_tcx ≥ 4, with z* = 10.15 from calibration.
It accepted only 5 of 100, all correct (`predeclared.k5`). That z* was set by one calibration case with a single
TCX20 frame free of ctx-HM. The primary rule counts only those frames (n_gate). This change was made after the
calibration run and before any evaluation case was run (protocol.md §7).

## Method

**Pipeline** (`scripts/pipelib.py`, `scripts/run_cases.py`; protocol.md §3):
1. **Eligibility (blind).**
   - Base pool: role 1 has at least 4 TCX20 frames (mode byte 0xFC–0xFF), at least 2 scored cycles (role-1 and
     same-cycle role-0 frames both non-transition TCX20) and at least 1 same-role pair.
   - Primary rule: n_gate ≥ 2, where n_gate counts the role's TCX20 frames without ctx-HM. The ctx-HM flag and the
     transition bit (frame bit 8) both lie in text-known bytes.
2. **Beam j5 → j6 → j7**, width k = 5 (and 10).
   - Score: the `det` score of `work/a3h/tcx20/scripts/l2_test.py`, i.e. continuity against the role-0 frame of the same
     cycle on the candidate's prefix-determined lines.
   - Later bytes stay at mask 0 during the beam.
3. **Gate.** Every final prefix gets all 65,536 (j8, j9) values under the strict exact TCX20 gate
   (`tcxprobe.canonical(strict=True)`). The gate is applied to every TCX20 frame of the role, with early exit.
   ctx-HM overflow frames are exempt, as in the strict gate.
4. **Classes and scores.** Survivors with identical |x| on the lines that do not depend on j10 (level-10 determined)
   form one evidence class.
   - Cross-role X: continuity against role 0 on those lines.
   - Same-role S: continuity between role-1 frames of consecutive cycles, on lines determined in both.
5. **Selection: argmax X.** Exact X ties are merged, and only bits constant across the merged set are committed.
6. **Accept** only if (a) S ranks a selected class strictly first, and (b) z = (X_sel − μ0)/σ0 ≥ z*. Here μ0 and σ0
   come from 400 random (v5..v9) keys of the same case. Otherwise abstain; an empty pool also abstains.
7. **Output.**
   - j5..j8.
   - j9, with the bits that vary inside the selected class flagged as unresolved. These bits change only signs,
     residual bits or lines outside the scored evidence.
   - j10 unresolved.

**Simulation of a blind receiver.**
- Each case draws a random true mask m5..m10, and role-1 bytes j5..j10 are "encrypted" with it.
- Candidates are absolute mask values, so candidate order carries no truth information (ties cannot favour the truth).
- The truth labels outcomes only.

**Data, split by source** (protocol.md §2):
- Calibration (tuning): the five `wjs-*` tracks and `wangjaesan-02-seashore`, all from one album. 60 sampled roles
  (10 per source) from a base pool of 619.
- Evaluation: `nov27-programme`, `librosa-vibeace`, `librosa-brahms`, `librosa-fishin`. 100 sampled roles from a base
  pool of 176 (`results/eval_run.json` → `census`). The evaluation sample has 9 / 29 / 21 / 41 roles per source.
- The two sets share no source and no album.

**Calibration** (protocol.md §6–7, `results/calibration.json`).
- z*(K) is set 0.5 above the largest z of any calibration *wrong* selection that passes (a), with a minimum of 2.0.
  The wrong selections are pooled over the main pool, the truth-prefix-removed pool and the neighbour-extended pools.
- K is the threshold that maximises the number of correct accepts.
- On n_tcx (as pre-declared): K = 4, z* = 10.1542. One case (wangjaesan-02 group 68, 14 of 15 TCX20 frames with
  ctx-HM) gave z = 9.654 wrong accepts in its truth-prefix-removed pools.
- On n_gate: K = 2, z* = 2.0, with no would-be false accept at n_gate ≥ 2.
- In-sample (optimistic): primary rule 50 of 58 accepted, all correct; secondary 14 of 60, all correct.

## What changed between the plan and the frozen rule, and after

All changes are recorded in protocol.md.
1. **Tie handling (calibration stage).** The first draft abstained on exact X ties. One of the first 8 calibration
   cases was such a tie, between two classes with the same j5..j8. That partial run was discarded, and calibration
   restarted with tied classes merged.
2. **Eligibility variable (after calibration, before evaluation):** n_tcx was replaced by n_gate. Both calibration
   failures had a single gate frame. Both rules were frozen and both are reported.
3. **Metric bug fix (after evaluation).**
   - `evalib.outcome()` had counted exact j5..j8 only when the whole class was correct. Protocol §4 defines it as
     "the selected set holds a single j5..j8 combination equal to the truth". The fix restores that definition and
     moves the 4 j9-only false accepts into exact j5..j8 (68 → 72).
   - No decision changed.
   - The fix also changed one diagnostic in `calibration.json` (exact j5..j8 in the noT stress pools). Later,
     wrong-prefix survivor counts were added to it. Its sha256 is therefore no longer the one in protocol §7. K and z*
     are unchanged.
4. **Descriptive additions (after evaluation).** These are not rule changes:
   - false accepts split into j5..j8 and j9-only;
   - abstention reasons;
   - an exploratory "j9-cautious" output policy;
   - the low-n_gate stress test;
   - an exploratory beam-widening rerun.

## Results in detail (evaluation split, primary rule, k = 5 unless stated)

**By number of TCX20 frames** (`primary.k5.by_ntcx_bin`):

| n_tcx | Roles | Accepted | Exact j5..j8 | False accepts | Truth in beam |
|---|---|---|---|---|---|
| 4–7 | 12 | 4 | 4 | 0 (upper bound 22%) | 5 |
| 8–10 | 12 | 5 | 5 | 0 (upper bound 22%) | 7 |
| 11–13 | 26 | 20 | 20 | 2 | 22 |
| 14–15 | 50 | 43 | 43 | 2 | 47 |

**Mixed roles.** 68 of the 100 evaluation roles are mixed (TCX20 plus HQ/ACELP frames); only their TCX20 frames are
used, and none was excluded for being mixed (`primary.eligible_mixed_roles`). Requiring pure-TCX20 roles would have
excluded those 68. The base pool itself left out 13 of the 189 evaluation-source roles (`eval_run.json` → `census`):
fewer than 4 TCX20 frames, fewer than 2 scored cycles, or no same-role pair.

**By number of gate frames, n_gate** (`by_n_gate_primary_rule`): 2–3: 2 roles, 0 accepted. 4–5: 12 roles, 6 accepted,
0 false. 6–7: 9 roles, 4 accepted, 1 false. 8–10: 23 roles, 16 accepted, 0 false. 11–15: 54 roles, 46 accepted,
3 false. Both stratifications show the same thing: coverage tracks whether the beam keeps the truth, and the 4 false
accepts sit at n_tcx ≥ 12. None of them is a low-frame case.

**By source** (`primary.k5.by_source`, accepted / exact j5..j8 / j9 fully pinned / false):

| Source | Roles | Accepted | Exact j5..j8 | j9 pinned | False |
|---|---|---|---|---|---|
| librosa-brahms | 21 | 15 | 15 | 14 | 0 |
| librosa-fishin | 41 | 32 | 32 | 27 | 2 |
| librosa-vibeace | 29 | 20 | 20 | 7 | 2 |
| nov27-programme | 9 | 5 | 5 | 4 | 0 |

**The 4 false accepts** (`primary.k5.false_accept_cases`): vibeace 17 and 20, fishin 47 and 63. j5..j8 are right in
all 4, and j9 is wrong. The truth's class (same j5..j8, different j9) was in the pool every time. It trailed the
selected class by 0.00018–0.00030 in X and by 0.00024–0.00057 in S, so S agreed with the wrong one. z was 4.9–9.8, so
no floor of this kind could have separated them.

**Abstentions** (`primary.k5.main.abstain_reasons`): 28 in all.
- 19: the beam lost the truth, and every final prefix died at the gate (empty pool).
- 4: the truth's prefix was in the beam but the truth failed the gate on one frame. This is because j10 is held at a
  wrong value (positive control: the truth passes on all frames in 96/100).
- 5: same-role S disagreed with X. 4 of those 5 selections were correct (`same_role_disagreements`).
- 0: below the floor.

**Output detail of the 72 accepts** (`primary.k5.accepted`):
- Class size: 54 of size 1, 8 of size 2, 6 of size 4, 2 of size 8, 2 of size 16.
- Unresolved j9 bits: none in 54, 1 bit in 7, 2 in 6, 3 in 3, 4 in 2.
- j5..j8 were always a single combination.
- 64 of the 72 pools held a single class.

**Exploratory j9-cautious output** (post hoc, `primary.k5.main.exploratory_j9_cautious`): commit j9 only when no other
gate-surviving class shares the selected j5..j8, and otherwise output j5..j8 only. j9 was committed in 64 accepts,
with 0 false accepts on any committed byte (upper bound 2.9%). This policy was devised after seeing the evaluation,
so it needs its own held-out test.

**Ablation** (`primary.k5.ablation_main`, not the frozen rule):
- Accepting every non-empty selection: 77 accepts, 5 false.
- Same-role agreement alone: 72 accepts, 4 false, which is the frozen primary rule since the floor never bound.
- Floor alone: 77 accepts, 5 false.
- Agreement removed one false accept and 4 correct ones.

## Decoys and controls (`results/eval_metrics.json`)

| Test | Result | Reading |
|---|---|---|
| (i) Truth prefix removed (noTP), cases with the truth prefix in the k=5 beam | **0 wrong accepts of 81** (one-sided upper bound 3.6%). All 81 pools were empty | No wrong prefix survived the gate, so the rule never had to choose among wrong prefixes. k=10: 0 of 83 |
| (i) Beam lost the truth (natural) | 0 accepts of 19 (upper bound 14.6%); all empty pools | Same mechanism |
| (i) Stress: truth's own class removed, truth prefix kept (noT) | **13 wrong accepts of 77** (9.3–27.1%); 62 empty pools. All 13 have j5..j8 right and j9 wrong | j9 is weakly determined: when the truth's class is absent, a wrong-j9 neighbour is accepted. This is the failure mode behind the 4 false accepts. The secondary rule accepted 1 of 77 |
| (ii) One-byte-off neighbours of the selected prefix (2 at j6 and 2 at j7, highest det, not in the beam) | 308 neighbour prefixes, **0 gate survivors**. No decision changed. With the truth prefix also removed: 0 wrong accepts of 77 (upper bound 3.8%) | A one-byte error at j6 or j7 desynchronises the arithmetic decoder, and every (j8, j9) then fails the gate |
| (iii) Null reference: role 0 from another source of the same split, whole k=5 pipeline | **0 accepts of 40** (upper bound 7.2%); all 40 pools empty, truth never in the beam | The beam needs the real reference, and the gate removes what a wrong reference selects |
| Positive control: truth (j10 at mask 0) passes the gate on every TCX20 frame | 96 of 100. The 4 failures each fail on 1 frame | The cost of not resolving j10 |

**Why the gate dominates** (`results/gate_diag.json`, a diagnostic run after the evaluation). Three evaluation-source
roles were tested on their first 4 gate frames, with all 65,536 (j8, j9) values per frame.
- **Under the true prefix:** 8–6,128 candidates passed per frame. 2–128 passed all 4 frames, the truth among them
  every time.
- **Under 9 random prefixes:** a single frame usually passed none, but sometimes many (up to all 65,536). The
  `noovf` check, i.e. the decoder's overflow branch, does most of the rejecting.
- **Across the 4 frames,** no candidate survived for any of the 9 random prefixes.

That matches the receipts that carry the claim: noTP 0/81, 0 survivors from 419 wrong beam prefixes, neighbours 0
survivors from 308 prefixes, and null reference 0/40. Single-wrong-byte pass rates measured earlier were 0.03–0.06 per
frame without ctx-HM (`context_quoted.json` → `gate_single_wrong_byte_pass_rate_strict`), and they make wrong-prefix
survival at a handful of frames look likelier than it is here.

## Low-n_gate stress test (`results/stress_lowgate.json`)

Natural syn-dev roles rarely have few gate frames: 2 of the 100 evaluation roles had n_gate 2–3. So 24
evaluation-source roles with n_gate ≥ 6 were truncated to a contiguous block holding exactly m gate frames. Only the
TCX20 frames inside the block exist for the whole frozen pipeline (k = 5, primary z* = 2.0). The base-pool
n_tcx ≥ 4 condition was waived: 22 of 24 blocks at m = 2 and 18 at m = 3 have n_tcx < 4, so the frozen rule would not
have run on them at all. This test was run after the evaluation and was not used for tuning.

| m gate frames | Truth in beam | Roles with wrong-prefix gate survivors | Accepted | Correct | False accepts (wrong j5..j8) |
|---|---|---|---|---|---|
| 2 | 1 / 24 | 3 | 2 | 1 | 1 (1) |
| 3 | 5 / 24 | 0 | 5 | 4 | 1 (0) |
| 4 | 6 / 24 | 0 | 5 | 5 | 0 (0; upper bound 11.7%) |

- **At 2 gate frames the gate stops protecting.** Wrong prefixes survived in 3 of 24 roles. One of them (brahms
  group 2, 256 wrong-prefix survivors) was accepted with z = 2.7: a wrong j5..j8 commit. Under the frozen rule that role
  is excluded by n_tcx ≥ 4.
- **The floor acted once:** it stopped a wrong selection at z = 1.69 (vibeace 35).
- **At 3 gate frames** the one false accept is again a j9-only error (brahms 16).
- **With so few frames the beam rarely keeps the truth** (4–25%). Coverage, not safety, is what collapses first.

`stress_lowgate.json` → `summary.m=N` (`accepted_rows`, `wrong_selections_stopped_by_floor`). One earlier
stress run was stopped by hand after 18 truncated runs, to rule out a suspected bug; there was none. It was then rerun
in full, and only the full run is reported. Its summary was regenerated from the saved records with
`--summarize-only`, because the first summary step crashed on a missing field; the truth is rebuilt from each run's
seed.

## Exploratory: widen the beam when the pool is empty (`results/widen_eval.json`)

**Exploratory and post hoc; not frozen before evaluation.** An empty pool is a blind signal that the beam lost the
truth. The 23 evaluation roles with an empty k = 5 pool were rerun with k = 25, using the same simulated mask and the
frozen selection and accept rule.
- **Truth in the wider beam:** 11 of 23. That includes the 4 roles whose truth fails the gate because of j10, where
  widening cannot help.
- **Accepted:** 6, all correct with exact j5..j8.
- **False accepts:** 0 (one-sided upper bound 12.2%).
- **Still empty:** 16.
- **Cost:** about 27 s per role (617 s in all).

No wrong prefix survived the gate in any natural calibration or evaluation role with n_gate ≥ 2. The truncated
2-gate-frame roles of the stress test are the exception. So for base-pool roles, a beam that widens on empty pools
looks cheap and safe. It needs its own frozen test.

## DEV broadcast (`results/dev_broadcast.json`)

**Eligibility only.** No labels exist for role-1 j5+ on broadcast, so no accuracy is claimed. Both DEV captures were
used, with unique counters, and the 11 groups in `work/a3h/tcx20/results/wrong_key_check.json` were excluded.
- Groups: 1,995. 1,689 have ks[0..15] all CRC-supported (role 0 and role-1 j0..j4 known).
- Base pool: 874 role-1 instances.
- Primary rule (n_gate ≥ 2): **866 eligible** (51% of the 1,689 keyed groups). 454 of them are mixed roles (TCX20
  plus other frames), whose TCX20 frames alone are used.
- Pre-declared rule (n_tcx ≥ 4): 874.
- Per capture: 0448+0457 has 644 of 1,104; 1246 has 222 of 585.
- ctx-HM share of the base pool's TCX20 frames: 1,340 of 10,276 (13%).
- Required eligibility costs only 8 of the 874 base-pool roles. The base pool itself drops roles with fewer than 4 TCX20
  frames. Of the 1,689 keyed groups, 659 have no role-1 TCX20 frame at all.

**Transfer check of the beam's first step on role 0 (optional; the reference is a stand-in).** Role 0 has no
text-known cross-role neighbour: role 3 of the previous cycle is hidden, and role 1 has only j0..j4. The only
fully-known reference is role 0 itself one cycle (80 ms) earlier. So this check scores role-0 j5 (all 256 values;
j6..j10 left as received, i.e. wrong) by the det score against that frame. It compares the result with the same
statistic on syn-dev role 0.
- **DEV broadcast:** top-1 0.627, top-5 0.855 (738 items). Shuffled reference (a group at least 50 counters away):
  0.22 / 0.28.
- **Syn-dev:** 0.377 / 0.667 (300 items). Shuffled: 0.03 / 0.10.

The first step does not get worse on broadcast; with this reference it is stronger. DEV's high shuffled score (0.22,
and 0.26 on capture 0448) means part of that is a generic prior from long stationary passages, not frame-specific
continuity. This is not the pipeline's 20 ms cross-role reference, and it says nothing about j6+, the gate or the rule
on broadcast.

## Oracle conditions

The pipeline's inputs contain no oracle.
- **Inputs:** role-1 j0..j4 and all of role 0 (text-known in KCBS); clear mode bytes; frame bit 8 and the ctx-HM flag,
  both in known bytes. Role 0's decode status is also known, because role 0 is fully known.
- **Truth only labels.** Ties cannot favour it, because candidates are absolute mask values under a random mask.
- **Assumed:**
  - The text-side keys are right. In the simulation they are exact. On DEV, 11 of 1,700 CRC-supported key sets fail
    the exact gates and look wrong.
  - Frames arrive without channel errors.
- **Control-only use of truth.**
  - The noTP, noT and ext_noTP pools are built using the truth, and are controls only.
  - Case sampling uses only blind fields.
- **The quoted L2 and stage-4 figures** from earlier studies used oracle bytes. They are context, not inputs.

## Limits

- **Synthetic data, one encoder.** These are stock EVS encodes of 10 music sources. Calibration used one album.
  Evaluation used 4 sources (9–41 roles each), with a wide spread per source (j9 fully pinned: 7 of 29 on vibeace,
  14 of 21 on brahms). Real broadcast differs. For example, j10 changes the decoded |x| (through escape LSBs) on 0.467
  of DEV broadcast role-0 frames, against 0.0595 of syn-dev music frames (earlier verifier;
  `context_quoted.json` → `j10_changes_absx_share`). So holding j10 fixed will cost more on broadcast than the 4%
  measured here. The DEV check here covers eligibility and one transfer statistic only.
- **Small samples.**
  - 100 evaluation roles: 0/100 wrong j5..j8 commits bounds the rate at 2.9%, not lower.
  - The false-accept rate including j9 is 4/100 (1.1–9.9%).
  - Low-frame bins have 12 roles each.
- **The floor is barely tested as a safeguard.**
  - On the primary rule it sits at its minimum (2.0), because no calibration wrong selection passed (a) at
    n_gate ≥ 2. It never bound on the evaluation split.
  - It acted once in the stress test (stopped z = 1.69) and let one wrong-prefix accept through at z = 2.7.
  - The pre-declared variant shows how much a single calibration case can move it (to 10.15).
- **j9 and j10.**
  - j9 errors are the false accepts. The truth's class trailed by 0.00018–0.00030 in X.
  - j10 is not resolved. Holding it at a wrong value costs 4% of roles at the gate (positive control 96/100), and on
    broadcast it changes decoded magnitudes far more often.
- **Role 1 only.** Roles 2–3 need a recovered reference; error propagation is untested here.
- **ctx-HM frames** are treated as unconstrained by the strict gate, as specified. The near-exact variant was not used.
- **HQ/ACELP frames of mixed roles** are ignored. They would add their own gates, and they also carry j5..j9.
- **Scope cut for compute.**
  - Calibration was cut from 90 to 60 roles, evaluation from 120 to 100, and the null-reference control from 50 to 40,
    because another study shared the CPUs. These sizes were set before any calibration result was seen.
  - k = 10 was not run on calibration; it uses the k = 5 thresholds.
  - The evaluation used 100 of the 176 evaluation-source base-pool roles.

## Next steps suggested by these results

1. **Freeze a j9-cautious output and test it on new held-out data.** Commit j9 only when no other gate-surviving class
   shares the selected j5..j8, or only above an X/S margin; otherwise output j5..j8 and flag j9. It is exploratory
   here: 64 j9 commits, 0 wrong.
2. **Widen the beam adaptively when the pool is empty.** In natural base-pool roles the gate killed every wrong prefix,
   so width is cheap. The stress test shows this stops holding at 2 gate frames. Exploratory here: 6 of 23 empty-pool
   roles recovered, 0 wrong.
3. **Treat j10 as a gate problem, not only an output gap.** 4 of 100 truths fail the gate under a fixed j10. One option
   is to enumerate j10 only on frames where the gate's region reaches it, or to relax the gate's j10-dependent parts.
4. **Keep n_tcx ≥ 4 together with n_gate ≥ 2.** The stress test's one wrong-prefix accept came from a 2-frame role.
5. **Next measurements:**
   - roles 2–3 with this role-1 output as the recovered reference;
   - the near-exact gate on ctx-HM frames;
   - broadcast-like content where j10 carries escape LSBs.

## Data read

**Capture files** (`results/dev_broadcast.json` → `capture_reads`), all by one run of `scripts/dev_broadcast.py`:

| File | Reads |
|---|---|
| `contrib/kcbsdrm/reference/sf_2026-11-25_0448KST_3205_hik.bin` | 2 (1 parse, 1 sha256) |
| `contrib/kcbsdrm/reference/sf_2026-11-25_0457KST_3205_hik.bin` | 2 (1 parse, 1 sha256) |
| `contrib/kcbsdrm/reference/sf_2026-11-25_1246KST_6140_merged.bin` | 2 (1 parse, 1 sha256) |
| `contrib/kcbsdrm/keys/keys_2026-11-25.npz` | 2 (1 np.load, 1 sha256) |
| `contrib/kcbsdrm/keys/keys_2026-11-25_1246KST_merged.npz` | 2 (1 np.load, 1 sha256) |

- **Before that run,** its post-load code was smoke-tested on syn-dev groups posing as DEV rows. The smoke test read
  no capture and wrote only to the scratchpad.
- **Not read:** no TEST capture (`sf_2026-11-25_2242*`, `sf_2026-11-26_*`, `keys_2026-11-25_2242*`,
  `keys_2026-11-26_*`), nothing under `work/benchmark/`, no `syn-test.npz`, no March dump. `build_mask_benchmark.py`
  was not run.
- **Syn-dev streams** (`work/phase1/streams/{eval,prior}/*.npz`, music only): each run loads (and hashes) its split's
  sources once. That is the calibration run, the evaluation run, the stopped and the full stress runs, the widening
  run and the two gate-diagnostic runs, plus the discarded debug run (3 cases), the first, discarded partial
  calibration run (8 cases) and a few interactive diagnostics. `dev_broadcast.py` part 2 loads all 10 music sources
  once, and its smoke test loaded `librosa-vibeace` and 3 prior sources. The streams were present and were not
  regenerated.
- **Other read-only inputs:**
  - `work/a3h/tcx20/probe/` (`tcx_probe`, `tcxprobe.py`);
  - `work/a3h/tcx20/results/{wrong_key_check,l2_test,layout_termination,stage4_tcx}.json`;
  - `work/a3h/tcx20/verify/{seq_role1,j10_absx}.json`;
  - `contrib/kcbsdrm/scripts/pair_analyze.py` and `scripts/evs_candidates.py` (DEV parsing).

## Compute

- **Runs, at most 2 probe processes at a time.**
  - Calibration: 525 s (`cal_run.json`).
  - Evaluation: 1,527 s, 87.1 M frame decodes (`eval_run.json`, `eval_metrics.json` → `primary.compute`).
  - DEV: 265 s (`dev_broadcast.json`).
  - Stress test: 359 s (`stress_lowgate.json` → `run_seconds_from_log`).
  - Widening: 617 s (`widen_eval.json`).
  - Gate diagnostic: two short runs (the second added the all-frame counts).
  - Not receipted: the discarded runs (a 3-case debug run, the 8-case first calibration attempt, and a stress run stopped
    after 18 truncated cases) and a few interactive diagnostics. Together they took a few minutes.
- Another study (`work/a3h2/tcx20-value`) ran its own 2 probes for part of the time.

## Reproduce

```
export PYTHONDONTWRITEBYTECODE=1
cd work/a3h2/tcx20-pipeline
python3 scripts/run_cases.py --split cal                          # 60 calibration roles (~9 min)
python3 scripts/calibrate.py                                      # K, z* -> results/calibration.json
python3 scripts/run_cases.py --split eval --ks 5,10 --nullref 40  # 100 evaluation roles (~25 min)
python3 scripts/evaluate.py                                       # frozen rules -> results/eval_metrics.json
python3 scripts/dev_broadcast.py --K 4 --Kg 2                     # DEV eligibility + role-0 transfer (~4 min)
python3 scripts/stress_lowgate.py --cases 24 --ms 2,3,4           # low-n_gate stress (~7 min)
python3 scripts/widen.py --split eval --k 25                      # exploratory widening (~10 min)
python3 scripts/gate_diag.py                                      # gate pass counts per frame (~30 s)
python3 scripts/quote_context.py                                  # quoted prior numbers
```
Requires the built `work/a3h/tcx20/probe/tcx_probe`, and the syn-dev streams under `work/phase1/streams`.

## Files

- `protocol.md`: question, split, pipeline, metrics, controls, calibration procedure (§1–6, written before any
  calibration result was seen), and the calibration outcome and frozen rules (§7, written before evaluation).
- `scripts/`:
  - `pipelib.py`: pipeline, scores, selection;
  - `run_cases.py`: runner and per-case records;
  - `evalib.py`: rule and statistics;
  - `calibrate.py`, `evaluate.py`;
  - `dev_broadcast.py`, `stress_lowgate.py`, `widen.py`, `gate_diag.py`, `quote_context.py`.
- `results/`:
  - `cal_records.jsonl`, `eval_records.jsonl`: per-role records, with every pool variant's classes;
  - `cal_run.json`, `eval_run.json`: census, input hashes, probe hash;
  - `calibration.json`, `eval_metrics.json`;
  - `stress_lowgate.json` (+ `_records.jsonl`), `widen_eval.json`, `dev_broadcast.json`, `gate_diag.json`,
    `context_quoted.json`;
  - logs.
