# hq-beam: build and P0 validation (2026-12-04)

This is the build record for the study planned in [PLAN.md](PLAN.md) (commit `03ac03d`). It covers the candidate
generation (the j0..j3 beam), the envelope score, the pointer-at-264 gate (G264), and the P0 checks of PLAN 4.2 and
4.6.

**Status.** Built and validated. Nothing past P0 was run: no Q1 arm and no Q2. The timing pilot is the only beam
run. Nothing is decided here, since commit/abstain, the thresholds and the labels belong to the analysis.

**Data.** Development data only: `work/devsets/dev0448.npz`, `dev1246.npz` and the nine `work/h3/syn` streams. Nothing
under `contrib/` was touched, and no capture recording or session E / November 27–28 data was read. `work/h3` was
read and run but never modified.

## Files

Code is in `examples/dec04/hq-beam/`; outputs are in `work/hq-beam/` (not committed).

| file | role |
|---|---|
| `envbeam.c` | incremental envelope parser, score, beam (`eb_beam`), and the Q2 helper `eb_emax` (max over all 65,536 (j2,j3) for a fixed (j0,j1)) |
| `eb.py` | ctypes wrapper; also wraps the private `envdec.c` copy (the P0 reference) |
| `build_lib.py` | builds `libenvbeam.so` and `libenvdec.so` (`gcc -O2`), writes `build-lib.json` |
| `build_gate.py` | copies `work/h3/src` to `work/hq-beam/src-gate`, patches the copy, links `EVS_dec_gate`, writes `build-gate.json` and `gate.patch` |
| `gate.py` | priming stream, batch gate runs, H3 cross-check |
| `data.py` | hidden-role frames, truth, anchors, N1 anchors, N3 masks, calibration words; writes `data-{dev,syn}.pkl` and `data-summary.json` |
| `fit.py` | the out-of-fold score model (σ_L,b, σ_bg,b, header LLRs) |
| `beam.py` | the Q1 arms (main / n1 / n2 / n3); per-role JSON lines in `work/hq-beam/runs/` |
| `validate.py` | P0: `parser`, `gate`, `h3check`, `beamcheck`; writes `work/hq-beam/p0-*.json` |
| `heavy.py` | runs one heavy job at a time: `flock` on `heavy.lock`, `nice -n 19`, CPU appended to `cpu.jsonl`, refuses to start at 4.0 CPU-h |

**Versions.** The WIP snapshot commit `21e9a7d` holds earlier versions of `data.py`, `gate.py` and `validate.py`, and no `beam.py` or `fit.py`. Every result below comes from the working-tree files, whose hashes are given in the next section. Nothing here has been committed since that snapshot.

`analyse.py` and `q2.py` (PLAN 9) are **not written**. They are left for the measurement stage; see the last section.

## Hashes (SHA-256)

| object | SHA-256 |
|---|---|
| `beam.py` | `69fde4f1741fc61a…` |
| `fit.py` | `6869615678fc1d9d…` |
| `data.py` | `a40b55693690d13b…` |
| `gate.py` | `430cd4be1c3e010e…` |
| `validate.py` | `96a5562161f32477…` |
| `eb.py` | `6d55e3474f8497ab…` |
| `build_gate.py` | `7c6ae32b1e7c69e1…` |
| `build_lib.py` | `724686607f810fbc…` |
| `heavy.py` | `a18902bb9374765b…` |
| `envbeam.c` | `2b4fb356352a01b64c7e6cf522ab5ac833cac430c04a8b62c757afa83328da39` |
| `work/hq-beam/libenvbeam.so` | `4fac39e1d03b6754bc62df0e06bc518b3c8dada9e34efaf784be84ec2d219080` |
| `envdec.c` (nov30, read-only source) | `8c50a8529a675d5c5db836c12c4b62857a43b22bf50a0e845c5eede8abf88d02` |
| `work/hq-beam/libenvdec.so` | `480c1f0635c941f079ab7e85d1bb8d79c9e0624e1e60b403a673450ef07cf4c8` |
| `work/hq-beam/EVS_dec_gate` | `d52c6e85fa10ac5672652c3e4436a1c2835f5dbc845741dffd7581e43d10d7c7` |
| `work/hq-beam/gate.patch` (diff against `work/h3/src`) | `610982b1aa7491f34c69a8884bf600bc961154239e8590ddd74cc88945d78fb0` |
| `work/h3/EVS_dec_h3` (unchanged, run read-only) | `7e0d5459f6c0da8a9d7bbfb7ded94bef47c2fbda6dfa68ad255c88ae396c594a` |
| gate priming stream `work/hq-beam/gate-tmp/prime.192` (brahms slots 0–224, slot 224 lost) | `3561fd1ce5fe402c696687543e7cdaa817bdb4d59a84ee66a49df7ed1ec19d5c` |
| `work/hq-beam/data-dev.pkl` | `553d712a3111ea2550280ee1788cf49427f2b5bd397ce7b514acc02c7e80f493` |
| `work/hq-beam/data-syn.pkl` | `cf67e5bb0a062e189a84c04e3b2e8a06f7757bb5ca9a43df2dcfd3d4db4adc26` |

