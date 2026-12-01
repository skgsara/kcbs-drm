# Protocol: mode-aware role-1 fill and A3.S Stage 1, the speech bit budget (registration draft, 2026-12-01)

**How the freeze works.** The study is frozen by `MANIFEST.sha256` in this folder, written by `scripts/preflight.py --write`. The commit that adds the manifest, together with this file and the scripts, is the freeze. The manifest pins this file, so the file is immutable from that commit on. Notes written after the freeze go to `addenda.md`, which is not pinned. Changing anything the manifest pins means a new registration.

**What enforces it.** `scripts/run_fill.py --registered` refuses to run unless all of these hold:
- this file, the manifest and every pinned tracked file are committed in git and unmodified since HEAD;
- the strict hash preflight passes for every pinned entry: the scripts, A1's harness and receipt, `scripts/evs_candidates.py`, the `EVS_dec` binary, the nine stream files, the Python, numpy, scipy and pystoi versions, and an RNG known-answer test.

`scripts/summarize_fill.py --registered` refuses unless this file and the manifest are committed and unmodified and equal, by SHA-256, to the protocol and manifest that every registered result file recorded.

**Not frozen yet.** Commit `0394a2a` ("Design drafts in progress (NOT registered)") holds an earlier snapshot of this draft. It is not a freeze: it has no manifest, and the protocol and scripts changed after it. Only the commit that adds `MANIFEST.sha256` freezes the study.

**What has run so far.** No registered measurement. Section 13 lists the code checks: static checks, a pipeline check on two 10-group prior-pool slices, and a reproduction of A1's published rows on two eval streams.

## 1. Question

This study replaces A3.0, which the next-steps memo shows to be nearly null. It asks two questions in A1's steady-state harness, in A1's units and on A1's calibration.

1. **Mode-aware role-1 fill.** Today's receiver fills role 1's six hidden bytes whatever the frame's mode. Suppose instead it fills role-1 frames whose clear mode byte says ACELP (INA included) and conceals role-1 TCX20/HQ frames, with roles 2–3 concealed. Does that beat the mode-blind fill by at least 3 equivalent-erasure points on music, while speech eSTOI stays at 0.48 or above? It is also compared with all-conceal.
2. **A3.S Stage 1, the speech bit budget.** On role-2/3 ACELP frames, which small classes of early mask bits must be exact for intelligibility? Here everything else is filled only from frames a receiver has: role 2 from role-1 j0–j4 and role 0, role 3 from the following role 0, never an oracle donor. Does any small class reach median speech eSTOI 0.60?

## 2. Background

- **What A1 measured** (`examples/nov30/byte-sensitivity/results.md`, steady-state table; A1 registered at commit `32b10d9`).

  | Strategy | Speech eSTOI | Music equivalent erasure (LSD < 8 kHz) |
  |---|---:|---:|
  | Conceal roles 1–3 | 0.317 | 64% |
  | Mode-blind role-1 neighbour fill (`r1_donor`) | 0.490 | 68% |
  | Oracle j ≤ 4 exact, late bytes from the clean neighbouring frame | 0.758 | 65% |
  | Oracle j ≤ 4 exact, late bytes random | 0.717 | 65% |

  The 0.758 row cannot be built by a receiver for roles 2–3: its late bytes copy hidden bytes of the clean preceding frame.
- **Which bits matter.** In A1's impulse map (`impulse-analysis.json`, bit-flip medians in equivalent erased role frames):
  - in GEN/VOI frames, flips of j2 bits 5–7 cost 21–61 and flips of j0 bits 5–7 cost 8–20;
  - in INA(GSC) frames, only j2 bit 1 matters (61); every other j2 bit costs 2 or less.

  These motivate the memo's classes.
- **The shipped receiver.** `scripts/kcbs_decode_audio.py` fills role 1 whatever the mode: `role1_donor` copies the six positions from the preceding role-0 frame (`scripts/partial_frame_quality.py` `apply_strategy`), or `role1_smooth` for runs of 60 groups or fewer. A1's `r1_donor` is the same fill as `role1_donor`.
- **The plan.** The memo is `docs/next-steps-memo-2026-12-01.md`: section 1 "Side item", section 3 step 4, and section 4 "Side item".

## 3. Data

**Streams.** The nine syn-dev evaluation streams written by `examples/nov30/common/prepare_streams.py` (EVS 13.2 kbps SWB, `EVS_cod -q -max_band SWB 13200 32`, −20 dBFS). The files are listed explicitly, never globbed. Each SHA-256 equals `npz_sha256` in `work/phase1/streams/receipt.json` and is pinned in the manifest.

