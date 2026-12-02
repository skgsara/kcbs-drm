# Stock encoder input and KCBS speech modes

The November 28 recording supplies the first octet of every 20 ms word in the four speech windows used here. The joint signalling table in public EVS assigns those octets to bandwidths, coding cores and coder types. The archived inputs come from separate KCBS-2 programmes on November 15, 19 and 20. Each clip has a pre-existing identity and stock-encoding hash. This experiment asks whether conditioning those archive waveforms before stock encoding can reproduce the broadcast mix of modes and durations across separate sources and passages. [Protocol](protocol.md) · [Earlier station corpus](../expanded-corpus/README.md)

Previous work already measured the signalled bandwidth of the complete receiver captures and laboratory recordings. The paired Seoul experiment established sensitivity to frequency-dependent input gain, and the station adaptation experiment followed the effect of 7 versus 32 training clips through to acoustic comparisons. Here the calibration target consists of native mode occupancies and consecutive mode transitions on fixed broadcast windows. [Bandwidth survey](../../../../../korean-readback/mode-survey/README.md) · [Broadband Korean controls](../../../../../broadband-korean/README.md) · [Paired spectral encoding](../../../../../paired-spectral-encoding/README.md) · [Seoul spectrum tests](../../../../../seoul-spectrum/README.md)

**A 6 dB increase reproduced the broadcast bandwidth on every scored archive word. It failed the registered test for reproducing the mix and sequence of speech modes.** On the seven development clips, the mean of occupancy and ordered-pair total variation distances (smaller is closer) fell from 0.3733 untreated to 0.3394. Comparative scores were 0.4346 for the RMS level adjustment, 0.6941 at −6 dB, 0.8991 for the 4.5 kHz low-pass and 0.9484 for the 7.5 kHz low-pass. The +6 dB arm overloaded an average 0.969% of development input samples under the 1% group limit, reaching 3.47% on one clip. Gain and saturation are inseparable within this arm. All 41 untreated stock streams reproduced their pre-existing hashes. [Sealed calibration](selection.json) · [Measured controls, source hashes and held comparisons](results.json)

| Held archive clips | Nov 28 passage, s | Untreated distance | +6 dB distance | Absolute gain and paired 95% interval | Relative gain |
|---|---|---:|---:|---|---:|
| 25 additional November 15 | 57–76 | 0.4348 | 0.4109 | 0.0238 [−0.0097, 0.0647] | 5.5% |
| 25 additional November 15 | 95–114 | 0.4129 | 0.3917 | 0.0212 [−0.0061, 0.0545] | 5.1% |
| Nine existing validation | 57–76 | 0.3048 | 0.1946 | 0.1102 [0.0205, 0.2293] | 36.2% |
| Nine existing validation | 95–114 | 0.3106 | 0.2146 | 0.0960 [0.0132, 0.2052] | 30.9% |

The nine-clip mean cleared the group threshold. The November 19 clip worsened by 0.0074 and 0.0093. The November 20 clip worsened by 0.0017 on the first passage and improved by 0.0009 on the second. The 25-clip cohort fell below both required effect sizes. Full results preserve separate occupancy and transition scores and individual clip gains. [Registered decision and clip-level measurements](results.json)

## What the radio and archives carried

Each radio passage below contains 950 observed headers and all 949 adjacent pairs. The first has a single transform word. The second contains 34 HQ and 40 TCX20 words. The preselected reference archive clips also contain varied modes, including transform sequences. The table pools observed laboratory words after dropping the first second of each independently started stock stream. Header counts differ from the earlier whole-stream study by exactly 50 words per donor. [Mode counts and run durations](results.json)

| Source | Words | SWB | GENERIC | VOICED | INACTIVE | GSC AUDIO | TRANSITION | HQ or TCX20 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Nov 28, 57–76 s | 950 | 950 | 473 | 249 | 130 | 0 | 97 | 1 |
| Nov 28, 95–114 s | 950 | 950 | 404 | 273 | 109 | 0 | 90 | 74 |
| Seven untreated archive donors | 8,050 | 7,499 | 3,717 | 2,008 | 0 | 0 | 611 | 1,714 |
| All 32 untreated archive donors | 36,800 | 33,236 | 14,584 | 8,181 | 800 | 507 | 2,304 | 10,424 |
| Nine separate untreated validation clips | 10,350 | 8,501 | 5,761 | 3,185 | 0 | 1 | 824 | 579 |

The +6 dB input made all 47,150 scored archive words SWB. The 25 separate donors went from 800 INACTIVE words to 378, while 11.5–13.7% of the registered radio words were INACTIVE. The unchanged input to the stock encoder for the zero control generated 1,150 consecutive SWB INACTIVE words after startup. The seeded noise control yielded 1,092 GENERIC, one TRANSITION and 57 HQ words. Both controls scored farther from each held radio passage than the untreated nine-clip mean. Observed mode runs had 20/40 ms medians for the first/second passage and 40 ms in each untreated archive cohort. The corresponding fractions of adjacent mode changes were 32.0%/30.7% on the radio, 27.6% for the seven, 23.1% for the additional 25 and 27.3% for the nine. Runs end at each clip, coverage gap or passage edge. [Run distributions and controls](results.json)

| Source | Median GENERIC excitation energy, dB | Median VOICED excitation energy, dB | Median unambiguous GENERIC pitch, Hz |
|---|---:|---:|---:|
| Nov 28, 57–76 s | 41.44 (460) | 46.78 (249) | 127.84 (196) |
| Nov 28, 95–114 s | 41.44 (384) | 46.78 (273) | 118.24 (139) |
| Seven untreated archive donors | 37.89 (3,306) | 44.96 (1,874) | 110.11 (1,472) |
| Additional 25, untreated | 37.89 (9,556) | 40.17 (5,694) | 121.90 (4,245) |
| Additional 25, +6 dB | 41.44 (10,783) | 44.96 (6,184) | 122.20 (4,668) |
| Nine validation clips, untreated | 37.89 (4,573) | 43.27 (2,633) | 124.88 (2,167) |
| Nine validation clips, +6 dB | 45.02 (5,722) | 48.77 (3,195) | 125.49 (2,589) |

Parentheses give the number of eligible physical observations. Energy is the codebook `Es_pred` residual excitation value. Pitch is the adaptive-codebook frequency in the third 5 ms subframe of a supported GENERIC word when the carried bits pin one period. Eligibility depends on the mode and payload, so changing encoder input changes the measured subset. The experiment establishes a corpus mismatch in INACTIVE use and sensitivity of the public encoder's bandwidth decision to level. The source waveforms are different programmes and may have different speakers, pauses, content and archive processing. This evidence does not identify the transmitter's signal chain or measure intelligibility. The acoustic runtime and its training set retain their previous settings. [Direct field reader](../../../../../../../../scripts/evs_direct_acoustics.py) · [Counts, percentiles and signed decision](results.json)

Run from the project root with the parent study's pinned archive excerpts and November 28 native projection available in `work/`. The program allocates one PCM input and one stock G.192 output per active worker and discards them when each clip completes.

```sh
python -B examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation/encoder-mode-calibration/calibrate.py
```
