# Training the music renderer on waveform spectral distance

On the fixed November 27 passage from *My Happy Country*, training through the waveform renderer improved low-band log spectral distance from **11.535 to 11.094 dB**. Independent 3205 and 6140 kHz IQ replays each supplied all 600 frames and produced identical estimated waveforms. The result remains above the historical 75% equivalent-erasure endpoint of 10.488 dB and the roadmap’s 25% endpoint of 3.516 dB. [Frozen protocol](protocol.md) · [Scores and calibration curves](result.json)

## Held-out recordings

Each recording stayed out of both stages of training for its test. The first stage was the existing Ridge model, which estimates 32 mel-band log amplitudes from directly observed EVS fields. The second stage learned a bounded correction using neighboring estimates and received TCX parameters. Its loss compared donor PCM with a waveform synthesized using interpolated magnitudes, random phase and overlap-add. Training differentiated through the actual 20 ms scoring FFT. Only the donors supplied waveform references. [Objective and derivatives](loss.py) · [Model and training loop](train_music.py)

All numbers below are spectral distances in dB from 50 Hz to below 8 kHz. Lower is better. The scalar model learns one level correction per training fold. The mel-MSE model uses the same architecture and budget as waveform training, with mean squared log-mel error as its objective. The shuffle permutes complete candidate band rows within each exact received mode.

| Held-out source | Prior Ridge | Scalar | Mel-MSE | Waveform-trained | Shuffled | Stock decoder at 25% / 75% erasure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Brahms | 12.448 | 12.383 | 11.947 | 11.867 | 14.242 | 3.616 / 10.688 |
| Fishin | 12.608 | 12.149 | 12.451 | 12.360 | 13.603 | 3.738 / 11.438 |
| Vibeace | 14.575 | 15.557 | 14.986 | 15.588 | 17.020 | 4.248 / 11.963 |

Brahms improved by 0.581 dB (95% interval 0.327 to 0.814) and Fishin by 0.248 dB (0.104 to 0.396). Vibeace worsened by 1.013 dB (0.701 to 1.359). These intervals resample contiguous one-second blocks 10,000 times within the same recording. The three-recording median reduction was 0.248 dB against Ridge, 0.080 dB against mel-MSE and −0.031 dB against scalar calibration. The predeclared generalization criterion required a gain on all three recordings. Attribution to the waveform objective also required at least 0.10 dB median gain against each training control. Both criteria failed. [Per-recording intervals](result.json)

The candidate’s RMS levels relative to each stock-decoded reference were −3.77, −0.61 and −15.84 dB respectively. Across the three files, three samples clipped, all in Fishin. Measuring spectral shape with a separate 40 ms window after subtracting the mean dB error per frame gave mixed results. Against Ridge, this distance improved by 0.346 dB for Brahms and worsened by 0.286 and 0.171 dB for Fishin and Vibeace. [Level and spectral-shape measurements](result.json)

## November 27 broadcast passage

| Recording | Prior Ridge | Earlier TCX harmonic carrier | Scalar | Mel-MSE | Waveform-trained | Shuffled |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3205 kHz | 11.535 | 11.532 | 11.565 | 11.257 | 11.094 | 12.771 |
| 6140 kHz | 11.535 | 11.532 | 11.565 | 11.257 | 11.094 | 12.747 |

The 0.441 dB improvement over Ridge had a conditional 95% interval of 0.310 to 0.628 dB over the 12 seconds. The candidate output was 1.75 dB louder than the historical reference, with zero clipping. Centered 40 ms spectral-shape distance improved by 0.128 dB over Ridge. The mel-MSE model scored 0.010 dB better than the waveform-trained model on this shape measure. The frequencies carried the same programme, so agreement between receivers verifies reception reproducibility within the excerpt. The shuffle pools included all the frames in each individual reception and differ between frequencies. [Full results](result.json) · [Earlier carrier benchmark](../tcx-harmonic-carrier/README.md)

Both estimates were frozen before the scorer opened the historical reference. Its 5.20–17.20 s waveform includes 150 text-supported and 450 historically inferred frames. The original historical reconstruction used external recordings. It supplies a fixed spectral comparison on this excerpt. Listening quality and independently verified programme audio remain open. [Reference and erasure calibration](../on-air-music-quality/README.md)

## Reproduction

Use the registered A1 donor files, stock EVS binaries, two raw November 27 06:17:22 UTC IQ WAVs and the prior hash-checked projection directories from the preceding benchmark. Each fresh receiver demodulates a single IQ file. Input preparation checks its native output against the recorded digest and the earlier arrays. Both models then consume their own recording’s direct fields. Each RF prediction uses only donors for fitted parameters. [Input locations and setup](../on-air-music-quality/README.md) · [Held-out inputs](prepare.py) · [IQ replay](prepare_rf.py)

Run from the repository root with the project’s scientific Python environment active. The commands use a new scratch directory because the model writer protects previously fitted models from replacement.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
d=examples/dec01/direct-acoustics/music-waveform-training
w=$(mktemp -d)
python -B "$d/loss.py"
python -B "$d/prepare_rf.py" --out "$w/input/radio-reproduction"
python -B "$d/prepare.py" --output "$w/input"
for f in 0 1 2 3; do
    python -B "$d/train_music.py" "$w" "$f"
done
python -B "$d/score_music.py" "$w" "$w/result.json" --models "$w/models"
cmp "$d/result.json" "$w/result.json"
```

Ten finite-difference directions checked the full analytic loss gradient with a maximum relative error of 1.69 × 10⁻⁷. Two training runs reproduced all four sets of fitted weights, four fit receipts and five sets of predicted band matrices byte for byte. [Training data and output hashes](training.json) · [Offline scorer](score_music.py)
