# Korean speech-category timing on 6140 kHz DRM and 6100 kHz AM

The recognizer's **onset probabilities tracked the independent AM recording in both primary passages**. Their correlations were 0.110 and 0.102 after removing each stream's average category probabilities and its associations with volume, volume changes and speech activity. This is a descriptive pattern. The registered test required all three category families combined to agree in both passages. That test passed in the first passage and failed in the second. The study supplies evidence about the timing of model outputs; it identifies no particular spoken syllable or word. [Registered method](protocol.md) · [Full results](results.json)

| DRM interval | Onset | Vowel | Coda | Three-family mean | Mean against exchanged AM | Largest one-sided p for the mean across controls |
|---|---:|---:|---:|---:|---:|---:|
| 57–76 s | 0.110 | 0.031 | 0.115 | 0.085 | 0.008 | 0.00585 |
| 95–114 s | 0.102 | 0.002 | −0.059 | 0.015 | 0.019 | 0.233 |
| 6–12 s, secondary | 0.058 | 0.084 | 0.171 | 0.104 | −0.027 and −0.051 | 0.0244 |

For onset, exchanging the primary AM passages gave correlations of 0.015 and 0.007. The circular-shift p-values were 0.00585 in both. Relabeling the categories while preserving the entire timing grid gave 0.0025 and 0.0005. Reassigning bins among similar energy and speech-activity levels gave 0.0005 and 0.0015. These individual results meet the 0.05/3 numerical cutoff in each primary passage. The failed composite prerequisite keeps the onset result exploratory. The two passages are from a single programme and share the same recognizer. Its categories can react to acoustic similarities without correct recognition. [Earlier word comparison](../README.md) · [Independent timing measurements](../../simulcast-validation/sideband-reference/README.md)

The two recordings were fed to the fixed Korean Wav2Vec2 CTC model separately, with no prompts or reference text. The model's 20 ms outputs were aggregated into 100 ms bins. The score compares time-varying onset, vowel and coda posterior probabilities. Both primary clips reproduced the earlier greedy-label hashes on both radio channels. The AM input uses DRM time minus 5.28546875 s. No alignment parameters were fitted here. Boundary context makes the six-second inputs distinct experiments from crops of already computed 19-second posterior arrays. [Input hashes, positions and lengths](posterior-seal.json)

All eight authored positive checks passed. The composite correlations were 0.975–0.989 on four KSS stock/clean pairs and 0.947–0.989 on four FLEURS stock/clean pairs. The four independently reconstructed IQ passages in each corpus also passed the registered calibration comparisons, at 0.103–0.396 on KSS and 0.108–0.313 on FLEURS. Each passage used the first five seconds of its own source file. The KSS passages share one narrator. The test compares time-matched audio against three randomization controls and four duration-matched, other-corpus pristine references. It does not estimate a listener recognition rate. [Calibration and controls](results.json)

## Reproduction

The shipped frame summaries are sufficient to recompute every statistic. In each array the first two columns hold log RMS and clipped Hangul log odds. The rest are 19 onset, 21 vowel and 28 coda conditional probabilities in Unicode decomposition order. Each row is a 100 ms bin. Empty trailing partial bins were dropped.

~~~sh
study=examples/dec01/direct-acoustics/korean-ctc/phonetic
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python "$study/score_phonetic.py" --posteriors "$study" --out /tmp/kcbs-phonetic-replay.json
cmp "$study/results.json" /tmp/kcbs-phonetic-replay.json
~~~

To rerun inference, first prepare the pinned model files, the existing calibrated waveform and AM comparison, the eight authored aggregate WAVs from their published receipts and the earlier greedy-label receipt. Use the parent study's ONNX Runtime 1.23.2 and the same NumPy, SciPy and SoundFile runtime.

~~~sh
python "$study/predict.py" --out work/dec02-spectrum/korean-ctc/phonetic-replay
python "$study/score_phonetic.py" --posteriors work/dec02-spectrum/korean-ctc/phonetic-replay --out /tmp/kcbs-phonetic-from-iq.json
cmp "$study/results.json" /tmp/kcbs-phonetic-from-iq.json
~~~

[CTC model, input preparation and dependencies](../README.md) · [Frame posterior series](posteriors.npz)

A second complete run from the WAVs reproduced the posterior seal and score JSON byte for byte. An independent computation using QR residualization and flattened dot products reproduced all three aligned and exchanged radio comparisons, direct circular shifts, and all eight stock/clean composite scores.
