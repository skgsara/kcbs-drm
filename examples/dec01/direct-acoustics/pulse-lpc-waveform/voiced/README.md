# Received VOICED pitch ranges improve reconstructed speech periodicity

Adding midpoint delays from the received EVS pitch ranges raised pitch agreement from **5.8% to 41.6%** on 2,813 periodic windows from four open speech recordings. Including the additional signed pulse samples gave 42.0%. Shuffling the midpoint delays within the same transmitted mode reduced agreement to 18.9%. The independent reference for these comparisons was the pitch measured from the aligned stock-decoded PCM. [Protocol](protocol.md) · [Results and waveforms' fingerprints](result.json)

The bounded delays also improved whole-recording eSTOI on every source. With donor-estimated LPC filters the median rose from **0.2176 to 0.2306** using just the delays, a paired gain of 0.0158. Adding newly observed pulse samples as well yielded 0.2281, a paired gain of 0.0145. Both gains were below the predeclared 0.02 margin. Korean eSTOI with both additions was 0.0833, below the 0.60 listening criterion.

| Open recording | Original eSTOI | Extra pulses | Bounded delays | Both | Both with clean LPC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hyun, Korean | 0.0564 | 0.0555 | 0.0853 | 0.0833 | 0.4150 |
| During Music | 0.2226 | 0.2234 | 0.2349 | 0.2339 | 0.6032 |
| With a Flower | 0.2127 | 0.2106 | 0.2264 | 0.2222 | 0.5574 |
| Anticipation | 0.2460 | 0.2474 | 0.2638 | 0.2636 | 0.5843 |

With clean target LPC and the same directly driven excitation, the median eSTOI rose from 0.5584 to 0.5709 for the combined signal. Extra pulses alone gave a median paired change of −0.00008 with donor filters and +0.00009 with clean filters. The median paired combined gains over shuffled LPC, shuffled pulses, and shuffled midpoint delays were 0.0927, 0.0026 and 0.0097 respectively. Each control preserved the other signal components.

## Pitch on contiguous VOICED speech

Each row below counts centers of three consecutive VOICED frames with strong periodicity in the stock PCM. Success means the estimated pitch of the synthesized waveform fell within one semitone of the pitch estimated independently from that PCM. The autocorrelation analysis used the same 60 ms window for both. Success rates in the summary above pool the windows and therefore give more weight to the longer Korean source.

| Recording | Reference-periodic windows | Original agreement | Bounded delays | Both | Shuffled midpoint delays |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hyun | 1,728 | 5.7% | 40.7% | 40.5% | 16.1% |
| During Music | 345 | 3.8% | 54.2% | 55.7% | 26.1% |
| With a Flower | 360 | 7.8% | 40.0% | 41.1% | 23.3% |
| Anticipation | 380 | 6.1% | 35.5% | 37.6% | 20.8% |

The median paired gain in pitch agreement from both changes was 34.1 percentage points across the four recordings. Mean absolute autocorrelation error at the independently measured reference lag also improved on each source. Autocorrelation sometimes selects an octave-related period, and this metric measures periodicity only.

## What changed

The observed VOICED ranges enabled 12,861 additional 5 ms subframes of delayed excitation feedback across the recordings. Each synthesized delay used the midpoint of the observed acoustic period interval when its width was at most 16 samples. All 8,567 available directly determined changes agreed with the changes between successive midpoint delays. The extra-pulse arm added 3,278 exactly determined nonzero samples in 2,793 frames while retaining the original amplitudes of the complete tracks. Those two interventions drive the [parent study's causal all-pole filter](../README.md).

The repeated original arms reproduced all eight previous donor-LPC and clean-LPC waveform hashes and scores. Replaying the 13 conditions per source using independently regenerated stock filter traces reproduced all 52 waveform hashes, eSTOI scores and periodicity measurements. Its development criteria and all four open training/test splits were registered before scoring.

To reproduce from the repository root, use the [parent study's prepared development streams, stock filter traces and Python environment](../README.md). Supply a fresh output filename.

```sh
PYTHONDONTWRITEBYTECODE=1 python examples/dec01/direct-acoustics/pulse-lpc-waveform/voiced/run.py \
    /tmp/voiced-pulse-lpc.json
cmp /tmp/voiced-pulse-lpc.json examples/dec01/direct-acoustics/pulse-lpc-waveform/voiced/result.json
```
