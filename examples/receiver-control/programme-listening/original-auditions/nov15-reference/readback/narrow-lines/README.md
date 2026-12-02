# Recognition on the current narrow-line receiver output

The current receiver restored eight 20 ms words in the original 3205 kHz IQ at 79.20–79.30 and 79.54–79.60 seconds. That changed 5,103 of 6,297,600 signed speech samples. The only changed recognizer interval was 73.8–98.4 seconds. An independent decode of all eight intervals exactly reproduced every CTC frame label and Vosk hypothesis in the seven intervals with identical audio. Both engines changed their hypotheses in the affected interval. [IQ, signed WAV, native word offsets and eight comparisons](query.json)

The two engines again yielded 56 eligible CTC and 31 Vosk multisyllabic words in the first half, and 75 and 29 in the second. Neither half had an exact two-engine agreement within 0.50 s. The additional 0.16 s of supported waveform supplies no newly verified Korean word. Even when a single receiver engine and a single archive engine sufficed, all six combinations yielded zero matching words at the candidate clock or any of six displaced clocks. [All current scores](results.json) [Original registration and false clocks](protocol.md) · [Receiver command and restored packets](../../../../../fade-recovery/narrow-lines/listener/README.md)

Use the parent study's pinned offline recognizers, the complete archive recognition seal, and the normal narrow-line IQ-only listening delivery under `work/dec02-spectrum/narrow-runtime/original-3205`.

```sh
study=examples/receiver-control/programme-listening/original-auditions/nov15-reference/readback/narrow-lines
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/replay.py" query
python -B "$study/replay.py" compare
```
