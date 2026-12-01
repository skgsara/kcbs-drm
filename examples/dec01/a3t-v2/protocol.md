# Protocol: A3.1-T version 2, frozen blind TCX20 role-1 rule (registration, 2026-12-01)

**Status: frozen.** This file, the scripts beside it and the probe and reference files listed in `MANIFEST.sha256` are fixed by that manifest. The commit that adds the manifest is the freeze. Every v2 driver runs `scripts/preflight.py` first and refuses to run on any mismatch. Nothing in sections 1–8 changes after the freeze. A change after the freeze is a new version (v2.1, v3, …): it gets its own protocol and manifest, and results are reported for each version separately.

No evaluation has been run with v2. Section 9 lists the only v2 runs made before the freeze: an offline code check and a live smoke run, both on spent development roles.

## 1. Question

On TCX20 frames, can role 1's hidden bytes j5–j9 be committed blind, using only what a KCBS receiver has? A receiver has role 0 and role-1 j0–j4 from the text side channel, plus the clear mode bytes. If so, what are the exact, wrong and abstention rates on data v2 has never seen?

## 2. Provenance: what changed from version 1, and why every change needs new data

Version 1 is round 2's frozen primary rule (`examples/nov30/a3h2/tcx20-pipeline/protocol.md`, section 7). Its verifier's report (`…/verify/report.md`) holds where it differs from the study README. Version 2 makes four changes. All of them were chosen after v1's evaluation and its verifier's rerun had been looked at:

| Change | Reason (development evidence) |
|---|---|
| Eligibility n_gate ≥ 4, up from 2 | At n_gate 2–3, wrong prefixes survived the gate in 1 of 6 natural roles. 2 of 58 eligible truncated stress runs committed a wrong j5–j8 past every check. At n_gate ≥ 4, no wrong prefix survived the gate in 170 natural roles |
| Rerun the beam at width 25 when the width-5 pool is empty | On v1's empty-pool evaluation roles, width 25 recovered 6 of 23 roles (6 of 21 at n_gate ≥ 4), all correctly |
| No z floor | The floor never acted in an eligible run. The smallest z of any non-empty selection was 4.70, against z* = 2.0 |
| j9 committed only when uncontested | 6 of 132 n_gate ≥ 4 commits had a wrong j9, each beaten by a class with the same j5–j8 by 0.0002–0.0003 in X. The uncontested-only policy made 64 + 56 commits with no wrong bit |

**Consequence.** Every syn-dev role used in round 2 is development data for v2 and cannot be evidence for it. That covers: the 60 calibration cases; the 100 evaluation cases and the verifier's 76 fresh evaluation-source roles; the noT, noTP, ext and null-reference pools; and both stress tests. The tuning and evaluation sources of round 2 are the ten in `scripts/pipelib.py` `POOLS`. Their roles may be rerun for code checks only.

## 3. The rule (`scripts/v2rule.py` on top of `scripts/pipelib.py`)

`scripts/pipelib.py` and `scripts/evalib.py` are byte-identical to round 2's files (SHA-256 `a8d82f16…` and `36603630…`; full hashes in the manifest). Only their location differs, so `ROOT` and `RESULTS` resolve to the repository root and to this study's `results/`. `pipelib.py` imports the TCX20 probe API from `work/a3h/tcx20/probe/tcxprobe.py`. The manifest pins that module and the probe binary, rebuilt bit-identical to round 1's binary `05f429eb…`.

Simulation on labelled data: each case draws a uniform random true mask m5–m10 from `crc32('<src>/<g>/<salt>')`, as in round 2. The candidate mask values are absolute bytes, so candidate order carries no information about the truth. Bytes not yet hypothesised stay at mask value 0. j10 stays at mask value 0 throughout.

1. **Eligibility (blind).** These are v1's base pool conditions plus one new one:
   - role 1 has n_tcx ≥ 4 TCX20 frames (mode byte 0xFC–0xFF);
   - n_sc ≥ 2 scored cycles: the role-1 frame and the same cycle's role-0 frame are both TCX20 and neither is an ACELP→TCX transition frame. The transition flag is frame bit 8, the MSB of the text-known j0;
   - n_self ≥ 1 same-role pair: role-1 frames in cycles c and c+1 are both non-transition TCX20;
   - **new:** n_gate ≥ 4, where n_gate is the number of role-1 TCX20 frames whose ctx-HM flag is clear. The flag is decoded from text-known bytes; v1's verifier found 0 changes over 10,082 frames with j5–j10 randomised.

   Mixed roles are kept, but only their TCX20 frames are used. Ineligible roles abstain without being run.
