# Waveform eSTOI training on sixteen Seoul interviewees

Continuing the existing waveform model on sixteen Korean interviewees increased whole-reading Hyun eSTOI from **0.32288 to 0.32464**. The median paired change across eight separate interviewees was **+0.00003**, with a 95% speaker-bootstrap interval of **−0.00196 to +0.00199**. Five of eight scores increased. The registered criteria required gains of at least 0.005 on Hyun and across speakers, and improvements on six of eight speakers. [Frozen protocol](protocol.md) · [Per-source results and hashes](results.json)

| Model | Hyun eSTOI | Median eSTOI, eight speakers | Median paired advantage of waveform continuation |
|---|---:|---:|---:|
| Original waveform model | 0.32288 | 0.31156 | +0.00003 |
| Continued waveform eSTOI training | 0.32464 | 0.31124 | — |
| Matched log-band MSE training | 0.30920 | 0.29504 | +0.01183 |
| Continued correction shuffled within received modes | 0.32373 | 0.31084 | +0.00105 |

The table uses whole-recording eSTOI on floating-point waveforms before limiting or rounding. The paired column takes each speaker's score difference before calculating the median. Both training arms began from the identical original waveform weights and saw the same 192 audio blocks. Optimizing the waveform objective preserved more of the earlier model's performance than optimizing spectral MSE. The MSE comparison had a paired 95% interval of +0.00569 to +0.01436. The timing comparison had a paired interval of −0.00109 to +0.00260.

The existing donor-calibrated gain of 1.60608 delivered PCM16 eSTOI of 0.32452 on Hyun and a median of 0.31126 across the eight interviewees. Interviewee s40 had an output RMS 6.057 dB below the stock reference, outside the registered 6 dB bound. All nine sources had fewer than 0.012% of samples beyond the symmetric PCM16 rails before saturation. The outcome closed the experiment at the Korean gate. The earlier calibrated waveform model scored a four-A1 median of 0.37041. The milestone is 0.60. [Earlier four-A1 evaluation](../waveform-speech-objective/level-calibration/old-eight.json)

Training used 12 evenly spaced 1.6-second blocks from each four-minute recording-2 donor excerpt. The 307.2 seconds of unique training targets were all usable under the stock-reference silence rule. Two epochs made 64 Adam updates per arm. Only the lowest 19 bands changed. The original spectral normalization, direct-octet inputs, ordered carrier, timing and upper 13 bands were fixed. Each of the 36 test waveforms was frozen before reference scoring. The original model reproduced all nine earlier band, raw-waveform and calibrated PCM hashes. A second training process reproduced the entire weights archive and fit receipt byte for byte. [Training implementation](fit_adapter.py) · [Waveform freeze and evaluation](evaluate.py) · [Stock-source registration](../speaker-diversity/training-sources.json)

Run from the repository root in the existing receiver environment. The four stages use the pinned donor and model caches under `work/dec02-spectrum` and write the fold's training, waveform and scoring receipts under `work/dec02-spectrum/waveform-multispeaker`.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python examples/dec01/direct-acoustics/waveform-multispeaker/fit_adapter.py prepare
python examples/dec01/direct-acoustics/waveform-multispeaker/fit_adapter.py fit
python examples/dec01/direct-acoustics/waveform-multispeaker/evaluate.py seal
python examples/dec01/direct-acoustics/waveform-multispeaker/evaluate.py score
```
