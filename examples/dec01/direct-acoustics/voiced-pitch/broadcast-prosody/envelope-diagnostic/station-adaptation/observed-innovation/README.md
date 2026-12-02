# What signed, observed ACELP pulses add to the station speech model

The receiver can reconstruct the 16 signed samples of a fully observed fixed-codebook track from its transmitted bits. This study tests whether the portion of that 12.8 kHz innovation present in the IQ predicts missing low-frequency speech-band levels after accounting for the seven-donor station model. The held recordings include Korean readings, the November 28 broadcast and independent KCBS archive clips. [Registered test](protocol.md) · [Parent station model](../README.md)

The stock pulse ablation retained complete-word LPC and stock gains. Pulse-driven LPC synthesis modeled filter coefficients, and the phase study tested the phase of a pulse-driven carrier. Earlier modulation regression used gain constraints and innovation energy. Here the signed station waveform remains the carrier. At each 10 ms hop, measured pulse energy, signed correlations with the carrier, and frequency-resolved power and cross-power supply 19 predictors. The controls independently move features between halfwords of the same mode and track layout, or move and change the signs of pulses within each observed track. [Stock ablation](../../../../../pulse-ablation/README.md) · [Pulse-driven LPC](../../../../../pulse-lpc-waveform/README.md) · [Pulse phase](../../../../../pulse-anchored-phase/README.md) · [Gain modulation](../../modulation-transfer/README.md) · [Physical features](field_features.py)

Seven 24-second archive clips train the correction. A donor-balanced nuisance model first estimates both the pulse measurements and stock-minus-station level in 12 bands from 125 to 1,587 Hz using ordinary native fields and the existing station spectrum. A second ridge regression uses the remaining pulse information to predict a correction to that level. The seven donors supplied 10,882 supported halfwords (36,132 completely observed constituent tracks) and 333 retained native or station predictors. One 24-second clip supplied only two eligible halfwords, so equal clip weighting gives those two observations one seventh of the fit. All 16 station examples reuse the earlier signed archive and stock identities. [Donor preparation](source.py) · [Conditional fit](residual.py)

**The signed pulse correction failed the held-station test.** Genuine pulses reduced median squared low-band level error by 0.125 dB² against the nuisance prediction and 0.106 dB² against a matched time rotation. Within-track randomization of pulse positions and signs did better by 0.039 dB². Genuine pulses beat that control on four of nine clips. All nine exceeded the minimum of 100 supported hops. An independent replay reproduced all 27 candidate schedules, the nine nuisance-prediction hashes and all 36 squared errors exactly. The registered test ended before broadcast or reading intelligibility scoring. [Signed prediction schedules](station-seal.json) · [Held-station results and radio coverage](support.json)

Positive values in the last three columns mean lower mean squared error using the genuine pulses than for that comparator. Each row uses only its physically supported 10 ms hops.

| Archive clip and file offset | Hops | Gain vs nuisance, dB² | Gain vs rotated, dB² | Gain vs within-track shuffle, dB² |
|---|---:|---:|---:|---:|
| Nov 15, 6,420 s | 1,054 | -0.013 | -0.009 | -0.258 |
| Nov 15, 13,620 s | 1,978 | +0.224 | +0.137 | +0.473 |
| Nov 15, 20,820 s | 2,182 | +0.021 | -0.002 | -0.083 |
| Nov 19, 2,820 s | 1,930 | +0.005 | +0.043 | -0.120 |
| Nov 20, 2,820 s | 2,222 | +0.084 | -0.168 | -0.039 |
| Nov 15, 6,757 s | 962 | +0.386 | +0.311 | -0.095 |
| Nov 15, 33,757 s | 1,660 | +0.220 | +0.106 | +0.005 |
| Nov 15, 44,257 s | 2,060 | +0.198 | +0.329 | +0.151 |
| Nov 15, 62,257 s | 1,370 | +0.125 | +0.247 | +0.092 |

Fixed-codebook support covered 16,036 of 29,680 active halfwords (54.0%) and 53,037 observed constituent tracks on November 28. KSS had 9,928 of 15,120 active halfwords and FLEURS 18,892 of 31,090. An independent C decoder trace reproduced all 923,504 signed pulse samples checked across 57,719 observed tracks, and an independent scalar calculation reproduced the measured pulse features within 3.0 × 10⁻⁸. [Stock and scalar checks](stock-fields.json) · [Verification code](verify_fields.py)

From the project root, use the archive, stock codec and signed radio projections documented in the parent study. The optional waveform scorer enforces the registered held-station condition.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation/observed-innovation
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/source.py"
python -B "$study/residual.py" train
python -B "$study/residual.py" support
```