2. **Beam.** Width k = 5 over j5 → j6 → j7, using the `det` score: the mean over scored cycles of cos(smooth3(|x|·D), smooth3(|x_ref|·D)). Here D is the set of lines determined by bytes ≤ j, x_ref is the cycle's text-known role-0 frame, and a forced BER exit scores −2. Ties go to the lower absolute mask value within a prefix's expansion (stable argsort), then to beam order (stable sort).
3. **Gate.** For every final prefix, all 65,536 (j8, j9) values are run through the strict exact TCX20 gate (`canonical(strict=True)`, with ctx-HM overflow frames exempt) on every TCX20 frame of role 1. A candidate must pass on every frame.
   - **Widening:** if no candidate survives for any width-5 prefix, the beam is rerun once from scratch at k = 25 and the gate applied to its prefixes. The width-25 pool replaces the empty one.
4. **Classes.** Survivors with identical |x| on the level-10-determined lines of the used frames form one evidence class. The used frames are the scored cycles plus the same-role pair frames. Each class gets two scores:
   - cross-role X, as in step 2 with D at level 10;
   - same-role S, the mean over pairs (c, c+1) of cos(smooth3(|x_c|·M), smooth3(|x_c+1|·M)), with M = D10_c ∧ D10_c+1.
5. **Selection.** Select the class with the largest X. Classes tied with it exactly (|ΔX| ≤ 1e-12) are merged into one selection.
6. **Accept** if and only if S ranks a selected class strictly above every class outside the selection. Accept also when the pool holds no other class. There is no z floor, and no random-key null is computed. An empty pool, even after widening, abstains.
7. **Output on accept:**
   - **j5–j8:** each byte that is constant across the selection.
   - **j9:** committed only if no class outside the selection shares any selected j5–j8 combination. When committed, bits that vary inside the selection are flagged unresolved, and only the remaining bits count as committed.
   - **j10:** never committed.

The truth is used only to label outcomes (section 4) and in the all-true positive control: does the truth with j10 at mask 0 pass the gate on every TCX20 frame?

## 4. Outcomes (per eligible role)

- **Exact j5–j8:** accepted, all four bytes committed, all equal to the truth.
- **Wrong j5–j8:** accepted and some committed j5–j8 byte differs from the truth. This is the false-accept event.
- **j9 committed / j9 bit errors:** number of committed j9 bits that differ from the truth.
- **Abstain**, with the reason: empty pool, or same-role disagreement.
- **Report also:** widened roles; truth in the final beam; truth fails the gate; mixed roles; everything by n_gate bin (4–7, 8–10, 11–13, 14–15) and by source.
- **Intervals:** 95% Clopper–Pearson. For zero counts, the one-sided 95% upper bound, both per eligible role and per commit. With few sources, also report cluster-robust bounds by source.

## 5. Evaluation sets (each registered separately, before it runs)

v2's rule cannot change for any of these. Each set gets its own `protocol.md` with a recorded hash before any of its runs. That protocol fixes data, sampling, seeds and adapters.

- **E1 · Broadcast gate-falsification test (next).**
  - **What it tests:** steps 1 and 3 on real broadcast. It uses text-labelled DEV role-0 TCX20 frames, the only real-broadcast labels for the hidden byte positions.
  - **Reference:** role 0 one cycle earlier, the only fully known reference.
  - **Data:** primary DEV 3205 (0448+0457); DEV 6140 (1246) reported descriptively. The 11 groups flagged in `examples/nov30/a3h/tcx20/results/wrong_key_check.json` are excluded.
  - **Paired arm:** syn-dev role 0 under identical code.
  - **Measured:** the per-role survival of v2's wrong beam prefixes, and of the extra prefixes width 25 exposes, against the number of gate frames m ∈ {4, 5, 6, 7}; and the truth's gate-failure rate.
  - **Scope:** E1 is pass/fail. It does not tune v2.
- **E2 · Sealed synthetic held-out set.**
  - **Sources:** new music in none of syn-dev, the prior pool or syn-test.
  - **Mix:** broadcast-like, with strata defined by escape-LSB load. j10 changes |x| through escape LSBs in 47% of DEV broadcast frames, against 6% of syn-dev frames.
  - **Sealing:** the source list and hashes are committed before anything decodes them.
  - **Who runs it:** a run whose code differs from the manifest is void.
- **E3 · A new prospective recording.** Role 0 replicates E1 and supplies new broadcast labels for any v3.

