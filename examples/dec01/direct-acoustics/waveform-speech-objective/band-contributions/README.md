# Where the waveform-trained speech estimate changes eSTOI

The five lowest third-octave channels gained eSTOI contribution on **all eight authored Seoul recordings and both fixed November 28 broadcast intervals**. On air, the 150–378 Hz center frequencies contributed +0.00831 and +0.00949 to whole-score gains of +0.00963 and +0.00790. The five highest channels also gained as a group on all ten recordings or passages. Inside that group, the **3810 Hz center lost contribution on all ten**, with changes of −0.00416 and −0.00099 on air and a median of −0.00212 across the eight Seoul speakers. [Protocol fixed before band scoring](protocol.md) · [All 15 channels and whole-score checks](result.json)

The estimates are the duration-trained baseline and the calibrated waveform-trained receiver. The two broadcast references come from a separately received AM channel. The same previously measured −5.28546875 s reference offset was applied without adjustment. On the authored recordings each native receiver prediction was compared with the stock decoder output from that recording’s complete sender stream. [Published broadcast scores](../../../../receiver-control/estimated-speech/waveform-scores.json) · [Authored IQ scores and receipts](../level-calibration/fresh-eight.json)

| Registered center-frequency group | 57–76 s AM | 95–114 s AM | Median Seoul paired change | Seoul gains | 57–76 s AM shifted | 95–114 s AM shifted |
|---|---:|---:|---:|---:|---:|---:|
| 150–378 Hz | +0.00831 | +0.00949 | +0.01553 | 8/8 | +0.00511 | +0.00487 |
| 476–1200 Hz | +0.00015 | -0.00435 | +0.00437 | 8/8 | -0.00157 | +0.00056 |
| 1512–3810 Hz | +0.00117 | +0.00276 | +0.00528 | 8/8 | -0.00167 | +0.00032 |

The middle group gained on every authored recording, had a near-zero change on the first broadcast interval, and declined on the second. At individual centers, 150–238 Hz, 1512 Hz, and 2400–3024 Hz gained on all ten. No other center shared the strictly positive or negative direction over all ten. The largest low-band rise also appeared in part under the wrong timing. After a five-second circular shift, the low group still contributed +0.00511 and +0.00487. The correctly timed low-band change exceeded those values by +0.00320 and +0.00462. Both shifted whole scores remained negative for each model.

![Paired change in eSTOI contribution at each frequency, across eight speakers and the two matched AM intervals](band-shifts.png)

## Paired changes on individual recordings

Each cell is a change in **whole-score eSTOI units**, summed over the indicated center frequencies. The low, middle and high contributions sum to the whole change on each row. The final column compares the same spectral model and carrier before and after recalibrating the overall output gain. Both sides of that comparison use the published symmetric PCM16 delivery law.

| Source | Low | Middle | High | Whole | Whole, gain change alone |
|---|---:|---:|---:|---:|---:|
| s05 | +0.013067 | +0.004201 | +0.001632 | +0.018899 | +0.000048 |
| s10 | +0.021631 | +0.005469 | +0.005579 | +0.032679 | +0.000196 |
| s15 | +0.016485 | +0.009660 | +0.018189 | +0.044334 | +0.000151 |
| s20 | +0.014581 | +0.000161 | +0.004979 | +0.019721 | +0.000001 |
| s25 | +0.019128 | +0.009145 | +0.011929 | +0.040202 | +0.000081 |
| s30 | +0.011580 | +0.003424 | +0.002005 | +0.017010 | -0.000082 |
| s35 | +0.014231 | +0.004368 | +0.008133 | +0.026732 | -0.000171 |
| s40 | +0.016590 | +0.004366 | +0.002838 | +0.023794 | +0.000229 |
| 57–76 | +0.008314 | +0.000146 | +0.001169 | +0.009629 | +0.000587 |
| 95–114 | +0.009495 | -0.004353 | +0.002756 | +0.007898 | -0.000749 |

Changing the gain on the fixed waveform-trained estimate from 2.37478 to 1.60608 produced a median whole-score change of +0.000065 across the eight speakers, with largest absolute change 0.000229. On air the gain-only change was +0.000587 and −0.000749. The net improvements over the duration baseline were considerably larger. The amplitude calibration also affects which samples clip. [Previously fixed gain and calibration](../level-calibration/README.md)

## How the decomposition was checked

PySTOI resamples both signals to 10 kHz, excludes frames on the reference silence rule and normalizes every 15-channel, 30-frame segment across time and across frequency. The contribution of channel *j* is the sum of the products of the normalized reference and estimate in that channel, divided by the number of segments times 30. Negative contributions are possible. Because the normalization uses all channels together, these values describe how the whole score is assembled. They cannot be interpreted as independent narrowband listening scores or as proof of intelligible words.

The staged comparisons used all eight specified one-minute recordings and both disjoint 19-second intervals. All 28 available published full scores reproduced exactly, including the five-second shifted broadcast controls. Across all 36 decompositions, the channel sum differed from the unmodified PySTOI calculation by at most 2.8 × 10⁻¹⁶. The other eight checks use the old-gain diagnostic on the newer Seoul recordings, for which no prior whole score was published. A separate reduction of the saved per-center values confirmed all 28 reference scores, all source and interval memberships, and all reported direction counts; its largest reconstruction difference was 3.8 × 10⁻¹⁶. Both broadcast clips come from one recording. The reported sign counts describe these sources. [Numerical reconstruction and gain control](measure.py)

From the repository root, use the published native waveform replays, sealed authored predictions and the same stock EVS decoder.

```sh
d=examples/dec01/direct-acoustics/waveform-speech-objective/band-contributions
w=work/dec02-spectrum/waveform-speech-objective/band-contributions
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$d/measure.py" "$w" "$w/replay.json"
cmp "$w/replay.json" "$d/result.json"
MPLBACKEND=Agg python -B "$d/plot.py" "$d/result.json" "$w/band-shifts.png"
```
