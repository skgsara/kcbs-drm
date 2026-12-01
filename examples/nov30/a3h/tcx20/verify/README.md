# Adversarial check of the TCX20 kill test (`work/a3h/tcx20`)

Verifier directory, 2026-11-30. Nothing in the study's directory was edited. Every number here comes from a JSON file in this folder or in `../results/`.

**Verdict: partly confirmed.** The study's numbers reproduce. Its oracle conditions are labelled, and it read no sealed or TEST data. Four statements go further than the receipts:
- **j10 and |x|.** "All 256 j10 values give identical |x|" holds on syn-dev music, and fails on real DEV broadcast.
- **Gate strength.** The gate's rejection rate on frames without ctx-HM is a pooled figure, and syn-dev frames dominate it. Real DEV broadcast frames reject fewer wrong values.
- **Joint search.** "Truth first among distinct survivors in 9/10" counts 7 cases that had no competitor at all.
- **A2 comparison.** The headline compares the study's L2 with A2's without saying that roles 2 and 3 get a true reference here, which A2 did not have.

A blind sequential run on role 1, added here and needing no oracle, supports the study's go for j5–j8.

## Question

Can the study's summary be refuted from its own receipts, from small reruns, or from leakage, missing controls, sealed-data use or overstated wording?

## What was done

| Check | Script → receipt | Compute |
|---|---|---|
| Recount the L2 summary from per-item records; recount the stage-4 summary; split the negative-control rates by source | `recount_receipts.py` → `recount_receipts.json` | seconds |
| Rerun the whole of 3a/3b (positive and negative controls, layout, determined lines, mask validation) with a new seed (777) | `rerun_layout_termination.py` (copy of `../scripts/layout_termination.py`; only the seed and output path changed) → `rerun_layout_termination.json` | 42 s |
| Rerun the probe validation (PCM vs stock `EVS_dec`, LIGHT vs STREAM) | `rerun_validate_probe.py` (copy; only the output path changed) → `rerun_validate_probe.json` | 3 s |
| Does j10 change the decoded \|x\|? All 256 j10 values per frame, every other byte true | `j10_absx.py` → `j10_absx.json` | 26 s |
| Byte regions of j8–j10, split by data source | `byte_regions_by_source.py` → `byte_regions_by_source.json` | ~10 s |
| Exploratory, not a rerun: blind sequential j5→j8 on syn-dev role 1 | `seq_role1.py` → `seq_role1.json` | 5 min |

The total was about 12 minutes with at most 2 probe processes. One discarded run of `seq_role1.py` had a bug: it set absolute byte values where it should have XORed deltas, and it gave 0/100. It was fixed and rerun, and only the fixed run is reported. The first runs of `j10_absx.py`, `byte_regions_by_source.py` and `seq_role1.py` wrote their JSON into `../scripts/`, because the star import from the study's `common.py` overrode the scripts' output directory. I moved those three files here, and deleted one bytecode file my import had created (`../scripts/__pycache__/layout_termination.cpython-313.pyc`). The study's own files were not touched.

## Results

### Reproduced exactly or within sampling noise

