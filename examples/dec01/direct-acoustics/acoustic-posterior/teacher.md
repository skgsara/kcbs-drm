# Stock acoustic probabilities on the native 20 ms grid

The Korean acoustic teacher consumes stock EVS output from the sixteen registered Seoul recording-2 training voices. It emits conditional probability distributions for 19 initial-consonant classes, 21 vowel classes and 28 final-consonant classes (including open syllables). A fourth series gives the clipped log odds of any precomposed Hangul character against all other output classes. Training uses these class probabilities and activity alone. [Donor registration](donor-protocol.md) · [Model registration](protocol.md) · [Teacher](teacher.py)

The frontend converts each 32 kHz signed stock file to 16 kHz, normalizes each context window, and runs the pinned Korean character CTC model on CPU. Each window owns at most 600 frames, with up to 100 neighboring frames per side. The CTC receptive field is 400 samples at 16 kHz, with 320-sample hops. The center of its first window is original 32 kHz sample 399, or 12.47 ms. Every subsequent center is 640 original samples later. Each complete four-minute 12,000-word block therefore yields 11,999 native observations. The first 60 seconds of part zero are processed from a fresh reset for the 16-minute comparison. Part one resets at second 210 to isolate training from calibration, and one copy of the last training row fills the missing receptive window immediately before that boundary. A consumer can repeat the final observation of each block for its last EVS word. [Earlier CTC implementation](../korean-ctc/recognize.py) · [Published 100 ms marginal check](../korean-ctc/phonetic/predict.py)

Each speaker directory contains `part-0.npz`, `part-1.npz` and `small.npz`. An archive stores little-endian float32 `posterior` in column order onset (0–18), vowel (19–39) and coda (40–67), with an `activity` vector of the same row count. Normalize each family separately. The three family sums are each one. The activity log odds are clipped to [−12,12]. Each JSON sidecar identifies the source PCM, the selected segment and both numerical outputs by SHA-256. Part one reuses the byte-identical archived four-minute stock stream from the earlier sixteen-donor study. The final manifest verifies all 48 data sets against the new per-part source receipts.

The complete extraction produced 191,984 native rows for each set of sixteen four-minute blocks and 47,984 rows for the short comparison. The largest absolute error in the sum of a class family was 4.86 × 10⁻⁸ across all 48 arrays. Re-averaging the 30-second benchmark reproduced all 299 published bins within 2.39 × 10⁻⁷. The 48-second prefixes of the long and short part-zero outputs matched bit for bit for all sixteen speakers. In every case their first differing row was 2,400, where the final short window had different right context. All sixteen midpoint copies at the part-one training/calibration boundary matched their immediate predecessor. The teacher manifest SHA-256 is `e7c2c4b60a5b4bf7c7ca93e42a9a1741aad3de9f7c0f1625c3a824a6cbc223a9`.

On the separately reset large fitting segments, total Hangul probability exceeded one half on 7.03% of native rows. Median peak *conditional* probabilities were 0.520 for onset, 0.526 for vowel and 0.860 for coda. The two measures have different denominators. Sparse confident character emissions are characteristic of this CTC model. Its frame distributions are acoustic training targets.

From the repository root after preparing the registered donors, run the following with the project Python. The benchmark derives 20 ms observations from 30 seconds of the first training voice's stock speech, re-averages them in groups of five and compares all acoustic/activity columns against the published 100 ms implementation. A synthetic single-token high-logit test independently checks all three selected family probabilities. [Dataset and extraction](teacher.py)

```sh
study=examples/dec01/direct-acoustics/acoustic-posterior
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/vocoder-tools
/workspace/.venv/bin/python -B "$study/teacher.py" benchmark
/workspace/.venv/bin/python -B "$study/teacher.py" part-1 --workers 2
/workspace/.venv/bin/python -B "$study/teacher.py" small --workers 2
/workspace/.venv/bin/python -B "$study/teacher.py" part-0 --workers 2
/workspace/.venv/bin/python -B "$study/teacher.py" seal
```

The acoustic-class holdout evaluation reads the forecast after its whole waveform seal. It freezes the complete unprompted forecast probabilities, then derives independent stock and AM targets, and finally scores the registered frame intervals. [Acoustic scoring method](phonetic-metric.md) · [Scoring implementation](phonetic_score.py)
