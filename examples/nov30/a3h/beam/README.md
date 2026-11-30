# A3.H: blind pure-HQ pipeline on labelled synthetic roles (plan step 2)

> **Verified 2026-11-30, verdict: partly.** Corrections are in [`verify/report.md`](verify/report.md).
>
> - The smaller-beam "exact sub-simulation" rows (P1 = 1, P1 = 16) are not exact. Real P1 = 1 reruns disagree with them in 4/4 condition-A roles, and in those reruns the truth still never survives to j7.
> - Condition A uses an oracle previous role, so "blind" in the headline means blind only in the hidden role.
> - The 0 wrong accepts in 24 decisions is not a false-accept rate. 7 decisions could not accept anything. Only 8 had a non-empty pool without the truth, and in those a rule with no truth signal would expect 0.3 wrong accepts (P(0) about 0.72). The 4 condition-A null runs left no gate survivor, so they tested the gate, not the accept rule.
> - The random-pick baseline is 1/39 to 1/3,655 in pools that held the truth and a competitor. The 1/16 pool (case 234, blind) did not hold the truth.
> - "The best siblings beat the truth by 0.003–0.013 in cosine" has no receipt: `tune_stage2.json` stores sibling ranks only.
> - The 9-or-more-LR-frames split was chosen after the fact (Fisher p of about 0.07).

Study directory: `work/a3h/beam/` (untracked; nothing committed, no tracked file edited). Date 2026-11-30, repo HEAD
`75d6fe1e`. Every number below comes from a JSON file in `results/`. `results/summary.json` collects them
(`python3 summarize.py`).

## Question

Can a pipeline with no GSC frames and no oracle prefix recover whole HQ roles (LR-MDCT, 0xF8)? At what rates of exact
recovery, false accepts and abstentions? Which stage loses the truth most often, and what must change before a freeze?

## Answer

**Not yet.** In the only fixed-protocol end-to-end test, 8 role-3 roles with an oracle previous role, the blind
pipeline recovered 0 roles, accepted nothing wrong and abstained 8 times. Condition B is the realistic deployment
case: role 1, j0..j4 from the text, role 0 as reference, no oracle.
- Two roles ran end to end. One abstained.
- One was recovered exactly up to its 2 fine-gain bits: case 267, 7 LR frames, margins 0.004 (prev) and 0.006 (self).
  That case and its K = 2 were chosen after seeing that Stage 2 had put the truth at rank 2. It shows the back half
  can accept the truth blindly; it is not an unbiased rate.
- Over the 9 condition-B roles that ran Stage 2, the truth reached the top 2 in 2. So the exact-role rate of this
  design at K = 2 is at most 2/9 there.
- The null control (wrong reference) accepted nothing in 5 runs.
- **Across all 24 accept/abstain decisions that were made, nothing wrong was accepted.** That is 10 blind runs, 5 null
  runs and 9 extra label-side decisions with the true prefix added.

1. **The stage that loses the truth most often is Stage 2**, the byte-wise beam over j4..j7 scored on exact
   prefix-determined bins.
   - **Condition A:** it lost the truth in **9 of the 9** roles that reached it (role 3: 5, role 2: 4; 6 of the 9 at
     the first step, j4).
   - **Condition B:** it kept the truth inside the 256-wide beam in 8 of 9 roles but ranked it 2nd to 113th (top 4 in
     2 of 9, never strictly first).
   - **The cause is structural.** The bands that carry continuity, the high-allocation low bands, are decoded last.
     They become prefix-determined only near the end of the TCQ block, after p27–p30.
   - **Tuning roles:** on 30 separate roles, the true byte was the best of its 256 siblings in 8 of 120 steps
     (j4..j7). At j8/j9 its rank was close to random (median 82–85 of 256).
2. **Stage 1** (envelope beam, width 256) kept the truth in the beam in 34 of 36 condition-A roles. It ranked it in the
   top 32 (what Stage 2 receives) in only 29 of 36, and first in 13 of 36. Hard and soft fill validity gave identical
   ranks in 36 of 36, so validity is not the problem. The envelope MAD ranking at p9 is.
