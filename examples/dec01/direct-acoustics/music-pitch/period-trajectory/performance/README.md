# Checking the November 27 estimated pitch against the 1991 record

The forecast from the 3205 kHz broadcast matched the strongest local repeat rate on the CD to within one semitone on **67.7%** of measurable frames. On 226 frames with direct TCX period observations, the agreement reached **91.2%**. Reading the period back from the signed oscillator waveform gave 67.0% and 91.6% respectively. The 6140 kHz forecast was byte-identical. No external performance entered either IQ forecast. [Measurements, shifted controls and input hashes](results.json) · [Listen to the IQ-only estimated repeat rate](../3205-repeat-rate.wav)

The CD is track one, *My Happy Country*, on the Wangjaesan Light Music Band’s 1991 release WJS-C-101. The source was identified in earlier work. We used only seconds 1.6–5.0 of the historical 30-second reconstruction to fit the performance clock. The fitted CD clock was 122.05319 seconds ahead with reversed polarity. The fixed offset then gave positive signed correlations of 0.789 and 0.749 on the two halves of the distinct 5.2–17.2-second target. The earlier work used external audio in preparing that historical reconstruction. This experiment compares the frozen single-IQ waveform directly to the original CD. [Registered comparison](protocol.md) · [Earlier source identification](../../../../../../docs/november-2026.md) · [Archive and album credits](https://archive.org/details/wangjaesangyongumaktan-che1chip)

The receiver tone tracked changes in pitch class with correlation 0.119 against the CD, above the 0.051 time-shift threshold and all incorrect transpositions, but below the registered 0.15 minimum. Dominant pitch class agreed on 17.3% of windows versus 14.3% at the time-shift threshold. The coarse music estimate gave −0.008 and 8.0%. The evidence establishes partial recovery of absolute repeat rates. Recognizable melody and programme-quality music remain open. [Exact pitch-class tests](results.json)

To reproduce, download the archived track-one FLAC, prepare the period forecasts in the default research work directory, then run the scorer from the repository root. It verifies the FLAC against the archive’s SHA-1, rebuilds the historical 30-second control with the stock decoder and asserts sample identity for the known excerpt. [Scoring script](compare_cd.py)

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/performance
OPENBLAS_NUM_THREADS=1 python -B "$study/compare_cd.py" track01.flac work/cd-pitch-score.json
```
