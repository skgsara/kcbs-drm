# Korean recognition on the development recordings

The new loss produced **1,238 Korean character edits against 1,308 manual reference characters** (94.65% character error rate), nine more edits than the prior and five more than matched continuation. It saved three edits against the within-mode shuffle. The registered minimum of 26 saved edits against each trained comparison was missed. All prior per-speaker edit counts, 16 time-bin counts, prefix histories and prior timed hypotheses reproduced. [Individual bins and hashes](lexical.json)

| Model condition | Recognized characters | Character edits | Character error rate |
|---|---:|---:|---:|
| Calibrated prior | 835 | 1,229 | 93.96% |
| Matched eSTOI continuation | 864 | 1,233 | 94.27% |
| Recognizer-feature loss | 840 | 1,238 | 94.65% |
| Within-mode shuffled correction | 824 | 1,241 | 94.88% |

The comparison uses eight 60-second Seoul recordings and a fixed, unconstrained Vosk small Korean 0.22 recognizer. The acoustic-model archive hash and extracted file bytes are checked by the earlier offline recognizer. For each of the 32 speaker–condition pairs, a new process starts with that same model. The first three calls recognize the speaker's clean input, earlier duration-trained baseline WAV and earlier spectral-MSE WAV, in that order. The fourth call recognizes the assigned current condition. Each of these calls creates a new Kaldi recognizer instance for the same acoustic model. This preserves Kaldi’s process-wide dither history and places all four conditions at the ordinal previously occupied by the calibrated waveform model. Up to four independent processes run at a time. [Frozen protocol](protocol.md) · [Earlier recognizer and call order](../open-korean-recognition/waveform-objective/lexical.py)

The recognition stage verifies the complete seal of 36 WAVs. The eight one-minute interviews supply the lexical trial; the separate Hyun reading is included in the waveform seal. The recognizer uses no manual text, vocabulary list or candidate labels. All 32 timed hypotheses are written to one immutable file under the work directory before the scoring stage reads the annotation archive. Only their hashes and the counts appear in the published receipt. Every speaker’s three prefix outputs and the calibrated prior are checked against the old timed-token hashes. Reference tier hashes, the eight prior WAV hashes, all 16 prior edit bins and the prior pooled counts must also reproduce. [Implementation](lexical.py)

The scorer uses the historical manual word tier, NFC-normalized Hangul syllables and two fixed 30-second bins per speaker. The midpoint of each recognized token selects its bin. The original marked exclusion intervals and Levenshtein cost are retained. Edits are summed over the 16 bins, and the denominator is the manual character count. The lexical gate requires the candidate to save at least 26 edits separately against the calibrated prior and the matched eSTOI continuation. These already-scored interview recordings are development evidence for the new loss.

```sh
d=examples/dec01/direct-acoustics/recognizer-features
w=work/dec02-spectrum/recognizer-features
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$d/lexical.py" recognize "$w" "$w/lexical-tokens.json" --workers 4
python -B "$d/lexical.py" score "$w" "$w/lexical-tokens.json" --output "$w/lexical-check.json"
cmp "$w/lexical-check.json" "$d/lexical.json"
```
