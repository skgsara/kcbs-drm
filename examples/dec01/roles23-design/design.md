# Design note: TCX20 roles 2–3 (role 3 anchored to the following role 0, then role 2)

**Status.** Design note for the next-steps memo, section 3 step 6 and section 4 (2) (`docs/next-steps-memo-2026-12-01.md`). **No registered run was made, and nothing here is a registered result.** The four feasibility checks in `results/exploratory_*` are exploratory development evidence on spent syn-dev sources (section 11). Written 2026-12-01 while E1 (`examples/dec01/a3t-v2-e1`) was running; nothing in E1's folder or process was touched.

**Bottom line.**
- **Expert question 1: yes.** At 13.2 kbps SWB, a TCX20 frame's integer quantised spectrum, including its ctx-HM context, is a function of that frame's 264 bits alone (section 2). Its decoded LPC (LSF) values and its PCM are not: they depend on earlier frames.
- **The memo's front-end metric needs splitting.** About 16 of the 40 bits in j0..j4 never change the integer spectrum or the exact gate. These are j0 bits 2–7 (LSF safety-net flag plus 5 LSF bits), all of j1 (LSF), and on average 1.6 IGF bits in j3. In 4 of 4 role-3 cases, randomising them left the spectrum and the gate outcome identical on every frame. Another 5.4 bits per frame change only header values, not the spectrum. Most of them are j2's LTP lag and gain bits, which reach the spectrum only on ctx-HM frames. Gate and continuity can only find the **visible projection** of j0..j4. The other bits need their own evidence (LSF priors, header continuity), or a priced fill.
- **The memo's anchor holds up in an oracle-prefix check.** Scored against the following role 0, role-3 continuity ranks the true byte about as well as role 1 does against its same-cycle role 0: top-1 0.55 / 0.75 / 0.83 / 0.78 / 0.65 for j4–j8, against 0.50 / 0.80 / 0.85 / 0.78 / 0.73 (40 groups). The same-cycle role 0, 60 ms away, is clearly weaker (0.38–0.70).
- **The exact gate cannot validate a j0..j4 prefix by itself.** With wrong later bytes the true prefix passes as rarely as wrong ones do: 0 of 2,000 random suffixes passed all gate frames, for every hypothesis. The gate only works after the full j5..j9 search. In that search, 20 of 20 wrong visible prefixes left no gate survivor (4 cases, n_gate 2–15 under the hypothesis). That is a small exploratory sample, with a one-sided 95% upper bound of 14%.
- **Price per prefix:** about 14 s on one probe process (measured). At the memo's 64 prefixes that is about 15 min per role, so about 37 CPU-h for 150 roles. That favours the structured front end in section 6.2, option B: 8–32 prefixes per role.

## 1. Questions

1. **Expert question 1** (memo section 6): is a TCX20 frame's integer spectrum, including its ctx-HM context, a function of that frame's bits alone? Which fields do j0..j4 carry? Which codec constraints could pin them without audio? Answered in sections 2–4.
2. **Front end:** how can the true j0..j4 reach a small handed-on set? What does that set cost, and how should the 70% / 40% kill rule be stated? Design in section 6.2; the measurement is left to a future registration.
3. **Role 3, then role 2:** which rule, arms and controls, and which decision rules cover every outcome? Sections 6.3–8.

Out of scope: any registered measurement, HQ frames (A3.H), j10 for role 2, and broadcast data. This note opened no DEV or TEST capture or key file.

## 2. Expert question 1: the answer and the evidence

**Answer.** At 13.2 kbps SWB (12.8 kHz core, IGF on), the TCX20 parse is a deterministic function of the frame's own 264 bits, given the fixed codec configuration. The parse covers every `dec_prm()` field, the arithmetic-coded integer lines `x[0..lgFB)` with their signs and escape LSBs, the residual-quantisation bits, and the ctx-HM configuration that reorders the arithmetic coder's contexts. Nothing in it is read from earlier frames.

**Source reading.** The reference tree is `work/ref/evs/src/c-code`, TS 26.443 16.3.0.

