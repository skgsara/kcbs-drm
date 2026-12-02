# Frame-erasure comparisons on two independently identified performances

The single-IQ receiver produced a 12-second excerpt from *My Happy Country*, another twelve seconds immediately after it, and six seconds from *Longing Is My Happiness* on a different broadcast date. We compared the frozen receiver output with independently archived copies of those performances, encoded with the public stock EVS encoder. Each comparison has its own reference gain, fixed before the test, a continuous encoder state from the start of the recording and a matched frame-loss curve. [Selection, clocks and protocol](protocol.md) · [November 27 listening excerpt](../bass/3205-augmented-bass.wav) · [November 19 clock validation](../../../nov19-duet/received-period/fixed-clock/README.md)

| Source and fixed archive start | IQ to intact archival EVS, dB | Local stock 25% loss, dB | Interpolated equivalent loss | Master to its own intact EVS, dB |
| --- | ---: | ---: | ---: | ---: |
| November 27, *My Happy Country*, 127.253 s | 10.776 | 3.713 | 76.32% | 7.963 |
| November 27, same performance, 139.253 s | 16.727 | 4.410 | 87.77% | 8.193 |
| November 19, *Longing Is My Happiness*, 43.960 s | 10.501 | 3.757 | 75.47% | 8.355 |

These are three separate external comparison intervals. The measured distances include differences in the archived master, broadcast processing and the IQ receiver. On the first November 27 excerpt even the historical KCBS reconstruction scored 10.284 dB against the independently encoded CD. The roadmap's original matched-encoder comparison still measures **9.101 dB**, or **66.94% equivalent loss**, against its 3.516 dB requirement. All three independent comparisons are above their local 25% benchmarks. [First November 27 interval](primary.json) · [Second November 27 interval](second.json) · [November 19 duet](duet.json) · [Historical benchmark](../additional.json)

The second twelve-second interval starts at 139.253 s. The earlier, independently successful ten-second album search used an interior excerpt starting at 140.253 s. The November 19 equivalent loss ranged from 75.47% to 75.57% across the frozen clock and the two adjacent 20 ms positions. At the original clock the master-to-stock full-band waveform correlations were 0.915, 0.954 and 0.919 respectively. The strongest nearby full-band correlation was within one 32 kHz sample of zero for every source. The radio clips and original reference clocks were left as received. [First timing check](primary-clock.json) · [Second timing check](second-clock.json) · [Duet timing check](duet-clock.json)

## Reproduction

Use the parent study's complete registered forecasts, the published performance audio, and an unmodified 3GPP TS 26.443 encoder and decoder. The eight seeded draws per nonzero erasure level replace whole standard frames before decoding from the track start. The scorer hashes the intact stream and PCM. The listening receiver needs only one IQ and its installed model files.

```sh
study=examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/performance-erasure
scratch=work/dec02-spectrum/music-artist-diversity/erasure
mkdir -p "$scratch"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for clip in primary second duet; do
  python "$study/measure.py" "$clip" "$scratch/$clip.json"
  python "$study/timing.py" "$clip" "$scratch/$clip-clock.json"
done
```
