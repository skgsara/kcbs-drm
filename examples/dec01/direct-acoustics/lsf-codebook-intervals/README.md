# Line spectral frequencies from the public EVS speech codebooks

On **352 slots at 3205 kHz** and **1,107 at 6140 kHz**, the received VOICED safety-net selector establishes the predictor for the current speech filter. The receiver's direct-octet projection and the public EVS codebook therefore give absolute intervals in hertz for all 16 endpoint line spectral frequencies (LSFs). The first eight bounds were typically 1.33 kHz wide at 3205 and 1.44 kHz wide at 6140. They leave substantial uncertainty about the audible spectrum. This study reads the diversity receiver's existing slot archive. [Projection and stock measurements](physical.json)

| Source | Eligible GENERIC or VOICED frames | Safety-net frames | Residual RMSE using layout only | Residual RMSE using the public centroid | Within-mode shuffle |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hyun, Korean | 4,751 | 459 | 134.1 Hz | 133.6 Hz | 135.7 Hz |
| During Music | 1,473 | 65 | 164.8 Hz | 161.3 Hz | 164.2 Hz |
| With a Flower | 1,354 | 62 | 174.6 Hz | 171.4 Hz | 175.6 Hz |
| Anticipation | 1,805 | 126 | 187.5 Hz | 184.5 Hz | 188.3 Hz |
| Pooled | 9,383 | 712 | 156.6 Hz | 154.6 Hz | 157.6 Hz |

The measured quantity is the 16-dimensional correction added to the prediction from decoder memory, before sorting and spacing. Across the four open recordings, all 150,128 stock residual coordinates fell in the computed intervals. On the 712 safety-net frames all 11,392 final stock LSFs also lay within their absolute intervals. Each instrumented decode reproduced the reference PCM. The centroids weight acoustic codevectors uniformly within the observed interval. Their error against the stock safety-net endpoints ranged from 179.5 to 218.4 Hz across recordings. [Validation](check.py) · [First protocol](protocol.md)

## How the intervals are obtained

The coarse stage of the GENERIC quantizer contributes one public 16-dimensional vector. VOICED contributes two. Take the minimum, maximum and mean of each public stage coordinate over the rows permitted by the received prefix. The independent stages' extrema give an additive bound. The fine stage contributes two eight-dimensional lattice subvectors. First use the earlier quotient bound on the first eight coordinates and the complete public table for the other eight. The projector uses the stock codebooks in hertz after applying their coordinate-specific standard deviations. With the safety-net selected, add the public fixed mode mean, sort the frequencies and apply the stock 70 Hz separation to both interval boundaries. Sorting and minimum-separation enforcement preserve componentwise ordering. The result on GENERIC and predictive VOICED frames describes only the additive correction. [Public table generator](tables.c) · [Interval calculation](estimate.py) · [Earlier lattice partitions](../endpoint-acoustics/README.md)

The first eight lattice corrections on the two broadcasts have 986 and 1,770 strict signs. Exhaustive extrema of the enclosed public subvectors reproduced all of the production reader's signs. There were also 928 and 1,619 coordinates constrained to be nonpositive or nonnegative while zero remained possible. Neither capture fixed any individual amplitude using these bounds. [Stock lattice comparison](lattice.json) · [Sign protocol](lattice-protocol.md)

## Speech quality

For each held-out source the causal pulse synthesizer used its original received excitation, donor training inputs and stable estimated LPC filters. The augmented model added the public residual centroid of the current frame and up to two contiguous preceding frames as acoustic inputs. A zero feature vector denotes a gap in the history. The same augmentation with shuffled target tuples within each exact mode tests the contribution of their timing. [Causal pulse synthesizer](../pulse-lpc-waveform/README.md) · [Results](waveform.json)

| Whole-recording eSTOI | Previous pulse LPC model | Public centroid | Shuffled centroid |
| --- | ---: | ---: | ---: |
| Hyun, Korean | 0.0564 | 0.0680 | 0.0606 |
| During Music | 0.2226 | 0.2249 | 0.2189 |
| With a Flower | 0.2127 | 0.2124 | 0.1991 |
| Anticipation | 0.2460 | 0.2456 | 0.2392 |

The centroid improved whole-recording eSTOI over its timing control on all four sources. Median eSTOI was 0.2187, with a paired median gain of 0.0010 over the existing model and 0.0069 over the shuffle. The registered thresholds were 0.02 for a material gain and 0.60 for a demonstration on the Korean recording and across recordings.

## Both halves of the lattice

EVS splits one ordinal into a quotient and a remainder by a fixed public divisor for each layout. To refine the first eight acoustic coordinates, count admissible ordinals below each successive quotient boundary from the received bit mask. Differences give the weight of each public subvector. For the last eight coordinates, take minima, maxima and means over circular shifts of the public subvector table, one shift per unavailable binary place modulo the divisor. Offset the resulting table by the received bits' modular contribution. This gives the extrema and uniformly weighted mean of the acoustic coordinates without selecting an ordinal. Rows whose enclosing interval admits a reserved ordinal keep the first study's bounds. [Arithmetic and input assumptions](marginal.py) · [Registered marginal test](marginal-protocol.md)

| Diversity projection | Frames refined | Lower-half coordinate ranges narrowed | Upper-half coordinate ranges narrowed |
| --- | ---: | ---: | ---: |
| 3205 kHz | 2,979 | 2,327 | 2,168 |
| 6140 kHz | 6,487 | 5,616 | 6,744 |

All 150,128 independently traced lattice coordinates on open speech fell in the refined bounds. All four traced PCM hashes matched. On the broadcast samples the tighter ranges leave every individual amplitude unresolved, and they preserve the earlier counts of strict signs. On the development data the lower-half centroid error fell from 83.784 to 83.760 Hz. The upper-half error changed from 100.175 to 100.185 Hz. Using these acoustic features gave median eSTOI 0.21853, with 0.06798 on Korean. The same within-mode shuffle gave a median of 0.20900. The paired median change relative to the simpler public centroid was −0.00007. [Per-source and per-capture results](marginal.json)

## Reproduction

From the repository root, use the project's Python environment, GCC, the named stock TS 26.443 source tree, four open A1 streams and the original synthesis-filter trace cache. The stock runs each use a fresh temporary directory and verify the pinned PCM hashes. The RF check expects the 3205 and 6140 kHz diversity output directories under `work/dec02-pitch/`. Other base paths for that check can be passed with `--receiver`. Independent runs reproduced the physical, waveform and marginal receipts byte-for-byte. The sign-only study also reproduced every development and radio count.

```sh
s=examples/dec01/direct-acoustics/lsf-codebook-intervals
python "$s/test_intervals.py"
python "$s/test_marginal.py"
python "$s/check.py" /tmp/lsf-codebook-physical.json
python "$s/lattice.py" /tmp/lsf-codebook-lattice.json
python "$s/waveform.py" /tmp/lsf-codebook-waveform.json
python "$s/marginal_score.py" /tmp/lsf-codebook-marginal.json
cmp "$s/physical.json" /tmp/lsf-codebook-physical.json
cmp "$s/lattice.json" /tmp/lsf-codebook-lattice.json
cmp "$s/waveform.json" /tmp/lsf-codebook-waveform.json
cmp "$s/marginal.json" /tmp/lsf-codebook-marginal.json
```
