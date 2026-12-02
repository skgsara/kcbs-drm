# Independent qualification of the static speech smoother

The six-band smoother increased eSTOI on **three of three English readings and 15 of 24 Korean FLEURS utterances**. Its median paired gain was +0.006011 on the readings and +0.001989 on FLEURS. The registered minimum on FLEURS was +0.002. One Korean utterance also exceeded the clipping limit. Both established November 28 broadcast results reproduced exactly. The smoother remains a study implementation, and no tested item reached the 0.60 speech threshold. [Protocol frozen before the new comparisons](protocol.md) · [Per-source and per-utterance results](results.json)

| Independent evaluation | Prior eSTOI | Static smoother | Common smoothing strength | Timing shuffle | Level only | Smoothed with original onset spans |
|---|---:|---:|---:|---:|---:|---:|
| During Music | 0.37202 | 0.37803 | 0.37747 | 0.36955 | 0.37203 | 0.37803 |
| With a Flower | 0.36880 | 0.37547 | 0.37438 | 0.36550 | 0.36880 | 0.37548 |
| Anticipation | 0.38470 | 0.38913 | 0.38851 | 0.37936 | 0.38470 | 0.38913 |
| Forced-SWB FLEURS, median of 24 | 0.32175 | 0.32126 | 0.31941 | 0.31335 | 0.32175 | 0.32114 |

The last row reports each arm's median. Comparing the same FLEURS sentence in both arms gives the positive paired median of +0.001989. Static smoothing exceeded the frequency-independent control by a median +0.000580 on FLEURS and +0.000623 on English. The respective gains over the timing shuffle were +0.007282 and +0.009765. The level-only difference was under 0.00001 from the original in both paired comparisons. Protecting the first 256 samples of each directly observed transition onset changed static scores by a median absolute 0.0000073 or less in both groups. [Scorer and control definitions](qualify.py)

| Replayed radio interval | Prior, aligned AM | Static, aligned AM | Static, five-second-shifted AM | Static minus prior at fixed timing |
|---|---:|---:|---:|---:|
| 57–76 s | 0.26131 | 0.26852 | −0.00486 | +0.00721 |
| 95–114 s | 0.20726 | 0.21251 | −0.01196 | +0.00524 |

All three A1 folds, all 24 FLEURS baseline scores and both radio scores reproduced their earlier estimates. The filter reduced whole-track RMS relative to the original estimate by 0.025–0.073 dB over these five clocks. The third FLEURS utterance had 2,554 of 253,440 samples newly outside the signed symmetric range before clipping (**1.00773%**, registered maximum below 1%). All other scored windows met that limit. The registered ±6 dB stock-level guard passed on every previously compliant result. The unchanged broadcast intervals corroborate the original acoustic association and provide no independent transcript verification. [Earlier calibration and radio study](../README.md)

## Source and mode coverage

| Source | 20 ms words | Smoothing-eligible GENERIC or VOICED words | Directly observed glottal onsets |
|---|---:|---:|---:|
| During Music | 2,284 | 1,473 | 5 |
| With a Flower | 2,412 | 1,354 | 30 |
| Anticipation | 2,422 | 1,805 | 32 |
| Forced-SWB FLEURS IQ | 15,660 | 9,446 | 268 |
| November 28 6140 kHz IQ | 14,840 | 8,018 | 274 |

The three English controls used their published, source-excluded 22-octet waveform folds from the open source encodings. The FLEURS and November 28 baselines came from actual IQ receiver outputs. All 15,660 forced FLEURS words, including all 14,700 that fall inside source utterances, use the SWB category. The original audio was sampled at 16 kHz and has a highest possible source frequency of 8 kHz. An earlier test on 32 naturally wideband KSS sentences from one speaker is reported separately. All 30 waveforms from this trial were frozen before opening the stock or AM scoring samples. The method uses the observed mode, six fixed donor coefficients and same-IQ delivered PCM. It reproduced across replacements of every other visible octet and an unsupported run passed through sample-for-sample. [FLEURS transmitter and provenance](../../../korean-readback/bandwidth-control/README.md) · [KSS source protocol](../../../kss-readback/protocol.md)

## Replay

Use the [source-excluded A1 waveforms](../../../waveform-speech-objective/level-calibration/README.md), both existing IQ replay directories and the previous [static fit and registered coefficients](../README.md). The script writes to a fresh `work/dec02-spectrum/formant-speech/follow-up/static-qualification/` directory.

```sh
study=examples/dec01/direct-acoustics/formant-speech/follow-up/static-qualification
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/qualify.py" seal --workers 2
python -B "$study/qualify.py" score
cmp "$study/results.json" work/dec02-spectrum/formant-speech/follow-up/static-qualification/results.json
```
