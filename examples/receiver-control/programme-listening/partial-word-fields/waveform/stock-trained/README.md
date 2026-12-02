# Predicting signed audio from partially received words using intact EVS training audio

A fixed filter trained on eight Seoul speakers reduced the error in eight band levels on both independent Korean speech sets. On KSS it increased signed mean-square error by 0.05% over silence. On FLEURS it reduced that error by 0.24%. The two sets each contained 1,280 preselected 20 ms words measured through one of five masks that occurred on the Edogawa receiver. Neither set reached the registered 5% signed error reduction required for broadcast testing. [Registered method](protocol.md) · [Measurements](results.json)

| On physically active words | KSS | FLEURS |
| --- | ---: | ---: |
| Active / all words | 1,154 / 1,280 | 1,132 / 1,280 |
| Signed squared error relative to silence | 1.00052 | 0.99762 |
| One word earlier / later | 1.00140 / 1.00209 | 1.00256 / 1.00268 |
| Shuffled training targets | 1.00007 | 1.00021 |
| Inverted candidate | 1.00398 | 1.00604 |
| Signed cosine at native time | 0.01821 | 0.04916 |
| Candidate / silence band-level error, dB | 17.87 / 27.73 | 19.84 / 32.14 |
| RMS, candidate / stock in signed 16-bit counts | 150.8 / 3,178.5 | 151.1 / 3,531.4 |

Even the optimal global gain selected using the held answers would give relative error of 0.99967 on KSS and 0.99758 on FLEURS. Recombining the three channels with a second FFT implementation reproduced all 3,276,800 signed samples across both cohorts and both fits. All 274 zero-field words stayed silent, and both fits had zero preconversion rail crossings. [Independent signed replay](verification.json) · [Verification code](verify.py)

Each training voice contributed 512 native words per 0x50 geometry and 459 per 0x58 geometry. Each has one 16-octet and one 18-octet mask. The fifth geometry, 0x74 with 18 observed octets, occurred only three times for one Seoul speaker, limiting the balanced fit to three words from each of the eight speakers. Held-stock audio remained closed until the filters and forecast arrays were sealed. The shuffled control rotated native target words within each voice. The masks, held coordinates, availability and reference clock match the sibling test trained on other receiver estimates. [Eight source recordings](../../../../../dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/estimator/studio.json) · [Balanced donor counts](fit.json) · [Held forecast and headroom](seal.json) · [Original sparse test](../stock-control/protocol.md)

The earlier pulse-driven LPC experiment estimated time-varying filters from complete 22-octet observations. Here the input is the retained subset of one of five real sparse packet layouts. A single frequency response maps its visible pulse tracks, pitch periods and high-band levels to pressure for each geometry. It uses neither neighboring speech samples nor envelope information from the held record. A receiver's independent signed estimate and the stock decoder's waveform give different tests of these partial words. [Earlier complete-observation synthesis](../../../../../dec01/direct-acoustics/pulse-lpc-waveform/README.md) · [Fitted sparse responses](weights.npz)

From the project root, prepare the existing signed eight-voice data, held cohort RF projections, and the sibling's sealed test coordinates. Then run the following commands.

```sh
study=examples/receiver-control/programme-listening/partial-word-fields/waveform/stock-trained
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/study.py" fit
python -B "$study/study.py" forecast
python -B "$study/study.py" score
python -B "$study/verify.py"
```
