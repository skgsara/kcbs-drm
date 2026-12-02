# Which missing parts of the speech spectrum carry recognizable words?

Supplying the true broad spectral envelope at its original time recovered **40 of 181** exact ordered words in KSS and **68 of 345** in FLEURS. The corresponding IQ-only Vocos estimates recovered one and zero. Shuffling those same envelope corrections within each observed EVS mode yielded zero on both corpora. This identifies a target for estimation from IQ. The experiment requires the complete stock decode of an authored transmission to supply the missing information. [Registered design](protocol.md) · [Combined scores](result.json)

| Input to the speech synthesizer | KSS median eSTOI | KSS words / 181 | FLEURS median eSTOI | FLEURS words / 345 |
|---|---:|---:|---:|---:|
| IQ-only predicted spectrum and phase | 0.399 | 1 | 0.318 | 0 |
| Replace phase only | 0.440 | 0 | 0.355 | 1 |
| Supply all stock mel channels, keep IQ phase | 0.864 | 46 | 0.822 | 84 |
| Supply stock mel and its Vocos phase | 0.969 | 54 | 0.949 | 88 |
| Supply first 12 cepstral coefficients | 0.620 | 21 | 0.637 | 64 |
| Supply complementary coefficients 12–99 | 0.592 | 1 | 0.448 | 2 |
| **Supply first 24 cepstral coefficients** | **0.748** | **40** | **0.723** | **68** |
| Shuffle first-24 correction within mode | 0.066 | 0 | 0.089 | 0 |
| Supply complementary coefficients 24–99 | 0.470 | 2 | 0.380 | 0 |
| Supply mel channels below 1 kHz | 0.674 | 3 | 0.543 | 3 |
| Supply mel channels from 1 to 4 kHz | 0.547 | 8 | 0.539 | 10 |
| Supply mel channels at or above 4 kHz | 0.396 | 2 | 0.330 | 1 |

All 32 KSS and 24 FLEURS readings passed 0.60 eSTOI when the true first 24 coefficients were supplied. The paired increase in exact ordered words over the IQ-based synthesizer was 39 on KSS (95% bootstrap interval 28–50) and 68 on FLEURS (42–99). The highest count from a wrong transcript rotation was four for each cohort. Syllable edits fell from 474 to 245 and from 993 to 585. Even clean audio yielded only 55 and 102 exact words under this recognizer and scoring convention. These numbers measure recovery against independently known readings. [KSS recognition and rotations](result-kss.json) · [FLEURS recognition and rotations](result-fleurs.json)

The first 24 coefficients recovered 87% and 81% of the word gains available from supplying all stock mel channels under the same phase. With the first 12, those fractions were 44% and 76%. Only the two broad-envelope groups satisfied all registered criteria on both cohorts. The single-band interventions each fell short. On KSS, replacing the spectrum below 1 kHz alone achieved median eSTOI of 0.674 with three recognized words. Repeating the coarse-24 intervention with stock-derived phase raised recognition to 47 and 82 words. The complementary coefficients with that phase gave four and one. [Per-reading eSTOI and levels](acoustic.json)

![Exact ordered word recall for seven spectral components and the full set at correct and shuffled times, shown separately for KSS and FLEURS.](word-recall.png)

An independent scorer reproduced all 768 KSS and 576 FLEURS corpus-by-rotation word and edit totals, as well as all aligned per-reading counts. The combined score table also reproduced byte for byte.

A testable receiver target is the time evolution of cepstral coefficients 0–23 across the whole speech spectrum, particularly the first 12. The experiment establishes the effect of supplying their true values. The [receiver trial](../../spectrum-trajectory/README.md) tests how far a model using received acoustic fields can predict them. The frequency masks and cepstral groups measure different interventions, and their recognition gains cannot be added. The fine cepstral group captures the rapid variation of the sampled mel envelope, which supplies limited information about individual harmonics.

## What the controls hold fixed