| Item | Where | Why it is frame-local |
|---|---|---|
| LTP state reset each frame | `lib_dec/dec_prm.c:139-140` | `st->tcx_hm_LtpPitchLag = -1; st->tcxltp_gain = 0` at the start of every `dec_prm()`: no stale lag or gain carries over |
| TCX-LTP parameters read every TCX20 frame | `dec_prm.c:636-650`; `lib_com/core_com_config.c:290-302`; `lib_com/tcx_ltp.c:462-515` | `tcxltp = (sr_core <= 25600)` is true at 12.8 kHz. The LTP flag, 9-bit lag and 2-bit gain are read from this frame. `tcx_hm_LtpPitchLag` is recomputed from them, or set from `pit_max` with gain 0 when LTP is off |
| ctx-HM flag and index | `dec_prm.c:695-713`; `lib_dec/ari_hm_dec.c:19-38`; `lib_com/ari_hm.c:77+` | The flag is read only if this frame's `last_core_bs` is not ACELP. `DecodeIndex` reads `NumRatioBits[..][LtpPitchIndex]` bits when this frame's lag is > 0 and its gain > `kLtpHmGainThr` (0.46, `lib_com/cnst.h:1850`), else 8 bits. `ConfigureContextHm(lgFB, nbits_tcx, index, LtpPitchLag)` uses only these frame-local values |
| `last_core_bs` | `dec_prm.c:270` | Read from frame bit 8. `lg`/`lgFB` (`:657-668`), whether the ctx-HM flag is read (`:695`) and the IGF grid (`:722-724`) all depend on this bit, not on decoder history |
| IGF | `dec_prm.c:722-724`; `lib_dec/igf_dec.c:687` | `IGFDecReadLevel`/`IGFDecReadData` are called with `isIndepFrame = 1`, "arith dec force reset" |
| TNS off | `core_com_config.c` `getTnsAllowed` | With IGF on, TNS needs `bitrate > HQ_16k40` (16,400) |
| LPC-shaped arithmetic coder off | `dec_prm.c:687`; `core_com_config.c` `getCtxHm` with `LPC_SHAPED_ARI_MAX_RATE = ACELP_9k60` (`cnst.h:806`) | ctx-HM is on, and the envelope-based coder is used only at ≤ 9.6 kbps |
| Spectrum decoder | `dec_prm.c:747`; `lib_dec/ACcontextMapping_dec.c` | `ACcontextMapping_decode2_no_mem_s17_LC` is the "no_mem" variant. It reads `st` only for the bit pointer and `BER_detect` |

**Empirical evidence:**
- **LIGHT equals STREAM.** LIGHT decodes each frame from the pristine post-INIT state. It equals STREAM in every probe field on all 1,877 TCX20 frames of three streams (`work/a3h/tcx20/probe/README.md`, Validation; `examples/nov30/a3h/tcx20/README.md` section 2).
- **Reproduced.** E1 and v2 rely on the same LIGHT decode, and v2's environment checks reproduced it (`examples/dec01/a3t-v2/protocol.md` section 9).
- **Invisible bits, at role level (this note).** Randomising the spectrum-invisible bits (section 3) left `x` and the gate outcome identical on every TCX20 frame of 4 of 4 role-3 cases (`results/exploratory_prefix_gate.json`, `Tinv_*`).

**What is *not* a function of the frame's bits alone** (each matters for the design):
1. **Decoded LSF / LPC values.** The 31-bit LSF field is "MSVQ-MA" by function name (`lsf_msvq_ma_decprm`, `lib_dec/lsf_msvq_ma_dec.c:20-104`). For TCX20 at 12.8 kHz it is in fact predmode 2 (`lib_com/rom_com.c:9469-9475`, `predmode_tab[1][AUDIO] = 2`): a 1-bit safety-net flag, then 30 VQ bits. When the flag is 0, the LSFs are AR-predicted from the previous frame (`lib_dec/dlpc_stoch.c:66-71`, `lsf_end_dec(..., st->mem_AR, mem_MA, ...)`). On syn-dev that is 71.5% of TCX20 frames (`exploratory_structure.json` C).
   - **Two consequences:**
     - LSF continuity for role 3 can be scored on decoded values only together with a hypothesis for role 2, or on safety-net frames.
     - Role 0's decoded LPC depends on role 3's LSF bits whenever role 0 is AR-predicted. So a wrong LSF fill in role 3 also degrades the exact role 0. That needs pricing (section 6.4).
2. **PCM.** Overlap-add, the LTP postfilter, LPC interpolation and IGF synthesis all carry state.
3. **The field is fixed-length.** The LSF field is 31 bits whatever the safety-net flag (`lsf_allocate(31 - (predmode>>1), ...)` plus the flag bit). So no LSF value changes the parse. In 600 frames, no single flip of an LSF bit changed the parse, the decode kind or the gate outcome (`exploratory_structure.json` E). Whether a wrong LSF index can produce a decoded LSF set that the decoder must repair (reorder or space) was **not checked**. If genuine frames never need such a repair, it would be an LSF "canonicality" evidence type; see section 13.

**For roles 2–3 specifically:**
- The bits that set `lg`, ctx-HM and n_gate lie in j0 and j2, which are masked in roles 2–3. So the integer spectrum is a function of the frame's bits *including hidden ones*.
- The ctx-HM flag sits at frame bit 63, the last bit of j2, on LTP-on frames: 71.4% of TCX20 frames. On LTP-off frames it sits in a clear byte (bit 52).
- **n_gate therefore depends on one shared mask bit**, j2 bit 7 (plus the overlap length), for each role hypothesis. On one role, flipping it moved n_gate from 10 to 2 (`exploratory_prefix_gate.json`, brahms g11, W2).

## 3. What payload bytes j0..j4 carry in a TCX20 frame

**Layout.**
- Bits 0–7 are the clear mode byte. Masked byte j is frame bits 8+24j..15+24j (`work/a3h/tcx20/probe/tcxprobe.py` header).
- Field positions come from probe marks on 40,264 syn-dev role-agnostic TCX20 frames (`exploratory_structure.json` B, field `mean_bits`). The layout table in `examples/nov30/a3h/tcx20/README.md` section 1 gives the same picture.
- Nominal positions assume the usual 1-bit overlap code. Everything after it shifts by 1 bit when the code is 2 bits (0.3% of frames).