3. **Stage 4 works once it has the true prefix and the role has about 9 or more LR frames.** This was a label-side
   diagnostic: the true j0..j7 was added to the wrong top-K prefixes.
   - **Overall:** the truth was then selected and accepted in 6 of 10 pools, with no wrong accept.
   - **By LR frames:** 4 of 4 with ≥ 9 LR frames, 2 of 6 with 5–7.
   - **Within its own prefix,** the truth ranked first on cross-role continuity in 10 of 10.
   - **With 5–7 LR frames,** the hard gate leaves 100–850 wrong survivors per role-3 prefix (2^16) and about 1,300 per
     role-1 prefix (2^22). The pipeline then usually abstains, because same-role continuity does not confirm the
     selection.
4. **Cost.**
   - **Roles 1 and 2:** j10 has to be enumerated together with (j8, j9). That is 2^22 candidates, about 220 s per
     prefix with 2 processes.
   - **When one LR frame's TCQ block ends at bit 256:** 2^24, roughly 15 minutes per prefix. One such case was
     stopped.
   - **Role 3** (j10 clear): about 5 s per prefix.

**Decision: a blind pure-HQ A3.H is not viable as specified.**
- **What works:** the back half (canonical termination as the only hard gate, prev to select, self to accept) behaved
  safely. It recovers roles once the prefix is right.
- **What is missing:** a way to find j4..j7 without an oracle.
- **Before a freeze:**
  - replace Stage 2;
  - hand Stage 4 the top tie group rather than the top-K ranks (that group held the truth in 4 of 9 condition-B roles);
  - restrict eligibility to roles with ≥ 9 LR frames (known blind from the clear mode bytes);
  - make the role-1/2 enumeration cheaper;
  - fix the Stage-1 ranking.

## Setup

**Cases.** Built by `select_cases.py` into `results/cases.npz` and `cases.json`.
- **Source streams:** the 10 syn-dev music encodes in `work/phase1/streams/{eval,prior}`, made with stock EVS_cod at
  13.2 kbps SWB by `examples/nov30/common/prepare_streams.py`. They are tiled into 60-frame groups.
- **What a case is:** a (group, role r) pair with at least 5 *scored* cycles. In a scored cycle, the role-r frame is a
  stationary 0xF8 LR frame and the same-cycle role r−1 frame is LR and not transient. **No GSC requirement.** This is
  the rule of `handoff-check/synthetic/select_groups.py`, extended to role 1.
- **Count:** 316 cases (104 role 1, 105 role 2, 107 role 3) in 131 groups.
- **Masks:** one random 43-byte mask per group (seed 3301, mask[3,10] = 0). The role-2/3 cases are the same
  group/role pairs as in `handoff-check/synthetic/results/groups.npz`, with new masks.
- **Order:** `pick.py` orders each role's cases round-robin over the sources (seeded). The runs below take the first
  picks of each role. The Stage-2 tuning uses picks 30–39, which do not overlap.

**Conditions and oracle hygiene.**

| | Target | Hidden bytes searched | Reference | Oracle information |
|---|---|---|---|---|
| A | role 3 (8 end-to-end runs); role 2 (4, Stages 1–2 only); 36 roles for Stage 1 alone | role 3: j0..j9; role 2: j0..j10 | true role r−1 of the same group: in-stream pulses and exact envelope | **ORACLE: the true previous role.** In deployment, role r−1 would have to be recovered first. Candidate decodes use the decoder context left by the true predecessor frame. That is part of the same oracle, and it moves only SPT-shortened bands |
| B | role 1 | j5..j10 | role 0, decoded LIGHT from reset from its plaintext | **None beyond the broadcast.** The text side channel gives the role-0 key and role-1 j0..j4 |
| null | as A or B | as A or B | role r−1 of **another group from another source**, chosen to share the most scored cycles | Reset decoder context |

The true mask is used only to score outcomes and to report truth ranks. Everything else is derived blind:
- scored frames, self pairs and the LR frame set come from the mode byte, which is clear;
- the class bit (HQ_NORMAL or TRANSIENT) is the MSB of the candidate j0.

Two label-side items are marked wherever they appear:
- **"with truth prefix"**: Stage 4 is also run on the true j0..j7 when Stage 2 did not deliver it;
- **the choice of case 267 and its K = 2** (see Answer).

## The pipeline as built (`pipeline.py`)

