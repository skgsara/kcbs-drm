# Synthetic labelled test of the handoff's late-byte stages (Stage 3 pre-ranking, Stage 4 false-positive load)

Study directory: `work/handoff-check/synthetic/` (untracked scratch; nothing committed, no tracked file edited).
Date 2026-11-30, repo HEAD `530daa7c`. All numbers below come from the JSON files in `results/`.

## Bottom line

1. **Flags do not constrain the late bytes of 0xF8 frames.** No BER site exists in `tcq_core_LR_dec`, the
   fine-gain decoder or the LR BWE. All 65,536 enumerated (p24,p27), (p27,p30) and (p24,p30) candidates
   were flag-free on every 0xF8 frame in all 50 enumerations. A random 2,000 of each also decoded the full
   60-frame group with bfi_out = 0 and BER_detect = 0.
2. **The only exact late-byte constraint is the TCQ arithmetic coder's canonical termination plus its zero
   padding.** This is the decoder-side equivalent of the handoff's gate 1, the "probe-layout" bit-exact
   re-encode. I implemented it with one extra read-only probe hook:
   - It is exact on genuine data: **9,614 / 9,614** stock-encoder LR-MDCT frames pass, as do **1,544 / 1,544** broadcast role-0 frames.
   - A frame with random p21..p30 passes **19.0 %** of the time.
   - A wrong (p24,p27) with the true p30 passes **39.7 %** per frame. This matches the handoff's "about 25 % per frame".
3. **Stage 3 (invariant-bin pre-ranking of (p12,p15,p18)) works on labelled data.** Over 80 group/role cases
   (40 role 2, 40 role 3; truth plus 2,000 random triples), truth ranked top-1 in **52/80**, top-16 in
   **72/80** and top-32 in **73/80**. The median rank is 1; 7/80 cases ranked worse than 32, 4 of them worse than 200.
   - Decoy control: a random non-truth candidate ranked the same way was top-32 in **0/80** cases (median rank 970).
   - Shuffled-reference control: with role r-1 frames taken from another group, truth was top-32 in 8/80.
