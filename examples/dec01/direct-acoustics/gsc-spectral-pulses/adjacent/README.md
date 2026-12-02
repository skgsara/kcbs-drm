# Signed components shared by ambiguous GSC ranks

On the original 6140 kHz IQ, a further 75 diversity slots carry a signed linear combination of two frequency bins between 400 and 800 Hz. Together with the 349 individually signed later pulses, this gives 424 slots containing a nonzero signed component in that band. Eight of the added slots supplied no previously certified band. The ordinary sparse NPZ grows from 493 to 501 rows, with all original fields identical at their original coordinates. Default reception gives 398 such slots, including 71 additions. The independent optional fade-recovery run on the same IQ delivers 351 individual signed pulses plus 76 ambiguous-rank projections, or 427 signed slots out of 514 eligible. No complete missing rank was assigned in any of these additional slots. [Independent stock and broadcast checks](results.json) · [Normal receiver comparison](receiver.json)

Each admissible rank allows two possible leading signs. Project away every coordinate that could change with a leading sign. In an informative ambiguous word, one allowed later pulse lies at one bin and the other possible later pulse lies at a different bin. The projection shared by both alternatives assigns ±1/(2√2) at each of these two coordinates, using each later pulse's rank-defined sign. Its energy is one quarter of the normalized 16-bin innovation energy. Each admissible unit vector has this exact linear component. Neither individual bin can be reported as the active pulse. The calculation also allows first-carry ambiguity and arbitrarily missing direct octets. Wide rank sets or contradictory signs naturally give zero common projection. [Frozen derivation](protocol.md) · [Implementation-independent range and stock checks](replay.py)

| Incremental slots only | Slots | Final stock PCM signed cosine | Half-sequence shift |
| --- | ---: | ---: | ---: |
| Korean LibriVox Hyun | 65 | .359 | .004 |
| Controlled noise on Hyun | 45 | .313 | −.059 |
| KCTV flats | 6 | .234 | .106 |
| 2018 address | 120 | .221 | .041 |
| KCTV snow report | 22 | .226 | −.022 |

The public-stock rank lay in every reported interval on all 2,226 eligible words. Native passive traces confirm the projection of the mapped complete excitation. Independent full codebook projection differs from the closed-form calculation by less than 10⁻¹⁵ across all observed candidate sets and every adjacent pair. The November 27 and November 28 fixed external comparison windows still have zero coverage.

The normal `direct-gsc-spectral-innovation.npz` adds `band1_common_unit`, `band1_common_mask` and `band1_admissible_rank_count`. `band1_common_unit` is the completely signed shared linear component in unit-shape coordinates, so no further normalization is needed. Where `band1_shape_mask` is true it reproduces the earlier exact individual signed values divided by the full magnitude-vector norm. In ambiguous slots the new component can span multiple bins. Read `band1_signed_mask` and `band1_signed_pulses` for individual signed coefficients. Native ticks, slots and existing masks retain their meanings. This sparse output describes pre-gain excitation. [Receiver code](../../../../../scripts/evs_gsc_spectral_innovation.py)

From the repository root, reuse the [parent stock fixtures](../README.md) and run the comparison. The earlier exact-rank-only normal receipt was generated at commit `95fc193`. Keep that original output at `work/dec02-spectrum/gsc-spectral-pulses/ordinary-6140` for the coordinate-by-coordinate compatibility check.

```sh
python examples/dec01/direct-acoustics/gsc-spectral-pulses/adjacent/replay.py
python scripts/receive_drm_iq.py work/captures/6140you.wav work/dec02-spectrum/gsc-spectral-pulses/ordinary-adjacent --dream work/dream-clear-control/dream --diversity
python scripts/receive_drm_iq.py work/captures/6140you.wav work/dec02-spectrum/gsc-spectral-pulses/adjacent/recover-6140 --dream work/dream-clear-control/dream --recover-fades
python examples/dec01/direct-acoustics/gsc-spectral-pulses/adjacent/verify_receiver.py
```
