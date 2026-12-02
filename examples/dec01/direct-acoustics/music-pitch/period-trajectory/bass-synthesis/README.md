# Bass synthesis from one KCBS IQ recording

On the 12-second November 27 music passage, an estimate with a donor-trained bass component reproduced the independent CD's audible repeat rate within one semitone on **256 of 473 reliable intervals (54.1%)**. The existing seven-donor broadband waveform reached 34/473 (7.2%). Bass spectral error fell from 20.314 to 17.663 dB, and both independently recorded radio frequencies produced the same 384,000 signed samples. The method adds evidence about the audible bass line. The lead melody, original phase and full programme waveform remain unresolved. [Listen to the 32 kHz mono WAV](3205-estimated-bass-mix.wav) · [Registered protocol](protocol.md) · [All scores](results.json)

## Play from raw IQ

Use the project Python environment and its finite-input Dream receiver. From the repository root, the first command plays all complete native runs, including their received timing. The second reproduces the exact registered excerpt with the same clipped context as the original period experiment. Choose a fresh output directory for each invocation.

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/bass-synthesis
iq=work/dec01-iq/nov27-research/KCBS2_20261127T061722Z_3205kHz_IQ.wav
dream=work/dream-clear-control/dream
python -B "$study/receive.py" "$iq" work/bass-full --dream "$dream"
python -B "$study/receive.py" "$iq" work/bass-excerpt --dream "$dream" \
  --start-native 2631293400 --seconds 12
```

Open `bass-music/estimate-001.wav` in the chosen output directory. The top-level `report.json` gives the native start, received ranges, inserted silence, model checksums and WAV checksum. Raw CS8 and CF32 additionally require their complex sample rate via `--sample-rate`. The command supports the normal receiver's offset, diversity and reacquisition options. It calls `--refine-music --music-repeat-rate` once on that IQ, uses the broadband waveform at its original reception context and restarts bass synthesis at each discontinuity. A requested selection recomputes the repeat-rate trajectory on its selected complete native runs. Missing received words produce silence within a playback file. A gap of at least 30 s starts another file.

The 30 s uncut 3205 capture yielded 26.4 s of complete words. The same evaluation interval then had a different oscillator phase origin and context. It reached **258/473** within one semitone, 17.687 dB bass error versus the CD and 9.608 dB full-band error versus the historical EVS comparison. On the 912 ksample/s November 19 17:09:40 CS8, 2,771 words in 14 runs produced 338,560 silent gap samples. Each of the 14 runs equalled an independent render of that run. [Unconditional full-capture comparison](full-context.json) · [Signed replay and gap checks](replays.json)

## Comparison results

The CD clock came from a previously fixed comparison on separate seconds. All six forecasts and their waveform hashes were frozen before opening this study's references. The 80 ms 50–<350 Hz CD spectral measurement uses one shared gain fitted from the original broadband waveform's 500–<4,000 Hz power. The historical 50–<8,000 Hz comparison uses absolute levels and includes 150 previously text-supported and 450 inferred words. The relative CD repeat-rate scores use the original CD level and fixed reference reliability mask. [Frozen forecast hashes](forecast.json) · [Independent direct Fourier check](independent.json)

| 12-second waveform | CD bass error, dB | Within one semitone | Historical full-band error, dB |
|---|---:|---:|---:|
| Seven-donor broadband | 20.314 | 34/473 | 9.624 |
| Previous 5 kHz harmonic mixture | 19.587 | 235/473 | 10.132 |
| New bass with periods shifted 2 s | 18.646 | 84/473 | 9.612 |
| New bass, received timing | **17.663** | **256/473** | **9.614** |

Eight separate source recordings improved in audible repeat-rate accuracy, with a median paired gain of 26.15 percentage points. Four had lower bass spectral error. Their eight-source median paired change was −0.101 dB, and their median full-band error rose 0.088 dB, inside the preregistered +0.10 dB tolerance. The shift control's median paired bass change was +0.523 dB. No forecast clipped.

| Held-out programme | Bass error, broadband → new, dB | Within one semitone, broadband → new |
|---|---:|---:|
| Quartet | 18.79 → 16.69 | 8.6% → 44.7% |
| Djembe | 18.99 → 17.62 | 5.6% → 16.6% |
| Choir | 16.21 → 14.98 | 8.2% → 36.6% |
| Nocturne | 15.50 → 17.28 | 2.6% → 26.5% |
| Harpsichord | 14.44 → 14.72 | 9.6% → 57.0% |
| Saxophone | 12.51 → 12.04 | 11.6% → 50.6% |
| Marimba | 13.90 → 14.71 | 10.2% → 29.1% |
| Mandolin | 15.35 → 15.71 | 7.4% → 23.2% |

## Runtime and reproduction

The fixed 51,741,365-byte forest predicts seven harmonic amplitudes and 37 residual spectral magnitudes from directly received word features. Oscillators follow the estimated rate, and the residual uses the broadband waveform's phase. The new component tapers to zero at 450 Hz. The forest stores float64 thresholds and leaf values in a numerical NPZ. Across all six research projections, all 816,640 float64 amplitude and residual predictions and all 11,878,400 signed samples matched the donor-training implementation. Synthesis computes 256-word blocks and uses temporary storage for the received broadband samples and the current run's carrier. The normal receiver keeps its native clocks and model dependencies. An isolated 68-file runtime with one IQ, the frozen models and Dream reproduced the registered WAV. The Python checkout read guard and scikit-learn import guard were tested before that run. [Runtime inventory](runtime-files.json) · [Clean-stage receipt](standalone.json)

To verify the listening example or rebuild the research comparisons in fresh destinations, run these from the repository root. Rebuilding the model requires the seven original donor archives and scikit-learn. Scoring takes the previously documented external CD and stock comparison sources. Running `receive.py` requires only the receiver runtime assets and the single IQ.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B "$study/standalone.py" "$iq" "$dream" work/bass-clean.json
python -B "$study/export_model.py" work/bass-refit.npz
cmp work/bass-refit.npz "$study/bass-model.npz"
python -B "$study/forecast_bass.py" work/bass-forecast
cmp work/bass-forecast/forecast.json "$study/forecast.json"
python -B "$study/score_bass.py" work/bass-forecast \
  b4a0678dd0532d162f3e3a79a97a319d9b562935cae4c43bc79aff63e4276d95 work/bass-score.json
python -B "$study/full_context.py" work/bass-full work/bass-forecast work/bass-full-score.json
```
