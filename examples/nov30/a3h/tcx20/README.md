# TCX20 kill test (plan step 4, A3.1 revised)

> **Verified 2026-11-30, verdict: partly.** Corrections are in [`verify/report.md`](verify/report.md) and [`verify/README.md`](verify/README.md).
>
> - "All 256 j10 values give identical \|x\|" holds on the enumerated syn-dev cases only. j10 changes \|x\| through escape LSBs in 47% of DEV broadcast frames.
> - The gate's rejection without ctx-HM is lower on DEV broadcast (pass 0.04–0.09) than the pooled figure, and the pass rates are single-error rates with all other bytes true.
> - The like-for-like comparison with A2 is the role-1 column, because roles 2–3 here get a true reference.
> - "Truth first in 9/10" in the joint (j8, j9) search counts 7 cases with no competitor. Among the cases that had one, it is 2 of 3.
> - To rebuild the probe from a fresh checkout, first run `probe/tools/apply_hooks.py`. The patched `src/dec_prm.c` and `src/ACcontextMapping_dec.c` are not in git, and `build.py` only checks them.

Study directory `work/a3h/tcx20/` (untracked; nothing committed, no tracked file edited). Date 2026-11-30, repo HEAD `75d6fe1`. Every number below comes from a JSON file in `results/`.

**Question.** At 13.2 kbps SWB, TCX20 frames (mode bytes 0xFC–0xFF) are 33% of broadcast frames. Do the two evidence types that worked for HQ also exist for them, and do they carry information?
- **(i) Termination check:** an exact, decoder-checkable trace of how the encoder ends and pads the arithmetic-coded block.
- **(ii) Prefix continuity:** spectral lines fixed by the bits before an unknown masked byte, scored by cross-role continuity.

## Bottom line

| Evidence | Decision | Key numbers |
|---|---|---|
| (i) exact termination / padding | **Go for j4–j8 as a joint hard gate. No-go for j10, weak for j9.** It cannot work byte by byte at L2 | Passes **40,333 / 40,333** genuine syn-dev frames and 10,589 / 10,670 broadcast role-0 frames. All 81 broadcast failures sit in 7 groups that fail on most of their frames, which points to wrong text-side keys. A wrong j4–j8 value passes **0.24** of frames (2.0 bits/frame): 0.03–0.06 on frames without ctx-HM, 0.85–0.97 on ctx-HM frames. j9: 0.60. j10: **0.998**. In an exhaustive (j8, j9) search: 0 false survivors in 7/10 cases. In a (j9, j10) search, all 256 j10 values survive in 5/5 cases |
| (ii) prefix-determined lines + cross-role continuity | **Go for j5–j8. j4 is no better than A2** | Nonzero lines fixed before j4 / j5 / j6 / j7 / j8: 0.1 / 4.0 / 10.5 / 16.0 / 20.9, out of about 27 per frame. L2 labelled syn-dev test, 300 items per byte: truth top-1 **0.53 / 0.77 / 0.87 / 0.86 / 0.76** for j4–j8. A2's best at L2: 0.50 / 0.04 / 0.02 / 0.10 / 0.31. Shuffled-reference control: 0.11 / 0.04 / 0.01 / 0.01 / 0.11. Real broadcast, role 1 j4, no oracle (805 items): 0.39, shuffled 0.08 |

The condition behind the L2 numbers matters. The target role's earlier bytes are true, as in A2's L2. The reference role r−1 is true, which is an oracle for roles 2 and 3. Role 1, whose reference is the text-known role 0, gives 0.51 / 0.78 / 0.87 / 0.82 / 0.68.

## 1. Source analysis: the 13.2 kbps SWB TCX20 frame

Line numbers refer to the unmodified reference tree `work/ref/evs/src/c-code` (ETSI TS 26.443). Bit positions are frame-bit indices 0..263. The mode byte is bits 0–7, and masked byte j is bits 8+24j..15+24j. Positions were measured with the probe on 50,922 genuine frames (`results/layout_termination.json` → `layout`, `byte_regions`).

