# November 29 KCBS reception at 12:21 UTC

The ordinary IQ listener reconstructed 234.92 s and 254.02 s of estimated audio from two successive five-minute 6140 kHz receptions at Edogawa. Both reruns reproduced the signed waveforms and their native projections byte for byte. No November 29 held interval established a common programme clock and usable 6100 kHz reference. The experiment yielded zero eligible Korean speech or eSTOI trials. [First part](results.json) · [Adjacent part](adjacent/results.json) · [Waveform and replay receipts](audition.json)

| Reception | Captured IQ | Received 20 ms slots / signed timeline | 32 kHz output | Fully recovered 264-bit EVS words |
| --- | ---: | ---: | ---: | ---: |
| Edogawa, part 1 | 300 s | 11,746 / 14,700 (79.90%) | 294.0 s | 0 |
| Edogawa, part 2 | 300 s | 12,701 / 14,660 (86.64%) | 293.2 s | 0 |
| Yokohama, simultaneous with part 1 | 300 s | service signalling only | 0 s | 0 |

Each input contained 14,400,000 complex sample pairs captured at 48 kHz. The receiver ran on just the extracted 6140 kHz channel, 3,600,000 pairs at 12 kHz, selected by a +18 kHz shift and a filter with measured rejection of 92.19 dB across the observed analogue frequencies. A separate process opened the wide recording for 6100 kHz. Reception time came from packet timestamps. The Edogawa parts adjoin at pair 14,400,000 with zero gap. Independent DRM acquisition put the first recovered native words 296.4 seconds apart. [Original protocol](protocol.md) · [Pinned public data](https://github.com/skgsara/kcbs-drm/tree/871ff9c5b50f9545cc5924e533ca8d1601ec7478/session-E)

[Play the 19-second IQ-only estimate](nov29-part1-station-speech-138-157.flac). This is the earliest originally fixed panel with at least 90% received slots. Its 950/950 slots came from part 1 at 138–157 s of the signed timeline. The FLAC reproduces its original 608,000 PCM samples exactly. There is no calibrated intelligibility score for this excerpt. [Selection and hashes](audition.json)

## Programme timing and reference quality

The original exploratory report read the primary demodulator's projection, yielding 126/195 supported training bins. The signed listener used the diversity projection. Checking the SHA-256 against the listener and repeating the entire IQ-only run gave **132/195** supported bins, enough for the registered search. Its best lag was +5.70 s, with training r = 0.107 against the threshold of 0.16. In all three held windows the directly transmitted EVS mode templates had low correlations with the analogue signal. The earlier 126-bin result and its RF-coverage explanation are superseded. The adjacent-part protocol preserves the historical reason for registering that second test. [Verified projection receipt](audition.json) · [Timing measurement](results.json) · [Adjacent registration](adjacent/protocol.md)

| Part 1 held interval | Mode-to-programme r at fitted lag | Median upper/lower r, 200–1400 Hz | Two-second cells at r ≥ 0.50 |
| --- | ---: | ---: | ---: |
| 76–114 s | −0.058 | 0.255 | 3/19 |
| 138–201 s | −0.013 | 0.114 | 2/31 |
| 225–287 s | +0.068 | 0.123 | 1/31 |

The analogue carriers were 38.5 dB and 37.0 dB above their local spectral medians. Independent reception at Yokohama supplied another check. The common-band upper-side waveforms across both sites had median held r = 0.031, compared with 0.0001 under five-second displacement across 110 two-second cells. The second Edogawa part had respectively 26, 6 and 6 of 195 supported training bins on the three fixed calibration windows. None qualified, which left no lag to transfer from part 2. [Cross-receiver comparison](am-comparison.json) · [Independent adjacent capture](adjacent/results.json)

A separate check used only the directly observable GENERIC/VOICED EVS excitation energy. On the established November 28 02:02 UTC comparison, the known clock passed both earlier passages at r = 0.582 and 0.523. On November 29 the two separate parts nominated +5.08 s and −10.70 s on their own native clocks. After accounting for the physical recorder boundary, they differed by 12.18 s. None of the six opposite-part held tests passed. [Excitation-energy protocol](direct-energy/protocol.md) · [Earlier positives](direct-energy/positive.json) · [All held results](direct-energy/results.json)

## Reproduction

Run from the repository root using its Python environment, the normal Dream/EVS dependencies, and a scratch directory with room for the listener intermediate files. The public inputs and smaller saved products use the directory named by `workdir`. The listener outputs include their receiver JSON, signed waveform and matching projection. The slow receiver runs may be run separately or in sequence. The final command verifies the excerpt and requires the original first-replay hash receipt supplied alongside the study.

```sh
study=examples/receiver-control/programme-listening/nov29-common-clock
workdir=work/dec02-spectrum/public-reference-access
scratch=/tmp/kcbs-nov29-listen
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/fetch.py" "$workdir/recordings" --adjacent
python -B "$study/listen.py" 7l4iou "$workdir/recordings" "$scratch"
python -B "$study/listen.py" 7l4iou "$workdir/recordings" "$scratch" --part 2
python -B "$study/listen.py" jl1edu "$workdir/recordings" "$scratch"
python -B "$study/reference.py" "$workdir/recordings" "$workdir/recordings/offline-am"
python -B "$study/reference.py" "$workdir/recordings" "$workdir/recordings/offline-am" 7l4iou 2
python -B "$study/evaluate.py" "$workdir"
python -B "$study/adjacent/compare_parts.py" "$workdir"
python -B "$study/compare_am_receivers.py" "$workdir"
python -B "$study/direct-energy/energy.py" "$workdir" positive
python -B "$study/direct-energy/energy.py" "$workdir" compare
python -B "$study/audition.py" "$workdir"
```

[Other public recordings](source-search.md) · [Prospective session receipts and source-only 20:27 UTC sideband study](reference-access/results.json) · [Independent November 15 original-IQ and reference files](reference-access/nov15-publication.json) · [November 28 20:27 UTC independent reception and direct-energy results](session-m/README.md)
