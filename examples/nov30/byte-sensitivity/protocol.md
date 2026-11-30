# A1 · Byte sensitivity map (registered 2026-11-30, before the full run)

**Question.** When a masked byte is wrong, how much audible damage does it cause compared with concealing the frame? The answer decides which bytes a whole-role inference method must get exactly right. Together with A2, it also decides whether the bit-exact 60/60 milestone stays or gives way to a perceptual one.

**Status at registration.**
- `examples/nov30/common/prepare_streams.py` has already run, as data preparation only. Its output hashes are in `work/phase1/streams/receipt.json`.
- One smoke run covered 6 groups of `nov27-programme`, to check the zero-change control and the erase scale. Nothing else has been measured.
- The design follows the advisor review of the first draft (impulse design, prefix curve, erase-scale unit, flags, controls).

## Data

The eval pool is the nine syn-dev sources of `scripts/build_mask_benchmark.py` (557 groups). They are encoded exactly as in the benchmark (`EVS_cod -q -max_band SWB 13200 32`, −20 dBFS).

The sealed syn-test sources are not used. The prior pool (`mask_method_params.TRAIN_SOURCES`) is used only where a design element needs priors.

Known biases:
- The pool's mode mix differs from the broadcast (TCX20 46%, HQ 10%).
- Families are confounded with content: TCX/HQ come from music, ACELP families from speech.

Results are reported per source and reweighted to the published broadcast census. Bootstrap intervals resample sources.

## Impulse design (`impulse.py`, primary)

**Setup.**
- For every target group (all groups with two groups of history and one following group), the decoder state is the clean history.
- One role r = g mod 4 is modified in the target group only.
- The 120-frame window (target group plus the following group) is decoded at 32 kHz with the fork-snapshot candidate decoder.
- The reference is the unmodified window from the same state.

**Candidates per group.**

| Kind | What changes |
|---|---|
| Zero-change copy | Nothing (control) |
| Erase k | k of the role's 15 frames erased, k ∈ {1, 2, 3, 5, 8, 11, 15}, plus the whole group |
| Wrong byte | 16 uniform random wrong values for each byte j = 0..10 |
| Bit flip | All 8 single-bit flips of each byte |
| Prefix k | Bytes j ≤ k exact, the rest random; k = −1..10, 4 draws each |
| Suffix k | Bytes j < k random, the rest exact; k = 1..10, 2 draws each |
| Pair | Two bytes wrong together (12 pairs), for the additivity check |
| Clear byte | A random value XORed into clear byte 3j+1 (scale control) |
| Donor fill | Masked bytes copied from the neighbouring frame (all bytes; bytes j ≥ 5 only) |

**Metrics.**
- Error-to-signal ratio over the window (primary).
- Segmental SNR.
- Log-spectral distance below and above 8 kHz.
- Level overshoot per 20 ms (maximum and 95th percentile).
- Peak ratio.
- `bfi_out` and `ber_detect` on the modified frames.

**Common unit.** Each group's damage is mapped onto its own erase curve. The result is expressed as *equivalent erased role frames*: 0–15 for the role's own frames, and up to 60 when it is as bad as erasing the whole group.

## Steady-state operational design (`steady.py`, secondary)

Full streams are decoded from reset with every group in the same operational state:
- role 0 and role-1 bytes j = 0..4 exact;
- the 27 hidden bytes handled by each strategy: conceal (erase), random, early-exact/late-random, donor, and oracle-exact for each role in turn.

Damage is measured against the clean decode: ESR, LSD, overshoot, and eSTOI over ≥ 6 s windows on the speech sources. The common unit is the equivalent i.i.d. frame-erasure rate, from decodes with 0, 2, 5, 10, 25, 50 and 75% random erasures (several seeds).

## Controls (each must pass, or the affected output is withdrawn)

1. The zero-change copy is bit-identical to the clean window in every group.
2. Every reported metric is monotone along the erase-k scale (median over groups).
3. The clear-byte corruption is reported next to the masked-byte corruption as a scale reference.
4. Seeds are fixed (`--seed 20261130`, per-source `zlib.crc32` of the name), so re-runs are identical.

## Decision rules (fixed now)

**Per (family, j), on the impulse design, using median equivalent erased frames over groups.**
- *Must be exact*: random wrong values and the donor fill are both worse than erasing the role's 15 frames, in ≥ 80% of sources.
- *Guess acceptable*: the better of random-wrong or donor beats erasing the 15 frames in ≥ 80% of sources.
- *Indifferent*: otherwise.

**Per family, the prefix length that must be exact.** The smallest k at which the prefix-k candidate beats erasing the role's frames in ≥ 80% of sources. If no k does, the whole role must be exact.

**Additivity.** A per-byte map is published only if pair damage stays within the larger of (a) the sum of the two single-byte damages and (b) the larger single damage plus 3 dB ESR, in ≥ 80% of pairs. Otherwise the deliverable is the prefix curve.

**Milestone input**, on the steady-state design reweighted to the broadcast census:
- If the best non-exact strategy for the 27 hidden bytes reaches an equivalent erasure rate ≤ 5%, the perceptual milestone becomes attainable without exact bytes.
- If every non-exact strategy stays ≥ 25%, exact bytes are required.
- In between, the decision waits for A2.
