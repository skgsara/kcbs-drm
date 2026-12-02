# Blind Korean word readback on the bundled pitch receiver

The signed single-IQ speech output yielded **zero verified Korean words in 79 seconds**. Wav2Vec2 CTC and Vosk returned 57 and 73 multisyllabic tokens. Neither reader matched a single same-time word in the independent 6100 kHz AM Whisper transcript, and the two readers had no same-time multisyllabic word in common. An independent pair enumerator confirmed the zero upper bound before the stricter cross-model and sideband checks. [Receiver replay](../isolated.json) · [Frozen hypotheses](hypotheses.json) · [Pair audit](pair-audit.json)

| Waveform | CTC tokens | Vosk tokens | Timed CTC / Vosk matches to fixed-Korean AM | Strict words |
| --- | ---: | ---: | ---: | ---: |
| Bundled pitch | 57 | 73 | 0 / 0 | 0 |
| Rotated pitch | 70 | 81 | 0 / 0 | 0 |
| Bare bundled receiver | 73 | 78 | 0 / 0 | 0 |
| Phase-scrambled noise | 3 | 2 | 0 / 0 | 0 |

The six independently timed intervals were 6–12, 38–51, 54–57, 57–76, 76–95 and 95–114 seconds. Both readers received three continuous contexts covering those intervals. On the two primary 19-second passages the receiver returned 15 / 14 and 12 / 14 CTC / Vosk tokens. Both had zero matches. All 199 wrong-clock trials also yielded zero verified words. The phase-scrambled control preserved the spectrum of each passage and removed its original timing. On that control both recognizers still emitted words. [Timed counts for each interval, recognizer and control](results.json)

The analogue reference yielded five distinct multisyllabic words on time across both Whisper modes and at least one independent Korean reader, compared with a maximum of one on 199 displaced clocks. None had both independent AM readers as witnesses. In the seven stock Korean utterances, CTC and Vosk each recovered 5 of 15 authored KSS words in order. They recovered 31 and 23 of 61 FLEURS words, respectively. The maximum at wrong transcript assignments was zero for each corpus and recognizer. The independent AM and the stock texts were opened after the new receiver hypotheses were sealed. No receiver word reached the separate sideband confirmation step. [Recognition and scoring protocol](protocol.md)

The local models and frozen AM inputs follow the [earlier continuous readback](../../../../korean-ctc/multilingual-radio/continuous/voiced-recheck/README.md). The receiver-only recognition and later comparison are separate commands. The first two write new receipts exclusively, so use an evidence copy with those destination files absent.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/bundled-harmonics/readback
export PYTHONPATH=work/dec02-spectrum/open-speech/python OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/decode.py"
python -B "$study/score_words.py"
python -B "$study/verify_pairs.py"
```
