# Direct GSC excitation bands in KCBS service A00002

The 6140 kHz recording supplied an eight-band excitation shape from 0 to 2.8 kHz in 511 received 20 ms slots. The corresponding frame mean spans an opaque octet. The level of that shape is therefore unknown. INACTIVE frames separately supplied complete level-bearing targets from 2.8 to 6.4 kHz in 1,281 slots on 3205 kHz and 1,264 on 6140 kHz. One more 6140 kHz slot supplied just the first four upper bands. No slot on either recording supplied the absolute target for all eight lower bands.

## What the numbers mean

The longest run on 6140 kHz begins at counter 43790530, phase 0, cycle 0, position 1. Its 79 adjacent 20 ms slots contain all eight low-band values. The plot multiplies the relative log10 amplitudes by 20 to express the encoded excitation shape in dB. [Observed run](6140-low-band.png) · [Plotting script](plot_run.py)

On public speech, we compared the eight transmitted bands with the audible spectrum from the same decoded 20 ms frame. The average within-frame correlation was −0.46 on eligible A1 frames, −0.37 on RAVDESS and −0.39 on FLEURS. Correct timing modestly reduced spectral error relative to shuffling the same shapes, by 0.08–0.15 dB. The coloured bands in the plot therefore show a codec excitation parameter. A PCM spectrogram would require the synthesis filter and other decoder quantities. [PCM comparison](pcm-check/receipt.json)

The fields are from the good-frame path of stock TS 26.443 `gsc_gaindec()` in `lib_com/gs_gains.c`. The GSC core uses these quantized log10 amplitude targets to shape its DCT-domain excitation. `relative_log10` gives the dequantized codebook vector plus its band-specific codebook mean, saved in stock `old_y_gain`. `absolute_log10` includes the frame mean and INACTIVE slope correction, yielding the stock `y_gainQ` target. Reconstructing programme spectral intensity would also require the remaining excitation, synthesis filters and decoder state.

The fields cover eligible SWB branches in a 13.2 kb/s word with an 11.6 kb/s core. The table gives zero-based MSB-first bit offsets within the 33-octet word, including its mode octet. Intervals are half open.

| Branch | Direct condition | Indices and outputs |
| --- | --- | --- |
| Noisy AUDIO / TBE | Mode `68–6B` hex, bit 40 set, pitch-band index at bits 41–44 between 1 and 10 | The 6-bit mean at [156,162) crosses opaque octet 19. Shape indices [162,168) and [168,173) directly select bands 0–3 and 4–7 independently. |
| INACTIVE / BWE, no pitch | Mode `74–77` hex, low nibble of octet 5 equals 0 | Mean starts at bit 48 in octet 6. Shape indices [65,70) and [70,74) select bands 8–11 and 12–15. |
| INACTIVE / BWE, two adaptive subframes | Mode `74–77` hex, low nibble of octet 5 between 1 and 10, bit 43 clear | Mean starts at bit 72 in octet 9. Shape indices [89,94) and [94,98) select bands 8–11 and 12–15. |

An absent mode, branch indicator or index octet makes the affected observation unavailable. An INACTIVE upper-band vector with a missing mean still supplies its shape. The INACTIVE adjustment for band *i* in these modes is `mean − i × (3.5 / 20) / 16`, added to the shape. The reader excludes other modes and single-adaptive-subframe INACTIVE intervals with nonzero pitch.

Band edges in Hz, using the stock `mfreq_bindiv_loc` widths on the 256-bin DCT grid, are 0, 200, 400, 800, 1200, 1600, 2000, 2400, 2800, 3200, 3600, 4000, 4400, 4800, 5200, 5600 and 6400.

## Field reception

Run the normal IQ command with `--diversity`. Each receiver pass that produces a projection writes `direct-gsc-envelope.npz` beside `direct-slots.npz` in its reported transport directory. Each row with at least one received shape component has coordinates `counter, phase = divmod(ticks[i], 3)` and `cycle, zero_based_role = divmod(slots[i], 4)`. The sixteen columns in each value array use the archive’s `band_edges_hz`. The separate `relative_mask` and `absolute_mask` mark available components, and all missing values are NaN.

| Three-pass combination | Any shape | Bands 0–7, each relative | Bands 0–7, each absolute | Bands 8–11, each relative / absolute | Bands 12–15, each relative / absolute |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3205 kHz, November 15 Web888 IQ | 1,281 | 0 | 0 | 1,281 / 1,281 | 1,281 / 1,281 |
| 6140 kHz, 6140you.wav | 1,776 | 511 | 0 | 1,265 / 1,265 | 1,264 / 1,264 |

The 511 lower-band shapes include 315 distinct eight-component vectors. Stock agreement is measured separately on clear authored words with their values known to the scorer. The field counts apply that verified readout to the broadcast’s directly received octets.

## Stock replay

The authored control uses the first 45 seconds of the public development recording `librivox-ko-hyun-01`, mixed with six combinations of additive noise and level, then encoded by the stock SWB encoder. Its 13,500 frames contain 399 eligible noisy AUDIO frames and 5,154 eligible INACTIVE frames. Of the latter, 3,097 have no pitch and 2,057 use two adaptive subframes.

Place the floating-point TS 26.443 source under `work/ref/evs/src/c-code`, build `work/evs_gcc_independent/EVS_cod`, then from the repository root run the command below. The script uses the cached development source in `work/dec01-iq/a1-baseline/sources` when present. It checks the regenerated G.192 stream hash, builds an instrumented stock decoder in its own scratch directory and compares every visible component. Alternatively pass `--input-g192` with the previously generated authored control of the same hash.

```sh
python examples/dec01/direct-acoustics/gsc-bands/replay.py work/gsc-bands-replay
python -m unittest discover -s scripts -p test_evs_direct_gsc_envelope.py
```

All 44,424 received relative components and all 41,232 received absolute components matched the stock float32 values exactly. The tests independently withhold individual observables, poison unavailable octets and check sparse slot coordinates. [Receipt](receipt.json)
