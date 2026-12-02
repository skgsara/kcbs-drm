# Combining the received pitch trajectory with estimated speech-band energy

Using the ordered pulse carrier to distribute predicted band energy raised median whole-recording eSTOI to **0.3066** from **0.2747** with the registered noise-phase baseline. The Korean score rose from **0.2206 to 0.2379**. Every source improved. The paired median gain of 0.0236 exceeded 0.02 against the band baseline. The paired gains of 0.0029 over the midpoint carrier and 0.0060 over the shuffled-neighbor carrier missed the same threshold. The roadmap's 0.60 demonstration threshold remains unmet. [Per-source eSTOI and waveform hashes](result.json)

| Whole-recording eSTOI | Original band model | Normalized midpoint | Normalized ordered | Normalized shuffled | Ordered phase only | Normalized clean carrier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hyun, Korean | 0.2206 | 0.2320 | **0.2379** | 0.2206 | 0.2286 | 0.4038 |
| During Music | 0.2727 | 0.2981 | **0.2996** | 0.2987 | 0.2893 | 0.4525 |
| With a Flower | 0.2768 | 0.3101 | **0.3136** | 0.3049 | 0.3002 | 0.5006 |
| Anticipation | 0.2981 | 0.3162 | **0.3184** | 0.3151 | 0.3099 | 0.4838 |

On 2,813 independently periodic reference windows, the ordered normalized output reproduced the pitch to within one semitone on **57.2%**, compared with **28.1%** for seeded phase, **41.7%** for midpoint and **43.4%** for shuffled neighbors. On Korean alone the respective scores were 56.4%, 34.4%, 43.0% and 36.3%. The matched clean-carrier control reached 98.0% pooled pitch agreement and 0.4681 median eSTOI. The roadmap's matched speech erasure curves place the ordered English scores at 70.2%, 68.3% and 67.6% equivalent erasure. The Korean score remains below its 75% erasure control of 0.2697. [Matched stock calibration](../../../speech-calibration.json)

The spectral model predicts energy in 32 frequency bands from the directly carried EVS fields in each speech word. Its training set includes the other three development recordings and 24,000 frame centers from English RAVDESS speech. Separately, received signed pulses and the pitch trajectory drive a continuous excitation filter, followed by a stable donor-estimated LPC filter. All four held-out broad-band predictions reproduced the earlier study's hashes. All twelve carrier waveforms reproduced the earlier midpoint, ordered and shuffled-neighbor hashes. [Spectral model](../../../speech-generalization/README.md) · [Pitch carrier](../waveform/README.md) · [Registered comparison](protocol.md)

Each 40 ms window advances by 20 ms on the stock timeline. At a supported GENERIC or VOICED center, the phase-only renderer uses the carrier's phase in low-frequency FFT bins. The normalized renderer preserves the carrier's complex spectral shape within each low band, scaling all its bins together so the band's energy equals the model prediction. This preserves localized harmonics and timing. Both use the original seeded noise phase outside eligible frames and bands. The highest substituted bin was 5,475 Hz. DC retains its original phase. The relative band-power discrepancy stayed below 1.0 × 10⁻¹⁵ on all four ordered outputs. The two controls that change the trajectory leave the directly observed pulses, timing, gains, model magnitudes and donor LPC coefficients in place. The reference-phase controls use the clean target waveform only for estimating the attainable quality with a known carrier. [Implementation](score.py) · [Full receipt](result.json)

## Reproduction

Run from the repository root with the project Python environment, the four pinned open G.192/PCM sources and stock filter traces, the frozen RAVDESS training arrays and a C compiler. The first command refits the spectral model separately for each held-out recording and checks its band matrix against the earlier timing study. Run the scorer after it has produced all four matrices. Use a fresh directory and file name.

```sh
s=examples/dec01/direct-acoustics/voiced-pitch/trajectory/band-fusion
w=work/band-fusion-replay
mkdir -p "$w"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python -B "$s/predict.py" "$w/bands"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python -B "$s/score.py" "$w/result.json" "$w/bands"
cmp "$s/result.json" "$w/result.json"
PYTHONDONTWRITEBYTECODE=1 python -B "$s/test_render.py"
```
