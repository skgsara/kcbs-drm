# Speech synthesis with a temporal modulation objective

A single model estimated 32 spectral bands, their changes over 20 and 80 ms, and an auxiliary 23-band low-frequency LPC shape. A fixed trajectory solver combined the estimated bands and changes before noise-vocoder synthesis. The model used features from directly observed octets and their temporal context. Each target recording was excluded from training and fold adaptation. [Predeclared method and decision criteria](protocol.md)

| Development recording | Prior augmented Ridge eSTOI | Static head eSTOI | Trajectory eSTOI | Within-mode shuffle eSTOI | Spectral shape RMSE (dB) | LPC shape RMSE (dB) |
|---|---:|---:|---:|---:|---:|---:|
| Korean, Hyun | 0.221 | 0.196 | 0.196 | 0.071 | 6.09 | 5.28 |
| During Music | 0.273 | 0.257 | 0.279 | 0.099 | 7.17 | 6.50 |
| With a Flower | 0.277 | 0.243 | 0.274 | 0.045 | 6.44 | 5.95 |
| Anticipation | 0.298 | 0.281 | 0.292 | 0.093 | 7.16 | 6.88 |

The median trajectory eSTOI was **0.277**. Its median paired gain was **−0.004** against the Ridge baseline and **+0.190** against shuffled predictions. The trajectory solver improved the static-head score on the three English recordings. Korean reached **0.196**, below the 0.60 demonstration threshold. The centered spectral shape errors improved on all four Ridge results. Whole-source eSTOI and within-frame shape error therefore measured different changes. [Full results and source hashes](receipt.json) · [Ridge reference](../speech-generalization/receipt.json)

To reproduce, prepare the same [English and Korean training inputs](../speech-generalization/README.md) and the [four clean A1 reference recordings](../issue4-acelp/README.md). The scorer verifies the public manifests, training NPZs, and target PCM and bitstream hashes. Run from the repository root in its Python environment.

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python examples/dec01/direct-acoustics/speech-modulation/train.py \
  --output work/dec01-iq/speech-modulation-replay.json
```
