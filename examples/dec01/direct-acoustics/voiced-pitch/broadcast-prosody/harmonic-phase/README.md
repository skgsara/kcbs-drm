# Phase of the IQ-derived speech harmonics

Giving each harmonic the minimum-phase shift implied by the received waveform's spectral envelope changed median eSTOI by **−0.00083** on eight Seoul readings. Two improved. Reversing the shifts gave a median paired difference of +0.00037 in favor of minimum phase, and a fixed phase-dispersed oscillator outscored it by 0.00120. The current estimator's harmonic oscillator remains in the listening command. [Studio scores and signed signal levels](studio.json)

The four arms used identical pitch, harmonic amplitudes, 20 ms word boundaries, and headroom limit. The zero-shift arm reproduced every signed sample of the current receiver on all eight sources. Median crest factors were 25.44 dB for the current receiver, 25.38 dB for minimum phase, and 25.21 dB for the phase-dispersed control. Phase dispersion changed the peaks slightly without demonstrating better speech. The development criterion required at least +0.002 and gains on five speakers before a broadcast comparison. [Study design](protocol.md) · [Analysis and reproduction](studio.py)

## Reproduction

From the repository root, prepare the eight hashed Seoul studio sources and their signed production speech carriers, and run the paired measurement. The script verifies every baseline PCM sample and produces `studio.json`. [Source preparation](../envelope-diagnostic/estimator/prepare.py)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/harmonic-phase/studio.py
```
