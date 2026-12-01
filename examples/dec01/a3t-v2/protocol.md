# Protocol: A3.1-T version 2, frozen blind TCX20 role-1 rule (registration, 2026-12-01)

**How the freeze works.** v2 is frozen by `MANIFEST.sha256` in this folder. The commit that adds it is the freeze, and this file is pinned in the manifest. So this whole file is immutable from that commit on. Notes written after the freeze go to `addenda.md`, which is not in the manifest. A change to anything the manifest pins (the rule, the scripts, the probe, the reference tree, the Python, numpy and scipy versions, the mask known-answer test) makes a new version (v2.1, v3, …), with its own protocol and manifest. Results are reported per version.

**Which scripts check the hashes.** `scripts/run_v2.py` runs the hash preflight (`scripts/preflight.py`) and refuses to run on any mismatch. A pre-freeze smoke run records the current hashes instead. `scripts/check_v1_records.py` (an offline code check on round 2's committed records) and `scripts/summarize_v2.py` (which summarises records) read no stream and run no preflight. Every record set's `_run.json` holds the preflight receipt of the run that wrote it.

**What has run so far.** No evaluation has been run with v2. Section 9 lists the only v2 runs made before the freeze: code checks on spent development roles.

## 1. Question

On TCX20 frames, can role 1's hidden bytes j5–j9 be committed blind, using only what a KCBS receiver has? A receiver has role 0 and role-1 j0–j4 from the text side channel, plus the clear mode bytes. If so, what are the exact, wrong and abstention rates on data v2 has never seen, and what share of role-1 instances is eligible at all?

## 2. Provenance: what changed from version 1, and why every change needs new data

Version 1 is round 2's frozen primary rule (`examples/nov30/a3h2/tcx20-pipeline/protocol.md`, section 7). Where its verifier's report (`…/verify/report.md`) differs from the study README, the report holds. Version 2 makes five changes. All of them were chosen after v1's evaluation and its verifier's rerun had been looked at.

| Change | Development evidence |
|---|---|
| **Eligibility n_gate ≥ 4, up from 2** | At n_gate 2–3, wrong prefixes survived the gate in 1 of 6 natural roles. 2 of 58 eligible truncated stress runs (m = 2 and m = 3) committed a wrong j5–j8 past every check. At n_gate ≥ 4, no wrong prefix survived the gate in 170 natural roles. Those roles fall in the n_gate bins 4–7 / 8–10 / 11–13 / 14–15 as 32 / 44 / 51 / 43, so direct evidence near the cut-off rests on 32 roles plus the m = 4 stress runs, which had no wrong-prefix survivor |
| **Widened beam on an empty pool.** The beam is rerun from scratch at width 25 when the width-5 pool is empty | On v1's empty-pool evaluation roles, width 25 recovered 6 of 23 roles (6 of 21 at n_gate ≥ 4), all exact |
| **No z floor.** No random-key null is computed | This is a design choice. In the natural evaluation pools the floor never acted: z* = 2.0, and the smallest z of any non-empty selection there was 4.70. It is not shown to be useless. In round 2's stress tests, wrong selections had z of 2.2–4.03, and the two eligible wrong j5–j8 stress commits (z 4.03 and 3.45, both at n_gate 2–3) lay below every natural correct accept (minimum 5.06). The floor is dropped because no calibrated value both kept the natural accepts and excluded those commits (z* = 10.15 kept 14 of 51 calibration accepts). Its only demonstrated job was at n_gate 2–3, which v2 excludes |
| **j9 committed only when uncontested.** No class outside the selection may share the selected j5–j8 | At n_gate ≥ 4, 6 of 132 accepts had a wrong j9, each beaten by a class with the same j5–j8 by 0.0002–0.0003 in X. The uncontested-only rule made 64 (study) + 55 (verifier rerun) commits with no wrong bit (`results/check_v1_records.json`). **It holds only while the truth's class survives the gate.** In round 2's truth-class-removed (noT) pools at n_gate ≥ 4, v2 accepted 24, still with no wrong j5–j8, but **all 16 of its j9 commits were wrong** (8 study, 8 rerun). The truth failed the gate in 6 of the 170 natural roles, and all 6 abstained |
| **j9 also needs all four of j5–j8 committed** | A selection that merges tied classes with different j5–j8 has no development evidence: round 2 had 0 such accepts. v2 commits no j9 there |

**Consequence.** Every syn-dev role used in round 2 is development data for v2 and cannot be evidence for it:
- the 60 calibration cases;
- the 100 evaluation cases and the verifier's 76 fresh evaluation-source roles;
- the noT, noTP, ext and null-reference pools;
- both stress tests.

The ten round-2 sources (`scripts/pipelib.py` `POOLS`) may be rerun only for code checks (`run_v2.py --dev-smoke`). The other syn-dev and prior streams in `work/phase1/streams` (the librivox speech sources) are excluded from v2's registered sets too, because they belong to the syn-dev and prior pools.

## 3. The rule (`scripts/v2rule.py` on top of `scripts/pipelib.py`)

**Code and pinned files.**
- `scripts/pipelib.py` and `scripts/evalib.py` are byte-identical to round 2's files (SHA-256 `a8d82f16…` and `36603630…`). Only their location differs, so `ROOT` and `RESULTS` resolve to the repository root and to this study's `results/`.
- `pipelib.py` imports the TCX20 probe API from `work/a3h/tcx20/probe/tcxprobe.py`. The manifest pins that module and the probe binary, rebuilt bit-identical to round 1's `05f429eb…`.

**Simulation on labelled data.** Case (src, g) with salt s draws its true mask as `numpy.random.default_rng(zlib.crc32(b'<src>/<g>/<s>')).integers(0, 256, 11)` and uses elements 5–10. Known answer: `nov27-programme/2/0` → m5–m9 = 115, 106, 35, 51, 115 and m10 = 74. Role-1 bytes j5–j10 are XORed with the mask.
- Candidate mask values are absolute bytes, so candidate order carries no information about the truth.
- Bytes not yet hypothesised stay at mask value 0. j10 stays at mask value 0 throughout, which is wrong with probability 255/256.

**Steps.**
1. **Eligibility (blind).** Ineligible roles abstain without being run.
   - Role 1 has n_tcx ≥ 4 TCX20 frames (mode byte 0xFC–0xFF).
   - n_sc ≥ 2 scored cycles. In a scored cycle, the role-1 frame and the same cycle's role-0 frame are both TCX20 and not ACELP→TCX transition frames (frame bit 8, the MSB of the text-known j0), and the role-0 frame decodes as a TCX spectrum frame (no BER exit).
   - n_self ≥ 1 same-role pair: role-1 frames in cycles c and c+1 are both non-transition TCX20.
   - n_gate ≥ 4: role-1 TCX20 frames whose ctx-HM flag is clear. The flag sits at frame bits 52–72, inside the text-known bytes. v1's verifier found 0 changes over 10,082 frames with j5–j10 randomised.
   - Mixed roles are kept, but only their TCX20 frames are used.
2. **Beam (width 5) over j5 → j6 → j7.**
   - Score: `det` = the mean over scored cycles of cos(smooth3(|x|·D), smooth3(|x_ref|·D)). D is the set of lines determined by bytes ≤ j; x_ref is the cycle's text-known role-0 frame. A BER exit forced by bytes ≤ j scores −2.
   - Ties go to the lower absolute mask value within a prefix's expansion (stable argsort), then to beam order (stable sort).
3. **Gate.** For every final prefix, all 65,536 (j8, j9) values go through the strict exact TCX20 gate (`canonical(strict=True)`) on every TCX20 frame of role 1, ctx-HM frames included, whose overflow test is exempt. A candidate must pass on every frame.
   - **Widening:** if no candidate survives for any width-5 prefix, the beam is rerun once from scratch at width 25 and the gate applied to its prefixes. The width-25 pool replaces the empty one.
4. **Classes.**
   - **Used frames:** the scored cycles plus the same-role pair frames.
   - **Membership:** survivors with the same set of level-10-determined lines (D10) on the used frames, and the same |x| on those lines, form one evidence class.
   - **Cross-role X:** the mean over scored cycles of cos(smooth3(|x|·D10), smooth3(|x_ref|·D10)), with no BER term.
   - **Same-role S:** the mean over pairs (c, c+1) of cos(smooth3(|x_c|·M), smooth3(|x_c+1|·M)), with M = D10_c ∧ D10_c+1.
5. **Selection.** Select the class with the largest X. Classes tied with it exactly (|ΔX| ≤ 1e-12) are merged into one selection.
6. **Accept** if and only if one of two things holds:
   - S ranks a selected class strictly above every class outside the selection;
   - or no class lies outside the selection.

   An empty pool, even after widening, abstains.
7. **Output on accept.**
   - **j5–j8:** each byte that is constant across the selection.
   - **j9:** committed only if all four of j5–j8 are committed and no class outside the selection shares that j5–j8. Bits of j9 that vary inside the selection are flagged unresolved. If no bit is constant, no j9 is committed.
   - **j10:** never committed.

The truth is used only to label outcomes (section 4) and in the all-true positive control: does the truth, with j10 at mask 0, pass the gate on every TCX20 frame?

## 4. Outcomes and reporting (`scripts/summarize_v2.py`, frozen)

**Outcome definitions.**
- **Accept:** step 6 passes.
- **Commit:** accepted with all four j5–j8 bytes committed.
- **Partial accept:** accepted with some j5–j8 byte uncommitted.
- **Exact j5–j8:** a commit equal to the truth in all four bytes.
- **Wrong j5–j8:** an accept, commit or partial, in which some committed j5–j8 byte differs from the truth. This is the false-accept event.
- **j9 commit:** an accept that commits at least one j9 bit. Also counted: committed j9 bits, wrong j9 bits, and roles with any wrong committed j9 bit.
- **Abstain**, with its reason: empty pool, or same-role disagreement.

**Denominators** (all reported):
- all role-1 cases of the set;
- cases with at least one role-1 TCX20 frame;
- base pool;
- eligible roles.

Ineligible roles are reported by reason.

**Further splits:**
- widened roles and their outcomes;
- truth in the final beam;
- truth fails the gate;
- j9 errors split by whether the truth passes the gate;
- everything by n_gate bin (4–7, 8–10, 11–13, 14–15) and by source.

**Intervals.**
- 95% Clopper–Pearson; for zero counts, the one-sided 95% upper bound. Wrong j5–j8 is reported per eligible role, per accept and per commit.
- Clustering sensitivity bound: the one-sided 95% Clopper–Pearson upper bound at effective counts k/DEFF and n/DEFF. Here DEFF = 1 + (m̄ − 1)·ρ, m̄ is the mean number of decisions per source, and ρ = 0.1 is a fixed choice.

A v2 figure that `summarize_v2.py` does not produce is labelled exploratory.

## 5. Evaluation sets and run rules

**Registration of each set.** Each set gets its own registration (`protocol.md`, committed before any of its data is decoded). That registration fixes:
- data and sealing;
- sampling and the unit of analysis;
- salt;
- any adapter code;
- sample size or stopping rule;
- the commit order used by sequential rules;
- who runs it;
- decision rules that cover every outcome (pass, fail, inconclusive).

It may not change v2's rule. Adapter code must import `pipelib.py` and `v2rule.py` unchanged and override only case construction; it is hashed in the set's own manifest. A registration that departs from the planned design below must say so, and why, before its data is touched.

**Run rules.**
- A registered run uses `run_v2.py` (or a hashed adapter) with a strict preflight and a committed, unmodified set protocol.
- Its stream root lies inside the repository. Sealed streams go in a gitignored folder of `work/` that no tool walks.
- It refuses the spent sources and anything under `work/phase1/streams`.
- Every run is logged. The first complete run of a registered set counts. A crashed run is restarted from scratch with the same salt, and both are reported.

**Planned sets.**

- **E1 · Broadcast gate test (next).**
  - **What it tests:** the step-3 gate and the n_gate ≥ 4 cut-off on real broadcast TCX20 frames, using text-labelled DEV role 0. It says nothing about steps 4–6: with a same-role reference, X and S coincide.
  - **Adapter:** wrong prefixes come from a beam over role 0's j5–j7, scored against role 0 one cycle earlier (80 ms), the only fully known reference. This is an adapter beam, not v2's beam.
  - **Data:** primary DEV 3205 (0448+0457); DEV 6140 (1246) descriptive. The 11 groups in `examples/nov30/a3h/tcx20/results/wrong_key_check.json` are excluded. The key files are the registered DEV files of `examples/nov28/blind-mask-benchmark/split.json`.
  - **Prior uses of DEV role 0, so E1 is not fresh data:**
    - round 1 ran the exact gates on the truth of every DEV role-0 frame and chose the 11 excluded groups from it;
    - round 1 measured single-byte gate pass rates on these frames;
    - round 2 ran the previous-cycle j5 beam step on DEV role 0 and priced j10 there.
  - **What is new:** wrong-prefix survival under a blind beam at a fixed number of gate frames, and the truth's failure rate with j10 left at its cipher value.
  - **Planned design**, binding only once E1's registration fixes it:
    - one instance = one group's role 0, counted once;
    - one pre-specified block per instance: the first contiguous run of cycles holding exactly m TCX20 frames without ctx-HM, m ∈ {4, 5, 6, 7}, with the beam and the gate seeing only the TCX20 frames inside it;
    - every wrong prefix of the final width-5 beam counts (4 or 5), with truth-not-in-beam instances reported separately;
    - a widening arm with every wrong prefix of the width-25 beam on every instance.
  - **Truth arm, in two parts:**
    - (a) true j10, a key audit whose expected rate after the exclusion is about 0;
    - (b) j10 at its cipher value, the operational case.
  - **Primary:** any wrong width-5 prefix with a survivor at m = 4, over at least 300 DEV 3205 instances.
  - **Paired syn-dev role-0 arm:** sources named in E1's registration; descriptive only.
- **E2 · Sealed synthetic held-out set.**
  - **Sources:** new music in none of syn-dev, the prior pool or syn-test, sealed (list and hashes committed) before anything decodes it.
  - **Strata** by escape-LSB load. Escape LSBs fall in j10 in 59% of the 3205 capture's role-0 TCX20 frames, against 3% at 6140 and 0.2–10% in most syn-dev sources (vibeace about 50%). At least one stratum must be 3205-like.
  - **Planned design**, binding only once E2's registration fixes it:
    - a fixed sample size;
    - commit order = sealed source order, then g;
    - a cap on each source's share of commits;
    - at least 8 sources;
    - an outcome for every count of wrong j5–j8 commits (0, exactly 1, 2 or more);
    - a per-commit j9 criterion (roles with any wrong committed j9 bit) next to the bit rate.
  - **Version:** E2 runs the version E1 leaves standing (v2, or v2.1 if E1 removes widening). If E1 kills broadcast transfer, E2 still runs, but no broadcast commit follows from it.
- **E3 · A new prospective recording.** Role 0 replicates E1 and supplies new broadcast labels for any v3.

## 6. Planned decision logic (guidance; each set's registration makes it binding)

**E1.**
- **Pass:** no instance at m = 4 with a surviving wrong width-5 prefix, over at least 300 DEV 3205 instances.
- **Fail:** one or more such instances. Then:
  - if none survives by m = 7, v3 takes its eligibility from the leak curve and is tested on E3;
  - if one survives at m = 7, broadcast TCX20 commits stay exploratory until a second, independent evidence type exists.
- **Widening:** kept only if no wrong width-25 prefix survives at m = 4; otherwise v2.1 drops it before E2.
- **j9 on broadcast:** used only if the truth arm (b) failure rate is low enough. The noT pools show j9 is unsafe whenever the truth's class is missing. E1's registration sets the threshold.
- **Key audit:** a key-audit failure in arm (a) excludes that instance only by a criterion fixed in E1's registration.

**E2.**
- **Pass:** 0 wrong j5–j8 commits in the registered sample, with the j9 criteria met.
- **Exactly 1 wrong:** not passed. v2 is not adopted for the population.
- **2 or more wrong:** rejected.

## 7. Known limits carried into v2

- **Synthetic labels.** Every accuracy figure behind v2 is on syn-dev music. In round 2's value study, eight of the nine sources are 74–91% TCX20 in hidden roles (81.6% pooled), against about a third on broadcast. Only nov27-programme (42% TCX20, 56% HQ) has a broadcast-like mix.
- **Error-free inputs assumed.** The text key and the frames are assumed error-free. CRC support does not guarantee a correct key: 11 of 1,700 CRC-supported DEV key sets fail the exact gates on half or more of their text-keyed role-0 frames (7 on the TCX20 gate).
- **ctx-HM frames** (13% of broadcast TCX20) are nearly unconstrained by the gate. That is why eligibility counts frames without ctx-HM. The evidence near n_gate = 4 is thin (section 2).
- **j9 and j10.**
  - j9 is safe only while the truth's class survives the gate (section 2).
  - j10 is not constrained at all. On syn-dev, a wrong j10 gives back a median 20% of the oracle gain at frame level.
  - On broadcast, where escape LSBs often fall in j10, the truth with j10 at its cipher value may fail the gate more often than on syn-dev.

## 8. Reproduction

- **Rebuild:**
  - EVS reference: TS 26.443 16.3.0 (`26443-g30.zip`, SHA-256 `ca1db258…`) at `work/ref/evs/src/c-code`; the manifest pins its tree hash.
  - `work/a3h/tcx20/probe/` comes from `git archive HEAD:examples/nov30/a3h | tar -x -C work/a3h`, then `tools/apply_hooks.py` and `build.py`. gcc 13.3.0 reproduces `05f429eb…`.
  - Syn-dev streams: `examples/nov30/common/prepare_streams.py work/phase1/streams`.
- **Check:** `python3 examples/dec01/a3t-v2/scripts/preflight.py` must report no mismatch.
- **Run:** `scripts/run_v2.py`, then `scripts/summarize_v2.py`. Their docstrings give the options.

## 9. Runs made before the freeze (code checks on spent development roles only)

- **`scripts/check_v1_records.py` → `results/check_v1_records.json`.** It applies v2's decision and output code offline to round 2's committed v1 records.
  - 0 decision mismatches with v1 on the width-5 pools, both in the study's 100 roles and in the verifier's 76 (v1's z floor never acted).
  - At n_gate ≥ 4: the study had 72 accepts, all exact commits, 64 j9 commits, 0 wrong j5–j8 and 0 wrong j9 bits; the rerun had 60 accepts, all exact commits, 55 j9 commits and 0 wrong.
  - On the widening receipts: 6 accepts of 21 empty n_gate ≥ 4 pools, all exact, with 6 j9 commits and 0 wrong bits.
  - On the noT pools: 24 accepts with 0 wrong j5–j8, and 16 j9 commits, all with wrong bits.
- **`scripts/run_v2.py --dev-smoke` → `results/smoke-prefreeze_*`.** Four spent nov27-programme evaluation roles (g 2, 4, 5, 9; `results/smoke-prefreeze_cases.jsonl`), run live with salt 0 by the final pre-freeze code. The run receipt records the current hash of every pinned entry.
  - Masks, width-5 beams and selections match round 2's records exactly.
  - The widened role (g 9) matches round 2's widening receipt.
  - `results/smoke-prefreeze_summary.json` is the frozen summary of those four records.
- **Environment checks (`results/env/`, with `environment_checks.json`):**
  - the EVS archive hash, and binaries matching the benchmark registration;
  - the TCX20 probe rebuilt bit-identical to round 1, with its PCM validation passing: STREAM PCM bit-identical to `EVS_dec`, LIGHT equal to STREAM in every field;
  - five round-2 v1 evaluation roles rerun with round 2's own `run_cases.py`, reproducing their committed records exactly.
