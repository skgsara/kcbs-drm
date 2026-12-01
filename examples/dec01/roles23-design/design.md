# Design note: TCX20 roles 2–3 (role 3 anchored to the following role 0, then role 2)

**Status.** Design note for the next-steps memo, section 3 step 6 and section 4 (2) (`docs/next-steps-memo-2026-12-01.md`). **It is not a registration and not a registration draft.** No registered run was made, and nothing here is a registered result. The six checks in `results/exploratory_*` are exploratory development evidence on the ten spent round-2 syn-dev sources (section 11). Revised on 2026-12-01 after the adversarial design review (`design_review.json`), and again (round 2) after an independent check of that revision, under the operator's round-2 decisions, and a third time (round 3, before any freeze) after the second independent check; every finding and what changed is listed in section 16 (round 2 in section 16.2, round 3 in section 16.3). Round 3 also corrects a round-2 claim: an out-of-range LSF fill does **not** make the decoder conceal the following frame (section 2 point 1). Written and revised while E1 (`examples/dec01/a3t-v2-e1`) was running; nothing in E1's folder or processes was touched.

A registration drafted from this note is a draft until the operator commits its `MANIFEST.sha256`; this note writes no manifest.

**Bottom line.**
- **Expert question 1: yes, for the integer spectrum.** At 13.2 kbps SWB, a TCX20 frame's integer quantised spectrum, including its ctx-HM context, is a function of that frame's 264 bits alone (section 2). `dec_prm()` does read decoder state, but only for windowing and concealment (the `last_core` update and the overlap-mode state), never for `lg`/`lgFB`, ctx-HM or the arithmetic-coded lines. The decoded LSF values and the PCM do depend on earlier frames. Caveat for broadcast: after a DTX/SID frame `last_core` can differ from the transmitted bit; on the syn-dev validation streams LIGHT equals STREAM, so it had no effect there.
- **At role level, 14 of the 40 bits of j0..j4 never change the spectrum or the gate: j0 bits 2–7 and all of j1** (791 of 791 role-3 roles, `results/exploratory_role_visibility.json`). The mask byte is shared by the role's 15 frames, so visibility must be judged per role. The other 26 bits are visible in nearly every role: j0 b0–b1, j2 b7, j3 and j4 in 791/791; j2 b0–b6 in 693–776 roles per bit (780/791 have at least one visible), mostly through LTP-off frames, where those bits are IGF or ctx-HM-index bits rather than LTP lag and gain. The pre-review figure "about 16 invisible plus 5.4 header-only bits" was a per-frame figure and is withdrawn.
- **The 14 bits are invisible to the spectrum, not to the decoder.** The reference decoder's LSF LVQ index-range check (`BER_detect` in `lsf_end_dec`, after the point where the probe stops) is exact and frame-local, and j1 sits in the range-checked part of the index. On the spent sources it removes on average 1.4 of the 14 bits per role, pins the safety-net flag (j0 b2) in 492 of 791 roles, and never excludes the truth (0/791). All 40,264 genuine TCX20 frames are in range (`results/exploratory_lsf_lvq_range.json`).
- **An out-of-range LSF fill is not a harmless guess: it puts the filled frame on the decoder's bit-error path.** The decoder zeroes that frame's LVQ codevector, so its LSFs, and through the AR predictor memory the LSFs of the frames after it up to the next safety-net frame, are decoded from a residual no genuine stream produces; `BER_detect` is raised for the rest of that frame (section 2 point 1). **Round 3 corrects round 2 here:** the flag does not reach the following frame, because every frame reader clears it before the next frame is decoded, so the following frame is not concealed. Unconstrained fills would hit this often: a uniformly random 14-bit fill is out of range with probability 0.56 (mean over role-3 roles), and a per-frame neighbour copy puts at least one frame out of range in 499 of 791 roles (63%). **Every I fill is therefore drawn from the LVQ-admissible set under the committed V** (section 6.4).
- **The structured front end (option B) needs about 128 V-prefixes per role, not 32**: 2 (j2 b7) × 4 (LTP lag top-2 × gain top-2, needed in 780/791 roles) × 2 (j3 top-2) × 8 (j4 top-8). **The registration uses K ≤ 64, the memo's cap; every headline figure here is at K = 64.** At K = 64 (j4 top-4) the expected truth-in-set is about 0.66 × q3, where q3 is the j3 top-2 rate of a prior that does not exist yet, and the 27 of 791 roles whose j2 b0–b6 are visible but have no LTP ranking count as misses (section 6.2). **The front end probably cannot reach 70% at K ≤ 64** without a cheaper j2/j3 resolution, such as continuity pre-pruning (option D) or a truncated-suffix gate once the checkpointed probe (option C) exists. Measured honestly, it will most likely land in the 40–70% redesign band. K = 128 is costed only as an alternative; it would break the memo's cap and so be a departure needing the owner's OK (sections 9, 12).
- **The memo's anchor holds up in an oracle-prefix check.** Scored against the following role 0, role-3 continuity ranks the true byte about as well as role 1 does against its same-cycle role 0: top-1 0.55 / 0.75 / 0.83 / 0.78 / 0.65 for j4–j8, against 0.50 / 0.80 / 0.85 / 0.78 / 0.73 (40 groups). The same-cycle role 0, 60 ms away, is weaker (0.38–0.70).
- **The exact gate cannot validate a j0..j4 prefix by itself.** With random later bytes, 0 of 2,000 suffixes passed all gate frames, under every hypothesis, the true one included. After the full j5..j9 search, **27 wrong visible prefixes kept no gate survivor (one-sided 95% upper bound about 10.5% per prefix), plus 1 wrong prefix that is spectrum-identical to the truth** (WG in wjs-07 g21 differs from it only in a role-invisible bit, so its empty pool only mirrors the truth's empty beam). 7 of the 27 are near-equivalent: the adjacent LTP lag (4), or the other gain index on the same side of the ctx-HM threshold (3). That is 4 clustered roles. It cannot bound the per-role leak when a role searches K × 5 wrong beam prefixes, so the leak is a measured, gating quantity (arm W).
- **Price:** about 14.5 s per V-prefix on one probe process (measured; split, by decode counts, into 3.0 s for the j5→j7 beam and 11.5 s for the (j8, j9) enumeration part, one model in every row of section 12). At K = 64 that is about 15.5 min per role, so the blind arm alone is about 39 CPU-h for 150 roles and a role-3 registration about 63.5 CPU-h (about 21 h on 3 workers; arms I and V, exploratory value pricing on the spent nov27-programme, are costed outside this total). That is about 1.8 times the 36 CPU-h (12 h on 3 workers) budget used here, so this note recommends building the checkpointed TCX20 probe (option C) before any roles 2–3 registration (about 23 CPU-h with C), with option D as a measured arm if the estimate is still above budget (section 12). The K = 128 alternative would cost about 110 CPU-h.

## 1. Questions

1. **Expert question 1** (memo section 6): is a TCX20 frame's integer spectrum, including its ctx-HM context, a function of that frame's bits alone? Which fields do j0..j4 carry? Which codec constraints could pin them without audio? Answered in sections 2–4.
2. **Front end:** how can the true j0..j4 reach a small handed-on set? What does that set cost, and how should the 70% / 40% kill rule be stated? Design in section 6.2; the measurement is left to a future registration.
3. **Role 3, then role 2:** which rule, arms and controls, and which decision rules cover every outcome? Sections 6.3–8.

Out of scope: any registered measurement, HQ frames (A3.H), j10 for role 2, and broadcast data. This note opened no DEV or TEST capture or key file.

## 2. Expert question 1: the answer and the evidence

**Answer.** At 13.2 kbps SWB (12.8 kHz core, IGF on), the TCX20 parse is a deterministic function of the frame's own 264 bits, given the fixed codec configuration. The parse covers every `dec_prm()` field, the arithmetic-coded integer lines `x[0..lgFB)` with their signs and escape LSBs, the residual-quantisation bits, and the ctx-HM configuration that reorders the arithmetic coder's contexts.

`dec_prm()` does read decoder state in two places, and neither reaches the integer spectrum:
- **`last_core`** (`lib_dec/dec_prm.c:279-282`): the transmitted `last_core_bs` overwrites `st->last_core` unless the previous frame had `last_total_brate == 0` and `clas_dec != VOICED_CLAS`. `st->last_core` drives windowing, transition handling and concealment. `lg`/`lgFB` (`:657-668`), whether the ctx-HM flag is read (`:695`) and the IGF grid (`:722-724`) all use `last_core_bs`, the transmitted bit.
- **Overlap-mode state** (`:305-320`): `tcx_last_overlap_mode` is set from `st->last_core` and the previous `tcx_curr_overlap_mode`. It shapes the window only.

Neither changes the integer spectrum on syn-dev, where LIGHT (decoder reset every frame) equals STREAM (persistent decoder). **Broadcast caveat:** after a CNG/DTX frame `last_core` can differ from `last_core_bs`. That affects windowing and concealment, not the parse, but a broadcast registration that ever meets SID frames must report them.

**Source reading.** The reference tree is `work/ref/evs/src/c-code`, TS 26.443 16.3.0.

| Item | Where | Why it is frame-local |
|---|---|---|
| LTP state reset each frame | `lib_dec/dec_prm.c:139-140` | `st->tcx_hm_LtpPitchLag = -1; st->tcxltp_gain = 0` at the start of every `dec_prm()`: no stale lag or gain carries over |
| TCX-LTP parameters read every TCX20 frame | `dec_prm.c:636-650`; `lib_com/core_com_config.c:290-302`; `lib_com/tcx_ltp.c:462-515` | `tcxltp = (sr_core <= 25600)` is true at 12.8 kHz. The LTP flag, 9-bit lag and 2-bit gain are read from this frame. The gain is `(idx+1) × 0.15625` (`tcx_ltp.c:495`). `tcx_hm_LtpPitchLag` is recomputed from them, or set from `pit_max` with gain 0 when LTP is off |
| ctx-HM flag and index | `dec_prm.c:695-713`; `lib_dec/ari_hm_dec.c:19-38`; `lib_com/ari_hm.c:77+` | The flag is read only if this frame's `last_core_bs` is not ACELP. `DecodeIndex` reads `NumRatioBits[..][LtpPitchIndex]` bits when this frame's lag is > 0 and its gain > `kLtpHmGainThr` (0.46, `lib_com/cnst.h:1850`), else 8 bits. The gain enters only through this threshold, so gain indices {0, 1} and {2, 3} are spectrum-equivalent pairs. `ConfigureContextHm(lgFB, nbits_tcx, index, LtpPitchLag)` uses only frame-local values |
| `last_core_bs` | `dec_prm.c:270` | Read from frame bit 8 |
| IGF | `dec_prm.c:722-724`; `lib_dec/igf_dec.c:687` | `IGFDecReadLevel`/`IGFDecReadData` are called with `isIndepFrame = 1`, "arith dec force reset" |
| TNS off | `core_com_config.c` `getTnsAllowed` | With IGF on, TNS needs `bitrate > HQ_16k40` (16,400) |
| LPC-shaped arithmetic coder off | `dec_prm.c:687`; `core_com_config.c` `getCtxHm` with `LPC_SHAPED_ARI_MAX_RATE = ACELP_9k60` (`cnst.h:806`) | ctx-HM is on, and the envelope-based coder is used only at ≤ 9.6 kbps |
| Spectrum decoder | `dec_prm.c:747`; `lib_dec/ACcontextMapping_dec.c` | `ACcontextMapping_decode2_no_mem_s17_LC` is the "no_mem" variant. It reads `st` only for the bit pointer and `BER_detect` |

**Empirical evidence:**
- **LIGHT equals STREAM.** LIGHT decodes each frame from the pristine post-INIT state. It equals STREAM in every probe field on all 1,877 TCX20 frames of three streams (`work/a3h/tcx20/probe/README.md`, Validation; `examples/nov30/a3h/tcx20/README.md` section 2).
- **Reproduced.** E1 and v2 rely on the same LIGHT decode, and v2's environment checks reproduced it (`examples/dec01/a3t-v2/protocol.md` section 9).
- **Invisible bits, at role level (this note).** Randomising the 14 bits j0 b2–b7 and j1 left `x` and the gate outcome identical on every TCX20 frame of 4 of 4 role-3 cases (`results/exploratory_prefix_gate.json`, `Tinv_*`). Flipping each of them alone on all of a role's frames changed `|x|` and the gate in 0 of 791 roles (`results/exploratory_role_visibility.json`).

**What is *not* a function of the frame's bits alone** (each matters for the design):
1. **Decoded LSF / LPC values.** The 31-bit LSF field is "MSVQ-MA" by function name (`lsf_msvq_ma_decprm`, `lib_dec/lsf_msvq_ma_dec.c:20-104`). For TCX20 at 12.8 kHz it is in fact predmode 2, LVQ mode 11 (`lib_com/rom_com.c:9469-9475`; confirmed by calling `find_pred_mode` in `scripts/lvq_range_harness.c`): a 1-bit safety-net flag, then 30 bits. With the flag set (safety net), the 30 bits are a 4-bit MSVQ index and a 26-bit LVQ index (15 + 11 bits); with it clear (AR), a 30-bit LVQ index (15 + 15 bits) and the LSFs are AR-predicted from the previous frame (`lib_dec/dlpc_stoch.c:66-71`, `lib_dec/lsf_dec.c:430-470`). On syn-dev 71.5% of TCX20 frames are AR (`exploratory_structure.json` C).
   - **Three consequences:**
     - LSF continuity for role 3 can be scored on decoded values only together with a hypothesis for role 2, or on safety-net frames.
     - Role 0's decoded LPC depends on role 3's LSF bits whenever role 0 is AR-predicted, and so on down the chain (role 1, role 2, ...) until the next safety-net frame. So a wrong LSF fill in role 3 also degrades exact frames. That needs pricing (section 6.4, arm I).
     - **An out-of-range LSF fill puts the filled frame on the decoder's bit-error path; it does not conceal the following frame** (round 3 corrects round 2, which said it did). If a fill makes the LVQ index out of range (point 3), `decode_indexes` zeroes the LVQ codevector and returns 1 (`lib_com/mslvq_com.c:232-237`), and `deindex_lvq` passes the flag on (`:335`, `:352`). `vq_dec_lvq` keeps the MSVQ stages and adds the zeroed codevector (`lib_com/lsf_tools.c:1016-1030`). `lsf_end_dec` ORs the flag into `st->BER_detect` (`lib_dec/lsf_dec.c:454-466`) and, after sorting and the stability reorder, stores the resulting LSFs in the AR predictor memory (`lsf_dec.c:495-501`). `lsf_end_dec` runs inside `lpc_unquantize` (`lib_dec/dec_LPD.c:271/277`), after that frame's own `BER_detect` test (`dec_LPD.c:127`), so the frame is decoded through to its output with an error-path LSF set, and later stages of that frame that read the flag (for example the FD-CNG noise-estimate update, `lib_dec/fd_cng_dec.c:305`) see it set. **The flag does not survive into the next frame.** Every frame reader clears it before the next frame is decoded (`read_indices`, `read_indices_mime`, `read_indices_from_djb`: `lib_com/bitstream.c:1072`, `:1547`, `:2078`), and the stock decoder reads each frame before decoding it (`lib_dec/decoder.c:142-165`). A1's harness runs that stock `EVS_dec` (`work/a3h/a1-value/README.md:36`). So neither next-frame test acts on a flag left by the previous frame's `lsf_end_dec`: not the MODE2 test for a following TCX20 frame (`lib_dec/dec_acelp_tcx_main.c:289-304`, `concealWholeFrame = 1`), and not the MODE1 test for a following ACELP or HQ frame (`lib_dec/decision_matrix_dec.c:223-234`, `bfi = 1`). At 13.2 kbps the base mode is MODE1: `mdct_switching_dec` sets `mdct_sw_enable = MODE1` (`lib_com/bitstream.c:979-981`) and switches to MODE2 only when the read-ahead core is TCX20 (`:988-1001`). Both tests catch only flags raised while reading or parsing the frame itself. This is a source reading, not a decode test; section 14 asks for a decode check. **Every I fill is still drawn from the LVQ-admissible set under the committed V** (section 6.4; round-2 operator decision). An out-of-range fill sends the filled frame, and the AR chain after it, through an error path that no genuine stream takes, and the truth is always admissible. The share of unconstrained fills that would have been out of range is reported in section 6.4.
2. **PCM.** Overlap-add, the LTP postfilter, LPC interpolation and IGF synthesis all carry state.
3. **The LSF field parses whatever its bits, but not every pattern is valid.** The field is 31 bits whatever the safety-net flag (`lsf_allocate(31 - (predmode>>1), ...)` plus the flag), so no LSF value changes the parse, the spectrum or the gate (`exploratory_structure.json` E; `exploratory_role_visibility.json`). **But the decoder range-checks the LVQ index.** `decode_indexes` (`lib_com/mslvq_com.c:229-234`) returns 1 when `index1 = floor(I / N2) >= N1`, and `lsf_end_dec` ORs that into `st->BER_detect` (`lib_dec/lsf_dec.c:454-466`). `I` is `(second-read short << 15) + first-read short` (`divide_64_32`, `mslvq_com.c:695+`, third short 0). For mode 11: N1 × N2 = 36,945 × 1,617 for the safety net (0.890 of all 2^26 patterns valid) and 38,161 × 20,897 for AR (0.743 of 2^30). In AR frames j1 is bits 6–13 of the 15-bit high short (its 6 most significant bits, frame bits 26–31, are clear); in safety-net frames j1 is bits 2–9 of the 11-bit high short, and j0 b7 is the top bit of the low short. No genuine encoder emits an out-of-range index, so this is an exact, frame-local constraint. The probe cannot see it, because LIGHT leaves at the end of `dec_prm`, before `lsf_end_dec`. Section 4 and `results/exploratory_lsf_lvq_range.json` quantify it. Whether a valid index can still decode to an LSF set that the decoder must repair (reorder or space) depends on the predictor state and was **not checked** (section 13, Q4).

**For roles 2–3 specifically:**
- The bits that set `lg`, ctx-HM and n_gate lie in j0 and j2, which are masked in roles 2–3. So the integer spectrum is a function of the frame's bits *including hidden ones*.
- The ctx-HM flag sits at frame bit 63, the last bit of j2, on LTP-on frames: 71.4% of TCX20 frames. On LTP-off frames it sits in a clear byte (bit 52).
- **n_gate therefore depends on one shared mask bit**, j2 bit 7 (plus the overlap length), for each role hypothesis. On one role, flipping it moved n_gate from 10 to 2 (`exploratory_prefix_gate.json`, brahms g11, W2).

## 3. What payload bytes j0..j4 carry in a TCX20 frame

**Layout.**
- Bits 0–7 are the clear mode byte. Masked byte j is frame bits 8+24j..15+24j (`work/a3h/tcx20/probe/tcxprobe.py` header).
- Field positions come from probe marks on 40,264 syn-dev role-agnostic TCX20 frames (`exploratory_structure.json` B, field `mean_bits`). The layout table in `examples/nov30/a3h/tcx20/README.md` section 1 gives the same picture.
- Nominal positions assume the usual 1-bit overlap code. Everything after it shifts by 1 bit when the code is 2 bits (0.3% of frames; 20 of 791 role-3 roles have such a frame).

| Masked byte | Frame bits | Fields (masked bits per frame, mean) | Clear neighbours |
|---|---|---|---|
| **j0** | 8–15 | `last_core_bs` (1, bit 8); overlap code (1.0, bit 9); LSF safety-net flag (bit 10) and the first 5 LSF bits (6.0) | LSF continues in clear bytes 2–3 (bits 16–31) |
| **j1** | 32–39 | LSF bits (8.0); always inside the 31-bit LSF field, in the high short of the LVQ index | LSF ends at bit 40–41 (clear) |
| — | 40–55 (clear) | TCX global gain (7), noise-fill (3) and LTP flag (1) are **fully clear** in 100% of frames, once the overlap length is known | |
| **j2** | 56–63 | On LTP-on frames (71.5%): LTP lag low 5 bits (b0–b4, b4 = lag LSB), LTP gain (b5–b6, b6 = gain LSB), ctx-HM flag (b7). On LTP-off frames: ctx-HM index or IGF bits | ctx-HM index mostly clear (bits 64+) |
| **j3** | 80–87 | IGF levels / data (6.6) and tuple-count bits (1.3) | IGF mostly clear (20.8 bits) |
| **j4** | 104–111 | arithmetic-code start (6.6) and tuple-count bits (1.2) | tuple count partly clear |

**Visibility per frame** (descriptive only). Each bit of j0..j4 was flipped one at a time, with every other bit true, on 600 role-3 TCX20 frames (60 per source; `exploratory_structure.json` E):

| Byte | Changes `x` (bits/frame) | Header value only (bits/frame) | Changes nothing in the parse (bits/frame) | Gate rejects a single flip (per frame) |
|---|---|---|---|---|
| j0 | 1.82 (b0 87%, b1 95%) | 0.19 | 6.00 (b2–b7) | b0 86%, b1 89%, b2–b7 0% |
| j1 | 0 | 0 | 8.00 | 0% |
| j2 | 3.43 (b7, the ctx-HM flag, 95%) | 4.43 (LTP lag/gain with ctx-HM off) | 0.15 | b7 62%, b0–b6 18–26% |
| j3 | 5.62 | 0.75 | 1.63 | 55–61% |
| j4 | 7.90 | 0.01 | 0.09 | 76–78% |

**This table must not be used to split the bits.** A mask bit is shared by all 15 frames of a role, so what counts is whether it is visible on *any* TCX20 frame of the role.

**Visibility per role (what the design uses).** One shared mask bit flipped on all of a role's TCX20 frames, every other byte true; 791 role-3 roles with ≥ 4 TCX20 frames, all decoding to a spectrum (`results/exploratory_role_visibility.json`, the reviewer's `rv_check2.py` population; the counts reproduce the reviewer's):

| Byte | Roles where \|x\| changes on ≥ 1 frame, b0..b7 | Roles where the gate rejects ≥ 1 frame, b0..b7 | Role-invisible bits |
|---|---|---|---|
| j0 | 791, 791, 0, 0, 0, 0, 0, 0 | 791, 791, 0, 0, 0, 0, 0, 0 | **b2–b7 in every role** (b2 is header-only in the 20 roles with a 2-bit overlap frame, where it is the second overlap bit) |
| j1 | 0 for every bit | 0 for every bit | **all 8 in every role** |
| j2 | 770, 775, 776, 771, 770, 772, 693, 791 | 681, 687, 684, 665, 665, 753, 676, 791 | b0–b6 in 11 roles (all frames LTP-on without ctx-HM); b6 (the gain LSB) in 98 roles, those 11 included |
| j3 | 791 for every bit | 789–791 | none |
| j4 | 791 for every bit | 789–791 | none |

- **Why j2 b0–b6 are visible:** 713 of 791 roles have at least one LTP-off frame, where these bits are IGF or ctx-HM-index bits; 67 more are visible only through ctx-HM frames with LTP on. 11 roles have neither.
- **Role-visible bits per role:** mean 25.7, range 19–26.
- **The ALDO vote for j0 b1** (the mask value that makes most frames decode to overlap code '0') is right in 791 of 791 roles.

## 4. Constraints that could pin j0..j4 without audio

| Constraint | Bits it acts on | Kind | Evidence |
|---|---|---|---|
| **`last_core_bs` = (previous frame is not ACELP-family)**, read from the previous frame's clear mode byte | j0 b0 | **exact rule on syn-dev** | 0 mismatches on 40,264 TCX20 frames: previous ACELP 44/44 → 0, TCX20 39,007/39,007 → 1, HQ 1,213/1,213 → 1 (`exploratory_structure.json` A). Not checked on broadcast. By operator decision, it may be checked on text-labelled DEV role 0 only inside a future registration that names those files (arm F-DEV, section 7) |
| **Overlap code '0' (ALDO)**, a shared mask bit voted over the role's TCX20 frames | j0 b1 | near-exact prior | ALDO in 40,150 of 40,220 non-transition frames (99.8%); the role vote is right in 791/791 roles. A wrong b1 flips the code on every frame and shifts the parse; the gate rejects ≥ 1 frame in 791/791 roles |
| **Clear-field alignment.** Gain, NF and the LTP flag are read from clear bits once the overlap length is fixed; their continuity with the following role 0 checks that hypothesis | j0 b1 (cross-check) | soft, strong | Fields fully clear in 100% of frames (section 3); not separately scored here |
| **Parse validity.** BER exits forced by the hypothesised bytes, for example `lastnz > nt` from the tuple count, or LTP pitch out of range | j3, j4, j2 | exact but weak | Per-frame rates not measured here |
| **LSF LVQ index range** (`decode_indexes` → `BER_detect`, section 2 point 3) | j1 (all 8 bits); j0 b2 (the safety-net flag); j0 b3–b7 | **exact, frame-local, partial** | All 40,264 genuine frames in range. Per frame, with j0 true, a wrong j1 is out of range for 8.2% of wrong values on safety-net frames (18.6% of them have at least one) and 0.9% on AR frames (1.9%). **Per role** (all 16,383 wrong 14-bit hypotheses, V true): mean 56% excluded, **1.4 bits removed on average** (median 1, 90th percentile 2, max 6); **j0 b2 pinned in 492/791 roles** (j1 b0 in 106; 0.84 pinned bits per role on average); truth never excluded (0/791). j1 alone: 28% of wrong values excluded on average, ≥ 1 excluded in 440/791 roles. Role 2 is the same (792 roles, 1.4 bits) (`results/exploratory_lsf_lvq_range.json`; reference function checked against the closed form on 551,264 index pairs, 0 disagreements). **Unconstrained fills** (round 2): out of range for 56% of random 14-bit values (27% with the pinned bits held); a per-frame neighbour copy is out of range on 7.6% of frames and on ≥ 1 frame in 63% of roles (section 6.4) |
| **The exact gate** (strict `canonical()`: termination, lastnz, no overflow, fill) | j4–j9 jointly, plus everything that shifts the AC start (j0 b0–b1, j2, j3) | exact, **joint only** | It needs the whole suffix. With 2,000 random j5..j9, **none** of the hypotheses (true or wrong) passes all frames (`exploratory_prefix_gate.json`, `random_suffix_gate`). After the full suffix search, 27 wrong visible prefixes kept no survivor (upper bound about 10.5% per prefix), plus 1 spectrum-identical one (section 11) |
| **ctx-HM flag** | j2 b7 | the gate plus a prior (ctx-HM on 25% of non-transition frames) | W2 (b7 flipped): 0 gate survivors in 4 of 4 cases |
| **LTP header continuity** with the following role 0 | j2 b0–b4 (lag), b5–b6 (gain) on LTP-on frames | soft | Untuned L1 scores on 769 role-3 roles with ≥ 2 shared LTP-on cycles: lag top-1 0.73, top-2 0.90; gain top-1 0.76, top-2 0.98; both top-1 0.58; **lag top-2 and gain top-2 jointly 0.88** (`exploratory_ltp_prior.json`). Roles with fewer than 2 shared LTP-on cycles (45 of 814) get no ranking. **Of the 791 census roles, 27 have role-visible j2 b0–b6 but no LTP ranking** (25 of them with n_gate ≥ 4; cross-check of `exploratory_role_visibility.json` against `exploratory_ltp_prior.json`); option B's rule for them is in section 6.2 |
| **IGF level continuity / IGF coder structure** | j3, and j2 b0–b6 on LTP-off frames | soft; **no usable prior exists** | params' L2 top-1 for TCX20 j3 is 1.00 (`examples/nov30/identifiability/results.md:178`), but that figure does not transfer (section 5) |
| **LSF priors and continuity** (decoded-value LLRs) | j0 b2–b7, j1 | soft; decoded values need the predictor state (section 2) | params' L2 top-1: j0 0.42, j1 0.65 (`results.md:175-176`), with the same transfer caveat |
| **LSF reorder / spacing repairs** | j0 b2–b7, j1 | unknown; depends on the predictor state | Open question (section 13, Q4) |
| **Gain consistency** | none hidden | — | Global gain and NF are in clear bytes |
| **Prefix-determined continuity** | j4 onwards | soft, strong from j5 | Lines fixed before j4 / j5: 0.1 / 4.0 per frame (`a3h/tcx20/README.md` section 3b). Role-3 det against the following role 0, with an oracle prefix: j4 top-1 0.55, top-4 0.78, top-8 0.83, top-16 0.90 (n = 40, section 11) |

## 5. Params: what it gives, and why it must never touch DEV

- **What params gives at L2.** Field-level params' L2 top-1 for TCX20 j0..j4 is 0.42 / 0.65 / 0.69 / 1.00 / 0.50 (`examples/nov30/identifiability/results.md:175-179`; 52 items from 5 sources, each byte with its earlier bytes true). Confident calls (≥ 0.98) cover only 5.7% of hidden bytes at L2 (`results.md:15`), so A3.0 cannot supply the prefix (memo section 2(a)).
- **These figures do not transfer to this design.** Its conditional-logit weights were fitted partly on DEV labels and its field marginals partly on DEV role-0 frames (`scripts/mask_method_params.py:13-27`). The figures are the best of six scores per cell, chosen on the same 52 items ("Choosing the best of six scores per cell on the same items flatters these figures slightly", `results.md:187`), and scored tie-aware, unlike this note's strict top-1. **Option B's expected truth-in-set therefore uses no params figure** (section 6.2).
- **Never on DEV, in either geometry** (memo section 4; `mask_method_params.py:13-27`).
- **Operator decision on a rebuild.** Params may be rebuilt (`work/methods/params`; `--build`, `--make-train` downloads) on prior-pool data only, for syn-dev use, never on DEV. `work/methods/` does not exist yet.
- **No params-style prior in any front end meant for broadcast** (round-2 operator decision). A params-style prior (params' conditional-logit weights or field marginals, rebuilt or not) may serve a syn-dev-only front end. A front end meant for broadcast uses no params-style prior: only priors built without params' method and with no DEV input, such as the untuned header-continuity scores of `explore_ltp_prior.py` or a purpose-built IGF continuity score fitted leave-one-album-out on the prior pool. Arm F-DEV (section 7) then runs **exactly that front end** on DEV, with nothing substituted.
- **Leave-one-album-out, no DEV input, for any prior used in this design** (params-style or purpose-built). The prior pool `work/phase1/streams/prior` holds librivox-ko-hyun-02/-03 and wjs-01/04/07/10/13. The five wjs tracks are one album and are also among the ten spent sources; `wangjaesan-02-seashore` is, by its name, from the same artist and is treated as the same album. So:
  - on the spent sources (exploratory use), a prior scored on a wjs or wangjaesan source must be fitted without any of them, which leaves only two speech sources and makes a music prior nearly useless there;
  - on new syn-dev music (registered use), the prior is fitted on the prior pool and the evaluation sources must share no album with it;
  - A2's leave-one-source-out fit (`examples/nov30/identifiability/results.md:21`, `receipts/fit.json`) is not enough, because tracks of one album share a mix.

## 6. Design

### 6.1 Geometry and references

- **Group layout.** Frame f has role f mod 4 and cycle f div 4. Role r's masked bytes are ks[11r + j].
- **Role 3** has 10 hidden bytes, j0..j9. Its j10 would be ks[43] and is clear. So **role 3 has no j10 problem**: an exact role-3 commit gives every masked byte of the frame. With j0..j9 hypothesised, every line is determined (`determined(..., 10, role3=True)`; the forced-BER test in `r23lib.det_score` also treats j10 as known for role 3).
- **Role 3's references:**
  - **primary:** the following role 0 (cycle c+1, 20 ms later), c = 0..13;
  - **secondary arm:** c = 14 against the next group's role 0, only when that group is keyed. On syn-dev it adds 0.81 scored cycles per role (`exploratory_structure.json` D);
  - **not used:** the same-cycle role 0 (60 ms) is weaker (section 11).
- **Role 2** has 11 hidden bytes, and its j10 is hidden, as in role 1. Its references:
  - the previous frame, role 1 (text-known j0..j4, recovered j5..j9, unresolved j10);
  - the next frame, role 3 (recovered);
  - role 0 at 40 ms on either side.
- **Truth-labelled eligibility counts** (syn-dev; `exploratory_structure.json` D). Truth-eligible means n_gate under the true bytes ≥ 4, ≥ 2 scored cycles and ≥ 1 same-role pair. The sources are TCX-heavy, not broadcast-like.
  - role 3: 750 of 814 roles against the following role 0 (per source 16/25 for nov27-programme up to 102/125);
  - role 2: 757 against role 1;
  - role 1: 748.

### 6.2 Front end: split j0..j4 by what can see it, per role

**Every hypothesis for roles 2–3 is a pair** (visible part V, invisible part I), defined **per role** because the mask is shared:
- **I** = j0 b2–b7 and j1 (14 bits). They are role-invisible in every role measured (791/791). The parse positions do not depend on them, so they can be held at any value while V is searched.
- **V** = j0 b0–b1, j2, j3 and j4 (26 bits). All 26 are role-visible in 670 of 791 roles. The exceptions are all in j2 b0–b6: b6 (the gain LSB) is role-invisible in 98 roles, a few other low bits in some of those, and all seven in 11 roles.
- **Receiver-side, per hypothesis.** Which V bits are role-visible depends on the hypothesis (for example on j2 b7 and the LTP flags). The receiver computes it for each hypothesis it evaluates, from the ciphertext alone: flip each V bit on all of the role's TCX20 frames and check whether `|x|` or the decode kind changes on any frame (`explore_prefix_gate.py` `Role3.role_visible`). A V bit that is role-invisible under the selected hypothesis is moved to I for that role: it is never committed from the gate or from spectral continuity (section 6.3).
- **2-bit overlap roles** (20 of 791). I is still j0 b2–b7 and j1, but on the 2-bit frames j0 b2 is the second overlap bit and every later field is shifted by one bit. These roles are reported as a separate stratum, because the LTP prior (which skips 2-bit frames) and the LSF range check (which uses the frame's own field position) see fewer usable frames there.

The pipeline searches over V. I is decided by separate evidence (section 6.4).

**Options.** Costs are per role on one probe process, from the measured 14.5 s per V-prefix (section 12).

| Option | Handed-on set | Set size per role | Expected truth-in-set (unmeasured; products of oracle component rates, assuming independence) | Cost per role | Notes |
|---|---|---|---|---|---|
| **A. Memo's byte beam** | Params-style beam over j0..j4 bytes, invisible bits included | 64 | Unknown, and wasteful: about 14 of the 40 bits are I, so many of the 64 byte-prefixes are the same V | ~15 min | Needs the params rebuild; its figures do not transfer (section 5) |
| **B. Structured visible front end** | j0 b0 from the previous mode byte; b1 by the ALDO vote; j2 b7 ∈ {0, 1}; j2 b0–b6 by LTP lag top-2 × gain top-2 (when any of them is role-visible and the role has an LTP ranking, 753/791 roles); j3 top-2 by an IGF prior (not built); j4 top-k4 by det against the following role 0, computed under each (j0..j3) hypothesis. **Unranked roles** (j2 b0–b6 role-visible, no LTP ranking: 27/791): full enumeration of the role-visible j2 b0–b6 values (up to 128) if the set still fits in K, else a miss (below) | 2 × 4 × 2 × k4 = 16·k4: **64 at k4 = 4 (registered)**, 128 at k4 = 8; 16 / 32 in the 11 roles without a visible LTP factor (`exploratory_role_visibility.json` `option_B_set_size_counts`); unranked roles 2 × 128 × 2 × k4 = 512·k4, so they never fit at K ≤ 256 | j0 ≈ 1.00 (rule 0/40,264 mismatches; vote 791/791) × j2 b7 1 × LTP 0.88 (joint, 769 roles) × **q3** (j3 top-2: unmeasured; no prior exists) × j4 (top-4 0.78, top-8 0.83, top-16 0.90; n = 40, 95% interval for top-4 about 0.62–0.88), with the 27 unranked roles (3.4%) counted as misses: **K = 64 (registered): ≈ 0.66·q3.** K = 128 (alternative, a departure): ≈ 0.71·q3. K = 256 (descriptive): ≈ 0.77·q3. Even with a perfect j3 prior, K = 64 sits below 70% | K = 64: ~15.5 min; K = 128: ~31 min | The joint must be measured (arm F) |
| **C. Checkpointed TCX20 probe** (engineering; combines with A, B or D) | Same sets | Same | Same | The (j8, j9) enumeration part is about 79% of the cost (11.5 of 14.5 s per V-prefix, estimated from decode counts; section 12); snapshotting the decoder at bit 200 (start of j8) and restoring per value should cut it severalfold | Pattern from the checkpointed HQ enum probe (`examples/nov30/a3h2/hq-stage2/README.md` lines 1, 33, 82-94: 2^22 candidates in 5.6–6.4 s); untested for TCX20; about one session to build and validate bit-exact. **Recommended before any roles 2–3 registration** (operator decision: recommend, do not build here) |
| **D. Continuity pre-pruning** (with B) | Run only the j5→j7 det beam (about 3 s) for each V and enumerate (j8, j9) only for the top F (for example 8) by the best j7 det | K V-prefixes searched, F enumerated | Truth-in-set as B, times the share kept by the prune: **unmeasured** | K = 64: ~4.7 min; K = 128: ~8 min | A wrong V garbles the spectrum, so its det should be low; untested. Allowed in a registration only as a measured arm (section 8) |

**Unranked roles (round-2 operator decision).** A role whose j2 b0–b6 include a role-visible bit but that has fewer than 2 shared LTP-on cycles with the following role 0 gets no LTP ranking. It gets the full enumeration of its role-visible j2 b0–b6 values (up to 128) if the whole set still fits in the registered K; otherwise it is handed on with no hypothesis for that role and counts as a miss in arm F's numerator (its denominator is unchanged). With 2 (j2 b7) × 2 (j3) × k4 ≥ 4 other factors, a full j2 enumeration of 7 visible bits needs ≥ 512 prefixes, so at K ≤ 64 such a role fits only if at most two of its j2 b0–b6 are visible. On the spent sources these are 27 of 791 census roles (3.4%; 25 of the 751 with n_gate ≥ 4, 3.3%), and all 27 have all seven bits visible, so all are misses at any K ≤ 256. The expected truth-in-set above folds them in as misses: (753 × 0.88 × j4 + 11 × j4 + 27 × 0) / 791 × q3, where the 11 roles without a visible LTP factor keep the same k4 (conservative: they could use a larger k4 within K).

**Bottom line for the front end.** At the registered K ≤ 64, the expected truth-in-set is about 0.66·q3 at K = 64, so **70% is probably out of reach** with these components. Ways to get under the cap at 70% all need new evidence:
- a cheaper j2 resolution: the LTP prior at top-2 × top-1 (0.70 joint) halves the set but costs 18 points;
- option D pruning, which keeps K large and enumerates only F prefixes;
- the gate on a truncated suffix (the first one or two gate frames only) as a pre-filter, which becomes cheap once option C exists;
- a measured j3 prior with top-1 close to 1.
A registration must report the truth-in-set curve beyond 64 (to 256) as descriptive, so a redesign can be chosen from it.

**Front-end metric** (replaces the memo's wording; section 9). Denominator: **truth-eligible** role-3 roles (n_gate under the true bytes ≥ 4, ≥ 2 scored cycles against the following role 0, ≥ 1 same-role pair), fixed before any run. Numerator: roles where some handed-on hypothesis equals the truth on every role-visible V bit, including the ctx-HM flag and therefore the true n_gate, at the registered K ≤ 64 (the memo's cap; K = 64 unless the pre-freeze measurements justify a smaller K). Unranked roles that do not fit in K count as misses. Reported as a curve over K ∈ {8, 16, 32, 64} (gating at the registered K) and {128, 256} (descriptive), by n_gate bin, by source and for the unranked stratum. The share where V and I are both right is reported beside it, as descriptive.

**Measure j4 top-k before choosing K.** The exploratory curve above has n = 40 and an oracle prefix. The registration must fix k4 from a larger exploratory measurement on the spent sources, run before the registration is frozen (section 14).

### 6.3 Role-3 back end: v2's rule with these changes

Each change has to be frozen in a new protocol. v2 itself stays as frozen.

1. **Per-hypothesis structure.** For each V: non-transition flags, ctx-HM flags, n_gate, gate frame order (frames without ctx-HM first), scored cycles and same-role pairs, all as in `scripts/explore_prefix_gate.py` `Role3.setup`.
2. **Beam.** Width 5 over j5 → j7 by det against the following role 0 (`determined(..., role3=True)`). Widening to 25 on an empty pool is applied to the top-ranked F_w V-prefixes only (F_w fixed in the protocol, for example 4), because widening costs about 5× per prefix; it follows E1's widening outcome (section 8).
3. **Gate.** All 65,536 (j8, j9) under the strict gate on every role-3 TCX20 frame of that hypothesis. Role 3's j10 is clear, so the true suffix always passes (4 of 4 here; 791 of 791 roles in the census).
4. **Merged classes across V.** A class is a set of (V, j5..j9) candidates with identical `|x|·D` and identical determined-line pattern D on the used frames. **Classes are merged across all V-prefixes on that key**, so spectrum-identical V (for example two LTP gain indices on the same side of the 0.46 threshold, or an LTP lag on frames without ctx-HM) collapse into one merged class instead of tying or splitting.
5. **Selection.** Select the merged class with the largest cross-role X; accept iff same-role S agrees, exactly as v2, over the merged classes. The per-prefix pools are stored, so the truth-prefix-removed and truth-class-removed controls (section 7) cost nothing extra. **The truth class (analyst side) is the merged class holding a candidate equal to the truth on the role-visible V bits (under the true hypothesis) plus j5..j9**, not on all ten bytes: the front end holds I at arbitrary values, so an all-bytes match would never find the truth class and arm N would never drop it. (The exploratory `explore_prefix_gate.py` matches all ten bytes, which works there only because hypothesis T carries the true I; on its four cases both matches give the same classes, section 11.)
6. **Commit rule (uncontested, as v2 does for j9).** For an accepted selection:
   - a **V bit** is committed only if every member of the selected merged class has the same value **and** the bit is role-visible under the selected hypothesis (section 6.2). Every other V bit is unresolved and joins I;
   - a **j5..j8 byte** is committed if every member agrees on it;
   - **j9 bits:** v2's uncontested rule — committed where every member agrees and no other gate-surviving class shares the selected j5..j8; the rest flagged.
   - Implemented in `explore_prefix_gate.py` `select()`; on the one exploratory case with a survivor it committed 26 V bits, j5..j8 and 8 j9 bits, all right, and left the 14 I bits unresolved.
7. **Output:** committed V bits plus committed j5..j9; I bits by section 6.4.
8. **Receiver-side eligibility, fixed before any blind scoring.** The rule commits only when, under the selected hypothesis, n_gate ≥ m\*, scored cycles ≥ 2 and same-role pairs ≥ 1.
   - **m\* is fixed in the registration before any arm-B result is seen,** as m\* = max(4, m_cal + 1). m_cal is the smallest gate-frame count at which no wrong V of the handed-on set kept a survivor in any role of an **exploratory leak calibration on the spent sources** (60 roles, 6 per source, fixed seed, the registered K and pipeline), run before the registration is frozen. The calibration roles are never scored for yield.
   - **No m_cal.** If in some calibration role a wrong V survives every gate frame, m_cal is undefined and no m\* can be fixed. That outcome is mapped to the leak table's last row (section 8): roles 2–3 commits need a second, independent evidence type, and no registration is drafted with this rule at this K and pipeline.
   - **Why.** The per-role leak grows with the number of hypotheses searched: K × 5 wrong beam prefixes per role (about 320 at K = 64), against v2's 4. What has been seen here (27 wrong visible V without a survivor in 4 roles) cannot bound that.
   - **Reported, not chosen from:** arm B at every m from 2 to 10 (descriptive), and the per-role leak at m\* (gating, section 8).

### 6.4 Invisible bits (I)

- **Commit rule.** Commit an I bit only by exact evidence or by a separately registered evidence rule. Otherwise fill it and flag it unresolved.
  - **Exact: the LSF LVQ range check** (section 2 point 3). For the committed V, enumerate the I hypotheses that are not excluded on any frame of the role. **An I bit with the same value in every admissible hypothesis is committed** (the truth is always admissible, so this is a deduction, given V). On the spent sources this commits 0.84 I bits per role on average (j0 b2 in 492 of 791 roles, j1 b0 in 106, a few others rarely; at least one bit in 511 roles), and narrows the rest further: about 1.4 of the 14 bits' entropy is removed per role (`exploratory_lsf_lvq_range.json`, `pinned_i_bits_per_role`). The registration must repeat its positive control: every genuine frame in range.
  - **Registered evidence rule (only if arm I requires it):** a decoded-value LSF prior (needs an LSF decoder for each hypothesis and a predictor-state hypothesis for AR frames), committed at a margin calibrated on calibration-split roles, with its own 0-wrong criterion.
  - **LTP lag and gain bits that are role-invisible under the selected hypothesis** (section 6.2): filled from the LTP header prior (top-1 0.73 / 0.76 untuned), flagged.
- **Priors: no DEV input, leave-one-album-out** (section 5), for every prior in this section and in section 6.2.
- **Buildable fills** for the cheap pricing arm. **Every fill, random and neighbour copy, is drawn from the LVQ-admissible set under the committed V** (round-2 operator decision): the role-level 14-bit I values that put no TCX20 frame of the role out of LVQ range, the same set the exact rule above enumerates for pinning. An out-of-range fill would make the decoder zero that frame's LVQ codevector and raise `BER_detect` for the rest of the frame, and the error-path LSFs would carry on through the AR predictor memory (section 2 point 1; round 3 corrects round 2's "conceals the following frame"). Pricing it would price a decoder error path that no genuine stream takes, and would push the fill cost toward the > 10% branch of arm I for no reason.
  - **random:** a value drawn uniformly from the admissible set, per role (the LVQ-pinned bits are then automatically at their committed value);
  - **neighbour copy:** the per-frame copy is first formed as before: for each frame, the plaintext bits at the same LSF-field offsets of the nearest fully known TCX20 frame of the group (the following role 0 for role 3; the preceding role 1 for role 2, whose LSF field is fully known because role-1 j0..j4 are text-known; otherwise the nearest role-0 or role-1 TCX20 frame, ties to the earlier one). The fill is then **the admissible I value with the fewest frame-bit disagreements with those per-frame copies** (ties by a seeded coin). It is one value per role, consistent with the shared mask;
  - the maximum-posterior fill needs an LSF prior that does not exist; it is not part of the cheap arm.
- **How often unconstrained fills would have been out of range** (spent sources, V true; `exploratory_lsf_lvq_range.json` → `per_role.role3.fills`, round 2; role 2 in brackets):
  - random over all 14 bits: out of range for 56% of values on average (56%), median 50%;
  - random over the unpinned bits only, pinned bits held: 27% (28%);
  - per-frame neighbour copy, unconstrained: 764 of 10,051 frames out of range, 7.6% (744 of 10,040, 7.4%); **at least one frame out of range in 499 of 791 roles, 63%** (481 of 792, 61%). Every such role would set `BER_detect` at least once;
  - neighbour copy reduced to one mask value per role by a per-bit majority vote: excluded in 278 of 791 roles, 35% (292 of 792, 37%);
  - the admissible fills are in range on every frame by construction. Descriptively, of about 13.2 unpinned I bits per role, the admissible random fill matches the truth on 6.7 on average and the admissible neighbour copy on 7.1: copying the neighbour's LSF bits barely beats chance, so arm I's two fills should price similarly.
- **Price the fill before deciding whether I needs exactness (arm I).** A1's steady-state harness as used by the TCX20 value study (`examples/nov30/a3h2/tcx20-value`), oracle V and j5..j10, the unresolved I bits filled (random, and neighbour copy, both admissible) against all exact. The harness decodes the whole stream with a persistent decoder, so it captures the full AR chain: a wrong role-3 LSF propagates through `mem_AR` into role 0, then role 1 and on until the next safety-net frame. The arm reports the damage on the exact frames as well as on roles 2–3, the mean number of frames until the next safety-net frame, and, as a positive control, that no filled frame sets `BER_detect`.
- **Two A1 readings, with their limits.** A1 rates j1 as guess-acceptable (median EERF 4) and j0 as must-exact (28), for random whole-byte errors, which hit j0 b0–b1. The cost of LSF-only errors is unmeasured. A1's and A2's tables are tie-aware and A2's are best-of-six, unlike this note's strict top-1.
- **Arm I runs once, before the freeze** (round-2 operator decision): the spent nov27-programme is the gating source, with the median over the nine A1 evaluation sources reported beside it. It is **oracle and value pricing, the memo's value gate, not a recovery evaluation**: it scores no recovery rule, so it needs no new data, and its outcome (section 8) fixes the I policy written into the registration. It is cheap (about 1 CPU-h: 9 sources × 2 fills × 2 draws in A1's harness) and is costed outside the registration total (section 12).
- **What gates (round 3):** the random fill's cost share, pooled over both draws and all eligible frames, with a Clopper-Pearson 95% interval; a straddle of 10% takes the > 10% branch. The neighbour copy is reported separately and does not gate. The exact rule and the small-source limit are in section 8.

### 6.5 Role 2 (only after the role-3 go rule)

- **Same front end and back end, with role-2 changes:**
  - j0 b0 comes from role 1's mode byte;
  - role 2's j10 is hidden, so the j10 caveats of v2 apply;
  - references are recovered role 1 (previous frame) and recovered role 3 (next frame), each used only on cycles where that neighbour was committed. Role 0 at 40 ms is the fallback.
- **The critical measurement is error propagation (arm E2).** The same role-2 cases are run with:
  - (a) oracle neighbours;
  - (b) recovered neighbours (committed only; uncommitted cycles drop out);
  - (c) role 0 only.

## 7. Arms and controls a future registration must have

**Data (operator decision).** The ten spent round-2 sources may be used for exploratory roles 2–3 development only: the leak calibration of section 6.3, the j4 top-k curve, the D-prune measurement and code checks. **Any registered evaluation needs new syn-dev music** (a later download), from sources that share no album with the prior pool or with each other's priors. This note proposes 150 truth-eligible role-3 roles: 25 per source from at least 6 new music sources, drawn with a fixed seed. On the spent sources the TCX-heavy music gives 32–102 truth-eligible role-3 roles per source, so 25 per source is available; broadcast-like content gives fewer (nov27: 16).

**Arms I and V are value pricing, not recovery evaluations** (round-2 operator decision). Both run in A1's harness on the spent nov27-programme, the memo's value-gate source: arm I with oracle V and j5..j10 (oracle pricing), arm V with the registered arms' measured commit shares (value pricing). Neither scores a recovery rule, so neither needs new data, and both are labelled exploratory. Arm I runs once, before the freeze; arm V runs after the registered arms report, because it prices their commit shares. Their outcomes are the memo's value gate (section 8). **Neither is part of the registration total** (round 3); both are costed on a separate line (section 12).

All syn-dev arms are labelled exploratory in the memo's sense (syn-dev, not broadcast). **Principle for the 0-wrong tally (round-2 operator decision): any arm whose rule commits bits counts those commits in the tally.** That is arms O, B, P, N, R, M and **G** (and E2 (a), (b) and (c) in a role-2 registration). Arms F, W, D, I, V and F-DEV commit nothing. Committed j9 bits count in every arm (operator confirmation, round 3); whether a registration keeps j9 committed at all is an open question (section 13, Q8).

**Populations of the two removal controls (round 3).** Each control is evaluated only on the roles where its removal changes the pools; elsewhere it would repeat B. The excluded roles are counted and reported per control:
- **N** is evaluated only in roles whose stored pools hold a truth class (section 6.3 step 5). A role has none when no handed-on V that equals the truth on the role-visible V bits keeps the true j5..j7 in its beam: for example, the true V is not in the handed-on set, or the true j5..j7 left the beam. (Role 3's true suffix always passes the gate, section 6.3 step 3.) In such a role, removing "the truth class" removes nothing, N's pools equal B's, and N would count a B accept as wrong even when every committed bit is right. B's own accept there is judged under B's rule, by committed bits.
- **P** is evaluated only in roles where the true V's stored pool is non-empty. The true V is the handed-on prefix equal to the truth on all V bits. Elsewhere dropping it removes nothing and P equals B. This restriction is not among the operator's round-3 points; it follows from the same reasoning and is listed in section 16.3.
- On the four exploratory cases (section 11), both controls apply in 1 of 4 (librosa-fishin g28) and are excluded in 3 of 4. In the 3 excluded cases every pool was empty, so B, P and N all returned 'empty' there.

| Arm | Purpose | Role in the decision |
|---|---|---|
| **F · front end** | Truth-in-set curve for V (and for V + I), K ∈ {8, 16, 32, 64} and {128, 256}; unranked roles that do not fit in K are misses | **Gating** at the registered K ≤ 64, headline K = 64 (section 8) |
| **O · oracle prefix** | Role-3 back end with the true V and I. The role-3 analogue of v2 on role 1 | **Descriptive** for yield (isolates the back end); its wrong commits **count** in the 0-wrong tally |
| **B · blind** | Front end plus back end, end to end | **Gating:** the role-3 yield and wrong commits |
| **P · truth-prefix-removed** | Drop the true V from the stored pools, then reselect. **Population:** roles where the true V's pool is non-empty; the other roles are excluded and counted (round 3) | **Gating:** an accept is a wrong commit iff any committed bit (V, I, j5..j8 or j9) differs from the truth. A spectrum-identical V′ that differs only in role-invisible bits commits nothing wrong under the commit rule |
| **N · truth-class-removed** | Drop the merged class holding the true (V, j5..j9), then reselect, as v2's noT pools. The truth class is found on the role-visible V bits plus j5..j9 (section 6.3 step 5). **Population:** only roles whose pools hold a truth class; roles without one are excluded from N and their count is reported (round 3) | **Gating:** **any accept is a wrong commit, whatever bits differ** (round-2 operator decision): with the truth class removed, an accept can only rest on a wrong class |
| **R · null reference** | Following role 0 replaced by a role-0 frame from another source; full rerun on a fixed subsample of 30 roles | **Gating:** an accept is a wrong commit only when a committed bit (V, I, j5..j8 or j9) differs from the truth (round-2 operator decision, confirmed by the operator in round 3). Accepts selected among ≥ 2 merged classes (where the null reference decided) are reported separately, as descriptive |
| **W · wrong-prefix leak** | For every role, all wrong V in the handed-on set (from B's stored pools), survivors by gate frame m = 1..n; **plus up to 10 near-equivalent wrong V per role**, each the true V with one bit flipped: the adjacent LTP lag (j2 b4, 1), the other gain index on the same side of the threshold (j2 b6, 1) and each single-bit j3 flip (8). Those already in the handed-on set come from B's pools; the rest are searched in full. A flip of a bit that is role-invisible under the true hypothesis is spectrum-identical and is reported as such, not as a leak | **Gating:** the per-role leak at m\* (section 8). The spent-source calibration (section 6.3) sets m\*; arm W on the evaluation roles only checks it |
| **I · invisible-bit pricing** (A1 harness, oracle; spent nov27; **once, before the freeze**; outside the registration total) | Cost of filled I (both fills from the LVQ-admissible set, section 6.4) against exact I, with the full AR propagation chain. Oracle and value pricing, the memo's value gate, not a recovery evaluation | **Gating** for the I policy written into the registration: the random fill's share, pooled over both draws and all eligible frames, against its Clopper-Pearson 95% interval (section 8). The neighbour copy is descriptive |
| **M · mixed roles** | Roles with TCX20 plus HQ/ACELP frames, only their TCX20 frames used | **Descriptive** stratum of B for yield; its wrong commits **count** in the 0-wrong tally |
| **G · stand-in gap** | On role 1, where everything is labelled, the 20 ms reference replaced by references at the gaps a receiver falls back to: role 0 of the next cycle (60 ms) and the role-2-like 40 ms gap | **Descriptive** for yield; it runs the accept rule, so **its wrong commits count in the 0-wrong tally.** Informs role 2's fallback and role 3's c = 14 arm; a role-2 registration must fix its own rule. This is my reading of the memo's "stand-in-gap arm" (section 13, Q2) |
| **D · prune** (only if option D is used) | Share of roles whose true V survives the prune to F, among roles with the true V in the set | **Gating for using D** (section 8); measured on the spent sources before freezing, re-reported on the evaluation roles |
| **E2 · role-2 propagation** (role-2 registration) | (a) oracle, (b) recovered, (c) role-0-only neighbours | (a) and (b) **gating**; (c) **descriptive** for yield. Wrong commits in (a), (b) and (c) all count in the role-2 tally |
| **V · value pricing** (exploratory; spent nov27; after the registered arms report; outside the registration total) | A1 harness, nov27, with abstentions, the j10 fill, continuity-chosen j9 and admissible-filled I, at the registered arms' measured commit shares. Value pricing, not a recovery evaluation | **Gating** (memo value gate) |
| **F-DEV · broadcast front-end transfer** (its own registration) | On DEV, role-1 j0..j4 are text-known and have the same TCX20 field layout. Run **exactly the front end meant for broadcast** (same priors, K and k4; no params-style prior, section 5; nothing substituted) on DEV role 1 as if j0..j4 were hidden, against role 0: truth-in-set for V at the registered K, the LTP-prior rank and the j4 det rank, by n_gate. In the same registration, the `last_core_bs` rule on DEV role 0 and role 1 | **Gating for any broadcast roles 2–3 commit** (section 8). No params, no sealed files; it must name the DEV files and reuse E1's DEV file list and key-file guards, so no key row in the TEST counter window is ever read |

**Positive controls in every arm:**
- the all-true frames pass the gate on every role-3 TCX20 frame (role 3: j10 clear; role 2: report the j10-at-cipher failure rate);
- the `last_core_bs` rule holds on every frame used;
- every genuine frame used is in LVQ range;
- every filled frame is in LVQ range (fills from the admissible set; no fill sets `BER_detect`).

## 8. Decision rules (each arm and outcome has a consequence)

Thresholds marked † are the memo's. The rest are proposals to be fixed in the registration. "Truth-eligible" is the analyst-side denominator of section 6.2; "receiver-eligible" is the rule's own eligibility under the selected hypothesis (section 6.3 step 8). Yields count **committed bits only**: filled I bits never count, even where a fill happens to equal the truth.

**Wrong commits (the 0-wrong tally; round-2 operator decision).** Every arm whose rule commits bits counts those commits: arms **O, B, P, N, R, M and G** (and E2 (a), (b) and (c) in a role-2 registration). Counted per role:
- in arms O, B, P, R, M and G (and E2), an accept is a wrong commit iff **any committed bit differs from the truth: V, I (LVQ-pinned or committed by a registered rule), j5..j8 or j9**. For arm R the operator confirmed this in round 3: an R accept is wrong only when a committed bit differs;
- in arm N, **any accept is a wrong commit**, whatever bits differ, **in the roles where N is evaluated, those whose pools hold a truth class** (section 7, round 3). Roles without a truth class are excluded from N, and their count is reported. A B accept in such a role is judged under B's rule only. Arm P is likewise evaluated only where the true V's pool is non-empty, and its excluded roles are counted;
- committed j9 bits enter the tally in every arm (operator confirmation, round 3; round 1 kept them in a separate count). Wrong j9 bits are also reported separately under v2's j9 criteria, as descriptive. **Open registration question (section 13, Q8):** keep j9 committed under v2's uncontested rule, leave it uncommitted, or adopt a stricter rule? In round 2's role-1 truth-class-removed (noT) pools at n_gate ≥ 4, the uncontested rule committed a wrong j9 bit in 16 of 142 roles (11%: 8 of 77 in the study, 8 of 65 in the verifier's rerun), and every j9 commit there had a wrong bit (`examples/dec01/a3t-v2/results/check_v1_records.json`, `n_gate_ge4_truth_class_removed_noT`; `examples/dec01/a3t-v2/protocol.md:200`);
- **open (section 13, Q9):** whether one role's wrong accepts in several arms count once or once per arm (for example, the same wrong class accepted in P and in N) is not fixed here. A registration must fix it before freezing.

**Front end (arm F; truth-eligible role-3 roles; registered K ≤ 64, headline K = 64):**

| Outcome | Consequence |
|---|---|
| ≥ 70% true V in the set† | Continue to the role-3 back end (arms O, B) |
| 40–70% | One redesign of the front end (for example option D, the truncated-suffix pre-filter, or better priors), re-measured on roles not used before. If the redesign again comes in below 70%, the design is killed (departure) |
| < 40%† | Kill this design. Roles 2–3 TCX20 stay concealed |
| V + I in the set; the curve beyond 64 | Descriptive |

**Option D (arm D; only if D is used in B):** D is used only if the prune keeps the true V in ≥ 90% of the roles where the true V was in the handed-on set, in the spent-source measurement before freezing. If it keeps fewer, D is not used. If the evaluation roles later show < 90%, B is reported with that loss and the front-end metric is recomputed after the prune; the gating rule above applies to the recomputed value.

**Invisible bits (arm I; run once before the freeze; oracle and value pricing on the spent nov27-programme, not a recovery evaluation).** Metric: the I-fill cost share, (EE_fill − EE_exact) / (EE_conceal − EE_exact), where EE is A1's equivalent erasure (LSD below 8 kHz, frame-level output), EE_exact has oracle V, I and j5..j10 on every roles 2–3 TCX20 frame, EE_fill the same with the unresolved I bits filled from the LVQ-admissible set (random and neighbour copy, section 6.4), and EE_conceal those frames concealed. The outcome fixes the I policy before the registration is frozen.

**Gate rule (round 3; replaces round 2's "worse of the two fills"):**
- **Gating statistic:** the random fill's share on **nov27-programme**, pooled over both random draws and all eligible frames: s = Σ_d (EE_fill,d − EE_exact) / (2 · (EE_conceal − EE_exact)), d = 1, 2. Each EE is computed over all eligible frames together, so s is a ratio of pooled differences, not a mean of per-frame or per-role ratios.
- **Eligible frames:** every roles 2–3 TCX20 frame of nov27-programme whose I bits the fill sets, that is, the frames the three conditions change. They are listed from the clear mode bytes before the run.
- **Interval:** Clopper-Pearson 95%, computed on k = s · n out of n, where n is the number of eligible frames and each frame counts once (the two draws share frames). It uses the beta form, which accepts a non-integer k: [B(0.025; k, n − k + 1), B(0.975; k + 1, n − k)], with s clipped to [0, 1]. The interval is nominal. s is a ratio of equivalent-erasure differences, not a count of frames, and all frames of a role share one fill value, so the interval can be narrower than the role-level uncertainty. That is one reason a straddle takes the conservative branch.
- **Branches:** an upper bound ≤ 10% takes the ≤ 10% row. A lower bound > 10% takes the > 10% rows. **An interval that straddles 10% also takes the > 10% branch**, the conservative one.
- **Reported beside it (descriptive):** each draw's share and the spread between the two draws; the neighbour copy's pooled share and interval, which are reported separately and do not gate; a role-level bootstrap interval for s, resampling nov27's roles; and the median over the nine A1 evaluation sources.
- **Small-source limit.** nov27-programme is small: 16 truth-eligible role-3 roles (150 TCX20 frames) and 16 truth-eligible role-2 roles. Its role-3 and role-2 roles with ≥ 4 TCX20 frames carry 159 and 145 TCX20 frames (`exploratory_role_visibility.json`, `exploratory_lsf_lvq_range.json`), so n is about 300 or a little more. At n = 300 the ≤ 10% branch needs s ≤ about 6.5%, and the > 10% branch is clear only from s ≈ 13.7% (at n = 150: 5.1% and 15.4%). Between those limits the interval straddles and the > 10% branch is taken. One fill value covers all of a role's frames, so the effective sample is closer to the number of roles (35 roles 2–3 with ≥ 4 TCX20 frames, 32 of them truth-eligible) than to n. A gate this small can establish "≤ 10%" only for a fill that is clearly cheap.

| Outcome | Consequence |
|---|---|
| Upper bound of the 95% interval ≤ 10% | Commit V (and LVQ-pinned I bits); fill the rest of I, flagged |
| Lower bound > 10%, **or the interval straddles 10%** | I needs a registered evidence rule (section 6.4) with its own 0-wrong criterion before any I commit beyond the LVQ-pinned bits |
| Either > 10% branch, and that rule fails its 0-wrong criterion or is never built | No I commit beyond the LVQ-pinned bits. Role-3 commits still carry V and j5..j9 with I filled and flagged; the value gate (arm V) is priced with filled I, and its outcome decides |

**Role 3 (arm B for yield; arms O, B, P, N, R, M and G for wrong commits):** yield = roles with an exact commit (no wrong committed bit; every role-visible V bit and j5..j8 committed) / truth-eligible roles.

| Outcome | Consequence |
|---|---|
| Yield ≥ 50% and 0 wrong commits† | Go to role 2 (its own registration); price in the value gate |
| 0 wrong commits, yield < 50% | Role 3 continues as a low-yield track, priced by the value gate. Role 2 is not started |
| Exactly 1 wrong commit that passed every check† | Redesign acceptance before any further run; the role-3 rule is not adopted |
| ≥ 2 wrong commits | Reject the back-end rule (departure: the memo says redesign) |

Arm O's yield is reported beside B's, not gated.

**Leak (arm W, per role, at the registered K and m\*):**

| Outcome | Consequence |
|---|---|
| No truth-eligible role with a wrong-V survivor at gate frame m\* | The eligibility stands |
| ≥ 1 such role | The role-3 rule is not adopted at this m\*. m\* is not changed after the fact: a new registration takes m\* from this leak curve and is tested on new roles |
| In some role, wrong V survive at every m ≤ 7 | Roles 2–3 commits need a second, independent evidence type, as the memo requires for broadcast after a kill |
| **No m_cal** (pre-freeze calibration: in some calibration role a wrong V survives every gate frame, so no m\* can be fixed; section 6.3 step 8) | As the row above: roles 2–3 commits need a second, independent evidence type; no registration is drafted with this rule at this K and pipeline |

**Role 2 (arm E2; denominator: truth-eligible role-2 roles against oracle neighbours; wrong commits in (a), (b) and (c) all count in the role-2 tally):**

| Outcome | Consequence |
|---|---|
| Any wrong commit in (a), oracle neighbours, or in (c), role 0 only | Counted as a wrong commit: exactly 1 in the tally → redesign acceptance; ≥ 2 → reject the role-2 rule |
| (a) has 0 wrong, and (b) recovered neighbours has any wrong commit | Freeze role-2 work† (with an oracle rate of 0, the memo's "more than 2×" rule means any wrong commit); the (b) commits also count in the tally |
| (b) commits fall below 25% of truth-eligible role-2 roles† | Freeze role-2 work |
| Otherwise | Continue to the value gate |
| (c) role 0 only | Descriptive for yield (its wrong commits count, above) |

**Value gate (arm V; exploratory value pricing on the spent nov27-programme, not a recovery evaluation; run after the registered arms report).** Metric: A1's equivalent erasure (LSD below 8 kHz), whole-role output, as in the TCX20 value study, on **nov27-programme**, point estimate with its 95% interval reported. Realistic commits on roles 1–3: role 1 from v2's measured commit shares, roles 2–3 from arms B and E2, applied by n_gate stratum; abstentions concealed; the j10 fill; continuity-chosen j9 where j9 is not committed; I filled from the LVQ-admissible set where not committed.

| Outcome | Consequence |
|---|---|
| < 45.0%† | TCX20 roles 2–3 earn a held-out registration |
| ≥ 45.0%† | HQ acceptance becomes the gating item; TCX20 roles 2–3 continue only for TCX-heavy programmes |

**Broadcast transfer (arm F-DEV; its own registration; truth-eligible DEV role-1 roles at the registered K):**

| Outcome | Consequence |
|---|---|
| Not run | Roles 2–3 broadcast commits stay unvalidated: none is made |
| ≥ 70% truth-in-set, and the `last_core_bs` rule holds on every DEV frame | The front end transfers; broadcast roles 2–3 commits still need E1 to allow them (below) |
| 40–70%, or any `last_core_bs` mismatch | Broadcast roles 2–3 commits need a front end recalibrated without DEV, then a new F-DEV on new broadcast data |
| < 40% | No broadcast roles 2–3 commits |

**Dependence on E1.** Round 2 replaces the memo's five outcomes (section 4(1)) with **E1's frozen verdict list**, `examples/dec01/a3t-v2-e1/protocol.md` section 5 (`e1_summarize.py` `verdict()`, applied in that order). S_m is the number of leaking m-instances (a wrong prefix keeps a gate survivor), N_m the included instances. E1's E2 and E3 are the memo's later broadcast experiments, not this note's arm E2. In every row, syn-dev roles 2–3 work may proceed with m\* from the calibration; the rows differ in what broadcast use needs.

| E1 verdict (protocol.md section 5) | Memo's name | Consequence for roles 2–3 |
|---|---|---|
| **INCONCLUSIVE_KEY_AUDIT** (> 2% of primary groups key failures) | pause | F-DEV does not run until the key audit is done and E1 is re-registered; no broadcast roles 2–3 commit |
| **INCONCLUSIVE_ERRORS** (> 1% of primary instances errors) | — | As the row above: E1 is fixed and re-registered first; F-DEV waits; no broadcast commit |
| **PASS** (S4 = 0, no leak at m = 5–7, N4 ≥ 300) | pass | The broadcast path stays open; it still needs F-DEV and the role-3 go rule. Broadcast use keeps the calibration's m\* (≥ 4). Roles 2–3 broadcast j9 commits only if E1's j9 rule allows broadcast j9 (PASS with the truth-(b) bound ≤ 4%); otherwise broadcast roles 2–3 commits stop at j8 |
| **INCONCLUSIVE_UNDERPOWERED** (S4 = 0, no leak at m = 5–7, N4 < 300) | — | No broadcast roles 2–3 commit until E3 supplies the instances and settles E1's question |
| **FAIL_ABOVE_M4** (S4 = 0, a leak at m = 5, 6 or 7) | v3 | Broadcast stays exploratory. For any broadcast use, m\* must exceed v3's cut-off (above the largest leaking m), and broadcast commits wait for v3's test on E3 |
| **FAIL_M4_PASS_M7** (S4 ≥ 1, S7 = 0, N7 ≥ 100) | v3 | For any broadcast use, m\* must be at least the m from which v3 takes its eligibility (the leak curve), and broadcast commits wait for v3's test on E3 |
| **FAIL_M4_M7_UNDERPOWERED** (S4 ≥ 1, S7 = 0, N7 < 100) | — | Broadcast stays exploratory pending E3; no broadcast roles 2–3 commit until E3 settles it |
| **KILL_BROADCAST_TRANSFER** (S4 ≥ 1, S7 ≥ 1) | kill | Roles 2–3 stay syn-dev exploratory; no broadcast commit; a second, independent evidence type is required before any broadcast TCX20 commit |
| **Widening** (E1: kept only if N4 ≥ 300, W4 = 0 and the verdict is not INCONCLUSIVE_KEY_AUDIT or _ERRORS; otherwise v2.1) | v2.1 | The role-3 back end uses width-25 widening only if E1 keeps it. Under v2.1 (E1's expected outcome) it uses none, and section 12's widening row (about 9 CPU-h) drops |

E1's frozen verdict has no truth-failure branch: the memo's "truth fails in ≤ 3%" pass condition and "> 10%" kill trigger are not part of it, so the gap between them that the round-2 check found (truth failing in 3–10% of roles with no leak) does not arise. E1's only truth-failure criterion is the j9 rule's 4% bound, mapped in the PASS row.

**Held-out set (later):** an E2-style sealed synthetic set with the same 0-wrong logic: pass at 0 wrong in ≥ 300 commits over ≥ 8 sources; exactly 1 wrong means not adopted; ≥ 2 means rejected.

## 9. Departures from the next-steps memo

1. **Front-end metric.**
   - **Memo:** "true j0–j4 with correct ctx-HM in the handed-on set".
   - **This note:** the true role-visible part V (26 bits in most roles), at K ≤ 64 (the memo's cap is kept; headline K = 64; unranked roles that do not fit count as misses). V + I is reported beside it. K = 128 would break the cap: it is costed in section 12 only as an alternative and would be a departure needing the owner's explicit OK.
   - **Reason:** 14 bits of j0..j4 never change the spectrum or the gate in any role measured (section 3). Putting them in the set would multiply it with nothing but priors to rank them by.
2. **Role-3 go metric.**
   - **Memo:** "exact j0–j8".
   - **This note:** exact committed V plus j5..j8, with I committed only by the LVQ range check or a registered rule, otherwise filled and flagged.
   - **Interaction with arm I:** if filling I costs more than 10% (by section 8's gate rule, where an interval straddling 10% counts as more) and the I evidence rule fails, role-3 yield still counts V + j5..j8, but the value gate is priced with filled I and decides (section 8).
3. **"Constrained by the exact gate"** in the front end. The gate cannot constrain j0..j4 before the suffix is searched (section 4). The front end uses the exact `last_core_bs` rule, the ALDO vote and header priors; the gate prunes later, jointly; the LVQ range check acts on I.
4. **"LSF/gain continuity."**
   - **Gain and NF:** clear once the overlap length is fixed. They serve only as an alignment check.
   - **LSF continuity:** needs an LSF decoder and a predictor-state hypothesis. The exact LVQ range check is used instead, for what it pins.
5. **The 40–70% front-end band** with "a second failure kills the design". The memo continues at ≥ 70% and kills below 40%, and says nothing in between. Reason: the expected truth-in-set at K = 64 is about 0.66·q3, so the in-between outcome is the likely one and needs a stated consequence.
6. **≥ 2 wrong role-3 commits reject the back-end rule.** The memo says any wrong commit means redesigning acceptance. Reason: two independent failures of the accept rule are evidence against the rule, not just its threshold; held-out logic uses the same split.
7. **The V commit rule** (merged classes across V; only shared, role-visible bits committed). Reason: the LTP gain enters the spectrum only through a threshold, so distinct V can give identical spectra.
8. **Receiver-side eligibility m\* from a pre-registration leak calibration**, with the yield denominator by truth eligibility. The memo kept v2's n_gate ≥ 4. Reason: the per-role leak grows with K × 5 wrong beam prefixes, and an eligibility chosen on the scored roles would be post hoc.
9. **The per-role leak at m\* is a gating criterion** (arm W), with no post-hoc change of m\*.
10. **The 0-wrong tally** (round-2 operator decision; the memo names no control arms): every arm whose rule commits bits counts those commits (O, B, P, N, R, M, G; E2 (a)–(c)); a wrong commit is any committed V, I, j5..j8 or j9 bit that differs; in arm N any accept is a wrong commit. Round 1 counted every arm-R accept among ≥ 2 merged classes as wrong; round 2 counts arm-R accepts by committed bits and reports the multi-class accepts as descriptive. Round 3: the operator confirmed both the arm-R rule and j9 in the tally. N is evaluated only in roles whose pools hold a truth class, and P only where the true V's pool is non-empty; the excluded roles are counted.
11. **Role 2:** any wrong commit with oracle neighbours, or with role 0 only, counts as a wrong commit (the memo's 2× rule alone would let it through).
12. **Additions:**
    - the c = 14 reference arm;
    - the invisible-bit pricing arm (I), run once before the freeze on the spent nov27-programme as value pricing;
    - role 0's LPC (and the AR chain after it) depending on role 3's LSF bits;
    - the LSF LVQ range check as an exact evidence type on I, and I fills drawn only from the LVQ-admissible set;
    - arm F-DEV, a separate registration, without which no broadcast roles 2–3 commit is made;
    - arm D's gating rule, if D is used;
    - the rule for roles with visible j2 b0–b6 but no LTP ranking (full enumeration within K, else a miss).
13. **No params-style prior in a front end meant for broadcast.** The memo's byte beam (option A) is params-style, so it can serve a syn-dev-only front end, not the broadcast one. Reason: F-DEV must test exactly the front end used on broadcast, and params must never touch DEV (section 5).
14. **E1 dependence by E1's frozen verdict list** (section 8) instead of the memo's five outcomes. Reason: E1 was frozen with its own verdict function; the memo's 3% / 10% truth-failure thresholds are not part of it.

## 10. Data, and prior uses of it

**This note (all rounds; round 3 opened no stream).**
- **Read:** only the ten spent round-2 sources, by explicit path (`scripts/r23lib.py` `SPENT`; the same files as `examples/dec01/a3t-v2/scripts/pipelib.py` `POOLS`). The input hashes are in each result's `inputs`.
- **Not opened:** no DEV or TEST capture, key file, syn-test or transfer file, and no sealed task file.

**Prior uses of these sources' roles 2–3:**
- Round 1's L2 test: 100 role-2 and 100 role-3 cases, j4–j8, true reference (`examples/nov30/a3h/tcx20/README.md` section 3c).
- A2's oracle ladder: all roles of 22 joint groups from the nine eval sources (`identifiability/results.md`).
- HQ studies on syn-dev roles 2–3 (`examples/nov30/a3h`, `a3h2/hq-stage2`).
- **This note:**
  - headers of every role-2/3 TCX20 frame (census, LTP, LVQ range);
  - 600 role-3 frames (per-frame visibility) and 791 role-3 roles (role-level visibility);
  - 40 groups' role 1 and role 3 (reference test);
  - 4 role-3 groups (prefix gate): nov27-programme g2, librosa-fishin g28, wjs-07-wellside g21 and librosa-brahms g11.

**Operator decision:** these sources may be used for exploratory roles 2–3 development only; any registered evaluation needs new syn-dev music.

## 11. Exploratory checks run for this note (the "code checks before registration")

All checks:
- ran on one probe process while E1 ran (first round at nice 5; the rerun after the review and the round-2 rerun at nice 19);
- were short (the longest 471 s) and labelled exploratory;
- read the ten spent syn-dev sources only;
- wrote only `results/exploratory_*`, atomically (`r23lib.jdump`; the long checks also write after every case or source);
- used about 7.5 CPU-minutes in the first round, about 10.5 CPU-minutes in the rerun and about 0.3 CPU-minutes in round 2.

All six receipts were regenerated after the review with the current code. **Round 2** changed and reran only `explore_lsf_lvq_range.py` (once, 18 s, nice 19, `TMPDIR` and `--build-dir` in the session scratchpad): it now takes an explicit build directory that must lie under `$TMPDIR` and outside the repository, records the sha256 of all 117 linked lib_com objects (combined `de9ae061…`), the gcc version and the harness binary's hash, and adds the fill measurement of section 6.4. Every figure of the earlier receipt is reproduced exactly; only the object record and the `fills` blocks are new. `explore_prefix_gate.py` was not rerun; only its docstring gained a note on the round-2 rules (below).

**Round 3** ran no exploratory script. It added `results/receipt_scripts.json`, written by a scratch script outside this folder. The file lists, by explicit path, the sha256 of every exploratory script, the LVQ harness source, `r23lib.py`, `work/a3h/tcx20/probe/tcxprobe.py` and the probe binary as they are now. For each receipt it also gives the hash of each generating file at the commit that last wrote that receipt. Every generating file equals that committed version except `explore_prefix_gate.py`. Its only change since `results/exploratory_prefix_gate.json` was committed is round 2's six-line docstring note (`git diff e1fb858 141b14e -- examples/dec01/roles23-design/scripts/explore_prefix_gate.py`: one hunk, 6 lines added, 0 removed; sha256 `48400bcc…` then, `1e697480…` now). The receipts themselves record input hashes but no generating-script hash, apart from the LVQ harness source; a registration must record them (section 14).

| Script → result (rerun seconds) | What it checks | Result |
|---|---|---|
| `explore_structure.py` → `exploratory_structure.json` (3 s) | A: `last_core_bs` against the previous frame's core. B: field positions. C: header priors. D: truth-eligibility census. E: single-bit visibility per frame on 600 role-3 frames | A: 0 / 40,264 mismatches. C: ALDO 99.8%; ctx-HM on 25.0%; LTP on 71.5%; safety-net LSF 28.5%. D: role-3 truth-eligible 750 / 814. E: the per-frame table in section 3. Identical to the first round |
| `explore_role_visibility.py` → `exploratory_role_visibility.json` (17 s; **new**) | Role-level visibility: each shared mask bit of j0..j4 flipped on all of a role's TCX20 frames; frame-type census; ALDO vote; option-B set-size factors | 791 roles: 14 bits never visible (j0 b2–b7, j1); j2 b0–b6 visible in 780; j3, j4 in 791; ALDO vote right in 791; option-B size 128 (k4 = 8) in 780 roles, 32 in 11 |
| `explore_lsf_lvq_range.py` + `lvq_range_harness.c` → `exploratory_lsf_lvq_range.json` (18 s; **new**, round-2 rerun) | The decoder's LSF LVQ index-range check: reference function (unchanged lib_com objects, now hashed) against the closed form; genuine frames; wrong j1 per frame; all 14-bit I hypotheses per role (roles 2 and 3); **round 2:** unconstrained and admissible fills | 0 disagreements on 551,264 index pairs; 0 / 40,264 genuine frames out of range; per role 1.4 bits removed on average, 0.84 bits pinned (j0 b2 in 492/791), truth never excluded. Unconstrained fills out of range: random 56% of values; per-frame neighbour copy 7.6% of frames, ≥ 1 frame in 63% of roles |
| `explore_role3_ref.py` → `exploratory_role3_reference.json` (97 s) | Oracle-prefix L2 det test, j4–j8. Role 3 against the following role 0 and against the same-cycle role 0; role 1 against the same-cycle role 0 on the same 40 groups (4 per source); shuffled-reference control; top-k curve to k = 16 (**new**) | Next table. With role 3's j10 now known in the forced-BER test, every figure is unchanged at two decimals |
| `explore_prefix_gate.py` → `exploratory_prefix_gate.json` (471 s) | 4 role-3 cases with true n_gate 6–10. Hypotheses: T, Tinv (14 role-invisible bits randomised), W4a, W4b, W3, W2 (j2 b7), W0 (j0 b1), and **new** WL (adjacent LTP lag) and WG (same-side gain). For each: random-suffix gate pass, width-5 beam, full (j8, j9) gate, classes; then the **new** merged-class selection and commit rule, with the P and N controls | Tinv identical spectrum and gate 4/4. T passes the gate with its suffix 4/4. **True j5..j7 in the width-5 beam 1/4.** That case gave a single survivor, the truth: merged-class selection accepted it and committed 26 V bits, j5..j8 and 8 j9 bits, all right (outcome exact); P and N empty. The other 3 had empty pools and would abstain. **Wrong V: 27 wrong visible prefixes without a survivor** (one-sided 95% upper bound about 10.5% per prefix, 4 clustered roles), **plus 1 spectrum-identical one**: WG differs from the truth only in a role-invisible bit in wjs-07 g21, so its 0 survivors only mirror the truth's empty beam there; the spectrum-equivalent path was not exercised. The script matches the truth class on all ten bytes and counts N accepts by committed bits; the round-2 rules (role-visible V bits plus j5..j9; any N accept wrong, section 7) give the same result on these four cases, because N had no accept and, among the pooled hypotheses, only T and the spectrum-identical WG (no survivor) carry the true visible V. Under round 3's populations (section 7), N and P apply only in librosa-fishin g28, the one case with a truth class, and there both pools are empty; the other 3 cases are excluded and counted |
| `explore_ltp_prior.py` → `exploratory_ltp_prior.json` (2 s) | Header continuity for j2's LTP lag and gain mask bits, against the following role 0 (no fitted parameters) | 769 roles: lag top-1 0.73 / top-2 0.90; gain 0.76 / 0.98; both top-1 0.58; **both top-2 0.88 (new)**; lag top-2 × gain top-1 0.70 |

**Oracle-prefix L2 test** (`exploratory_role3_reference.json` → `summary`; n = 40 items per cell; strict top-1, ties count against the truth):

| Byte | Role 1, same-cycle role 0 (20 ms) | **Role 3, next-cycle role 0 (20 ms)** | Role 3, same-cycle role 0 (60 ms) | Shuffled reference (role 3 next) |
|---|---|---|---|---|
| j4 | 0.50 (top-5 0.73) | **0.55** (0.78) | 0.38 (0.65) | 0.15 |
| j5 | 0.80 (0.93) | **0.75** (0.95) | 0.50 (0.75) | 0.03 |
| j6 | 0.85 (0.93) | **0.83** (0.93) | 0.70 (0.88) | 0.00 |
| j7 | 0.78 (0.90) | **0.78** (0.90) | 0.68 (0.88) | 0.00 |
| j8 | 0.73 (0.93) | **0.65** (0.90) | 0.50 (0.73) | 0.15 |

j4 top-k for role 3 against the following role 0: top-2 0.68, top-4 0.78, top-8 0.83, top-12 0.88, top-16 0.90.

**Reading.**
- The following role 0 is as good a reference for role 3 as the same-cycle role 0 is for role 1, given a true prefix.
- **Truth retention in the width-5 beam for role 3 is still open: 1 of 4 here.** The four cases were selected with 4 ≤ n_gate ≤ 10 and ≥ 5 scored cycles. The right comparator is round 2's role 1 in the same band: 26 of 44 roles with n_gate 4–10 were accepted, and the truth was in the beam in 12 of 24 roles with n_tcx 4–10 (`examples/nov30/a3h2/tcx20-pipeline/README.md:141-146` and `:155-157`; truth-in-beam by n_gate is not in that README). At a retention of 0.5–0.6, seeing at most 1 of 4 has probability 0.18–0.31. So 1/4 is not evidence that role 3 is worse; it is the first thing arm O must measure.

## 12. Cost estimates

All estimates are for one probe process. **Measured:** 471 s for 32 V-prefix hypotheses in the rerun (`exploratory_prefix_gate.json` → `seconds`; 338 s for 24 in the first round), so about 14.5 s per V-prefix. Round 2's role-1 evaluation gives about 15 s per role on 2 processes (`examples/nov30/a3h2/tcx20-pipeline/README.md:387`).

**Role count and its source.** 150 truth-eligible role-3 roles: 25 per source from ≥ 6 new syn-dev music sources (section 7). The spent sources show this is available in TCX-heavy music (750 truth-eligible of 814 roles over 10 sources).

**Cost model** (round 3: one model for every row, replacing round 2's three enumeration figures). Per V-prefix:
- t = b + e = 14.5 s. b = 3.0 s is the width-5 j5→j7 beam. e = 11.5 s is everything after it, called **the (j8, j9) enumeration part**: the five (j8, j9) enumerations plus the remaining per-prefix work. That work includes the exploratory random-suffix check (about 1 s), which a registration may drop, so e is slightly conservative. The split is estimated from decode counts.
- **Option C** is assumed to cut e five-fold (untested): e_C = 2.3 s, so t_C = b + e_C = 5.3 s.
- **Option D** runs the beam for all K V-prefixes and the enumeration part only for the top F = 8: K·b + F·e per role (K·b + F·e_C with C).
- **Widening** costs 5·t per widened prefix (5·t_C with C), on F_w = 4 prefixes in the roughly 75% of roles with an empty pool.
- **O, W and G** cost t per searched prefix (t_C with C); G searches one role-1 prefix per role and gap. **R** is a full rerun of B's plan on 30 roles.

**Per role, arm B (the registration uses K ≤ 64; K = 128 rows are the costed alternative only):**

| Plan | Per role | 150 roles |
|---|---|---|
| **B, K = 64** | 64·t = 928 s, **~15.5 min** | **~38.7 CPU-h** |
| B + D (F = 8), K = 64 | 64·b + 8·e = 284 s, ~4.7 min | ~11.8 CPU-h |
| B + C, K = 64 (C untested) | 64·t_C = 339 s, ~5.7 min | ~14.1 CPU-h |
| B + C + D, K = 64 | 64·b + 8·e_C = 210 s, ~3.5 min | ~8.8 CPU-h |
| *Alternative (departure):* B, K = 128 / B + D / B + C / B + C + D | ~30.9 / ~7.9 / ~11.3 / ~6.7 min | ~77.3 / ~19.8 / ~28.3 / ~16.8 CPU-h |

**Per arm, role-3 registration, K = 64, without C or D (the headline):**

| Arm | CPU-h |
|---|---|
| F (header priors and j4 det for each (j0..j3) hypothesis) | ~0.2 |
| O (one V-prefix per role: 150·t) | ~0.6 |
| B (150 × 64·t) | ~38.7 |
| P, N, M | 0 (stored pools, subsets) |
| W near-equivalent additions (up to 10 per role: 150 × 10 × t; an upper bound, since those already in the handed-on set come from B's pools) | ~6.0 |
| R (30 roles, full rerun at K = 64: 30 × 64·t) | ~7.7 |
| Widening (F_w = 4 at width 25, 5·t each, on the roughly 75% of roles with an empty pool; drops under E1's v2.1) | ~9.1 |
| G (150 role-1 roles, 2 gaps: 300·t) | ~1.2 |
| **Total** | **~63.5 CPU-h (~21 h on 3 workers)** |

**Outside the registration total: exploratory value pricing on the spent nov27-programme** (round 3; arms I and V are treated alike). Arm I takes about 1 CPU-h and runs once, before the freeze. Arm V takes about 1 CPU-h and runs after the registered arms report, because it prices their measured commit shares. Both run in A1's harness and score no recovery rule (section 7).

- Under E1's v2.1 (no widening) the total is about 54.5 CPU-h.
- With D at K = 64 it is about 31 CPU-h; with C, about 23; with C and D, about 17 (the j5→j7 beam then dominates).
- **Costed alternative, K = 128 (a departure from the memo's cap, needing the owner's explicit OK; not proposed):** about 110 CPU-h without C or D (B ~77.3, R ~15.5, the other rows as above); with D about 41, with C about 40, with C and D about 26.5.
- **Before freezing (exploratory, spent sources):** the leak calibration (60 roles at the registered K: 60 × 64·t ≈ 15.5 CPU-h at K = 64 without C; 60 × (64·b + 8·e_C) ≈ 3.5 with C and D), the j4 top-k curve (under 1 CPU-h), arm I (about 1 CPU-h, on the value-pricing line above) and, if D is used, the D-prune measurement (part of the calibration run).
- **Role 2 (E2):** three neighbour conditions, so about 3× role 3's B cost, in its own registration.

**Budget and precondition.** This note uses 36 CPU-h (12 h on 3 workers) as the budget for one registration, and every run must checkpoint per role (container restarts happen). At K = 64 the role-3 registration exceeds it without C or D (about 63.5 CPU-h, or 54.5 without widening). **Precondition: build and validate option C before registering** (recommended; per operator decision not built here; about 23 CPU-h with C). D alone would also fit (about 31 CPU-h), but only as a measured arm whose prune share passes the 90% rule (section 8); add it if the estimate with C is still above budget.

## 13. Open questions (with the operator's decisions)

1. **Spent sources** — *decided:* the ten spent round-2 sources may be used for exploratory roles 2–3 development only; any registered evaluation needs new syn-dev music (a later download).
2. **The memo's "stand-in-gap arm"** — *open:* is arm G (section 7) the intended meaning?
3. **Rebuilding params** — *decided:* it may be rebuilt on prior-pool data only, for syn-dev use, never on DEV. This note adds: leave-one-album-out (section 5), and no params figure is used for option B's expected truth-in-set.
4. **LSF canonicality** — *partly answered, partly open:* the LVQ index-range part is answered (section 2 point 3; an exact, partial check). Still open: do genuine TCX20 frames ever trigger the decoder's LSF reorder or spacing repair? That depends on the predictor state; a cheap test is a hook in a scratch copy of `lsf_end_dec`, with a positive control on genuine frames.
5. **The `last_core_bs` rule on broadcast** — *decided:* it may be checked on DEV role 0 only inside a future registration that names those files. This note puts it in arm F-DEV.
6. **Checkpointed TCX20 probe (option C)** — *decided:* recommended before a roles 2–3 registration, not built here.
7. **New:** which prior should rank j3 (and j2 on LTP-off frames)? No usable one exists. A purpose-built IGF-level continuity score against the following role 0, like `explore_ltp_prior.py`, is the cheapest candidate; it should be measured exploratorily on the spent sources before a registration fixes k4 (K itself is capped at 64).
8. **j9 in a roles 2–3 registration** — *open (round 3).* The operator confirmed that committed j9 bits enter the 0-wrong tally in every arm. Still open: does the registration keep j9 committed under v2's uncontested rule, leave j9 uncommitted, or adopt a stricter j9 rule? The evidence against the uncontested rule is round 2's role-1 truth-class-removed (noT) pools at n_gate ≥ 4. There it committed a wrong j9 bit in 16 of 142 roles (11%), and every j9 commit in those pools was wrong (`examples/dec01/a3t-v2/results/check_v1_records.json`; `examples/dec01/a3t-v2/protocol.md:200`). With j9 counted, the same failure in a role-3 arm counts as a wrong commit. E1's j9 rule also governs broadcast j9 (section 8, PASS row).
9. **Counting across arms** — *open (round 3).* Does a role whose wrong accept appears in several arms count once in the tally, or once per arm? An example is a wrong class accepted in both P and N. The round-3 populations of P and N (section 7) remove the duplicates of B in roles where those controls change nothing; they do not settle this. A registration must fix it before freezing.

## 14. What a future roles 2–3 registration needs (not written here)

- **Draft status:** its protocol is a draft until the operator commits its `MANIFEST.sha256`.
- **Scheduling beside E1:** any registered run starts after E1 finishes. Its driver must refuse to start while an `e1_adapter.py` process is running (`pgrep -f e1_adapter`) unless an explicit `--allow-beside-e1` flag is given; the flag must be recorded in the run log and listed as a departure needing the owner's explicit OK (the operator's rule for this session's other tracks, applied here too).
- **Code checks before freezing:**
  - a preflight hash check, as in `examples/dec01/a3t-v2/scripts/preflight.py`;
  - a driver that refuses to run unless its `protocol.md` is committed and unmodified (`run_v2.py:66-70`, `committed_unmodified()`);
  - a known-answer mask test;
  - a determinism check on resume, with per-role checkpoints;
  - a smoke run on spent roles that reproduces `exploratory_prefix_gate.json` on its four cases, including the merged-class selection outcomes, **with the truth class found on the role-visible V bits plus j5..j9** (section 6.3 step 5), never on all ten bytes; the smoke run also constructs a spectrum-equivalent case (a V′ that differs from a surviving true V only in a role-invisible bit) and checks that the commit rule leaves that bit unresolved;
  - **the control populations** (section 7, round 3): the code evaluates N only in roles whose pools hold a truth class, and P only where the true V's pool is non-empty, and it reports the excluded roles' counts. The smoke run checks this on its four cases: N and P apply in librosa-fishin g28 and are excluded in the other three. The exploratory `explore_prefix_gate.py` does not implement these populations (its N and P run in every case), but on its four cases the outcomes are the same;
  - **generating-script hashes in every receipt:** each run receipt records the sha256 of its generating script and of every pinned file (the r23lib-equivalent library, `tcxprobe.py`, the probe binary, the LVQ harness source and objects), and `protocol.md` is listed in `MANIFEST.sha256`. The exploratory receipts do not do this; `results/receipt_scripts.json` supplies the hashes after the fact (section 11);
  - **a decode check of section 2 point 1's source reading:** one spent stream decoded by stock `EVS_dec` with one LVQ-out-of-range LSF fill in one TCX20 frame, against the exact stream. The check confirms that the following frame is decoded, not concealed (if it is concealed, the source reading is wrong and section 2 point 1 must be revised), and it records how far the error-path LSFs propagate;
  - the LVQ positive control and the closed-form check of `explore_lsf_lvq_range.py`, plus the fill check: every fill drawn from the admissible set is in range on every frame;
  - **the LVQ harness build:** the lib_com objects are either hashed and the hashes listed in the manifest, or rebuilt from the hashed reference tree (`work/ref/evs/src/c-code/lib_com`) inside the run; the harness build directory is set explicitly (under `$TMPDIR`, outside the repository), as `explore_lsf_lvq_range.py --build-dir` now does. The object hashes recorded in round 2 (`exploratory_lsf_lvq_range.json` → `harness.lib_com_object_record`) are the reference for that check.
- **Registered K ≤ 64** (the memo's cap; headline K = 64). K = 128 needs the owner's explicit OK as a departure (sections 9, 12).
- **Front end:** if it is meant for broadcast, no params-style prior (section 5); F-DEV then runs exactly it.
- **The 0-wrong tally** as in section 8: every arm whose rule commits bits, G included; committed j9 bits count in every arm; any accept in N is wrong, with N evaluated only in roles whose pools hold a truth class. It must also settle the open questions Q8 (j9) and Q9 (counting across arms) before freezing.
- **Arm I's gate rule** as in section 8: the random fill's share pooled over both draws and all eligible frames, its Clopper-Pearson 95% interval, and a straddle taking the > 10% branch. Arms I and V stay outside the registration total.
- **Exploratory steps on the spent sources, before freezing:** the leak calibration that sets m\* (if it yields no m_cal, no registration with this rule; section 8); the j4 top-k curve that sets k4; the j3 prior's top-k; the D-prune share if D is used; arm I in A1's harness, once, on nov27-programme (value pricing, which fixes the I policy).
- **Option C built and validated** (section 12).

## 15. Hygiene record for this note

**Written:** only this folder (`design.md`, `scripts/`, `results/exploratory_*`, and from round 3 `results/receipt_scripts.json`). Nothing was committed or added to git, and no other file was edited. The review round added `scripts/explore_role_visibility.py`, `scripts/explore_lsf_lvq_range.py`, `scripts/lvq_range_harness.c` and their two results, edited the other scripts, and regenerated every result. The harness binary is built in a temporary directory (here under the session scratchpad) and deleted by the script. A one-off test build in the scratchpad (`lvqtest/`) was deleted. No bytecode files are left in `scripts/`.

**First round — read:**
- **Docs:**
  - the memo, the 2026-12-01 handoff, the roadmap, the 2026-11-30 handoff review;
  - `examples/nov30/a3h/tcx20/README.md`;
  - `examples/nov30/identifiability/results.md` (lines 1–40 and 150–200);
  - `examples/nov30/a3h2/tcx20-pipeline/README.md` (a grep, then lines 250–300 and 380–395).
- **Code:**
  - `scripts/mask_method_params.py` (lines 1–80 plus a grep);
  - `examples/dec01/a3t-v2/protocol.md`, `scripts/pipelib.py` and `run_v2.py`'s `committed_unmodified()`;
  - `work/a3h/tcx20/probe/README.md` and `tcxprobe.py`;
  - EVS reference sources under `work/ref/evs/src/c-code`.
- **Data:** the ten spent syn-dev streams, by explicit path.
- **Cited in the first round but not read then** (review finding 14): `examples/nov30/identifiability/receipts/fit.json`, `examples/nov30/a3h2/hq-stage2` and `work/a3h/tcx20/scripts/l2_test.py`. Verified in the review round (below).

**Review round — read:** `design_review.json`; the memo in full; `examples/nov30/byte-sensitivity/results.md` (lines 120–160 and a grep for EERF); `examples/nov30/a3h2/tcx20-value/README.md` (lines 1–40); `examples/nov30/a3h2/tcx20-pipeline/README.md` (lines 30–40 and 136–165); `examples/nov30/identifiability/receipts/fit.json` (first 1,500 bytes and a grep), `examples/nov30/identifiability/results.md` (a grep: line 21 states the leave-one-source-out fit); `examples/nov30/a3h2/hq-stage2/README.md` (a grep for "checkpoint": lines 1, 33, 82–94, 146); `work/a3h/tcx20/scripts/l2_test.py` (lines 1–25); `work/a3h/tcx20/probe/build.py` (lines 25–110), `build.log` (head) and `tcxprobe.py` (record layout, `canonical`, `determined`); EVS sources `lib_com/mslvq_com.c`, `lib_com/lsf_tools.c`, `lib_dec/lsf_msvq_ma_dec.c`, `lib_dec/lsf_dec.c`, `lib_dec/dlpc_stoch.c`, `lib_dec/dec_prm.c` (lines 262–325, 650–730), and greps of `tcx_ltp.c`, `cnst.h`, `stat_dec.h`, `prot.h`, `rom_com.h`; the reviewer's scratch scripts `rv_check1.py` and `rv_check2.py` in the session scratchpad. **Data:** the ten spent syn-dev streams only, by explicit path.

**Directories listed:** first round: `ls` of single named directories only (`examples/dec01`, `examples/dec01/a3t-v2`, its `scripts`, `examples/nov30/a3h2/tcx20-pipeline`, parts of `work/`). Review round: this track folder and its `results/` and `scripts/`; `docs/`; `work/phase1/streams/prior`; `work/a3h/tcx20/probe` and its `obj/` (piped through `grep`/`head`); the reviewer's scratch folder. `ls -la` of three explicitly named, non-sealed files (the cited files above). `pgrep -fa e1_adapter` (process list only). No git command was run in the review round.

**Round 2 — written:** `design.md` (edited); `scripts/explore_lsf_lvq_range.py` (explicit `--build-dir` under `$TMPDIR`, object hashes, fill measurement); `scripts/explore_prefix_gate.py` (docstring note only; logic unchanged, not rerun); `results/exploratory_lsf_lvq_range.json` (regenerated by one rerun; all earlier figures identical). In the session scratchpad only: `round2-roles23/` (backups of the round-1 `design.md`, script and result; the run log; `tmp/`, the `TMPDIR` and build directory, left empty by the script). No bytecode files were written. Nothing was committed or added to git; no git command was run.

**Round 2 — read:** the round-2 check (`round2/roles23.json` in the session scratchpad); `design_review.json` (finding 5); `examples/dec01/a3t-v2-e1/protocol.md` by explicit path (its headings, then lines 110–172: sections 5 and 6); `docs/next-steps-memo-2026-12-01.md` (a grep for its E1 outcome terms); `examples/nov30/a3h2/tcx20-value/README.md` (lines 1–40); this track's scripts and result summaries; EVS sources `lib_com/mslvq_com.c` (lines 220–240), `lib_dec/dec_LPD.c` (110–140), `lib_dec/dec_acelp_tcx_main.c` (280–310), `lib_dec/lsf_dec.c` (440–470), and greps of `BER_detect`, `lpc_unquantize`, `lsf_end_dec` and `concealWholeFrame` under `work/ref/evs/src/c-code/lib_dec` and `lib_com`. **Data:** the ten spent syn-dev streams only, by explicit path (the rerun). **Listed:** this track folder, its `scripts/` and `results/`; the scratchpad's `round2/` folder (three file names) and its top level. **Processes:** `pgrep -fa e1_adapter | wc -l` (2 lines), a `pgrep` for this note's own scripts (none), `nproc`, `uptime`. E1's folder and processes were not touched; one nice-19 process ran at a time.

**Round 2 — printed names that touch DEV or sealed material** (names only): E1's protocol section 5 printed a DEV capture label (6140). The memo grep printed its lines 29 and 163, which name DEV capture labels (6140, 3205), and its line 89, which names a derived seed-scan receipt that holds a key inside the TEST counter window (the receipt was not opened, listed or stat-ed). The tcx20-value README printed a DEV capture label (3205) and that study's own description of an earlier metadata-only walk. No sealed capture name and no key value was printed; no DEV or TEST file was opened.

**Disclosures.**
1. First round: at the start of the session, `git status --short | head -30` was run. Git stats every tracked file in the working tree and walks untracked directories, including `contrib/` and `examples/`. It printed 12 lines: the modified and untracked names under `examples/dec01` (other tracks' drafts and E1's records file). This was metadata only; no file content was opened or printed.
2. First round: a `wc -l` with a glob under `examples/dec01/a3t-v2/scripts/` was refused by the permission system before it ran. It was re-done with explicit paths.

**Round 3 — written:** `design.md` (edited) and `results/receipt_scripts.json` (new; written atomically by `make_receipt_scripts.py` in the session scratchpad's `round3-roles23/`, which reads only the named files and the git objects of the named track paths). No script in `scripts/` was changed and no exploratory script was run. In the session scratchpad only: `round3-roles23/` (backups of the round-2 `design.md` and `explore_prefix_gate.py`; the old and new section 12; the generator; `tmp/`, the `TMPDIR`). No bytecode files were written (`PYTHONDONTWRITEBYTECODE=1`, `python3 -I`, nice 19, one process at a time). Nothing was committed or added to git.

**Round 3 — read:** the round-3 nits (`round3/roles23.json` in the session scratchpad); this note; `design_review.json` (its first 50 lines); `scripts/r23lib.py` (lines 1–80); `scripts/explore_prefix_gate.py` (a grep, then lines 192–250 and 355–380); the six receipts (keys, the role-3 census, per-case selection outcomes, per-source role and frame counts); `work/a3h/tcx20/probe/tcxprobe.py` (a grep) and `build.json` (keys and the binary hash); `work/a3h/a1-value/README.md` (a grep for the decoder); `examples/nov30/byte-sensitivity/results.md` and `examples/nov30/a3h2/tcx20-value/README.md` (a grep for "equivalent erasure", DEV labels masked); `examples/nov30/a3h2/tcx20-pipeline/README.md` (greps for j9 lines, masked); `examples/dec01/a3t-v2/protocol.md` (a masked grep, then lines 189–203); `examples/dec01/a3t-v2/results/check_v1_records.json` (its noT blocks only); `docs/handoff-2026-12-01.md` (a grep for "hygiene", then a masked extraction of the 'Data-hygiene disclosures' section, only to cite item numbers); EVS sources `lib_com/bitstream.c` (960–1010, 1040–1075, 1530–1550, 2058–2080 and its function list), `lib_dec/decision_matrix_dec.c` (200–245), `lib_dec/dec_acelp_tcx_main.c` (20–60, 150–175, 270–372), `lib_com/mslvq_com.c` (222–240, 307–362), `lib_com/lsf_tools.c` (983–1040), `lib_dec/lsf_dec.c` (440–470, 495–503 and a grep), `lib_dec/fd_cng_dec.c` (285–310), `lib_dec/post_dec.c` (90–112), `lib_dec/decoder.c` (140–166), `lib_dec/evs_dec.c` (630–648 and a grep), and greps of `BER_detect` over `lib_dec/*.c` and `lib_com/*.c` (globs under `work/ref` only). **Data:** none; no stream was opened this round. **Git:** `ls-files`, `log`, `diff` and `show` on explicit track paths only (no `git status`). **Listed:** this track folder, its `scripts/` and `results/`; `work`, `work/a3h`, `work/a3h/a1-value`, `work/a3h/tcx20/probe`; `examples/dec01/a3t-v2/results`; the scratchpad's top level, `round3/` and `round2-roles23/`. **Stat:** `tcxprobe.py`, the probe binary, this track's scripts and receipts (mtimes). **Processes:** none listed this round. E1's folder and processes were not touched.

**Round 3 — printed names that touch DEV or sealed material** (names only). The masked extraction of the handoff's hygiene section replaced capture ids, four-digit numbers, long hex strings and capture-file patterns before printing. It still printed some paths: the seed-scan receipt named in its item 4, `examples/nov30/key-sweep/receipts/seedscan/summary.json` (a receipt holding a key inside the TEST counter window; the line was cut before any key value; the file was not opened, listed or stat-ed); `examples/nov30/a3h/tcx20/results/wrong_key_check.json` (item 9; a receipt holding DEV file hashes; not opened); E1's completion-receipt path from item 13 (not stat-ed); and the names of four `contrib/kcbsdrm/scripts/` code files and three `.pyc` files from items 6 and 8 (code, not data; not opened). No capture id, DEV label, key value or sealed file name was printed. One loop printed only line numbers (no line text) for the terms "6140" and "3205".

**For the operator.** The session hygiene record, `docs/handoff-2026-12-01.md`, is maintained by the operator, not by this track. After round 2 the operator moved this track's pending items into its 'Data-hygiene disclosures' section:
- **Recorded as item 5** ("`git status` walks"; its second bullet names this agent): disclosure 1, the first round's `git status --short | head -30` walk (metadata only, under `contrib/` and `examples/`; 12 names printed).
- **Recorded as item 12** ("A seed-scan receipt named"): round 2's print of memo line 89, which names the derived seed-scan receipt holding a key inside the TEST counter window (not opened, listed or stat-ed; no key value printed).
- **Not found as a separate item:** round 2's prints of DEV capture labels (names only: 6140 from E1's protocol section 5 and memo line 29; 3205 from memo line 163 and the tcx20-value README). Items 9 and 11 record other tracks' DEV prints, not these. They stay listed here (round 2, above) for the operator to add or to place under an existing item.
- **Same kind as item 13** ("Process table and E1 receipt"; it names the a3s-fill agents, not this track): the review round's `pgrep -fa e1_adapter` and round 2's `pgrep -fa e1_adapter | wc -l`. Both read the process table only and touch no data.
- **New in round 3, for the operator:** the round-3 prints above (the paths of the item-4 seed-scan receipt and of `wrong_key_check.json`, printed while reading the handoff only to cite item numbers).

**Never opened, listed, stat-ed or hashed:** any DEV or TEST capture or key file, syn-test source, transfer dump or sealed task file.

## 16. Changes after the design review

### 16.1 Round 1: the design review

Each finding of `design_review.json` (in its order) and what changed. Where round 2 changed a round-1 answer, the item says so and section 16.2 has the detail.

1. **Blocker — V/I split per frame instead of per role.** Added `explore_role_visibility.py` (role-level census; it reproduces the reviewer's counts). V and I are now defined per role: I = j0 b2–b7 and j1 (14 bits), V = the other 26, with role-invisible V bits under the selected hypothesis moved to I by a receiver-side check; 2-bit overlap roles are a separate stratum (section 6.2). The bottom line now says 14 role-level invisible bits and withdraws "16 + 5.4". Option B's set is redone (128 at k4 = 8; 64 at k4 = 4; the old "2 × 1 × 2 × 8 = 32" is gone), its expected truth-in-set at K = 64 is about 0.68·q3 (round 2: about 0.66·q3, with the unranked roles as misses), and the cost table is redone (sections 6.2, 12). The note says plainly that K ≤ 64 at 70% is probably out of reach without a cheaper j2/j3 resolution (option D, a truncated-suffix pre-filter once C exists, or a near-perfect j3 prior).
2. **No commit rule for spectrum-equivalent V.** Added merged classes across V on identical `|x|·D` and D, and an uncontested commit rule: only V bits shared by every member and role-visible are committed (section 6.3 steps 4–6). Arm P now counts a wrong commit only on committed bits. Arm W adds near-equivalent wrong V (adjacent lag, same-side gain, single j3 bits). `explore_prefix_gate.py` implements the rule (`select()`), the P and N controls, and the WL and WG hypotheses.
3. **"LSF bits: none in the parse" was wrong.** Sections 2 and 4 now describe the LVQ index-range check (`decode_indexes` → `BER_detect`) and where j1 and j0 b7 sit in the index. Added `explore_lsf_lvq_range.py` with `lvq_range_harness.c`, which calls the reference functions unchanged: 1.4 of 14 bits removed per role on average, j0 b2 pinned in 492/791 roles, truth never excluded, all genuine frames in range. Added as an exact evidence type on I (section 6.4). The reorder/spacing question stays open (Q4).
4. **Post-hoc, circular eligibility.** Eligibility is now split: the yield denominator is truth-eligible (fixed before any run); the rule's receiver-side m\* is fixed before any blind scoring from an exploratory leak calibration on the spent sources (m\* = max(4, m_cal + 1)); B is reported at every m; the leak is reported per role at the registered K and gates (sections 6.3, 8). The circular definition is gone.
5. **Decision rules did not cover every outcome.** Section 8 is rewritten as outcome tables: every arm is gating or descriptive; arm I's metric is defined (fill-cost share of A1's equivalent erasure on nov27-programme, worse fill; round 3: the random fill pooled over both draws, with a Clopper-Pearson interval, section 16.3) with the "rule fails" branch; the arm and denominator are named for the 50% and 25% thresholds; accepts in P and R count as wrong commits when any committed bit (V, I, j5..j8, j9) differs, and any accept in N counts as a wrong commit (round 2; round 1 had counted R accepts by a multi-class rule and N accepts by committed bits only); M, G and E2(c) are descriptive for yield, and their wrong commits count (round 2); a wrong commit in role-2 arm (a) counts; the value gate is 45.0% equivalent erasure (LSD below 8 kHz, whole-role) on nov27-programme; every E1 outcome is mapped (round 1: the memo's pass, v2.1, v3, kill and pause; round 2: E1's frozen verdict list); yields count committed bits only; front-end and back-end eligibility are named separately.
6. **Option B used non-transferable figures; the refit leaked.** Option B's expected truth-in-set no longer uses params' j3 figure: j3 is an explicit unmeasured factor q3. Leave-one-album-out (wjs tracks and wangjaesan-02 as one album) and no DEV input are required, in sections 5 and 6.4. The j4 top-k curve is now measured to k = 16 (exploratory, n = 40), and the registration must fix k4 from a larger pre-freeze measurement.
7. **Tinv claim overstated.** Restated everywhere as "14 bits (j0 b2–b7, j1) randomised, identical `|x|` and gate in 4/4", with the 791/791 role-level census beside it; the script records the randomised bits.
8. **No broadcast check of the front end.** Added arm F-DEV, a separately registered front-end run on DEV role 1 as pseudo-hidden bytes against role 0 (with the `last_core_bs` rule on DEV), with its outcome table; without it no broadcast roles 2–3 commit is made (sections 7, 8).
9. **CPU estimates on the wrong K, no total.** Section 12 now gives per-role and per-arm figures at the corrected K, a registration total (round 1: about 108 CPU-h at K = 128 without C or D; round 2: about 64 CPU-h at the registered K = 64, with K = 128 only a costed alternative; round 3: about 63.5 CPU-h, section 16.3), the role count and its source (150 = 25 × 6 new sources), the pre-freeze calibration cost, and makes option C (and D if needed) a precondition above the 36 CPU-h budget.
10. **Misleading truth-in-beam comparator (nit).** Section 11 now compares with round 2's role 1 in the same band (26/44 accepted at n_gate 4–10; truth-in-beam 12/24 at n_tcx 4–10) and states the selection; at 0.5–0.6, 1/4 has probability 0.18–0.31.
11. **det_score treated role 3's j10 as unknown (nit).** Fixed in `r23lib.det_score` (bit 10 ORed into the known mask for role 3). The reference test and the prefix-gate check were rerun; the reference figures are unchanged at two decimals, and the four prefix-gate cases give the same gate-survivor counts and survivor-curve lengths as before.
12. **Departures list incomplete (nit).** Section 9 now lists the 40–70% band, the ≥ 2-wrong rejection, the go-metric interaction with arm I, and the new departures of this round (V commit rule, m\* calibration, leak gating, arm R counting, role-2 arm (a), F-DEV, D gating).
13. **"Nothing in it is read from earlier frames" (nit).** Section 2 now names the two state reads in `dec_prm()` (the `last_core` guard and the overlap-mode state), says they affect windowing and concealment only, and adds the DTX/SID caveat for broadcast.
14. **Hygiene and citation gaps (nit).** The `git status` walk is marked pending for the session hygiene record (section 15, "For the operator"; that record is outside this folder and is updated by the operator, so it is still pending after round 2). The three cited files were read in this round and are listed; the citations now point at the lines that support them (`identifiability/results.md:21`, `hq-stage2/README.md` lines 1, 33, 82–94).
15. **Arm I not cheap or fully scoped as written (nit).** The cheap arm now names buildable fills (random, neighbour copy; round 2: both drawn from the LVQ-admissible set); the maximum-posterior fill is excluded until an LSF prior exists; the arm reports the full AR propagation chain, which the harness's stream decode captures; the tie-aware / best-of-six difference of A1 and A2 tables is stated (section 6.4).

### 16.2 Round 2: the independent check, under the operator's round-2 decisions

The check (session scratchpad `round2/roles23.json`) found two should-fix problems and eight nits, and judged two round-1 findings partly fixed (5 and 14). Each point, in its order, and what changed.

1. **Arm I fills were not restricted to LVQ-admissible values (should-fix).** Both fills (random and neighbour copy) are now drawn from the LVQ-admissible set under the committed V, the set the exact rule already enumerates for pinning; the neighbour copy becomes the admissible value closest to the per-frame copies (section 6.4). Section 2 point 1 now says that an out-of-range LSF fill sets `BER_detect` and conceals the following frame, with the source lines (`mslvq_com.c:232-237`, `lsf_dec.c:454-466`, `dec_LPD.c:127` and `:271/277`, `dec_acelp_tcx_main.c:289-304`, all re-read). (Round 3 found the concealment part wrong and corrected it: section 16.3, item 2.) `explore_lsf_lvq_range.py` now measures the share of unconstrained fills that would have been out of range: random 56% of values (27% with the pinned bits held); per-frame neighbour copy 7.6% of frames and ≥ 1 frame in 63% of roles; majority-vote neighbour copy 35% of roles (sections 4, 6.4, 11). No exploratory script computes fill costs (arm I has not run), so no cost result needed updating. Arm I's metric, its positive controls and arm V now use admissible fills.
2. **Registered K not pinned (should-fix).** The registration uses K ≤ 64, the memo's cap, and every headline is at K = 64: about 15.5 min per role, blind arm about 39 CPU-h, role-3 registration about 64 CPU-h, pre-freeze calibration about 15.5 CPU-h (bottom line, sections 6.2, 8, 12, 14). K = 128 stays only as a costed alternative (about 111 CPU-h) that would be a departure needing the owner's OK (section 9 item 1). Section 12 states its cost model so every row can be recomputed. (Round 3 made the cost model a single one and moved arm V out of the total: about 63.5 CPU-h at K = 64 and about 110 at K = 128; section 16.3, items 3 and 5.)
3. **Unranked roles had no rule (nit).** Roles with role-visible j2 b0–b6 and no LTP ranking get the full enumeration of those values (up to 128) within K if it fits, else count as misses (section 6.2). On the spent sources they are 27 of 791 roles (25 with n_gate ≥ 4), all with all seven bits visible, so none fits at K ≤ 256, and folding them in as misses moves the expected truth-in-set to about 0.66·q3 at K = 64 (0.71·q3 at 128, 0.77·q3 at 256).
4. **"0 of 28" headline (nit).** Now "27 wrong visible prefixes kept no survivor (upper bound about 10.5% per prefix), plus 1 spectrum-identical one (WG in wjs-07 g21)", and 7 of the 27 are near-equivalent (bottom line, sections 4, 6.3, 11).
5. **Tally of P, N and R accepts inconsistent between sections 7 and 16 (nit; round-1 finding 5, partly).** Decided by the operator and now stated identically in sections 7, 8, 9 and 16.1: any accept in arm N is a wrong commit, whatever bits differ; accepts in P and R are wrong when any committed bit (V, I, j5..j8, j9) differs; committed j9 bits enter the tally. Principle: every arm whose rule commits bits counts those commits, so the tally is O, B, P, N, R, M and **G** (and E2 (a)–(c)). The round-1 multi-class rule for R is now a descriptive report (section 9 item 10 says so).
6. **Two unmapped outcomes (nit; round-1 finding 5, partly).** "No m_cal" (a wrong V surviving every gate frame in a calibration role) is mapped to the leak table's second-independent-evidence row (sections 6.3, 8). The E1 table now lists E1's frozen verdicts from `examples/dec01/a3t-v2-e1/protocol.md` section 5 (INCONCLUSIVE_KEY_AUDIT, INCONCLUSIVE_ERRORS, PASS, INCONCLUSIVE_UNDERPOWERED, FAIL_ABOVE_M4, FAIL_M4_PASS_M7, FAIL_M4_M7_UNDERPOWERED, KILL_BROADCAST_TRANSFER, and the widening outcome), each mapped to a consequence and to the memo's name where there is one. E1's verdict has no truth-failure branch, so the memo's 3–10% gap does not arise (section 8; section 9 item 14).
7. **Arm W's near-equivalent count (nit).** Fixed at up to 10 per role (1 adjacent-lag flip, 1 same-side-gain flip, 8 single-bit j3 flips), those already in the handed-on set taken from B's pools; the W row is recomputed as an upper bound, about 6.0 CPU-h (sections 7, 12).
8. **Arm I's status and the spent source (nit).** Arm I runs once, before the freeze, on the spent nov27-programme: oracle and value pricing, the memo's value gate, not a recovery evaluation; its outcome fixes the I policy written into the registration. Arm V is likewise exploratory value pricing on nov27, after the registered arms report (sections 6.4, 7, 8, 12, 14). G is named in the tally (item 5).
9. **F-DEV versus params priors (nit).** Any front end meant for broadcast uses no params-style prior, and F-DEV runs exactly that front end, nothing substituted (sections 5, 7; section 9 item 13).
10. **Truth class matched on all ten bytes in the exploratory code (nit).** The registration and its smoke test find the truth class on the role-visible V bits plus j5..j9 (sections 6.3 step 5, 7, 14). `explore_prefix_gate.py` keeps its all-bytes match, which gives the same classes and outcomes on its four cases; its docstring now says so (logic unchanged, not rerun).
11. **LVQ harness build directory and object hashes (nit).** `explore_lsf_lvq_range.py` now takes an explicit `--build-dir` that must lie under `$TMPDIR` and outside the repository, and records the sha256 of all 117 lib_com objects, their combined hash, the gcc version and the harness binary's hash. It was rerun once; every earlier figure is identical (section 11). Section 14 requires a registration to hash the objects into its manifest or rebuild them from the hashed reference tree, with the build directory set explicitly.
12. **Hygiene (round-1 finding 14, partly).** The `git status` walk is still pending for the session record, which the operator updates; section 15 now lists it, and the round-2 prints of DEV labels, under "For the operator".

Not changed in round 2, by standing operator decision: spent sources for exploratory use only; params on prior-pool data only, never on DEV; option C recommended, not built; the bit-8 (`last_core_bs`) DEV check only inside F-DEV; registered runs after E1, with `--allow-beside-e1` a departure needing the owner's OK.

### 16.3 Round 3: pre-freeze fixes after the second independent check

The second check (session scratchpad `round3/roles23.json`) found six nits and no problem above nit. The operator turned them into eight round-3 points. Each point, in order, and what changed:

1. **Arm N's population.** N is evaluated only in roles whose stored pools hold a truth class. Roles without one (no handed-on V equal to the truth on the role-visible bits keeps the true j5..j7 in its beam) are excluded from N, and their count is reported. A B accept there is judged under B's rule only, so it can no longer count as wrong through N when every committed bit is right (sections 7 and 8, section 9 item 10, section 14). **Addition beyond the operator's points, by the same reasoning:** arm P is evaluated only where the true V's pool is non-empty, since elsewhere P equals B. The checker's further suggestion, counting each role once across arms, is not decided here; it is an open registration question (section 13, Q9). On the four exploratory cases, N and P apply in 1 (librosa-fishin g28) and are excluded in 3; the outcomes are unchanged (section 11).
2. **Concealment citation, and a correction.** The MODE1 path was added beside the MODE2 path: at 13.2 kbps `mdct_switching_dec` sets `mdct_sw_enable = MODE1` (`bitstream.c:979-981`) and switches to MODE2 only for a TCX20 read-ahead core (`:988-1001`); for a following ACELP or HQ frame the test is `decision_matrix_dec.c:223-234` (`bfi = 1`). "Two consequences" now reads "Three consequences". **The sources do not confirm the conclusion, so it is corrected.** Every frame reader clears `BER_detect` before the next frame is decoded (`read_indices`, `read_indices_mime` and `read_indices_from_djb` at `bitstream.c:1072`, `:1547` and `:2078`), and the stock decoder reads each frame before decoding it (`decoder.c:142-165`). A1's harness runs that stock `EVS_dec`. So neither next-frame test sees a flag left by the previous frame's `lsf_end_dec`, and **an out-of-range fill does not conceal the following frame.** What it does: the filled frame's LVQ codevector is zeroed (MSVQ stages kept), its LSFs enter the AR predictor memory (`lsf_dec.c:495-501`), and the flag is set for the rest of that frame. (Round 2 had also attributed the zeroing to `deindex_lvq`; it is done in `decode_indexes`, which `deindex_lvq` calls.) The admissible-fill rule (round-2 operator decision) stands, now on the corrected reason: an out-of-range fill takes an error path no genuine stream takes, and the truth is always admissible. Corrected in the bottom line, section 2 point 1 and section 6.4; section 16.2 item 1 points here. This is a source reading; section 14 adds a decode check.
3. **Arms I and V outside the registration total.** Both are exploratory value pricing on the spent nov27-programme and are now costed on a separate line (section 12), treated alike. The registration total drops from about 64 to about 63.5 CPU-h, only because arm V left it: point 5's single model leaves the K = 64 rows without C unchanged. The totals with C fall by about 2 CPU-h (25 to 23), one for arm V and one because e_C is now 2.3 s instead of round 2's 2.5 s. **Timing is unchanged:** arm I runs once before the freeze, and arm V runs after the registered arms report, because it prices their measured commit shares (section 7). The operator's wording called both "pre-freeze". Running V before the freeze would need commit shares that do not exist yet, so the separate line states each arm's actual timing.
4. **Arm I's gate rule** (section 8, with pointers in sections 6.4, 7, 9 and 14). The gating statistic is the random fill's cost share on nov27-programme, pooled over both draws and all eligible frames (every roles 2–3 TCX20 frame of nov27, listed before the run), with a Clopper-Pearson 95% interval on k = s·n out of n eligible frames, each frame counted once. An upper bound ≤ 10% takes the ≤ 10% row; a lower bound > 10%, or an interval straddling 10%, takes the > 10% branch. The neighbour copy, each draw's share, the spread between draws, a role-level bootstrap interval and the nine-source median are reported beside it and do not gate. **Small-source limit:** nov27 has 16 truth-eligible role-3 roles (150 TCX20 frames) and 16 truth-eligible role-2 roles; with n ≈ 300 the ≤ 10% branch needs s ≤ about 6.5% (5.1% at n = 150). The interval is nominal, because s is a ratio of equivalent-erasure differences and a role's frames share one fill, and the note says so.
5. **One cost model.** t = b + e = 3.0 + 11.5 s per V-prefix, where e, "the (j8, j9) enumeration part", includes about 1 s of other per-prefix work. With C, e_C = 2.3 s; option D is K·b + F·e. Every row of section 12, option C's share in section 6.2 (79%) and the bottom line were recomputed from it: B at K = 64 ~38.7 CPU-h; B + C ~14.1; B + D ~11.8; B + C + D ~8.8; total ~63.5 (54.5 under v2.1; 31 with D, 23 with C, 17 with both); K = 128 about 110; leak calibration about 15.5 (3.5 with C and D).
6. **Receipts.** `results/receipt_scripts.json` lists the current sha256 of the six exploratory scripts, `lvq_range_harness.c`, `r23lib.py`, `work/a3h/tcx20/probe/tcxprobe.py` and the probe binary (which matches its `build.json`). For each receipt it gives the generating files' hashes at the commit that last wrote it. All equal the current files except `explore_prefix_gate.py`, which differs only in round 2's six-line docstring note (`git diff e1fb858 141b14e -- examples/dec01/roles23-design/scripts/explore_prefix_gate.py`: one hunk, +6/−0). Section 14 now requires a registration to record generating-script and pinned-file hashes in each receipt, with `protocol.md` in the manifest.
7. **Operator confirmations.** Arm R accepts count as wrong only when a committed bit differs (confirmed; sections 7 and 8, section 9 item 10). Committed j9 bits enter the 0-wrong tally in every arm (confirmed; sections 7 and 8). Recorded as open registration question Q8: keep j9 committed, leave it uncommitted, or adopt a stricter rule. The evidence is that in round 2's role-1 truth-class-removed pools v2's uncontested rule committed a wrong j9 bit in 16 of 142 roles (11%), and every j9 commit there was wrong (`examples/dec01/a3t-v2/results/check_v1_records.json`; `protocol.md:200`).
8. **Hygiene.** Section 15 now cites where each earlier pending item is recorded in `docs/handoff-2026-12-01.md`: the first round's `git status` walk is item 5, and memo line 89 is item 12. Round 2's DEV-label prints are not found as a separate item and stay listed for the operator. The process checks are of item 13's kind. Section 15 also adds round 3's reads, writes and prints, including the two receipt paths printed while reading the handoff only to cite item numbers.

Not changed in round 3, by standing operator decision: everything listed after section 16.2, plus the admissible-fill rule, the memo-capped K ≤ 64, and arms I and V as exploratory value pricing on the spent nov27-programme. No exploratory script was changed or rerun; the exploratory code still runs N and P in every case and matches the truth class on all ten bytes. A registration's code must implement the section 7 rules (section 14).