| Masked byte | Frame bits | Fields (masked bits per frame, mean) | Clear neighbours |
|---|---|---|---|
| **j0** | 8–15 | `last_core_bs` (1, bit 8); overlap code (1.0, bit 9); LSF safety-net flag (bit 10) and the first 5 LSF VQ bits (6.0) | LSF continues in clear bytes 2–3 (bits 16–31) |
| **j1** | 32–39 | LSF VQ bits (8.0); always inside the 31-bit LSF field | LSF ends at bit 40–41 (clear) |
| — | 40–55 (clear) | TCX global gain (7), noise-fill (3) and LTP flag (1) are **fully clear** in 100% of frames, once the overlap length is known | |
| **j2** | 56–63 | On LTP-on frames (71.5%): LTP lag low 5 bits (b0–b4), LTP gain (b5–b6), ctx-HM flag (b7). On LTP-off frames: ctx-HM index or IGF bits | ctx-HM index mostly clear (bits 64+) |
| **j3** | 80–87 | IGF levels / data (6.6) and tuple-count bits (1.3) | IGF mostly clear (20.8 bits) |
| **j4** | 104–111 | arithmetic-code start (6.6) and tuple-count bits (1.2) | tuple count partly clear |

**Visibility.** Each bit of j0..j4 was flipped one at a time, with every other bit true, on 600 role-3 TCX20 frames (60 per source; `exploratory_structure.json` E):

| Byte | Changes `x` (bits/frame) | Header value only (bits/frame) | Changes nothing in the parse (bits/frame) | Gate rejects a single flip (per frame) |
|---|---|---|---|---|
| j0 | 1.82 (b0 87%, b1 95%) | 0.19 | **6.00** (b2–b7) | b0 86%, b1 89%, b2–b7 0% |
| j1 | 0 | 0 | **8.00** | 0% |
| j2 | 3.43 (b7, the ctx-HM flag, 95%) | **4.43** (LTP lag/gain with ctx-HM off) | 0.15 | b7 62%, b0–b6 18–26% |
| j3 | 5.62 | 0.75 | **1.63** (IGF content that keeps the bit count) | 55–61% |
| j4 | 7.90 | 0.01 | 0.09 | 76–78% |
| **sum** | **18.8** | **5.4** | **15.9** | |

These are single flips. Joint flips can interact: for example, LTP bits become visible when another flip turns ctx-HM on.

## 4. Constraints that could pin j0..j4 without audio

| Constraint | Bits it acts on | Kind | Evidence |
|---|---|---|---|
| **`last_core_bs` = (previous frame is not ACELP-family)**, read from the previous frame's clear mode byte | j0 b0 | **exact rule on syn-dev** | 0 mismatches on 40,264 TCX20 frames: previous ACELP 44/44 → 0, TCX20 39,007/39,007 → 1, HQ 1,213/1,213 → 1 (`exploratory_structure.json` A). Not checked on broadcast; a registration must test it on DEV role 0, which is text-known |
| **Overlap code '0' (ALDO)**, a shared mask bit voted over the role's TCX20 frames | j0 b1 | near-exact prior | ALDO in 40,150 of 40,220 non-transition frames (99.8%). A wrong b1 flips the code on every frame and shifts the parse; the gate rejects 89% of single frames |
| **Clear-field alignment.** Gain, NF and the LTP flag are read from clear bits once the overlap length is fixed; their continuity with the following role 0 checks that hypothesis | j0 b1 (cross-check) | soft, strong | Fields fully clear in 100% of frames (section 3); not separately scored here |
| **Parse validity.** BER exits forced by the hypothesised bytes, for example `lastnz > nt` from the tuple count, or LTP pitch out of range | j3, j4, j2 | exact but weak | Per-frame rates not measured here |
| **The exact gate** (strict `canonical()`: termination, lastnz, no overflow, fill) | j4–j9 jointly, plus everything that shifts the AC start (j0 b0–b1, j2 b7, j3) | exact, **joint only** | It needs the whole suffix. With 2,000 random j5..j9, the true prefix passes 0.4–3.2% of non-ctx-HM frames, the same as wrong prefixes (0–6.3%), and **none** passes all frames (`exploratory_prefix_gate.json`, `random_suffix_gate`). After the full suffix search, 0 of 20 wrong visible prefixes kept a survivor |
| **ctx-HM flag** | j2 b7 | the gate plus a prior (ctx-HM on 25% of non-transition frames) | W2 (b7 flipped): 0 gate survivors in 4 of 4 cases |
| **LTP header continuity** with the following role 0 | j2 b0–b4 (lag), b5–b6 (gain) | soft | Untuned L1 scores on 769 role-3 instances: lag mask top-1 0.73, top-2 0.90; gain top-1 0.76, top-2 0.98; both top-1 0.58. With 10–14 shared LTP cycles: 0.89 / 0.88 (`exploratory_ltp_prior.json`) |
| **IGF level continuity / IGF coder structure** | j3 | soft (params-style) | params L2 top-1 for TCX20 j3 is 1.00 (`examples/nov30/identifiability/results.md:178`) |
| **LSF priors and continuity** (params-style decoded-value LLRs) | j0 b2–b7, j1 | soft; decoded values need the predictor state (section 2) | params L2 top-1: j0 0.42, j1 0.65 (`examples/nov30/identifiability/results.md:175-176`) |
| **LSF ordering, stability, index ranges** | j0 b2–b7, j1 | **none in the parse** (fixed-length field; every pattern parses) | Whether decoded-value repairs ever occur on genuine frames is the open question in section 13 |
| **Gain consistency** | none hidden | — | Global gain and NF are in clear bytes |
| **Prefix-determined continuity** | j4 onwards | soft, strong from j5 | Lines fixed before j4 / j5: 0.1 / 4.0 per frame (`a3h/tcx20/README.md` section 3b). Role-3 det against the following role 0, with an oracle prefix: j4 top-1 0.55, top-5 0.78 (section 11) |

