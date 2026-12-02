# TCX predictor periods in the original November 27 music IQ

On the published 12-second passage, **both the 3205 and 6140 kHz IQ projections supplied pitch intervals on 236 frames**. All 236 had complete analysis windows. One was the sole eligible frame in its mode and could not be shuffled. The strongest repeat period in the reconstructed music PCM fell in the directly observed intervals on **220 of the 235 paired frames (93.62%)**. Within-mode shuffling of the same intervals gave **51.50%**, a difference of **42.11 percentage points**. The frequencies captured the same performance, and the two scores share one historical waveform reference.

![Short and long overlap pitch intervals, stock reference pitch and local PCM periodicity across the original 12 seconds](pitch.png)

Each pair of vertical marks spans the physically possible predictor frequencies under the two overlap lengths. A point in the upper panel gives the reconstructed stream’s stock-decoded predictor period, expressed as a frequency. The lower panel selects the strongest integer-lag normalized autocorrelation in a centered 60 ms PCM window. A polyphonic waveform can contain multiple periodicities, so neither panel supplies note labels. Gaps indicate frames without an independently determined active predictor.

## Timeline and provenance

The published passage runs from 5.20 to 17.20 seconds of the original 30-second ledger, frames 260–859 inclusive. The scorer looks up each frequency’s projection independently using the received counter, phase, cycle and one-based position. It checks the original A00002 projection hashes and all jointly available direct bits. The historical G.192 file enters a separate validation path that decodes all 1,500 frames in order, including the earlier erasures. The 16 kHz trace uses the released decoder’s `-no_delay_cmp` timeline. The resulting PCM segment matches every sample in the released `fully-supplied-12s.wav`.

The historical stream combines text-supported and inferred frames. External FM and CD recordings contributed to its original reconstruction. The RF field reader uses no external reference, estimated overlap selector or unavailable payload octet. The gain, pitch and periodicity comparisons assess that reader against an existing reconstruction. [Historical audio provenance](../../../../../docs/november-2026.md) · [Original dual-frequency IQ alignment](../../../../nov27/validation/iq-projection-score.json)

The historical ledger contains 350 erased slots overall, 70 before this passage and zero within it. Both captures supplied all 600 slots and matched all 105,600 comparable directly carried bits. Of the 527 TCX20 slots, 13 were mode FD, 69 FE and 445 FF. The historical ledger classifies 132 of those 527 as text-supported and 395 as inferred.

| Stock comparison | 3205 kHz agreements | 6140 kHz agreements |
|---|---:|---:|
| Global gain index equals one of the two directly read candidates | 527/527 | 527/527 |
| Global gain index bits invariant across overlap layouts | 506/506 | 506/506 |
| Directly determined predictor enable flag | 424/424 | 424/424 |
| Zero predictor gain when directly determined off | 188/188 | 188/188 |
| Active predictor index, lag and Hz in the applicable interval | 236/236 | 236/236 |
| Directly determined named octave | 88/88 in octave 2 | 88/88 in octave 2 |

All 527 reconstructed TCX20 words selected the short overlap layout. Both directly observed intervals went into each acoustic comparison. No active predictor gain index was directly observed. On the 236 enabled frames the historical decoder reported gain indices 1, 2 and 3 on 40, 171 and 25 frames respectively. No exact global gain index or active pitch period was established from the two possible layouts in this passage. [Field-by-field denominators and projection hashes](result.json)

## Replay

Use the two hashed November 27 IQ projections at the paths in the [alignment receipt](../../../../nov27/validation/iq-projection-score.json), the registered stock source and the floating-point decoder in `work/evs_gcc_independent/`. Supply NumPy, SciPy, Matplotlib and the adjacent stock trace helpers. Run from the repository root and use a fresh work directory.

```sh
study=examples/dec01/direct-acoustics/tcx-ltp-pitch/on-air
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python "$study/compare.py" \
  --work work/dec01-iq/tcx-ltp-pitch-onair-replay
```

The [protocol](protocol.md) fixes the excerpt, field comparisons, window timing and 31 within-mode derangements. The [receipt](result.json) contains individual denominators, unmatched fields, control hits and hashes.