4. **Stage 4: the hard constraints do NOT make the late bytes unique when the role has fewer than about 12 LR frames.**
   Measured with the true prefix (p0..p21):
   - Role 3, p30 clear: false (p24,p27) masks surviving the hard gates fall by a factor of about 0.48 per LR frame.
     The fit gives about 460 at 5 frames, 24 at 9 frames, 11 at 10 frames, 2 at 12 frames and 0 at 13–15 frames;
     the observed values were 23 and 33 at 9 frames and 0 in all five 13–15-frame cases.
   - Role 1/2, (p24,p27,p30) searched: the estimated false classes per prefix are 4 and 256 at 9–10 LR frames,
     259–1,287 at 7–8 frames, and 777–27,761 at 5–6 frames.
   - Further checks barely help. The exact full-group decode (bfi/BER/clip at 48 kHz) removed only 11 of 7,270
     survivors, all of them by clipping.
   - No wrong candidate was pulse-identical to truth, apart from the p30 bits after the TCQ block end (the
     handoff's equivalence classes).
5. **The MDCT-continuity score ranks truth first among the hard-gate survivors.** This held in **23/24**
   (mode A), **8/8** (mode B) and **8/8** (mode C) cases that had survivors, but by small margins: median cosine
   gaps of 0.031, 0.017 and 0.049, with one negative gap of -0.011 at rank 2/786. Without the hard gate, truth was
   top-1 among all 65,536 candidates in only 18/30 (A), 1/10 (B) and 1/10 (C) cases. **The final decision in the
   handoff's pipeline is therefore statistical (gate 6), not a hard uniqueness proof.**
6. **TCQ block end ("end").** For stationary 0xF8 frames of the stock encodes, end = 254 in **99.0 %**, 255 in
   **0.51 %** and >= 256 in **0.49 %** (8,761 frames); it was never below 254. For broadcast role-0 frames the
   split is 97.8 % / 1.06 % / 1.12 % (1,512 frames).
7. **Side check on real data:** the handoff's claimed key for group 43752489 passes the canonical-termination
   constraint on **37/37** LR frames of all four roles. With random (p24,p27) in roles 1–3, 0/200 draws per role
   passed all of that role's frames. This is consistent with the claim but does not prove it unique (see item 4).

## Commands (in order)

```
python3 examples/nov30/common/prepare_streams.py work/phase1/streams          # downloads OK (no fallback needed)
python3 work/handoff-check/synthetic/probe_term/build_term.py --jobs 2          # probe + 1 read-only hook
python3 work/handoff-check/synthetic/control_termination.py                     # positive/negative controls
python3 work/handoff-check/synthetic/select_groups.py                           # groups + random masks
python3 work/handoff-check/synthetic/stage3.py --per-role 40 --random 2000      # ~15 min, 2 workers
python3 work/handoff-check/synthetic/stage4.py --per-role 15 --mode A           # (p24,p27), ~25 min
python3 work/handoff-check/synthetic/stage4.py --per-role 10 --mode B --roles 2 # (p27,p30)
python3 work/handoff-check/synthetic/stage4.py --per-role 10 --mode C --roles 2 # (p24,p30)
python3 work/handoff-check/synthetic/stage4.py --per-role 15 --mode A --ids 83,206 --tag _flagcheck
python3 work/handoff-check/synthetic/real_claim_check.py                        # side check, 1 group
python3 work/handoff-check/synthetic/analyze.py                                 # -> results/summary.json
```

Every heavy step used at most 2 worker processes: ProbePool(2), or CandidateDecoder(jobs=2), never both at once.

## Inputs (SHA-256)

| input | SHA-256 |
|---|---|
| `examples/nov30/common/prepare_streams.py` | `229e675d32644e0796ab63935ca4a635580a46f53c72bc1ab35143f827412f89` |
| `work/phase1/streams/receipt.json` (16 sources: syn-dev eval pool + prior pool; per-npz hashes inside) | `8d7300786b053e28bc3b2ed289d0053916ce4927587ff347269bc6cd5837c7cc` |
| music npz used (10): hashes in `results/groups.json` → `summary.inputs_sha256` | — |
| `work/handoff-check/probe/hq_pulse_probe` (original probe, used for the equality check) | `48156c743a25fa1af09fcc7f3f7e8b76f4bda0bf0dd3443c05a7ba3987265979` |
| `work/handoff-check/synthetic/probe_term/hq_pulse_probe_term` (this study) | `1a7563c8b809cfba3f36202146d3a73d619cb820dcf797929e92934bf42f0864` |
| `probe_term/term.diff` (reference → patched copies: probe hooks + 1 new hook) | `9104028961bd13f763fa9ed86377ea9fc6c8f1e9525318bbb237ec89c8f315b3` |
| `work/evs_candidate/evs_candidate_decoder` (full-group flag checks) | `085cae3062658f97409829ae0384b322e8747f3c2f482b14fd7a28683b2a7a6e` |
| `results/groups.npz` (clear/masked groups, masks, true contexts) | `75150129ffd0d912bc9443f69814ac9662c7c78fc4df34ea9af3bb72805d4806` |
| `work/handoff-check/HANDOFF_received.md` | `7a0a76fc4bd03f240d413be0c10137ec67a0fb2ef8a33d85db6cb9882b15b32a` |

Results (SHA-256 at the time of writing): `stage3.json` c55ba5ee…, `stage4_A.json` 8ced06ef…, `stage4_B.json`
137cd2ba…, `stage4_C.json` e91899ff…, `control_termination.json` 0881d6d8…, `real_claim_check.json` 7a1fb6c4…,
`summary.json` ca2b6dad….

No sealed data was used. I did not run `build_mask_benchmark.py` tasks, and I did not read the syn-test
sources, the transfer split or benchmark TEST truth. `prepare_streams.py` imports the benchmark module only
for its syn-dev source list.

## Method

**Audio and groups.** `prepare_streams.py` downloaded every pinned source. Each source was encoded with
stock EVS_cod at 13.2 kbps SWB, exactly as the benchmark does, so the fallback to the radio mp3s was not
needed. Ten music sources were used: the nov27 programme, Wangjaesan seashore, librosa Vibe Ace / Brahms /
Fishin', and five Wangjaesan "prior" tracks.

Each stream was tiled into 60-frame groups with stride 60, and every frame was decoded with LIGHT chain
(equal to STREAM). For target role r in {2, 3}, a *scored* cycle c satisfies two conditions:
- frame 4c+r is a stationary 0xF8 LR-MDCT frame (kind 1, not transient);
- its same-cycle role r-1 frame is LR-MDCT and not transient.

Each group/role with at least 5 scored cycles was kept: 212 cases (105 role 2, 107 role 3). Every kept group
got a random 43-byte mask with mask[3,10] = 0, and all candidates are formed by XOR with candidate masks. The
previous role is an **oracle** reference, as in the handoff, where it had been recovered. Every candidate
frame is decoded with the **true** in-stream LIGHT context. That context is exact because the frame's
predecessor (role r-1) is known.

**Canonical TCQ termination (new, `common.canonical_termination`).** The facts it rests on:
- The TCQ encoder (`lib_enc/tcq_core_enc.c`) zero-fills its buffer, arithmetic-codes every symbol, then
  calls `ar_encoder_done` (bits_to_follow++, emit b = [low >= AR_FIRST], then the pending complements), and
  pushes exactly bit_budget bits.
- The decoder mirrors every E1/E2/E3 rescaling.

So an encoder-produced frame must leave the decoder register, after `LoadTCQdata` and before
`ar_decoder_done`, at `value == b<<15 | (!b)<<14` with zero padding, and the never-loaded TCQ bits must be
zero. Register bits at positions >= the block end read as 0. The probe variant adds one hook,
`probe_tcq_term`, which copies `value` and `[low >= AR_FIRST]` into the record's unused `pad0` and flags
bits 64 and 128.

The variant is otherwise **identical** to the original probe: every record field matched on the 864 LR
frames of the nov27 encode. Controls are in `results/control_termination.json`:
- 9,614 / 9,614 LR frames of all 16 encodes pass, covering f8, f9 and fa modes and speech and music.
- 1,544 / 1,544 broadcast role-0 LR frames under CRC-supported keys pass.
- Random j7..j10 on 8,761 genuine stationary F8 frames pass 19.0 % of the time; random j10 alone, 18.9 %.

**Stage 3** (`stage3.py`, handoff section 3.4):
- **Setup:** true j0..j3. Unknown j7..j10 (role 3: j7..j9) are set to the four probe suffixes 00000000,
  ffffffff, 55aa55aa, aa55aa55.
- **Metrics:** avg4, inv4, inv_both and hit, as in the handoff, each averaged over the scored frames. For
  `hit`, the reference is max-normalised; the handoff leaves ref_norm undefined.
- **Score:** z_sum is the sum of the four z-scores over the pool.
- **Pools:** (a) truth plus 2,000 distinct random triples. (b) truth plus the random triples that are
  flag-free: for at least one probe suffix, the full 60-frame group decodes exactly with bfi_out = 0 and
  BER = 0 on every frame (8 kHz, other roles true).
- **Controls:** decoy rank; shuffled reference (role r-1 frames from another selected group).

**Stage 4** (`stage4.py`): an exhaustive 65,536-candidate enumeration of two late bytes, with everything else
true. Every LR-MDCT frame of the role is decoded for every candidate.
- **Mode A**, (j8, j9) = (p24, p27): 2 of the handoff's 3 Stage-4 bytes, and the exact role-3 search space
  (p30 is clear). It was chosen over (j7, j8) because p21 belongs to the handoff's Stage-2/3 prefix, not
  Stage 4. Throughput (about 17k frames/s with 2 processes, about 30–80 s per case) allowed 30 cases.
- **Mode B**, (j9, j10) = (p27, p30), and **mode C**, (j8, j10) = (p24, p30): role 2, 10 cases each. These put
  the termination byte p30 under enumeration, as in the handoff's role-1/2 search.
- **Recorded per candidate and frame:** flag_ok (kind 1 and BER = 0 at hq_lr_dec exit), canonical
  termination, pulse identity with truth, and the MDCT smooth3 cosine to the true role r-1 frame on scored
  frames.
- **Follow-up checks:**
  - Survivors of the termination test on all of the role's LR frames get an exact full-group re-check at
    48 kHz (bfi/BER/clip on all 60 frames).
  - 2,000 random candidates get a full-group flag check at 8 kHz.
- **Equivalence classes:** candidates pulse-identical to truth on all LR frames are counted as truth's class.
  These are the p30 bits after the TCQ block end (the handoff's e0..e3). Classes of false survivors merge
  values that differ only in bits after the smallest block end.

## Results

### Stage 3: rank of the true (j4,j5,j6) (`results/stage3.json`)

| pool | role | n | top-1 | top-16 | top-32 | median | >200 |
|---|---|---|---|---|---|---|---|
| (a) truth + 2000 random | 2 | 40 | 25 | 35 | 35 | 1 | 3 |
| (a) | 3 | 40 | 27 | 37 | 38 | 1 | 1 |
| (a) | all | 80 | **52** | **72** | **73** | 1 | 4 |
| (b) truth + flag-free random | all | 80 | 53 | 72 | 73 | 1 | 4 |
| control: decoy (random non-truth) | all | 80 | 0 | 0 | 0 | 970 | 69 |
| control: shuffled reference | all | 80 | 3 | 7 | 8 | 471 | 60 |

- **Pool (b) is almost the same as pool (a).** It was smaller than 2,001 in only 10/80 cases (minimum 546),
  and truth passed the flag filter in 80/80 cases.
- **z_sum of the truth:** median +12.0, 10th percentile +7.2.
- **Ranking by a single metric (top-1 / top-32 of 80):**

  | metric | top-1 | top-32 |
  |---|---|---|
  | avg4 | 30 | 56 |
  | inv4 | 27 | 56 |
  | inv_both | 42 | 67 |
  | hit | 39 | 64 |

  The z-sum beats every single metric.
- **By source:** the failures (rank > 32) come from librosa Brahms (string orchestra, 4/10 cases), Vibe Ace
  (2/6) and Fishin' (1/5). nov27, the seashore track and the five WJS tracks were top-32 in 59/59 cases.
- **Number of scored frames:** this mattered little; top-32 in 23/27 cases with 5 frames and 17/19 with 9–15.

### Stage 4: false-positive load (`results/stage4_{A,B,C}.json`, `summary.json`)

| | mode A (p24,p27), p30 true | mode B (p27,p30) | mode C (p24,p30) |
|---|---|---|---|
| cases | 30 (15 role 2, 15 role 3) | 10 (role 2) | 10 (role 2) |
| truth passes all hard checks | 30/30 | 10/10 | 10/10 |
| flag-free on all F8 frames | 65,536/65,536 in every case | same | same |
| random 2000, full-group flag-free | 2000/2000 in every case | same | same |
| per-frame termination pass rate (wrong) | mean 0.397 (p10 0.33, p90 0.47) | 0.184 | 0.184 |
| joint survivors, observed / independence | 7,270 / 7,152 (independent) | 1,036 / 55 (strongly correlated: shared p30; incl. up to 3 truth-equivalent tail variants per case) | 965 / 55 (same) |
| wrong pulse-identical to truth | 0 | 87 (all p30-tail variants) | 87 |
| truth equivalence class | 1 | 4 (all ends 254), 1 if a frame has end >= 256 | same |
| survivors removed by full-group 48 kHz decode | 11 of 7,270 (clip_count only) | 0 | 0 |

**Distinct false survivors per case, by number of LR frames.** In mode A these are role-3-exact (p30 clear).
In modes B and C they are classes per 2^16.

| LR frames | mode A distinct false | mode B classes | mode C classes |
|---|---|---|---|
| 5 | 318, 412, 464, 495, 680, 785, 839, 914, 1249 | 113, 78, 9 | 108, 80, 3 |
| 6 | 278, 327 | 37 | 35 |
| 7 | 60, 81, 84, 100 | 7, 5 | 5, 3 |
| 8 | 18, 22, 65 | 3 | 1 |
| 9 | 10, 23, 33 | 4 | 0 |
| 10 | 4, 7 | 0 | 1 |
| 11 | 2 | – | – |
| 13, 15 | 0 (6 cases) | 0 (15 frames) | 0 |

Mode A log-linear fit: false survivors fall by a factor of 0.479 per LR frame. Predicted values: 458 at 5
frames, 105 at 7, 24 at 9, 11 at 10, 2 at 12.

**Item 5: MDCT continuity on the survivors** (the handoff's gate-6 statistic: mean smooth3 cosine to the true
same-cycle role r-1 frame).

| | A | B | C |
|---|---|---|---|
| cases with other survivors | 24 | 8 | 8 |
| truth rank 1 among survivors | **23** (the other: 2/786) | **8** | **8** |
| margin truth - best other (cos), median [min, max] | 0.031 [-0.011, 0.116] | 0.017 [0.012, 0.034] | 0.049 [0.031, 0.127] |
| truth rank 1 among ALL 65,536 (no hard gate) | 18/30 | 1/10 | 1/10 |

### Extrapolation to the handoff's own Stage-4 search

The handoff's target group 43752489 has these LR frames:
- Role 2: 9 F8 frames (block ends 254, except one at 255).
- Role 3: 9 F8 frames with constraining TCQ blocks (block end 254, 255, or 260 for the transient frame),
  plus one FA frame whose TCQ block ends at 189, before p24, so it adds no constraint on p24/p27.

My assumptions:
- (i) Per-frame behaviour as measured here, with the true prefix.
- (ii) Mode A is the exact role-3 space per prefix.
- (iii) For roles 1/2, a wrong p24 behaves like a wrong p27 when p30 is free. Mode C vs mode B supports this:
  the class counts agree case by case (for example 35 vs 37, 108 vs 113, 1 vs 0). The estimate is therefore
  256 × classes_C + classes_B.
- (iv) Wrong-prefix completions (other Stage-3 candidates) survive at a similar rate. This was **not tested**.

Expected false full-role masks that pass every hard check (flags, termination/re-encode, full-group BER,
clipping), **per searched prefix**:

| role | estimate per prefix | basis |
|---|---|---|
| Role 3 (9 constraining frames) | about 24 | fit; observed 23 and 33 in the two role-3 cases with 9 LR frames |
| Role 2 (9 frames) | about 4 to 256 classes | observed at 9–10 LR frames: 4, 256 |

Searching the handoff's top-16 to top-32 prefixes multiplies these by up to 16–32 under assumption (iv). So
tens to thousands of false masks must be resolved by the statistical gate. In this test the MDCT-continuity
gate resolved the correct-prefix impostors in 39/40 cases, with cosine margins of only about 0.01–0.05.
Gates 2 (encoder spectral replay) and 5 (TS 26.442 vs 26.443 agreement) were not implemented here. Gate 5
cannot separate two valid bitstreams in principle, since both decoders decode any valid stream.

### Side check on real data (`results/real_claim_check.json`)

| | roles 0 / 1 / 2 / 3 |
|---|---|
| Claimed key: LR frames passing canonical termination | 9/9, 9/9, 9/9, 10/10 |
| Random (p24,p27) in roles 1–3: draws passing all of that role's frames | 0/200 each (per-frame 0.30–0.52; the role-3 FA frame passes 1.00, as expected) |

## Limits and what was skipped

- **The groups are idealised.** They are contiguous stock-encoder streams with arbitrary group boundaries, and
  they contain far fewer GSC/ACELP role frames than the broadcast. An oracle supplies the previous role and the
  true prefix (j0..j3 in Stage 3, j0..j7 in Stage 4).
- **The Stage-2 GSC prefix pruning was not tested.** The Stage-3 pools are random or flag-free random triples,
  not GSC survivors. Pool (b) is my own operational definition of "flag-free".
- **Only 2 of the 3 Stage-4 bytes were enumerated per run.** The 3-byte role-2 count is extrapolated from
  modes B and C. Completions of wrong prefixes were not enumerated, so their survival rate and MDCT scores are
  untested.
- **Gate 1 is implemented as an exact decoder-side test,** not as an encoder re-encode. It was validated on
  11,158 genuine frames. Gates 2 and 5 were not implemented.
- **Some full-group checks used 8 kHz output.** Flags for the random 2,000 were checked at 8 kHz; the
  survivors were checked at 48 kHz, including clipping.
- **Mode A was not rerun after the code change.** Its rows were written before class-aware ranking and
  per-case npz saving were added to `stage4.py`. Mode A has no pulse-identical candidates and every class has
  size 1, so its ranks are unaffected, but it has no per-case npz files. Modes B and C and the flag check were
  produced by the final script.
- `hit` uses ref_norm = ref / max(ref), which is my choice. The z-baselines are pool-based, not the handoff's
  (unspecified) baseline.
