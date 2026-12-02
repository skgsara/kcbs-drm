# A directly measured relation between successive speech endpoints

The 6140 kHz IQ recording supplies **57 nonzero signed low-band LSF residual projections** among 256 autoregressive GSC AUDIO words. A projection specifies one or more linear combinations of the first eight EVS line spectral frequencies, in hertz. It constrains the shape of the vocal-tract filter. It supplies one equation relating the present endpoint to the previous one. Reconstructing the individual frequencies still requires the preceding endpoint and other coordinates. [Radio observations](6140.json) · [Sparse native fields](6140.npz) · [Preregistered method](protocol.md)

At native 20 ms word **2627425851**, exactly 50 public lower codebook vectors are compatible with the received fields. Their differences span seven dimensions. All 50 have the same projection onto the remaining direction, the vector **[86.97, 71.02, 62.11, 58.86, 56.31, 55.59, 55.96, 53.62] Hz**. The inferred direction at this word is proportional to the reciprocal of the eight public coordinate scales. On 61 of the 62 truly joint words, the normal to the known hyperplane reduces to signed unit coefficients after applying those scales. Five of the 62 give a zero-valued joint relation. Another three rank-deficient words have only individually fixed coordinates. Across the 57 nonzero joint words, the length of the measured projection ranges from 64.48 to 209.34 Hz with a median of 179.44 Hz. A separate bit-counting procedure and a pivoted QR factorization reproduced every affected word and every public-vector count. Its largest signed-field discrepancy was 1.42 × 10⁻¹³ Hz. [Independent calculation](independent.py) · [Independent figures](independent.json)

## Direct fields and stock decoder

In ordinary primary 13.2 kb/s SWB frames, the AUDIO and INACTIVE mode index precedes a one-bit bandwidth-extension selector. Both 1.6 kb/s extension choices leave the same 11.6 kb/s core. The 31-bit endpoint ends at bit 37. The AUDIO safety-net word has a four-bit regular stage and 26 lattice bits, after a one-bit prediction selector. AUDIO AR uses the same selector followed by 30 lattice bits and has no regular stage. Its public divisor is 20,897 and its first half has 38,161 public quotient vectors. INACTIVE uses moving-average prediction, five regular-stage bits and 26 lattice bits. An unknown bit can only enlarge the admissible set. The reader counts compatible populations at each public quotient boundary, including the stock neutral correction when a reserved range is possible. Evaluating the resulting finite set of low subvectors gives joint constraints without choosing a transmitted value. [C table extraction](tables.c) · [Extension scope](layout-clarification.md) · [Python reader](geometry.py)

For AUDIO AR, let **m** be the public eight-coordinate mode mean and **a** its per-coordinate AR predictor. The sparse product exposes a symmetric orthogonal projector **P**, the common signed vector **p**, the native word, the observed mode, the affine rank and the number of admissible public low subvectors. The quantity entering the current quantizer is an additive residual. Before stock sorting and 70 Hz spacing, it obeys

```text
P @ (current_endpoint - m - a * (previous_stabilized_endpoint - m)) = p
```

The product omits words with only scalar-coordinate constraints and emits a row for each truly joint relation, including zero-valued relations. It uses the stock order of the first eight coordinates. The public coefficient scale/mean/predictor comes from the SWB 12.8 kHz core. A zero observation is distinct from a missing row. [Export utility](export.py) · [Raw input and sparse hashes](6140.json)

| Source-defined stock stream | GSC words checked | Nonzero signed joint words | Matching final endpoint relations within 0.001 Hz |
|---|---:|---:|---:|
| Korean LibriVox Hyun | 1,944 | 45 | 45 |
| KCTV apartment opening | 155 | 6 | 6 |
| 2018 address | 1,190 | 76 | 76 |
| Snow report | 2,532 | 29 | 29 |
| Weather | 69 | 0 | 0 |

The instrumented complete signed PCM matched the original stock hash on each source. All 5,890 GSC words satisfied the joint contrast bounds. The largest residual-projection discrepancy was 0.00000052 Hz. The largest previous-to-final endpoint discrepancy on the 156 signed observations was 0.000138 Hz. Stock may reorder or enforce spacing on other input streams. That operation and an unknown previous state limit what can be asserted about absolute frequencies in an arbitrary radio word. [Stock traces and hashes](stock.json)

## Bounds on relative frequencies

All observed AUDIO safety-net and INACTIVE additive-residual candidate sets spanned eight dimensions. Jointly bounding differences still gives tighter results than subtracting independent coordinate intervals. For the mean of residual components 3 and 4 minus the mean of 1 and 2, the 1,281 INACTIVE words on 3205 kHz had a median width of 646 Hz, compared with 1,295 Hz from individual-coordinate bounds. The 1,270 INACTIVE words on 6140 kHz gave 705 Hz versus 1,390 Hz. This contrast cut at least 25% of the box width on every INACTIVE word on both recordings. On the 256 AUDIO AR words the corresponding median was 195 Hz versus 315 Hz, and 187 words met the 25% criterion. These are residual differences in LSF coordinates. Physical formant frequencies require the stabilized filter polynomial. [All fixed contrasts, populations and original IQ projection hashes](radio.json)

## Reproduction

In the repository checkout with the public TS 26.443 C source in the documented work location, rebuild the public coefficient tables and run the source-only reader on a native transport projection. The output and receipt paths must be new.

```sh
study=examples/dec01/direct-acoustics/lsf-subspaces
python -B "$study/build.py"
OPENBLAS_NUM_THREADS=1 python -B "$study/export.py" \
  receiver/diversity/transport/direct-slots.npz lsf-subspaces.npz lsf-subspaces.json
```

The 3205 kHz capture had 1,281 INACTIVE and zero AUDIO AR words. Its sparse joint product is empty. The November 28 speech carrier contained zero qualifying signed fields across all 14,840 words, including all three paired AM evaluation intervals. The November 27 matched-CD carrier also had zero across all 1,320 words. [3205 kHz receipt](3205.json) · [Comparison-clock coverage](synthesis/air-coverage.json) · [Signed-waveform experiment](synthesis/README.md)
