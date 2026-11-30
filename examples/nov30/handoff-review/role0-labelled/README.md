# Role-0 labelled test of the handoff's Stage 1 (envelope beam) and Stage 3 (invariant-bin pre-ranking)

The handoff's two ranking stages were run on **role 0** of real broadcast groups. Role 0's 11 mask bytes are known exactly from the text tail, so the bytes could be hidden and the true answer is known. **48 groups** from 6 captures were used. In this archive **976 groups qualify** (812 of them also have full-keyed neighbours).

## Answer

**Stage 1, the envelope beam over p0→p3→p6→p9 (Test 1).** In the handoff-like form ("fill" scoring, see below) with beam width **B = 64**:
- The true 4-byte prefix **survives all four steps in 42/48 groups**: 87.5%, 95% CI 75–95%.
- It ends **ranked #1 in 34/48**: 70.8%, CI 56–83%.
- With B = 256: survives 44/48, #1 in 36/48.

The losses:
- **2 groups at p0.** Every one of the four fill patterns put some frame's energy outside [-6.7, 45], so the fill-validity rule threw the truth out.
- **4 groups at p3.** The truth was outranked, with ranks 98, 214, 333 and 3,384.
- **8 survivors finish at rank 2–19.** In each, a wrong prefix had an envelope MAD 0.004–0.09 lower than the truth's.

The MAD criterion is strong at the end, but it is not always unique:
- Given the true (p0, p3), the true (p6, p9) is the unique MAD minimum of all 65,536 in **35/48** groups. Its worst rank was 90.
- Given the true (p6, p9), the true (p0, p3) is #1 in **48/48**, with margins of 0.20 or more.

If the beam scores only information that is provably fixed by the known bits, it fails: B = 64 survives 0/48 and B = 256 survives 5/48. The reason is that at byte boundaries K = 32 and 56, only 0.03% and 0.3% of band energies are determined. The beam's power at p0/p3 therefore comes from the heuristic decoding of a partly known Huffman section, not from determined bands.

**The handoff's claim that the envelope "strictly ends before p12 (bit 104)" is false for about 19% of 0xF8 frames.** Over 24,389 role-0/1 frames, env_end > 104 in 4,657 frames. The median is bit 98, the 95th percentile 111 and the maximum 225. In the study set this is 89 of 500 paired true frames, in 28 of 48 groups.

**Stage 3, the 4-suffix invariant-bin z-sum ranking of (p12, p15, p18) (Test 2).** The reference is role 1 with only its text-known j0..j4. Results by pool:

| pool | #1 | top 16 | top 32 | median rank | negative control (ref. ≥ 50 groups away): #1 / top 16 / top 32 / median |
|---|---|---|---|---|---|
| (a) truth + 2000 random | **11/48 (23%, CI 12–37%)** | **20/48 (42%)** | **24/48 (50%)** | 32.5 | 0/48 / 2/48 / 3/48 / 1061.5 |
| (b) truth + 5,668 "flag-free" random | 8/48 (17%) | 15/48 (31%) | 18/48 (38%) | 82 | 0/48 / 0/48 / 1/48 / 2967 |
| (c) truth + 2000 near-miss (true p12, random p15, p18) | 5/48 (10%) | 10/48 (21%) | 11/48 (23%) | 153 | 0/48 / 2/48 / 4/48 / 933 |

The signal is real: for pool (a), random ranking would put the truth in the top 16 for 0.8% of groups, and the control gives 2/48. But in this setting it is far from the handoff's "#1 in every case". The truth's z-sum has median **+8.2** with range −1.3 to +24.2; the handoff reports +11.4 and +17.8. The truth is never #1 in one capture (11-25 04:48 hik, ranks 24–1066 over its 8 groups). In the other five it is #1 in 4, 1, 3, 2 and 1 of 8 groups (04:57, 12:46, 22:42, 05:00, 06:42). The rank does not correlate with the number of paired frames, the reference bin count or the envelope MAD (|Spearman ρ| ≤ 0.23).