| Bits (median; range) | Field | Source |
|---|---|---|
| 0–4 | ACELP signalling index (5 bits at 13.2 kbps → LR_MDCT, SWB) | `lib_com/bitstream.c:911`, read ahead by `mdct_switching_dec` (`:970-1012`) |
| 5 | HQ/TCX switching flag (1 = TCX → `codec_mode = MODE2`, `mdct_sw = MODE1`) | `bitstream.c:931-934, 997-1001` |
| 6–7 | TCX coder type (2 bits) | `lib_dec/dec_prm.c:182`; bit positions count from frame start (`:102-104`) |
| 8 | `last_core_bs` (0 = ACELP→TCX transition frame, 70 of 50,922) | `dec_prm.c:270` |
| 9–10 (–11) | overlap code (1–2 bits) | `dec_prm.c:326-331` |
| 10–41 | LSF, MSVQ-MA (31 bits) | `dec_prm.c:427` |
| 41–48 / 48–51 | TCX global gain (7 bits) / noise-fill level (3 bits) | `dec_prm.c:629, 632` |
| 51–52 or –63 | LTP flag (+ 9-bit lag + 2-bit gain) | `dec_prm.c:635-653` |
| — | TNS: not allowed at 13.2 kbps when IGF is on | `lib_com/core_com_config.c:81` |
| 63–64 (–72) | ctx-HM flag (+ index); flag set in 22.5% of frames | `dec_prm.c:694-716`, `getCtxHm` `core_com_config.c:41` |
| 64–93 (64–127) | IGF levels (own arithmetic coder, `isIndepFrame = 1`) and whitening/flattening | `dec_prm.c:718-727`, `lib_dec/igf_dec.c:614, 683` |
| **93–263** (start 67–127, 137–197 bits) | **arithmetic-coded spectrum**, `nbits_tcx` = rest of the frame | `dec_prm.c:745-748` |
| … +9 | number of 2-tuples (9 bits) | `lib_dec/ACcontextMapping_dec.c:54-66` |
| … to 227 (112–243) | arithmetic-coded MSB symbols, 14-bit coder, 16-bit window | `ACcontextMapping_dec.c:107-233` |
| 227–255 (1–45 bits) | one sign bit per nonzero line | `:257-263` |
| median 3, p95 22, max 100 bits | **residual-quantisation bits**, read backwards from the LSB region | `:266-271`; decoder `lib_dec/dec_tcx.c:423-424` |
| from 263 down (0–30 bits) | escape LSBs, read from the block end backwards | `:55, 157-158` |

Where the masked bytes fall (share of their bits, over 50,922 frames):
- j0 is header/LSF. j1 is LSF. j2 is LTP/ctx-HM/IGF.
- j3 is 85% IGF and 14% tuple count.
- j4 is 82% arithmetic code, 16% tuple count and 2% IGF.
- **j5–j8 are 97–100% arithmetic code.**
- j9 is 41% arithmetic code and 56% signs.
- **j10 is 63% signs, 26% residual bits and 11% LSBs.**
- The clear byte p31 (bits 256–263) holds 60% LSBs.

**Is there a canonical termination or padding? Yes, but it is weaker and differently placed than in HQ.** Encoder: `lib_enc/ACcontextMapping_enc.c`, `lib_enc/ari_enc.c`.
- **term.** The 14-bit coder ends with `b = [low ≥ ¼]` followed by (pending + 1) copies of `!b` (`ari_enc.c:59-94`). After the last coded tuple, the decoder register's top two bits must therefore equal `(b, !b)`.
  - Unlike HQ, the register's low 14 bits are **not** zero padding. The sign bits follow straight away (`ACcontextMapping_enc.c:297-306`).
- **No zero padding after the code.** Leftover bits go to residual quantisation first, up to `resQMaxBits = 100` (`dec_prm.c:748`, `getResq` `core_com_config.c:61`).
  - Every bit pattern decodes there. The encoder writes the gain refinement plus line refinements, and zeroes only the bits it does not need (`lib_enc/tcx_utils_enc.c:957, 1020, 1077-1081`).
  - The decoder cannot know where the encoder stopped, because the stop point depends on the encoder's bit estimate `sqBits` (`lib_enc/cod_tcx.c:767-791`).
  - **fill.** Zero filler appears only when the gap exceeds 100 bits (`ACcontextMapping_enc.c:314-318`): 89 of 50,922 genuine frames.
- **lastnz, noovf.** Without ctx-HM, the encoder trims `lastnz` to the last nonzero tuple (`:104-112`), and on overflow truncates `lastnz` (`:293`). A genuine frame without ctx-HM therefore (a) ends on a nonzero tuple and (b) never sends the decoder into its overflow branch (`ACcontextMapping_dec.c:183-191, 240-245`).
- **ctx-HM frames that overflow.** The encoder's overflow branch codes a zero tuple but leaves `a1`/`b1` stale for the next peak/hole context update (`ACcontextMapping_enc.c:198-237`; stale values used at `:240-252`). The decoder updates with zeros, so the two can lose sync after that point.
  - The strict check therefore exempts these frames from `term` and from the zero-fill test. The near-exact variant applies the tests anyway.

