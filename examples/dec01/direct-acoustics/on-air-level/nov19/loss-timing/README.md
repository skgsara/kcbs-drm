# Can concealment place a radio restart on the historical timeline?

An abrupt rise in the historical waveform can mark the return of an EVS frame after a sustained loss. This provided **20 ms timing in all six known-loss trials**. On the November 19 IQ recording, however, only **one** qualifying radio restart fell in the second half of the proposed historical timeline outside the guarded scoring passage. The first half had four. A single event cannot satisfy the registered independent confirmation in the second half. The test therefore produced no absolute timestamp or on-air quality score. [Protocol](protocol.md) · [Evidence and hashes](receipt.json)

| Known stock recording | Inserted returns | Best lag in odd/even trials | Smallest advantage over an adjacent frame |
| --- | ---: | ---: | ---: |
| Brahms | 14 | 0 / 0 frames | 1.95 dB |
| Fishin | 29 | 0 / 0 frames | 0.76 dB |
| Vibeace | 20 | 0 / 0 frames | 0.78 dB |

The controls preserved decoder history, inserted runs of 20–80 erased frames, and passed the stock-decoded result through 96 kb/s mono MP3. The acoustic indicator measured each frame's rise relative to the preceding three frames. Across all six control trials the median absolute timing error of individual return peaks was zero frames. These are timing measurements of known decoder losses. They do not establish that a missing group in the present receiver necessarily caused a loss in a different historical receiver. [Scorer](evaluate_loss.py)

The full November 19 CS8 contained 20 native returns after at least 0.4 s without an observed mode octet. No value of a transmitted mode, gain or pitch entered the restart indicator. On the separate November 27 published timeline, all 179 internal historical loss runs were at most three frames long. Neither native channel showed a qualifying restart on that timeline. That recording provided no transfer calibration for these events. Both the 8.4 s quality passage and its two-second guard were excluded from the November 19 count. [Original November 19 constraints and provenance](../README.md)

With the three public A1 music donors, stock EVS codecs and original independent receiver replays in place, run from the repository root.

```sh
d=examples/dec01/direct-acoustics/on-air-level/nov19/loss-timing
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$d/evaluate_loss.py" --output work/dec01-iq/nov19-level/loss-timing-replay.json
cmp "$d/receipt.json" work/dec01-iq/nov19-level/loss-timing-replay.json
```