| Source | Kind | Frames (s) | File SHA-256 |
|---|---|---:|---|
| `work/phase1/streams/eval/librivox-en-spc160-anticipation.npz` | speech | 2,422 (48.4) | `b63c93c1…` |
| `work/phase1/streams/eval/librivox-en-spc160-duringmusic.npz` | speech | 2,284 (45.7) | `e82f2824…` |
| `work/phase1/streams/eval/librivox-en-spc160-withaflower.npz` | speech | 2,412 (48.2) | `6ea7cb86…` |
| `work/phase1/streams/eval/librivox-ko-hyun-01.npz` | speech | 7,500 (150.0) | `23e3759f…` |
| `work/phase1/streams/eval/librosa-brahms.npz` | music | 2,292 (45.8) | `e06838c0…` |
| `work/phase1/streams/eval/librosa-fishin.npz` | music | 4,500 (90.0) | `7da4d352…` |
| `work/phase1/streams/eval/librosa-vibeace.npz` | music | 3,073 (61.5) | `728e35f5…` |
| `work/phase1/streams/eval/nov27-programme.npz` | music | 1,500 (30.0) | `932ac653…` |
| `work/phase1/streams/eval/wangjaesan-02-seashore.npz` | music | 7,500 (150.0) | `fb2e422c…` |

