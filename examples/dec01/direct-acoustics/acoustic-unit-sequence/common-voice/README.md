# Frozen acoustic-state correction on Korean Common Voice

The improvement measured on 32 KSS readings from one speaker did not transfer at the registered +0.010 eSTOI threshold. On eight independent Common Voice speakers, the paired median gain over released playback was **+0.00114** (95% paired-speaker bootstrap interval −0.00296 to +0.00295). Five speakers improved. The earlier KSS paired median gain was +0.01574. [Registration](protocol.md) · [Complete measurements](results.json) · [Earlier KSS measurements](../results.json)

Each Common Voice programme combines 16–26 recordings by one speaker on its published native EVS slot clock. Across 167 recordings and the registered pauses, the eight programmes contain 46,696 words, or 933.92 seconds. These CC0 Korean recordings were previously used in another study. The acoustic-state model and its 0.75 correction strength were frozen using sixteen Seoul speakers. The test used the 22 observed octets per word from locally authored streams. All programme samples, including pauses, enter each whole-programme eSTOI score. [Source roster](../../broadband-korean/sources.json) · [Training verification](../verification.json)

| Comparison | Median eSTOI | Paired candidate gain | 95% paired interval | Speakers with positive gain |
|---|---:|---:|---:|---:|
| Candidate HMM | 0.29131 | | | |
| Released receiver | 0.29182 | +0.00114 | −0.00296 to +0.00295 | 5/8 |
| Independent frames | 0.29112 | −0.00092 | −0.01001 to +0.00074 | 2/8 |
| Waveform-only HMM | 0.28782 | +0.00221 | +0.00183 to +0.00487 | 8/8 |
| Within-mode shuffled observations | 0.28902 | +0.00075 | +0.00028 to +0.00325 | 7/8 |
| Constant state prior | 0.29249 | +0.00108 | −0.00291 to +0.00184 | 5/8 |
| HMM at full strength | 0.28625 | +0.00339 | +0.00048 to +0.00630 | 7/8 |

The visible observations improved scores over the waveform-only and shuffled controls. Temporal smoothing underperformed independently classified frames on six of the eight speakers. No programme reached 0.60. The candidate fell 9.61 dB and 6.05 dB below stock on the two programmes dominated by native wideband modes. The largest clipped fraction was 0.050%. Each result describes an authored Common Voice programme. No lexical recognition or new broadcast recording was evaluated.

Two independent forecast processes regenerated every input projection, all 56 complete signed WAVs and all eight posterior archives identically. The released audio also matched all eight historical playback hashes. The evaluator checked both complete inventories before opening the registered stock and original input PCM. Scoring again from the second set of WAVs reproduced the complete result byte for byte. The historical released writer saturates at ±32767, and the new treatments use the full signed 16-bit range. The result records preclipping separately from signed-PCM rail hits. [Forecast hashes](forecasts.json) · [Receiver](../receiver.py) · [Evaluation](evaluate.py)

Run from the repository with its scientific Python environment and the prior study caches. Use new output paths for each independent pass.

```sh
s=examples/dec01/direct-acoustics/acoustic-unit-sequence/common-voice
w=work/dec02-spectrum/acoustic-unit-sequence/common-voice
export PYTHONPATH=work/dec02-spectrum/vocoder-tools
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python "$s/forecast.py" "$w/check-a"
python "$s/forecast.py" "$w/check-b"
python "$s/evaluate.py" "$w/check-a" "$w/check-b" "$w/rechecked.json"
cmp "$w/rechecked.json" "$s/results.json"
```
