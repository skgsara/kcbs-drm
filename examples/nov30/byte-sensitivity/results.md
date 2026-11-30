# A1 results · byte sensitivity map (impulse design)

**In music frames almost every masked byte must be exact; in speech frames most late bytes can be guessed.**
- **TCX20 and HQ** (61% of broadcast frames): a wrong value in most bytes is worse than concealing all 15 frames of the role. TCX needs the first ten bytes exact.
- **ACELP speech families** (35% of broadcast frames): a single wrong late byte costs about 1–6 erased frames, but one byte, payload byte 6 (j = 2), must be exact.
- **Census-weighted**, 42% of masked byte positions are must-exact, 46% can be guessed, and 12% are indifferent.

The run followed the registration in [protocol.md](protocol.md) (commit `32b10d9`).

**Steady-state milestone input: exact bytes are required.** With every group in the real receiver state, no strategy short of exact bytes gets below 25% equivalent frame erasure on ESR or LSD. For speech intelligibility, though, exact *early* bytes with filled late bytes recover most of it: eSTOI 0.76, against 0.32 when the hidden roles are concealed.

## What was run

- **Data.** 530 target groups from the nine syn-dev sources, with one role per group cycled over the four roles.
- **Candidates.** 367 per group:
  - erase scale;
  - 16 random wrong values for each of the 11 bytes;
  - all 88 single-bit flips;
  - prefix and suffix curves;
  - 12 byte pairs;
  - clear-byte control and donor fills.
- **Decoding.** At 32 kHz, from the clean decoder state, against the clean continuation decoded from the same state.
- **Unit.** Damage is expressed in **equivalent erased role frames** (EERF), read off each group's own erase curve:
  - 15 = as bad as concealing every frame of the role;
  - 60 = as bad as losing the whole group;
  - 61 = worse than that.
- **Reproduce.**

  ```bash
  python examples/nov30/common/prepare_streams.py work/phase1/streams
  python examples/nov30/byte-sensitivity/impulse.py work/phase1/streams work/a1/impulse --jobs 3
  python examples/nov30/byte-sensitivity/analyze_impulse.py work/a1/impulse impulse-analysis.json
  ```

- **Receipts.** Per-candidate metric tables are in [impulse/](impulse/) and the analysis in [impulse-analysis.json](impulse-analysis.json).

## Controls

| Control | Result |
|---|---|
| Zero-change copy is bit-identical to the clean window | **pass**, all 530 groups |
| Metric monotone along the erase scale (median over groups) | **pass** for ESR, low- and high-band LSD, segmental SNR |
| | **fail** for the two loudness-overshoot metrics: concealment attenuates rather than overshoots. As registered, they are not used for EERF and are reported only as raw values |
| Additivity: pair damage ≤ larger single + 3 dB | 89.1% of 6,360 pairs, above the 80% line, **so the per-byte map is published** |
| | 69.7% are within 0.5 dB of the larger single, so the first wrong byte often dominates |

## Per-byte map

Each cell is the median EERF of a wrong value, followed by its registered tier:
- **M**: must be exact. Random wrong values and the donor fill are both worse than concealment in ≥ 80% of sources.
- g: guess acceptable.
- i: indifferent.

The family is the majority family of the role's 15 frames, with ≥ 60% purity. The 170 mixed groups are excluded from this table.

