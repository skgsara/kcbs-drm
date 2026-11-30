# MDCT-continuity reproduction of the handoff claim for group 43752489

Study: `mdct-reproduction`. Date: 2026-11-30. Everything here is scratch under `work/` (untracked).
No tracked file was edited, nothing was committed, and no sealed data was used (no benchmark
tasks, syn-test, transfer split or test truth).

**Question.** A group member's handoff (`../HANDOFF_received.md`, section 5) claims a full
43-byte key for group 43752489 (0x029b97e9). Part of its evidence is "pure-MDCT" continuity: the
smooth3 cosine of |TCQ pulses| between adjacent roles. We asked three things:
1. Does that evidence reproduce?
2. Does it survive proper controls?
3. Does a statistic the handoff did *not* select on also single out the claimed key?

**Short answer.**
- The handoff's numbers reproduce exactly.
- The claimed key beats 20,000 random suffixes (z = 7.1 to 7.9, rank 1 for every role).
- A statistic the handoff never used gives the same answer. This is same-role continuity: role r
  at cycle c against role r at cycle c+1, 80 ms apart, using only that role's own frames. It
  ranks the claimed value **1st of 256 for 24 of the 27 hidden bytes** (one more ranks 3rd).
  We also built wrong keys that were deliberately optimised on the handoff's statistic. Their
  bytes rank 1st on this statistic only 6 times in 76.
- The two bytes the statistic cannot resolve are role 1 j10 and role 2 j10, the bytes the
  handoff itself reports as equivalence classes. Continuity gives no support for those 16 bits
  (they rank 41st to 141st of 256). Within the pulse-identical sets (role 1: e0..e7; role 2:
  40..45), pulses do not change at all. The handoff's narrower classes (e0..e3 and 42/43) need
  some other argument that we did not reproduce.

## Inputs (SHA-256)

| input | sha256 |
|---|---|
| `contrib/kcbsdrm/reference/sf_2026-11-26_0500KST_3205_hl5ntr.bin` (DataUnit dump) | `4eaa8c8e2119dd817cad676273f5b5c2eb1a66067c4447b550c85f6a248ca6a0` |
| `contrib/kcbsdrm/keys/keys_2026-11-26_0500KST_3205_hl5ntr.npz` (CRC-supported ks[0..15]) | `f1d9407e5865696ccd1cc31b6259d6021ab42026e2bf32ed5ebc416018e59da8` |
| `work/handoff-check/HANDOFF_received.md` | `7a0a76fc4bd03f240d413be0c10137ec67a0fb2ef8a33d85db6cb9882b15b32a` |
| `work/handoff-check/byte_sweep.json` (flag-free values per hidden byte) | `d6bb9868f19a96d0f7a4055dc7859cddcf8666d93c83e41394997ab7945691a0` |
| `work/handoff-check/probe/hq_pulse_probe` (EVS float ref + read-only hooks) | `48156c743a25fa1af09fcc7f3f7e8b76f4bda0bf0dd3443c05a7ba3987265979` |
| `work/handoff-check/probe/pulse.py` | `87e46c279be305f82ed406c9e9b60cff64282b78aefcf60f03aadf5662b4ac65` |
| `work/evs_candidate/evs_candidate_decoder` | `085cae3062658f97409829ae0384b322e8747f3c2f482b14fd7a28683b2a7a6e` |
| `scripts/evs_candidates.py` | `1a9d83e747a531c13a23121de23aa5a524ecdcf20e447f42bad574b32a0c6e1d` |
| `work/handoff-check/load.py` | `e099ddca2d25f61d45be87676b603013429453e2510d5e66d902b8dfe2ae3268` |

The claimed key (handoff section 5) is taken from `load.claim_mask()`. Role 3 j10 is set to 0,
because that byte is clear. The ks[0..15] of 43752488, 43752489 and 43752490 are all
CRC-supported.

## Commands (run in this order, from this directory; at most 2 worker processes each)

