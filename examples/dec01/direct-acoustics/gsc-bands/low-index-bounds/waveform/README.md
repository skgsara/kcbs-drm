# Calibrating the GSC excitation bounds against a signed speech carrier

The joint GSC constraints measurably changed the signed output but did not improve intelligibility against the matched marginal control. Across two independently timed 19-second November 28 primary passages, the average eSTOI difference between joint and marginal was **−0.00000036 on full AM** and **−0.00000020 on the lower sideband**. Both held reading cohorts had median eSTOI change zero. The inferred aggregate excitation already satisfied the certified RMS interval on every eligible word. The registered playback test failed. [Held outcomes](results.json) · [Paired control comparisons](contrasts.json)

## Held signal and speech results

| November 28 primary measure | 57–76 s | 95–114 s |
| --- | ---: | ---: |
| Eligible INACTIVE words | 130 | 109 |
| Full AM eSTOI, signed baseline | .303323 | .257769 |
| Full AM eSTOI, joint treatment | .302552 | .259698 |
| Full AM eSTOI, marginal control | .302540 | .259710 |
| Full AM eSTOI, displaced control | .302567 | .260287 |
| Lower sideband eSTOI, baseline | .307552 | .259598 |
| Lower sideband eSTOI, joint treatment | .306640 | .261617 |
| Eligible eight-band PCM RMSE against full AM, baseline → joint (dB) | 16.44 → 15.05 | 18.65 → 16.53 |

The mean primary eSTOI gain over baseline was +0.00058 on full AM and +0.00055 on the lower sideband, below the required +0.005. The four ancillary panels gave +0.00015 and −0.00026 respectively, weighted by duration. Displacing the correction in time slightly improved both primary averages over the joint treatment. Each AM panel uses the existing receiver clock. The acoustic band error uses a single RMS alignment to the same original baseline for the whole panel. The real broadcast has no independently known stock GSC word. [Both references, all six panels and seven treatment arms](results.json)

| Held speech measurement | KSS, 32 readings | FLEURS, 24 readings |
| --- | ---: | ---: |
| Signed treatment, absolute median eSTOI | .47720 | .34590 |
| Paired median change from baseline | 0 | 0 |
| Readings improved | 3 | 2 |
| Readings reaching eSTOI 0.60 | 0 | 0 |
| Stock excitation RMSE, inferred joint / marginal (dB) | 3.628 / 3.748 | 3.103 / 3.261 |
| Stock excitation RMSE, raw carrier proxy (dB) | 3.553 | 3.171 |
| Eligible signed PCM band error, baseline → joint (dB) | 20.98 → 25.67 | 14.17 → 17.11 |

The joint codebook structure helped predict the actual stock excitation compared with independently weighting each band. That difference did not survive transfer to the measured signed speech. The interval-only arm equaled the raw proxy in excitation space because clamping never activated. [Per-reading outcomes, excitation errors and PCM band errors](results.json)

Only 560 of 1,754 eligible KSS words and 764 of 1,513 eligible FLEURS words fell inside annotated utterances. They covered 10 of 32 KSS readings and 13 of 24 FLEURS readings. On those words the joint adjustment increased signed eight-band error from 12.05 to 15.17 dB for KSS and from 8.76 to 8.96 dB for FLEURS. The remaining eligible words fell in padding between utterances. This limits what the whole-reading medians measure. [Word counts and within-utterance errors](exposure.json)

## What the experiment measured

For every eligible 20 ms INACTIVE word, the first ridge regression estimates the eight stock excitation levels from the signed carrier’s eight band levels, the transmitted GSC mean and the branch. Training subtracts the transmitted mean from each stock excitation target. The second ridge regression learns how the carrier and excitation targets predict the difference between the carrier and the same speaker’s decoded speech band levels. A whole-source RMS adjustment aligns the training and scoring targets with the signed carrier. At inference, all inputs come from the existing signed IQ receiver.

The joint treatment scores each compatible four-band codebook row by its squared distance from the predicted excitation. It averages the resulting target **power** over those rows. This keeps each band in its scalar interval and the eight-band weighted RMS inside the certified joint interval. The average need not equal one transmitted vector. The fitted transfer converts the resulting excitation estimate into eight spectral gains capped at ±6 dB. A 640-sample transform retains the signed carrier phase and tapers each change to zero at the word edges. Every unsupported signed sample is preserved. [Model](model.py) · [Protocol](protocol.md) · [Underlying hard bounds](../README.md)

The comparison with scalar marginals uses the same numbers for each band but drops their within-vector association. A second control independently permutes the four table columns, preserving each scalar marginal while changing the associations. The hidden-selector arm retains the exact transmitted mean and allows all 64 and 32 codebook rows in the two groups. The interval arm simply clamps the unconstrained proxy’s aggregate into the true joint interval before applying the same learned transfer. The broad-gain arm matches the actual rendered treatment’s eight-band RMS as closely as the ±6 dB ceiling permits. The displaced arm shifts the complete gain vectors among eligible words in each source, within branch and 5 dB transmitted-mean bins. [Signed output hashes and active-word counts](forecast.json)

Each studio fold excluded one entire speaker. Ridge fitting weighted each source by the reciprocal of its eligible count, with a denominator floor of 100 to limit the influence of sparse speakers. The eight speakers yielded 272, 245, 889, 461, 175, 393, 3 and 266 eligible words respectively. Development chose a 1.5 dB proximity temperature and unit rendering strength. Baseline-to-joint eligible PCM band RMSE improved for all eight speakers. The median speaker RMSE went from 8.762 to 5.742 dB. Scalar-marginal and hidden-selector treatments reached 5.736 and 5.743 dB. Only three speakers favored joint over marginal and four favored joint over hidden selectors. [Source-excluded errors](development.json)

All three external forecasts were sealed before held scoring. The joint treatment changed 1,752 of 1,754 eligible KSS words, 1,406 of 1,513 FLEURS words and all 3,326 eligible November 28 radio words. Changing only from the marginal to the joint calculation altered 411,187 signed radio samples across 2,780 words. No input gap acquired a nonzero sample. No received treatment word needed the local limiter. The raw excitation RMS fell within the true interval on every eligible studio, KSS, FLEURS and radio word, so the standalone hard-clamp arm applies only the learned transfer. The measured level-control mismatch on the radio had median 0.0018 dB and 95th percentile 0.0059 dB. [Development controls](development.json) · [Complete signed forecast](forecast.json)

## Reproduction

The original signed 4 kHz harmonic receiver, earlier studio fixtures, continued stock corpus streams and registered November 28 sidebands are required. Run from the repository root.

```sh
lab=examples/dec01/direct-acoustics/gsc-bands/low-index-bounds/waveform
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$lab/train.py"
python -B "$lab/freeze.py"
python -B "$lab/evaluate_playback.py"
python -B "$lab/summarize.py"
python -B "$lab/cohort_words.py"
```

The signed forecast stores complete PCM hashes for each arm and sparse, lossless replacement words in `work/dec02-spectrum/gsc-low-index-bounds/waveform`. Reconstruct each complete 32 kHz mono waveform by inserting the signed replacement rows into that arm’s identified baseline. The two radio excerpts use lossless 16-bit FLAC. [57–76 s](nov28-57-76.flac) · [95–114 s](nov28-95-114.flac) · [Scoring implementation](evaluate_playback.py)
