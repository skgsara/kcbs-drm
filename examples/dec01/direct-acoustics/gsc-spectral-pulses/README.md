# Signed GSC spectral innovation below 800 Hz

The original 6140 kHz IQ recording supplies an **absolute signed spectral pulse between 400 and 800 Hz in 349 received 20 ms slots** after diversity reception. In each of those slots the receiver knows which transform bin contains the later pulse, its sign and its magnitude relative to the unit innovation vector. It also recovers a signed linear component below 400 Hz in 440 slots. The released sparse archive preserves both masks and native slot coordinates. [Measurements](results.json) · [Normal receiver implementation](../../../../scripts/evs_gsc_spectral_innovation.py)

Listen to the longest continuous run of the eligible codec mode, 79 slots or 1.58 seconds. These tracks use the stock inverse excitation transform with a fixed nominal amplitude. The 400–800 Hz track has 62 slots containing a signed pulse and 17 silent slots. The lower track contains 69 signed projections. Absolute excitation gain, vocal-tract synthesis and postfiltering are still missing, so the clips illustrate a sparse physical contribution to the signal. [400–800 Hz signed pulses](6140-400-800-innovation.wav) · [0–400 Hz signed projections](6140-0-400-innovation.wav) · [Both bands](6140-0-800-innovation.wav)

## What the EVS symbols determine

Stock 13.2 kb/s noisy SWB AUDIO/TBE with an active pitch index of 1 through 10 allocates five spectral subvectors. In a 33-octet EVS word their range-coded block occupies bits [182,233), most significant bit first. Both of the first two subvectors have two integer pulses over 16 possible DCT-IV bins. Their uniform range alphabet has 256 ranks. The forward range units are 16,777,215 and 16,777,214 after the first eight-bit renormalization. Interval arithmetic bounds the unobserved portions of the unaligned forward digits. The reader returns a rank or residue only when its lower and upper bounds agree. Unavailable octets are masked independently.

The second spectral vector occupies physical bins 16 through 31, centered at 412.5 to 787.5 Hz in 25 Hz steps. Its leading sign at bit 231 is unavailable. In stock MPVQ the lead sign controls **only the first occupied bin**. Each subsequent nonzero coordinate receives its sign from the rank. For 240 of the 256 ranks the two pulses occupy distinct bins. The later signed bin therefore survives both legal choices of lead sign. Its signed unit amplitude is ±1/√2 and its squared contribution is half of the normalized innovation energy in this subvector. The other 16 ranks place both pulses in the first occupied bin. Their bin and magnitude are known, and that bin has no known signed value. A transmitted intervention on an authored word changed the sign at 587.5 Hz and left its −1 pulse at 687.5 Hz intact. Both words have identical received octets. Changing the lead sign changed 49,492 samples in the complete stock decoded output, including downstream decoder state. [Native codebook harness](codebook.c) · [Protocol](protocol.md) · [Sign correction frozen before acoustic scoring](amendment.md)

The first spectral vector spans 12.5 to 387.5 Hz when its physical mapping is certain. Its lead sign is observed, and the receiver bounds its first rank modulo 64. Four complete unit vectors are compatible with those measurements. The receiver projects onto the orthogonal complement of their differences, where all four vectors agree. Across all residues this signed component contains 11.33–33.33% of unit energy for lead sign zero and 7.35–37.50% for lead sign one. Stock's later energy-ranked allocation can select band zero a second time. The receiver requires three strictly positive alternative bands before emitting the lower projection. [Stock field and numerical checks](check.py)

## Acoustic verification

A passive decoder observer recorded whole-word allocations, stock pulse vectors, mapped/RMS-normalized spectral innovations and final mixed core excitation. Its decoded PCM was byte-identical to the earlier uninstrumented stock decode on all eight authored input streams. All 2,226 eligible words agreed with the reported range, codebook and physical-mapping statements. The maximum orthogonality error of the exported float32 lower-band component against the normalized stock innovation was 2.3 × 10⁻⁸ or smaller. The two native leading-sign tables independently reproduce all 512 vectors. The 32 inverse-transform basis responses agree with the orthonormal 256-point DCT-IV within 5 × 10⁻⁸. [Passive instrumentation](instrument.py) · [Stock transform harness](basis.c)

