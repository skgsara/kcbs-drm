# Korean syllable-nucleus timing from November 28 broadcast IQ

**The receiver reproduced the timing of 247 of 299 acoustic syllable nuclei independently detected in both AM sidebands.** Across the 79 registered seconds, the pitch-treated receiver made 344 predictions. Precision was 0.718, recall 0.826 and F1 **0.768**. The strongest of 199 whole-panel false clocks scored 0.532 and the strongest of 199 local false clocks scored 0.541. The untreated waveform already scored **0.779**. The selected pitch treatment supplied no measured improvement to nucleus timing. [Scores and controls](results.json) · [Independent count](audit.json)

| DRM seconds | Two-sideband nuclei | Receiver predictions | Matched within 60 ms | F1 | Median timing error of matches |
| --- | ---: | ---: | ---: | ---: | ---: |
| 6–12 | 21 | 28 | 19 | 0.776 | 10.5 ms |
| 38–51 | 48 | 56 | 41 | 0.788 | 10.5 ms |
| 54–114 | 230 | 260 | 187 | 0.763 | 9.5 ms |

The upper and lower AM signals came from separately demodulated sidebands of the same 6100 kHz reception. Of 335 upper and 337 lower nuclei, 299 paired within 40 ms (F1 0.890). The original weighting of these sidebands reproduced the archived reference with zero maximum sample error. Against each side alone, the selected 6140 kHz IQ waveform scored F1 0.801 and 0.790. The rotated-pitch waveform scored 0.769 against the two-sideband consensus. Each of the three selected panels exceeded its 95th percentile under displacements within two-second blocks. The receiver consumed a single IQ recording. AM entered only in this offline comparison. [Receiver seal](receiver-seal.json) · [Complete receiver and donor times](events.npz) · [Both AM event tracks on the DRM clock](sideband-events.npz)

The follow-up first-phone onset estimator matched 243 of 295 two-sideband onset estimates. A separate formant test could not establish vowel openness or frontness under the local time controls. [Calibrated first-phone timing](onset/README.md) · [IQ-only CSV exporter and stereo marker excerpt](playback/README.md) · [Vowel resonance comparison](formants/README.md)

## Validation against annotated Korean speech

The Seoul Corpus supplied time-marked phonemes and a syllabified pronunciation tier. In each eligible pronunciation, the vowel interval's midpoint supplies the nucleus and its first phone supplies the consonant-inclusive syllable onset. Across eight held-out speakers, all 2,171 eligible words aligned to the phone tier, giving **5,135 syllables in 872.2 seconds of annotated lexical speech**. The detector ran on complete four-minute recordings. During scoring, its events were restricted to the same annotated words as the references. [Corpus and annotation format](https://www.openslr.org/113/) · [Registration](protocol.md)

| Held target | Precision | Recall | Pooled F1 | Median speaker F1 | Maximum local-shuffle F1 | Fixed-cadence F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Vowel nucleus midpoint, ±60 ms | 0.886 | 0.650 | 0.750 | 0.769 | 0.481 | 0.417 |
| Syllable first-phone onset, ±50 ms | 0.493 | 0.360 | 0.417 | 0.417 | 0.390 | 0.330 |

The onset detector missed the prespecified 0.55 median held-speaker F1. Its radio envelope rises scored 0.787 against AM rises, but the human-labelled control does not support a claim of recovered syllable starts. The nucleus result concerns syllable timing. The blind word check on these same 79 seconds recovered zero verified words. [Complete donor results](results.json) · [Word check](../voiced-recheck/README.md)

## Reproduction

Eight separate development voices selected a 70 ms minimum peak spacing, 1.5 dB minimum prominence and a threshold 30 dB below the 90th percentile of sonority in each recording. Sonority is energy between 250 and 3,500 Hz smoothed over time. The detector uses the waveform alone. Both the complete native outputs and the results for the other eight speakers were sealed before comparison with the held annotations or the AM sidebands. The audit independently counts matches through maximum-cardinality bipartite graphs. Broadcast syllable identities and human-labelled broadcast timings are unavailable. [All 27 development settings](development.json) · [Pulse detector](detect.py) · [Validation](validate.py) · [Independent verifier](audit.py)

```sh
study=examples/dec01/direct-acoustics/korean-ctc/multilingual-radio/continuous/syllable-timing
work=work/dec02-spectrum/multilingual-radio/continuous/syllable-timing
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/detect.py"
python -B "$study/validate.py"
python -B "$study/audit.py" "$work"
```
