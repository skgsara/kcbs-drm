# Phonetic supervision of low-frequency speech envelopes

A predictor using 22 directly observed EVS octets identified the correct broad phone or vowel class on **35.82%** of labeled frame centers from unseen Seoul training speakers. Permuting the phone labels within each training speaker reduced accuracy to **14.28%**. The aligned labels improved the 2–12 Hz envelope modulation on four separate Seoul IQ recordings, but the resulting complete PCM waveforms fell short of the previous receiver on three of those recordings and all four A1 recordings. Korean *Hyun* scored **0.29739 eSTOI**, compared with **0.30260** for the previous receiver. [Registered protocol](protocol.md) · [Full results](results.json)

## Learning from phoneme intervals

The Seoul Corpus training tier supplied 58,885 labeled 20 ms centers across twelve interview recordings. The classes were seven distinct monophthongs, other vowels, nasals, laterals, stops, affricates, fricatives and silence. The 37,115 centers tagged as interviewer speech, vocal noise, laughter, or other events stayed in the acoustic training timeline. Their phone labels were excluded from the classifier. Each training donor's label predictions came from models fitted on eight different donors. The Korean and English acoustic test sources supplied no phonetic labels, boundaries, or language-model inputs. [Label handling and direct-feature predictor](phones.py) · [Per-speaker results](phone-results.json)

Mean recall across the phone classes present in each speaker rose from **7.56%** with permuted labels to **25.03%** with aligned labels. The paired increase was 17.47 percentage points (95% speaker-bootstrap interval 16.20–18.67). The predictor produced a sequence of class probabilities every 20 ms, including during intervals without a phone annotation.

## Full-waveform transfer

The correction used the previous receiver's band estimates, their short-term change, and probabilities inferred from the received fields. It estimated fourteen bands with centers between 500 and 4,000 Hz. The two correction arms used the same donor acoustic targets, model size, loss, regularization and class distribution. The table reports whole-waveform eSTOI after the original carrier, gain and PCM16 delivery. The last column compares the 2–12 Hz modulation error in the fourteen bands. A positive percentage means the aligned labels reduced this error relative to permuted labels. [Acoustic estimator](train.py) · [Waveform and modulation scorer](score.py)

| Source | Previous receiver | Permuted phones | Aligned phones | Modulation error reduction vs permuted |
|---|---:|---:|---:|---:|
| Korean Hyun | 0.30260 | 0.29729 | 0.29739 | −0.26% |
| During Music | 0.35513 | 0.35115 | 0.35294 | 1.34% |
| With a Flower | 0.35087 | 0.34704 | 0.35050 | 0.80% |
| Anticipation | 0.36802 | 0.36548 | 0.36514 | 0.08% |
| Seoul s02 | 0.19844 | 0.19400 | 0.19502 | 3.38% |
| Seoul s11 | 0.19093 | 0.18840 | 0.19024 | 2.46% |
| Seoul s27 | 0.27533 | 0.27282 | 0.27464 | 2.49% |
| Seoul s36 | 0.30562 | 0.30699 | 0.30893 | 2.24% |

Against the matched permuted-label correction, the median modulation-error reduction was **0.44% on A1** and **2.48% on Seoul**. The registered requirement was at least 1% in both groups. Median paired eSTOI changes against the previous receiver were **−0.00253 on A1** and **−0.00069 on Seoul**. All eight aligned outputs passed the duration, level and clipping checks. These results apply to known-source speech controls. The Seoul test inputs were separately demodulated authored transmissions, and the experiment did not evaluate broadcast speech. [Scores and waveform hashes](results.json)

## Reproduction

The label archive is `work/dec01-iq/seoul-speech/label.tgz` from the Seoul Corpus of Spontaneous Speech, OpenSLR 113, licensed CC BY-NC 2.0. The preparation opens the twelve training donors' recording-1 TextGrid members, verifies member hashes, and maps the half-open intervals onto the stock time axis. Use the published [donor forecasts](../low-band-categorical/donors.py), [duration receiver](../speech-donor-duration/README.md), and their original stock streams and carrier models. [Corpus](https://www.openslr.org/113/)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
study=examples/dec01/direct-acoustics/phonetic-envelope
python -B "$study/phones.py"
for fold in 0 1 2 3; do
  python -B "$study/train.py" --fold "$fold"
done
python -B "$study/score.py"
```

A clean replay produced identical bytes for all 32 model, donor-prediction, held-out-prediction and fit-receipt files. An independent calculation verified all 58,885 donor phone assignments, class scores, all eight previous PCM hashes and scores, and 48 modulation and raw MSE values. [Verification receipt](checks.json)