So for (i) the answer is not "killed". The residual bits absorb the zero padding, but a 2-bit termination check and two structural checks remain, all exact. They constrain only bytes inside the arithmetic code (j4–j8, part of j9).

## 2. Probe

`probe/` holds `tcx_probe`, `tcx_probe.diff`, `tcxprobe.py` and `probe/README.md`. It has hook calls in copies of `dec_prm.c` and `ACcontextMapping_dec.c`, and exports, per TCX20 frame:
- every field position;
- the start of the arithmetic code, its end, the signs, the residual bits and the LSBs;
- the coder's end state;
- the integer lines `x` before noise filling and gains;
- a per-line dependency mask over the 11 masked bytes, which plays the role of the bit horizon. LSBs are read from the end of the block, so the dependency is not a prefix.

Validation (`results/validate_probe.json`, `layout_termination.json` → `validation`):
- PCM is bit-identical to stock `EVS_dec` on 3 × 1,500 frames.
- LIGHT (each frame decoded from reset) equals STREAM in every field on all 1,877 TCX20 frames. The TCX20 parse has no decoder history at 13.2 kbps.
- The dependency masks hold. At levels j = 4..9, lines marked determined matched every random completion of bytes j..j10: 0 violations in 6 × 12,000 decodes, including 244 decodes that left early on a BER exit.

## 3. Measurements on genuine frames

**Data:**
- syn-dev encodes from `work/phase1/streams` (stock `EVS_cod`, 13.2 kbps SWB): 40,264 TCX20 frames from 10 music sources, and only 69 from 6 speech sources (speech rarely uses TCX20);
- broadcast role-0 frames from the two DEV captures: 10,670 TCX20 frames from 1,042 groups. These are the groups with TCX20 role-0 frames among the 1,700 groups whose ks[0..10] are all CRC-supported.

No TEST capture and no sealed file was read.

### 3a. Termination check (`scripts/layout_termination.py` → `results/layout_termination.json`)

**Positive control** (`positive`):
- syn-dev: 40,333 / 40,333 pass, with every component passing on every frame.
- broadcast: 10,589 / 10,670 pass.
  - All 81 failures are in 7 groups (`broadcast_failing_groups`), with 15/15, 13/13, 13/15, 7/8, 3/6, 15/15 and 15/15 of their TCX20 frames failing.
  - 3 of these 7 groups have HQ role-0 frames, and all 3 also fail the independent HQ canonical-termination gate on most of those frames (`results/wrong_key_check.json`). This is consistent with wrong text-side keys in these groups, not with an encoder difference.
  - Another 4 groups fail the HQ gate only. So at least 11 of the 1,700 CRC-supported DEV key sets (0.65%) look wrong.
  - Later statistics leave these 81 frames out.
- The near-exact variant falsely rejects 2 of 50,922 genuine frames. Both are broadcast ctx-HM overflow frames. The genuine frames hold 35 ctx-HM overflow frames: 28 syn-dev, with 0 failures, and 7 broadcast, with 2 failures (`wrong_key_check.json`).

**Negative control** (`negative`): a random wrong value at the byte(s) shown, everything else true (oracle base); per-frame pass rate.

| Wrong byte(s) | Trials | All frames, strict | No ctx-HM (77.5%) | ctx-HM, strict | ctx-HM, near-exact | All frames, near-exact |
|---|---|---|---|---|---|---|
| j6..j10 all random | 203,688 | 0.244 (2.0 bits) | **0.037** (4.8 bits) | 0.961 | 0.273 | 0.090 (3.5 bits) |
| j4 | 101,844 | 0.237 | 0.058 | 0.854 | 0.268 | 0.105 |
| j5 | 101,844 | 0.249 | 0.046 | 0.946 | 0.271 | 0.097 |
| j6 | 101,844 | 0.245 | 0.038 | 0.960 | 0.260 | 0.088 |
| j7 | 101,844 | 0.241 | 0.030 | 0.970 | 0.258 | 0.081 |
| j8 | 101,844 | 0.246 | 0.035 | 0.973 | 0.287 | 0.092 |
| j9 | 101,844 | 0.596 | 0.500 | 0.926 | 0.515 | 0.503 |
| **j10** | 101,844 | **0.998** | 0.998 | 1.000 | 0.997 | 0.998 |

