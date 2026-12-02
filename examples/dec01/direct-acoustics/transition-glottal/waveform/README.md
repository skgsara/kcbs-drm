# Reconstructing a transition onset from its received glottal impulse

In the fixed 18-second November 28 broadcast comparison, using 40 directly received glottal impulses reduced median error on the first 8 ms of each affected word from **0.685 to 0.220 dB** against the separately received AM. Shuffling complete impulses among slots of the same transmitted mode gave **0.524 dB**. The ordered waveform's median signed correlation with the AM rose from **−0.090 to 0.154**. Whole-passage eSTOI decreased from **0.2541 to 0.2530**. The measured improvement applies to these short onset waveforms. [Broadcast scores](radio-result.json) · [Fixed timing and separate AM sample provenance](../../simulcast-validation/extended/README.md)

The same operation improved the median of the source-level onset errors by **1.18 dB** across four open A1 recordings and **0.84 dB** across four Seoul IQ recordings. It beat the existing renderer on three of four sources in each cohort, and the matched shuffle on every source. The full open recordings' median paired eSTOI changes were +0.00058 and +0.00040. [Registration](protocol.md) · [Full waveform and source scores](result.json)

| Source | Direct onsets | Baseline onset error | Ordered | Shuffled | Whole eSTOI, baseline → ordered |
|---|---:|---:|---:|---:|---:|
| Hyun, Korean | 272 | 2.023 dB | 0.312 dB | 2.317 dB | 0.2957 → 0.2967 |
| During Music, English | 5 | 1.651 dB | −0.690 dB | 1.520 dB | 0.3429 → 0.3432 |
| With a Flower, English | 30 | 2.252 dB | 1.598 dB | 3.376 dB | 0.3427 → 0.3435 |
| Anticipation, English | 32 | 3.519 dB | 4.533 dB | 5.651 dB | 0.3585 → 0.3584 |
| Seoul s02 | 12 | 4.817 dB | 4.201 dB | 6.240 dB | 0.1861 → 0.1865 |
| Seoul s11 | 3 | 3.655 dB | 4.712 dB | 4.882 dB | 0.1853 → 0.1852 |
| Seoul s27 | 54 | 2.566 dB | 1.507 dB | 3.441 dB | 0.2612 → 0.2633 |
| Seoul s36 | 45 | 2.405 dB | 1.243 dB | 2.920 dB | 0.2938 → 0.2942 |
| November 28 broadcast | 40 | 0.685 dB | 0.220 dB | 0.524 dB | 0.2541 → 0.2530 |

Onset error is the per-source median of the event error's energy relative to reference energy after 200–4,000 Hz filtering. Lower values are better; zero dB means equal error and reference energy. Each event uses its observed position in a fixed 8 ms span at the word's beginning. The 453 open-control spans cover 3.624 seconds across 26,618 words. Two sources contain only three or five eligible onsets. The November 28 passage is a follow-on comparison inside the existing simulcast timing study. Its independent AM channel includes receiver filtering and its own amplitude scale. The comparison uses the previously fixed offset without fitting level, lag or polarity. It does not identify spoken words. [Open wave hashes](manifest.json) · [Broadcast wave hashes](radio-manifest.json)

## From received bits to samples

The supported TC_0_0 transition words have received octets 0, 8 and 9 and first octet 62 or 63 (hexadecimal). The 3GPP codec supplies an exact signed and scaled glottal prototype at a known sample in the first 5 ms subframe. The decoder can place a second impulse and add other excitation. The previous stock check confirmed all 21,696 known first-impulse samples on the four A1 controls. The production estimate in this comparison uses noise phase in these transition slots. [Public field register and stock trace](../README.md)

For each targeted word, the renderer upsamples the known excitation from 12.8 to 32 kHz, filters it using a minimum-phase approximation to the existing 32 predicted spectral bands, and matches its low-frequency energy to the existing local waveform. It replaces the low-frequency part of the baseline's first 256 samples with 1 ms fades. This normalization removes the global gain of the prototype, so the comparison principally tests the observed sign, shape and location. The remaining PCM samples are byte-identical. The candidate uses the calibrated 16-bit PCM and its existing source-disjoint band estimates. The four A1 sources each use their own excluded recording fold. The Seoul tests use the first uninterrupted minute of each of the four specified, excluded speakers. [Production primitive](../../../../../scripts/kcbs_glottal_waveform.py) · [Ordered and shuffled test arms](onset.py) · [Source hashes and separation](sources.py)

The broadcast test first reproduced the original single-command November 28 receiver's PCM across 6,000 slots and captured its predicted bands. For the fixed DRM seconds 57–75, all 900 slots were complete. The three resulting waveforms were frozen before opening the strict AM reference. The AM step read only the previously validated raw 6100 kHz prefix [0,70.5) and reproduced the earlier 0.254077 baseline eSTOI. An independent check reproduced the eight open sources' onset-error results with another filter implementation and confirmed all 24 waveform hashes. A separate 32 kHz sample-grid interpolation and transfer-function filter reproduced the AM scores to within 2 × 10⁻⁹. The production primitive reproduced the same 27 baseline, ordered and shuffled PCM arrays across the eight open recordings and the broadcast. [Independent open-source measurements](independent-errors.json) · [Broadcast predictor and scorer](radio.py) · [Original production receiver](../../../../../scripts/estimate_kcbs_speech.py)

The three complete-slot playback projections from `--reacquire` contain **91 of 8,087** affected words on the original 3205 kHz recording, **377 of 9,437** on 6140 kHz and **57 of 14,794** on the November 19 raw IQ. These correspond to up to 0.728, 3.016 and 0.456 seconds of waveform modification. Three 6140 onsets begin a contiguous run; one 3205 onset and one 6140 onset end a run. The study counts the slots actually admitted to playback. [Coverage receipt](coverage.json)

## Reproduction

Use the published intelligibility-training model predictions and calibrated baseline WAVs, the four named A1 streams and the original Seoul received IQ projections. These artifacts are generated by the earlier source-disjoint study. The separate stock PCM scoring command opens target references only after all estimates have been saved. The radio step uses the original single-command receiver output and the named CF32 reference. Use a fresh working directory. [Open-source data and fitting instructions](../../intelligibility-training/README.md) · [Simulcast capture and receiver](../../simulcast-validation/extended/README.md)

```sh
d=examples/dec01/direct-acoustics/transition-glottal/waveform
w=work/transition-glottal-waveform-replay
p=work/dec02-spectrum/simulcast-validation
mkdir -p "$w"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/test_onset.py"
python -B "$d/study.py" freeze "$w/frozen"
cmp "$d/manifest.json" "$w/frozen/manifest.json"
python -B "$d/study.py" score "$w/frozen" "$w/result.json"
cmp "$d/result.json" "$w/result.json"
python -B "$d/radio.py" freeze "$w/result.json" "$p/receiver-estimated" "$w/radio"
python -B "$d/radio.py" score "$w/radio" "$p/6100-12k.cf32" "$w/radio-result.json"
cmp "$d/radio-result.json" "$w/radio-result.json"
python -B "$d/coverage.py" work/dec02-spectrum/receiver "$w/coverage.json"
cmp "$d/coverage.json" "$w/coverage.json"
```
