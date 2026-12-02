# What an estimated EVS spectrum transfers between Korean voices

A model of the 24 lowest mel cepstral coefficients raised median eSTOI from **0.397 to 0.415** on 32 held-out readings by the KSS training narrator. It recovered one of 181 words. Shuffling its corrections within the same received mode gave two. On eight different speakers its median score fell from **0.312 to 0.299**, and the two independently timed broadcast passages fell from **0.261 and 0.207 to 0.258 and 0.206**. Word recovery and transfer to KCBS remain unverified. [Complete lexical results](lexical/README.md) · [Acoustic scores by source](acoustic.json)

The candidate learned from 128 other KSS utterances and eight Seoul training speakers. The KSS files and prompt fingerprints are disjoint from the 32 test items. The pooled training programmes contained 40,300 words, of which 39,155 signalled superwideband. Inputs were the packaged audio’s own mel coefficients, literal received bits, transmitted mode and public EVS acoustic parameters. The 100-band correction was bounded, and the frozen Vocos synthesizer generated all conditions with the same gain. The withheld broadcast and test speakers never entered fitting. [Donor selection and exclusions](donor-protocol.md) · [Training source fingerprints](donors.json) · [Model equations and comparisons](protocol.md) · [Fitted model receipt](training.json)

For the KSS narrator, the paired median gain above the shipped output was 0.0161. It was 0.0158 above a static correction and 0.0388 above the same correction shuffled within each received mode. For the eight different speakers the median paired gain against the shipped receiver was −0.0085. Seven of eight estimates were outside the ±6 dB playback-level limit. Local timing carries acoustic information, while the learned levels and spectral shapes did not generalize to unseen voices. All ten uncorrected neural waveforms reproduced the earlier copy-synthesis trial byte for byte. [Frozen waveforms](forecasts.json) · [Original neural-synthesis control](../neural-vocoder/README.md)

Prepare the public KSS shard, stock EVS binaries, 24 kHz Vocos model and earlier Seoul donor fixtures. Run the donor preparers as described in their command-line help and the donor protocol. Then run the two estimator stages, followed by the independent evaluation and blind recognition commands in the linked scoring notes.

```sh
study=examples/dec01/direct-acoustics/vocoder-spectrum
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/prepare.py" kss
python -B "$study/prepare_seoul.py"
python -B "$study/prepare.py" combine
python -B "$study/estimate.py" fit
python -B "$study/estimate.py" forecast
```