| family (broadcast %) | groups / sources | j0 | j1 | j2 | j3 | j4 | j5 | j6 | j7 | j8 | j9 | j10 | exact prefix needed |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| TCX20/SWB (34.7) | 261 / 5 | 28 **M** | 4 g | 24 **M** | 22 **M** | 32 **M** | 35 **M** | 34 **M** | 31 **M** | 26 **M** | 14 g | 2 g | 10 |
| HQ/SWB (26.5) | 17 / 4 | 30 i | 61 **M** | 33 **M** | 28 **M** | 27 **M** | 28 **M** | 27 i | 25 i | 19 i | 13 g | 1 g | 9 |
| SWB GEN TBE (16.1) | 25 / 3 | 18 i | 7 g | 45 **M** | 2 g | 2 g | 2 g | 2 g | 4 g | 2 g | 4 g | 1 g | 6 |
| SWB VOI TBE (9.1) | 17 / 4 | 15 i | 7 g | 57 **M** | 3 g | 3 g | 3 g | 4 g | 5 g | 3 g | 6 g | 1 g | 8 |
| SWB INA(GSC) (9.9) | 40 / 5 | 10 g | 4 g | 54 **M** | 2 g | 5 g | 4 g | 3 g | 3 g | 1 g | 1 g | 1 g | 3 |

**Prefix curve.** Bytes j ≤ k are exact and the rest are random. Values are median EERF; 15 = concealing the role.

| family | k=-1 | k=0 | k=1 | k=2 | k=3 | k=4 | k=5 | k=6 | k=7 | k=8 | k=9 | k=10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| TCX20/SWB | 34 | 34 | 31 | 29 | 33 | 35 | 35 | 32 | 28 | 17 | 2 | 0 |
| HQ/SWB | 51 | 61 | 40 | 30 | 30 | 28 | 28 | 25 | 21 | 12 | 1 | 0 |
| SWB GEN TBE | 59 | 50 | 57 | 22 | 19 | 13 | 13 | 9 | 6 | 5 | 1 | 0 |
| SWB VOI TBE | 61 | 58 | 57 | 29 | 18 | 16 | 16 | 11 | 5 | 6 | 1 | 0 |
| SWB INA(GSC) | 54 | 53 | 48 | 10 | 10 | 10 | 9 | 5 | 1 | 1 | 1 | 0 |

## What this shows

**TCX20 is all-or-nothing up to byte 9.**
- With bytes 0–7 exact and 8–10 random, damage is 28 EERF, about twice the cost of concealing the role.
- Only with bytes 0–8 exact does it approach concealment (17); with 0–9 exact it is nearly clean (2).
- The suffix curve says the same: whichever early byte is wrong, damage stays at 30–38.
- This fits an entropy-coded spectrum, where the first wrong bit garbles the rest of the frame.

**HQ is similar but slightly more forgiving late in the frame.** Bytes 6–8 are indifferent, and 9–10 can be guessed. Its 17 groups come from 4 sources, so treat its row as provisional.

**ACELP speech hinges on payload byte 6 (j = 2).**
- A wrong j = 2 costs 45–57 EERF, as bad as losing most of the group.
- Most other single bytes cost 1–7.
- With bytes 0–2 exact and the rest random, damage is 10–29, about concealment level.
- Jointly, the late bytes are not free: GEN-TBE needs about six exact bytes before guessing beats concealment, VOI-TBE eight, GSC-INACTIVE three.

**The mask is not placed on especially sensitive bytes.** Corrupting the adjacent *clear* byte 3j+1 does damage of the same order as the masked byte in TCX and HQ, and in a few positions much more. This is consistent with a uniform every-third-byte scrambler.

**Decoder flags are not a reliable error detector.**
- In TCX, a wrong j = 0, 2 or 3 is flagged in 85–96% of cases.
- In ACELP late bytes, wrong values are almost never flagged (0–2%), and in TCX bytes 5–8 never.
- So flags can expose some errors in early TCX bytes but say nothing about most of the frame.

## Consequences for the roadmap

- **A receiver can use the clear mode byte to choose per frame.** Even with every hidden byte unknown, it can conceal TCX and HQ role frames and decode ACELP role frames with guessed late bytes once j ≤ 2 are right. The steady-state run measures this policy's family-level inputs.
- **For TCX and HQ, a whole-role method has to be exact on 9–10 bytes or abstain.** A near miss is worse than concealment. A2 measures whether those bytes are identifiable.
- **For ACELP, the target list is short.** It is j = 2 (and j ≤ 2 generally), plus enough of the late bytes to beat concealment jointly.

