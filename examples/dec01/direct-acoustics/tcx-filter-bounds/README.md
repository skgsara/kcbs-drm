# What the received TCX20 filter bits bound

In the original November 27 music passage, each IQ recording narrowed the allowed range of **5,498 of 8,432 lattice residual coordinates** across 527 TCX20 frames. Every one of those 8,432 intervals contained the corresponding stock-decoder value. Their median width was **740 Hz**. No individual residual sign or exact frequency displacement was determined. The resulting absolute filter bounds were several kilohertz wide, and a registered correction using the residual bounds did not improve the music renderer. [Physical measurements](physical.json) · [Stock checks](validation.json) · [Acoustic measurements](acoustic.json)

| Receiver | TCX20 slots | Residual coordinates narrowed / examined | Ordinary endpoint frames | Median endpoint width |
|---|---:|---:|---:|---:|
| 3205 kHz primary | 2,530 | 24,322 / 40,480 | 480 | 4,098 Hz |
| 3205 kHz diversity | 2,709 | 26,069 / 43,344 | 518 | 4,098 Hz |
| 6140 kHz primary | 4 | 39 / 64 | 0 | — |
| 6140 kHz diversity | 4 | 39 / 64 | 0 | — |
| November 27, original 3205 kHz | 527 | 5,498 / 8,432 | 103 | 3,997 Hz |
| November 27, original 6140 kHz | 527 | 5,498 / 8,432 | 103 | 3,997 Hz |

The first four rows use the two original supplied recordings. A primary replay and its diversity replay contain overlapping slots. The last two independently measured the same previously published 12-second passage; their bounds were identical. Narrowing is relative to the same quantizer branches with the mode known and the lattice bits unavailable. The mode-only median coordinate width was 797 Hz for the residual and 4,457 Hz for an ordinary consecutive endpoint starting from the full allowed prior state. Each count includes all 16 coordinates on the corresponding observed slots. [Earlier TCX gain and mode coverage](../tcx-observed/README.md) · [Lattice syntax](../tcx-filter-envelope/syntax.md)

## What the intervals mean

The 31-bit LSF block at 13.2 kb/s begins at bit 10 or 11. Word bits 16–31 and 40 are inside that block under either overlap length; bit 41 is also inside under the long overlap. Both possible predictor selectors and all four bits selecting a trained safety-net vector lie in unavailable octet 1. Neither the safety-net branch nor its coarse-stage index is known. The public tables contain separate eight-coordinate populations for the lower and upper halves of the vector. The reader counts how many values compatible with the received mask fall into each public first-vector quotient interval. For the second vector it folds coordinate extrema by the residues of the unavailable bit positions. Both calculations operate on one public subvector population at a time. Reserved ranks contribute the stock zero residual. The reported lower and upper values encompass both overlap lengths and both branches. No value for an unavailable payload octet is produced. [Reader](bounds.py) · [Public 3GPP table generator](tables.c)

A residual coordinate measures a frequency displacement in hertz before prediction, addition of the coarse codevector, sorting and stability constraints. Inferring an absolute endpoint additionally requires a previous decoder state. The absolute intervals here apply to consecutive ordinary, correctly decoded 12.8 kHz TCX20 frames with in-range quantizer indices under every remaining layout. The first eligible predecessor contributes only the legal stabilized-frequency range. On a longer contiguous run the bounds can propagate, allowing an intervening predictor reset to the public mean. The safety-net calculation includes every coarse codevector. Sorting and the stock 70 Hz gap operate on all 16 frequencies. Each outward-rounded endpoint interval includes both branches. A gap, unsupported mode or possible reserved rank breaks propagation. The measured RF files do not establish error-free codec state for arbitrary earlier frames. [Registration](protocol.md) · [Receipt-mask and gap checks](test_bounds.py)

The authored 72-second stock control provided all four overlap/predictor combinations. All **38,576** residual coordinates and **13,472** eligible endpoint coordinates were inside the intervals. For each original November 27 IQ, its bounds included all **1,648** applicable historical endpoint coordinates. The observer reproduced the unmodified decoder's PCM byte for byte. A separate rebuild reproduced the stock trace arrays exactly, and a full acoustic replay reproduced the reported distances and waveform hashes. The broadcast comparator was the original full-history stock decode of the historical reconstruction, including its erasures. The fixed 600-slot passage includes 150 text-supported and 450 previously inferred words; reference reconstruction had used external audio. That reference was opened after the IQ-only acoustic results were frozen. [Observer](stock.py) · [Trace joins and hashes](validation.json) · [Historical reference provenance](../on-air-music-quality/README.md)

## Acoustic comparison

The fixed correction used the midpoint and width of all 16 residual intervals to predict changes in the 32-band spectrum. Baseline and corrected renderers shared phase, frame coordinates, training sources and scoring conditions. Lower 50–8,000 Hz spectral distance is better. The 0.0007 dB increase on the broadcast and the mixed open-source results leave the earlier renderer as the better-supported choice. [Registered test](protocol.md) · [Scorer](acoustic.py)

| Held-out material | Existing renderer | Ordered correction | Within-mode permutation |
|---|---:|---:|---:|
| Brahms | 12.4477 dB | 12.4507 dB | 12.4491 dB |
| Fishin | 12.6082 dB | 12.6103 dB | 12.6085 dB |
| Vibeace | 14.5749 dB | 14.5749 dB | 14.5725 dB |
| November 27, either original IQ | 11.5352 dB | 11.5359 dB | 11.5377 dB |

## Use and reproduction

For one native projection, the standalone exporter writes residual and conditional endpoint lower/upper arrays in hertz, indexed by absolute native slot. An endpoint outside the stated scope has NaN bounds. The exporter rebuilds the open TS 26.443 table populations from the public stock source at the repository's standard location, with no decoder or comparison audio in the receiving path. The study adds no production receiver dependency. [Exporter](export.py)

```sh
d=examples/dec01/direct-acoustics/tcx-filter-bounds
w=work/tcx-filter-bounds-replay
mkdir -p "$w"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/export.py" work/dec01-iq/issue4-3205/diversity/transport/direct-slots.npz "$w/3205.npz"
python -B "$d/test_bounds.py"
python -B "$d/observe.py" "$w/physical"
cmp "$d/physical.json" "$w/physical/physical.json"
python -B "$d/acoustic.py" "$w/acoustic"
cmp "$d/acoustic.json" "$w/acoustic/acoustic.json"
python -B "$d/stock.py" "$w/stock" build
python -B "$d/stock.py" "$w/stock" authored
python -B "$d/stock.py" "$w/stock" historical
python -B "$d/compare.py" "$w/physical" "$w/stock" "$w/validation.json"
```
