# Temporary space for harmonic speech on long IQ recordings

The complete 22:48 member recording required **30,115,840 bytes of speech scratch**, down from 349,696,000 bytes. A separate streaming implementation reproduced the same 43,712,000 signed output samples and the same complete WAV digest. The receiver applied its existing headroom gain of 0.4400971801782971 and reached a peak of 31,456 signed PCM counts. [Full member measurement](member.json) · [Independent signed reference](../../../../../../receiver-control/fade-recovery/narrow-lines/listener/peer/bundled/member-complete/speech-reference.json)

Of 68,300 timeline words, 5,882 had a measured pitch and a nonzero source waveform. The renderer stores their revised 640-sample vectors as float64. It computes the extrema of other samples directly from the source WAV, chooses the same whole-file gain, and interleaves both streams in native order during final PCM conversion. Files with no eligible words need zero scratch. Retaining the float64 samples until final rounding preserves the signed PCM even when the input includes −32,768. [Production implementation](../../../../../../../scripts/kcbs_harmonic_speech.py)

Three authored fixtures independently ran the unmodified full-scratch implementation from commit 74ab2cd and the updated receiver. They exercised zero, 123 and 145 eligible words out of 145. Every complete resulting WAV and every returned gain and peak matched exactly. Peak scratch on the three inputs was 0, 629,760 and 742,400 bytes respectively. The focused receiver tests additionally cover scratch cleanup after output failure and a source rewritten in place. [Fixture receipts](controls.json) · [Old/new verifier](controls.py) · [Receiver regression tests](../../../../../../../scripts/test_kcbs_harmonic_speech.py)

From the repository root, reproduce the measured full file after the narrow-line member delivery is available. A FIFO hashes the entire signed WAV as it is written and samples the actual scratch-file size when the output opens. This avoids keeping a duplicate full WAV solely for this measurement. The independent signed reference enters after waveform hashing.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/bundled-harmonics/sparse-scratch
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/member.py" work/dec02-spectrum/narrow-runtime/member work/member-speech-footprint.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/controls.py"
python -m unittest discover -s scripts -p test_kcbs_harmonic_speech.py
```
