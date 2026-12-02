# Estimating the 2.4–2.8 kHz speech band from similar EVS words

The received profile improved the estimated within-band magnitude against stock speech and both independent AM passages. On November 28, whole-passage eSTOI fell by 0.000010 on average and remained below 0.60. The listening criterion failed. [Frozen design](protocol.md) · [Source and model hashes](sealed.json) · [Per-source results](results.json)

For each eligible word, the forecast used its 32 nearest neighbours from 4,754 eligible words spoken by sixteen independent Seoul donors. The search used the public pulse profile, pulse count and contextual levels in three bands. The donor stock waveforms supplied frequency magnitudes and band gain. The forecast retained the received contextual waveform’s signs. The rotated control displaced the public profile within each pulse-count layout. The context-only control searched using the three contextual levels.

| Native interval | AM magnitude error, original / matched / rotated / context only | Signed AM cosine, original / matched | Whole-window eSTOI, original / matched |
| --- | --- | --- | --- |
| 57–76 s | 0.33590 / 0.26180 / 0.26741 / 0.26365 | −0.0162 / −0.0215 | 0.270317 / 0.270307 |
| 95–114 s | 0.34145 / 0.26544 / 0.26783 / 0.26645 | +0.0328 / +0.0276 | 0.214590 / 0.214579 |

Magnitude error is the mean squared Hellinger distance between the two normalized 16-bin power spectra. On 11 of 13 adequately covered authored transmissions, the matched estimate improved this error against all three controls. Across these sources the median improvement over the original was 0.07213. Signed band normalized squared error fell by 0.36123 and median eSTOI change was zero. The rendered treatment clipped zero samples. On both radio passages even the displaced control improved magnitude agreement. Matched profiles lowered magnitude error further, while the two signed waveforms agreed less with AM than the originals did. [57–76 s experimental waveform](nov28-57-76.wav) · [95–114 s experimental waveform](nov28-95-114.wav)

To reproduce using the pinned project study fixtures, run `forecast.py` before `evaluate.py` in this directory with the project Python and `OPENBLAS_NUM_THREADS=1`. Forecasts preserve every original 32 kHz sample outside the supported 20 ms words. [Forecast](forecast.py) · [Score](evaluate.py)