**How the gate was built.** The gate binary reuses 230 of the H3 build's `-O0` objects; their H3 cache keys match
because the headers are unchanged. Only `h3_hook.c` and `hq_lr_dec.c` were compiled. `beam.py` records the library
and gate hashes in every run's `.meta.json`, and `gate.py` refuses to run a gate binary whose hash does not match
`build-gate.json`.

## What was built

### Parser (`envbeam.c`)

**Source.** It re-implements the 13.2 kb/s SWB HQ class read and envelope decode for 0xF8/0xF9 words:
- taken from `envdec.c`, and extended to the TRANSIENT path (32 bands, `hdecnrm_tran`, no LSBs, `L_qint` 1610612736,
  bq0 = 8, energies reordered by `reverse_transient_frame_energies`) and to HARMONIC words;
- cmode 0 is covered, including the outlier orderings and the shift mode;
- BER behaviour is the decoder's: a read past bit 264 returns 0 and does not advance.

**Known-bit mask.** Every read checks a 264-bit mask of known bits.
- A fixed-width read, or a whole Huffman or unary code, that touches an unknown bit stops the parse at the start of
  that read.
- The parse is resumable: a state is 160 bytes, and assigning another key byte continues the parse from where it
  stopped.
- Raw low parts (the 22 cmode-1 LSBs, and the shift-mode fields) are read where they are known and stay pending
  where they are not. A band whose cumulative sum holds a pending low part is a nuisance band; otherwise the band is
  final.

### Score

PLAN 4.3, with the readings listed under "Build decisions" below.

**Frame score.** It is the sum of:
- the header LLR;
- for every anchor and every parsed band of a 22-band parse, `|d|(1/σbg' − 1/σL') + log(σbg'/σL')`.

**Hard limits.** The score is −∞ for:
- class 3 on 0xF9;
- a final band outside [−6.7, 45], tested on the float energy exactly as the decoder tests it.

**Model.** σ, the header tables and the fold logic are in `fit.py`. Every model is fitted on the other fold.

### Beam (`eb_beam`)

**Stages.**

| stage | assigned | known bits | parse | candidates | kept |
|---|---|---|---|---|---|
| 0 (internal) | j0 | < 32 | one state per (frame, j0) | 256 | all |
| 1 | j1 | < 56 | resumed from stage 0 | 65,536 exhaustive | 1024 |
| 2 | j2 | < 80 | resumed from the kept states | B1 × 256 | 1024 |
| 3 | j3 | < 104 | resumed from the kept states | B2 × 256 | 64 |

**Ranking.** By S, then by a seeded tie key (splitmix64 of seed ⊕ key ⊕ stage tag). Selection is a bounded heap.

**Truth.** The truth's score at each stage is computed directly, and its rank among all candidates scored at that
stage is counted. Both are logged and never used, except in the N2 arm: there, at stage 3, every candidate whose
final-parse signature equals the truth's on every frame is deleted before the top 64 are kept.

**Signature.** The class, the length of the final band prefix, and the final bq1 values, hashed with FNV-1a.

