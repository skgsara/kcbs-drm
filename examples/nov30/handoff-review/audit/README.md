# Audit of the received DRM handoff (group 43752489, "all 43 mask bytes recovered")

**Verdict.** The handoff's transport description and most of its EVS-internal facts are correct. Its reported continuity numbers for group 43752489 reproduce exactly under the claimed key. Under every check that can be reproduced here, the claimed key is the best value for 26 of its 27 hidden bytes. The positive control behaves the same way: exact text-known bytes also rank first under the same statistic.

It is still **not shown** that the 27 hidden bytes are correct. The reasons:
- **No ground truth and one group.** There is no truth for the hidden bytes, and the evidence comes from a single group.
- **No false-pass rates.** No gate reports a false-pass rate.
- **Weak or untested gates.** Several gates are weak or untestable against wrong keys that still decode.
- **Double use of the final statistic.** The final gate reuses the statistic that ranked the candidates.
- **Unresolved bytes.** By the handoff's own account, 3 bits are unresolved. Under our checks, the high bits of role-1 j10 are not determined either.

The handoff is not a contradiction of A2. It is a joint method with a new evidence type on a narrow class of groups (about 1.2% of complete groups), which is exactly the case A2 left open. It is not yet evidence that would revise A2 under our registration rules.

Scope: claim-by-claim reading of `../HANDOFF_received.md` against the TS 26.443 float reference source (`work/ref/evs/src/c-code`, cited `file:line`) and our results pages, plus seven small experiments (E1–E7). Repository HEAD `530daa7c874f91320da27244b847d2905e86d1bc`. Nothing tracked was edited. Nothing was committed.

## Data handling (read first)

- **The target group is in the benchmark TEST split.** `examples/nov28/blind-mask-benchmark/split.json` assigns the 05:00 KST dump to capture `nov26-0500-3205-hl5ntr` of that split. TEST was opened once, on 2026-11-29. Under amendment 1, a new or changed method may not use that TEST run.
  - So 43752489 can only ever be *development* evidence for the handoff's method under our discipline.
  - The audit touched the target group (and its +1 neighbour for one cross-group statistic) only through `../load.py`, as earlier in this session.
- **Every statistic over many frames uses DEV captures only.** These are `sf_2026-11-25_0448KST`, `0457KST` (keys `keys_2026-11-25.npz`) and `1246KST_6140_merged` (keys `keys_2026-11-25_1246KST_merged.npz`). Only groups whose 16 text-derived bytes are all CRC-supported are used.
- **Not read:** March (transfer), syn-test, the benchmark task builder and any TEST truth file.

## Commands

All scripts are run from this directory. Each uses at most one decoder process (the `hq_pulse_probe` built by the probe study). The combined CPU time is about 15 min.

```bash
cd work/handoff-check/audit
python3 transport_check.py      # E4  -> transport_check.json            (<1 s)
python3 gsc_attack_prior.py     # E3  -> gsc_attack_prior.json           (<1 s)
python3 invariance_check.py     # E1  -> invariance_check.json           (~8 s)
python3 gate6_control.py        # E2  -> gate6_control.json/.log         (~2 min)
python3 tail_check.py           # E5  -> tail_check.json/.log            (~3 min)
python3 envelope_bits.py        # E7  -> envelope_bits.json              (~2 s)
python3 combined.py             # E6  -> combined.json/.log              (~8 min)
```

`tailcrit.py` is a byte-identical copy of `tail_check.tail_ok`. It exists so that `combined.py` can import the function without re-running `tail_check.py`.

### Inputs (SHA-256)