```
python3 step12_decode_stat.py        # steps 1-2            -> results/step12.json            (<1 s)
python3 step3_nulls.py 20000 10000   # step 3 (a)(b)(c)     -> results/step3.json, step3_nulls.npz (7.5 min)
python3 step4_l0_oracle.py           # step 4               -> results/step4.json             (7 s)
python3 step5a_blind_beam.py         # step 5: blind beam   -> results/step5a_beam.json       (9 min)
python3 step5b_adversarial.py        # step 5: wrong-key optimisation -> results/step5b_adversarial.json (2 min)
python3 step5d_l0_control.py         # step 5: L0 oracle on wrong keys -> results/step5d_l0_control.json (1.3 min)
python3 step5c_pcm.py                # step 5: PCM domain   -> results/step5c_pcm.json        (1 min)
python3 step6_equiv.py               # step 6               -> results/step6_equiv.json       (7 s)
python3 step6b_localize.py           # step 6: where j10 low bits act -> results/step6b_localize.json
python3 step6d_pcm_within_class.py   # step 6: PCM inside the j10 classes -> results/step6d_pcm_within_class.json
```
`results/step6c_records.log` comes from a short inline check: which probe-record fields change for
j10 = e0..e7 and 40..47. The code is in the session transcript and the log holds its output.
`common.py` holds the shared setup.

## Decode model (step 1)

- **STREAM** (exact; PCM bit-identical to `EVS_dec -q -no_delay_cmp`): first 43752488 with only
  its role-0 frames good and the other roles erased, then all 60 frames of 43752489 under the
  claimed key, then frame 0 of 43752490 (its role 0 is exact from its own ks[0..15]).
- **Candidates.** When candidate bytes change one role, its frames are decoded with LIGHT plus
  the context of the claimed stream. This is exact here:
  - a role-r frame's context is the state left by frame f-1, an unchanged role-(r-1) frame;
  - no claimed frame uses SPT shortening (0/60);
  - LIGHT with that context equals the STREAM pulses for every HQ frame of all 4 roles (checked
    in step12).
- **Flags of the claimed decode** (60 frames): bfi_out 0, BER 0, clip 0.
- **HQ frames.** Cycles 6..14 are 0xF8 LR-MDCT for every role. Two frames are
  **HQ_TRANSIENT** (32 bands): **R0 cycle 13 (frame 52)** and **R3 cycle 12 (frame 51)**. The
  rest are HQ_NORMAL with 22 bands. These match the handoff's "Role 0 f[7]" and "Role 3 f[6]".
- **TCQ block end.** It is bit 254 everywhere except frame 31 (R3 c7, 255), frame 54 (R2 c13, 255),
  frame 48 (R0 c12, 256) and frames 51/52 (transients, 260).
- **"Stationary" pairs** are pairs where both frames are non-transient. Because transient status
  is set by j0, it is fixed by the claimed prefix.

## Step 2: the handoff's statistic, reproduced exactly

| pair | cycles used | ours | handoff | envelope MAD (ours / handoff range 0.68-0.85) |
|---|---|---|---|---|
| R0->R1 | 6-12, 14 (8 pairs; c13 R0 transient) | **0.8508** | 0.8508 | 0.7398 |
| R1->R2 | 6-14 (9 pairs) | **0.8533** | 0.8533 | 0.7394 |
| R2->R3 | 6-11, 13, 14 (8; c12 R3 transient) | **0.8499** | 0.8499 | 0.8455 |
| R3[c14]->43752490 R0[c0] | 1 pair | **0.8974** | 0.8974 | 0.6818 |

## Step 3: null distributions (claimed prefix, random suffix)

**(a)** Claimed j0..j3 with uniform random j4..j10 (role 3: j4..j9). There are 20,000 draws per
role, and each draw is one mask shared by the role's 15 frames.

**(b)** The subset of (a) whose full 60-frame decode (48 kHz candidate decoder, same history) has
bfi_out = BER = 0 on all 15 role frames. Every flagged draw was flagged in a role frame, and
there was no clipping in any draw.

z uses the null's ddof=1 standard deviation. "Rank" is 1 + the number of null draws that are at
least the claimed value.

