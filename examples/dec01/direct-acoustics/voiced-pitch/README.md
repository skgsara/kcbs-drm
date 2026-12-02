# Pitch periods carried by KCBS VOICED frames

One 3205 kHz IQ recording supplied pitch-period bounds in 5,915 five-millisecond subframes. The 6140 kHz IQ supplied 15,551. In open Korean and English speech the independently measured acoustic period fell inside the observed bounds on 97.7–99.1% of periodic test windows. The midpoint of an interval identified the period to within one semitone much less often. [Measurements](result.json) · [Protocol](protocol.md)

![Received pitch-frequency bounds in the longest uninterrupted run in each recording](broadcast.png)

The shaded range gives the lowest and highest possible EVS predictor frequencies for each subframe, from packet-receipted bits in that recording. The longest consecutive stretches were 740 ms and 680 ms. A VOICED mode identifies an encoder decision. The recording's acoustic pitch, spoken words and speaker identity have no independent labels here.

## What the receiver exports

In 13.2 kb/s SWB/TBE VOICED words, the first absolute pitch index spans ten bits. Its four high bits arrive in the seventh octet. The public decoder maps these bits to an interval up to 15.75 samples wide at 12.8 kHz. The receiver withholds an interval that might trigger the stock invalid-pitch reset. Three five-bit relative indices then shift and sometimes narrow the range within the same word. When both possible extremes imply the same change and the preceding fractional lag is determined, that change is exact. The receiver makes no continuity assumption between words. [Field reader](../../../../scripts/evs_voiced_pitch_bounds.py)

The `direct_voiced_pitch.file` report entry points to a NumPy archive. `ticks`, `slots`, and `mode_octets` address the original 20 ms words. `lag_low`, `lag_high`, and `exact_change` have four entries per word in 12.8 kHz samples. `NaN` marks unavailable entries. For each inclusive lag interval, `12800 / lag_high` and `12800 / lag_low` give the frequency bounds in Hz.

| Broadcast input | Bounded subframes | Exact within-word changes | Nonzero exact changes | Median interval width |
| --- | ---: | ---: | ---: | ---: |
| 3205 kHz, default | 5,744 | 2,870 | 2,389 | 3.86 semitones |
| 3205 kHz, diversity | 5,915 | 2,954 | 2,459 | 3.86 semitones |
| 6140 kHz, default | 14,345 | 7,171 | 5,639 | 4.89 semitones |
| 6140 kHz, diversity | 15,551 | 7,773 | 6,116 | 4.89 semitones |

## Comparison with the public decoder and recorded speech

On all four open development streams, the unmodified EVS decoding calculations placed all 17,148 stock pitch periods inside the reported intervals and matched all 8,567 reported changes. For a separate acoustic measurement, we used a centered 40 ms YIN window on the stock-decoded PCM and scored windows that passed the periodicity criterion. A hit allows half a core sample for acoustic measurement error. The shuffle column gives the mean over 31 permutations of interval rows among words sharing the same mode octet. [Scoring code](check.py)

| Open recording | Periodic windows | Acoustic period in interval | Shuffled intervals | Geometric midpoint within one semitone |
| --- | ---: | ---: | ---: | ---: |
| Hyun, Korean | 10,071 | 99.10% | 39.78% | 40.06% |
| During Music | 2,129 | 97.65% | 50.26% | 57.49% |
| With a Flower | 2,213 | 97.92% | 53.38% | 37.91% |
| Anticipation | 2,466 | 98.01% | 54.19% | 38.77% |

When the midpoint drove the speech synthesizer, its output reproduced the reference pitch within one semitone on 41.6% of a separate set of 2,813 strongly periodic 60 ms windows, up from 5.8% with the previous excitation. Whole-recording Korean eSTOI rose from 0.0564 to 0.0853. The listening criterion is 0.60. [Waveform comparison](../pulse-lpc-waveform/voiced/README.md)

Fitting one offset per word to reduce pitch jumps across consecutive words improved mean within-one-semitone agreement with YIN from 43.8% to 65.5% on the same four recordings. A separate waveform experiment found a median 22.4 percentage-point improvement in pitch agreement over the arithmetic midpoint when both drove the same synthesis filter. Korean eSTOI reached 0.0918. [Across-word estimate](trajectory/README.md) · [Waveform tests](trajectory/waveform/README.md)

![Estimated acoustic pitch within the received intervals on both broadcasts](trajectory/broadcast.png)

The line uses `estimated_lag_samples` and `estimated_pitch_hz` from the separate `estimated_voiced_pitch.file` archive. `run_first_coordinate` and `run_last_coordinate` identify the inclusive run used for each word in units of `tick * 20 + slot`. The plotted signal contains no reference-audio input. To reproduce the overlay, add `--estimates` and the two respective `estimated-voiced-pitch.npz` paths to the plot command below.

## Reproduce

Use the four stock-encoded open sources from the [speech development experiment](../issue4-acelp/result.json), the local 3GPP C source tree and a C compiler. Generate the two diversity receiver directories under a shared parent with the names used below. Each contains its own primary projection and a diversity projection. Choose fresh output filenames.

```sh
d=examples/dec01/direct-acoustics/voiced-pitch
r=work/dec02-pitch
OPENBLAS_NUM_THREADS=1 python -B "$d/check.py" work/voiced-pitch-replay.json --receivers "$r"
cmp work/voiced-pitch-replay.json "$d/result.json"
python -B "$d/plot.py" "$r/3205-diversity/diversity/transport/voiced-pitch-bounds.npz" \
  "$r/6140-diversity/diversity/transport/voiced-pitch-bounds.npz" work/voiced-pitch.png
```