### Gate (G264)

**Mode 6.** The gate adds side-record mode 6 to the H3 hook.
- At the lost slot 224 of the priming stream, it runs the unchanged `h3_parse()` for every word of a batch file.
- That parse covers class, envelope, p2a and shortening flags, `hq2_bit_alloc`, the TCQ and fine-gain skip by the
  post-allocation budget, and the stock extension. It works on a snapshot of the decoder state, restored after each
  word.
- Each word gets one record: reason, class, `ptr_after_env`, `ptr_after_flags`, budgets before and after allocation,
  `ptr_end`, bands, length, and optionally the dequantised band energies.
- **Pass rule:** the frame passes when its reason is ok and `ptr_end` = 264.

**Candidate words.** They carry the candidate j0..j3. j4..j10 stay ciphertext: as recorded on DEV, plaintext XOR the
random key on SYN.

## P0 results (all on development data)

### Parser (`validate.py parser`, `p0-parser.json`): PASS, 0 mismatches

**(a) DEV 0xF8 words against `envdec.c`.**

| | words | NORMAL | TRANSIENT |
|---|---|---|---|
| role 0 | 8,468 | 8,455 | 13 |
| role 1 | 8,436 | 8,416 | 20 |

- These counts are the same as Stage 0's.
- Class agrees on every word.
- On every NORMAL word, these agree exactly: env_end, cmode, LCmode, MSB end, BER, all 22 float energies (bit-exact),
  and the band horizons. The horizons were checked at X = 16..136: band k is final with bits ≥ X unknown exactly when
  envdec's h[k] ≤ X.

**(b) Random words against `envdec.c`.**
- 10,000 seeded random 0xF8 words (5,029 of them TRANSIENT; 4,964 cmode 0; 2,553 shift mode; 276 BER) plus 10,000
  random NORMAL words: all agree.

**(c) Incremental against one-shot.** Resuming through the masks j0 / j0..1 / j0..2 / j0..3 / j0..4 / all gives the
same output as a one-shot parse with each mask (status, pointers, bq1, nuisance mean and variance, energies), with 0
mismatches. Words checked:
- 16,904 DEV 0xF8 and 262 DEV 0xF9 words;
- 30,000 random 0xF8/0xF9 words.

### Parser against the gate decoder (`validate.py gate`, `p0-gate.json`)

**Words.** Every DEV role-0 and role-1 0xF8/0xF9 word: role 0 with all bits known, role 1 with j0..j4 known.

**Result.** The decoder's own dequantised band energies equal the parser's final bands bit-exactly, and the class and
the pointer after the envelope agree.

| class | role 0 words | role 1 words |
|---|---|---|
| NORMAL | 8,455 | 8,416 |
| TRANSIENT | 13 | 20 |
| HARMONIC | 129 | 133 |

**Consequence:** HARMONIC envelopes are scored (PLAN 4.2 condition met).

### Gate against the H3 binary (`validate.py h3check`, `p0-h3check.json`)

**Stream.** 3,000 dev1246 slots: role 0 good, every other slot lost.

**PCM.**
- With no side file, the gate copy and `EVS_dec_h3` give byte-identical PCM.
- With mode-1 side records on every role-1 slot, the PCM is also byte-identical.

**Log rows.** There were 95 hooked rows of 0xF8/0xF9 words.
- In 93 of them H3 reports ok. On every one of those 93, H3's reason, class, `ptr_after_flags`, budget after
  allocation and `ptr_end` (264) equal the gate's.
- The other 2 are TRANSIENT words. H3 refuses them, and the gate parses them to `ptr_end` 264 with reason ok (see
  "Build decisions", item 1).

### G264 power (PLAN 4.6, P0 measures 1–3)

