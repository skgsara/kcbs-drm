# Pitch across consecutive VOICED words

An estimate that favors a smooth pitch across word boundaries came within one semitone of the independently measured waveform period on **65.5%** of periodic subframes, averaged equally over four open speech recordings. The arithmetic midpoint of each received interval achieved **43.8%**, and smoothing with shuffled neighbors achieved **49.1%**. The ordered estimate improved against both controls on every source. [Protocol](protocol.md) · [Results and input hashes](result.json)

| Recording | Eligible VOICED words | Periodic waveform subframes | Waveform within one semitone: midpoint / ordered / shuffled | Stock lag within one semitone: midpoint / ordered / shuffled |
| --- | ---: | ---: | ---: | ---: |
| Hyun, Korean | 2,571 | 10,071 | 40.6% / 61.3% / 30.1% | 42.3% / 61.3% / 30.0% |
| During Music, English | 535 | 2,129 | 55.9% / 78.9% / 65.9% | 55.7% / 79.0% / 66.2% |
| With a Flower, English | 559 | 2,213 | 38.0% / 59.3% / 48.9% | 39.1% / 58.1% / 49.5% |
| Anticipation, English | 622 | 2,466 | 40.7% / 62.2% / 51.4% | 42.0% / 62.0% / 51.7% |

The stock decoder supplied a separate reference on all 17,148 bounded subframes. The ordered estimate came within one semitone of stock on 65.1%, compared with 44.8% for arithmetic midpoints, 42.5% for geometric midpoints and 49.3% for shuffled neighbors. The geometric midpoint achieved 43.6% against the waveform periods. Across the four recordings the ordered method met the registered materiality criterion for both targets. The percentages describe acoustic pitch accuracy on sustained periodic speech. No listener intelligibility score enters this experiment.

The estimator starts with four interval midpoints per 20 ms word. It shifts all four by the same bounded amount to reduce jumps between adjacent words. Each contiguous run is fitted independently, so an absent word, unsupported mode or missing interval breaks the estimate. The four recordings contained 834 runs of eligible words, including 206 singletons. All 8,567 directly known within-word changes were preserved to floating-point precision. The comparison shuffles whole four-subframe intervals among words of exactly the same mode within a source, performs the same fit at the original eligible positions, then returns each estimate to its own word. Thus even the shuffled control retains every word’s own bounds.

The whole-file receiver exports the same fitted periods in `estimated_voiced_pitch.file`. The archive stores continuous lag estimates at 12.8 kHz and frequencies in Hz for each eligible 5 ms subframe. Its bounds and within-word evidence remain available in `direct_voiced_pitch.file`. [Estimator](../../../../../scripts/evs_pitch_trajectory.py) · [Waveform comparison](waveform/README.md)

The frozen study fit moved byte for byte to the receiver scripts at SHA-256 `3b34fe81c57e3669da56ba2b9125c093ec6dcb45834e69d3bebf08b619e0bfc1`. The current implementation retains this fit for runs under 128 words. Longer runs solve the same constrained equations using linear memory and a projected iteration with an error bound of 10⁻⁸ core samples. On 32 constructed runs of 127–160 words drawn from the four open recordings, the largest difference from the dense reference was 3.4 × 10⁻⁹ samples. A separate continuous 10,000-word test preserved every pitch interval and fixed anchor. Replaying both studies reproduced every numerical field and waveform hash. The result records the current estimator SHA-256. [Solver regression tests](../../../../../scripts/test_estimated_voiced_pitch.py)

## Reproduce

Use the same four hash-pinned public A1 streams, 32 kHz reference PCM, stock EVS sources and Python environment as the [within-word study](../protocol.md). The evaluation builds a temporary decoder probe, verifies its PCM hash and estimates waveform periods with the same 40 ms YIN windows. The `--a1` option overrides the development cache. From the repository root, supply a fresh output path.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python \
  examples/dec01/direct-acoustics/voiced-pitch/trajectory/evaluate.py work/trajectory-replay.json
cmp work/trajectory-replay.json examples/dec01/direct-acoustics/voiced-pitch/trajectory/result.json
```
