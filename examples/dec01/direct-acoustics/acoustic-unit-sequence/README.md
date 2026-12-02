# Inferring speech spectra from sequences of received EVS fields

A hidden Markov model trained on stock Korean speech improved the natural KSS readings and both tested KCBS broadcast passages. The first November 28 passage rose from 0.2613 to **0.2647 eSTOI** and the second from 0.2073 to **0.2136**. The forced-SWB FLEURS readings deteriorated, and none of the 64 authored observations reached 0.60. The model missed its registered transfer criteria and remains experimental. [Independent acoustic results](results.json) · [Protocol](protocol.md)

| Treatment | KSS, 32 readings | Forced-SWB FLEURS, 24 readings | Seoul, 8 speakers | Nov 28, 57–76 s | Nov 28, 95–114 s |
|---|---:|---:|---:|---:|---:|
| Released receiver | 0.3972 | 0.3217 | 0.3116 | 0.2613 | 0.2073 |
| **Full acoustic-state sequence** | **0.4108** | **0.3055** | **0.3068** | **0.2647** | **0.2136** |
| Independent frames, same field evidence | 0.4117 | 0.3148 | 0.3083 | 0.2646 | 0.2128 |
| Sequence using waveform evidence alone | 0.4068 | 0.3076 | 0.3055 | 0.2614 | 0.2101 |
| Sequence using fields shuffled within observed mode | 0.4047 | 0.3064 | 0.3060 | 0.2639 | 0.2125 |
| Fixed donor spectral correction | 0.3975 | 0.3204 | 0.3125 | 0.2596 | 0.2063 |
| Full sequence at fixed strength 1.0 | 0.4089 | 0.2983 | 0.3018 | 0.2605 | 0.2112 |

The first three columns show medians of each treatment's scores. Within the same reading or speaker, the full sequence gained **0.01574** median eSTOI over the released receiver on KSS (24/32 improved, paired 95% bootstrap interval 0.00927–0.02261) and **0.00578** on Seoul (7/8 improved, 0.00023–0.00930). It lost **0.00852** on FLEURS (8/24 improved, interval −0.01034 to 0.00022). On Seoul the paired gain and the difference between the two columns' medians have opposite signs. KSS contains natural 44.1 kHz readings from one speaker. FLEURS uses previously tested 16 kHz source speech with forced SWB signalling. The intervals describe these cohorts. [Per-source paired scores](results.json)

The true broadcast matches improved by 0.00335 and 0.00637. Moving the AM reference five seconds produced −0.01133 and −0.01348 respectively. The waveform-only model lost some of the full model's gain on both genuine broadcast passages. Independent frames performed close to the full sequence on both passages. Only Seoul showed positive paired differences over all three prespecified structural controls. The candidate met the eight-speaker ±6 dB level criterion, and the highest clipping fraction was 0.369% on the full FLEURS programme. The preregistered recognition check required the complete transfer criteria to pass. This trial therefore assigns no new recognized words.

## Replication on eight other natural Korean speakers

The same frozen filter was applied to 167 Common Voice clips from eight additional speakers. Whole-programme paired eSTOI gain was 0.00114 (5/8 improved, 95% interval −0.00296 to 0.00295). The model beat its waveform-only version on all eight and the within-mode shuffle on seven. It missed the 0.010 gain and none reached 0.60. Two mainly WB programmes also fell outside the ±6 dB level criterion. All 56 WAVs and eight posterior files reproduced in a separate run. The larger KSS gain did not replicate in this panel. [External-speaker replication](common-voice/README.md)

## Did it identify the stock acoustic units?

Each target programme was scored against unit assignments derived from the original full stock decode after all predictions were frozen. The KSS and FLEURS rows cover the full programme clocks including transitions and pauses, with 7,560 and 15,660 words of 20 ms. The Seoul column contains the median across the eight full 60-second speaker programmes. The unit labels identify broad spectral shapes.

