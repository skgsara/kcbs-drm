# Two additional November 27 music comparison passages

Two previously unscored passages yielded **1.92 seconds** of continuous, active comparison audio outside the established 5.20–17.20 s benchmark. Against the historical programme reconstruction, the seven-donor estimate reduced pooled low-band spectral distance from **10.989 to 10.388 dB**. Both passages improved. The second remained worse than its matched 75% additional-erasure control. The two independent RF receptions produced identical signed samples throughout both passages. [Pre-registered extension](protocol.md) · [Complete measurements](results.json)

| Programme seconds | Active 20 ms frames | Text-supported / inferred target words | Shipped distance | Seven-donor distance | Extra 25% / 75% erasure distance | Candidate audio |
|---|---:|---:|---:|---:|---:|---|
| 21.00–22.00 | 50 | 12 / 38 | 10.375 dB | 9.734 dB | 3.892 / 12.929 dB | [1.00 s WAV](nov27-3205-candidate-ledger-1050-1100.wav) |
| 27.00–27.92 | 46 | 11 / 35 | 11.655 dB | 11.099 dB | 3.349 / 9.971 dB | [0.92 s WAV](nov27-3205-candidate-ledger-1350-1396.wav) |
| Pooled by active frame | 96 | 23 / 73 | 10.989 dB | 10.388 dB | 3.632 / 11.512 dB | |

The clips contain only the candidate samples from 3205 kHz. They are separate files because the source intervals are 5.00 seconds apart. On all 1,192 common words with 64 fully received neighbouring words on each side, the independent 6140 kHz estimate matched the 3205 kHz estimate sample for sample. The released baseline matched both corresponding shipped WAVs across all 1,320 and 1,340 received frames. The original 12-second benchmark has its own distinct 3.516 and 10.488 dB erasure calibrations. [Original seven-donor comparison](../README.md) · [Earlier erasure controls](../../on-air-music-quality/README.md)

## Comparison coverage and decoder history

Outside the old benchmark, the 900-slot ledger contains 205 contributor-labelled text-supported words, 345 inferred words, and 350 erasures. Only 369 slots have both a supplied current and following word inside an outside interval. The following word matters because the stock decoder advances its normal 32 kHz output by 74 samples. The scorer verified that shift against a separate uncompensated full-stream decode. Each scored 640-sample reference therefore draws directly from two supplied decoder output blocks. Earlier losses can still influence decoder state. The historical reconstruction used external programme comparisons and leaves the 11 opaque broadcast octets without independent clear labels. [Coverage and every run](geometry.json) · [Published historical word ledger](../../../../nov27/frames.csv)

At common full RF context, **203** forward-supplied slots in 61 separate runs were available, with 202 above the reference activity threshold. The two primary runs additionally required ten preceding consecutive supplied frames (200 ms) and at least 25 retained frames. A 121-word early supplied run ended at ledger index 141, before either receiver had the required context. Later supplied runs of 61 and 62 words at indices 1040 and 1340 produced the two primary comparisons. Eight other forward-supplied slots had enough context only at 6140 kHz, in four fragments. They contribute no additional primary duration. [Geometry procedure](geometry.py) · [Receiver-specific results](results.json)

| Required consecutive prior supplied frames | Number of disjoint runs | Active slots | Shipped / seven-donor distance | Matched extra 25% / 75% |
|---:|---:|---:|---:|---:|
| 0 | 61 | 202 | 11.338 / 10.618 dB | 3.610 / 11.291 dB |
| 5 | 2 | 106 | 11.020 / 10.392 dB | 3.539 / 11.403 dB |
| 10 | 2 | 96 | 10.989 / 10.388 dB | 3.632 / 11.512 dB |
| 25 | 2 | 66 | 11.175 / 10.576 dB | 3.473 / 9.620 dB |
| 50 | 2 | 16 | 13.136 / 12.188 dB | 3.627 / 8.495 dB |

These rows reuse nested portions of the same two receptions. For every measurement, three additional 25% and 75% random-erasure draws started on the original 1,500-slot clock, preserved the original losses, and used only supplied G.192 words for additional erasures. Every stock comparison decoded from programme start and used exactly the candidate's scored coordinates and reference activity. The six original 12-second calibration draws reproduced their published values. The short, partly inferred comparator constrains conclusions about absolute quality. It provides no independent test of melody recognition. [Stock and waveform scores](results.json) · [Offline scorer](score.py)

## Reproduction

Run with the archived November 27 inputs, the shipped WAVs and the sealed music-donor-spectrum forecasts. The geometry program uses transport and historical word-presence data before the scoring program reads comparison waveforms. Outputs are written under `work/dec02-spectrum/music-donor-spectrum/extended`.

```sh
d=examples/dec01/direct-acoustics/music-donor-spectrum/extended
w=work/dec02-spectrum/music-donor-spectrum/extended
OPENBLAS_NUM_THREADS=1 python -B "$d/geometry.py"
OPENBLAS_NUM_THREADS=1 python -B "$d/score.py"
for file in geometry.json results.json nov27-3205-candidate-ledger-1050-1100.wav nov27-3205-candidate-ledger-1350-1396.wav; do
  cmp "$d/$file" "$w/$file"
done
```
