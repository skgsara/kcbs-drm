# Recovering a signed component at 2.0–2.4 kHz from broadcast IQ

The November 28 KCBS IQ fixes a nonzero signed component of the EVS unit excitation shape in **2,296 words**. Each word lasts 20 ms. Its frequency range is 2.0–2.4 kHz, where the codec uses three pulses spread over sixteen DCT-IV bins. Every pulse vector compatible with the received bits has exactly the same projection in the recovered direction. Its actual gain and the other directions still affect the audible waveform. On independent AM, signed cosine was +0.0630 and −0.1009 in the two primary passages. [Field registration](protocol.md) · [Exact integer proof](projection-audit.json) · [Independent AM comparison](am.json)

The received 56-bit range prefix normally leaves eighteen bits unresolved. The reader enumerates the possible forward states, tracks the three subsequent uniform-index decisions and intersects them with the carried trailer bits. The stock per-frame error state can replace an impossible rank with zero, which the reader also includes whenever reachable. The radio supplied the complete expected receipt mask on all 2,748 two-subframe INACTIVE words. In the 2.0–2.4 kHz group, combining both ends reduced the median candidate count from 172 to 12 (range 6–12). The 1.6–2.0 kHz vector narrowed from a median 11,008 candidates to 256. [Native rank counts for all six band/layout combinations](prefixes.json)

| Physical band on two-subframe words | Words proving an empty bin | Certified empty positions | Words with exact nonzero signed component |
| --- | ---: | ---: | ---: |
| 1.6–2.0 kHz | 1,925 | 3,456 | 0 |
| 2.0–2.4 kHz | 2,729 | 8,967 | 2,296 |

No individual nonzero bin was fixed in either group. For each feasible unit vector `u`, the common projection `v` obeys `u · v = v · v`. Across all 2,748 words, the mean recovered fraction of squared unit-shape energy was 0.06171 and the maximum was 0.29355. An integer rank test certified existence independently. A separate least-squares calculation recovered each projection to a maximum component difference of 2.30 × 10⁻¹³. Direct cosine synthesis reproduced all 486,400 samples of the two 19-second examples. They retain original word timing and use a fixed gain so the contribution can be heard. [57–76 s unit excitation](nov28-57-76-exact-shape.wav) · [95–114 s unit excitation](nov28-95-114-exact-shape.wav) · [Energy and coverage](sealed.json)

The stock decoder agreed on all 30,000 complete synthetic subvector ranks, including 921 fallback outcomes. On eight authored inputs, the 27,849 passive stock subvectors, their ranks and their pre-noise mapped shapes agreed with the constraints. Of these subvector observations, 3,630 had a nonzero common signed projection. Their worst projection identity residual was 7.22 × 10⁻¹⁵. [Unmodified public decoder comparison](stock-control.json) · [Authored batch](stock-batch.json)

## Broadcast sound at fixed timing

| Native passage | Exact 2.0–2.4 kHz words | Their signed AM cosine | Magnitude score, trailer only / full prefix |
| --- | ---: | ---: | ---: |
| 57–76 s | 89 | +0.0630 | 0.06264 / 0.06608 |
| 95–114 s | 66 | −0.1009 | 0.06256 / 0.06645 |
| 76–95 s | 150 | +0.0083 | 0.06258 / 0.06690 |
| 6–12 s | 22 | −0.0460 | 0.06261 / 0.06332 |

The magnitude score is the dot product of normalized bin energies. It uses all supported words for that band, including words with a zero signed projection. Frequencies fit the AM spectrum better than the trailer-only estimate on all four passages. Signed orientation varied across the passages. These observations establish an excitation-stage quantity and supply no verified programme words. [Half-sequence and five-second controls](am.json)

## Run from one recording

Use the project Python environment, patched Dream, a C compiler and the project's public EVS source tree. Supply the recording as the sole signal input. The research command builds the public three-pulse codebook, runs the normal receiver, and writes `affine.npz`, a native-clock unit-shape WAV for each contiguous received span, and a receipt. It skips prefix patterns with more than eighteen unresolved forward bits. [Receiver and required inputs](single_iq.py)

```sh
OPENBLAS_NUM_THREADS=1 python -B examples/dec01/direct-acoustics/gsc-inactive-spectrum/range-prefix/single_iq.py \
  work/dec02-spectrum/simulcast-validation/6140-12k.cf32 work/nov28-exact-band \
  --sample-rate 12000 --dream work/dream-clear-control/dream
```

To reproduce the six-vector validation, build the [stock tables](../backward-residues/build.py), then run `probe.py`, `stock_check.py`, `certify.py`, `check_batch.py`, `audit_projection.py` and `compare_am.py` in this directory. The validation uses the pinned authored and AM study fixtures after the native seal.

The one-command November 28 replay consumed 3,600,000 IQ pairs and reproduced all 2,296 supported coordinates and 3,799,040 unit-shape PCM samples. On the two originally supplied IQ recordings the command recovered the component in 933 native words at 3205 kHz and 837 at 6140 kHz. Edogawa supplied 1,168 words. The short November 27 3205 kHz music recording supplied zero eligible words. Every sample and phase estimate on these replays came from its respective IQ or the public fixed codebook. [November 28 all-sample verification](single-iq.json) · [Original and independent capture coverage](cross-iq.json)

On November 28, the public EVS pairwise noise fill leaves the post-gain polarity unresolved on all 2,296 signed unit-shape words, including 177 independently identified noise-seed resets. With complete fields on eight authored inputs, the same equations reproduced all sixteen stock difference-excitation coefficients on 4,340 words. [Gain, noise and adaptive-excitation controls](gain/README.md)
