# Learning the speech spectrum from more speakers

The reference experiment estimated 32 acoustic bands from octets carried directly in each simulated KCBS word. With its original model held fixed, adding training audio from 24 English-speaking actors improved all four development recordings. Median eSTOI rose from 0.245 to 0.275. For Korean speech it rose from 0.086 to 0.221, and median within-frame spectral shape error fell from 8.25 to 6.68 dB. None of the four recordings reached the 0.60 broadcast demonstration threshold. [Registered comparison](protocol.md) · [Full results](receipt.json)

| Target recording | Original ridge model | Ridge with extra English speech | Neural model with extra Korean and English speech |
| --- | ---: | ---: | ---: |
| Korean short story | 0.086 | 0.221 | 0.190 |
| English, During Music | 0.259 | 0.273 | 0.269 |
| English, With a Flower | 0.230 | 0.277 | 0.268 |
| English, Anticipation | 0.259 | 0.298 | 0.294 |
| **Median eSTOI** | **0.245** | **0.275** | **0.268** |

The neural model uses 315 features per frame, including received bits, evidence flags and dequantized EVS controls. It was pretrained on 18,000 frame centers per language and adapted on three A1 sources before scoring the fourth. The Korean within-mode shuffle scored 0.063. The regression families, features and training sets differ between the last two columns. The effect of adding Korean data alone was not measured. In the neural protocol’s final sentence, “unsigned” is a wording error. The input words are uint8, and the features use only the confirmed direct columns. [Neural protocol](neural-protocol.md) · [Inputs](physical_features.py) · [All four folds and controls](neural-result.json)

On the four A1 speech calibration curves, the English-augmented ridge scores correspond to 69.4%–72.8% equivalent erasure on the English recordings. The Korean result falls below the lowest measured score at 75% erasure. Both trained models fall short of the roadmap’s 25% target. [Per-source calibration curves](../speech-calibration.json)

## Training material

- **English.** The fixed RAVDESS sample contains 576 recordings from 24 actors, totalling 34.43 minutes. There are two statements and 575 distinct source waveform hashes. The comparison used 24,000 frame centers for the ridge model. The data license is CC BY-NC-SA 4.0. [Attribution, selection and reproduction](training-protocol.md) · [Recording hashes](training-manifest.json)
- **Korean.** The separate neural experiment uses 121 utterances from Google FLEURS, totalling 25 minutes 23.1 seconds. The input was mono 16 kHz, resampled to the 32 kHz A1 encoder timeline. The archive is the public Korean development split, used here solely as training material. Google FLEURS is available under CC BY 4.0. These are different recording projects from the evaluated LibriVox material. The metadata do not identify individuals across projects. [FLEURS dataset and attribution](https://huggingface.co/datasets/google/fleurs) · [Input manifest and exact archive URL](korean-training-manifest.json)

## Replay

Run the English preparation steps in the training protocol, then the following from the project root in an environment with NumPy, SciPy, scikit-learn, pystoi, SoundFile and FFmpeg. The neural command reuses the four hash-pinned clean G.192 files and PCM from the local issue #4 development replay. The `--development` option accepts that replay directory. Keep the training audio and derived arrays in the work directory.

```sh
d=examples/dec01/direct-acoustics/speech-generalization
w=work/dec01-iq/speech-generalization
mkdir -p "$w/fleurs"
curl -fL 'https://huggingface.co/datasets/google/fleurs/resolve/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/ko_kr/audio/dev.tar.gz' -o "$w/fleurs/ko-dev.tar.gz"
python "$d/prepare_korean.py" "$w/fleurs/ko-dev.tar.gz" "$w/fleurs/training"
OPENBLAS_NUM_THREADS=1 python "$d/compare.py" --output "$w/ridge-score.json"
OPENBLAS_NUM_THREADS=1 python "$d/neural_spectrum.py" --output "$w/neural-score.json"
```
