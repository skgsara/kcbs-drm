# Which frequencies can carry the next EVS excitation pulse?

The next INACTIVE vector occupies **2.4–2.8 kHz**. The November 28 IQ rules out 10,327 individual frequency positions across 2,393 of its 3,326 eligible words. Across 3,177 words it also establishes a narrower interval in which at least one pulse occurs. The distribution of possible pulse energies predicted the independent AM spectrum in both test passages. All compatible shapes still leave the direction of the signed excitation undetermined. [Public decoder derivation](range/README.md) · [Received fields by capture](sealed.json) · [AM and stock comparisons](results.json)

| Shortest frequency interval guaranteed to contain a pulse | Words on Nov 28 |
| --- | ---: |
| 50 Hz | 144 |
| 75 Hz | 1,778 |
| 100 Hz | 566 |
| 200 Hz | 689 |
| Full 400 Hz group | 149 |

The public 3GPP allocator assigns two pulses on 2,748 words and three on 578. Their leading sign lies in absent octet 28. The admissible rank sets range from 64 to 688 on this recording. A passive stock decoder confirmed every rank and vector on 9,283 eligible authored words and verified the occupied intervals on their mapped excitation. The reader also matched independent stock outputs over 523,904 masked completions and 20,644 clear range-boundary codes, including error handling. [Registered comparison](protocol.md) · [Stock range checks](range/verified.json)

## Comparison with AM

The receiver averages the squared, unit-normalized shape across the admissible ranks. Equal rank weights are an estimate of missing information. The test takes a dot product between that profile and the AM energy fractions in the corresponding 16 physical bins at the fixed 20 ms clock. Uniform weighting scores 0.06250. The centered permutation test holds the two- and three-pulse layouts separate and removes the mean spectrum of each layout before shifting the forecasts.

| Native passage | Words | Matched | Half-sequence shift | AM 5 s late | Centered matched rank |
| --- | ---: | ---: | ---: | ---: | ---: |
| 57–76 s | 130 | 0.07810 | 0.06915 | 0.06942 | First of 2,200 |
| 95–114 s | 109 | 0.07803 | 0.06378 | 0.06378 | First of 2,418 |

The exact exclusions refer to the excitation before gain, noise fill, pitch mixing and synthesis. In the two passages, AM energy per excluded bin averaged 0.06943 and 0.05335, against 0.06240 and 0.06301 per possible bin. The first passage illustrates why silence during playback cannot be inferred from an empty excitation bin. [Full results](results.json) · [Amplitude-only listening experiment](neighbors/README.md)

## Ordinary single-IQ receiver

The normal command writes `transport/direct-gsc-inactive-band6.npz` and records its coverage under `direct_gsc_inactive_band6`. The archive carries `ticks`, `slots`, pulse count `k`, `rank_count`, `possible` support and the estimated `profile`. `first_bounds` is inclusive. `occupied_interval` is half-open and uses the lowest-frequency interval in a tie. These local bins run from 0 through 15, with centers 2412.5 through 2787.5 Hz. The native word clock is `20 * ticks + slots`.

```sh
python -B scripts/receive_drm_iq.py work/dec02-spectrum/simulcast-validation/6140-12k.cf32 \
  work/nov28-group6 --sample-rate 12000 --dream work/dream-clear-control/dream
```

An isolated 68-file distribution with one IQ input reproduced all the fields on the full 3,600,000 complex samples. All 22 earlier native CSV and NPZ products matched byte for byte. A research-only decoder using tables built from stock C independently reproduced its frozen field archive. The mathematical production code has no stock compiler or research-data dependency. [Clean ordinary receiver](clean.json) · [Research-only replay](standalone.json) · [Production reader](../../../../../scripts/evs_direct_gsc_inactive_band6.py) · [Declared runtime packages](runtime-manifests.json)

All nine native capture/mode archives matched the independent implementation, including the two short captures with empty outputs. The 111-file listening package reproduced the protected November 27 speech and music waveforms from one IQ recording. [All-capture parity](production.json) · [Listening-package replay](listen-clean.json)
