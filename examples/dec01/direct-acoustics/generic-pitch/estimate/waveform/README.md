# Late GENERIC pitch feedback in a matched speech renderer

Adding estimated late GENERIC delays raised median whole-recording eSTOI from **0.3066 to 0.3104** on the four held-out A1 recordings. Always preferring the restrained quantizer also reached **0.3104**. The continuity estimator's median paired advantage over that control was **0.0003**. The Korean recording reached **0.2406** and remained beyond its 75% equivalent-erasure endpoint. [Registered comparison](protocol.md) · [All scores and waveform hashes](result.json)

| Recording | Ordered VOICED baseline | Always restrained | Estimated branch | Shuffled choice | Estimated equivalent erasure |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hyun, Korean | 0.2379 | 0.2396 | 0.2406 | 0.2383 | >75% |
| During Music | 0.2996 | 0.3012 | 0.3006 | 0.3014 | 70.1% |
| With a Flower | 0.3136 | 0.3196 | 0.3202 | 0.3181 | 67.7% |
| Anticipation | 0.3184 | 0.3227 | 0.3227 | 0.3195 | 67.2% |

The added adaptive feedback covered 7,948 subframes in 3,974 ambiguous words. The estimator improved all four recordings over the original VOICED baseline, by a paired median of 0.0035 eSTOI. Its paired median gain over shuffled choices was 0.0022, and *During Music* scored lower than both GENERIC controls. The registered improvement of 0.02 and the 25% equivalent-erasure quality target remain unmet. [Per-source stock calibration](../../../speech-calibration.json)

All four previous baseline waveforms, carrier excitations, estimated LPC filters and broad-band predictions matched their prior SHA-256 hashes. Reuse the frozen band matrices from the original VOICED study, or regenerate them with its predictor. Run the following from the repository root in the project's Python environment. [Original band predictor and replay](../../../voiced-pitch/trajectory/band-fusion/README.md) · [Current scorer](evaluate_waveforms.py)

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B \
  examples/dec01/direct-acoustics/generic-pitch/estimate/waveform/evaluate_waveforms.py \
  --bands work/dec02-pitch/trajectory/band-fusion/bands \
  --output work/dec02-spectrum/generic-estimate/waveform-check.json
```
