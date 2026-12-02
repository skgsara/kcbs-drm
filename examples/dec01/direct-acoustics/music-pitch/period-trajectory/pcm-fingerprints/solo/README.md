# Recognizing *Mother’s Voice* from the November 19 solo IQ

The 110-second signed music estimate from the November 19 17:31:39 6140 kHz recording identified the Moranbong Band’s *Mother’s Voice*. Stock Chromaprint placed the excerpt at **147.952 seconds** in the public performance. The clock established in the earlier study predicted **147.95 seconds**. The matcher used only the ordinary listening WAV and the 20 public recordings. Every comparison was performed after the four IQ-only query fingerprints had been sealed. [Listen to the complete 110-second IQ estimate](mothers-voice-native-0-110s.flac) · [Public performance](https://archive.org/details/moranbong-band-mothers-voice) · [Registered comparison](protocol.md)

The receiver consumed all 298,538,240 complex sample pairs at 912,000 pairs per second. Its complete direct-octet projection and mask reproduced the earlier independent receiver byte for byte. Across the full 325.60-second native timeline, the music WAV contains 295.88 seconds from received slots and 29.72 seconds of reception gaps. The 110-second query contains **101.08 seconds of received audio and 8.92 seconds of digital silence**. Its first native word is 2,597,316,300. The listening command required the original signed CS8 IQ and fixed receiver assets. The archive was used offline for identification. [Source and WAV hashes](queries.json) · [Independent native reception](../../../../nov19-duet/received-period/queries.json)

| Native interval | Received / silence | Closest archive offset | Predicted offset | Correct track and clock | Other-track margin at the expected placement |
| --- | ---: | ---: | ---: | --- | ---: |
| 0–110 s | 101.08 / 8.92 s | 147.952 s | 147.95 s | Yes | 353 differing bits |
| 0–55 s | 48.88 / 6.12 s | 147.952 s | 147.95 s | Yes | 8 differing bits |
| 55–110 s | 52.20 / 2.80 s | 202.924 s | 202.95 s | Yes | 63 differing bits |
| 110–125 s | 10.70 / 4.30 s | 259.752 s | 257.95 s | Missed by 1.802 s | 0 differing bits |

The 110-second query had a unique best match among **15,299 complete placements** on the 20 recordings. It disagreed in 12,612 of 27,744 bits (45.46%). The best other recording differed in 12,965 bits, and the best placement on the same performance more than five seconds from the expected offset differed in 12,825 bits. All 99 searches with shuffled two-second groups differed more, spanning 12,787–13,165 bits. The fixed telephone-band positive controls recovered each of the four expected clocks, including the adjacent interval. The latter IQ query returned the correct performance, but nine placements beat the expected one. [Scores and shuffled controls](results.json) · [Independent XOR recount of all four queries and controls](independent.json)

The source halves each ranked the expected track and time uniquely first across 24,179 placements. The first half led the closest other track by only eight bits. Chromaprint offsets advance in steps of 0.124 seconds, so the small numerical difference between predicted and selected offsets does not measure millisecond timing precision. The match identifies the acoustic signature of the performance in the delivered waveform. The sung lyrics and the roadmap’s complete broadcast-audio quality target remain unverified.

A supplemental control randomized each waveform's Fourier phase, retained its spectrum before reapplying the exact RF silence, and searched the complete catalogue again. None of 20 controls on the 110-second query located the expected programme and clock. Their closest placements on any recording differed by 12,935 to 13,213 bits, above the actual 12,612. One of 20 controls located the expected programme and clock in the adjacent 15-second window. The method destroys the within-passage envelope as well as temporal spectral structure. [Registered RF-gap control](gap-control.md) · [All 40 gap controls](gap-results.json)

On the same signed 110 seconds, the vocal fundamental matched on 2 of 58 measurable words, and the bass fundamental matched on 66 of 127. An existing IQ-derived repeat-rate tone independently matched the bass fundamental on 1,034 of 3,053 measurable 20 ms words and distinguished bass from singer in the absolute-pitch test. Neither the ordinary waveform's dominant pitch nor its weaker harmonics established the lead vocal melody. [Source and pitch controls](stems/README.md) · [Weaker-harmonic test](harmonics/README.md)

On the complete 110 seconds, the delivered sound measured 17.024 dB against an intact stock EVS encode of this independent public performance. The local 25% erasure benchmark was 3.953 dB. On the received slots alone the distance fell to 12.459 dB against a 3.944 dB benchmark. These correspond to 86.21% and 78.46% equivalent stock-frame loss on the respective masks. [Full quality curves and both halves](quality/README.md)

## Reproduce

Use the public November 19 solo IQ in `work/dec01-iq/nov19-level/original.cs8`, the independent native projection and comparison catalogue from the preceding studies, and a fresh output location. The solo scorer expects the listening output at the location below. All executable and waveform hashes appear in the receipts. [Earlier catalogue verifier](../README.md) · [Native chronology](../../../../nov19-duet/received-period/chronology/README.md) · [Sampling clock, source and historical gaps](../../../../nov19-duet/received-period/time-sources.md)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/pcm-fingerprints/solo
python -B scripts/listen_kcbs_iq.py work/dec01-iq/nov19-level/original.cs8 \
  work/dec02-spectrum/programme-listening/nov19-solo-reacquire --sample-rate 912000 --reacquire
python -B "$study/solo.py" freeze
python -B "$study/solo.py" catalogue
python -B "$study/solo.py" score
python -B "$study/verify.py"
python -B "$study/gaps.py"
```