(The table's figures come from the run that already excludes the 81 wrong-key frames. The JSON gives each row by source.)

- **What rejects wrong values.** Without ctx-HM, a wrong j4–j8 value mostly fails because the decoder overflows (62–83% of trials), then on the termination bits (56–58%) and on a zero last tuple (12–25%). The tests overlap.
- **ctx-HM frames.** Wrong suffixes almost always overflow there, and the strict check exempts those frames.
- **HQ comparison.** For HQ, a wrong (p24, p27) pair passed the gate 32–48% of the time per frame.
- **Joint search** (`scripts/stage4_tcx.py` → `results/stage4_tcx.json`; true bytes elsewhere, so this is an oracle condition):
  - (j8, j9) on 10 cases: the truth passes 10/10. False survivors: 0 in 7 cases, and 2, 11 and 63 in the other three. Counting only survivors whose |x| differs from the truth on some frame: 2, 4 and 32. Continuity ranks the truth first among them in 9/10 cases. The one failure has 32 survivors whose scores differ from the truth by 5×10⁻⁶.
  - (j9, j10) on 5 cases: 255–511 survivors. **All 256 values of j10 decode to the same |x| on every frame** (truth class 256 or 512), because j10 only carries signs, residual bits and a few LSBs.

### 3b. Prefix-determined nonzero lines (`layout_termination.json` → `determined`)

Nonzero lines whose magnitude is fixed when masked bytes < j are known and bytes ≥ j are unknown. Means; music syn-dev has 40,264 frames and broadcast has 10,589. A frame has about 27 nonzero lines in total (5–95%: 21–34).

| Before byte | j4 | j5 | j6 | j7 | j8 | j9 |
|---|---|---|---|---|---|---|
| syn-dev music | 0.1 | 4.0 | 10.5 | 16.0 | 20.9 | 25.0 |
| broadcast role 0 | 0.0 | 3.0 | 9.3 | 15.0 | 18.8 | 22.9 |
| **new lines fixed by byte j** (music; frames with none) | 3.9 (3,193) | 6.5 (10) | 5.5 (55) | 4.9 (216) | 4.1 (768) | — |

- **Nothing before j4.** The arithmetic code starts at about bit 93, and its first symbol needs a 16-bit window plus the 9-bit tuple count.
- **Escape LSBs barely matter.** The MSB-only variant adds at most 1.6 lines, because the first escape LSBs sit in the clear byte p31.
- **Role 3** gives the same counts. Its clear j10 almost never holds a determining LSB.

### 3c. Labelled L2 test (`scripts/l2_test.py` → `results/l2_test.json`)

**Items:**
- 300 cases: 100 per role 1–3, drawn from 2,335 eligible cases. Every case comes from one of the 10 music sources.
- A case is eligible when it has at least 5 cycles in which the role-r frame and its same-cycle role r−1 frame are both non-transition TCX20.
- Each case is scored for j = 4..8, giving 1,500 items.

**Condition (A2's L2):**
- bytes < j of the target role are true (oracle);
- byte j takes all 256 values;
- each byte > j carries one random wrong value (role 3's j10 stays clear).

**Score (`det`):**
- For each candidate, its own determined lines D (`determined(·, j+1)`) give a mean over scored cycles of cos(smooth3(|x|·D), smooth3(|x_ref|·D)).
- `x_ref` is the true role r−1 frame of the same cycle.
- `msb` adds lines with known MSBs. `win` uses only the lines byte j newly fixes.
- A candidate whose decode hits a BER exit forced by the known bytes would be ranked last. None of the true values was rejected.

| Byte | det top-1 (95% CI, source bootstrap) | top-5 | win top-1 | Shuffled-ref det / win | Decoy top-1 | Role 1 only (role-0 ref) | A2 best L2 top-1 |
|---|---|---|---|---|---|---|---|
| j4 | 0.53 (0.44–0.60) | 0.74 | 0.55 | 0.11 / 0.14 | 0.000 | 0.51 | 0.50 (params) |
| j5 | **0.77** (0.72–0.82) | 0.94 | 0.80 | 0.04 / 0.03 | 0.000 | 0.78 | 0.04 (acoustic) |
| j6 | **0.87** (0.83–0.92) | 0.97 | 0.87 | 0.01 / 0.01 | 0.000 | 0.87 | 0.02 (acoustic) |
| j7 | **0.86** (0.81–0.89) | 0.96 | 0.89 | 0.01 / 0.02 | 0.000 | 0.82 | 0.10 (combined) |
| j8 | **0.76** (0.71–0.81) | 0.92 | 0.82 | 0.11 / 0.02 | 0.000 | 0.68 | 0.31 (combined) |

- **Earlier run.** A first run with 40 cases per role (`results/l2_test_per40.json`) gave 0.58 / 0.78 / 0.87 / 0.83 / 0.67.
- **Shuffled reference** (role r−1 frames from another source): the truth still wins 0.11 at j4 and j8. Part of the det score there is a generic spectral-shape prior. At j8 the window score `win` removes it (0.02).
- **Decoy** (rank of a random wrong value): top-1 in 0 of 300 items per byte. This check is weak by design.

**Real broadcast, no oracle** (`scripts/l2_broadcast_role1.py` → `results/l2_broadcast_role1.json`): role 1 j4. In KCBS, role 1 j0–j3 and all of role 0 are text-known, so this is exactly the L2 condition. The truth `ks[15]` serves only as the label.
- Data: 805 role-1 cases with at least 5 scored cycles, from the two DEV captures, leaving out the 7 wrong-key groups.
- Result: top-1 **0.39**, top-5 0.60, median rank 3. Shuffled reference: 0.08.
- By number of scored frames: 0.24 with 5–7 frames, 0.39 with 8–10 and 0.43 with 11–15.
- This is below the syn-dev j4 figure (0.53) and below A2's params at j4 (0.50 on syn-dev). The broadcast check covers only j4, the weakest byte for this evidence.

## Decisions

- **(i) Exact termination / padding: go, as a joint late-byte gate for j4–j8 (j9 partly).** Applied to every TCX20 frame of a role once all bytes up to the end of the arithmetic code (≈ j9) are hypothesised, it removes 94–97% of wrong values per frame without ctx-HM (pass 0.030–0.058). In a two-byte search it usually leaves the truth alone.
  - It is **no help byte by byte at L2**: with the later bytes unknown, it rejects the truth as often as any wrong value.
  - It is **useless for j10**: per-frame pass 0.998, and in 5/5 cases all 256 values give the identical |x|.
  - It is **weak for j9** (0.60).
  - On ctx-HM frames (22.5% of TCX20), the strict check carries almost nothing (0.04–0.23 bits per frame). The near-exact variant carries 1.8–2.0 bits at a false-reject rate of 2 in 50,922 genuine frames.
- **(ii) Prefix-determined lines + cross-role continuity: go for j5–j8.** At L2 it lifts top-1 from A2's 0.02–0.31 to 0.76–0.87 (role-1 reference: 0.68–0.87), and the shuffled-reference control stays at 0.01–0.11.
  - For **j4** it matches A2's params (0.53 against 0.50 on syn-dev; 0.39 on real broadcast role 1). It is no gain there: only 4 nonzero lines get fixed, and in 8% of frames none.

## Limits

- **L2 is an oracle condition**: the target's earlier bytes are true. Nothing here tests a sequential decoder whose j4..j7 are themselves estimates.
  - Under independence, all of j5–j8 right in one role would be about 0.77·0.87·0.86·0.76 ≈ 0.44 at top-1.
  - Top-5 is 0.92–0.97, so a beam is the obvious next step. It is untested.
- **The reference is the true role r−1 frame.** It is legitimately known only for role 1 (role 0 from text). For roles 2 and 3, the reference would have to be a recovered role. Error propagation is untested.
- **Coverage.**
  - Scored cycles need TCX20 in both the target and the reference frame. Mixed HQ/TCX roles and ACELP neighbours were not scored. HQ (640 bins) and TCX20 SWB (640 lines) share a 25 Hz grid, but cross-family continuity is untested.
  - Labels for j5–j8 come from syn-dev music only (10 sources, clustered). Real broadcast labels exist only for role 1 j4.
  - Speech gives only 69 TCX20 frames.
- **The comparison with A2 is not on the same items.**
  - A2's TCX20 L2 cells had 52 items from 5 sources and selected the best of six scores per cell.
  - A2's L2 erased the other hidden roles, whereas this test gives roles 2–3 a true reference.
  - The role-1 column is the cleaner comparison.
- **ctx-HM exemption.** It rests on reading the encoder (stale `a1`/`b1`). The 2 near-exact failures are consistent with it, but they were not replayed through an encoder.
- **Broadcast failures.** The positive-control failures on broadcast are attributed to wrong keys from the group-level pattern and from independent HQ-gate failures in 3 of the 7 groups. The 4 groups without HQ frames rest on the pattern alone (13–15 of 15 frames failing).
- **The dependency masks are conservative upper bounds.** They are validated empirically, not proven tight.
- **Compute.** About 25 minutes in all, with at most 2 probe workers. Nothing was dropped for budget except the size of the joint search: 10 (j8, j9) cases and 5 (j9, j10) cases.

## Recommendations

1. **Make TCX20 j5–j8 an A3.1 track.** Use a byte-by-byte beam on prefix-determined continuity, with k ≈ 5 per byte (top-5 0.92–0.97). Finish with an exhaustive (j8, j9) pair search under the exact gate on all of the role's TCX20 frames, ranked by continuity among the survivors.
   - Report j10, and j9 bits that only change signs or residual bits, as unresolved. A1 rates j10 and j9 guess-acceptable.
2. **First missing experiment:** role 1 on syn-dev and broadcast, run blind and sequentially. Its j0–j4 and its reference (role 0) are text-known, so a j5→j8 beam there involves no oracle at all.
   - Measure exact-role rate and false accepts.
   - Use same-role continuity as the independent acceptance check, as in A3.H.
3. **Test error propagation for roles 2–3**, with a recovered reference in place of the true one.
4. **For j4, combine** this score with A2's params score: params is strong on TCX20 j0–j4. Then measure on the broadcast role-1 j4 set, which is labelled and oracle-free.
5. **Test cross-family continuity** (TCX20 ↔ HQ on the shared 25 Hz grid), to extend coverage to mixed roles.
6. **Tell track B.** CRC support does not guarantee a correct text-side key. At least 11 of 1,700 DEV groups fail exact codec gates under their CRC-supported ks[0..10] (`wrong_key_check.json`). The TCX20 gate and the HQ gate together make a cheap per-group audit of the key set.
7. **Use the near-exact gate** (ctx-HM frames included) only with its measured false-reject rate. Otherwise treat ctx-HM frames as unconstrained by (i).

## Commands

```
python3 work/a3h/tcx20/probe/build.py --jobs 2                    # tcx_probe (checks reference + tcx_probe.diff)
python3 work/a3h/tcx20/scripts/validate_probe.py                  # PCM vs EVS_dec, LIGHT vs STREAM
python3 work/a3h/tcx20/scripts/layout_termination.py --draws 4    # layout, (i) controls, (ii) counts, mask validation (~40 s)
python3 work/a3h/tcx20/scripts/l2_test.py --per-role 100          # 3c (~6 min); --per-role 40 -> results/l2_test_per40.json
python3 work/a3h/tcx20/scripts/stage4_tcx.py                      # joint two-byte enumerations (~4 min)
python3 work/a3h/tcx20/scripts/l2_broadcast_role1.py              # broadcast role-1 j4, no oracle (~3 min)
python3 work/a3h/tcx20/scripts/wrong_key_check.py                 # broadcast failures vs independent HQ gate; ctx-HM overflow counts
```

## Inputs and receipts

- **Inputs.** Syn-dev npz files and DEV dumps/keys are hashed in `results/layout_termination.json` → `inputs_sha256` and `results/l2_broadcast_role1.json` → `inputs_sha256`. Stock decoder `work/evs_gcc_independent/EVS_dec`: `3e81f982…`.
- **Probe.** `tcx_probe` `05f429ebd81479182f9ddc45a0aee6b80579b2bd6f12ffdfe7ba9a80c9574759`; `tcx_probe.diff` `185aa3bd93964228037abdd487db23328570f93bdad84071fabaa7267fea3b9e`.
- **Results.** `validate_probe.json`, `layout_termination.json`, `wrong_key_check.json`, `l2_test.json` (per-role 100; per-item records in `l2_items.npz`), `l2_test_per40.json`, `stage4_tcx.json`, `l2_broadcast_role1.json`, plus logs.
- **Sealed data.** No sealed file was opened, listed or hashed, and `build_mask_benchmark.py` was not run. The TEST captures (nov25-2242, nov26-0500, nov26-0642, nov26-1008) were **not read**.