For each transmission, the baseline was the published calibrated IQ-derived PCM. Both it and the complete stock decode went through the same 32→24 kHz conversion, centered STFT and 100-channel log-mel transform. Vocos predicted a complex spectrum from each alternative mel input. The main comparisons kept only its linear-bin magnitudes and combined them with the **same frozen IQ-derived Vocos phase** before inverse STFT. A supplied stock *mel magnitude* still passes through the vocoder’s magnitude estimator. The phase-only condition swapped in the phase of the vocoder's stock-speech output while retaining the baseline magnitudes. The full positive control used stock mel for both vocoder outputs. The previously measured signed KSS baseline and positive control reproduced byte for byte. [Oracle renderer](render_oracles.py) · [Original vocoder and model](../../neural-vocoder/README.md)

The log-mel DCT divides the frequency profile within each 10.67 ms hop. Coarse-24 uses coefficients 0–23, including the overall log level. Fine-24 uses the complementary 76 coefficients. The split at 12 uses 0–11 and 12–99. The three separate frequency masks contain 30, 36 and 34 mel channels with triangular-filter centers below 1 kHz, 1–4 kHz and ≥4 kHz, respectively. The coarse and fine corrections summed back to the full error within floating-point rounding. Each within-mode shuffle moves the true component to a different eligible hop with the same first received octet, and preserves the other components of the receiver estimate at the correct time. The shared permutation moved 14,153 of 14,176 KSS and 29,339 of 29,364 FLEURS hops. [Design registered before scoring](protocol.md)

KSS contributes 32 readings by a single professional speaker and 181 reference words. FLEURS contributes 24 readings and 345 words. Its original audio was sampled at 16 kHz and its local encoder was forced to signal SWB. The software recognizer received an entire continuous track without text or supplied word boundaries. All new token sequences from both cohorts were frozen before scoring any against text. The scorer used the earlier Hangul normalization and assignment of token midpoints to utterances, measured exact words in order and ordinary syllable edit distance, and repeated the comparison after every nonzero cyclic transcript offset. Repeated words are counted with their multiplicity. [KSS controls](../../kss-readback/scoring.md) · [Forced FLEURS controls](../../korean-readback/bandwidth-control/README.md)

## Reproduce

Use the pinned authored IQ readbacks, Korean Vosk environment, Vocos ONNX environment and source/stock waveforms used by the earlier studies. The 42 diagnostic WAVs require the original stock EVS audio and are produced only in scratch. Run from the repository root with the project Python. The renderer’s work path defaults to `work/dec02-spectrum/vocoder-spectrum/information`. Each recognizer supports a separate token output path, and the audio and lexical references are read only by their corresponding evaluation stages. The raw text remains in the scoring work directory. The published receipts contain hashes and counts. [Acoustic scorer](acoustic.py) · [KSS recognizer and scorer](read_kss.py) · [FLEURS recognizer and scorer](fleurs.py)

```sh
study=examples/dec01/direct-acoustics/vocoder-spectrum/information
trial=work/dec02-spectrum/vocoder-spectrum/information-replay
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/vocoder-tools:work/dec02-spectrum/open-speech/python
python -B "$study/render_oracles.py" kss --work "$trial"
python -B "$study/render_oracles.py" fleurs --work "$trial"
python -B "$study/render_oracles.py" seal --work "$trial"
python -B "$study/read_kss.py" recognize --seal "$trial/sealed.json" --tokens "$trial/kss-tokens.json"
python -B "$study/fleurs.py" recognize --delivery "$trial/sealed.json" --tokens "$trial/fleurs-tokens.json"
python -B "$study/read_kss.py" score --seal "$trial/sealed.json" --tokens "$trial/kss-tokens.json" --fleurs-tokens "$trial/fleurs-tokens.json" --output "$trial/result-kss.json"
python -B "$study/fleurs.py" score --delivery "$trial/sealed.json" --tokens "$trial/fleurs-tokens.json" --kss-tokens "$trial/kss-tokens.json" --output "$trial/result-fleurs.json"
python -B "$study/acoustic.py" --work "$trial" --output "$trial/acoustic.json"
python -B "$study/summarize.py" --scores "$trial" --output "$trial/result.json"
python -B "$study/plot_words.py" --result "$trial/result.json" --output "$trial/word-recall.png"
```

The sibling work directory changes the paths recorded in its manifest, so compare its WAV hashes, per-condition scores and replicated targets to the published receipts.
