# Applying the station-trained spectral correction to the graph-free receiver

The frozen station model improved all six November 28 intervals on both independent reference definitions when applied to bundled-pitch audio. It used 168 seconds of November 15 station archive audio in training. The input carrier differed from the graph-assisted audio on which the model was fitted. No refitting used the holdouts. [Training study](../../envelope-diagnostic/station-adaptation/README.md) · [Fixed transfer protocol](protocol.md) · [Sealed signed forecasts](forecasts.json)

| DRM interval | Bundled pitch, full AM | Station transfer, full AM | Rotated gains, full AM | Shuffled model, full AM | Graph station, full AM | Station transfer, lower sideband |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 57–76 s | 0.3004 | 0.3067 | 0.2957 | 0.2995 | 0.3117 | 0.3098 |
| 95–114 s | 0.2558 | 0.2692 | 0.2496 | 0.2576 | 0.2712 | 0.2729 |
| 6–12 s | 0.2623 | 0.2759 | 0.2631 | 0.2627 | 0.2836 | 0.2655 |
| 38–51 s | 0.2719 | 0.2777 | 0.2668 | 0.2736 | 0.2858 | 0.2715 |
| 54–57 s | 0.3008 | 0.3088 | 0.2920 | 0.3021 | 0.3198 | 0.2846 |
| 76–95 s | 0.2818 | 0.2838 | 0.2763 | 0.2825 | 0.2912 | 0.2668 |

Mean gains on the two 19-second primary intervals were 0.00984 against full AM and 0.01107 against the lower sideband. The four ancillary intervals together gained 0.00536 and 0.00505 respectively, weighted by duration. Every station-transfer score exceeded both negative controls at the corresponding interval and reference. The graph-assisted station waveform scored higher in every broadcast interval. [All scores, source clocks and gates](results.json) · [Hear 57–76 s](nov28-57-76.flac) · [Hear 95–114 s](nov28-95-114.flac)

| Held stock Korean controls | Improved | Median paired eSTOI gain | At 0.60 |
| --- | ---: | ---: | ---: |
| KSS | 30 / 32 | 0.01740 | 0 / 32 |
| FLEURS | 23 / 24 | 0.01875 | 0 / 24 |
| November 15, 19 and 20 station clips | 5 / 5 | 0.03490 | 0 / 5 |

On the same authored stock speech, median equivalent frame erasure was 55.36% for KSS and 64.39% for FLEURS with the bundled station receiver. The graph-assisted station model measured 54.74% and 63.69%, respectively. Each profile had 0 of 56 readings match stock audio decoded with 25% frame loss. One KSS and two FLEURS readings were worse than the 75% calibration endpoint on each profile. [Per-reading erasure curves, paired gains and censoring](erasure/results.json) · [Reproduction](erasure/measure.py)

The transferred renditions preserved native silent words and had zero clipped samples. All five held station clips used the same archived source, full stock decode and observed-octet projection as the study on the graph-assisted carrier. The preparation also reproduced all signed samples of the previously frozen graph-free Seoul s05 carrier at its native word origin. The complete November 28 output contains 9,497,600 mono samples at 32 kHz, with WAV SHA-256 `18460851b3d52e2427a8464a406cac2fdcd18a9fe5a1234af87b139b2f940332`. [Waveform and input identities](forecasts.json)

To run the released profile on a 12 kHz interleaved complex-float capture, use this command.

```sh
python scripts/listen_kcbs_iq.py recording.cf32 work/station-listen --sample-rate 12000 --bundled-pitch --station-speech --stable-music
```

In an isolated release tree, this command consumed all 3,600,000 complex samples of the original 6140 kHz recording in 118.25 seconds. All 118 shipped files matched the published manifest, totaling 94,842,892 bytes. The station weights used 401,610 bytes. All seven fitted arrays matched their archived training values. The test denied graph imports and external recordings through Python and native file access. The receiver opened the staged IQ and weights, completed with zero graph import attempts, and reproduced all 9,497,600 signed samples and both listening excerpts. The stable music WAV matched the separate graph-assisted replay byte for byte. [Isolated graph-free receipt](isolated.json) · [Paired graph-assisted receipt](../../envelope-diagnostic/station-adaptation/isolated/results.json)

Blind readback on this exact station-corrected WAV yielded **zero verified words in 79 seconds**. CTC and Vosk returned 62 and 93 multisyllabic tokens. The readers agreed on zero timed words with each other or the independent AM Whisper transcript. The rotated control produced 62 / 80 tokens, shuffled donor weights 66 / 83, phase-scrambled noise 3 / 3, and the original bundled pitch 57 / 73. All 199 displaced clocks also had zero strict matches. Five distinct AM words met the registered multisystem reference requirement. No candidate reached the additional sideband check. [Blind readback registration](word-protocol.md) · [Sealed hypotheses](word-hypotheses.json) · [Timed word results](word-results.json)

The transfer uses the original authentic and donor-shuffled fitted models, the station study's fixed nonlinear schedule and the received native projection. Runtime input for inference is the matching bundled-pitch carrier and its projection, both derived from one IQ. Full stock and the two AM reference definitions enter only evaluation. The receipt writers require fresh output paths. [Forecast](freeze_transfer.py) · [Independent reference scoring](score_transfer.py)
