# Expanding the station speech training set

This experiment holds the receiver, its fifteen 10 ms speech-band gains, model architecture, strength and test clocks fixed while expanding its KCBS-2 speech donors. The seven donors in the prior station model form a nested baseline. New donors and four new held clips are independently screened across four equal sectors of the authenticated 22 h 42 min November 15 archive. Open-set Korean word activity and spectral duplicate checks control admission. The original November 15 IQ does not enter training or testing. [Quality criteria](protocol.md) · [Corpus selection](screen-protocol.md) · [Seven-donor station model](../README.md)

The screen accepted 25 new training clips and four fresh validation clips from 38 candidates. The nested training set totals 32 clips and 768 seconds. The four fresh validation excerpts total 96 seconds. The largest similarity across all 783 repeated-excerpt checks was 0.171 against the registered exclusion threshold of 0.70. A second PCM decode reproduced all 29 selected clip hashes. [Selection receipt](screen.json)

The streamed regression reproduced the original seven-donor model and its shuffled-training control with absolute differences below 5 × 10⁻¹¹ across model arrays. Each new recording is stock-encoded through the same 13.2 kbps SWB-maximum path, masked to the 22 retained octets, and rendered by the same pitch-synchronous IQ speech pipeline. All 38,400 stock frames carry 13.2 kbps, with 34,836 signalled SWB and 3,564 WB. Each training clip receives equal weight. The streamed fit used 28,793,117 bytes of regenerable intermediate files, released after its second pass. [Numerical nesting check](nested.json) · [Fit and donor preparation](expanded_train.py)

**The 32-donor model failed the registered broadcast criterion.** The first primary passage gained on both AM definitions, while the second regressed. The mean gains over the seven-donor model were +0.00069 on full AM and +0.00030 on the lower sideband, below the required +0.002. The seven-donor station model remains the opt-in receiver profile. [Frozen prediction hashes](held.json) · [Waveform scores](results.json)

| November 28 interval, seconds | Full AM, 7 donors | Full AM, 32 donors | Lower sideband, 7 donors | Lower sideband, 32 donors |
|---|---:|---:|---:|---:|
| 57–76 | 0.31167 | 0.31418 | 0.31695 | 0.31924 |
| 95–114 | 0.27121 | 0.27009 | 0.27394 | 0.27225 |
| 6–12 | 0.28361 | 0.28601 | 0.27261 | 0.27512 |
| 38–51 | 0.28583 | 0.29093 | 0.27985 | 0.28362 |
| 54–57 | 0.31975 | 0.32372 | 0.29768 | 0.30238 |
| 76–95 | 0.29121 | 0.29035 | 0.27618 | 0.27630 |

The 32-donor model beat both time controls on every November 28 interval. The first two rows are the primary passages. The other four yielded duration-weighted gains of +0.00186 on full AM and +0.00196 on the lower sideband. KSS improved on 19 of 32 readings with a paired median gain of +0.00046 over seven donors. FLEURS improved on 17 of 24 with a paired median gain of +0.00141. No reading reached 0.60 eSTOI with the expanded model. Every silent 20 ms word stayed silent and all nine signed test waveforms stayed within the 31,456 peak ceiling. [Per-reading scores and matched controls](results.json)

Across four fresh November 15 archive clips, two improved over the seven-donor model and the paired median change was +0.00054. Across the five earlier held clips, three improved and the paired median was +0.00098. The November 19 and 20 transfer readings rose from 0.33410 to 0.33509 and 0.38712 to 0.38981, respectively. The expanded model beat the rotated and shuffled controls on all nine held archive clips. Independent reproduction matched all nine held RF and reading waveform digests and 272 eSTOI measurements. [Archive waveforms](station-seal.json) · [Archive scores](station-results.json) · [Registered decision](decision.json)

From the project root, use the parent study's model files, pinned archive and working copies of the held RF projections. The nested pass verifies the seven-donor reproduction. The expanded pass removes the regenerable per-donor cache after sealing the larger model.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation/expanded-corpus
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/screen_more.py"
python -B "$study/expanded_train.py" nested
python -B "$study/expanded_train.py" expanded
python -B "$study/compare.py" freeze
python -B "$study/compare.py" score
python -B "$study/compare.py" station
python -B "$study/summarize.py"
```