## 5. Params: what it gives, and why it must never touch DEV

- **What params gives at L2.** Field-level params' L2 top-1 for TCX20 j0..j4 is **0.42 / 0.65 / 0.69 / 1.00 / 0.50** (`examples/nov30/identifiability/results.md:175-179`; 52 items from 5 sources, each byte with its earlier bytes true).
  - **Joint top-1** over all five, if independent: about 0.094.
  - **Confident calls** (≥ 0.98) cover only 5.7% of hidden bytes at L2, all correct (`results.md:15`). So A3.0 cannot supply the prefix (memo section 2(a)).
  - **Where params helps:** j3 (1.00) and, partly, j2 (0.69) and j1 (0.65).
  - **Where it is weak:** j0's LSF bits (0.42), and j4 (0.50), where continuity is no better (0.53–0.55).
- **Never on DEV, in either geometry.** Its field marginals are fitted partly on DEV role-0 frames. Its conditional-logit weights are fitted on "own synthetic items and DEV labels" (`scripts/mask_method_params.py:13-27`). On DEV it is in-sample. Any params-style prior used in this design must be refitted on syn-dev prior-pool streams only, leave-one-source-out as in A2 (`examples/nov30/identifiability/receipts/fit.json`), and must not read DEV.
- **Not rebuilt.** `work/methods/` does not exist. Rebuilding the frozen params decoder (`--build`, `--make-train` downloads) is a dependency of front-end options A and B.

## 6. Design

### 6.1 Geometry and references

- **Group layout.** Frame f has role f mod 4 and cycle f div 4. Role r's masked bytes are ks[11r + j].
- **Role 3** has 10 hidden bytes, j0..j9. Its j10 would be ks[43] and is clear. So **role 3 has no j10 problem**: an exact role-3 commit gives every masked byte of the frame. With j0..j9 hypothesised, every line is determined (`determined(..., 10, role3=True)`).
- **Role 3's references:**
  - **primary:** the following role 0 (cycle c+1, 20 ms later), c = 0..13;
  - **secondary arm:** c = 14 against the next group's role 0, only when that group is keyed. On syn-dev it adds 0.81 scored cycles per role (`exploratory_structure.json` D);
  - **not used:** the same-cycle role 0 (60 ms) is weaker (section 11).
- **Role 2** has 11 hidden bytes, and its j10 is hidden, as in role 1. Its references:
  - the previous frame, role 1 (text-known j0..j4, recovered j5..j9, unresolved j10);
  - the next frame, role 3 (recovered);
  - role 0 at 40 ms on either side.
- **Eligibility counts** (truth-labelled, syn-dev; `exploratory_structure.json` D). Eligible means n_gate ≥ 4, ≥ 2 scored cycles and ≥ 1 same-role pair. The sources are TCX-heavy, not broadcast-like.
  - role 3: 750 of 814 groups against the following role 0;
  - role 2: 757 against role 1;
  - role 1: 748.

### 6.2 Front end: split j0..j4 by what can see it

**Every hypothesis for roles 2–3 is a pair** (visible prefix V, invisible bits I):
- **V** is j0 b0–b1, j2 (b7 always; b0–b6 when the role has ctx-HM frames with LTP on), j3 and j4. This is what the gate and continuity can evaluate.
- **I** is j0 b2–b7, j1, j2 b0–b6 on roles without ctx-HM-plus-LTP frames, and j3's IGF-content bits.

The pipeline searches over V. I is decided by separate evidence (section 6.4).

**Options.** Costs are per role on one probe process, from the measured 14 s per hypothesis (section 12).

