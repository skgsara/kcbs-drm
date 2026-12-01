# Phase retrieval on five development music recordings

With the true magnitude of every spectral bin, 32 iterations of Griffin–Lim reduced median equivalent frame erasure from **53.89% to 37.75%**. All five sources remained above the roadmap's 25% criterion. With only the directly predicted 32-band estimates, all five scored beyond the 75% calibration endpoint. The ordered estimates beat their within-mode shuffles by 2.30 to 3.96 dB of low-band log spectral distance. [Protocol](protocol.md) · [Per-source receipt](result.json)

| Development source | True bin magnitudes | True 32 bands | Estimated 32 bands |
|---|---:|---:|---:|
| Brahms | 38.82% | 69.05% | >75% |
| Fishin | 38.14% | 62.32% | >75% |
| Vibeace | 36.14% | 56.34% | >75% |
| Wangjaesan, Seashore | 37.72% | 72.82% | >75% |
| November 27 programme re-encode | 37.75% | 69.74% | >75% |

Percentages refer to each recording's existing A1 random-erasure calibration, scored using 50–8,000 Hz log spectral distance over active 20 ms frames. The table uses consistent-phase synthesis from a random initialization, with the identical 40 ms analysis window and 20 ms hop in all arms. Neither magnitude oracle supplied the reference phase. A separate true-complex identity reproduced every quantized PCM sample. The November 27 item was locally encoded from the published historical reconstruction. This control measures a specific renderer's performance using known or predicted music magnitudes. [Previous random-phase baseline](../music-spectrum/receipt.json)

Run from the repository root with the A1 music sources, stock EVS encoder and decoder, and baseline calibration receipts available. Use a fresh output path.

```sh
python examples/dec01/direct-acoustics/music-phase/evaluate.py --output work/music-phase-replay.json
```
