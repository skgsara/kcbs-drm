# TCX initial gain and decoded music level

The midpoint between the two possible TCX gain indices tracks changes in decoded PCM level in four of the five open music recordings. Vibeace reverses that relationship, including within the exact same mode octet. Across the five recordings, the median increase in Spearman correlation over shuffling within the same source and mode is 0.708 for full-frame RMS. The corresponding increases for the three frequency bands are 0.705 for 80–3500 Hz, 0.817 for 3.5–8 kHz and 0.662 for 8–16 kHz. [Protocol](protocol.md) · [Source and PCM hashes, timing and band scores](receipt.json)

| A1 music recording | Gain observations | Median width in gain-index steps | RMS ρ, aligned | RMS ρ, shuffled |
| --- | ---: | ---: | ---: | ---: |
| Brahms | 1,755 | 28 | 0.698 | −0.010 |
| Fishin | 3,844 | 33 | 0.554 | 0.018 |
| Vibeace | 2,464 | 55 | −0.131 | −0.009 |
| Wangjaesan, Seashore | 6,627 | 33 | 0.770 | 0.016 |
| Nov 27 programme, stock re-encoding | 605 | 35 | 0.894 | 0.077 |

In each observed 20 ms frame, the directly received bits specify two possible seven-bit gain indices. The midpoint is a descriptive statistic fixed before scoring. None of the 15,295 pairs agreed on a single index. One Vibeace frame was the sole representative of its mode and was excluded from both paired scores. The comparator is complete stock output for the open development recordings, including an A1 re-encoding of the published 30 s Nov 27 reconstruction. This experiment measures the ordering of decoded frame levels. Absolute gain and waveform amplitude remain undetermined from the bounds alone.

The 3205 kHz native IQ projection has 2,704 frames carrying both gain possibilities. They span 38 runs, with a median distance of 54 index steps between the possibilities. The longest run lasts 527 consecutive frames (10.54 s). At 6140 kHz, four consecutive frames carry the field (0.08 s), with a median distance of 38.5 steps. Neither projection yields an exact gain index. The IQ measurements use original slot coordinates for coverage only.

Each pair of points in the plot shows the two fully read gain possibilities for one frame, expressed as the initial EVS gain multiplier in decibels relative to unity. Audio level also depends on the spectrum, its normalization and refinement. [3205 kHz gain plot](3205-gain.png) · [Plot reproduction](plot_run.py)

From the repository root, use the five prepared open A1 development sources and the stock EVS binaries used by `scripts/build_mask_benchmark.py`. The optional `--rf` arguments add the coverage counts for the two native projections.

```sh
OPENBLAS_NUM_THREADS=1 python examples/dec01/direct-acoustics/tcx-gain-pcm/evaluate.py \
  work/tcx-gain-pcm.json \
  --rf work/dec01-iq/gsc-receiver-3205/diversity/transport/direct-slots.npz \
       work/dec01-iq/gsc-receiver-6140/diversity/transport/direct-slots.npz
cmp work/tcx-gain-pcm.json examples/dec01/direct-acoustics/tcx-gain-pcm/receipt.json
```