| Option | Handed-on set | Expected truth-in-set (not measured; component figures are oracle and assume independence) | Cost per role | Notes |
|---|---|---|---|---|
| **A. Memo's byte beam** | Params-style beam over j0..j4 bytes, 64 prefixes, invisible bits included | Unknown. 64 byte-prefixes must also guess about 16 invisible bits, so many of the 64 collapse to the same V, or miss I entirely | ~15 min | Needs the params rebuild; wastes search on invisible bits |
| **B. Structured visible front end (recommended)** | j0 b0 from the previous mode byte; b1 = ALDO; j2 b7 ∈ {0, 1}; LTP lag × gain top-2 × top-2 only when needed; j3 top-2 (params-style IGF prior); j4 top-k by det against the following role 0 | Components: ≈ 0.996 (j0) × 1 (b7) × 0.88 (LTP, only when needed) × ≈ 1.0 (j3, params 1.00 at L2) × ≈ 0.78–0.85 (j4 top-5 to top-8). That gives **≈ 0.65–0.85 at 8–64 V-prefixes** (2 × 1 × 2 × 8 = 32 typical; 64 with LTP bits) | 2–15 min | Every component was measured with true earlier bytes; the joint must be measured |
| **C. Checkpointed TCX20 probe** (engineering; combines with A or B) | Same sets | Same | The (j8, j9) enumeration is about 75–80% of the cost (estimated from decode counts); snapshotting the decoder at bit 200 (start of j8) and restoring per value should cut it severalfold | Pattern from `examples/nov30/a3h2/hq-stage2` (checkpointed HQ probe); untested for TCX20; about one session to build and validate bit-exact |
| **D. Continuity pre-pruning** (with B) | Run only the j5→j7 det beam (about 3 s) for each V and enumerate only the top F (for example 8) by the best j7 det | Risk of losing the truth at the prune; must be measured as its own arm | ~1 min + F × 11 s | A wrong V gives a garbled spectrum, so its det should be low; untested |

**Recommendation:** B, with C built first if the registration's CPU estimate exceeds about 12 h. D only as a measured arm, never as the primary.