| | DEV role 1 | SYN roles 2–3 |
|---|---|---|
| truth words (ciphertext j4..j10) passing | 8,569 / 8,569 (100%) | 3,464 / 3,464 (100%) |
| roles whose truth passes on every frame | 950 / 950 | 1,082 / 1,082 |
| random j0..j3 (200 per word, 500 words) passing | 36.4% | 36.1% |
| near misses (one of j0..j3 replaced; 32 per word, 500 words) passing | 83.0% | 83.3% |
| reasons for failure (random + near miss) | range 65,401, class 3 914 | range 64,086, class 3 2,452 |
| failures with reason ok but `ptr_end` ≠ 264 | 0 | 0 |
| truth words whose record changes with the priming state (two other primings) | 0 | 0 |

**Rule.** The truth pass rate is at least 99%, so G264 stays as planned: every searched frame must have reason ok and
`ptr_end` = 264. The j4 fallback is not triggered.

**What the gate catches.** As the plan expected from the source, it rejects only through the band-energy range test
and the class-3 crib. It never rejects through budget or pointer. The parser's own hard limits cover the same two
rules on final bands.
- In the pilot, all 64 finalists of every role passed G264. On beam finalists the gate had no power.
- PLAN 4.2 says no result may call G264 a discriminating gate unless P0 shows it is one. P0 does not show that.

**State dependence.** Two other priming states changed no truth word's record. Whether those primings differ from
the main one in `prev_SWB_peak_pos` was not checked.

### Beam against brute force (`validate.py beamcheck`, `p0-beamcheck.json`): PASS

**Roles.** 6 SYN and 4 DEV roles, with 1–4 frames each.

**Stage 1.** All 65,536 (j0,j1) were scored one-shot with `eb.score`.
- The truth's score equals the beam's tS[0].
- Its rank under (score, seeded tie key) equals the beam's in all 10 roles (ranks 2 to 2,811).

**Q2 helper.** `eb_emax` equals the brute-force maximum over all 65,536 (j2,j3) by one-shot scoring, and it is at
least the truth's stage-3 score.

### Runtime checks (`beam.py --check`, every pilot run)

- For every role, the final candidates' S was recomputed by one-shot scoring and agrees to 1e-9.
- Where the truth was kept, its candidate is envelope-exact with S = tS[2].
- In the N2 pilot, exactly the truth's class was deleted (1 candidate per role), and no envelope-exact candidate
  remains.

## Timing

**Pilot.** The timing pilot used `--pilot 20`, a seeded draw from each set.

| | roles | frames | beam CPU per frame | linear fit | whole run (fit, Python, gate included) |
|---|---|---|---|---|---|
| SYN main | 20 | 75 | 0.145 s | 0.152 s/frame − 0.03 s/role | 12.7 s |
| DEV main | 20 | 194 | 0.159 s | 0.172 s/frame − 0.13 s/role | 34.8 s |

**Other costs.**
- Gate: about 110 µs per frame word (`-O0` decoder, measured on 3,296 words). A role costs about 64 × frames × 110 µs.
- `eb_emax`: one (j0,j1) costs about the same as stages 2 and 3 of one parent.
- Fit: a few seconds per fold.
- Plan comparison: the plan assumed about 0.6 s per SYN role and 1.7 s per DEV role, or about 0.19 s per frame.

**Projection.** Whole-run rates are 0.169 s per SYN frame and 0.179 s per DEV frame. Over PLAN 5.1's populations:

| step | CPU-h |
|---|---|
| SYN main + N1 + N2 (3 × 3,464 frames) | about 0.49 |
| DEV main + N1 + N2 (3 × 8,569 frames) | about 1.28 |
| N3, 400 roles per set (≥ 2 frames) | about 0.3 |
| Q2 (LSF wrapper not timed) | about 0.1–0.2 |
| **remaining total** | **about 2.2** |

Used so far: **0.099 CPU-h** (`work/hq-beam/cpu.jsonl`, 18 jobs: builds, P0, pilots). The projected total of about
2.3 h is under the 3.5 h trigger, so no reduction from PLAN 8 is needed.

**Pilot outcomes (descriptive only, not study results).**
- DEV: the top candidate was envelope-exact in 16 of 20 roles, and the truth was in the final 64 in 19 of 20.
- SYN: the top candidate was envelope-exact in 3 of 20 roles, and the truth was in the final 64 in 11 of 20.
- N1: some roles end with every finalist at −∞. The wrong-anchor beam kept prefixes whose stage-3 bands break the
  range rule. The analysis must treat a role with no finite candidate as an abstention.