| input | SHA-256 |
|---|---|
| `work/handoff-check/HANDOFF_received.md` | `7a0a76fc4bd03f240d413be0c10137ec67a0fb2ef8a33d85db6cb9882b15b32a` |
| `contrib/kcbsdrm/reference/sf_2026-11-26_0500KST_3205_hl5ntr.bin` (target; TEST capture) | `4eaa8c8e2119dd817cad676273f5b5c2eb1a66067c4447b550c85f6a248ca6a0` |
| `contrib/kcbsdrm/keys/keys_2026-11-26_0500KST_3205_hl5ntr.npz` | `f1d9407e5865696ccd1cc31b6259d6021ab42026e2bf32ed5ebc416018e59da8` |
| `contrib/kcbsdrm/reference/sf_2026-11-25_0448KST_3205_hik.bin` (DEV) | `5d1630fdeb585b343f1d7e6a7134741f39deef3f96ebc714777c348390740be0` |
| `contrib/kcbsdrm/reference/sf_2026-11-25_0457KST_3205_hik.bin` (DEV) | `c0ff7cfb023c45e065ec3745d90a3accac35aa873f1fa5244906409da36a811e` |
| `contrib/kcbsdrm/reference/sf_2026-11-25_1246KST_6140_merged.bin` (DEV) | `d25689296e129309890bd6e19518a30a5b3d25599d903c0470d9a38862ebd321` |
| `contrib/kcbsdrm/keys/keys_2026-11-25.npz` | `4f09ba2ddf55c9b03a39a5f634bcbbf2d415fcf257e2fcb350724fad38afece8` |
| `contrib/kcbsdrm/keys/keys_2026-11-25_1246KST_merged.npz` | `719f10b1570a56b4b32f588adade78e0be32d204e17eeea6ecec0e7f29d6cbe6` |
| `work/handoff-check/probe/hq_pulse_probe` (built 13:30:02, before every run here) | `48156c743a25fa1af09fcc7f3f7e8b76f4bda0bf0dd3443c05a7ba3987265979` |
| `work/handoff-check/probe/pulse.py` | `87e46c279be305f82ed406c9e9b60cff64282b78aefcf60f03aadf5662b4ac65` |
| `work/handoff-check/load.py` | `e099ddca2d25f61d45be87676b603013429453e2510d5e66d902b8dfe2ae3268` |
| `work/handoff-check/byte_sweep.json` (flag sweep, earlier in session) | `d6bb9868f19a96d0f7a4055dc7859cddcf8666d93c83e41394997ab7945691a0` |
| `scripts/evs_candidates.py` | `1a9d83e747a531c13a23121de23aa5a524ecdcf20e447f42bad574b32a0c6e1d` |
| `contrib/kcbsdrm/scripts/pair_analyze.py` | `e5fcefdd72f71bad4e3e17300ca35f564dbc4ae0de4221045dca1620bd7dcb1e` |
| `examples/nov28/blind-mask-benchmark/split.json` | `b9708ca4c58bce9f4dddad8ce7d3311bfde53731808b186f25e68d7634bfebeb` |

**Bit convention used throughout.** The convention is the handoff's, and it is internally consistent. Frame bits are counted from the MSB of the mode byte (bit 0). Payload byte `p` occupies bits `8+8p … 15+8p`. So:
- "bit 104" is the first bit of p12 (frame byte 13). Counted from the payload start, it would be bit 96.
- "bit 176" is p21 (frame byte 22).
- "bit 39" is the LSB of frame byte 4, which is p3 & 1.

## Claims table

Status key:
- **V-src:** verified in the reference source.
- **V-data:** verified on data.
- **consistent:** consistent with our own results.
- **plausible:** not checkable here.
- **overstated:** true in part, but claimed too strongly.
- **contradicted:** the source or data says otherwise.

