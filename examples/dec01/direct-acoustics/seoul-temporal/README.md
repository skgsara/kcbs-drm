# A temporal speech-spectrum model trained on 64 minutes of Korean interviews

The model reached **0.187 eSTOI** on the full 150-second Korean Hyun reading and **0.286 median eSTOI** over four held-out readings. It improved every reading over the previous Seoul forest. The earlier English-augmented Ridge remained better on Korean at **0.221**. The temporal model's median paired improvement over that Ridge was **0.007**, below the registered 0.030 threshold. [Protocol](protocol.md) · [Whole-source results and hashes](receipt.json)

| Held-out reading | Previous Seoul forest | Previous augmented Ridge | Temporal model | Within-mode shuffle | True bands, same vocoder |
| --- | ---: | ---: | ---: | ---: | ---: |
| Korean, Hyun | 0.151 | 0.221 | **0.187** | 0.050 | 0.640 |
| During Music | 0.279 | 0.273 | **0.290** | 0.103 | 0.681 |
| With a Flower | 0.251 | 0.277 | **0.282** | 0.081 | 0.645 |
| Anticipation | 0.274 | 0.298 | **0.306** | 0.111 | 0.681 |
| **Median eSTOI** | 0.263 | 0.275 | **0.286** | 0.092 | 0.663 |

Correctly timed spectra beat the within-mode shuffle on all four sources, with a median paired gain of **0.191 eSTOI**. Across recordings the median frame-wise error in the 32 log-amplitude bands was **8.68 dB** for the model and **12.10 dB** after shuffling. Subtracting each frame's mean error to measure spectral shape alone gave **7.41 dB** and **8.51 dB**, respectively. Supplying the target's measured bands to the same fixed-phase renderer gave a median eSTOI of **0.663**. That reference-only comparison measures the effect of envelope prediction error in this renderer. Both the Korean and the median predicted eSTOI fell short of 0.60. [Earlier forest and matched linear model](../seoul-spectrum/README.md) · [Earlier reference-band control](../synthesis/oracle_bands_receipt.json)

## Inputs and training

The network learned an eight-dimensional embedding for each directly received byte at positions 0, 2, 3, 5, 6 and 8, alongside 315 physical and binary features from the 22 universally observable octets. Four residual temporal convolutions use frames up to 300 ms before and after each estimate. The model has 59,168 trainable parameters and predicts only 32 continuous acoustic bands. At inference, all features come from one recording's direct projection. The noise phase, output length and frame timing match the earlier speech studies. [Network](network.py) · [Training and scoring](train.py)

The fixed Seoul cohort provided 192,000 consecutive frames across 16 four-minute interview excerpts. Each frame contributed once in every pretraining epoch. The earlier Seoul forest used 64,000 of these centers, so both training coverage and model architecture changed. The Seoul audio is from Yun et al., *The Korean Corpus of Spontaneous Speech*, licensed CC BY-NC 2.0. Each fold adapted the pretrained network on the other three A1 recordings and a subset of the Seoul blocks. The entire evaluated recording was withheld from fitting. The recording projects are separate, and cross-project speaker identity is undocumented. The four scores measure acoustic prediction on development material under complete receipt of the 22 visible octets. [Corpus and attribution](https://www.openslr.org/113/) · [Seoul preparation](../seoul-spectrum/README.md)

## Reproduction

Prepare the hash-pinned Seoul streams, the four A1 clean stock reference replays and the stock EVS decoder as in the preceding study. The preparation command decodes the Seoul sources, checks all 16 PCM hashes, and caches the local projected features and target bands. The model uses NumPy/BLAS on one CPU thread. No candidate waveform is saved. [Recording preparation](prepare.py) · [A1 reference setup](../issue4-acelp/README.md)

```sh
d=examples/dec01/direct-acoustics/seoul-temporal
w=work/dec01-iq/seoul-temporal
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python -B "$d/prepare.py" --cache "$w/features"
python -B "$d/train.py" --cache "$w/features" --output "$w/replay.json"
cmp "$d/receipt.json" "$w/replay.json"
```
