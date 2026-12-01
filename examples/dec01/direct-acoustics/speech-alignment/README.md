# Timing and spectral-synthesis checks

The previously measured RAVDESS-augmented Ridge speech estimate uses nominal frame timing. Advancing its output by a further 74 samples changed median paired eSTOI by −0.0018. In all 48 six-second windows, frame-to-frame changes in the 32 predicted log bands agreed most closely with the corresponding reference changes at zero shift among the three registered offsets.

The stock decoder's normal output matched its uncompensated output advanced by 74 samples, including the terminal zero padding, for all 9,355,520 samples. A separate source control verified the stock encoder's 310-sample input skip. Reconstructing the reference with all its FFT magnitudes and phases reproduced samples within 1.46 × 10⁻¹¹ int16 units.

| Spectral magnitudes | Phase | Median eSTOI | Korean eSTOI |
|---|---|---:|---:|
| Predicted 32 bands | Seeded noise | 0.275 | 0.221 |
| Predicted 32 bands | Reference | 0.436 | 0.397 |
| Reference 32 bands | Seeded noise | 0.663 | 0.640 |
| Reference 32 bands | Reference | 0.882 | 0.882 |
| Reference FFT bins | Reference | 1.000 | 1.000 |

Rows using reference magnitudes or phase require the known development audio. Their scores measure how much the model and renderer lose in this experiment. [Protocol](protocol.md) · [Four-source results and fixed offsets](receipt.json)

## Reproduction

Use the [RAVDESS training corpus](../speech-generalization/training-protocol.md) and the four clean A1 streams and stock PCM files from the [issue 4 development replay](../issue4-acelp/README.md). Run from the repository root with its Python environment, stock EVS encoder and decoder installed. `--manifest` and `--development` can point to other copies of those same hash-checked inputs.

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python examples/dec01/direct-acoustics/speech-alignment/evaluate.py \
  --output work/dec01-iq/speech-alignment-replay.json
```
