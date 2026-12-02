# The 6100 kHz analogue channel in the November 19 wideband IQ files

Each 6140 kHz CS8 recording also spans the 6100 kHz analogue channel. Its carrier lay 88–89 Hz below nominal in all three captures. No two-second interval had consistent modulation in three of the four measured speech bands. A separate search for the historical duet and solo in the upper and lower sidebands independently yielded **zero held-out waveform matches** in both named recordings. These measurements leave the programme timing unresolved. [RF measurements](rf.json) · [Independent searches in both sidebands](sidebands.json)

| 6140 kHz IQ label | Carrier offset from 6100 kHz | Seconds eligible for separate-sideband test | Largest held-out signed correlation in upper / lower sidebands for the named performance |
| --- | ---: | ---: | ---: |
| 17:00:52 | −88 Hz | 50 | Different-recording control |
| 17:09:40, duet | −88 Hz | 68 | 0.043 / 0.055 |
| 17:31:39, solo | −89 Hz | 326 | 0.073 / 0.052 |

The receiver used the same signed I/Q pairs and original sample clock for both frequencies. The digital command always generated its estimates from 6140 kHz alone. This experiment separately tuned 40 kHz lower, phase-locked to the AM carrier, and checked conjugate sidebands for common modulation. The earlier study of 17:31:39 identified a carrier and some corresponding modulation on a 60-second slice. Testing the full recordings adds an independent comparison with the historical performances. The programme carried on this analogue channel remains unidentified. [Original 60-second channel measurement](../../../nov28/four-frequency/nov19-6100.json) · [Digital receiver replays](../../../receiver-control/nov19-other-captures/README.md)

The original RF-qualified search had zero eligible intervals. A separately registered test relaxed the requirement on broadband sideband correlation and instead required simultaneous waveform-specific evidence in two independently demodulated branches. It recovered the signed delay in the authored known-source controls, including a common waveform in strong independent noise. The unrelated signals failed. In the natural recordings the strongest upper/lower nominations for the duet were 0.28 seconds apart. For the solo they were 52.6 seconds apart. No wrong programme pair passed. [Original timing registration](protocol.md) · [First experiment](matching.json) · [Second registration](sideband-protocol.md)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/nov19-same-iq-reference
python -B "$study/receive.py"
python -B "$study/match.py"
python -B "$study/sidebands.py"
```