**Group 43752489** (the handoff's example, here as role 0):
- Test 1: fill beam #1 at every step. True MAD 0.740 against 0.764 for the best wrong prefix.
- Test 2: truth rank 34/2001 in (a), 83/5669 in (b), 180/2001 in (c), with z-sum +8.2. The handoff reports #1 for roles 2 and 3, using a fully recovered reference.

**Bottom line.**
- Stage 1, as a heuristic beam, is a useful but **lossy** filter. On role 0, about 1 group in 8 loses the truth at B = 64.
- Stage 3 with a partial reference puts the truth in the top 32 only half the time. A Stage-4 search limited to the top 16–32 prefixes would miss the truth in 50–60% of such groups.
- Whether Stage 3 reaches "#1" with a *fully* known reference cannot be tested on real data with the labels we have (see the next section).

## How this setting differs from the handoff's

1. **The reference is partial (Test 2).** The handoff ranked roles 2 and 3 against a fully recovered adjacent role, with all 11 bytes known and about 35–45 nonzero pulses per frame.
   - Here the only labelled target is role 0. Its adjacent role 1 has only j0..j4 known (frame bits < 128). Its unknown j5..j10 are handled with the same 4-suffix invariant rule.
   - The reference therefore keeps a median of **4.7 nonzero invariant bins per frame** (range 1.8–8.5). The candidates keep a median of 14.7.
   - This makes Test 2 harder than the handoff's setting. Our numbers are a performance estimate for a *partial* reference, not a refutation of the full-reference claim.
   - Using role-0 frames of other cycles as the reference would leak the role-0 key, so that was not done.
2. **The pools are random, not GSC-pruned.**
   - The handoff's 1,784- and 5,668-tuple pools came out of Stage-2 GSC PVQ pruning. Ours are uniform random triples.
   - The "flag-free" filter for pool (b) removed **nothing**. For 100% of random triples (and 100% of near-miss triples), every role-0 HQ frame reaches the TCQ pulses with BER_detect = 0 at hq_lr_dec exit, under some probe tail and in fact under all four.
   - Pool (b) is therefore just a larger random pool (5,668, matching the handoff's larger pool).
   - Pool (c) is an extra stress test that the handoff does not have.
3. **The target role and direction differ.** Our target is role 0 against role 1, which is 20 ms *later*. The handoff ranked role r against role r−1, 20 ms earlier.
4. **The stages are tested in isolation.**
   - Test 1 hides j0..j3 and never uses j4..j10.
   - Test 2 gives the true j0..j3, hides j4..j6, and probes j7..j10 with the four suffixes.
   - Stage 2 (GSC pruning), Stage 4 (tree search) and Stage 5 (gates) were not run.
5. **Stage 1 here uses only decoder validity and the MAD against role 1.** The handoff's GSC ATTACK, harmonic and gain priors were not used, so these groups do not need GSC frames.
6. **The groups are different.** Ours are HQ-music groups with at least 5 "paired cycles", where role 0 and role 1 are both stationary 0xF8. They are not the census's GSC+HQ boundary groups (see `../census`).

## Data and selection (`select_groups.py`)

**Dumps and keys.**
- The seven Nov 25–26 Dream dumps `contrib/kcbsdrm/reference/sf_2026-11-2*.bin` and `contrib/kcbsdrm/keys/*.npz`. The 04:48 and 04:57 hik dumps share `keys_2026-11-25.npz`.
- 4,412 complete groups load, with 0 copy mismatches. 3,517 of them have all 16 `crc_supported`.
- `sf_signon_3205_2026-03-16.bin` (the March transfer split) was **not** used.

**Qualifying groups.** A group qualifies with at least 5 cycles in which the role-0 frame (4c) and the role-1 frame (4c+1) are both mode 0xF8 with plaintext class bit 0 (HQ_NORMAL). The class bit is the MSB of ks[0] and ks[11], both of which are known.
- 979 groups pass this test.
- 3 more fail the label sanity check: under the full role-0 key, a role-0 0xF8 frame does not reach the TCQ pulses with BER = 0. That points to possibly garbled keys.
- **976 qualify.** 812 of them have full-keyed neighbours (counter ±1).
- By capture (qualifying / with keyed neighbours): 04:48 76/56, 04:57 346/304, 12:46 205/181, 22:42 145/123, 05:00 123/87, 06:42 81/61. 10:08 has 0.
- Every paired role-1 envelope is exactly known (env_end ≤ bit 128).

**Study set.** In each capture, I took groups with keyed neighbours in counter order, at least 8 counters apart, then made a seeded draw of 8. That gives 6 × 8 = **48 groups** with 500 paired frames, 5–15 paired cycles per group. Group 43752489 is in the set.

**Garbled-key risk.** All 48 study groups have full-keyed neighbours and pass the label sanity check. A garbled key that still decodes cleanly cannot be excluded. It would make the truth look worse, not better.

## Tool: exact envelope decoder (`envdec.c`, `validate_envdec.py`)

`envdec.c` re-implements the reference HQ_NORMAL 22-band envelope decode exactly:
- `hq_lr_dec.c` `band_energy_dequant`, `small_symbol_dec` and `large_symbol_dec`;
- `hq_env_dec.c` `decode_envelope_indices`;
- `hdecnrm.c` context and resize Huffman;
- `bitstream.c` overrun semantics.

It also returns each band's **bit horizon** h_k: band energy k is a function of frame bits < h_k only. Validation against the probe:
- **24,389/24,389** real frames and **9,996/9,996** random 0xF8 frames are exact in all 22 energies, env_start, env_end and the energy-BER exit. bq0 = 40 and L_qint = 322122547 are taken from `rom_com.c:14222`.
- Horizons were checked by re-randomising every bit at or after h_k (16 draws × 3,000 real and 3,000 random frames): **0 violations in 96,000 band checks**, and 0 for the whole envelope with bits at or after env_end randomised.
- At step boundaries K = 32, 56, 80, 104, the fraction of real band energies already determined is 0.03%, 0.33%, 25.1% and 95.7%.

## Test 1: the envelope beam (`test1_beam.py`)

**Setup.**
- Hidden: role 0 j0..j3 (p0, p3, p6, p9).
- Inputs: role-0 ciphertext, the envelope validity of the role-0 0xF8 frames, and role 1's exact envelope in the same cycle.
- Score: MAD = mean |E_r0(b) − E_r1(b)| over the 22 bands of the paired cycles (handoff 3.2).
- A candidate must leave at least half of the paired role-0 frames HQ_NORMAL; frames it turns transient are not scored.
- The beam expands each kept prefix by 256 values of the next byte. Known bits after step t are [0, 8+24(t+1)).

**Two scorings.**
- **exact**: only band energies with h_k ≤ K. Validity is no determined band outside [-6.7, 45]. Prefixes with nothing determined sort last, in a seeded random order.
- **fill** (handoff-like): every still-unknown masked byte (including j4..j10) is set to each of the four probe patterns 00000000, ffffffff, 55aa55aa and aa55aa55. Full envelopes are decoded. A pattern is valid when no frame hits the energy BER. The score is the minimum MAD over the valid patterns.

**Results (48 groups).**

| scoring, B | survive p0 / p3 / p6 / p9 | truth survives all | truth #1 at the end |
|---|---|---|---|
| fill, 64 | 46 / 42 / 42 / 42 | 42/48 (87.5%, CI 75–95%) | 34/48 (70.8%, CI 56–83%) |
| fill, 256 | 46 / 44 / 44 / 44 | 44/48 (91.7%) | 36/48 (75.0%) |
| exact, 64 | 8 / 1 / 0 / 0 | 0/48 | 0/48 |
| exact, 256 | 48 / 6 / 5 / 5 | 5/48 | 5/48 |

How the fill beam behaves at each step:
- **p0.** The fill-validity rule leaves only 17–68 of 256 candidates (median 45), so B = 64 keeps nearly all of them.
- **p3.** This is where the ranking matters, and where the 4 rank losses happen.
- **p6 and p9.** No losses.

**Sibling ranks** fix the true earlier bytes and rank the true next byte among 256. Fill scoring puts it #1 in 15, 44, 47 and 40 of 48 groups for p0, p3, p6 and p9. Exact scoring puts it #1 in 1, 29 (all tied), 8 and 35.

**Exhaustive pairs (exact scoring, K = 104, 65,536 candidates each):**
- (p6, p9) with the true (p0, p3): #1 in 35/48. The other ranks are 2 ×6, 3 ×2, 4 ×2, 5, 48 and 90.
- (p0, p3) with the true (p6, p9): #1 in 48/48, with margin to the best wrong prefix 0.197–1.58.
- No wrong candidate produced an envelope identical to the truth's.

**MAD values.** The true MAD has median 0.87 (range 0.668–1.307), and none is above the handoff's 1.5 threshold. The handoff's 0.6–0.9 "typical" range holds for most groups, but 10 of 48 are above 1.0.

## Test 2: invariant-bin pre-ranking (`test2_invariant.py`)

**Setup.**
- Candidate side: role-0 paired frames with the true j0..j3, candidate (j4, j5, j6), and j7..j10 set to the four probe suffixes. inv = Q0==Q1==Q2==Q3, as in `pulse.invariant_bins`.
- Reference side: role-1 frames of the same cycles, with mask j0..j4 from the text and j5..j10 set to the 4 suffixes, cycled. ref = smooth3(|Q0_ref| · inv_ref).
- Metrics, per frame and then averaged (handoff 3.4):
  - avg4 = mean_k cos(smooth3|Q_k|, ref);
  - inv4 = cos(ref, smooth3(|Q0|·inv));
  - inv_both = cos(ref·m, smooth3|Q0|·m), with m = smooth3(inv) > 0;
  - hit = Σ ref_norm·s / (Σ s + 1e-12), with s = smooth3(|Q0|·inv). ref_norm = ref / max(ref) is **our reading**; the handoff does not define it.
- Ranking: each metric is z-scored over the pool (ddof = 1), the z-scores are summed, and the highest sum is rank 1.
- Decoding: probe LIGHT (full hq_lr_dec, reset context), with 2 probe processes.

**Negative control.** The same candidate decodes are scored against the role-1 reference of a full-keyed group of the same capture at least 50 groups away, on the same cycles. All 48 controls covered every paired cycle.

**Results.** The headline table is at the top; per-group results are in `results/tables.md`.
- Pool (a) rank histogram: #1: 11; 2–16: 9; 17–32: 4; 33–100: 6; 101–500: 11; >500: 7. The control histogram for the same bins is 0, 2, 1, 4, 10 and 31.
- Mean rank percentile: 0.094 for the truth against 0.465 in the control.
- By rank of the truth in pool (a), inv_both (median 14.5) and avg4 (median 19) separate best. inv4 (median 66) and hit (median 57) are weaker.
- **Ranks of the truth in pool (a), by capture:**
  - 04:48: [24, 165, 256, 555, 572, 722, 1009, 1066]
  - 04:57: [1, 1, 1, 1, 7, 23, 34, 168]
  - 12:46: [1, 3, 15, 47, 185, 285, 355, 1225]
  - 22:42: [1, 1, 1, 15, 33, 53, 414, 876]
  - 05:00: [1, 1, 2, 3, 32, 33, 34, 351]
  - 06:42: [1, 3, 5, 9, 19, 108, 133, 260]
- **Some music similarity survives a 60 s shift.** The control top-16 rate is 2/48 against an expected 0.4, with ranks 11 and 14.

## Caveats and what was not done

- **The partial reference is forced by the labels.** No real group has independently verified role 1–3 keys. The claimed key for 43752489 is unverified and was not used.
- **LIGHT decoding is from reset context.** SPT history is ignored; it was seen in 1 of 1,544 role-0 HQ frames (`../probe` README).
- **The invariant rule is the handoff's 4-suffix heuristic.** The probe agent showed it is not exact. The exact `determined_bins` variant was not run here.
- **Transient handling is simplified.** Frames that a candidate turns HQ_TRANSIENT are neither decoded nor checked in Test 1.
- **Stages 2, 4 and 5 and the GSC priors of Stage 1 were not tested.**
- **CPU use.** Test 1 ran in 1 process for 508 s. Test 2 ran with 2 probe processes for 1,430 s (about 30 s per group for 7,669 triples × 4 tails).

## Commands

```bash
cd work/handoff-check/role0-labelled
gcc -O2 -std=gnu99 -fPIC -shared -Wall -o libenvdec.so envdec.c   # gcc 13.3.0
python3 validate_envdec.py      # -> results/validate_envdec.json (21 s)
python3 select_groups.py        # -> results/selection.json, qualifying.csv, select_groups.log
python3 test1_beam.py --beam 64 256        # -> results/test1_beam.json, .log (508 s, 1 process)
python3 test2_invariant.py --procs 2       # -> results/test2_invariant.json, .log (1430 s)
python3 summarize.py            # -> results/summary.json, results/tables.md
```

Repository HEAD `530daa7c874f91320da27244b847d2905e86d1bc`. Nothing was committed. No tracked file was modified. No sealed data was used: no benchmark tasks, no syn-test sources, no transfer split or March data, no TEST truth.

## Inputs (SHA-256)

| file | SHA-256 |
|---|---|
| contrib/kcbsdrm/reference/sf_2026-11-25_0448KST_3205_hik.bin | 5d1630fdeb585b343f1d7e6a7134741f39deef3f96ebc714777c348390740be0 |
| contrib/kcbsdrm/reference/sf_2026-11-25_0457KST_3205_hik.bin | c0ff7cfb023c45e065ec3745d90a3accac35aa873f1fa5244906409da36a811e |
| contrib/kcbsdrm/keys/keys_2026-11-25.npz | 4f09ba2ddf55c9b03a39a5f634bcbbf2d415fcf257e2fcb350724fad38afece8 |
| contrib/kcbsdrm/reference/sf_2026-11-25_1246KST_6140_merged.bin | d25689296e129309890bd6e19518a30a5b3d25599d903c0470d9a38862ebd321 |
| contrib/kcbsdrm/keys/keys_2026-11-25_1246KST_merged.npz | 719f10b1570a56b4b32f588adade78e0be32d204e17eeea6ecec0e7f29d6cbe6 |
| contrib/kcbsdrm/reference/sf_2026-11-25_2242KST_3205_hl5ntr.bin | 983cee212789269f9634328d10bd91e2ebe51ae7a27904ce74f4552b75cb0682 |
| contrib/kcbsdrm/keys/keys_2026-11-25_2242KST_3205_hl5ntr.npz | 3e17c8488351081f0d3e456d8050047e6da2f0d4c32fa729cde5febce02f9f3e |
| contrib/kcbsdrm/reference/sf_2026-11-26_0500KST_3205_hl5ntr.bin | 4eaa8c8e2119dd817cad676273f5b5c2eb1a66067c4447b550c85f6a248ca6a0 |
| contrib/kcbsdrm/keys/keys_2026-11-26_0500KST_3205_hl5ntr.npz | f1d9407e5865696ccd1cc31b6259d6021ab42026e2bf32ed5ebc416018e59da8 |
| contrib/kcbsdrm/reference/sf_2026-11-26_0642KST_merged.bin | c037c2723e887808cb2167bff876b44869035c47d939123d221858a6acc9cc7a |
| contrib/kcbsdrm/keys/keys_2026-11-26_0642KST_merged.npz | 1b137eefcedd87fc3ce21abfaf985db8c291a0d7cafd6e9bf97cf19a9af59052 |
| contrib/kcbsdrm/reference/sf_2026-11-26_1008KST_merged.bin | 203db4bc7a892b499f9dc3f45840b0a62174a900fa42d4aeded6307667871e56 |
| contrib/kcbsdrm/keys/keys_2026-11-26_1008KST_merged.npz | 1720a49b23a09e5e9617899fbc569859fd78cdf48a087702f8acad7a3b86c440 |
| work/handoff-check/probe/hq_pulse_probe | 48156c743a25fa1af09fcc7f3f7e8b76f4bda0bf0dd3443c05a7ba3987265979 |
| work/handoff-check/probe/pulse.py | 87e46c279be305f82ed406c9e9b60cff64282b78aefcf60f03aadf5662b4ac65 |
| scripts/evs_candidates.py | 1a9d83e747a531c13a23121de23aa5a524ecdcf20e447f42bad574b32a0c6e1d |
| contrib/kcbsdrm/scripts/pair_analyze.py | e5fcefdd72f71bad4e3e17300ca35f564dbc4ae0de4221045dca1620bd7dcb1e |
| envdec.c | 8c50a8529a675d5c5db836c12c4b62857a43b22bf50a0e845c5eede8abf88d02 |

The SHA-256 of this directory's scripts, as run, are in `results/script_sha256.txt`.

## What to do next

1. **Measure Stage 3 with a full reference on labelled synthetic music.** Encode music with the stock EVS_cod, or use the allowed syn-dev "eval"/"prior" pools via `examples/nov30/common/prepare_streams.py`. Apply random masks and rerun `test2_invariant.py`'s scoring with a fully known adjacent role. This is the only way to test the handoff's "#1" claim under its own conditions.
2. **Replace the 4-suffix rule with the exact `determined_bins` on pulses_raw**, on both sides, and compare with this run.
3. **Stage 1:**
   - treat fill-validity as a soft penalty, not a hard prune (2 of 6 losses);
   - use B ≥ 256;
   - for frames with env_end > 104, score only bands with h_k ≤ 104, or carry p12 into Stage 1.
4. **Do not limit Stage 4 to the top 16–32 Stage-3 prefixes on this evidence.** With a partial reference that captures the truth in only 31–50% of groups.
