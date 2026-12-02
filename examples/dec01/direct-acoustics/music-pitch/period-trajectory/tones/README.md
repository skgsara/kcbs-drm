# Which sustained tones also appear on the record?

The 12-second IQ estimate produced five sustained candidates. Two D2 candidates overlapped a resolved D2 spectral peak and at least two harmonics on the 1991 performance. Across their interior 20 ms frames, the fractions meeting the registered spectral test were 87.7% and 100%. The other D2 and both E♭2 candidates had zero matching frames. The timings and notes were selected on the IQ estimate before opening the performance. Both IQ frequencies produced the same candidates. [Frozen note selections](events.json) · [Spectral criterion](protocol.md)

| Seconds from the start of the IQ estimate | Predicted note | Interior frames with supporting harmonic peaks on the CD |
|---|---|---:|
| 0.14–1.82 | E♭2 | 0% |
| 2.28–2.74 | D2 | 0% |
| 3.50–4.76 | D2 | 87.7% |
| 5.22–6.68 | E♭2 | 0% |
| 11.50–11.82 | D2 | 100% |

The longest chain of confirmed distinct notes had length one. Two of eleven incorrect transpositions also gave length one. Among 109 other time positions, the corrected tail fraction for a chain at least that long was 0.364. Nine further offsets ran beyond the end of the CD track. The synthetic two-tone check recognized both known notes and rejected their one-semitone offsets. The real result falls short of the registered three-note criterion. [Measured peaks, controls and excluded offsets](result.json)

To reproduce from the registered working directory for the period and CD studies, run the selection and scoring separately.

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/tones
python -B "$study/locate.py" select work/period-note-events.json
python -B "$study/locate.py" score work/period-note-scores.json --selection work/period-note-events.json
```
