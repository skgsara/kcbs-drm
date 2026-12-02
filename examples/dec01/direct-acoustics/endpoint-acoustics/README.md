# What the received endpoint bits reveal about the speech spectrum

The directly received bits identify the sign of 986 individual core LSF lattice residual coordinates at 3,205 kHz and 1,770 at 6,140 kHz. They also determine the magnitude of the first eight-dimensional residual on thousands of frames. Adding donor acoustic statistics from the visible endpoint bits to the existing LPC ridge raised median eSTOI from 0.2373 to 0.2411. The paired gain missed the study's 0.02 threshold. [Stock and capture receipt](physical.json) · [Speech result](result.json)

## Physical measurements

TS 26.443 `lsf_end_dec()` combines a predictor, codebook vectors and a 16-dimensional lattice residual for the core line spectral frequencies. Within the 37-bit endpoint payload, the GENERIC lattice residual occupies 32 bits. VOICED uses 28 bits for its safety-net predictor or 30 for its AR predictor. Each lattice ordinal is sent as 15-bit limbs starting with the least significant limb. The bit order inside each limb is MSB first.

In GENERIC, the two leading ordinal bits are word bits [41,43) and the next six are [26,32). Together these eight directly observed bits reveal the complete top octet. The VOICED safety-net and AR layouts carry their two or four leading ordinal bits at [30,32) or [28,32). Additional observed lower bits narrow the range further. [Arithmetic reader](physical.py)

Stock `decode_indexes()` divides the combined ordinal by a codebook-specific integer. The quotient chooses the first eight-dimensional residual. The divisor is 14,897 for GENERIC and VOICED AR, and 6,833 for VOICED safety-net. Lower and upper bounds from the observed bit mask provide bounds on this quotient. When both bounds lie inside the same public scale or leader interval, that choice is determined. Equal-norm neighboring leader intervals also identify the squared norm across their shared range. This norm is dimensionless and measured before stock multiplies individual coordinates by their LSF standard deviations. [Public intervals from stock](public-lvq-partitions.txt) · [Table generator](boundaries.c)

A leader defines the multiset of unsigned coordinate values. If every coordinate is nonzero, stock `decode_sign_pc1()` applies the sign bits in fixed coordinate order. Where a sign bit is constant across the bounded sign-ordinal range, its direction is known independent of the remaining permutation. The observed signs on the two captures occur on coordinates 3 through 6, numbered from zero. The endpoint in hertz still depends on the other quantizer contributions and predictor state.

| IQ capture | Known scale | Known squared norm | Known leader | Known coordinate signs | Frames with a known sign |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3,205 kHz | 2,715 | 2,117 | 1,346 | 986 | 466 |
| 6,140 kHz | 5,747 | 4,373 | 2,575 | 1,770 | 868 |

Across four open development recordings the stock observer confirmed all 8,588 projected scales, 6,689 squared norms, 4,218 leaders and 3,020 coordinate signs. The full-word control covered 9,383 eligible frames. The decoder with the observer produced byte-identical PCM to the pinned clean reference for all four recordings. [Validation code](verify_physical.py)

The normal IQ receiver writes `direct-lsf-residual.npz` with sparse tick/slot coordinates, the received mode octet and separate boolean evidence masks for the scale, squared norm, leader and eight coordinate signs. Field definitions and units are included in the archive. Its production reader agreed with every stock-validated field in both direct and full-word development controls. Both capture archives reproduced the measurement counts above. [Production reader](../../../../scripts/evs_direct_lsf_residual.py) · [Receiver comparison](receiver.json)

## Donor acoustic prediction

Each fold used the two public training corpora and the other three development recordings. Donor responses were the framewise LPC log-magnitude shape left over after the original ridge prediction. Six categorical tables indexed visible portions of the endpoint payload, including the leading lattice prefix, separated by quantizer layout. The model predicted an additive acoustic correction for each eligible frame. The control moved these corrections among frames of the same exact mode octet while keeping all baseline features and synthesis phases fixed. [Protocol](protocol.md)

| Held-out development recording | Original ridge eSTOI | Endpoint categories | Within-mode shuffle |
| --- | ---: | ---: | ---: |
| Korean, Hyun | 0.10029 | 0.10334 | 0.10066 |
| During Music | 0.26737 | 0.27067 | 0.26746 |
| With a Flower | 0.22197 | 0.22607 | 0.21905 |
| Anticipation | 0.25267 | 0.25616 | 0.25126 |

The median paired eSTOI gains were 0.00340 over the original ridge and 0.00406 over the timing control. The corresponding median reductions in eligible-frame spectral shape error were 0.0325 dB and 0.0435 dB. These recordings establish a small cross-source acoustic association. Intelligible speech synthesis remains unresolved.

## Reproduce

Run from the repository root using the local TS 26.443 source, pinned four development streams and the original public speech training manifests. Use a fresh name for each output file.

```sh
python examples/dec01/direct-acoustics/endpoint-acoustics/verify_physical.py /tmp/lvq-physical.json
python examples/dec01/direct-acoustics/endpoint-acoustics/verify_receiver.py /tmp/lvq-receiver.json
python examples/dec01/direct-acoustics/endpoint-acoustics/run.py /tmp/lvq-acoustics.json
```
