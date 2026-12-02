# Absolute speech-filter frequencies across adjacent KCBS words

The receiver reports absolute intervals for **1,905 speech-filter endpoints at 3205 kHz and 3,960 at 6140 kHz** from the individual IQ recordings. Of those, 1,634 and 3,117 depend on transmitted information in the previous word. The longest continuous intervals cover 26 and 79 words, or 0.52 and 1.58 seconds. Each endpoint bounds all 16 line spectral frequencies (LSFs) of the 12.8 kHz EVS synthesis filter. [Stock and broadcast coverage](physical.json) · [Normal receiver exports](portable.json)

| Three-pass projection | VOICED safety-net | Consecutive GENERIC | VOICED with bounded predecessor | Total |
| --- | ---: | ---: | ---: | ---: |
| 3205 kHz | 271 | 1,114 | 520 | 1,905 |
| 6140 kHz | 843 | 1,810 | 1,307 | 3,960 |

For GENERIC speech the stock endpoint predictor uses the fixed mode mean plus one third of the previous moving-average memory. A GENERIC word places its dequantized additive residual into that memory. Two consecutive supported GENERIC words therefore bound the second word's endpoint independently of earlier state. VOICED safety-net speech uses a fixed predictor. A contiguous VOICED autoregressive word applies a public coefficient to the preceding endpoint in each coordinate. The receiver propagates inclusive intervals through these operations, the current residual, sorting and the stock minimum 70 Hz spacing. It starts anew at a timeline gap, an unsupported layout, or a quotient interval that includes a reserved codeword. This last condition makes the count of safety-net anchors more conservative than the earlier single-word study. [Stock calculation and coverage](prepare.py) · [Single-word codebook analysis](../lsf-codebook-intervals/README.md)

The resulting absolute ranges still span many possible speech sounds. On the two radio captures the median widths for the first eight coordinates in the GENERIC-pair branch were 1,179 and 1,145 Hz with the original public-table calculation. The autoregressive branch had widths of 2,006 and 2,038 Hz. These are ranges on the vocal-tract synthesis filter’s line spectral frequencies. The estimates examined below have an additional, separately measured acoustic error.

## Receiver output and numerical checks

The normal receiver's `direct_lsf_endpoint_bounds.file` points to a sparse NumPy archive. Each retained row contains `ticks`, `slots`, `mode_octets`, an `origin` code and two unsigned 16-bit rows `lower_hz` and `upper_hz`, each with 16 inclusive limits. Origin 1 denotes safety-net, 2 consecutive GENERIC words, and 3 a bounded autoregressive predecessor. The normal report includes counts for each origin and the total number of coordinate intervals. [Reader](../../../../scripts/evs_lsf_endpoint_bounds.py)

The only receiver lookup occupies 30,768 bytes. It summarizes public codebook populations by outward-rounded minima and maxima, using 64 consecutive ranks per low-subvector block. The full codebooks and a stock EVS installation are used only to regenerate the table and to check the traces. On the two diversity projections, this representation widened the research intervals by a median 3.55 and 3.61 Hz and a 95th percentile of 8.55 and 9.15 Hz respectively. The fine and portable methods gave identical slot coordinates and origin counts. All 91,472 measured stock endpoint coordinates were within the portable intervals. Another 213,440 stock coordinates were checked with varied reception masks, full open development words, and artificial gaps. Replacing every unavailable input octet left the receiver outputs identical. [Derived table generator](build_bounds.py) · [Independent checks](check_portable.py) · [Stock and portable receipts](portable.json)

## Acoustic endpoint and resonance estimates

Over 9,383 held-out speech words, an independent single-word estimator gave **180.67 Hz** pooled endpoint RMSE. Adding the physical anchor gave 180.08 Hz. Using the donor-trained rate of change and the actual adjacent received frames reduced error to **173.38 Hz**. Smoothing the same anchor with zero assumed change gave 175.32 Hz and shuffling the predicted changes within each exact pair of mode octets gave 178.20 Hz. All four recordings improved with the ordered trajectory. The 4.04% pooled reduction fell short of the registered 5% criterion for a waveform test. [Folds and matched controls](results.json) · [Registered protocol](protocol.md)

| Held-out recording | Independent LSF error | Ordered LSF error | Median first / second resonance error on PCM, independent | Median first / second resonance error on PCM, ordered |
| --- | ---: | ---: | ---: | ---: |
| Hyun, Korean | 161.5 Hz | 153.0 Hz | 159 / 995 Hz | 148 / 937 Hz |
| During Music | 209.2 Hz | 204.0 Hz | 125 / 458 Hz | 114 / 443 Hz |
| With a Flower | 189.1 Hz | 182.7 Hz | 158 / 626 Hz | 162 / 651 Hz |
| Anticipation | 196.2 Hz | 188.8 Hz | 76 / 880 Hz | 72 / 798 Hz |

The two resonances are the first two upper-half-plane LPC poles satisfying the registered frequency and bandwidth limits. The PCM comparison uses independent autocorrelation LPC estimates on 30 ms windows at the ends of periodic VOICED words. There are 2,805 windows with two qualifying PCM poles. Poles of a smoothed filter can disappear or move in frequency. The receipt reports the counts of unmeasurable synthesized poles and scores them at the registered missing-pole penalty. These windows have no vowel or phoneme labels.

A separate estimator learned the two frequencies directly on donor PCM, minimizing median absolute error. One word's public acoustic features gave pooled F1/F2 errors of **101.1/424.0 Hz**. Using the fixed donor medians gave 116.8/424.0 Hz. Including the ordered neighbors' features gave 105.4/432.5 Hz, while shuffling only the neighbor features gave 106.6/442.7 Hz. The model using one word came within both 100 Hz of F1 and 200 Hz of F2 on 9.2% of windows. The ordered context did so on 7.7%. Second-resonance estimation remains inaccurate by either method. [Resonance protocol](resonance-protocol.md) · [Results and counts](resonance.json)

## Replay

From the repository root use the stock source in `work/ref/evs/src/c-code`, the four named A1 files, their existing stock filter-trace cache and the current 3205 and 6140 kHz receiver projections. The production reader itself uses NumPy and the versioned population summary. Choose fresh work paths.

```sh
s=examples/dec01/direct-acoustics/lsf-trajectory
w=work/lsf-trajectory-replay
mkdir -p "$w"
python "$s/prepare.py" "$w/inputs" --receivers work/dec02-pitch
python "$s/study.py" "$w/inputs" "$w/results.json"
python "$s/resonance.py" "$w/inputs" "$w/resonance.json"
python "$s/check_portable.py" "$w/inputs" "$w/portable.json"
python "$s/build_bounds.py" "$w/evs_lsf_endpoint_limits.npz"
cmp "$s/physical.json" "$w/inputs/physical.json"
cmp "$s/results.json" "$w/results.json"
cmp "$s/resonance.json" "$w/resonance.json"
cmp "$s/portable.json" "$w/portable.json"
cmp scripts/evs_lsf_endpoint_limits.npz "$w/evs_lsf_endpoint_limits.npz"
python "$s/test_trajectory.py"
python scripts/test_evs_lsf_endpoint_bounds.py
```