| Study claim | Verification | Status |
|---|---|---|
| L2 det top-1, j4–j8: 0.53 / 0.77 / 0.87 / 0.86 / 0.76 (300 items per byte); top-5 0.74 / 0.94 / 0.97 / 0.96 / 0.92; shuffled reference 0.11 / 0.04 / 0.01 / 0.01 / 0.11 | Recounted from `l2_items.npz`, all match (`l2_recount_matches_summary: true`). Every one of the 10 sources has j5–j8 top-1 ≥ 0.50 | confirmed |
| Role 1 only: 0.51 / 0.78 / 0.87 / 0.82 / 0.68 | Recount matches | confirmed |
| A2's best L2: 0.50 / 0.04 / 0.02 / 0.10 / 0.31 | Matches the TCX20 L2 cells of `examples/nov30/identifiability/receipts/analysis.json` (52 items, 5 sources) | confirmed (baseline value) |
| Exact gate: 40,333 / 40,333 syn-dev; 10,589 / 10,670 DEV broadcast; near-exact 2 false rejects in 50,922 | Rerun gives identical counts (deterministic) | confirmed |
| Per-frame pass of one wrong value, strict: j4–j8 0.237–0.249; random j6..j10 0.244 (0.037 without ctx-HM); j9 0.596; j10 0.998 | Rerun with a new seed is within ±0.003 on every pooled row | confirmed (pooled) |
| Determined nonzero lines before j4..j8: music 0.1 / 4.0 / 10.5 / 16.0 / 20.9, broadcast 0.0 / 3.0 / 9.3 / 15.0 / 18.8 | Rerun identical | confirmed |
| Dependency masks: 0 violations in 6 × 12,000 random completions | New seed: 0 violations in 72,000 (183 BER exits at j4) | confirmed |
| Joint (j8, j9): 0 false survivors in 7/10; 2, 11 and 63 in the others. (j9, j10): 255–511 survivors in 5/5 | Matches `stage4_tcx.json` | confirmed |
| Broadcast role 1 j4, no oracle: 805 items, top-1 0.39, top-5 0.60, median rank 3, shuffled 0.08; 0.24 / 0.39 / 0.43 by number of frames | Matches the receipt and its per-item records | confirmed |
| Probe: PCM bit-identical to `EVS_dec` on 3 × 1,500 frames; LIGHT = STREAM on 1,877 TCX20 frames | Rerun identical; probe and decoder hashes match | confirmed |

### Where the wording goes beyond the receipts

1. **"All 256 j10 values give identical |x|": refuted as a general statement.** It is true in the 5 enumerated syn-dev cases; I reproduced all 5, with 0 frames changing. But j10 changes |x| (escape LSBs) in:
   - **119 / 2,000** syn-dev music frames (6%);
   - **467 / 1,000** genuine DEV broadcast role-0 frames (47%) (`j10_absx.json`).

   In the larger DEV capture (nov25-0448+0457), j10 is **56% escape-LSB bits**, and LSBs reach j10 in 5,042 of 8,383 frames. The figures for syn-dev music are 2.6% and 2,254 of 40,264 (`byte_regions_by_source.json`). The study's pooled "11% LSBs" hides this. The gate claim itself (pass 0.998) stands. What does not stand is "j10 is only signs and residual bits" on real broadcast, and the A1 "guess-acceptable" rating for j10 was measured on syn-dev content.
2. **"Reject 94–97% of wrong j4–j8 values per frame without ctx-HM": pooled, and mostly syn-dev.** Syn-dev music is 30,209 of the 39,463 frames without ctx-HM. Pass rates by source (strict, `recount_receipts.json`):
   - **syn-dev music:** 0.020–0.048;
   - **DEV broadcast pooled:** **0.040–0.094**, which rejects 91–96%;
   - **capture 0448:** 0.042–0.110;
   - **capture 1246:** 0.010–0.027.

   Random j6..j10 passes 0.086 on broadcast frames without ctx-HM (3.5 bits), against the headline's 0.037 (4.8 bits). Wrong j9 passes 0.68 on broadcast. Over all frames, broadcast is slightly *stronger* (0.16–0.20), because broadcast has fewer ctx-HM frames (13% against 25%).
