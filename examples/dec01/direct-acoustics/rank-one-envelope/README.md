# One moving spectral correction below 4 kHz

We isolated the largest changing spectral error in the protected receiver on 16 Seoul training voices. The component explains **36.2%** of the residual low-band variance after removing the overall level in each frame and the slow equalization of each frequency band. A positive unit correction raises the 150–300 Hz bands about 2.7–3.0 dB and lowers the 1.2–1.5 kHz bands about 2.9–3.0 dB. Its sign reverses near 700 Hz. These values describe the frequency direction before the renderer restores each window's original power. [Registered experiment](protocol.md) · [Band centres, signed coefficients and donor fit](training.json)

![Change in third-octave gain across frequency for the largest moving donor error](frequency-direction.png)

For each 20 ms word, a ridge regression estimates one signed coefficient. Both models use the protected waveform's 15 band energies, their local changes and the first received mode octet. The direct model also sees early spectral bits and physically decoded energy, pitch, gain and innovation fields. The same fixed gain curve is applied to the original complex coefficients. A time-shuffled control permutes the predicted coefficients only among positions with the same first octet. The unavailable upper bound takes its coefficient from paired stock audio. [Signal model](envelope.py) · [Renderer checks](numerical.json)

On separate calibration clips from the 16 donor voices, supplying the true coefficient increased eSTOI by a median **0.0210**. The direct estimate correlated **0.769** with the required coefficient, versus **0.764** for the model using only protected audio and the mode octet. The positive settings of 0.25, 0.5 and 1 decreased median eSTOI by 0.00137, 0.00479 and 0.01879. We retained the registered quarter-strength setting for the independent comparison. Training used 544 seconds and calibration used 144 seconds. [Original donor clock](donor-clock.md) · [Individual calibration rows](training.json)

## Independent speech results

On the November 28 6140 kHz IQ, the predicted correction lowered eSTOI from **0.2411 to 0.2357** over the independently timed 6–12 s interval. The five-second wrong-time score was −0.0036. A new single-command replay regenerated the entire 296.8-second candidate WAV byte for byte from IQ alone, with 2,976 CRC-valid packets and 14,840 continuously observed words. Four samples saturated in 9,497,600. This test leaves the 0.60 roadmap criterion open. [RF replay receipt](iq-replay.json) · [All scores](result.json)

We also transmitted four independent archived domestic KCBS speech excerpts through a local EF0201 modulator. Dream recovered all 105,600 visible octets from these authored IQ recordings. The originals include two captures of the in-country 819 kHz service in 2013 and two historical 2022 shortwave listening recordings. Each excerpt lasts 24 seconds and was selected on the source audio before the candidate was rendered. The 2013 recordings have 99% of measured source power below 2.15 kHz. The 2022 captures include reception dropouts. The waveform score uses the unmodified stock EVS output on the matching local encoder timeline. [Domestic source selection and RF verification](aircheck/README.md) · [Independent four-source scores](aircheck/quality-check.json) · [2013 recordings and source descriptions](https://www.behindthecurtain-northkorea.com/audio-koreancentralbroadcatingstation) · [2022 archive](https://archive.org/details/6140-dprk-drm)

| Source and role | Protected eSTOI | IQ-only correction | Unavailable true coordinate | Received-to-true scalar correlation |
| --- | ---: | ---: | ---: | ---: |
| Oct 8, 2013 domestic 819 kHz, authored IQ | 0.1371 | 0.1370 | 0.2548 | 0.497 |
| Oct 9, 2013 domestic 819 kHz, authored IQ | 0.2146 | 0.2119 | 0.3257 | 0.414 |
| 2022 domestic 6140 kHz hourly programme, authored IQ | 0.0503 | 0.0489 | 0.2161 | 0.489 |
| Oct 4, 2022 domestic 3205 kHz, authored IQ | 0.0538 | 0.0532 | 0.2392 | 0.457 |
| Nov 28, 2026 DRM 6140 kHz, original broadcast IQ | 0.2411 | 0.2357 | unavailable | unavailable |

The correct value of **one moving spectral component** raised eSTOI on the four authentic programme sources by 0.111–0.185. The learned estimate lowered eSTOI on all four, even though its timing had measurable correlation with the required scalar. The protected-waveform-plus-mode control already reached correlations of 0.416–0.497. The added low-band fields supplied little incremental predictive information in this fit. These results identify a concrete frequency-dependent error and the value of recovering it accurately. They do not identify any words in the live programme.

All eight independent Seoul IQ interviews also declined with the predicted correction. The paired median was −0.00127, with a speaker-bootstrap interval of −0.00186 to −0.00063. The direct model beat its common predictor by a median of 0.00010 and the time-shuffled prediction by 0.00077. The unavailable true coordinate improved those interviews by a median of 0.0247. Every file met the absolute level and clipping limits. [Per-source hashes](forecasts.json) · [Acoustic controls and levels](result.json)

## Reproduction

Use the previously prepared Seoul acoustic-state and stock source archives, protected speech graph, ordinary IQ receiver and finite-input Dream. The historical speech control has its own provenance and local transmitter. Run from the repository root with a fresh research output location at `work/dec02-spectrum/rank-one-envelope`. Preparation and forecast steps write once.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/vocoder-tools
study=examples/dec01/direct-acoustics/rank-one-envelope
work=work/dec02-spectrum/rank-one-envelope
mkdir -p "$work"
/workspace/.venv/bin/python -B "$study/donors.py"
/workspace/.venv/bin/python -B "$study/fit.py"
/workspace/.venv/bin/python -B "$study/verify.py"
/workspace/.venv/bin/python -B "$study/predict.py" standard
```

Prepare the historical programmes with the separately registered source and transmitter scripts. The published historical input seal was `f9e9771d3906a78b8d54b4931d017dc86f4a9dca1b70ad6b63d458bdc2efa840`. Then run the following steps for archive forecasts and scoring. Supply the newly computed hashes when replaying in another workspace.

```sh
/workspace/.venv/bin/python -B "$study/aircheck_inputs.py" f9e9771d3906a78b8d54b4931d017dc86f4a9dca1b70ad6b63d458bdc2efa840
/workspace/.venv/bin/python -B "$study/predict.py" aircheck
/workspace/.venv/bin/python -B "$study/predict.py" seal
/workspace/.venv/bin/python -B "$study/score.py" d40d09bb5df95b5e5ffcf2bd156d10b15d78959171441d971acbce325dd93330
```

A single-command research replay accepts only the IQ as programme input. The optional sample-rate argument is required for raw IQ without a container sampling rate.

```sh
/workspace/.venv/bin/python -B examples/dec01/direct-acoustics/rank-one-envelope/radio.py recording.wav output
```
