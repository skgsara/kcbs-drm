# Korean word readback on the station-trained November 28 receiver

The two unprompted recognizers produced **zero independently verified multisyllabic words over 79 seconds** of 6140 kHz IQ. The separate 6100 kHz analogue recording yielded five distinct words on which its two Whisper language modes and at least one independent Korean recognizer agreed. The strongest of 199 wrong-time analogue controls yielded one. The known analogue timing was held fixed throughout. The receiver used only the DRM IQ. [Registered comparison](protocol.md) · [All scores](results.json)

| Signed receiver waveform | Timed CTC / Vosk word hypotheses | CTC / Vosk matches to AM | Strict verified words |
| --- | ---: | ---: | ---: |
| Station-trained | 70 / 96 | 0 / 0 | 0 |
| Gain trajectory shifted in time | 67 / 79 | 0 / 0 | 0 |
| Training targets shuffled in time | 68 / 92 | 0 / 0 | 0 |
| Previous signed speech | 64 / 84 | 0 / 0 | 0 |

The panels covered DRM seconds 6–12, 38–51 and 54–114, with the final minute read continuously. During the two primary listening excerpts, 57–76 and 95–114, the candidate generated 14 / 24 and 19 / 18 timed multisyllabic hypotheses in CTC / Vosk. Neither reader matched an AM Whisper word at its true time in either excerpt. No word reached the additional same-time upper/lower sideband confirmation. The acoustic improvement is measurable while Korean word intelligibility remains unverified. [Signed listening excerpts](../auditions/README.md) · [Independent pair enumeration](verified-counts.json)

For the seven labeled stock EVS controls, the two Korean recognizers agreed with each other and the written reference on one distinct KSS word and nine distinct FLEURS words. The CTC and Vosk ordered matches against the respective correct texts were 5 / 5 for KSS and 31 / 23 for FLEURS. Different-text controls gave zero. These controls establish that the recognizers recovered authentic Korean words on the intact codec. [Acoustic model identities, signed inputs and positive controls](hypotheses.json)

Reproduce from the repository root with the pinned offline recognizer models and the previously verified AM inputs prepared. The decoder uses a subprocess for waveform synthesis so the renderer and transcription packages retain their native module paths. It passes only the selected signed samples in memory. The three raw hypothesis files are unverified model outputs.

~~~sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation/readback
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/decode_station.py"
python -B "$study/score_station_words.py"
python -B "$study/verify_words.py"
~~~
