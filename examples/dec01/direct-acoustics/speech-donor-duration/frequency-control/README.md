# Which speech-envelope frequencies account for the gap to 0.60 eSTOI?

The smallest tested frequency combination that reached the target used **all 19 mel-band coefficients centered below 4 kHz**. Replacing those predicted magnitudes with the known target magnitudes raised PCM16 eSTOI from **0.303 to 0.641 on Korean Hyun**, from **0.353 to 0.688 on the four-recording A1 median**, and from **0.237 to 0.614 on the four-speaker Seoul IQ median**. The other 13 coefficients, the carrier and its phases remained as estimated from the received data. The target magnitudes come from known-source reference audio, so these scores measure the accuracy a receiver would need to approach. [Preregistered controls](protocol.md) · [Complete source scores](results.json)

The two middle regions, 500–1,500 Hz and 1,500–4,000 Hz, contributed the largest increments individually. Supplying both reached 0.557 on Hyun. Adding the five coefficients below 500 Hz took it over 0.60. Supplying the upper 13 coefficients alone raised Hyun by only 0.011. The immediate engineering target for this carrier is more accurate, time-varying magnitude in **both middle regions**, together with sufficient accuracy below 500 Hz. These region labels refer to coefficient centers. The renderer interpolates between centers, so each replacement affects neighboring FFT bins at a boundary. [Band definitions and renderer](source.py)

| Region supplied by the reference | True coefficients | Korean Hyun | A1 median | Seoul median |
| --- | ---: | ---: | ---: | ---: |
| None | 0 | 0.303 | 0.353 | 0.237 |
| Below 500 Hz | 5 | 0.388 | 0.439 | 0.331 |
| 500–1,500 Hz | 7 | 0.429 | 0.474 | 0.372 |
| 1,500–4,000 Hz | 7 | 0.443 | 0.469 | 0.364 |
| 4,000 Hz and above | 13 | 0.314 | 0.367 | 0.251 |
| 500–4,000 Hz | 14 | 0.557 | 0.591 | 0.489 |
| Below 4,000 Hz | 19 | **0.641** | **0.688** | **0.614** |
| All except below 500 Hz | 27 | 0.569 | 0.598 | 0.498 |
| All except 500–1,500 Hz | 25 | 0.539 | 0.572 | 0.481 |
| All except 1,500–4,000 Hz | 25 | 0.525 | 0.583 | 0.491 |
| All | 32 | 0.653 | 0.695 | 0.625 |

We rendered all 16 unions of the four disjoint regions, including all six pairs. Only the below-4-kHz union and all 32 bands qualified for the jointly required Hyun and A1 median scores. Both unions also crossed 0.60 on the Seoul median. Seven individual recordings crossed on the below-4-kHz union. Seoul speaker s02 reached only 0.584 even when every mel magnitude came from the reference, showing a remaining limitation of this carrier, representation and scoring timeline on that speaker. [All 152 waveform conditions](results.json)

| Held-out source | Predicted | True 500–4,000 Hz | True below 4,000 Hz | All true |
| --- | ---: | ---: | ---: | ---: |
| Hyun, Korean | 0.303 | 0.557 | 0.641 | 0.653 |
| During Music, English | 0.355 | 0.620 | 0.708 | 0.711 |
| With a Flower, English | 0.351 | 0.563 | 0.669 | 0.680 |
| Anticipation, English | 0.368 | 0.622 | 0.711 | 0.718 |
| Seoul s02 | 0.198 | 0.460 | 0.572 | 0.584 |
| Seoul s11 | 0.191 | 0.463 | 0.601 | 0.613 |
| Seoul s27 | 0.275 | 0.528 | 0.627 | 0.638 |
| Seoul s36 | 0.306 | 0.515 | 0.630 | 0.639 |

## How much spectral error was removed?

For Hyun, making all 19 coefficients below 4 kHz correct removed **70.65%** of total squared log-band error and reached 0.641. Moving every band's estimate halfway toward its true log magnitude removed **75%** of total error but reached only 0.521. Which errors are corrected therefore matters for waveform intelligibility. A separate test moved all 32 log magnitudes uniformly toward their targets. The first tested fraction that achieved 0.60 for both Hyun and the A1 median was 0.75. The Seoul median reached 0.60 only at the all-true endpoint on this grid. [Uniform-error controls](results.json)

| Fraction of the way to true log magnitude | Squared error removed | Hyun | A1 median | Seoul median |
| ---: | ---: | ---: | ---: | ---: |
| 0% | 0% | 0.303 | 0.353 | 0.237 |
| 25% | 43.75% | 0.413 | 0.467 | 0.351 |
| 50% | 75.00% | 0.521 | 0.575 | 0.475 |
| 75% | 93.75% | 0.607 | 0.661 | 0.574 |
| 100% | 100% | 0.653 | 0.695 | 0.625 |

Averaging each region's contribution over all 24 possible orders of replacement gives **+0.084, +0.120, +0.134 and +0.012** eSTOI for Hyun, from lowest to highest frequency. Across A1, their median contributions were +0.085, +0.130, +0.121 and +0.011. Across Seoul they were +0.104, +0.139, +0.126 and +0.013. The small contribution from upper frequencies is specific to this carrier and this metric. eSTOI analyzes 15 third-octave bands starting at 150 Hz on a 10 kHz sample grid. [Attribution arithmetic](aggregate.py)

All simulations kept the donor gain fixed. At the all-true endpoint the original unscaled carrier comparison reproduced 0.655 on Hyun, 0.707 on the A1 median and 0.629 on the Seoul median. Calibrated PCM16 scores are used in the tables. Full-reference input drove raw RMS to +6.11 dB on During Music and +6.21 dB on Seoul s02. The highest fraction of samples beyond full scale in any of the 152 conditions was 0.349%. The scores above use the PCM16 waveforms after clipping. [Reference endpoint and waveform hashes](results.json)

## Reproduction

Use the prepared inputs from the [donor-duration study](../README.md) and its frozen `work/dec02-spectrum/speech-donor-duration/out/` predictions. The scorer verifies the predicted PCM16 endpoint, the old true-band float waveform, the target-band hashes and the received pulse carrier for every source. It uses the original stock-decoded 32 kHz reference in A1 and the first 60 seconds of each externally held-out Seoul IQ test, including a further 20 ms of reference context for its last mel analysis frame. All reference-assisted audio is generated and scored in memory.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
d=examples/dec01/direct-acoustics/speech-donor-duration/frequency-control
w=$(mktemp -d)
for name in librivox-ko-hyun-01 librivox-en-spc160-duringmusic \
    librivox-en-spc160-withaflower librivox-en-spc160-anticipation s02 s11 s27 s36; do
    python -B "$d/source.py" "$name" --output "$w/$name.json"
done
python -B "$d/aggregate.py" "$w" "$w/results.json"
cmp "$d/results.json" "$w/results.json"
python -B "$d/check.py" "$w/results.json" --output "$w/audit.json"
cmp "$d/audit.json" "$w/audit.json"
```

The independent audit recomposed all 152 spectral matrices, checked their hashes and squared-error reductions, and verified the subset rankings and attribution sums for both float and delivered audio. [Independent audit](audit.json)