**Front-end metric** (replaces the memo's wording; section 9): for eligible role-3 roles, the share where the true V, with the correct ctx-HM flag and therefore the correct n_gate, is in the handed-on set at K ≤ 64 V-prefixes. Reported as a curve over K ∈ {8, 16, 32, 64}, by n_gate bin and source. The share where the full j0..j4 (V and I) is right is reported beside it.

### 6.3 Role-3 back end: v2's rule with these changes

Each change has to be frozen in a new protocol. v2 itself stays as frozen.

1. **Per-hypothesis structure.** For each V: non-transition flags, ctx-HM flags, n_gate, gate frame order (frames without ctx-HM first), scored cycles and same-role pairs, all as in `scripts/explore_prefix_gate.py` `Role3.setup`.
2. **Beam.** Width 5 over j5 → j7 by det against the following role 0 (`determined(..., role3=True)`). Widening to 25 on an empty pool is applied to the top-ranked F_w V-prefixes only (F_w fixed in the protocol, for example 4), because widening costs about 5× per prefix.
3. **Gate.** All 65,536 (j8, j9) under the strict gate on every role-3 TCX20 frame of that hypothesis. Role 3's j10 is clear, so the true suffix always passes (4 of 4 here).
4. **Pooled selection across all V.** Classes are identical |x| on all lines of the used frames. Select by the largest cross-role X; accept iff same-role S agrees, exactly as v2 does, but over the pooled classes of every V-prefix. The per-prefix pools are stored, so the truth-prefix-removed control (section 7) costs nothing extra.
5. **j9:** v2's uncontested rule, applied to the pooled classes.
6. **Output:** V bytes plus j5..j9 as committed. I bits by section 6.4.
7. **Eligibility.** At least 2 scored cycles and at least 1 same-role pair under the selected hypothesis. **The n_gate threshold must come from a wrong-prefix leak curve at the planned K, not from v2's n_gate ≥ 4.**
   - **Why.** The gate's per-role leak grows with the number of hypotheses searched: K × 5 × 65,536 suffixes against v2's 5 × 65,536.
   - **What has been seen.** 0 survivors in 20 wrong-V runs here.
   - **What is still needed.** A bound at the registered size.

### 6.4 Invisible bits (I)

- **Commit rule.** Commit an I field only when a separate, pre-registered evidence rule calls it. Otherwise fill it with the rule's maximum-posterior value and flag it unresolved. Candidates:
  - **LTP lag and gain bits,** from header continuity with the following role 0: top-1 0.73 / 0.76 untuned. Commit only with a margin rule calibrated on calibration-split roles.
  - **LSF bits (14),** from a params-style LSF model refitted on prior-pool streams. Commit at ≥ 0.98 only.
  - **IGF content bits,** filled.
- **Price the fill before deciding whether I needs exactness.** That means an A1-harness arm: oracle visible bytes with I filled (max-posterior, and random), against oracle all-exact, on roles 2–3 TCX20 frames. Include role 0's degradation through AR LSF prediction (section 2).
- **Two A1 readings:**
  - A1 rates j1 as guess-acceptable (median EERF 4).
  - It rates j0 as must-exact (28), but that is for random whole-byte errors, which hit b0–b1. The cost of LSF-only errors is unmeasured.
- **This pricing arm is cheap** (well under 1 CPU-h in A1's harness) and should run before any roles 2–3 registration.

### 6.5 Role 2 (only after the role-3 go rule)

- **Same front end and back end, with role-2 changes:**
  - j0 b0 comes from role 1's mode byte;
  - role 2's j10 is hidden, so the j10 caveats of v2 apply;
  - references are recovered role 1 (previous frame) and recovered role 3 (next frame), each used only on cycles where that neighbour was committed. Role 0 at 40 ms is the fallback.
- **The critical measurement is error propagation.** Run the same role-2 cases with:
  - (a) oracle neighbours;
  - (b) recovered neighbours (committed only; uncommitted cycles drop out);
  - (c) role 0 only.

## 7. Arms and controls a future registration must have

All syn-dev arms are labelled exploratory (memo section 3 step 6).

- **Which sources.**
  - The ten round-2 sources (`POOLS`) are spent for role 1. For roles 2–3 they were also read by round 1's L2 test and A2, and by this note's checks (section 10).
  - Using them for anything beyond code checks needs the user's decision (section 13).
  - A cleaner evaluation needs new syn-dev music.

| Arm | Purpose | Notes |
|---|---|---|
| **F · front end** | Truth-in-set curve for V and for V+I, at K ∈ {8, 16, 32, 64} | The primary front-end endpoint (section 8) |
| **O · oracle prefix** | Role-3 back end with the true V and I. The role-3 analogue of v2 on role 1 | Isolates the back end from the front end |
| **B · blind** | Front end plus back end, end to end | Exact / wrong / abstain per eligible role |
| **P · truth-prefix-removed** | Drop the true V from the handed-on set, then reselect from the remaining pooled classes. **Any accept here is wrong** | The false-accept control that reaches the accept rule (handoff-review process note). It is free given stored per-prefix pools |
| **N · truth-class-removed** | As v2's noT pools | The j9 rule is unsafe when the truth's class is missing |
| **R · null reference** | Following role 0 replaced by a role-0 frame from another source | Needs a full rerun (the beam depends on the reference); run it on a fixed subsample |
| **G · stand-in gap** | On role 1, where everything is labelled, replace the 20 ms reference with references at the gaps a receiver falls back to: role 0 of the next cycle (60 ms) and the role-2-like 40 ms gap | Calibrates the gap penalty for role 2's fallback and for role 3's c = 14 arm. **This is my reading of the memo's "stand-in-gap arm"; confirm (section 13)** |
| **M · mixed roles** | Roles with TCX20 plus HQ/ACELP frames; only their TCX20 frames used; reported separately | Cross-family continuity untested |
| **W · wrong-prefix leak curve** | For every eligible role, all wrong V in the handed-on set, survivors by gate frame m = 1..n | Sets the n_gate eligibility for roles 2–3 (section 6.3 step 7) |
| **I · invisible-bit pricing** (A1 harness, oracle) | Cost of filled I against exact I, including role 0's LPC through AR prediction | Decides whether I needs exactness (section 6.4) |
| **E2 · role-2 propagation** | Oracle against recovered against role-0-only neighbours | Memo section 4(2) role-2 rule |
| **V · value pricing** | A1 harness, nov27, with abstentions, the j10 fill and continuity-chosen j9 | Memo value gate |

**Positive controls in every arm:**
- the all-true frames pass the gate on every role-3 TCX20 frame (role 3: j10 clear; role 2: report the j10-at-cipher failure rate);
- the `last_core_bs` rule holds on every frame used.

## 8. Draft decision rules (each outcome has a consequence)

Thresholds marked † are the memo's. The rest are proposals to be fixed in the registration.

**Front end (arm F, eligible role-3 roles, K ≤ 64 V-prefixes):**
- ≥ 70% true V with the correct ctx-HM in the set†: **continue** to the role-3 back end.
- 40–70%: **one redesign** of the front end, re-measured on roles not used before. If it again comes in below 70%, treat the design as killed.
- < 40%†: **kill this design.** Roles 2–3 TCX20 stay concealed.
- **Reported, not gating:** V+I in the set.

**Invisible bits (arm I):**
- If filled I costs ≤ 10% of the oracle roles 2–3 TCX20 gain in A1's harness: commit V and fill I.
- If more: I needs a registered evidence rule (section 6.4) with its own 0-wrong criterion before any I commit, and the role-3 yield counts only roles with I exact or committed.

**Role 3 (arms O and B, anchored):**
- **Go to role 2:** ≥ 50% of eligible roles with exact V and j5..j8, with **0 wrong commits** in B, P and N together†. Here a wrong commit is any committed V or j5..j8 byte that differs from the truth; wrong j9 bits are reported under v2's j9 criteria.
- **0 wrong but < 50% exact:** role 3 continues as a low-yield track, priced by the value rule. Role 2 is not started.
- **Exactly 1 wrong commit that passed every check:** redesign acceptance before any further run†. The role-3 rule is not adopted.
- **≥ 2 wrong commits:** reject the back-end rule.
- **Any accept in arm P:** a wrong commit by construction. The same consequences as above.

**Leak (arm W):**
- **Eligibility for the role-3 rule:** the smallest m at which no wrong V kept a survivor in any eligible role. With fewer than about 300 eligible roles behind it, the eligibility is "provisional" and needs a held-out check.
- **If wrong V survive at every m ≤ 7:** roles 2–3 commits need a second, independent evidence type.

**Role 2 (arm E2):**
- **Freeze role-2 work** if either holds†:
  - the wrong-commit rate with recovered neighbours is more than 2× the oracle-neighbour rate. With an oracle rate of 0, any wrong commit with recovered neighbours freezes it;
  - commits fall below 25% of eligible roles.
- **Otherwise continue,** to the value rule.

**Value gate (arm V):**
- If realistic TCX20 commits on roles 1–3 bring nov27 below about 45%†: TCX20 roles 2–3 earn a held-out registration.
- If not: HQ acceptance becomes the gating item†. TCX20 roles 2–3 continue only for TCX-heavy programmes.

**Dependence on E1:**
- **If E1 kills broadcast transfer** (memo section 4(1)): roles 2–3 stay syn-dev exploratory and no broadcast commit follows.
- **If E1 gives v2.1:** the role-3 back end inherits v2.1's choice on widening.

**Held-out set (later):** an E2-style sealed synthetic set with the same 0-wrong logic: pass at 0 wrong in ≥ 300 commits; exactly 1 wrong means not adopted; ≥ 2 means rejected.

## 9. Departures from the next-steps memo

1. **Front-end metric.**
   - **Memo:** "true j0–j4 with correct ctx-HM in the handed-on set".
   - **This note:** the true **visible projection** V. V+I is reported beside it.
   - **Reason:** about 16 bits of j0..j4 never change the spectrum or the gate (sections 3 and 11). Putting them in the set would multiply it with nothing to rank them by.
2. **Role-3 rule.**
   - **Memo:** "exact j0–j8".
   - **This note:** exact V plus j5..j8, with I committed or filled under section 6.4 and reported separately.
3. **"Constrained by the exact gate"** in the front end. The gate cannot constrain j0..j4 before the suffix is searched (section 4). The front end uses the exact `last_core_bs` rule and parse validity; the gate prunes later, jointly.
4. **"LSF/gain continuity."**
   - **Gain and NF:** clear once the overlap length is fixed. They serve only as an alignment check.
   - **LSF continuity:** needs an LSF decoder (params' instrumented decoder, or a new probe hook) and a predictor-state hypothesis (AR prediction).
5. **Additions:**
   - the c = 14 reference arm;
   - eligibility from a K-specific leak curve (arm W);
   - the invisible-bit pricing arm (I) before registration;
   - role 0's LPC depending on role 3's LSF bits.

## 10. Data, and prior uses of it

**This note.**
- **Read:** only the ten spent round-2 sources, by explicit path (`scripts/r23lib.py` `SPENT`; the same files as `examples/dec01/a3t-v2/scripts/pipelib.py` `POOLS`). The input hashes are in each result's `inputs`.
- **Not opened:** no DEV or TEST capture, key file, syn-test or transfer file, and no sealed task file.

**Prior uses of these sources' roles 2–3:**
- Round 1's L2 test: 100 role-2 and 100 role-3 cases, j4–j8, true reference (`examples/nov30/a3h/tcx20/README.md` section 3c).
- A2's oracle ladder: all roles of 22 joint groups from the nine eval sources (`identifiability/results.md`).
- HQ studies on syn-dev roles 2–3 (`examples/nov30/a3h`, `a3h2/hq-stage2`).
- **This note:**
  - headers of every role-2/3 TCX20 frame (census, LTP);
  - 600 role-3 frames (visibility);
  - 40 groups' role 1 and role 3 (reference test);
  - 4 role-3 groups (prefix gate): nov27-programme g2, librosa-fishin g28, wjs-07-wellside g21 and librosa-brahms g11.

## 11. Exploratory checks run for this note (the "code checks before registration")

All checks:
- ran on one probe process, at nice 5, while E1 ran;
- were short and labelled exploratory;
- read the ten spent syn-dev sources only;
- wrote only `results/exploratory_*`, atomically;
- used about 7.5 CPU-minutes in total.

| Script → result | What it checks | Result |
|---|---|---|
| `scripts/explore_structure.py` → `results/exploratory_structure.json` (5 s) | A: `last_core_bs` against the previous frame's core. B: field positions. C: header priors. D: eligibility census. E: single-bit visibility of j0..j4 on 600 role-3 frames | A: 0 / 40,264 mismatches. C: ALDO 99.8%; ctx-HM on 25.0%; LTP on 71.5%; safety-net LSF 28.5%. D: role-3 eligible 750 / 814. E: the table in section 3 |
| `scripts/explore_role3_ref.py` → `results/exploratory_role3_reference.json` (102 s) | Oracle-prefix L2 det test, j4–j8. Role 3 against the following role 0, and against the same-cycle role 0; role 1 against the same-cycle role 0 on the same 40 groups (4 per source); shuffled-reference control | Next table |
| `scripts/explore_prefix_gate.py` → `results/exploratory_prefix_gate.json` (338 s) | 4 role-3 cases with true n_gate 6–10. Hypotheses: T, Tinv (invisible bits wrong), W4a, W4b, W3, W2 (j2 b7), W0 (j0 b1). For each: random-suffix gate pass, width-5 beam, full (j8, j9) gate, classes, pooled selection | Tinv identical spectrum and gate 4/4. T passes the gate with its suffix 4/4. **Truth in the width-5 beam 1/4.** That one case gave a single survivor, the truth, selected with S agreeing: an exact commit. The other 3 had empty pools and would abstain. **Wrong V: 0 survivors in 20/20**; survivor curves die by the second gate frame |
| `scripts/explore_ltp_prior.py` → `results/exploratory_ltp_prior.json` (2 s) | Header continuity for j2's LTP lag and gain mask bits, against the following role 0 (no fitted parameters) | 769 roles: lag top-1 0.73 / top-2 0.90; gain 0.76 / 0.98; both 0.58 |

**Oracle-prefix L2 test** (`exploratory_role3_reference.json` → `summary`; n = 40 items per cell; strict top-1, ties count against the truth):

| Byte | Role 1, same-cycle role 0 (20 ms) | **Role 3, next-cycle role 0 (20 ms)** | Role 3, same-cycle role 0 (60 ms) | Shuffled reference (role 3 next) |
|---|---|---|---|---|
| j4 | 0.50 (top-5 0.73) | **0.55** (0.78) | 0.38 (0.65) | 0.15 |
| j5 | 0.80 (0.93) | **0.75** (0.95) | 0.50 (0.75) | 0.03 |
| j6 | 0.85 (0.93) | **0.83** (0.93) | 0.70 (0.88) | 0.00 |
| j7 | 0.78 (0.90) | **0.78** (0.90) | 0.68 (0.88) | 0.00 |
| j8 | 0.73 (0.93) | **0.65** (0.90) | 0.50 (0.73) | 0.15 |

**Reading.**
- The following role 0 is as good a reference for role 3 as the same-cycle role 0 is for role 1, given a true prefix.
- The beam's truth retention at width 5 for role 3 is still open: 1 of 4 here, against about 72% committed for role 1 in round 2. This is anecdotal, but it is the first thing arm O must measure.
- A registration will also need the following code checks, none of them run here:
  - a preflight hash check, as in `examples/dec01/a3t-v2/scripts/preflight.py`;
  - a driver that refuses to run unless its `protocol.md` is committed and unmodified (`run_v2.py:66-70`, `committed_unmodified()`);
  - a known-answer mask test;
  - a determinism check on resume;
  - a smoke run on spent roles that reproduces `exploratory_prefix_gate.json` on its four cases.

## 12. Cost estimates

All estimates are for one probe process.

- **Measured:** 338 s for 24 prefix hypotheses (`exploratory_prefix_gate.json` → `seconds`), so about 14 s per hypothesis. Each hypothesis covers the random-suffix check (about 1 s), the width-5 beam (about 3 s) and five (j8, j9) enumerations (about 10 s). This split is estimated from decode counts; the stages were not timed separately. Round 2's role-1 evaluation gives about 15 s per role on 2 processes (`examples/nov30/a3h2/tcx20-pipeline/README.md:387`).

| Plan | Per role | 150 eligible roles | On 3 workers |
|---|---|---|---|
| Option A (64 prefixes) | ~15 min | ~37 CPU-h | ~12 h |
| Option B (32 V-prefixes typical) | ~7.5 min | ~19 CPU-h | ~6 h |
| Option B + D (prune to 8) | ~2.5 min | ~6 CPU-h | ~2 h |
| Option C checkpoint | divides the enumeration share (about 75–80%, estimated from decode counts) by its speed-up | — | — |
| Widening, top-4 V at width 25 | +~4 min on empty-pool roles | — | — |
| Arm R (null reference) | a full rerun; subsample 30 roles | — | — |
| Arm I (A1 harness pricing) | — | < 1 CPU-h | — |

Role 2 costs about the same per role, and its E2 arm runs three neighbour conditions, so about 3× that.

## 13. Open questions

1. **Spent sources.** May the ten spent round-2 sources' roles 2–3 serve as the exploratory evaluation for a roles 2–3 registration, given round 1, A2 and this note have read them? Or must new syn-dev music be encoded first, which needs network access and a download?
2. **The memo's "stand-in-gap arm":** is arm G (section 7) the intended meaning?
3. **Rebuilding params.** Should params be rebuilt (`work/methods/params`) as the prior source for j2, j3 and the LSF bits, refitted on prior-pool streams only? Or should a smaller purpose-built header prior be used, like `explore_ltp_prior.py`?
4. **LSF canonicality.** Do genuine TCX20 frames ever trigger the decoder's LSF reorder or spacing repair? If never, it is an exact check on j0 b2–b7 and j1, a third evidence type. It is cheap to test with a hook in a scratch copy of `lsf_end_dec`, against a positive control on genuine frames.
5. **The `last_core_bs` rule on broadcast.** Is it as exact on broadcast as on syn-dev? It can be checked on DEV role 0, which is text-known, but only inside a registration that names those files.
6. **Checkpointed TCX20 probe (option C).** Should it be built before the registration?

## 14. Hygiene record for this note

**Written:** only this folder (`design.md`, `scripts/`, `results/exploratory_*`). Nothing was committed, and no other file was edited.

**Read.**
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

**Directories listed.** `ls` of single named directories only: `examples/dec01`, `examples/dec01/a3t-v2`, its `scripts`, `examples/nov30/a3h2/tcx20-pipeline`, and parts of `work/`.

**Disclosures.**
1. At the start of the session, `git status --short | head -30` was run. Git stats every tracked file in the working tree and walks untracked directories, including `contrib/` and `examples/`. It printed 12 lines: the modified and untracked names under `examples/dec01` (other tracks' drafts and E1's records file). This was metadata only; no file content was opened or printed.
2. A `wc -l` with a glob under `examples/dec01/a3t-v2/scripts/` was refused by the permission system before it ran. It was re-done with explicit paths.

**Never opened, listed, stat-ed or hashed:** any DEV or TEST capture or key file, syn-test source, transfer dump or sealed task file.