## Build decisions the plan left open

These are listed for the README's "Deviations" list.

1. **TRANSIENT words in the gate.** H3 refuses TRANSIENT words. In mode 6 they go through the same H3 path instead,
   with no extension, so that the gate is defined for every class a candidate can produce. Without this, the 33 DEV
   TRANSIENT truth words would fail G264. All of them pass at 264, as do the 2 TRANSIENT rows in the H3 cross-check.
2. **Header LLRs.**
   - On 0xF8, a TRANSIENT candidate gets log P(TRANSIENT | 0xF8) − log(1/2): the class bit's LLR against a uniform
     key bit, with no anchor term. The plan says "log P(TRANSIENT | 0xF8)".
   - On 0xF9, the four HARMONIC entries are normalised among themselves, minus log(1/8). Bit 8 = 1 is −∞.
   - Counts use Jeffreys smoothing, +0.5.
3. **Nuisance.**
   - The plan's "d − 0.5·u·step" is implemented as d evaluated at the nuisance mean, i.e. unknown LSBs taken as 0.5
     each.
   - The widened scale σ + 0.5·step·√u is applied to both σ_L and σ_bg.
   - Shift-mode raw fields (cmode 0, ns2mode 1, s bits each) use mean (2^s − 1)/2 and variance (4^s − 1)/12 per
     field, with scale σ + step·√var. This reduces to the plan's formula for 1-bit fields.
   - A field with any unknown bit counts as wholly unknown.
4. **σ_L,b.**
   - SYN: every pair of exact 22-band envelopes at slot distance 1, 2 or 3 in the calibration streams. Target–anchor
     pairs alone gave fewer than 30 lag-3 pairs per band.
   - DEV: the observable (role-1 truth, role-0 anchor) pairs at lags 1 and 3, with lag 2 as their geometric mean (as
     planned).
   - A (lag, band) cell with fewer than 30 pairs falls back to the band's value pooled over lags. No cell needed this
     in the final fits.
5. **σ_bg,b.**
   - 16 random j0..j3 per calibration frame, with seeds of the form `default_rng([20261204, 5, fold])`.
   - Only final bands of 22-band parses with no final band out of range are used.
   - A band with fewer than 30 values falls back to the pooled mean (none did).
6. **Anchors.**
   - Only 0xF8/0xF9 words of class NORMAL or HARMONIC whose 22 bands are all final and in range. 0xFA switch words
     and TRANSIENT words are not anchors.
   - SYN role-1 anchors need all 22 bands final with j5..j10 unknown, which is the same as every horizon ≤ 128.
   - Lags are the signed slot distances, and slots across group boundaries are used.
7. **N1 anchors.** The anchor rule is applied at the same slot in the group ⌊G/2⌋ positions away, cyclically. G is
   the number of accepted groups in the DEV capture, or the number of groups in the SYN stream.
8. **Seeds.**
   - SYN keys: `default_rng([20261204, stream index, group, role]).integers(0, 256, 11)`.
   - N3 masks: `default_rng([20261204, 3, set, role index, frame index])`, 4 bytes.
   - Pilot and subsample draws: `default_rng([20261204, 7 or 8, N, set])`.
9. **F (fit).** The mean of |d|/σ_L,b over every (anchor, final band) term of the candidate's anchored 22-band
   frames. Two anchors count separately.
10. **Near-exact.** The same class on every frame, and every band that is final in both parses within one index step.
    `err_db` is the mean |ΔE| × 10·log10 2 over bands final in both.
11. **The gate decoder is built at `-O0`.** It reuses the H3 objects; nothing was rebuilt at a different
    optimisation level.

## Population checks (`data-summary.json`)

**Q1.** Counts equal PLAN 5.1 exactly:

| set | roles | HQ frames | roles with ≥ 5 frames |
|---|---|---|---|
| DEV dev1246 | 346 | 2,513 | 234 |
| DEV dev0448 | 604 | 6,056 | 486 |
| SYN | 1,082 | 3,464 | 239 |