3. **"Truth first among distinct survivors in 9/10".** In 7 of the 10 cases there was no distinct survivor. Among the 3 cases that had one, the truth ranks first in **2 of 3**. In the third (32 survivors), it loses by 5×10⁻⁶.
4. **"All 81 failures in 7 whole-failing groups".** The groups fail 15/15, 13/13, 15/15, 15/15, 13/15, 7/8 and **3/6** of their TCX20 frames. The README's "fail on most of their frames" is closer. The wrong-key reading is plausible: 3 of the groups also fail the independent HQ gate. It remains an inference, and "at least 11 of 1,700 key sets look wrong" should read "11 groups fail exact codec gates, consistent with wrong keys". Also, the 6 frames from these groups that pass the gate stay in the negative-control and determined-line statistics. Their effect is negligible.
5. **The A2 comparison in the headline.** In 200 of the 300 items per byte (roles 2 and 3), the reference is the true role r−1 frame. A2's L2 erased those roles (`protocol.md`, L1/L2 rows). The README says so, but the headline compares 0.77 / 0.87 / 0.86 / 0.76 directly with A2. The like-for-like column is role 1: 0.78 / 0.87 / 0.82 / 0.68. The item sets also differ: 300 items from 10 sources here, 52 from 5 in A2, with A2 taking the best of six scores.
6. **Minor.** "Escape LSBs barely matter … the first escape LSBs sit in the clear byte p31" and "role 3 gives the same counts" are true on syn-dev. On broadcast, role 3's clear j10 adds about 1 determined line at j8 (19.8 against 18.8).

### Oracle leakage

I found none that is unlabelled.
- **L2 test.** It uses true earlier bytes, the true role r−1 reference and true TCX20/transition status. All three are labelled. The later bytes are random wrong values, so they leak nothing. The determined set and the BER rejection are computed from each candidate's own decode.
- **Broadcast role-1 j4.** Its inputs are all text-known: role 0, role 1 j0–j3, clear mode bytes and the j0 MSB. Truth is used only as the label. The excluded groups are chosen with a codec gate on role 0, which a blind receiver can also run.
- **Negative controls and joint enumerations.** They use true bytes everywhere else, labelled "oracle base".

### Sealed data

The study is compliant. The scripts read only `work/phase1/streams/{eval,prior}`, the DEV dumps (0448, 0457, 1246) and the DEV key files. Their counters run 43679422–43680790 and 43703353–43704033, and the TEST captures have separate key files. The `inputs_sha256` blocks list only these files. No script names a TEST capture, sealed task file, syn-test or transfer file. This check read the same DEV and syn-dev inputs only: **no TEST capture and no sealed file was read.** One provenance note: the "independent HQ gate" used in `wrong_key_check.json` had its 0-false-reject validation in the earlier handoff review, which included 1,544 TEST-capture frames. The review reported that read; it is not a new one.

### Exploratory: blind sequential role 1 (`seq_role1.json`)

This run uses no oracle input. Role 1 j0–j4 and the role-0 reference are text-known, j9 and j10 are random wrong values, and truth only labels. It covers 100 syn-dev role-1 cases from all 10 music sources, drawn with a new seed.

| Method | All of j5–j8 right |
|---|---|
| Greedy, the study's det score | **50 / 100** |
| Width-5 beam, top-1 | **70 / 100** |
| Truth among the 5 final beams | 81 / 100 |

- Greedy per-byte accuracy, given the earlier bytes are right: 0.80 / 0.875 / 0.87 / 0.82.
- This is above the independence estimate from the study's role-1 L2 numbers (0.38). The go for j5–j8 holds for role 1 on syn-dev without the L2 oracle.
- Roles 2 and 3, which need a recovered reference, and real broadcast are still untested.

## Limits

- `seq_role1` is my own code: 100 cases, syn-dev music only, no gate in the loop. Treat it as a check, not a result.
- The j10 sample is 2,000 syn-dev and 1,000 broadcast frames. The broadcast LSB share comes from all 10,589 genuine DEV broadcast frames.
- I did not rerun `l2_test.py`, `stage4_tcx.py` or `l2_broadcast_role1.py` (6, 4 and 3 minutes). Their summaries were recounted from their own per-item records.

## Recommendations

- State the gate's rejection rates per source. On real DEV broadcast, frames without ctx-HM give 3.4–4.7 bits per wrong byte, not 4.1–5.1.
- Remove "all 256 j10 values give identical |x|" as a general claim. On broadcast content like capture 0448, j10 holds escape LSBs in most TCX20 frames. Continuity on those lines could partly rank j10, and A1's j10 tier should be re-checked on broadcast-like content.
- Lead with the role-1 column when comparing with A2, and say that roles 2 and 3 used a true reference.
- Report stage-4 ranking only over cases with competitors (2 of 3).
