# Alternate station playout behind the partial recording

**Receiver seconds 60–70 carry the programme dynamics of a different archived playout.** Among 1,634,886 possible ten-second placements in the independently recorded day, the discovery and held chip sets independently selected archive **31,545.70 s**. On the 50 ms full-day grid, their mean temporal correlations were 0.599 and 0.566. The best competing placements reduced the margins to 0.064 and 0.060, below the prespecified 0.08 full-day uniqueness threshold. The next ten-second discovery panel selected the immediately following archive interval. This nominated archive time 31,485.70 s for receiver time zero, about seven hours earlier than the publisher's clear stream. [Full-day data](daily.json) · [Search and controls](protocol.md)

In a 240 s neighbourhood around that alternate programme, a separate 16-band comparison recovered exactly 31,545.70 s on both sets of chips in receiver seconds 60–70. The scores were 0.565 and 0.547. Their margins over any rival more than one second away were 0.291 and 0.286. The normalized three-second waveform peak was only −0.079. All one-second raw waveform peaks in receiver seconds 60–80 were at most 0.203 in absolute value. This locates part of the programme envelope and leaves sample phase, exact codec and intelligibility undetermined. [Alternate neighbourhood search](alternate-edits.json)

| Receiver interval | 16-band correlation on fixed alternate clock | Strongest other hour | Strongest ±1 or ±5 s shift |
| --- | ---: | ---: | ---: |
| 0–60 s, excluded from nomination | 0.030 | 0.013 | 0.098 |
| 28–60 s | 0.033 | 0.075 | 0.069 |
| 60–70 s | 0.574 | 0.070 | −0.013 |
| 70–80 s | 0.396 | 0.178 | 0.133 |

The fixed-clock comparison uses 22 separate hourly playouts in total. The second late panel beats the tested hourly and displaced controls, but its held chips select a different time in the unrestricted 240 s search. Across 0–60 s, none of six ten-second panels qualifies even when large forward cuts and backwards repeats are allowed. Use 31,485.70 s only as the implied origin of the late programme match. [Fixed-hour controls and physical waveforms](alternate.json) · [Registered alternate-clock test](alternate-protocol.md) · [Earlier-edit test](alternate-edits-protocol.md)

**The contributor's 24-second landmark is a recurring event.** Using just that landmark, the clear stream identifies its hour first among all 22 hourly comparisons in envelope and waveform (0.989 and 0.950). The partial recording ranks the clear stream's hour second for envelope (0.815) and third for waveform (0.553 in absolute value). Five other hours are within the envelope margin and seven are within the waveform margin. The event alone cannot distinguish the partial recording's edition of the programme. [Hourly scores](hourly.json) · [Hourly protocol](hourly-protocol.md)

Searching for cuts and repeats directly between the two article MP3s yields zero qualifying ten-second panels. The highest held score on the trained edit path was 0.102. As a sensitivity check, one stock 13.2 kb/s SWB 3GPP EVS encode/decode of the clear stream produced eight of eight qualified panels at their exact known positions. Reordering the decoded programme, introducing three cuts and repeating source material also produced eight of eight correct placements. The clear stream independently recovered six consecutive ten-second intervals at its correct full-day clock with both envelope and waveform agreement. Its first two intervals contained sounds shared across hourly playouts and missed the separate acoustic test. The study does not determine the sequence of software, hardware or editing steps that generated the published partial recording. [Stock and edit controls](edits.json) · [Day-wide stream control](daily.json)

Run the scripts below from this directory. They use the earlier study's authenticated external media, the signed station feature arrays and the repository's stock EVS tools. Intermediate audio is transient.

```sh
for script in edits.py daily.py hourly.py alternate.py alternate_edits.py; do
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$script"
done
```