Anchored frames: DEV 8,515 of 8,569; SYN 3,318 of 3,464.

**Q2 (P2).**
- 101 roles (28 in dev0448, 73 in dev1246), as planned.
- Two differences from PLAN 6.1, to be settled by the measurement stage:
  - The npz `acelp` flags give 53 roles with at least 8 ACELP frames and 48 with 4–7. The plan says 54 and 47. Take
    the ≥ 8 stratum from the roles actually present in the saved `work/v4-k64` runs.
  - One P2 role, `dev1246` counter 43703356, has only 1 anchored HQ frame under this anchor rule: its slot-25 frame
    has no exact 22-band role-0 envelope at −1 or +3. The plan says every P2 role has at least 2.

## Commands for the measurement stage

Run them in order, one at a time; `heavy.py` serializes them anyway. Every command appends to `work/hq-beam/cpu.jsonl`
and refuses to start once the log reaches 4.0 CPU-h.

```sh
cd /home/user/kcbs-drm
H=examples/dec04/hq-beam; PY=work/venv311/bin/python
# Q1-SYN
python3 $H/heavy.py --label q1-syn-main -- $PY $H/beam.py --set syn --arm main --check
python3 $H/heavy.py --label q1-syn-n1   -- $PY $H/beam.py --set syn --arm n1 --check
python3 $H/heavy.py --label q1-syn-n2   -- $PY $H/beam.py --set syn --arm n2 --check
# Q1-DEV
python3 $H/heavy.py --label q1-dev-main -- $PY $H/beam.py --set dev --arm main --check
python3 $H/heavy.py --label q1-dev-n1   -- $PY $H/beam.py --set dev --arm n1 --check
python3 $H/heavy.py --label q1-dev-n2   -- $PY $H/beam.py --set dev --arm n2 --check
# Q2: q2.py is to be written (LSF wrapper + regression checks per PLAN 6.2; envelope evidence with eb.emax per 6.3)
# N3 (>= 2-frame roles, 400 per set, stratified by fold)
python3 $H/heavy.py --label q1-syn-n3   -- $PY $H/beam.py --set syn --arm n3 --subsample 400 --check
python3 $H/heavy.py --label q1-dev-n3   -- $PY $H/beam.py --set dev --arm n3 --subsample 400 --check
```

**Outputs.** Each run writes `work/hq-beam/runs/<set>-<arm>.jsonl` (one line per role) and `.meta.json` (the
settings, both fold models with their σ tables, counts and header tables, the library and gate hashes, and CPU). The
`-pilot` and `-smoke` files are P0 runs; they are not study data.

### Record fields, for `analyse.py`

**Role level.**
- `id`, `fold`, `n_frames`, `n_anchored` (n_a, under the arm's anchors), `modes`.

**`truth`.**
- `key`; `tS` (scores after stages 1–3).
- `rank` after stages 1–3: −1 means the prefix was cut earlier; −4 means deleted by design in N2.
- `kept`; `F`; `g264`.
- `final_by_104` (frames whose truth envelope is final by bit 104); `ident_bits` (j0..j3 bits read by some frame's
  truth parse); `n2_deleted`.

**`cands`.** The 64 finalists, in score order, each with:
- `key`, `S`, `F`, `g264`;
- `env_exact`, `key_exact`, `near_exact`, `err_db`;
- `sig` (equal sig means an identical envelope on every frame), `fs`.

**Decision procedure.**
- best = the first `g264` candidate.
- runner-up = the first `g264` candidate whose `sig` differs from best's.
- Δ = (S_best − S_runner-up) / n_a.
- Commit iff n_a ≥ 1, G264 passed, Δ ≥ τ_Δ and F ≤ τ_F.
- τ_F comes from `truth.F` of the calibration fold.
- −∞ scores (JSON `-Infinity`) and `F = null` must be handled as abstentions.

**Q2 helper.** `eb.emax(cw, frames, model, k0, k1)` returns E(k0,k1) and its argmax (j2,j3). The model of a capture
comes from `fit.fit()` on the other capture, exactly as in `beam.py`.
