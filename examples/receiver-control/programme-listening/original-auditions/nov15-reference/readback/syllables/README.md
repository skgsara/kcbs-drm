# Korean syllables across word boundaries in the original 3205 kHz IQ

Dropping spaces gave the two independent receiver recognizers one matching two-syllable sequence in the first 98.4 seconds and zero in the second. Neither half produced a matched three-syllable sequence. Consequently even a perfect archive transcript could not establish the two three-syllable matches required on the receiver side in either half. [Frozen IQ-only result](query.json) · [Registered comparison](protocol.md)

The test allows a two- or three-syllable sequence to straddle adjacent recognizer words. For example, two engines may choose different spaces around the same series of syllables. Each sequence inherits approximate times by subdividing the recognizer's word intervals uniformly. Every receiver word and its 100 ms margin lies wholly within a directly received run. Only speech models receive the waveform. Comparing their output cannot establish what a listener would understand. [Whole-word check](../README.md)

The pre-archive receiver counts discard a sequence that either receiver recognizer emitted more than four times in that half. The final cross-source check also applies this limit to the three archive models. This can reduce the number of eligible receiver agreements.

## Archive and false-clock comparison

| Native interval | IQ pair / triple spellings | Archive pair / triple spellings | Four-engine pair / triple spellings | Maximum at displaced clocks, pairs / triples |
| --- | ---: | ---: | ---: | ---: |
| First 98.4 s | 1 / 0 | 3 / 2 | 0 / 0 | 0 / 0 |
| Second 98.4 s | 0 / 0 | 62 / 45 | 0 / 0 | 0 / 0 |

The archive reference requires Whisper and at least one independently trained Korean engine to agree. Each of 92 displaced clocks moved their predictions together. The receiver had zero confirmed triples before comparing archive clocks. This leaves no evidence of three consecutive independently recognized syllables in these original IQ estimates. [Scores at every displaced clock](results.json) · [Scorer](score.py)

After recreating the parent study's raw receiver and archive recognizer records, run the following from the project root.

```sh
study=examples/receiver-control/programme-listening/original-auditions/nov15-reference/readback/syllables
python -B "$study/score.py" query
python -B "$study/score.py" compare
```
