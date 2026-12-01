# Reconstructing music spectra from directly received EVS octets

On five A1 development music recordings, a ridge model learned to follow changes in programme level. Its predicted mean log-band level had rank correlations of 0.52–0.77 with the clean stock decode. Timing the predictions correctly reduced low-band log spectral distance by 0.89–2.07 dB on every recording compared with a shuffle within the same transmitted mode. All five estimated waveforms still exceeded the A1 calibration endpoint of 75% equivalent erasure. The roadmap target is 25%. [Fixed protocol](protocol.md) · [Scores and source-specific calibration](receipt.json)

| Synthesis input | Median 50–8,000 Hz spectral distance | Median equivalent erasure |
| --- | ---: | ---: |
| Direct estimates and noise phase | 12.95 dB | >75% |
| Time-shuffled estimates within mode and noise phase | 14.21 dB | >75% |
| True 32 spectral bands and noise phase | 9.31 dB | 67.3% |
| Every true FFT magnitude and noise phase | 7.39 dB | 53.9% |
| Direct estimates and true phase | 11.16 dB | >75% |
| Every true complex coefficient | 0.00 dB | 0.0% |

Only the first two rows use the receiver’s directly available octets for waveform production. The other rows measure what this renderer loses when supplied with selected components from the target PCM. The identity control recovered every input sample on all five sources. Each recording was excluded from fitting its own model. The November 27 target is the benchmark’s local EVS re-encode of the earlier programme reconstruction, whose provenance includes comparison audio. No listenable broadcast output passed the music criterion in this study. [November 27 provenance](../../../../docs/november-2026.md)

From the repository root, run the scorer after preparing the five A1 music sources, the stock EVS binaries, and the per-source erasure curves.

```sh
OPENBLAS_NUM_THREADS=1 python -B examples/dec01/direct-acoustics/music-spectrum/evaluate.py work/music-spectrum.json
cmp work/music-spectrum.json examples/dec01/direct-acoustics/music-spectrum/receipt.json
```