1. **Stage 1 (condition A only): envelope bytes j0..j3.**
   - Beam over p0 → p3 → p6 → p9, width B1 = 256. Envelopes come from the exact decoder
     `role0-labelled/libenvdec.so`.
   - Each prefix is scored under the four handoff fill patterns. The score is the minimum over the patterns of: MAD
     between the candidate's envelope and the reference's exact envelope over paired cycles, plus 1 × the fraction of
     the role's decoded 0xF8 frames whose energies fall in the BER range. Fill validity is therefore a **soft
     penalty**.
   - A prefix must leave at least half of the paired frames HQ_NORMAL.
   - The top P1 = 32 prefixes go to Stage 2.
2. **Stage 2: byte-wise beam j4 → j5 → j6 → j7.** In condition B it runs j5 → j7 from the known j0..j4.
   - **Score:** the mean, over the candidate's scored frames, of the masked cosine between smooth3(|pulses_raw| ·
     det) and smooth3(|P_ref|), both restricted to det.
   - **det:** the **exact** prefix-determined bins, i.e. band horizon ≤ 8 + 24(t+1). `a3hlib.det_bins` is a
     vectorised `pulse.determined_bins`; it matched the original on 4,026 records at 8 horizons
     (`det_bins_check.json`).
   - **Ties:** broken by the Stage-1 score, then by a seeded per-candidate hash.
   - **Beam:** top B2 = 256 per step.
   - Scores are per candidate, so every smaller beam (P1', B2') is an exact sub-simulation of the stored run.
3. **Stage 4.**
   - **Input:** the top-K Stage-2 prefixes. K = 4 for role 3; K = 1 or 2 for role 1, because of cost.
   - **Enumeration, exhaustive over the late bytes:**
     - Role 3: all 2^16 (j8, j9).
     - Roles 1/2: all (j8, j9) × every value of the j10 bits that lie before the role's largest TCQ block end. That is
       usually 6 bits, giving 2^22. The remaining bits of j10 are fine-gain bits and are reported unresolved.
   - **The only hard gate** is `canonical_termination` on every LR frame (modes 0xF8–0xFB), applied frame by frame
     with early rejection.
   - Survivors are merged into classes of identical final pulses.
   - **Select** the class with the highest *prev*: mean smooth3 cosine to the reference's same-cycle frame.
   - **Accept** only if the same class also has the strictly highest *self*: mean smooth3 cosine between
     consecutive-cycle stationary 0xF8 frames of the role.
   - **Abstain** otherwise, and also when there is no survivor or no self pair.

**Outcomes.** Each case ends as one of three outcomes:
- **exact:** the accepted class equals the truth on every enumerated bit, i.e. exact up to fine-gain bits;
- **wrong_accept**;
- **abstain**.

Each case also records the stage where the truth was lost.

**Deviations from the task text.**
- **Stage-2 formula.** The task does not give one, so I used the masked cosine. A coverage-weighted variant (cosine
  against the full reference) was no better on the tuning roles (`tune_stage2.json`).
- **Role-1/2 Stage 4.** The first pilot (`results/pilot/`) avoided the 2^22 enumeration by pre-ranking (j8, j9) on
  determined bins at bit 248. The tuning then showed that ranking is close to random at j8/j9, so I dropped it for the
  exhaustive 2^22.
- **K for role 1** is 1 or 2 rather than 2–4, again for cost.

## Results

### End-to-end outcomes

| | roles | exact | wrong accept | abstain | coverage | false-accept rate | with truth prefix (label-side): exact / wrong / abstain |
|---|---|---|---|---|---|---|---|
| A, role 3, K = 4, fixed protocol (`e2e_A.jsonl`) | 8 | 0 | 0 | 8 | 0/8 | 0/0 | 4 / 0 / 4 |
| B, role 1, K = 1, case 147, chosen for its 10 LR frames, a blind criterion (`e2e_B.jsonl`) | 1 | 0 | 0 | 1 | 0/1 | 0/0 | 1 / 0 / 0 |
| B, role 1, K = 2, case 267, **chosen after seeing its Stage-2 rank** (`e2e_B_k2.jsonl`) | 1 | 1 | 0 | 0 | 1/1 | 0/1 | (truth prefix already in the top 2) |
| null A, role 3, K = 4 (`e2e_A_null.jsonl`) | 4 | 0 | 0 | 4 | 0/4 | 0/0 | – |
| null B, role 1, K = 1, case 147 (`e2e_B_null.jsonl`) | 1 | 0 | 0 | 1 | 0/1 | 0/0 | – |