Each value below is the mean signed cosine between the directly determined 400–800 Hz component and the corresponding 16 stock frequency bins. Each eligible word with a nonzero signed pulse has equal weight. The control rolls the same predictions by half their eligible sequence. The PCM column uses the full delay-compensated stock waveform, resampled to the 12.8 kHz core clock. The six controlled noise excerpts share speech with Hyun.

| Authored source | Signed slots | Final core, matched / shifted | Final PCM, matched / shifted |
| --- | ---: | ---: | ---: |
| Korean LibriVox Hyun | 409 | .515 / .021 | .321 / .029 |
| Hyun with controlled noise | 285 | .495 / −.017 | .354 / −.012 |
| KCTV apartment opening | 40 | .488 / .013 | .216 / −.011 |
| 2018 New Year address | 674 | .497 / .007 | .366 / .014 |
| KCTV snow report | 185 | .465 / −.005 | .206 / −.009 |

The factory, facilities and weather recordings supplied no eligible words. On real IQ the original 6140 kHz default path delivered 327 signed later pulses from 8,460 slots with observed octets. Diversity delivered 349 from 9,336 observed slots, with 354 exact second-band ranks and 493 slots carrying at least one certified band. The actual November 15 original at 3205 kHz had zero eligible words in either reception. The bundled Edogawa recording, both November 27 IQs and the entire 14,840-slot November 28 native IQ also had zero eligible words. The preregistered aligned AM and historical music windows therefore contain zero signed observations. The independent album holdout spans 500 slots rather than the 600 stated in the protocol. We checked both that exact holdout and the full adjoining 600 slots. No real-reference score or broadcast words can be assigned. [Counts and timing windows](results.json)

## Reproduce

From the repository root, with the normal Dream receiver and Python dependencies installed, run the receiver directly on the 6140 IQ. The input path below is the cached copy of the original attachment.

```sh
python scripts/receive_drm_iq.py work/captures/6140you.wav work/dec02-spectrum/gsc-spectral-pulses/ordinary-6140 --dream work/dream-clear-control/dream --diversity
python -m unittest discover -s scripts -p test_evs_gsc_spectral_innovation.py
```

Read `direct_gsc_spectral_innovation` in `report.json` for the default stream and the corresponding entry in `diversity` for diversity. In each NPZ, word time is `20*ticks + slots`. `band0_signed_mask` validates `band0_common_unit`. `band1_shape_mask` validates `band1_magnitudes`; `band1_signed_mask` validates each corresponding integer `band1_signed_pulses` entry, including known zeros. Unknown signed entries contain placeholders. The magnitude-vector norm converts signed pulse counts to unit-shape coordinates. Only slots with evidence from at least one band appear in the sparse product.

The instrumented replay uses the floating-point TS 26.443 stock sources in `work/ref/evs/src/c-code`, the previous Hyun/controlled-noise and six older narration encodes, plus the registered normal IQ projections. The stock comparison reads the authored reference audio offline. Broadcast extraction receives ordinary IQ-derived projection arrays alone.

```sh
python examples/dec01/direct-acoustics/gsc-spectral-pulses/instrument.py
python examples/dec01/direct-acoustics/gsc-spectral-pulses/check.py
python examples/dec01/direct-acoustics/gsc-spectral-pulses/broadcast.py
```

A staged replay with one IQ file, 107 fixed runtime files and a guarded source checkout reproduced both previously registered listening WAVs. [Clean replay](programme-clean.json) · [Runtime manifest history](runtime-manifests.json)

The receiver also exports the signed component shared across ambiguous second ranks. This adds 75 signed two-bin projections on the original 6140 kHz diversity reception. [Ambiguous-rank validation and current output schema](adjacent/README.md)
