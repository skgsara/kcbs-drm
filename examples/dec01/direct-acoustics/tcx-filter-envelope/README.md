# Spectral-envelope information in the received TCX20 LPC field

The original November 27 IQ supplies 17 bits of the TCX20 line-spectral frequency (LSF) block that can be identified under either overlap layout. Those bits constrain the residual lattice. The receiver does not directly observe the predictor selector or any of the four bits selecting the trained safety-net vector. On both frequencies, adding a spectral-shape prediction from the received lattice bits increased 50–8,000 Hz spectral distance from **11.5352 to 11.5843 dB**. Lower is better. The original renderer also scored better on all three open music holdouts. [Registered acoustic comparison](protocol.md) · [Per-recording measurements](result.json)

## What the IQ establishes

For 13.2 kb/s SWB TCX20, the stock decoder selects AUDIO quantizer mode 11 with a 12.8 kHz core. The 31-bit LSF block starts at word bit 10 or 11, depending on overlap length. Its first bit selects the safety-net or autoregressive branch. The safety-net branch uses the 16-entry, 16-dimensional `AUWB_SN1` codebook followed by a 26-bit lattice. The autoregressive branch uses a 30-bit lattice and previous decoder state. Both split the lattice index into a 15-bit low limb followed by the high limb. Bit numbering begins at the mode-octet MSB.

The selector and four safety-net index bits fall entirely in unavailable word octet 1 under both layouts. Received word bits 16–31 and 40 belong to the LSF payload under both. Word bit 41 changes meaning across layouts and was excluded from the spectral predictor. The receiver can study those 17 known bits without assigning an overlap length, a predictor branch, a missing index or an LPC filter to the frame.

The lattice also constrains a physical quantity. The first eight residual coordinates are frequency displacements in Hz, before prediction, sorting and spacing. The reader bounds their Euclidean norm by taking the smallest and largest possible public shell norms across both overlaps and both predictor branches. Under the long layout it can also use bit 41 as a lattice bit. In the original November 27 passage, the intrinsic conservative interval of 0–579.07 Hz narrowed on **266 of 527** TCX frames per IQ projection. The lower bound exceeded zero on 217 frames and the upper bound fell on 163. The median remaining width was 499.52 Hz, and the narrowest interval still spanned 313.46 Hz. These bounds describe the combined size of eight residuals, leaving individual frequencies, signs and filter shape unresolved. [Physical bounds](syntax_bounds.py) · [Independent on-air comparison](syntax-on-air.json)

The actual stock residual norm fell inside the relevant conditional and unconditional intervals on every one of 2,411 TCX frames in an authored 72-second control. That test exercised both overlaps with both predictor branches. In the historical November 27 reference, all 527 applicable intervals also contained the stock value after decoding the original timeline from its beginning. The observer reproduced the published PCM hashes in both controls. [Bit offsets and bound derivation](syntax.md) · [Authored validation](syntax-stock.json) · [Stock observer](syntax_stock.py)

## Acoustic test on independent programme material

The predictor grouped known bits by their possible positions within the two public lattice limbs, retaining every layout. It estimated a correction to the low-frequency shape of the earlier 32-band acoustic predictor using three unrelated music donors. No waveform or spectral label from a target recording entered its prediction. All arms used identical synthetic phases. The shuffle moved corrections among received TCX frames of the same exact mode. [Limb features](filter_model.py) · [Earlier spectrum model and erasure calibration](../on-air-music-quality/README.md)

| Recording | Eligible TCX frames | Original renderer (dB) | Ordered correction (dB) | Within-mode shuffle (dB) |
|---|---:|---:|---:|---:|
| Brahms, held out | 1,755 | 12.4477 | 12.4842 | 12.4793 |
| Fishin, held out | 3,844 | 12.6082 | 12.6505 | 12.6510 |
| Vibeace, held out | 2,464 | 14.5749 | 14.5897 | 14.5741 |
| Original 3205 kHz IQ | 527 | 11.5352 | 11.5843 | 11.5609 |
| Original 6140 kHz IQ | 527 | 11.5352 | 11.5843 | 11.5716 |

Distances cover each full recording or the complete fixed 600-frame broadcast passage. The correction applies only to its eligible TCX frames. On those 527 broadcast frames the mean, level-centered low-band shape error rose from 8.977 to 9.120 dB. The two IQ projections gave identical ordered waveform hashes. They share the historical reference performance, while their within-mode shuffles use their individual reception timelines.

The historical stock calibration measured 3.516 dB at 25% extra erasure and 10.488 dB at 75%. Both ordered renders exceeded the 75% endpoint. The earlier baseline waveform checksum reproduced on both original IQs and on every open holdout. The reference was the full-history stock decode of the published programme reconstruction, whose 12-second passage includes 150 text-supported frames and 450 inferred frames. External audio contributed to that historical reconstruction. [On-air comparison and provenance](../on-air-music-quality/README.md)

## Reproduce

Use the same three approved A1 donor files, stock encoder and decoder, finite-input November 27 single-frequency projections and prior erasure calibration as the [previous benchmark](../tcx-harmonic-carrier/README.md). Run from the repository root with a fresh result directory.

```sh
study=examples/dec01/direct-acoustics/tcx-filter-envelope
python -B "$study/test_scope.py"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/evaluate.py" \
  --work work/tcx-filter-envelope-replay
cmp "$study/result.json" work/tcx-filter-envelope-replay/result.json
```

For the separate norm checks, supply the hashed 72-second authored stream from the [gain and overlap study](../tcx-observed/README.md), the public stock decoder source, GCC and the historical G.192 comparison file. The stock scripts build a trace-only decoder in the work directory.

```sh
python -B "$study/syntax_stock.py" --work work/tcx-filter-envelope-syntax
python -B "$study/syntax_on_air.py" --work work/tcx-filter-envelope-syntax
cmp "$study/syntax-stock.json" work/tcx-filter-envelope-syntax/syntax-stock.json
cmp "$study/syntax-on-air.json" work/tcx-filter-envelope-syntax/syntax-on-air.json
```