**Baselines.**
- A random choice among the gate survivors would pick the truth with probability 1/(number of classes), which is
  between 1/16 and 1/3,655 here.
- A random Stage-2 score would put the truth in the top 4 of a 65,536-candidate step with probability about
  6 × 10^-5.

### Where the truth is lost

| | Stage 1 (out of the 256 beam) | Stage 1 → 2 (rank > 32) | Stage 2 | Stage 2 → 4 (rank > K) | Stage-4 gate | reached the decision |
|---|---|---|---|---|---|---|
| A, role 3 (8) | 0 | 3 (ranks 38, 58, 58) | 5 (j4: 3, j5: 2) | – | 0 | 0 |
| A, role 2 (4, Stages 1–2 only) | 0 | 0 (ranks 1, 1, 8, 13) | 4 (j4: 3, j6: 1) | – | – | – |
| B, role 1 (9 Stage-2 runs) | – | – | 1 (j7) | final ranks 2, 2, 5, 13, 19, 36, 74, 113; Stage 4 ran for 147 (K = 1: lost) and 267 (K = 2: reached) | 0 | 1 (267) |

The truth passed the gate every time Stage 4 saw it (10 of 10 runs). The true mask also passed canonical termination
on every LR frame in all 51 case rows (`label.truth_canon_all`). Both are as expected from the 11,158/11,158 positive
control.

### Stage 1 (36 condition-A roles: 8 + 4 + 24 Stage-1-only; `summary.json` → `condition_A_stage1_all`)

| | value |
|---|---|
| truth survives the B1 = 256 beam (all four steps) | 34/36 (B = 128: 34/36; B = 64: 32/36) |
| truth final rank 1 / ≤ 4 / ≤ 16 / ≤ 32 | 13 / 17 / 26 / 29 of 36 (median rank 8) |
| hard fill validity instead of the soft penalty (`stage1_sweep.json`) | identical final rank in 36/36 |
| median time | 4.1 s per role (1 process) |

The losses come from the ranking at p9: a wrong (p6, p9) gives a lower envelope MAD than the truth. On real role-0
data, the role0-labelled study found rank 1 in 36/48 at B = 256. These synthetic roles 2/3 against role r−1 are
harder.

### Stage 2

**Survival per step**, from nested sub-simulations of the main run (`summary.json` → `stage2.sim`). P is the number of
Stage-1 prefixes admitted; B is the beam width.

| condition | P, B | survives j4 / j5 / j6 / j7 |
|---|---|---|
| A, role 3 (of 8) | 32, 256 (the run) | 2 / 0 / 0 / 0 |
| | 1, 256 | 3 / 1 / 0 / 0 |
| | 32, 64 | 1 / 0 / 0 / 0 |
| A, role 2 (of 4) | 32, 256 (the run) | 1 / 1 / 0 / 0 |
| | 16, 256 | 3 / 1 / 0 / 0 |
| B, role 1 (of 9) | 1, 256 (the run) | – / 9 / 9 / 8 |
| | 1, 128 | – / 9 / 8 / 7 |
| | 1, 64 | – / 6 / 4 / 3 |
| | 1, 16 | – / 5 / 2 / 1 |

**Ties.** In condition B the truth's final rank among the 256 is 2, 2, 5, 13, 19, 36, 74 and 113 (lost once). But in
**4 of 9 roles it ties for first** (`condition_B_stage2.tie_groups`; tie-group sizes 2, 4, 30 and 41).
- The tied candidates differ only in j7 bits (sometimes j6 bits) that no band finished by bit 200 has consumed.
- A cut at rank K therefore picks members of the tie group arbitrarily.
- Case 147's truth was in a 41-way tie for first and ranked 36th by the hash tie-break.

**Why the beam is weak.** These are the 30 tuning roles (`tune_stage2.json`), disjoint from the runs above, each scored
with its true parent. The table gives the rank of the true byte among its 256 siblings; ties count against the truth.