## Limits

- The pool's families are confounded with content: TCX and HQ come from music, ACELP from speech.
- HQ and VOI-TBE rows rest on 17 groups each.
- The impulse design measures one corrupted group in a clean history. The operational state, where every group has unknown bytes, is in the steady-state run.
- EERF is an energy- and spectrum-based scale. No listening test was done.

## Steady-state operational run

**What was run.**
- Whole streams are decoded from reset by the stock decoder (`EVS_dec -q 32`), with every group in the receiver's real state:
  - role 0 and role-1 bytes j = 0..4 exact;
  - the 27 hidden bytes handled by each strategy.
- A wrong mask value is one random XOR per (group, role, byte), as a wrong mask byte would act.
- Results are expressed as the **equivalent i.i.d. frame-erasure rate**, read off each source's calibration decodes at 0–75% random erasure.
- The table gives medians over sources: four speech sources (eSTOI) and five music sources.

**Reproduce.**

```bash
python examples/nov30/byte-sensitivity/steady.py work/phase1/streams work/a1/steady --workers 2
```

The receipt is [steady.json](steady.json).

**Control.** The calibration is monotone for every source and metric except the high-band LSD of one speech source. That metric is withdrawn for that source, as registered.

| Strategy (hidden bytes) | Speech eSTOI | Speech eq. erasure (eSTOI) | Speech eq. erasure (LSD) | Music eq. erasure (LSD) |
|---|---:|---:|---:|---:|
| Conceal roles 1–3 (about today's receiver) | 0.317 | 69% | 62% | 64% |
| Role 1 from a neighbouring frame, roles 2–3 concealed | 0.490 | 54% | 51% | 68% |
| Role 1 random, roles 2–3 concealed | 0.476 | 55% | 55% | 68% |
| Everything random | 0.344 | 67% | 54% | > 75% |
| *Oracle:* role 1 exact, roles 2–3 concealed | 0.553 | 47% | 45% | 48% |
| *Oracle:* roles 1–2 exact, role 3 concealed | 0.775 | 23% | 25% | 27% |
| *Oracle early bytes:* j ≤ 4 exact, later bytes from a neighbouring frame | 0.758 | 25% | 26% | 65% |
| *Oracle early bytes:* j ≤ 4 exact, later bytes random | 0.717 | 29% | 33% | 65% |
| *Oracle prefix:* j ≤ 6 exact, rest random | 0.762 | 25% | 24% | 55% |
| *Oracle prefix:* j ≤ 7 exact | 0.815 | 19% | 16% | 50% |
| *Oracle prefix:* j ≤ 8 exact | 0.830 | 17% | 14% | 36% |
| *Oracle prefix:* j ≤ 9 exact (only role 3 j=10 random, which is clear on air anyway) | 0.999 | 0% | 3% | 10% |

**Registered milestone input.**
- No strategy without exact bytes reaches 25% on ESR or LSD. Conceal and fill strategies sit at 51–68%, and guessing everything is worse.
- So under the registered rule, **exact bytes are required** for a perceptual milestone at these levels.

**Speech and music differ, and that shapes the next method.**
- **Speech.** Exact early bytes (j ≤ 4) of the hidden roles, with the late bytes filled from a neighbouring frame, give eSTOI 0.76 (25% equivalent erasure). Concealment gives 0.32. Getting only the early bytes right recovers most speech intelligibility.
- **Music.** The same strategy is no better than concealment (65% vs 64%). TCX and HQ need nearly the whole role exact.
- **Oracle role 1 alone.** It improves speech only from 0.32 to 0.55 eSTOI; recovering more roles matters more.

**Limits.**
- The five music and four speech sources are synthetic encodes.
- eSTOI ignores everything above 8 kHz.
- The mode-aware per-frame policy suggested by the impulse map was not run here. It would conceal TCX/HQ role frames and decode ACELP role frames with exact early bytes.