| target role | stat | claimed | null (a) mean ± sd | z (a) | rank (a) | flag-free (b) n | z (b) | rank (b) | null max |
|---|---|---|---|---|---|---|---|---|---|
| 1 | prev R0->R1 | 0.8508 | 0.6853 ± 0.0232 | **7.14** | 1 / 20001 | 18301 | 7.15 | 1 | 0.7755 |
| 2 | prev R1->R2 | 0.8533 | 0.6800 ± 0.0224 | **7.74** | 1 / 20001 | 17941 | 7.74 | 1 | 0.7645 |
| 3 | prev R2->R3 | 0.8499 | 0.6740 ± 0.0224 | **7.86** | 1 / 20001 | 12033 | 7.89 | 1 | 0.7543 |
| 3 | R3[c14]->n0 | 0.8974 | 0.7250 ± 0.0542 | 3.18 | 1 / 20001 | 12033 | 3.17 | 1 | 0.8909 |
| 1 (j4 known, j5..j10 random) | prev | 0.8508 | 0.6850 ± 0.0230 | 7.21 | 1 / 20001 | 18744 | 7.22 | 1 | 0.7630 |

- The handoff's "random baseline ~0.67-0.68 ± 0.02" is reproduced (0.674-0.685 ± 0.022-0.023).
- Our z values (7.14 / 7.74 / 7.86) differ from the handoff's 6.58 / 8.16 / 8.23 only through the
  baseline definition, which the handoff does not specify.
- The flag filter removes only 8-40% of the draws and leaves z unchanged. Flags carry almost no
  information about the TCQ-region bytes.
- The single cross-group pair is weak on its own: z = 3.2, and a random draw reaches 0.891.

**(c) Stage-3-like.** Claimed j0..j3, random (j4, j5, j6) with N = 10,000 per role. The unknown
j7..j10 (role 3: j7..j9) are filled with the handoff's 4 probe suffixes, and `inv` is computed
over them. The metrics follow handoff section 3.4:
- `avg4`, `inv4` and `inv_both` as written;
- `hit` with ref_norm = ref / max(ref) (the normalisation is not specified, so this is our choice);
- `mdct_z_sum`: the four per-metric z values against the null, summed.

Metrics are averaged over the stationary pairs.