| step | j4 | j5 | j6 | j7 | j8 | j9 |
|---|---|---|---|---|---|---|
| first unknown bit | 128 | 152 | 176 | 200 | 224 | 248 |
| top-1 (of 30) | 3 | 5 | 0 | 0 | 0 | 0 |
| top-16 | 14 | 13 | 17 | 11 | 3 | 1 |
| median rank | 18 | 20.5 | 9 | 29 | 82.5 | 85 |

Random ranking would give a median of 128.5, so j4..j7 carry some signal. But the truth is rarely the best sibling.
- The bands that become determined at each step are low-allocation bands with few pulses.
- The best siblings beat the truth by 0.003–0.013 in cosine.
- At j8/j9, the bands that depend on the byte finish only at the end of the block, after p30. Exact determined bins
  carry almost no information there.

### Stage 4 (with the gate)

**Wrong-prefix load:** distinct gate survivors per wrong prefix, by the role's LR frame count.

| role, enumeration | 5 LR | 7 LR | 9 LR | 10 LR | 15 LR |
|---|---|---|---|---|---|
| role 3, 2^16 | 476–847 | 105–115 | 3–27 | – | 0 |
| role 1, 2^22 | – | 1,265 | – | 125 (127 in the null) | – |

**The truth prefix in competition.** For the role-3 rows and case 147, the true j0..j7 was added to the top-K wrong
prefixes (label-side diagnostic). In case 267 it was already in the top 2.

| case | role | LR frames | classes in pool | truth prev rank (own prefix / pool) | truth self rank (pool) | outcome |
|---|---|---|---|---|---|---|
| 262 | 3 | 5 | 3,148 | 1 / 29 | 187 | abstain |
| 308 | 3 | 5 | 2,831 | 1 / 1 | no self pair | abstain |
| 79 | 3 | 5 | 3,655 | 1 / 1 | 1 | **exact** (margins: prev 0.020, self 0.010) |
| 108 | 3 | 5 | 2,448 | 1 / 1 | 1,209 | abstain |
| 134 | 3 | 7 | 570 | 1 / 1 | 10 | abstain |
| 267 (blind) | 1 | 7 | 2,594 | 1 / 1 | 1 | **exact** (0.004, 0.006) |
| 93 | 3 | 9 | 99 | 1 / 1 | 1 | **exact** (0.055, 0.019) |
| 234 | 3 | 9 | 39 | 1 / 1 | 1 | **exact** (0.081, 0.045) |
| 147 | 1 | 10 | 260 | 1 / 1 | 1 | **exact** (0.048, 0.016) |
| 5 | 3 | 15 | 1 | 1 / 1 | 1 | **exact** (sole survivor; the 4 wrong prefixes left 0) |

This is the plan's missing "Stage 4 on decoy prefixes" test.
- Wrong-prefix completions beat the truth on *prev* in 1 of 10 pools (case 262, where the truth ranked 29th). *Self*
  vetoed that selection, so the result was an abstention, not a wrong accept.
- In every abstention with the truth present, either self ranked a different class first, or there was no self pair.

### Null control (wrong reference)

- **Condition A, 4 roles** (5, 5, 9 and 15 LR frames): **0 accepts.**
  - With a mismatched envelope reference, Stage 1 lost the truth in all 4, as expected.
  - Every completion of every top-4 prefix then failed the gate: 0 survivors in 4/4.
  - The wrong envelopes moved TCQ block ends to 256–259, or produced frames that cannot terminate canonically. So the
    gate can reject whole wrong-envelope prefixes.
- **Condition B, case 147 with role 0 from another group:** **0 accepts.** The selected class had prev 0.695 (the
  true-reference values are about 0.86) and self did not confirm it (margin −0.024).

### Compute

About 5,350 s (89 min) in all (`summary.json` → `compute_accounting_seconds`). Pipeline runs with receipts account for
4,113 s. The rest:

| item | seconds |
|---|---|
| Stage-2 tuning | 39 |
| Stage-1 sweep (1 process) | 186 |
| pilots (estimate) | about 257 |
| stopped case 86 (estimate) | about 684 |
| small checks (estimate) | about 70 |

Per role:

| stage | time |
|---|---|
| Stage 1 (1 process) | 3–10 s |
| Stage 2, condition A (4 steps) | 80–220 s |
| Stage 2, condition B (3 steps) | 50–70 s |
| Stage 4, role-3 prefix | about 5 s |
| Stage 4, role-1 prefix (2^22) | about 220 s |

## Limits

- **Small samples.** There were 8 fixed-protocol role-3 runs, 2 role-1 runs and 5 null runs. The rates above are
  counts. The safety statement is "0 wrong accepts in 24 decisions", not a measured false-accept rate.
- **Biased role-1 sample.** Case 267 and its K = 2 were chosen after seeing its Stage-2 rank, and case 147 was chosen
  by LR frame count. Stage 4 was not run on the other 7 condition-B roles, so their outcomes, including any wrong
  accepts, are unknown. With K = 2, Stage 2 delivered the truth in 2 of 9 (267 and 312). Case 312 has 5 LR frames and
  was not run.
- **Synthetic and idealised data.** The streams are contiguous stock-encoder encodes of 10 music sources, cut at
  arbitrary group boundaries. Condition A gives Stages 1–2 the true previous role. The chained case, where role 2 is
  scored against a recovered role 1, is at least as hard.
- **Dropped for compute:**
  - case 86 (role 1, 9 LR frames): one frame's TCQ block ends at bit 256, which means 2^24 per prefix. I stopped it
    after about 11 minutes and it wrote no row;
  - Stage 4 for role 2;
  - K > 2 for role 1;
  - more null runs;
  - Stage 2 on more roles.
- **"Exact" is exact on every enumerated bit.** For role 1, the 2 fine-gain bits of j10 after the last TCQ block end
  stay unresolved, as in the handoff review.
- **Bookkeeping issues, none of which changes a result:**
  - `final2_score` in `results/cases/*.npz` holds the scores of every last-step candidate, not of the final beam.
    `summarize.py` reads the per-step stores instead.
  - The Stage-2-only runs (`e2e_*_s2.jsonl`) ran with K = 0, so their `outcome` field is not a pipeline outcome and is
    ignored.
  - Case 267 appears in both `e2e_B_s2.jsonl` and `e2e_B_k2.jsonl`. Its Stage-2 result is identical in both and is
    counted once.

## Recommendations (what must change before a freeze)

1. **Replace Stage 2. This is the blocker.** Byte-wise ranking on exact determined bins cannot see the bands that carry
   continuity. Options to test, cheapest first:
   - **Tie-aware handoff.** Send Stage 4 the whole top tie group, not the top K. That group held the truth in 4 of 9
     condition-B roles. But groups reach 41 prefixes, too many at 220 s each without item 4.
   - **Deferred scoring.** Score byte j only once its bits have been consumed: a 2-byte window with a beam much wider
     than 256.
   - **Extra Stage-2 evidence.** Add same-role continuity on determined bins and the envelope MAD to the score. If self
     is used here, a different statistic is needed for acceptance.
   - **GSC evidence**, where it exists: the demonstrated pipeline.
2. **Eligibility.** Attempt only roles with ≥ 9 LR frames; the count is known blind from the clear mode bytes. Below
   that the gate leaves hundreds to over a thousand survivors per wrong prefix, and acceptance becomes rare: 2 of 6
   pools at 5–7 frames, against 4 of 4 at ≥ 9. This shrinks the census's 26% pure-HQ reach; measure by how much.
3. **Keep Stage 4 as specified:** canonical termination as the only hard gate, prev to select, self to accept. It made
   no wrong accept here, including against wrong-prefix completions (10 pools) and in the null.
4. **Make the role-1/2 enumeration cheap.** A probe variant that checkpoints the TCQ arithmetic decoder at bit 200 and
   resumes for each late-byte candidate would remove most of the per-candidate work. Today each role-1 prefix costs
   about 220 s at 2^22, or roughly 15 minutes at 2^24.
5. **Fix the Stage-1 ranking** before trusting P1 = 32: the cut loses 7 of 36. Validity is not the cause (hard and soft
   give identical ranks). The p6/p9 MAD ranking is.