| § | Claim | Status | Evidence |
|---|---|---|---|
| 2.1 | 716-byte DU; `du[0..1]` = `40 00` / `40 10` / `40 20` | V-data | E4: all 6,079 CRC-good DEV DUs carry exactly these tags. |
| 2.1 | role-0 mode bytes at `du[2..6]`; role r payload at `7+33r+131c`, its mode byte just before | consistent | README "Container and partial mask"; the same layout as `group_frames_from_du`. |
| 2.1 | `du[662..663]=00 00`; phase-0 `du[664..667]` BE counter; phase-1 `du[664]=0`; phase-2 `du[697]=0`; aux96 = 30+33+33 bytes | V-data | E4: 6,079/6,079 for the zero bytes. The counter steps by +1 in 1,962 of 1,994 consecutive complete-group pairs; the rest are gaps. aux96 is 96 bytes, 1,995/1,995 distinct, ones-fraction 0.5003. This matches README "Opaque trailer". |
| 2.1 | DU CRC-16 poly 0x1021, init 0xFFFF, xorout 0xFFFF over `du[0..713]` | V-data | E4: 6,079/6,079 match, stored big-endian. The wrong-parameter controls match at most 13 of them. |
| 2.2 | mask: logical 132-byte cycle, offset<128 and offset%3==1 → 43 bytes, 11/11/11/10; role-3 p30 clear | consistent | E4 enumerates exactly 11/11/11/10 payload bytes 3j. This is equivalent to the README's 131-byte DU cycle (43 triplets and a 2-byte remainder). The README's evidence for the clear byte covers 819 held-out groups. The handoff calls it a "protocol feature"; the transmitter is unknown. |
| 2.1 | TOC families: `F8–FA` HQ (`FA` = "transient conversion"); `FD–FF` TCX20/**TCX10**; `74–77` INACTIVE GSC; `50–63` ACELP | overstated (minor) | 5-bit index 31 is LR_MDCT SWB (`lib_com/rom_com.c:70-81`). Bit 5 selects HQ or TCX (`lib_com/bitstream.c:931-935`). Bit 6 is `core_switching_flag` (`lib_dec/decision_matrix_dec.c:386-387`). **`FA/FB` are ACELP→HQ switching frames**, not transients. `FC` is also TCX20. TCX10 cannot occur at 13.2 kbps, because `dec_prm.c:178-183` forces TCX_20_CORE. The census study agrees. |
| 3.2 | 13.2 kbps SWB `0xF8` is decoded by `hq_lr_dec` | V-src | 13.2 kbps is MODE1 (`bitstream.c:709-710`). `mdct_switching_dec` (`bitstream.c:978-1010`) reads ahead, and index 31 gives HQ (`bitstream.c:913-921`). LOW_RATE_HQ_CORE for SWB at or below the crossover point (`decision_matrix_dec.c:460-469`). `hq_core_dec.c:171` calls `hq_lr_dec`. |
| 3.2 | `hqswb_clas` = "the first 2 payload bits"; 0 = NORMAL, **3 = HARMONIC** | contradicted (minor) | `hq_lr_dec.c:96-105` reads 2 bits at **frame bits 7–8**, the mode-byte LSB plus the payload MSB, because `hq_core_dec` starts at bit 7 (`hq_core_dec.c:63-90`; no voicing bit below 45 kbps). In `cnst.h:1420-1423`, HARMONIC = 2 and HVQ = 3. For `0xF8`, `hqswb_clas` can only be NORMAL or TRANSIENT. No consequence here, since all frames used are `0xF8`. |
| 3.2 | 22-band differential Huffman envelope, ends ~bits 78–103, **strictly before p12 (bit 104)**, so it depends only on p0,p3,p6,p9 | overstated | 22 bands (`rom_com.c:14222`). `band_energy_dequant` (`hq_lr_dec.c:1073-1135`) reads a 1-bit mode, then either Huffman (`hestable`) plus fixed fields, or context Huffman plus LSBs. Target frames end at bits 78–101 (probe), and in E2 the gate-6 envelope MAD is identical for all 256 values of j4–j10. **But on exact DEV frames (E7), the envelope end has median 96, p99 116 and max 130. 16.0% of non-transient `0xF8` frames end after bit 104**, so their envelope also depends on p12 (rarely p15). The TCQ starts after bit 104 in 34.6% of frames. |
| 3.2 | pruning on diff-index bounds `MINIMUM/MAXIMUM_ENERGY_LOWBRATE` | overstated | The constants (−256 and 255) are used **only by the encoder**, which clamps `bq2` (`lib_enc/hq_lr_enc.c:1186-1216, 1440-1450`). The decoder never checks them. This is a valid encoder-reachability prune, not a decoder rejection. Its pruning power is unknown. |
| 3.2 | envelope range [−6.7, 45.0] → BER | V-src | `hq_lr_dec.c:153-162`. An out-of-range band sets `BER_detect=1` and zeroes the frame. |
| 3.2 | `IND_GSC_ATTACK` = frame bit 39 = p3 & 1 in INACTIVE GSC (13.2 SWB); almost always 0; constant per role | V-src + V-data | Bits 0–5 are signalling. The LSF takes 31 bits (`LSF_bits_tbl`, ACELP_11k60 IC row; core 11.6 kbps because `SWB_BWE_1k6`, `cnst.h:149-150`). Mid-LSF takes 2 bits. `decod_audio`'s first read is `attack_flag` (`gs_dec.c:54`), and INACTIVE at ≤24.4 kbps uses GSC (`acelp_core_dec.c:471-474`). **E3: bit 39 = 1 in 2 of 5,319 exact DEV role-0/1 GSC frames.** The other 7 bits of that byte are set 0.42–0.54 of the time. The bit is constant within the role in all 718 groups with two or more GSC frames. It determines 1 bit of mask j1. |
| 3.2 | p6 carries GSC pitch and "8th harmonic" flags; shrinks p6 to ~32 values | plausible | Bits 40–42 are `noise_lev`, 43 is `nb_frame_flg`, and 44–47 is `pit_band_idx`. Index >10 is BER (`gs_dec.c:57-155`; `CFREQ_BITRATE` = 11.6k gives 4 bits). These fields sit in **clear** byte p4. p6 (bits 56–63) falls inside `dec_pit_exc` data when `pit_band_idx>0`. No "harmonic flag" field was found by name. The ~32 figure was not checked. |
| 3.3 | GSC PVQ `DC == 0` in 128/128 known frames | plausible | Not checked; it would need a PVQ hook. Stage 2's "lossless" claim rests on it. |
| 3.5 | `MAX_AR_FREQ = 16383`; exact integer division required, `>>14` is wrong | V-src | `cnst.h:1648`. Every TCQ model is normalised to `model[0]=MAX_AR_FREQ` (`rom_com.c:10795`; `tcq_position_arith.c:309-1265`). `ar_decode` divides by `model[0]` (`tcq_position_arith.c:1198-1204`). |
| 3.4/3.5 | `tcq_core_LR_dec` reads in bit-allocation order with a 16-bit look-ahead | V-src (with nuance) | All `bit_budget` bits are first pulled into a byte buffer (`tcq_core_dec.c:143-152`), so `next_bit_pos` jumps straight to the block end. The arithmetic decoder preloads `AR_BITS=16` bits (`tcq_position_arith.c:1173-1188`), then takes 1 bit per renormalisation. Bands are decoded in `k_sort` order (position, magnitude, sign), then the 2 surplus bands. **The LSB-TCQ path (10 symbols) is decoded last** (`LoadTCQdata`, `tcq_core_dec.c:398`; `RestoreTCQdec` at 405-430). |
| 3.4 | pulses decoded before the cursor reaches p21 are "100% determined by p0..p18, independent of p21..p30" | overstated | **E1, 7,780 exact DEV frames × 8 suffixes.** The *raw* TCQ pulses in early bins (horizon ≤176) never differ (0 differences). The *post-restore* `inp_vector`, which is what the handoff's probe returns, does. `RestoreTCQdec` (`tcq_position_arith.c:1950-1980`) rewrites up to 20 magnitudes from 5m to 5m±1 using the path decoded last. In 2,914 frames (37%) an early bin differs from truth. The inv mask gives a median of 15 nonzero bins per frame (p10–p90: 11–20), which **matches the reported 11–21**. Of the 119,631 nonzero inv bins, 1,156 (1.0%) differ from truth. Another 17,236 inv bins are "locked" at 0 where truth has a pulse. 84% of frames contain at least one inv bin that disagrees with truth. As a ranking heuristic it works; "lossless/100%" is wrong. |
| 3.5 / 4.6 | TCQ `end ≤ 254` usually; then p30 & 3 are fine-gain bits; `end==255` consumes bit 1 of p30 | V-src + V-data | After the TCQ block come `Ngq=4` fine-gain bits (`gqlevs=2`, `rom_com.c:14222`; read at `hq_lr_dec.c:1233-1235`) and 6 BWE lag bits for NORMAL (`rom_com.c:12642`; `swb_bwe_com_lr.c:926-952`). E7: the block ends at bit 254 in 97.5% of exact DEV frames. Target, under the claim: all role-1 frames end at 254. Role 2 at cycle 13 ends at 255, which is the handoff's "role-2 f[7] `--end-255`". So does role 3 at cycle 7. |
| 4.6 / 5 | low bits of p30 form an "equivalence class"; r1 j10 = e0..e3, r2 j10 = 42..43 | overstated | These are **not decoder-equivalent**. Fine-gain bits scale bands, so the PCM differs. `byte_sweep.json`: none of the 255 alternatives of r1 j10 or r2 j10 decodes to the claimed PCM. The handoff itself reports PCM differences (mean ≤9.14, max 335). They are bits the method cannot resolve, and the key is short of 43 exact bytes by at least 3 bits. |
| 4.5 | `HQ_TRANSIENT` = frame byte 1 & 0x80; 32 bands | V-src + V-data | For `0xF8`, bit 7 = 0 and bit 8 is the class LSB. Transient frames have 32 bands (E7; probe). Under the claim, the transient frames are role 3 cycle 12 and role 0 cycle 13. These are exactly the handoff's "role-3 f[6]" and "role-0 f[7]". |
| 3.6 | `EVS_dec` silently swallows `BER_detect` (exit 0) | V-src (nuance) | `decoder.c:140-230` prints nothing and returns 0. The HQ-LR path zeroes the frame's spectrum (`hq_lr_dec.c:155-162`) rather than entering `FRAMEMODE_MISSING`. MODE2 conceals the whole frame (`dec_acelp_tcx_main.c:289-304`). MODE1 signalling errors set `bfi` (`decision_matrix_dec.c:223-234`). Our own tools already read the flags (`CandidateDecoder` diag). |
| 5 | frame modes of 43752489 (`76`×5, `53`/`51`/`FA` at cycle 5, `F8` at cycles 6–14) | V-data | Established earlier in this session. |
| 5 | claimed key: 60/60 frames have no flags and 0 clipping | V-data, weak | Established earlier in this session. This does not discriminate: 8–256 flag-free alternatives exist per byte (`byte_sweep.json`). |
| 5 | continuity R0→R1 0.8508, R1→R2 0.8533, R2→R3 0.8499, R3[c14]→next R0[c0] 0.8974; MAD 0.6818–0.8455 | V-data | **E2 reproduces these exactly** under the claimed key: 0.85082, 0.85330, 0.84990, 0.89738. MAD values 0.7398, 0.7394, 0.8455, 0.6818. Pair cycles: 8/9/8 stationary, so the 2 transient frames are excluded. |
| 5 | σ: +6.58, +8.16, +8.23, +2.87; random baseline 0.67–0.68 ± 0.02 | consistent | E2, against 300 random j5..j10 draws (j0..j4 at the claim): z = **+7.53, +7.13, +7.89, +3.13**. Baseline means 0.686, 0.688, 0.677 (0.717 for the cross-group pair); sd 0.022–0.023 (0.058). Same order as reported. The handoff's baseline draws are not specified. |
| 3.4 / 5 | role-2 prefix rank #1/1,784 (`mdct_z_sum` +17.82); role-3 #1/5,668 (+11.38) | plausible, circular | The pools were not available. The "true" tuple is the pipeline's own accepted output. Top-ranked prefixes were searched first, and the first that passed the gates was accepted. So rank 1 of the accepted tuple is expected whether or not it is true. |
| 5 | probe-layout 36/36, spectral-replay 34/34, GSC 5/5/5/4, float–fixed corr 0.999982 | plausible | The counts fit the frame structure: 36 = 4×9 `F8` (2 transient), 34 = 36−2, GSC 5/5/5/4. The tools and the TS 26.442 fixed-point decoder are not available here, so the results could not be reproduced. **No wrong-key result is reported for any of them.** |
| 1.2 / 5 | all 43 mask bytes of 43752489 recovered ("0% erasure, zero BER") | overstated | 3 bits are unresolved by the handoff's own account. There is no ground truth. E6: under flags ∩ tail-consistency ∩ gate 6, the claimed value is the strict single-byte best for 24 bytes and best-with-ties for 2 more. **r1 j10 ranks 9th** (classes `c8–cb` and `f0–f3` score higher; 51 alternatives within 0.01). r2 j10 has 13 alternatives within 0.01, and r3 j9 has 5. |
| 3.6 | six "independent" gates jointly confirm a unique truth ("false positives cleared") | overstated | No false-pass rate is reported for any gate; see Methodology below. In E2, gate 6 alone ranks the claimed **r3 j9 third**, behind 2 flag-free values (it becomes first only after the tail check), and ranks r1 j10 / r2 j10 at 29 / 27. |
| 3.6 | ">4×10^5 prefixes ↔ >9×10^11 masks; ~25% per-frame TCQ pass × 8–9 frames leaves tens–hundreds of false positives" | contradicted (arithmetic) | 9×10^11 × 0.25^9 ≈ 3.4×10^6 (0.25^8: 1.4×10^7), not tens to hundreds. E5's approximate tail check passes 43.6% of wrong-p30 frames. Its pass events are strongly correlated across frames: 14–141 of 256 values pass all 9–10 frames of a role. |
| 3.3–3.5 | 2^32 → 10^5–10^6 (1,500–6,000 3-byte tuples); 256×256×32 = 2,097,152; Role 3 256×256 = 65,536 (1/32) | consistent | The arithmetic holds, and 1,784 and 5,668 fall within 1,500–6,000. A minor tension: "p30 step 8" gives 32 values, but with the block ending at 254 the weight-4 bit of p30 lies inside the TCQ block (bit 253). It is constrained by the zero padding (E5: `ar_end − block_end = −1` in 61% of DEV frames), so 64 values would be needed. The handoff hedges with "or align the high 5/6 bits". |
| 3.4 | prefix stage "+4.2σ ~ +5.6σ" vs `mdct_z_sum` +17.82 / +11.38 | plausible | These cannot be reconciled without the definitions. For reference, the expected maximum of N iid N(0,1) is about 3.3σ at N=1,784 and 3.6σ at N=5,668. |
| 4.1 | keystream negatives: F2 rank 177/177; no Δ bias; mod-256 min-entropy 7.04 vs 7.09; BM complexity ≈63.8/128; aux96 has no single-byte XOR relation (held-out z=+0.15) | consistent | This agrees with C (all four families null; Stage 0 affine trailer→key gives 0 of 128 bits; bytewise trailer lags −8..8 null). The 177/177 rank test is weak evidence, since random or wrong bytes are also full rank, and it relies on unverified r2/r3 p0/p3/p6 recoveries. BM ≈ n/2 is what random data gives. |
| 4.2–4.4 | donor fill fails; GSC re-analysis loop is blind to p0; output-FFT correlation is blind to p12..p30 | consistent | A1: donor fill is worse than concealment in TCX/HQ. A2: the acoustic/combined scores lose about ¾ of their top-1 from L1 to L2. The LPC self-consistency argument in 4.3 is sound. |
| 4.5 | transient frames fail spectral replay even for true role 0 | plausible | Tool not available. 32-band transient frames exist as described. |

## Experiments (what was run and what it shows)

**E4 · transport (`transport_check.json`).** All section-2 byte-map claims hold on 6,079 CRC-good DEV DUs. CRC parameters: init 0xFFFF, xorout 0xFFFF, big-endian storage (6,079/6,079). The other parameter variants match at most 13.

**E3 · attack-flag prior (`gsc_attack_prior.json`).** Frame bit 39 is 1 in only 2 of 5,319 exact INACTIVE-GSC frames of roles 0 and 1. It is constant within the role wherever a group has two or more GSC frames (718 groups). The prior is real, but worth 1 bit of mask byte j1.

**E1 · invariance (`invariance_check.json`).** Raw TCQ pulses with a dependency horizon of at most bit 176 are exactly suffix-independent. Post-restore pulses are not, because of the LSB-TCQ path decoded at the end. The handoff's empirical inv mask matches its reported 11–21 nonzero bins per frame. On exact frames, 1% of those bins and 2.2 zero-locked bins per frame disagree with the truth. This makes it a usable ranking heuristic, but its "100%/lossless" description is wrong.

**E7 · bit positions (`envelope_bits.json`).** On 7,780 exact DEV non-transient `0xF8` frames:
- The HQ payload starts at bit 7 and the envelope at bit 9.
- The envelope ends after bit 104 in 16.0% of frames, against "strictly before p12".
- The TCQ block ends at 254 in 97.5% of frames.
- Bands: 22 for non-transient frames, 32 for transient frames.

**E2 · gate-6 replication and per-byte wrong-key control (`gate6_control.json`).**
- **Replication.** The reported continuity and MAD values reproduce to 4 decimals. The z-scores against 300 random suffixes are +7.5, +7.1, +7.9 and +3.1.
- **Per-byte sweep.** All 256 values of one hidden byte were tried, with the other 42 bytes at the claim. The claimed value is the **unique maximum for 23 of 27 bytes**, with margins of 0.0085–0.13.
- **Exceptions.**
  - r3 j0 is tied with 9 values on S; envelope MAD separates them.
  - r3 j9 ranks 3rd, behind 2 flag-free values.
  - r1 j10 ranks 29th and r2 j10 27th. For both, all 255 alternatives score within 0.01.
- **Envelope MAD** is identical for all 256 values of every j ≥ 4, which confirms on data that the envelope depends only on j0–j3 in this group.

**E5 · tail consistency (`tail_check.json`).** The encoder zero-fills the TCQ block after the arithmetic code ends (`tcq_core_enc.c:108, 369, 384-393`). The decoder does not check this.
- **Criterion.** "Decoder end (after the 14-bit rollback) ≤ block end, and every bit after it is zero."
- **Positive control.** It passes **99.86% of exact DEV frames**.
- **Negative control.** It passes 43.6% of frames with a wrong p30.
- **This is probably most of what the handoff's "probe-layout" and TCQ-tree end checks can detect.** By the standard property of integer arithmetic coding (Witten–Neal–Cleary), re-encoding the decoded symbols reproduces the input bits up to the termination. Only the termination bits and the zero padding can reveal a wrong key.
- **Per byte, others at the claim.** 1–141 of 256 values pass every HQ frame of the role.
- **The pass sets reproduce the handoff's j10 structure.** r1 j10 passes in blocks of 4 (low 2 bits free). r2 j10 passes only values `…1x`, because role 2 cycle 13 has `end=255`.

**E6 · combination, positive control and ascent (`combined.json`).**
- **(A) Flags ∩ tail ∩ gate 6.** The claimed value is the strict best for 24/27 bytes and best-with-ties for r2 j10 and r3 j0. r1 j10 ranks 9th. Values within 0.01: 51 (r1 j10), 13 (r2 j10), 5 (r3 j9).
- **(B) Positive control on the 16 exact text-revealed bytes** (role 0 j0–j10, role 1 j0–j4). Every truth value ranks 1 under the same statistic, with margins of 0.02–0.13 for j0–j8, 0.0019 for j9 and a 2-way tie for j10. Every truth value passes the tail check. **So the claimed hidden bytes behave like true bytes under this statistic.** That is supporting evidence, not proof.
- **(C) Coordinate ascent** on role-3 j4–j9 from 8 random starts, maximising S(R2→R3).
  - **Runs.** Unrestricted runs end at S = 0.747–0.778. Tail-restricted runs end at 0.729–0.762. No run reaches the claim; they share 0–1 of 6 bytes with it.
  - **Claim.** S = 0.850, about 0.07–0.10 above every wrong local optimum found.
  - **On the handoff's scale.** Those optimised wrong keys sit at about **+3.2σ to +4.6σ** against the random-suffix baseline. That scale is therefore not calibrated against optimisation, even though the claim clears these particular optima by a wide margin.

## Methodology, gate by gate

The handoff reports **no false-pass (wrong-key) rate for any Stage-5 gate**, on one group, with no ground truth for the hidden bytes.

1. **probe-layout (decode → re-encode → bit-identical).** For the arithmetic-coded TCQ block, decoding and re-encoding reproduce the input up to the termination. So the gate tests only the termination bits, the zero padding and any non-canonical envelope mode choice (`deng_cmode`, `basic_shift`: the encoder picks the cheapest). The Huffman parts are prefix codes with no alternative encodings.
   - **Power.** About 1–2 bits per frame (E5), strongly correlated across frames. It is real but weak.
   - **What it can and cannot show.** It can reject late-byte errors that disturb the tail. It cannot see mid-block errors that still decode.
2. **hq-spectral-replay.** Re-quantising a decoded spectrum is close to idempotent: band energies are quantisation points, bit allocation is deterministic, and TCQ/PVQ searches return a codeword that was given as input. So any decodable key is expected to replay with zero error, except for encoder decisions that are not a function of the decoded spectrum.
   - **Known gap.** The handoff concedes the tool fails on transient frames even for the truth.
   - **Discrimination is unmeasured** and expected to be small.
3. **GSC PVQ validity.** This is informative only for bytes that land in PVQ fields of the 5 GSC frames. Stage 2 already used the same constraints to build the pool, so as a final gate it adds nothing new.
4. **check_ber.** Flags give about 12 bits out of 216 (session flag sweep). Every byte j ≥ 3 of role 2 and j ≥ 6 of role 1 has 227–256 flag-free values, and r3 j9 has 256.
5. **Float vs fixed-point correlation > 0.999.** Both reference decoders decode the same wrong bitstream almost identically. The 0.77–0.89 figure the handoff contrasts with comes from 75% erasure (different PLC). The gate measures "no concealment and no saturation", not key correctness.
6. **MDCT continuity and MAD.**
   - **Double use.** The same family of statistics (smooth3 cosine, envelope MAD) ranks candidates in Stages 1 and 3 and then audits them.
   - **Baseline.** The σ is computed against *random* suffixes, not against the best of the searched or surviving wrong candidates. Optimised wrong keys reach about +4σ (E6 C).
   - **Per byte.** Gate 6 does not single out r3 j9 or the two j10 bytes (E2).
   - **In its favour.** The claimed key sits 0.07–0.10 above greedy wrong optima, and the exact-byte positive control behaves like the claim (E6 B).

Further gaps:
- **Circular ranks.** The "rank #1/1,784" and "#1/5,668" figures are ranks of the pipeline's own accepted output.
- **No reported tests.** No blind test on known bytes (role 0, role-1 j0–j4) and no planted-mask synthetic test is reported.
- **Unresolved bytes.** The "equivalence classes" are unresolved bits, not equivalent decodes.
- **TEST capture.** The group sits in the benchmark TEST capture.
- **Narrow reach.** The GSC prerequisite limits the pipeline to about 1.2% of complete groups (census study: 89/7,212 at K=5; 1.7% of keyed groups).

## Relation to our results

**A2 (retire the per-group bit-exact milestone).** The handoff does not contradict A2. A2 is a registered *lower bound* for six byte-wise scores, using flags, prior, decoder diag, decoded audio and field-level params. It ranks one byte at a time at L0/L1/L2 on syn-dev. That pool is mostly TCX and mixed roles, and its HQ cells are not evaluable (1–2 sources). A2 explicitly leaves open "a method that models whole roles jointly, or uses evidence types not tried here".

The handoff differs from A2 in four ways:
- **A new evidence type.** It compares pre-denormalisation TCQ pulses of the neighbouring role in the same cycle.
- **Encoder canonicality.** It uses tail and zero-padding checks.
- **Joint search.** It combines beam and tree search with multi-frame lock-step.
- **A narrow domain.** It needs at least K stationary `0xF8` frames per role plus GSC frames.

Our E2/E6 suggest the new evidence identifies HQ bytes j0–j8 at L0 far better than A2's HQ figures (A2 L0 HQ n-frame curve: about 0.27). Even so, under A2's own metric (all 27 hidden bytes strictly rank 1) this group would still fail on r1 j10. That fits A2's note that HQ j10 has identical-decode candidates, and A1's "g" tier for HQ j10.

**What it would take to revise A2.**
1. Register and freeze the pipeline: gates, thresholds and abstention rule.
2. Measure on data with exact hidden-byte truth that the method never saw. Options are syn-dev encodes containing eligible HQ+GSC groups (for example, extending the probe study's `make_synth.py`), then a new sealed prospective set. TEST is spent, and it holds the target group.
3. Report, with null and planted controls:
   - per-group exact rate;
   - **false-accept rate** (key accepted but wrong);
   - coverage.

A1 requires a very low false-accept rate, because a near miss in HQ is worse than concealing the role. A2's keep rule is pooled over the eval set, so a method that covers 1–2% of groups cannot flip the general milestone. At most it can justify a new, scoped milestone ("bit-exact on eligible HQ groups") under a new registration. Both A2 and any revision remain conditional on C staying null.

**A1.** HQ needs about 9 exact bytes, and j9–j10 are guess-acceptable ("g"; j10 about 1 EERF). The handoff's unresolved j10 low bits cost little, which is consistent with its small PCM differences. The pipeline aims at exactly the must-exact bytes. Because a wrong accepted key is worse than concealment, a measured false-pass rate is essential.

**C (key sweep).** Both are null.
- **What C covers.** C covers about 5×10^12 concrete (construction, key, encoding, extraction) tuples and statistical Stage 0. That includes affine trailer/counter→key at lags −2..2 and bytewise trailer relations at lags −8..8.
- **What the handoff adds.** Its §4.1 adds BM linear complexity and GF(2) rank, including some recovered role-2/3 bytes. It is narrower on constructions.
- **What Track B could add.** Track B means full 43-byte keys plus aux96 over many groups. It could test:
  - relations between `ks[16..42]` and `ks[0..15]` (C had only 468 labelled hidden bytes, from November 27);
  - multi-block counter constructions, for example a second CTR block yielding `ks[16..31]`;
  - aux96 against the full mask.
- **Limits of Track B.** It cannot help against a properly keyed cipher with a secret key (outside C's coverage). It costs a lot of pipeline runs at about 1.2% eligibility. Each label is unverified unless the false-pass rate is known. Finishing C's 13 remaining seed-scan generators is cheaper.
- **Is aux96 an ECM?** It is *plausible* that aux96 is an encrypted per-group control word, MAC or signature. It is 96 bytes per group (768 bits, enough for a 43-byte mask plus overhead), unique per group, with balanced bits, a change in every consecutive pair, and identical content on two transmitters.
- **Against the ECM reading.** Usual CA ECMs change per crypto-period and repeat; here it changes every 1.2 s. An encrypted ECM would show no statistical relation to the mask, so Track B tests would be expected to be null unless the construction is weak.

## Internal consistency of the numbers (§3–5)

- **Consistent:**
  - 1,784 and 5,668 lie within 1,500–6,000;
  - 2^32 → 10^5–10^6 four-byte prefixes, which is 1,500–6,000 × up to 256;
  - 256·256·32 = 2,097,152, and 65,536 = 1/32 of it;
  - 36/34/5-5-5-4 against the frame structure;
  - "+6.5σ–8.2σ" against the reported 6.58/8.16/8.23;
  - MAD range 0.6818–0.8455, now reproduced.
- **Inconsistent:**
  - 25% per frame over 8–9 frames from 9×10^11 gives about 10^6–10^7 survivors, not tens to hundreds;
  - "p30 step 8" (32 values) against a weight-4 bit that lies inside the TCQ block;
  - the implied baseline sd for R0→R1, (0.8508−0.675)/6.58 ≈ 0.027, exceeds "±0.02" (minor);
  - "+4.2σ–5.6σ" cannot be mapped onto `mdct_z_sum` +17.82/+11.38 without definitions.

## Skipped, and why

- **Gates 2, 3 and 5, and Stages 2–4 as a pipeline.** The handoff's six tools and the TS 26.442 fixed-point decoder are not available. E5 only approximates gate 1 and the TCQ-tree end condition.
- **`DC == 0` and the p6 "~32 values" claim.** Each needs further hooks (the GSC PVQ/pitch internals).
- **Track B and any keystream analysis.** These are out of scope for an audit.
- **No full pipeline re-run or blind test.** That would need the tools, and under our discipline a registration first.
