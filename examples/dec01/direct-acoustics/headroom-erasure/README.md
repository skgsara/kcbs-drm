# Matched Korean speech calibration against stock EVS frame erasure

**Zero of 56 authored readings reached the 25% frame-erasure benchmark or 0.60 eSTOI** with either IQ-only waveform. Relative to the released receiver, the protected equalizer reduced median equivalent erasure from **64.88% to 64.07%** on 32 KSS readings and from **68.93% to 68.50%** on 24 forced-SWB FLEURS readings. These figures compare the original 20 ms EVS programme with the same programme after whole-frame loss and native concealment. An IQ estimate's equivalent percentage describes its eSTOI on that curve; its physical reception rate is measured separately. [Registration](protocol.md) · [Each utterance, all draws and calibration brackets](results.json)

| Cohort | Median stock eSTOI at 0 / 25 / 50 / 75% loss | Median IQ eSTOI, released → protected | Readings beyond 75%, released → protected |
|---|---|---|---:|
| KSS, 32 utterances | 1.000 / 0.785 / 0.559 / 0.282 | 0.397 → 0.408 | 1 → 1 |
| Forced-SWB FLEURS, 24 utterances | 1.000 / 0.769 / 0.515 / 0.268 | 0.322 → 0.326 | 3 → 2 |

All in-range protected readings fell between the 50 and 75% stock controls. Their finite values spanned 54.81–71.07% on KSS and 61.80–74.89% on FLEURS. The IQ estimates fell below even the median of the three 25% draw scores for every utterance. Median paired protected-minus-released eSTOI was +0.00486 and +0.00237 respectively. The complete continuous KSS waveform scored 0.4022 against stock (64.50% equivalent erasure). Complete FLEURS scored 0.3136 (69.94%). No intact November 28 EVS reference entered the study, so these numbers establish no broadcast erasure percentage.

![Stock decode eSTOI falls with IID frame loss. Both median IQ estimates fall between the 50 and 75 percent loss controls.](curves.png)

On each 32 kHz programme, a single stock decoder process handled every frame, including intervening pauses, for each seed and impairment level. The scorer cropped all utterances after that continuous decode. Three predeclared IID random draws provided nested 0, 25, 50 and 75% loss masks. The validator independently regenerated every loss bit and checked each retained G.192 record against the original, including all 264 bit symbols; each discarded frame became one four-byte bad-frame indicator. All six zero-loss streams and their complete decoded PCM matched the originals byte-for-byte. The 56 three-seed mean curves were all monotone. [24 decode hashes and frame counts](decodes.json) · [Independent wire and signed PCM checks](validation.json)

On the three individual loss draws, the protected median equivalent erasure ranged from 63.34% to 63.88% on KSS and from 68.15% to 69.43% on FLEURS. No single draw gave an utterance a pass at 25%. The primary numbers use each utterance’s three-draw mean curve before inversion. An independent full rerun reproduced all 24 masks, stock input and output files, complete numerical curves and estimate scores. [Individual-draw sensitivity](draws.json) · [Replay verification](repeat.json)

## Replay

Supply the 32-utterance native-rate KSS and the 24-utterance forced-SWB FLEURS authored streams, stock binary and prior headroom forecast/checksums at their registered paths. Use a fresh output directory. [KSS provenance](../kss-readback/README.md) · [FLEURS provenance](../korean-readback/bandwidth-control/README.md) · [IQ waveform estimates](../contextual-speech/waveform-objective/headroom/README.md)

```sh
d=examples/dec01/direct-acoustics/headroom-erasure
w=work/erasure-korean-replay
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/run.py" decode --work "$w"
python -B "$d/calibration_check.py" --calibration "$w" --out "$w/validation.json"
python -B "$d/run.py" score --work "$w"
python -B "$d/draws.py" "$w/results.json" "$w/draws.json"
python -B "$d/plot.py" "$w/results.json" "$w/curves.png"
```
