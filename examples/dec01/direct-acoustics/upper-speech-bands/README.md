# Correcting the upper speech band

A three-band correction raised the 3810 Hz contribution to eSTOI on all eight independently received Seoul interviews. The median gain was 0.00205 against the packaged speech estimate and 0.00168 against the same corrections shuffled within each exact mode byte. Median whole-recording eSTOI changed by only +0.00028. On the independent full Korean reading, eSTOI rose from 0.32274 to 0.32484. Both versions remain below the 0.60 speech criterion. [Protocol](protocol.md) · [Individual voices, timing controls and levels](results.json)

The follow-up test used the separate 24-utterance FLEURS transmission. All 24 upper-channel and whole eSTOI scores improved against the shipped receiver. The median whole-score gain was 0.00569. Compared with an identical within-mode shuffle, the aligned correction lost 0.00017 median eSTOI and won on just 11 utterances. The gain on this mainly wideband fixture therefore provides no support for timing-specific recovery of new speech information. Playback continues to use the released coefficients. [Follow-up comparisons](readback.json) · [Encoder bandwidth and speech source](../korean-readback/README.md)

The predictor adds three bounded adjustments at mel centers near 3.68, 4.14 and 4.64 kHz. It was trained on 192 guarded blocks from 16 Seoul donor speakers, with identical capacity and training data in the equal-weight control. Four directional checks of the weighted waveform objective agreed to a maximum relative error of 1.40 × 10⁻⁹. For the readback, each of the three past/future contexts, the release’s 6,000-word processing chunks, its one-second margins and fixed gain were preserved. The resulting control WAV reproduced every byte of the packaged output before scores were calculated. [Fit and coefficient fingerprint](training.json)

From the repository root, use the pinned donor data and earlier receiver fixtures. Each stage writes to a fresh work directory or the existing stage’s output according to the protocol.

```sh
study=examples/dec01/direct-acoustics/upper-speech-bands
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/fit.py"
python -B "$study/evaluate.py" seal
python -B "$study/evaluate.py" score
python -B "$study/readback.py"
```
