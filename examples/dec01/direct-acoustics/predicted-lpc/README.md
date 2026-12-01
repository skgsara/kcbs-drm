# Predicting low-band LPC shape from the received features

Replacing only the low-frequency spectral shape in the earlier speech synthesizer scored a median **0.237 eSTOI** on four development recordings. The untouched synthesizer scored 0.245, and shuffling predicted shapes among frames of the same transmitted mode scored 0.105. The median paired advantage over the shuffle was 0.127. The Korean recording scored 0.100. The 0.60 Korean and overall thresholds for a broadcast demonstration were both missed. [Protocol](protocol.md) · [Receipt](result.json)

| Development source | Untouched spectrum | Predicted shape | Within-mode shuffle | True shape from reference PCM |
|---|---:|---:|---:|---:|
| Korean, Hyun | 0.086 | 0.100 | 0.044 | 0.445 |
| During Music | 0.259 | 0.267 | 0.116 | 0.593 |
| With a Flower | 0.230 | 0.222 | 0.093 | 0.555 |
| Anticipation | 0.259 | 0.253 | 0.127 | 0.580 |

The ridge predictor learned a continuous acoustic envelope from 18,000 English and 18,000 Korean training frames, plus the other three A1 speech recordings in each fold. Its target recording contributed only directly visible inputs at inference. Each intervention preserved the original predicted energy below 6 kHz, all higher bins and the original synthesis phases. All four untouched spectra and waveforms reproduced their original hashes. The reference-PCM column comes from the separate clean-shape control and measures the value of independently known shape. [Clean reference control](../lpc-envelope/README.md) · [Training corpora and observed features](../speech-generalization/README.md)

With the verified training archives and the four cached local A1 reference streams in place, run from the repository root with a fresh output path.

```sh
python examples/dec01/direct-acoustics/predicted-lpc/run.py --output work/predicted-lpc-replay.json
```
