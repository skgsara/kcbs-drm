# Bass phase after an RF gap

Two radios listening to the same KCBS music can restart the receiver’s bass oscillator at different times. At native word 2,634,495,205, the member’s 3205 kHz reception had accumulated 1,494 words since its last gap. Edogawa’s 6140 kHz reception had accumulated 865. The two receivers agreed on every directly transmitted octet of the following eight seconds. Their ordinary signed music outputs had correlation 0.97535 and differed by up to 497 PCM counts.

Anchoring the bass phase to the broadband waveform from each radio's own IQ reduced the maximum difference across those **256,000 signed samples to one count**. The two outputs agreed exactly at 254,905 samples. The comparison five seconds out of time had correlation −0.012. A synthetic chirp test changed the oscillator’s initial phase by 1.73 radians and its local reconstruction changed by less than 0.000001 count. [Fixed protocol](protocol.md) · [Radio comparison and controls](results.json) · [Independent receiver-delivery audit](../../../../../../receiver-control/fade-recovery/narrow-lines/listener/peer/README.md)

The local phase estimate uses the seven existing bass harmonics and their measured frequency trajectory. A 120 ms Hann window measures the complex projection of the unenhanced broadband PCM at each harmonic every 20 ms. Interpolating the projection in the complex plane preserves continuity. The small amplitude floor lets unsupported harmonics recede. The existing residual spectrum and the normal 10 ms correction then act on the resulting signed waveform. The quadrature control turns each estimated harmonic direction by 90 degrees. [Implementation](anchor.py) · [Boundary and phase controls](test_anchor.py)

## Quality on programme recordings

| Frozen comparison | Current receiver, dB | Anchored, dB | Quadrature control, dB | Target at 25% loss, dB |
| --- | ---: | ---: | ---: | ---: |
| November 27 historical 12 s | 8.928 | 8.946 | 8.922 | 3.516 |
| November 27 extra 1.00 s | 9.680 | 9.711 | 9.670 | 3.892 |
| November 27 extra 0.92 s | 10.450 | 10.525 | 10.453 | 3.349 |
| November 19 duet, 6 s, intact stock | 10.324 | 10.349 | 10.321 | 3.757 |
| November 19 solo, 110 s, received words against intact stock | 12.218 | 12.252 | 12.202 | 3.944 |

The stable +90° option measures **65.89% equivalent erasure** on the historical excerpt and **78.02%** on received November 19 solo words. Both exceed the 25% roadmap criterion. The equivalent percentages interpolate the previously frozen, reference-specific stock loss curves. [Calibration curves and all three arms](erasure.json)

Lower spectral distance is better. Every registered quality comparison worsened for the in-phase proposal. The two short November 27 panels pooled to 10.101 dB with the proposal against 10.049 dB for the current receiver. All 446 missing solo words remained silent. All three research arms had zero clipped samples on the published comparisons. The positive reproducibility result measures signed agreement across receivers with different reception histories. [Listen to the in-phase candidate from one IQ](nov27-anchored-12s.flac) · [Fixed predictions and input identities](forecasts.json) · [Scoring and existing baselines](measure.py)

The +90° control was subsequently fixed as a separate candidate for 16 excluded artists. It passed the predeclared small quality-loss margin, while nine improvements and a median gain of 0.0043 dB fell short of establishing better sound. [Prospective studio results](quadrature-studio/README.md)

Across the full 3,101-word interior comparison (62.02 s), the quadrature candidate raised signed correlation from 0.568078 to **0.999999895**. The five-second displacement scored −0.001609. On all 6,478 common words (129.56 s), correlation rose from 0.5340 to **0.9706**. The 92 immediately gap-adjacent words scored 0.578, up from 0.308. Across those two complete receiver timelines, the candidate preserved every native reception gap. [Whole native comparison and edge counts](full-peer/results.json)

## Optional single-IQ receiver mode

The production listener can now use the bounded +90° renderer on the same complete native words. It measures phase within each radio’s own broadband output, stores one cumulative phase per 256 words and processes the local windows in bounded chunks. The original quality profile remains the default. The guarded single-command Edogawa run reproduced all 5,657,600 independently computed signed PCM samples, including every missing word as silence. The real 3205 kHz historical replay, November 19 duet and solo and two independently demodulated radio excerpts reproduced the corresponding frozen quadrature PCM exactly. [Listen to the optional +90° stable music output](nov27-stable-music-12s.flac) · [Production signed hashes and checks](production.json) · [Guarded single-IQ command receipt](../../../../../../receiver-control/fade-recovery/narrow-lines/listener/peer/bundled/results.json) · [Implementation test](../../../../../../../scripts/test_stable_music_phase.py)

```sh
python scripts/listen_kcbs_iq.py recording.wav work/listen-stable --stable-music
```

The optional output retained the 40-second duet and 110-second solo catalogue identifications. The first 55 seconds of the solo picked another track; the default had identified both halves. [Twenty-track, native-clock identification checks](catalogue/README.md)

## Reproduction

From the repository root, prepare the parent study’s native inputs and independent offline references. The candidate uses only the selected input’s directly observed words and fixed receiver assets. The five forecast files occupy approximately 16 MiB under the existing work directory. All five ordinary signed controls reproduced their earlier full-context samples exactly.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin
for name in 3205 duet solo member edogawa; do python -B "$study/seal.py" "$name"; done
python -B "$study/measure.py"
python -B "$study/test_anchor.py"
python -B "$study/production.py"
python -B -m unittest discover -s scripts -p test_stable_music_phase.py
```
