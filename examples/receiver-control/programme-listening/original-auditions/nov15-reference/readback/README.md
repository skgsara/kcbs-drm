# Timed speech recognition on the first original 3205 kHz recording

Two independently trained Korean recognizers found **zero matching multisyllabic words** in the signed IQ-only estimate, across both 98.4-second halves. The first half yielded 56 eligible CTC hypotheses and 31 Vosk hypotheses. The second yielded 75 and 29. Each retained occurrence had a complete time interval within a received native run, with 100 ms of received context on each side. Individual recognizer outputs therefore need confirmation from a separate acoustic source before they can support a transcript. [Receiver-only seal](query.json) · [Registered timing and eligibility rules](protocol.md)

## Receiver and archive clocks

The receiver consumed the original 3205 kHz Web888 recording dated November 15, SHA-256 `39d8c862b82af3797531f4df53c374c220f89e6d95e8c1746000c445633959f0`. Its signed 32 kHz estimate starts at native word 2,580,295,440. It spans 9,840 word positions over 196.8 seconds. The first half has 4,271 received positions and the second has 4,097. The registered archive candidate starts 84.75 seconds into the independent 48 kHz stereo KST excerpt, corresponding to 56,563.75 seconds of the original station archive. The receiver hypotheses were frozen before that archive was opened for this recognition experiment. [IQ-only receiver](../../../README.md) · [Parent study and media provenance](../README.md) · [Prior acoustic clock checks](../high-band/README.md)

The tests use eight 24.6-second receiver windows and ten archive windows of the same length, including a preceding and following window to support six false clocks at ±5, ±15 and ±24 seconds. The recognizers ran with their ordinary acoustic and language models, without a supplied transcript or prompt. Korean Whisper, character CTC and Vosk process the same normalized 16 kHz archive PCM. CTC and Vosk process the corresponding receiver PCM. The cross-source comparison requires whole-word spellings of at least two Hangul syllables and at most 0.50 s between all midpoints. The strict test requires both receiver engines and Whisper plus another archive engine. The archive-only test pairs its Whisper result with either CTC or Vosk. The six displaced clocks test sensitivity to timing. [Recognition code](recognize.py) · [Scorer](score.py)

## Independent archive comparison

Only the second half met the registered archive-only recognition criterion. Neither half of the receiver yielded a strictly corroborated word at the candidate clock.

| Native interval | Archive eligible words, CTC / Vosk / Whisper | Archive CTC–Whisper / Vosk–Whisper events | Archive union, events / distinct spellings / 10 s blocks | Strongest shifted archive union | Strict receiver–archive events |
| --- | ---: | ---: | ---: | ---: | ---: |
| First 98.4 s | 40 / 43 / 2 | 0 / 1 | 1 / 1 / 1 | 0 | 0 |
| Second 98.4 s | 87 / 68 / 84 | 7 / 8 | 13 / 13 / 3 | 1 | 0 |
| All 196.8 s | 127 / 111 / 86 | 7 / 9 | 14 / 14 / 4 | 1 | 0 |

The table below relaxes the strict gate to a single recognizer on each source. Cells give fixed-clock matches followed by the largest count over the six displaced clocks. Each entry requires an exact multisyllabic spelling within 0.50 s. The receive-side support mask stays in native time for every comparison.

| Native interval | Receiver CTC × archive CTC | CTC × Vosk | CTC × Whisper | Receiver Vosk × archive CTC | Vosk × Vosk | Vosk × Whisper |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First 98.4 s | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Second 98.4 s | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| All 196.8 s | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |

An independent, time-neighborhood implementation reproduced all 252 pair and multi-engine event counts on public hashed words and timestamps. The two halves are the registered passage decisions. The full-span row pools observations and serves as a descriptive check. The six fixed offsets provide a timing comparison, with no statistical significance claim. [Full results](results.json) · [Archive seal](archive.json) · [Eligible timings and spelling hashes](eligible.json) · [Independent event audit](audit.py)

A separately registered test joined syllables across word spaces. The IQ recognizers agreed on one pair in the first half and zero triples over either half. [Syllable comparison](syllables/README.md)

The current narrow-line receiver supplied eight additional 20 ms words. Repeating both recognizers on the entire signed speech WAV gave zero verified words and zero single-engine matches against the archive. Seven of eight recognition intervals reproduced every original CTC frame label and Vosk hypothesis. [Current single-command output and comparison](narrow-lines/README.md)

## Reproduction

Use the existing pinned 3205 receiver run under `work/dec02-spectrum/broadcast-prosody/current-3205` and the 48 kHz stereo KST reference under `work/dec02-spectrum/original-nov15-reference`. The query step verifies the signed waveform and report hashes against this historical receiver. The archive step verifies the query seal and the original reference FLAC before decoding. All models and the Whisper command-line build are local. Raw signed clips and unreviewed model strings stay in the scratch readback directory. [Pinned Korean model setup](../../../../../dec01/direct-acoustics/korean-ctc/multilingual-radio/continuous/reproduce.md) · [Archive extraction](../acquire.py)

```sh
study=examples/receiver-control/programme-listening/original-auditions/nov15-reference/readback
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/recognize.py" query
python -B "$study/recognize.py" archive
python -B "$study/score.py"
python -B "$study/audit.py"
```