## 6. Decision rules

**E1, at m = 4 on DEV 3205 with at least 300 instances.**
- **Pass:**
  - no role in which any of v2's 4 wrong width-5 beam prefixes keeps a gate survivor (one-sided 95% upper bound about 1%);
  - and the truth fails the gate in at most 3% of roles.
- **Widening:**
  - kept only if none of the wrong width-25 prefixes keeps a survivor at m = 4;
  - otherwise v2.1 is frozen without widening, before any E2 run.
- **Fails at m = 4 but passes by m = 7:** v3 takes its eligibility from the leak curve, or from a blind covariate of the same group's role 0. v3 is tested on E3, not on DEV 3205 again.
- **Kill broadcast transfer:** a surviving wrong prefix at m = 7, or the truth failing the gate in more than 10% of roles.
  - **Then:** TCX20 commits on broadcast stay exploratory until a second, independent evidence type exists.
- **Pause:** if more than 2% of instances fail the all-true positive control, audit the keys first. For comparison, 11 of the 1,700 CRC-supported DEV key sets (0.65%) fail the exact gates and look wrong (`examples/nov30/a3h/tcx20/README.md`).

**E2.**
- **Pass:**
  - at least 300 commits with 0 wrong j5–j8, over at least 8 sources;
  - and at most 1% of committed j9 bits wrong.
- **Reject:** 2 or more wrong j5–j8 commits within the first 150 commits.

**Roles 2–3** are outside v2. Their front end and decision rules belong to a separate registration that uses v2's role-1 output as an input.

## 7. Known limits carried into v2

- **Synthetic labels.** Every accuracy figure behind v2 is on syn-dev music. In round 2's value study, eight of the nine sources are 74–91% TCX20 in hidden roles (81.6% pooled), against about a third on broadcast. Only nov27-programme (42% TCX20, 56% HQ) has a broadcast-like mix.
- **Error-free inputs assumed.** The text key and the frames are assumed error-free. CRC support does not guarantee a correct key: 11 of 1,700 DEV groups fail the exact gates on half or more of their text-keyed role-0 frames.
- **ctx-HM frames** (13% of broadcast TCX20) are nearly unconstrained by the gate. That is why eligibility counts frames without ctx-HM.
- **j9 and j10.** j9 is only weakly constrained, and j10 not at all. On syn-dev, a wrong j10 gives back a median 20% of the oracle gain at frame level.

## 8. Reproduction

- **Rebuild:** follow `examples/nov30/a3h2/README.md` and round 1's probe README.
  - EVS reference: TS 26.443 16.3.0, `26443-g30.zip`, at `work/ref/evs/src/c-code`; the manifest pins its tree hash.
  - `work/a3h/tcx20/probe/` comes from `git archive HEAD:examples/nov30/a3h`, then `tools/apply_hooks.py` and `build.py`. gcc 13.3.0 reproduces `05f429eb…`.
  - Syn-dev streams: `examples/nov30/common/prepare_streams.py work/phase1/streams`.
- **Check:** `python3 examples/dec01/a3t-v2/scripts/preflight.py` must report no mismatch.
- **Run:** `scripts/run_v2.py`. Its docstring gives the options.

## 9. Runs made before the freeze (code checks on spent development roles only)

- **`scripts/check_v1_records.py` → `results/check_v1_records.json`.** It applies v2's decision and output code offline to round 2's committed v1 records. It reproduces round 2's reported figures:
  - 0 decision mismatches with v1 on the 100 width-5 pools (the z floor never acted);
  - 72 accepts, all exact j5–j8, 0 wrong;
  - 64 uncontested j9 commits with 0 wrong bits;
  - on the width-25 widening receipts, 6 accepts of 21 empty n_gate ≥ 4 pools, all correct.
- **`scripts/run_v2.py --dev-smoke` → `results/smoke-prefreeze_*`.** Four spent nov27-programme evaluation roles (g 2, 4, 5, 9), run live with salt 0.
  - Masks, beams and selections match round 2's records exactly: the same X, S, classes and j5–j9.
  - The widened role (g 9) matches round 2's widening receipt.
- **Environment checks before the freeze:**
  - the round-1 TCX20 probe rebuilt bit-identical (`05f429eb…`), with its PCM validation passing (STREAM PCM bit-identical to `EVS_dec`, LIGHT equal to STREAM in every field);
  - five round-2 v1 evaluation roles rerun with round 2's own `run_cases.py`, reproducing their committed records exactly.