6. **Then score the frozen version** on a sealed synthetic set from new music, with enough decisions to bound the
   false-accept rate. For example, about 300 decisions with 0 wrong accepts gives a 95% upper bound near 1%.

## Commands

```
python3 work/a3h/beam/select_cases.py                     # cases.npz, cases.json (2 s)
python3 work/a3h/beam/pick.py                             # picked.json
python3 work/a3h/beam/tune_stage2.py --n 10               # tune_stage2.json (40 s, tuning roles)
bash    work/a3h/beam/run_all.sh                          # sequential batches, 2 probe processes each:
#   pipeline.py --cond A --ids 262,308,79,108,134,93,5,234 --K 4 --truth-prefix      -> e2e_A.jsonl
#   pipeline.py --cond B --ids 18,312,66,75,106,267,124,235 --K 0 --tag _s2          -> e2e_B_s2.jsonl (Stage 2 only)
#   pipeline.py --cond A --ids 120,69,230,313 --K 0 --tag _s2                        -> e2e_A_s2.jsonl (Stages 1-2)
#   pipeline.py --cond A --ids <24 ids, see run_all.sh> --stage1-only                -> e2e_A_s1.jsonl
#   pipeline.py --cond A --ids 262,79,93,5 --K 4 --null                              -> e2e_A_null.jsonl
#   pipeline.py --cond B --ids 147,86 --K 1 --truth-prefix                           -> e2e_B.jsonl (86 stopped by hand)
#   pipeline.py --cond B --ids 147 --K 1 --null                                      -> e2e_B_null.jsonl
python3 work/a3h/beam/pipeline.py --cond B --ids 267 --K 2 --tag _k2                # e2e_B_k2.jsonl
python3 work/a3h/beam/stage1_sweep.py                     # stage1_sweep.json
python3 work/a3h/beam/det_bins_check.py                   # det_bins_check.json
python3 work/a3h/beam/summarize.py                        # summary.json
```

Other files:
- `results/logs/`: run logs.
- `results/cases/`: per-case Stage-2 stores (`*_case<id>.npz`) and Stage-4 survivors with prev/self
  (`*_s4.npz`).
- `results/pilot/`: the superseded first pilots, which used the dropped 4a shortcut.

## Inputs (SHA-256)

| input | SHA-256 |
|---|---|
| `work/handoff-check/synthetic/probe_term/hq_pulse_probe_term` | `1a7563c8b809cfba3f36202146d3a73d619cb820dcf797929e92934bf42f0864` |
| `work/handoff-check/probe/pulse.py` | `87e46c279be305f82ed406c9e9b60cff64282b78aefcf60f03aadf5662b4ac65` |
| `work/handoff-check/synthetic/common.py` | `72bdeab4059137f3e70776d687da1100dcf4d6d2adff45d2a0a0ec46d8f25acc` |
| `work/handoff-check/role0-labelled/common.py` | `a4afd6a2047c96c7a3bd0e0a2e4307ab54e477d639eb1b239e7a520306b285ac` |
| `work/handoff-check/role0-labelled/libenvdec.so` (from `envdec.c` 8c50a852…) | `480c1f0635c941f079ab7e85d1bb8d79c9e0624e1e60b403a673450ef07cf4c8` |
| `work/phase1/streams/receipt.json` (per-npz hashes in `results/cases.json` → `inputs_sha256`) | `8d7300786b053e28bc3b2ed289d0053916ce4927587ff347269bc6cd5837c7cc` |
| `examples/nov30/common/prepare_streams.py` (not re-run: the streams already existed) | `229e675d32644e0796ab63935ca4a635580a46f53c72bc1ab35143f827412f89` |

`results/script_sha256.txt` holds the hashes of this directory's scripts as run. `summarize.py` was edited after the
runs (aggregation only).

## Data hygiene

- **No sealed material was opened, listed, stat'ed or hashed.** That covers every `work/benchmark/tasks/*` file,
  `syn-test.npz` and the transfer data. `build_mask_benchmark.py` was not run.
- **No real broadcast capture was read, DEV or TEST.** Every case is syn-dev synthetic. `role0-labelled/common.py` was
  imported only for the envelope decoder; its capture loader was never called.
- **TEST-capture reads: none.**
- **CPU:** heavy steps used at most 2 probe worker processes at a time.