Full hashes are in `scripts/fill_lib.py` (`SOURCE_SHA256`) and in the manifest. Speech means a name starting with `librivox` (A1's rule). The unit of analysis is the source. Every median is over the 4 speech or the 5 music sources.

**Nothing else is read by the registered run.** No DEV or TEST capture, no key file, no syn-test source, no transfer data. Code checks also read two prior-pool streams: `work/phase1/streams/prior/librivox-ko-hyun-02.npz` (`4ff65bb2…`) and `work/phase1/streams/prior/wjs-01-happy-country.npz` (`1b163507…`).

**Mode mix.** These are input properties, counted in this design phase from the clear mode bytes only.
- **Music:** role 1 is 94–100% MDCT (TCX20/HQ) in all five sources (brahms 95%, fishin 95%, vibeace 94%, nov27 98%, seashore 100%). Role-1 ACELP-core frames (INA included) are 0–6%.
- **Speech:** role 1 is 1–4% MDCT.
- **Roles 2–3** follow the same mix. In speech, 96–100% of their frames are ACELP-core (INA included), and 17–38% are INA. In music they are 94–100% MDCT.
- No frame of the nine streams has an unknown mode index (21–28).

## 4. Method

**Harness.** `scripts/fill_lib.py` is a copy of A1's `steady.py`.
- These parts are verbatim, and the code check proves it: the constants, the A1 strategy function (renamed `a1_strategy_frames`), `decode` (stock `EVS_dec -q 32`), `metrics`, and `equivalent_erasure`.
- `write_g192` is imported from `scripts/evs_candidates.py`, as A1 does.
- **Knowledge state of every group (A1's):**
  - role 0 exact;
  - role-1 j0–j4 exact;
  - role-3 j10 clear;
  - the clear mode byte (frame byte 0) known for every frame;
  - the 27 hidden bytes (role 1 j5–j10, role 2 j0–j10, role 3 j0–j9) set by the strategy.
- **Decoding.** Whole streams are decoded from reset and compared with the stored clean decode. Frames after the last full group are left as A1 leaves them: unmodified and decoded.

**Mode classes**, from the clear mode byte. The index is mode >> 3, and the table is `MODE_NAMES` from `scripts/build_mask_benchmark.py`, copied verbatim and checked, never imported.
- **MDCT:** index 29 or above (TCX20 if bit 2 is set, otherwise HQ).
- **ACELP:** index 20 or below. This covers GEN, VOI, TRA, AUD(GSC), INA(GSC) and the BWE variants. **INA** is the subset whose table name contains "INA". The task text says "ACELP (or inactive/INA)"; transition (TRA) and audio-GSC (AUD) frames are ACELP-core coder types, so they count as ACELP here (departure 11).
- **Unknown:** indices 21–28. These are treated as non-ACELP (concealed) and counted. None occur in these streams.
- The mode byte is clear on air for every frame of every role: the receiver reads it from a separate position in the data unit, outside the scrambled packet bytes (`scripts/kcbs_decode_audio.py`, `MODE_POSITIONS`).

**Strategies.** A "donor" is a frame the receiver knows at that byte position. Fills read a receiver view in which every hidden byte is scrambled. Class bits are the only truth used.

| Name | Role 1 | Roles 2–3 | Status |
|---|---|---|---|
| `conceal` | erased | erased | A1 row, reproduced (today's receiver without substitutes) |
| `r1_donor` | j5–j10 from the preceding frame (role 0), every mode | erased | A1 row, reproduced (**mode-blind fill**) |
| `r1_exact` | exact | erased | A1 oracle row, reproduced (reference only) |
| `r1_mode` | ACELP frames: j5–j10 from the preceding frame (role 0), as `r1_donor`; MDCT and unknown frames erased | erased | **mode-aware fill**, part (i) |
| `a3s_<class>` | as `r1_mode` | MDCT frames erased. ACELP frames are decoded with the class's mask bits exact; every other hidden bit comes from the buildable donor: role 2 j0–j4 from the role-1 frame just before it, role 2 j5–j10 from the same cycle's role-0 frame, role 3 j0–j9 from the following role-0 frame (the same cycle's role-0 frame in the last cycle of the stream) | part (ii), primary |
| `a3sr_<class>` | as `r1_mode` | as `a3s_<class>`, but every non-class hidden bit gets a wrong mask value: one uniform nonzero value over the non-class bits per (group, role, j), as A1's random strategies. 2 draws | part (ii), secondary comparator |

**Classes.** A class is a set of mask bits, known per (group, role, j). A mask byte is shared by a role's 15 frames, so a known mask bit is exact on every ACELP frame of that role. Bit b is value 1 << b, as in A1's bit flips.

| Class | Mask bits exact (per role 2 and role 3) | Exact bits per role | Source |
|---|---|---:|---|
| `fill0` | none | 0 | control: buildable fill alone |
| `ina_b1` | j2 bit 1 | 1 | memo "INA bit 1" |
| `j2hi` | j2 bits 5–7 | 3 | memo |
| `j2hi_inab1` | j2 bits 1, 5–7 | 4 | added: the union of the two smallest memo classes |
| `j0hi_j2hi` | j0 bits 5–7, j2 bits 5–7 | 6 | memo |
| `j2` | all of j2 | 8 | memo |
| `j0j2` | all of j0 and j2 | 16 | memo |
| `j0to4` | all of j0–j4 | 40 | memo |
| `acelp_exact` | every hidden byte | 88 (80 for role 3) | added ceiling (no `a3sr_` variant) |

**Small classes** are `ina_b1`, `j2hi`, `j2hi_inab1`, `j0hi_j2hi`, `j2` and `j0j2`, in that registered order (by exact bits per role). `j0to4` is the full early prefix. `fill0` is a control and `acelp_exact` a ceiling; neither is a class for the Stage 2 rule.

**Calibration.**
- **A1's grid:** decodes with i.i.d. random frame erasures at p = 0, 2, 5, 10, 25, 50 and 75%, 3 seeds each, with A1's seeding. The calibration is therefore identical to A1's, as control C1 checks.
- **Sensitivity grid:** 60, 65 and 70% (3 seeds each) added. The tcx20-value verifier showed A1's grid is coarse above 50%, where every music strategy here lies.
- **Equivalent erasure:** computed by A1's `equivalent_erasure`, on A1's grid for every decision and on the dense grid for sensitivity only. A value worse than the 75% point is infinite. In a difference, two infinite values count as 0.

**Seeds.**
- A1 rows and every erasure row: `default_rng([20261130, draw, Σord(source), Σord(strategy)])`, A1's formula.
- New strategies: `default_rng([20261201, draw, crc32(source), crc32(strategy)])`.
- Only `a3sr_` and the erasure rows use randomness.
- All other strategies are deterministic. A second draw would be bit-identical, and the construction check verifies determinism, so they run once.

**Metrics** (A1's, unchanged):
- ESR;
- segmental SNR;
- LSD below 8 kHz (`lsd_lo`) and above 8 kHz;
- overshoot;
- for speech, eSTOI (pystoi, extended) over the whole excerpt (`estoi`, the primary speech metric, A1's table column) and the median over 6 s windows.

For `a3sr_` rows, each source's metric is the mean of its two draws before any median is taken.

## 5. Run plan and run rules

**Plan per source** (`fill_lib.plan`, 59 decodes):
- 3 A1 rows;
- `r1_mode`;
- 9 `a3s_` rows;
- 8 `a3sr_` classes × 2 draws;
- 10 erasure levels × 3 seeds.

Total: 531 decodes over the nine sources.

**Run.**
```bash
PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3s-fill/scripts/run_fill.py --registered --workers 1
PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3s-fill/scripts/summarize_fill.py --registered
```
`--tmp DIR` sets where the temporary decoder files go (default: the system temporary directory).

**Run rules.**
- **Refusal (enforced).** The driver refuses unless the freeze conditions above hold. Sources are the nine above, by explicit path, each hash-checked again before it is read. Each source writes `results/registered/<source>.json` atomically and never overwrites one. The summarizer requires all nine files, with one manifest hash and one protocol hash, both equal to the committed files.
- **Pre-decode checks (enforced).** Before anything of a source is decoded, two things must pass on that source:
  - the construction checks: determinism; known bytes unchanged; no read of a hidden position in the receiver view; no use of truth beyond the class bits; class bits exact; erased frames exactly as defined; role 1 identical to `r1_mode` and, on ACELP frames, to A1's `r1_donor`;
  - the leak-test positive control: A1's `early_late_donor` must be flagged and `r1_donor` must pass.

  Otherwise nothing is decoded and `results/registered/<source>.FAILED.json` is written. The summarizer then writes a summary with both outcomes INVALID (section 8).
- **One process per decode.** BLAS threads are pinned to 1. 1 worker by default, at most 2.
- **Crashes and container restarts.** Every source is deterministic: fixed seeds, a fixed decoder binary and fixed inputs, all pinned. A crash therefore loses only the sources in progress, which have no file. The operator reruns the same command, which decodes only the sources without a file. This gives the same decoder output as one uninterrupted run, and metrics equal to within about 1e-16 (pystoi's floating-point noise, section 8). Every invocation appends start and end lines to `results/registered/run_log.jsonl`, and the write-up reports every restart. No completed source file is deleted, edited or rerun. Leftover `*.partial` files from an interrupted write are ignored and overwritten.
- **Who and when.** Any session, after the freeze commit and with the user's go-ahead. With 1 worker it can run beside E1 (section 14).

## 6. Part (i): mode-aware fill. Quantities and decision rule

**Primary statistics** (unrounded values):
- **Dm** = the median over music sources of [EE_lsd_lo(`r1_donor`) − EE_lsd_lo(`r1_mode`)], A1's grid, a paired per-source difference. A positive value means mode-aware is better.
- **Sa** = the median over the 4 speech sources of eSTOI(`r1_mode`).

Music sources whose `lsd_lo` calibration is non-monotone (control C2) are left out of Dm.

**Also reported:**
- **Cm** = the median music [EE(`conceal`) − EE(`r1_mode`)];
- A1's style of difference, the difference of the two strategies' medians;
- the number of music sources where mode-aware is better;
- the paired speech eSTOI difference, mode-aware minus mode-blind, per source and its median;
- a source-resampling bootstrap 95% interval for Dm (descriptive, coarse with 5 sources);
- Dm on the dense grid;
- per source and in medians, for `conceal`, `r1_donor`, `r1_mode` and `r1_exact`:
  - speech eSTOI, eSTOI over 6 s windows, and equivalent erasure (eSTOI and LSD);
  - music equivalent erasure (LSD < 8 kHz, and ESR);
- the role-1 mode census, and the role-1 ACELP frames whose donor is an MDCT frame.

The rows are evaluated in this order: INVALID first, then INCONCLUSIVE_CAL, then the three ship rows, which are mutually exclusive.

| Outcome | Condition | Consequence |
|---|---|---|
| **SHIP** | Dm ≥ 3.0 and Sa ≥ 0.48 | Recommend the mode-aware fill as the receiver default. The change to `scripts/kcbs_decode_audio.py` / `partial_frame_quality.py` is a separate, reviewed change, not made by this study. It becomes the no-recovery baseline for A3 value comparisons in speech and music. |
| **NO_SHIP_MUSIC** | Dm < 3.0 (Sa any) | The receiver keeps the mode-blind fill. The baselines stay as in A1: the role-1 neighbour fill for speech, concealment for music. Dm is reported: "small gain, below threshold" if 0 < Dm < 3, "no gain" if Dm ≤ 0. |
| **NO_SHIP_SPEECH** | Dm ≥ 3.0 and Sa < 0.48 | Not shipped. The receiver keeps the mode-blind fill, and the speech cost of concealing role-1 MDCT frames is reported. A content-switched policy needs its own registration. |
| **INCONCLUSIVE_CAL** | `lsd_lo` calibration non-monotone in 2 or more music sources | No ship decision. The receiver keeps the mode-blind fill. A denser-calibration repeat may be registered. |
| **INVALID** | control C1 or C4 fails, or any source fails its pre-decode checks | No decision (section 8). |

**Flags, which never change the outcome but must appear in the headline of any write-up:**
- Cm ≤ −3: mode-aware is worse than all-conceal on music;
- the A1-style difference of medians falls on the other side of 3 points from Dm;
- the dense grid gives a different outcome from A1's grid.

**Expected from A1's receipts, stated before the run.**
- Music role 1 is 94–100% MDCT, so on music `r1_mode` is close to `conceal`.
- In A1's `steady.json`, `r1_donor` − `conceal` per music source is: brahms +4.05, fishin +0.65, vibeace −2.33, nov27 +3.52, seashore +5.85. The median is 3.52.
- So Dm is expected near the 3-point threshold. The outcome will turn on the few role-1 ACELP frames in music (0–6%).
- **Speech.** A1's `r1_donor` gives per-source eSTOI 0.478–0.505 (median 0.490), and `r1_mode` differs from it only on the 1–4% of role-1 frames that are MDCT. So Sa is expected near A1's 0.490, close to the 0.48 line. On the prior-pool code-check slice, whose role 1 is 11% MDCT, `r1_mode` was 0.02 below `r1_donor`.
- The memo's 3-point threshold was itself set after A1's 68% against 64% was known.

## 7. Part (ii): A3.S Stage 1. Quantities and decision rule

**Primary statistic.** E(c) = the median over the 4 speech sources of eSTOI(`a3s_<c>`), whole excerpt.

**Also reported, for every class and both fill kinds:**
- speech eSTOI per source and the median;
- eSTOI over 6 s windows;
- speech equivalent erasure (eSTOI and LSD < 8 kHz);
- the eSTOI gain over `r1_mode` (paired, per source, and its median), for both fill kinds;
- music equivalent erasure (LSD < 8 kHz) and its paired change against `r1_mode`, which is descriptive.

**Fill diagnostics, without decoding**, on role-2/3 ACELP frames per role:
- the share whose donor has the same coder family;
- per j, the share where the buildable fill equals the true byte;
- the shares where it equals the true j0 and j2 bits 5–7, and the true j2 bit 1.

INVALID is evaluated first; the other rows follow in table order.

| Outcome | Condition (evaluated in this order) | Consequence |
|---|---|---|
| **FILL_SUFFICES** | E(`fill0`) ≥ 0.60 | No hidden-byte recovery is needed for the 0.60 line. Stage 2 is not run. The roles 2–3 ACELP fill becomes a receiver candidate for its own registered test. |
| **STAGE2_PILOT (class X)** | some small class has E ≥ 0.60; X is the first in the registered order | X is the Stage 2 target. Next is a separately registered syn-dev pilot in the true geometry, testing whether X can be told apart from receiver-available evidence. Stage 2 runs only if that pilot passes (memo section 4). Every class reaching 0.60 is listed. |
| **DROP_J0TO4_ONLY** | no small class reaches 0.60, E(`j0to4`) ≥ 0.60 | Drop speech hidden-byte recovery (memo kill). A3.S closes, and speech stays at the no-recovery baseline. |
| **DROP_NONE** | E(`j0to4`) < 0.60 as well | Drop speech hidden-byte recovery. A3.S closes. The contrast with A1's oracle-donor (0.758) and random-late (0.717) rows is reported. |
| **INVALID** | control C1 or C4 fails, or any source fails its pre-decode checks | No decision (section 8). |

**Flags, which never change the outcome:**
- **Wrong-mask rest beats the donor fill** by 0.03 eSTOI or more for a class. A Stage 2 pilot, if any, must then compare both fills.
- **A small class reaches 0.60 only with the wrong-mask rest.** The registered gate is not met. Stage 2 stays gated, and adopting another fill needs a new registration.
- **The target class worsens median music** equivalent erasure by 3 points or more against `r1_mode`. The pilot registration must then include a music guard.

`acelp_exact` is reported as the ceiling for any role-2/3 ACELP recovery under this policy.

## 8. Controls

| Control | Test | If it fails |
|---|---|---|
| **C1 · A1 reproduction** | Every `conceal`, `r1_donor` and `r1_exact` row, and every A1-grid erasure row, of all nine sources, equals A1's `steady.json` on every raw metric and A1-grid equivalent erasure, within 1e-6 absolute. Decoder output is bit-exact, but pystoi's eSTOI varies at about 1e-16 between identical runs (seen in the code checks), hence a tolerance rather than equality | **INVALID**: the run is not in A1's units. Investigate before any decision |
| **C2 · Calibration monotone** | A1's rule, per source and metric | That metric is withdrawn for that source, as in A1. For music `lsd_lo`, part (i) uses the remaining sources, and 2 or more withdrawals give INCONCLUSIVE_CAL. Speech decisions use raw eSTOI and need no calibration |
| **C3 · Construction** | The pre-decode checks of section 5, plus the leak-test positive control, on every source | The source is not decoded. The summarizer writes an **INVALID** summary that lists the failing checks |
| **C4 · Zero change** | Every `erasure_0` decode is sample-identical to the stored clean decode | **INVALID** |

## 9. Every reported quantity (all from `summarize_fill.py`; anything else is labelled exploratory)

**Controls:**
- C1: values compared, the largest deviation and where it occurs, missing rows;
- C2: the monotone flags for every source and metric;
- C3: per-strategy check results;
- C4: identity flags.

**Part (i):**
- the outcome and its consequence;
- Dm, Sa, Cm, A1's style of difference, the number of music sources where mode-aware is better, the paired speech eSTOI difference, and the bootstrap interval for Dm;
- the dense-grid Dm and outcome;
- the per-source table of section 6;
- the flags.

**Part (ii):**
- the outcome, the target, and every class reaching 0.60;
- E(c) and the wrong-mask E(c) for every class, per source and in medians;
- the base eSTOI (`r1_mode`) and the paired gains over it, per source and in medians, for both fill kinds;
- the median music change against `r1_mode`;
- the fill diagnostics;
- the flags.

**Strategy table.** For every strategy: speech eSTOI, 6 s eSTOI, equivalent erasure (eSTOI, LSD) and music equivalent erasure (LSD, ESR), as medians, on A1's grid and on the dense grid.

**Per source:**
- every strategy's draw-averaged raw metrics and equivalent erasures;
- the mode census;
- the run time of every decode.

**Provenance:** the manifest and protocol hashes, the git HEADs, the versions and the preflight receipt.

## 10. Departures from the next-steps memo (and from the task text that set up this track)

1. **"Previous frame."** The fill takes j5–j10 from the preceding frame of the same cycle, which is the role-0 frame. That is what A1's `r1_donor` and the receiver's `role1_donor` do; the memo says "the previous frame". The task text said "the previous frame of the same role". A previous role-1 frame's j5–j10 are hidden themselves, so that reading is not receiver-buildable.
2. **The comparator.** The mode-blind comparator is `role1_donor` (A1's `r1_donor`), not `role1_smooth`. The receiver uses `role1_smooth` by default for runs of 60 groups or fewer; it is a per-group search that A1's harness does not implement. This is a limit.
3. **"3 points" made precise.** It is the median of paired per-source differences in A1-grid equivalent erasure (LSD < 8 kHz), unrounded. The A1-style difference of medians is reported beside it.
4. **"2 draws".** Deterministic strategies run once, because a second draw is bit-identical, as checked. Two draws are used where there is randomness: the `a3sr_` arm. Calibration keeps A1's 3 seeds.
5. **Added rows:**
   - the `fill0` control;
   - the `j2hi_inab1` union class;
   - the `acelp_exact` ceiling;
   - the `a3sr_` wrong-mask comparator;
   - the `r1_exact` reference;
   - the dense-calibration sensitivity grid.

   Two of them can change a decision: `fill0`, which decides FILL_SUFFICES, and `j2hi_inab1`, one of the six small classes. The others are reported only.
6. **Classes are mask bits per role, not per frame.** "INA bit 1" means j2 mask bit 1 of the role, exact on all of the role's ACELP frames (it only matters on INA frames, per A1). j2 and j0 bits 5–7 likewise apply to INA frames too.
7. **Role 1 in part (ii)** is in the mode-aware state; the memo does not say. Roles 2–3 MDCT frames are concealed in every `a3s_` and `a3sr_` strategy.
8. **The last cycle of each stream.** Role 3 takes its donor from the same cycle's role-0 frame there, because no following frame lies inside the full groups.
9. **Compute.** 1 worker and about 15 CPU-minutes (section 14), against the memo's "2 workers, under 1 CPU-hour".
10. **Not run here.** The syn-dev pilot that the memo's Stage 2 gate also needs ("the class can be told apart") is not part of this study.
11. **What counts as ACELP.** The memo and the task text say "ACELP/INA". Every ACELP-core coder type in the mode table counts, which includes transition (TRA) and audio-GSC (AUD) frames, not only GEN, VOI and INA.
12. **"0.60" made precise.** It is the median over the 4 speech sources of whole-excerpt eSTOI (A1's speech column), unrounded, with the class's mask bits exact and the buildable donor fill for every other hidden bit. The 6 s window median is reported, not used.

## 11. Prior uses of the data (this is not held-out data)

**Every stream is development data used before this study:**
- A1's impulse and steady-state runs (all nine);
- A2's identifiability ladder (22 groups from these nine);
- the mask benchmark's syn-dev split;
- the round-1 and round-2 TCX20 studies (the five music sources, now spent for A3.1-T v2);
- the tcx20-value study and the HQ value studies, both in A1's harness on all nine.

So every result here is a development measurement. Its decisions choose a receiver default and gate a further pilot. Neither is a held-out claim.

**What this design phase looked at:**
- A1's published per-source rows (`steady.json`) for `conceal`, `r1_donor`, `r1_exact`, `early_late_donor` and `early_late_rand`, which give section 6's expectation;
- A1's impulse bit-flip medians for the ACELP families (`impulse-analysis.json`);
- the mode census per role of the nine streams, from the clear mode bytes only (column 0 of `frames`; no decoding, no hidden byte);
- the A1 reproduction (section 13): A1's three published strategies and A1's 21 calibration decodes on the whole `nov27-programme` and `librivox-en-spc160-duringmusic` streams.

**Disclosure: the A1 reproduction ran on whole eval streams.** The design-phase rule allowed code checks on tiny inputs only. The reproduction decoded two whole eval streams (30 s and 46 s), though only with strategies whose values A1 had already published. It matched `steady.json` to within 1.4e-14 on every compared value. So it revealed nothing beyond A1's receipt, apart from per-decode timings. No new strategy (`r1_mode`, `a3s_`, `a3sr_`, the dense calibration points) has been decoded on any eval stream.

**The code checks did decode every new strategy on the first 10 groups (12 s) of two prior-pool streams**, and those values are in `results/codecheck_*`. They come from different sources (the prior pool), but they were seen before registration and are stated here so that no one mistakes them for a prediction made blind. They are CODECHECK values, not results:
- **speech** (`librivox-ko-hyun-02`, whose role 1 is 11% MDCT, more than any eval speech source):
  - `r1_mode` 0.454 against `r1_donor` 0.474;
  - `fill0` 0.369, below `r1_mode`;
  - small classes from 0.371 (`ina_b1`) to 0.529 (`j0j2`);
  - `j0to4` 0.646 and `acelp_exact` 0.768;
- **music** (`wjs-01-happy-country`): `r1_mode` was close to `conceal`.

The classes and thresholds come from the memo. The 59-row plan in the current scripts is identical to the plan in the earliest preserved code-check output (`results/attempt1-stale/codecheck_prior-speech-10g.json`, from the previous attempt at this design, which a container restart killed). This attempt changed no class, threshold, fill or ordering. It changed only the run rules, the summarizer's provenance and INVALID handling, the reported quantities, and the protocol text.

## 12. Known limits

- **Synthetic encodes.** The nine sources are synthetic encodes, and families are confounded with content: MDCT comes from music, ACELP from speech.
- **Speech share.** The broadcast is about 35% ACELP-family. The speech sources are 96–100% ACELP-core, so speech results apply to speech programmes, not to the broadcast mix.
- **eSTOI** ignores everything above 8 kHz. No listening test is done.
- **Steady state.** Every group is assumed keyed. Role 3's following role-0 donor lies in the next group for one of its 15 frames (the frame in the group's last cycle), which needs that group's key on air.
- **Classes are oracle bits.** Stage 1 prices exact bits only; whether a receiver can find them is Stage 2's pilot.
- **The 0.48 and 0.60 thresholds and the 3-point margin** come from the memo. They were set after A1's results were known.

## 13. Code checks before registration

The code checks below ran on 2026-12-01 between 02:20 and 02:40 UTC, on commit `0394a2a` plus the uncommitted changes to this folder. They used 1 process with BLAS threads pinned to 1, beside E1, without touching it. Every output is in `results/`, and none is a registered measurement. The outputs of the previous attempt that predate its last script edits are kept in `results/attempt1-stale/` and superseded.

1. **Static checks** → `results/codecheck_static.json` (`scripts/codecheck.py static`). All passed.
   - **Copies:**
     - the AST of the copied A1 functions (`strategy_frames` as `a1_strategy_frames`, `decode`, `metrics`, `equivalent_erasure`) and constants equals `steady.py`'s;
     - `write_g192` is the same object as `scripts/evs_candidates.py`'s;
     - the copied `MODE_NAMES` and `mode_family` equal `scripts/build_mask_benchmark.py`'s, read through the AST without importing or running that module, on all 256 mode bytes.
   - **Construction checks** on two whole prior-pool streams (`librivox-ko-hyun-02`, 7,500 frames; `wjs-01-happy-country`, 6,000 frames), for all 59 plan rows each:
     - every property held;
     - A1's strategies, including 5 that are not in the plan, are bit-identical to the original `steady.strategy_frames`;
     - the leak-test positive control flagged `early_late_donor` and passed `r1_donor`.
   - **Mutation tests.** Four deliberately broken builders were all caught, each by its intended property:
     - reading a hidden receiver-view byte (`no_rx_leak`);
     - copying a truth byte (`no_truth_leak`);
     - forgetting to conceal role-1 MDCT frames (`erase_set`);
     - taking class bits from the donor (`class_exact`).
   - **Decision self-test.** Synthetic tables reach every outcome of both rules, at and around each threshold, including an infinite equivalent erasure and one or two withdrawn calibrations. A synthetic registered folder with one `FAILED` source gives INVALID for both parts, and a missing source is reported as missing.
   - **Refusals.** The registered driver's gate refused (no manifest; files modified since HEAD). The registered summarizer refused twice: with no registered files, and separately at its provenance gate. No `results/registered/` folder exists.
2. **Pipeline check on tiny prior-pool slices** → `results/codecheck_prior-speech-10g.json` and `results/codecheck_prior-music-10g.json`, from `run_fill.py --codecheck NAME --pool prior --source S --groups 10`.
   - All 59 plan rows were decoded on the first 10 groups (600 frames, 12 s) of `librivox-ko-hyun-02` and `wjs-01-happy-country`, against the decode of the unmodified slice. The construction checks passed first, on the slices.
   - Wall time 32.6 s (speech) and 15.0 s (music).
   - The summarizer ran on both → `results/codecheck_summary_prior.json`, labelled CODECHECK. Its values are listed in section 11. They are not results.
   - Against the previous attempt's run of the same plan (on an earlier `fill_lib.py`), all 59 rows had identical ESR, LSD, segmental SNR and overshoot, so the decoder output was the same. eSTOI differed by at most 2.2e-16.
3. **A1 reproduction (C1, C4)** → `results/codecheck_a1repro.json`, from `results/codecheck_a1repro-nov27.json` and `results/codecheck_a1repro-duringmusic.json` (`run_fill.py --codecheck NAME --pool eval --source S --a1-only`).
   - It ran in the previous attempt, on the current `scripts/fill_lib.py` (SHA-256 prefix `eb61ce71`, recorded in those files), and it was not rerun.
   - Only A1's three published strategies and A1's 21 calibration decodes ran, on the whole `nov27-programme` and `librivox-en-spc160-duringmusic` streams, compared with A1's `steady.json`.
   - C1 passed: 240 and 312 values compared, largest deviation 0 and 1.4e-14, no missing rows. C4 passed: every `erasure_0` decode was sample-identical to the stored clean decode.
   - Section 11 discloses that these were whole eval streams.

Not run: no new strategy on any eval stream, and nothing with `--registered`.

## 14. Reproduction and run time

- **Rebuild:**
  - the EVS reference: TS 26.443 16.3.0, `26443-g30.zip`, SHA-256 `ca1db258…`;
  - `EVS_dec`, SHA-256 `3e81f982…`, the benchmark registration's binary;
  - the streams, with `examples/nov30/common/prepare_streams.py work/phase1/streams`.
- **Freeze** (the operator, with the user's go-ahead):
  1. `python3 examples/dec01/a3s-fill/scripts/preflight.py --write`;
  2. commit this folder's protocol, scripts and `MANIFEST.sha256`;
  3. `python3 examples/dec01/a3s-fill/scripts/preflight.py` must report no mismatch.
- **Run time at 1 worker: about 14 CPU-minutes (range 12–25).**
  - Measured rates, full-stream decodes during the A1 reproduction, with E1 using 3 of the 4 cores:
    - music, 0.0151 s per audio-second per decode (nov27: 24 decodes of 30.0 s in 10.9 s);
    - speech with eSTOI, 0.0267 s per audio-second per decode (duringmusic: 24 decodes of 45.7 s in 29.3 s).
  - The plan is 59 decodes per source, over 377.3 s of music and 292.4 s of speech. That gives 377.3 × 59 × 0.0151 ≈ 337 s for music and 292.4 × 59 × 0.0267 ≈ 461 s for speech, about 800 s in all.
  - The construction checks add about 10 s. They take about 4 s for two whole prior streams.
  - The longest source, `librivox-ko-hyun-01` (150 s of speech), takes about 4 minutes.
- **Summary.** The summarizer takes seconds.
