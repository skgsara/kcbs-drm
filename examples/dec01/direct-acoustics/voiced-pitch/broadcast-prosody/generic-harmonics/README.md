# Gain-conditioned GENERIC speech harmonics

On the November 28 IQ, the estimator added a periodic source to **1,898 words (37.96 s)** beyond the existing 3,150-word harmonic treatment. The two primary passages improved from **0.30332 to 0.31117** and from **0.25777 to 0.26600** in eSTOI against independent analogue audio. The added fundamental was unmeasurable in the signed waveform on all 20 reference-periodic added words in each passage. The experiment missed its pitch and coverage requirements for promotion. [Registered protocol](protocol.md) · [Complete quality and pitch scores](results.json)

| November 28 native time | Original 4 kHz speech | Added GENERIC | Rotated added frequencies | Native frequency hits / reference | Signed waveform hits / reference |
| --- | ---: | ---: | ---: | ---: | ---: |
| 57–76 s | 0.30332 | 0.31117 | 0.29632 | 18/20 | 0/20 |
| 95–114 s | 0.25777 | 0.26600 | 0.25565 | 17/20 | 0/20 |
| 6–12 s | 0.27031 | 0.27435 | 0.26728 | 3/4 | 0/4 |
| 38–51 s | 0.27976 | 0.28631 | 0.27318 | 15/19 | 1/19 |
| 54–57 s | 0.31089 | 0.30227 | 0.29353 | 1/1 | 0/1 |
| 76–95 s | 0.28873 | 0.29819 | 0.28765 | 22/24 | 2/24 |

The native column compares the codec-derived frequency to upper/lower AM consensus within 100 cents. The signed column measures output periodicity over 40 ms at the final subframe. Of 1,898 added 20 ms words, 1,028 stand alone between words without this added treatment. Sixteen of the first primary passage’s 20 measurable words were isolated, as were nine in the second. The baseline and frequency-rotation controls also produced zero signed matches on the two primary passages.

| Held Korean stock speech | Added words | Native hits | Signed hits, baseline / received / rotation | Median paired eSTOI change vs baseline | Readings improved |
| --- | ---: | ---: | ---: | ---: | ---: |
| KSS | 754 | 205/269 | 1 / 13 / 0 of 269 | +0.00244 | 20/32 |
| FLEURS | 2,085 | 715/778 | 0 / 135 / 15 of 778 | +0.00208 | 17/24 |

None of the 56 authored readings reached eSTOI 0.60. On FLEURS, 132 of the 135 signed hits came from the one-surviving-branch class. On KSS the split was four one-branch and nine estimated-branch hits. The November 28 candidate reached a peak of 31,456 in signed 16-bit PCM with unity gain. All held candidates preserved silent word intervals. [Frozen waveforms and native coverage](forecasts.json)

A four-fold, speaker-disjoint calibration on sixteen other Seoul talkers selected a gain-confidence cutoff of 0.35. The predictor uses observed joint-gain codebook constraints and the existing chronology-aware branch selector. It retained 6,970 of 17,712 donor candidate words and matched 3,277 of 3,579 measurable stock frequencies. On November 28, 968 added frequencies came from a single physically admissible branch and 930 from the estimated branch. [Calibration and donor hashes](training.json)

## Replay from raw IQ

With the project playback dependencies installed, run from the repository root using a fresh output directory. Supply raw complex-float IQ at 12,000 sample pairs per second and the finite-input Dream executable. The trained gain calibration is bundled in the study directory.

```sh
p=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/generic-harmonics
python -B "$p/receive.py" 6140-12k.cf32 generic-listening \
  --sample-rate 12000 --dream work/dream-clear-control/dream
```

The output contains the estimated speech WAV, native coordinates, frequencies, source class and calibrated confidence. The signed listening excerpts cover the two independent primary comparisons. [57–76 s](nov28-57-76-generic-speech.flac) · [95–114 s](nov28-95-114-generic-speech.flac) · [Clean single-IQ receipt](single-iq.json)

The development and held study can be rerun with its prior donor and reference caches using `fit.py`, `freeze.py` and `score.py`, in that order. The standalone listening command uses the normal receiver, the packaged local acoustic graph, gain parameters and public EVS field readers. The isolated check copies those runtime files to a fresh directory, runs the listening command on the sole input CF32, denies reads from the original checkout and checks the complete signed waveform against its pre-score hash. [Isolated verification](clean.py)
