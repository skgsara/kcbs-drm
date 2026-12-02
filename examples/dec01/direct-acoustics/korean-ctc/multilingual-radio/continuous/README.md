# Continuous Korean readback of the November 28 broadcast

**No multisyllabic Korean word from the IQ estimate passed the registered readback over 79 seconds.** The uninterrupted 54–114 s passage scored **0.256 eSTOI** against independently received 6100 kHz AM. The speech target is 0.60. The three passages cover every interval that passed the earlier signed-pulse timing tests. They add 35 seconds to the earlier 44-second large-model readback. [Timing evidence](../../../simulcast-validation/sideband-reference/README.md) · [Earlier readback](../strong-model/README.md)

## Timed speech recognition

| DRM seconds | Automatic AM language | Automatic DRM language | AM words, forced Korean | DRM words, forced Korean | Timed DRM/AM matches, forced | Timed DRM/AM matches, auto | Distinct AM words with a CTC or Vosk witness |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 6–12 | ko | en | 12 | 0 | 0 | 0 | 0 |
| 38–51 | ko | pl | 13 | 3 | 0 | 0 | 1 |
| 54–114 | ko | pl | 80 | 110 | 0 | 0 | 4 |

The independent timestamp parser enumerated **0 forced-Korean and 0 automatic** matched DRM/AM pairs over all 79 seconds. The 35 additional seconds contributed 0 and 0. Reversed DRM produced 0 and 0 simple pairs. Each strict word needed the same two-or-more-syllable Hangul spelling in both Whisper language modes on both recordings and one Korean CTC or Vosk reading on AM, all within a common second. The matched, reversed and strongest of 199 displaced strict counts were **0, 0 and 0**. The result did not pass the registered lexical test. [Main score](results.json) · [Independent audit](timing-audit.json)

On the AM recording, forced-Korean Whisper and at least one independently trained recognizer agreed at the recorded time on 5 distinct multisyllabic words, against a maximum of 1 under 199 displacements. The comparison on the added 35 seconds was 3 matched and 0 displaced. Both Whisper language modes recovered the authored stock control word **퍼센트가** (ko 3.430 s, auto 3.430 s). For the separate wrong-window comparison, the selected DRM start was 45 s. It yielded 0 strict words against the six-second reference, with a maximum of 0 across 63 eligible starts. [Reference and timing controls](timing-audit.json)

## Waveform intelligibility and coverage

| DRM seconds | Interval | Matched eSTOI | Shifted AM | Reversed DRM |
| --- | --- | ---: | ---: | ---: |
| 6–12 | Six-second panel | 0.241 | 0.038 | -0.024 |
| 38–51 | Additional 13 seconds | 0.254 | 0.043 | 0.014 |
| 54–114 | Continuous minute | 0.256 | -0.007 | 0.006 |
| 54–57 | Additional 3 seconds | 0.281 | 0.088 | -0.020 |
| 76–95 | Additional 19 seconds | 0.252 | -0.024 | -0.011 |
| 57–76 | Earlier 19-second control | 0.280 | -0.002 | -0.018 |
| 95–114 | Earlier 19-second control | 0.220 | -0.017 | -0.016 |

The three main panels are disjoint. The shorter cuts in the table lie inside those panels. The shift is five seconds on each panel except 6–12 s, where it is three seconds. For the three-second sensitivity cut, the five-second circular shift wraps to two seconds. The scores use the carrier-synchronous, sideband-weighted AM. Earlier measurements of this same receiver waveform against envelope-demodulated AM were 0.270 and 0.215 on the two 19-second passages. [Waveform measurements](waveform.json) · [Previous receiver and reference](../../../contextual-speech/waveform-objective/headroom/README.md)

Of 13 prespecified six-second tiles covering 78 of 79 seconds, **0/13** reached 0.60. All 13 matched scores exceeded the largest wrong-time score. Matched scores ranged from 0.205 to **0.320** (DRM 72–78 s). Across 199 wrong-time draws, the 95th percentile of the strongest tile was 0.072, the maximum was 0.113, and 0 draws equalled or exceeded the strongest matched tile. Each draw retained all 13 tiles. The final second of the 38–51 s panel is included in its full-panel result. [Every six-second tile and control draw](coverage.json)

The natural AM upper and lower sidebands scored 0.874–0.974 eSTOI against each other across the same tiles (median 0.946, averaging both directions per tile). Reapplying the original carrier-synchronous weighting reproduced the full AM reference with maximum absolute sample error 0. The sidebands share the same analogue reception. [AM control](coverage.json)

The receiver used only the November 28 6140 kHz IQ to synthesize the 32 kHz speech estimate. Offline validation used an independently captured 6100 kHz AM signal at the previously established AM-minus-DRM offset of −5.28546875 s. All forward and reversed DRM recognitions were sealed before AM recognition on these panels. The original six-second raw recognitions were reused after exact input equality. The lexical and eSTOI measurements concern the three registered intervals of this recording. [DRM seal](drm-hypotheses.json) · [AM seal](am-hypotheses.json) · [Reproduction and protocols](reproduce.md)

A subsequent pitch-driven synthesis raised continuous-minute eSTOI to 0.291 on the same sideband reference. Independent Korean CTC and Vosk readbacks of that waveform each yielded zero same-time multisyllabic words with the AM. [Pitch-driven readback and controls](voiced-recheck/README.md)

At the acoustic-event level, the pitch-driven IQ matched 247 of 299 sideband-consensus nuclei and 243 of 295 estimated syllable starts in these same passages. The physical detectors were validated on manually annotated Korean speech. [Nucleus and onset timing](syllable-timing/README.md) · [Native event CSV and stereo excerpt](syllable-timing/playback/README.md)
