# Hear the musical repeat rate from one KCBS IQ recording

This CPU-only research command receives a single IQ recording, estimates a repeat rate every 20 ms and plays the trajectory as a tone. It uses the frozen seven-donor model. On a registered 12-second November 27 excerpt, the rate was within one semitone of the independently measured CD period on **320 of 473 reliable frames (67.7%)**. Among 226 reliable frames with directly signalled TCX period support, 206 matched (91.2%). A repeating component can be a fundamental, harmonic or subharmonic of polyphonic sound. Melody, timbre, words and original phase remain unresolved by this track. [Listen to the registered 12 seconds](../3205-repeat-rate.wav) · [Listen to the full, unguided 26.4-second reception](3205-full-repeat-rate.wav) · [Independent performance comparison](../performance/README.md)

From the repository root, use an installed finite-input Dream receiver and the numerical Python environment. The model is included. The first command uses the complete run. The second reproduces the exact published excerpt with its original context boundaries.

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/receiver
iq=work/dec01-iq/nov27-research/KCBS2_20261127T061722Z_3205kHz_IQ.wav
dream=work/dream-clear-control/dream
python -B "$study/receive.py" "$iq" work/period-full --dream "$dream"
python -B "$study/receive.py" "$iq" work/period-excerpt --dream "$dream" \
  --start-native 2631293400 --seconds 12
```

Open `repeat-rate/estimate-001.wav` in the output directory. `repeat-rate/periods.npz` contains the absolute native word coordinates, the estimated frequency in Hz, the sequence and independent-frame grid indices, and a Boolean TCX-support indicator. Absolute words use `20 × native tick + slot`. The optional duration is a multiple of 20 ms. The top-level `report.json` records the IQ, model, projection and WAV hashes, and maps every WAV sample range back to the native clock. Ordinary stereo IQ, raw CS8 and raw CF32 use the normal receiver's input rules. Supply `--sample-rate` for raw inputs and `--offset-hz` when the channel is offset from the recorded centre. The existing `--diversity` and `--reacquire` options operate on the same input. [Receiver setup](../../../../../../README.md) · [Playback entry point](receive.py)

## What the complete reception changes

The fixed study began with a 600-word crop from each independent IQ. In the full, unconditional runs at 3205 and 6140 kHz, 591 of those 600 sequence states equal the registered states. The final nine change in both when later received music participates in temporal inference. The independent frame estimate changes in just one of the cropped words. Across all 1,320 words shared by the two full receptions, 1,315 sequence states agree. Oscillator phase begins at zero at each received run; a waveform cut out of a longer run has a different phase origin. [Native comparisons, durations and hashes](receptions.json)

| Single IQ run | Received complete words | Contiguous runs | Words with TCX support | Gap silence within files |
|---|---:|---:|---:|---:|
| Nov 27, 3205 kHz, 12-second registered crop | 600 | 1 | 236 | 0 s |
| Nov 27, 3205 kHz, full input | 1,320 | 1 | 369 | 0 s |
| Nov 27, 6140 kHz, full input | 1,340 | 1 | 369 | 0 s |
| Nov 19, 17:00:52, full 912 kHz CS8 with diversity and reacquisition | 260 | 8 | 0 | 44.4 s |
| Nov 28, full five-minute 6140 kHz IQ | 14,840 | 1 | 784 | 0 s |

Only words with all 22 transported octets enter the model. Every missing word ends its contiguous inference run. The next run resets the temporal path and oscillator. Within a WAV each intervening missing word receives 640 zero samples. A gap of at least 30 seconds starts a new file, as does an ordinary 30-minute delivery boundary. A file boundary within continuous reception retains inference context. The complete radio checks compared every delivered range to the observed native coordinates and inspected all gap samples. A separate fixture verifies a singleton run, a wholly missing slice, a long gap and invariance to changing all unobserved octets. [Gap checks](gaps.json)

## Fixed numerical model

The 36,130,999-byte NPZ contains 96 trees, 209,976 nodes and 105,036 leaf distributions on 147 quarter-semitone grid points from MIDI 33 through 69.5. It contains only typed numerical arrays. Split thresholds are rounded down to float32 to preserve comparisons against the float32 feature values. Leaf probabilities are float32, accumulated in float64. Across six frozen forecasts covering two mixed programmes, equivalent filler variants and two independent broadcast frequencies, the largest evidence-score change from the original model was 0.00000000450. Every independent-frame state, temporally inferred state, TCX flag and delivered signed sample matched. Arbitrarily close ties on future inputs can be sensitive to rounding. [Numerical comparisons and training provenance](numerical.json) · [Model SHA-256](model.sha256)

Inference needs NumPy and SciPy, the packaged model, and the ordinary IQ receiver. The offline Viterbi pass uses a temporary file of 147 bytes per contiguous word for its backpointers. Feature calculation and oscillator synthesis use 512-word batches. The native direct-slot arrays, output track and model weights are held in memory. In a clean temporary directory the registered excerpt reproduced byte for byte, with only one IQ recording staged and Python reads of the source checkout and imports of scikit-learn blocked. The staged RF receiver also uses its public EVS endpoint-limits table. [Clean-stage inventory](runtime-files.json) · [Clean replay](standalone.json)

To check the installed model and raw receiver, run the first two commands below. Rebuilding the data-only forest uses scikit-learn 1.8.0, the seven registered donor streams, and the original cached forecasts. Those are offline verification dependencies. The packaged playback commands above run without them.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/standalone.py" "$iq" "$dream" work/period-standalone.json
python -B "$study/check_gaps.py" work/period-gaps.json
audit=$(mktemp -d)
python -B "$study/export.py" "$audit/forest.npz" "$audit/reference"
python -B "$study/verify.py" "$audit" "$audit/comparison.json" --weights "$audit/forest.npz"
```