| Per-word unit diagnostic | KSS | Forced FLEURS | Seoul median |
|---|---:|---:|---:|
| Most probable unit correct, full sequence | 19.26% | 8.08% | 14.95% |
| Most probable unit correct, independent frames | 16.67% | 7.18% | 14.38% |
| Most probable unit correct, waveform alone | 19.19% | 8.54% | 11.43% |
| Most frequent donor unit correct | 3.15% | 2.31% | 2.78% |
| Mean negative log probability of true unit, full sequence | 4.792 | 8.734 | 4.629 |
| Mean negative log probability of true unit, independent frames | 3.633 | 4.979 | 3.545 |

Sequence inference raised top-choice accuracy above independent frames in all three groups, while assigning lower average log probability to the actual unit. The class-balanced accuracies of the full sequence were 12.23%, 7.60% and 11.47%. Conditioning on physically received fields increased the ability to recover the true spectral class on the unseen Seoul speakers. That advantage did not consistently yield a higher intelligibility score. [Frozen posterior evaluation](units.json)

Two independent demodulations from the November 28 6140 kHz IQ returned service A00002, 744 native MSC rows, 2,976 CRC-checked packets and 14,840 contiguous 20 ms words. All seven signed WAVs covering 296.8 seconds and the complete native posterior arrays matched between the runs. The runtime used only the IQ and fixed model and receiver resources. A full repeat of acoustic scoring, including all eight stock EVS decodes, also gave the same score file. [RF and numerical verification](verification.json)
## What the receiver used

The 80 acoustic units are clusters of the first 24 mel cepstral coefficients of Korean stock EVS speech. They represent recurring spectral shapes and have no text or phonetic labels. The fit used 79,680 consecutive 20 ms words from sixteen independent Seoul recording-2 donors. It learned probabilities for moving between successive units, for the 36 spectral measurements from the received waveform and for the 42 codec categories. Six categories cover physically received endpoint and midpoint EVS filter fields. The other 36 are the nibbles of the remaining 18 carried octets. The exact mode octet also contributes evidence. A missing category contributes no field score.

For each received word, forward–backward inference assigns a probability to each unit using both adjacent speech and its measured fields. The model weights each unit's mean donor spectral error by that probability to estimate the correction. A 40 ms Hann analysis window and 10 ms synthesis hop apply it to the original complex spectrum. The receiver retains the original phase and frequencies above 12 kHz. It rescales low-band power to the uncorrected waveform at each hop. Independent-frame inference, inference from the waveform alone, randomized field timing within identical modes and a fixed donor mean were all measured at the same correction strength. [Code and waveform synthesis](model.py) · [Registered treatment definitions](protocol.md)

Training used native seconds 240–360 of each donor. Equal fitting spans left 4,980 words per voice. The smallest acoustic unit contained 287 donor words and the largest 3,063. A held-back 16-second sample per donor selected a strength of 0.75, raising mean donor eSTOI from 0.29010 to 0.29719. An independent repeat produced identical weights and fit receipt. Enumerating all 243 paths of a small hidden-state system reproduced its posterior to within 2.23 × 10⁻¹⁶. [Donor training](train.py) · [Numerical and RF verification](verification.json)

## Reproduce on November 28 radio IQ

From the repository root, with the pinned offline Dream, source assets and project Python installed, build the study's static weights once using `examples/dec01/direct-acoustics/acoustic-unit-sequence/train.py`. The following command takes the real IQ recording and a new output directory. It identifies service A00002, demodulates the packets and uses only received word fields to render the released carrier and model estimates. The current research reader requires one contiguous run of received word slots.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
PYTHONPATH=work/dec02-spectrum/vocoder-tools \
/workspace/.venv/bin/python -B examples/dec01/direct-acoustics/acoustic-unit-sequence/receiver.py iq \
  work/dec02-spectrum/simulcast-validation/6140-iq.wav \
  work/dec02-spectrum/acoustic-unit-sequence/new-radio-replay
```

The full research panel uses `receiver.py forecast`, then `units.py` and `score.py` with the same Python and thread settings. Each stage writes a new receipt and checks its upstream hashes. The waveform and posterior forecasts for all eleven sources close before the stock or AM evaluation starts. The eight withheld Seoul targets are independently decoded with the pinned stock EVS decoder. [Receiver](receiver.py) · [Acoustic scorer](score.py) · [Stock unit scorer](units.py) · [Replay checks](check.py)