| role | reference | avg4 z (rank) | inv4 z (rank) | inv_both z (rank) | hit z (rank) | **mdct_z_sum of claimed** | its rank / 10001 |
|---|---|---|---|---|---|---|---|
| 1 | R0 same cycle (exact) | 2.73 (27) | 1.64 (560) | 3.21 (5) | 2.41 (116) | 9.99 | 7 |
| 1 | R2 same cycle (claimed) | 4.57 (1) | 4.03 (2) | 4.86 (1) | 5.03 (1) | 18.50 | 1 |
| 2 | R1 same cycle (claimed) | 4.29 (1) | 4.75 (1) | 4.74 (1) | 5.55 (1) | **19.34** (handoff +17.82, #1/1,784) | **1** |
| 2 | R3 same cycle (claimed) | 4.07 (1) | 4.50 (1) | 4.37 (1) | 5.55 (1) | 18.49 | 1 |
| 3 | R2 same cycle (claimed) | 3.01 (7) | 2.95 (22) | 2.67 (34) | 3.49 (5) | **12.12** (handoff +11.38, #1/5,668) | **2** |
| 3 | R0 next cycle (exact) | 2.40 (78) | 2.45 (66) | 3.15 (6) | 2.89 (15) | 10.89 | 2 |

The handoff's Stage-3 numbers for roles 2 and 3 are consistent with ours. Their candidate sets
were GSC-pruned; ours are uniform. For role 1 with the only exact reference (role 0) the claimed
tuple ranks 7th of 10,001. Role 1's j4 is text-known in practice, so this row matters least.
The invariant-bin probe is the handoff's 4-suffix rule. The probe README shows that this rule is
not exact.

## Step 4: L0 oracle per hidden byte

For each hidden byte we try all 256 values, with every other byte at the claimed key. The
values are decoded on the role's 9 HQ frames and ranked by four statistics:
- **prev**: the handoff's statistic (r-1 -> r);
- **next**: r -> r+1; for role 3 this is R3[c] -> R0[c+1] plus R3[14] -> n0, an exact reference;
- **both**: the mean of prev and next;
- **self**: same role, c -> c+1. The handoff never used this one.

Table columns:
- "same": how many values leave every HQ pulse of the role unchanged.
- "ff": how many values are flag-free in `byte_sweep.json`.
- The rank among the flag-free values was identical to the rank among all 256 for every byte.

| byte | claimed | same | ff | prev rank (ties) | next | both | **self rank** |
|---|---|---|---|---|---|---|---|
| r1 j5 (p15) | 0a | 1 | 240 | 1 | 1 | 1 | **1** |
| r1 j6 (p18) | 01 | 1 | 232 | 1 | 1 | 1 | **1** |
| r1 j7 (p21) | 77 | 1 | 256 | 1 | 1 | 1 | **1** |
| r1 j8 (p24) | d2 | 1 | 256 | 1 | 1 | 1 | **1** |
| r1 j9 (p27) | 2a | 1 | 256 | 1 (gap 0.0016) | 1 | 1 | 3 |
| r1 j10 (p30) | e3 | 8 | 256 | 41 (+7) | 45 | 29 | 141 (+7) |
| r2 j0 (p0) | dd | 1 | 48 | 1 | 1 | 1 | **1** |
| r2 j1 (p3) | 7f | 1 | 246 | 1 | 1 | 1 | **1** |
| r2 j2 (p6) | c4 | 1 | 128 | 1 | 1 | 1 | **1** |
| r2 j3 (p9) | 16 | 1 | 256 | 1 | 1 | 1 | **1** |
| r2 j4 (p12) | 16 | 1 | 227 | 1 | 1 | 1 | **1** |
| r2 j5 (p15) | ee | 1 | 227 | 1 | 1 | 1 | **1** |
| r2 j6 (p18) | bf | 1 | 256 | 1 | 1 | 1 | **1** |
| r2 j7 (p21) | 87 | 1 | 256 | 1 | 1 | 1 | **1** |
| r2 j8 (p24) | 9a | 1 | 256 | 1 | 1 | 1 | **1** |
| r2 j9 (p27) | 61 | 1 | 256 | 1 | 1 | 1 | **1** |
| r2 j10 (p30) | 43 | 6 | 256 | 45 (+5) | 45 | 27 | 69 (+5) |
| r3 j0 (p0) | 9a | 1 | 8 | 1 (+9 tied) | 1 | 1 | **1** (+9) |
| r3 j1 (p3) | 09 | 1 | 89 | 1 | 1 | 1 | **1** |
| r3 j2 (p6) | 6b | 1 | 127 | 1 | 1 | 1 | **1** |
| r3 j3 (p9) | 98 | 1 | 256 | 1 | 1 | 1 | **1** |
| r3 j4 (p12) | e7 | 1 | 232 | 1 | 1 | 1 | **1** |
| r3 j5 (p15) | a3 | 1 | 242 | 1 | 1 | 1 | **1** |
| r3 j6 (p18) | 0d | 1 | 256 | 1 | 1 | 1 | **1** |
| r3 j7 (p21) | ba | 1 | 256 | 1 | 1 | 1 | **1** |
| r3 j8 (p24) | 0d | 1 | 167 | 1 | 1 | 1 | **1** |
| r3 j9 (p27) | c0 | 1 | 256 | 3 (gap 0.0008) | 1 | 1 | **1** |

**Totals over 27 bytes.**

| statistic | rank 1 | rank ≤ 3 |
|---|---|---|
| prev | 24 | 25 |
| next | 25 | 25 |
| both | 25 | 25 |
| self | 24 | 25 |

The two failures are always the two j10 bytes.

Compare our A2 identifiability result ("retire per-group bit-exact milestone"). With flags
alone, most of these bytes had 100 to 256 indistinguishable values. With pulse continuity, every
byte except the two j10 bytes is uniquely ranked first or third. The r3 j0 ties are values that
give the same |pulse| profile, so the statistic cannot separate them.

## Step 5: statistics the handoff did not select on, and the double-dipping control

### 5.1 Same-role continuity ("self", 80 ms apart; uses only that role's frames)

The null is the same draws as step 3 (a)/(b).

| role | claimed self | null mean ± sd | z | rank / 20001 | flag-free z, rank |
|---|---|---|---|---|---|
| 1 | 0.7924 | 0.6843 ± 0.0256 | **4.21** | 1 | 4.21, 1 |
| 2 | 0.7968 | 0.6910 ± 0.0253 | **4.18** | 1 | 4.16, 1 |
| 3 | 0.8001 | 0.6795 ± 0.0291 | **4.14** | 1 | 4.15, 1 |

Is "self" really independent of the handoff's selection? Selecting a wrong key for cross-role
continuity could induce same-role continuity. Three controls address this.

**Correlation in the null.**
- corr(prev, self) = 0.26 / 0.29 / 0.27 (roles 1/2/3).
- corr(prev, next) = 0.71 / 0.73 / 0.77. So "next" is **not** an independent statistic and is not
  used as one here.
- Regressing self on prev predicts self = 0.731 / 0.748 / 0.741 at the claimed prev values. The
  claimed self is higher: residual z = **+2.5 / +2.0 / +2.1**.

**Adversarial wrong keys** (`step5a`, `step5b`).
- A beam search (B = 16, 4 random fills) plus exact coordinate ascent over the TCQ-region bytes.
  The first searched byte is forced to differ from the claimed value. About 10^4 to 10^5
  evaluations per role.
- Optimised on prev, wrong keys reach prev 0.797 / 0.800 / 0.811, below the claimed
  0.851 / 0.853 / 0.850. Their self is only 0.686 to 0.765.
- Optimised on self, wrong keys reach self 0.806 / 0.807 / 0.806. That is *above* the claimed
  0.792 / 0.797 / 0.800, so a search could overfit "self" too. Their prev then stays at null level
  (0.66 to 0.75).
- Optimised on the joint (prev + self) / 2, the best wrong keys reach 0.772 / 0.777 / 0.776. The
  claimed key scores 0.822 / 0.825 / 0.825.

**L0 oracle on the wrong keys** (`step5d`). Each key that was coordinate-optimised on prev is, by
construction, rank 1 on prev for every searched byte. Run through the same oracle as the claimed
key, its bytes rank 1 on **self** only **6 of 76 times** (roles 1/2/3: 0/24, 4/28, 2/24). The
claimed key's bytes in the same positions do so 16 of 19 times. The three that do not are r1 j9
(rank 3) and the two j10 bytes; excluding the j10 bytes, it is 16 of 17. Random keys: 1 of 38.

**Conclusion of 5.1.** A key selected for cross-role continuity does not become byte-wise optimal
on same-role continuity. The claimed key is byte-wise optimal on both at once, with prev and self
values that no wrong key in our searches reached together.

### 5.2 PCM-domain continuity (`step5c`, 32 kHz full decode, frames 24..59)

Two measures, computed between consecutive 20 ms output frames:
- **lsd**: log-spectral distance (lower is better);
- **scos**: cosine of the smooth3 magnitude spectra (higher is better).

All candidates had flag-free 60-frame decodes (role 3 N_late: 1,304 of 2,000).

| role | null | lsd z, rank | scos z, rank |
|---|---|---|---|
| 1 | random j4..j10 (2,000) | -0.93, 359 | **+3.70, 1** |
| 1 | random j7..j10 (2,000) | -0.56, 570 | **+3.41, 1** |
| 2 | random j4..j10 | **-3.35, 1** | +2.33, 14 |
| 2 | random j7..j10 | -2.30, 25 | +2.03, 36 |
| 3 | random j4..j9 | **-3.41, 1** | +2.55, 4 |
| 3 | random j7..j9 (1,304 flag-free) | -2.14, 29 | +2.02, 16 |
| 1/2/3 | adversarial wrong keys (15/11/13 flag-free) | rank 4 / 1 / 1 | rank 1 / 1 / 1 |
| 1/2/3 | single-byte flag-free alternatives of j7..j10 (1020/1020/676) | rank 556 / 182 / 81 | rank 76 / 110 / 88 |

Per byte, the single-byte alternatives rank as follows on PCM: j7/j8 rank 1-10 by scos (lsd:
3/25 for role 2, 5/6 for role 3, but 88/116 for role 1), and j9/j10 rank 8 to 220 on both
measures. PCM continuity
therefore supports the key as a whole (z ≈ 2 to 3.7), with no measure discriminating in every role.
It cannot resolve the last bytes one at a time. This partly confirms the handoff's remark (§4.4)
that output-audio measures are weak.

### 5.3 Blind search check (`step5a`)

A naive beam (B = 16) over the TCQ bytes with 4 random fills of the later bytes **does not**
find the claimed key from scratch, scored by either self or prev. After the first byte, the
claimed j4 (role 1: j5) ranks 55th to 214th of 256, so the beam loses it immediately. Recovering
these bytes blind needs a Stage-3-style multi-byte pre-ranking (step 3 (c)). We did not
reproduce the handoff's Stage-4 tree search.

## Step 6: the two equivalence classes

`step6`, `step6b`, `step6c_records.log` and `step6d`; exact STREAM decode with history at 48 kHz.

**Pulses.**
- Role 1 j10 = e0..e7 leave every HQ pulse and every probe-record field (envelope, layout, bit
  positions, pulses, pulses_raw) of all role-1 HQ frames bit-identical.
- Role 2 j10 = 40..45 do the same for role 2. Values 46 and 47 change frame 54 (TCQ block end
  255): ar_loaded, bit_ar_end and pulses.
- So **by pulses the classes are {e0..e7} (8 values) and {40..45} (6 values)**, wider than the
  handoff's {e0..e3} and {42, 43}.

**PCM.** Every alternative changes the PCM (48 kHz, 60 frames). All are flag-free and none clips.

| variant vs claimed | mean abs PCM diff | max abs | SNR of difference | frames changed |
|---|---|---|---|---|
| r1 j10 e0 vs e3 | 9.00 | 235 | 32.4 dB | 1..59 |
| r1 j10 e1 vs e3 | 7.69 | 274 | 33.5 dB | 1..59 |
| r1 j10 e2 vs e3 | 7.30 | 213 | 34.4 dB | 1..59 |
| r2 j10 42 vs 43 | 7.20 | 166 | 34.2 dB | 2..59 (56 frames) |

At 16 kHz the values are similar: mean 6.5 to 8.5, max 125 to 235. The handoff gives "≤ 9.14 /
≤ 335" for role 1 and "6.98 / 165" for role 2. These are close to ours, with small differences
that are probably due to a different history or output setup.

**Where the bits act** (`step6b`). Applying the change only to cycles 6..14 alters the PCM from
the first HQ frame onwards (mean 5.5 to 8.0), with pulses and records unchanged. The low bits are
therefore consumed after the TCQ block inside the HQ frames, in a stage the probe does not record.
Applying the change only to cycles 0..5 also alters the PCM (mean 1.0 to 2.4), through the
GSC/ACELP frames.

**Can continuity pick a value within the class?** No.
- The pulse statistics are exactly tied.
- The PCM measures inside the class differ by ≤ 0.024 dB LSD and ≤ 0.0008 scos, below the null sd
  (0.05 dB, 0.006).
- The claimed e3 and 43 happen to have the lowest LSD in their sets, but that is within noise.

**The handoff's narrowing.** Its "--end-255" exclusion of role 2 j10 low ∈ {0, 1} (40/41) is not
visible in the reference decoder's pulses: frame 54 decodes bit-identically for 40..45. The
narrowing (e4..e7 and 40/41 excluded) presumably comes from the arithmetic *encoder's* flush bits
in their probe-layout re-encoding gate. We did not reproduce that gate.

## What this does and does not show

**Shows:**
- The handoff's MDCT statistics reproduce exactly.
- The claimed key is an extreme outlier against random suffixes, with or without the flag filter.
- On a statistic not used for selection (same-role, 80 ms), the claimed key is byte-wise optimal
  for 24 of 27 hidden bytes. Wrong keys deliberately optimised on the handoff's statistic do not
  show this property (6 of 76).
- Taken together, this is strong evidence that roles 1-3 j0..j9 (and therefore all of role 3,
  whose j10 is clear) are correct.

**Does not show:**
- Role 1 j10 and role 2 j10 (16 bits). Continuity, pulses and PCM continuity cannot rank them.
  Their correctness rests on the handoff's encoder-side gates, which we did not reproduce.
- Our wrong-key searches used about 10^5 evaluations, far fewer than the handoff's own search.
  We cannot rule out that a much larger search finds a wrong key matching the claimed key on prev
  and self together. But none of our searches came within 0.04 on the joint statistic.
- Only one group was examined, with the role-0-only history 43752488. The Stage-4 tree search,
  the encoder replay and the TS 26.442 fixed-point cross-check were not reproduced.
