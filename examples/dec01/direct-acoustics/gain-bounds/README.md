# Gain ranges from partially received ACELP subframes

The two IQ projections provide new bounds on **6,139 subframes at 3,205 kHz** and **13,546 at 6,140 kHz**. Each subframe lasts 5 ms. The ranges apply to the adaptive pitch gain and fixed-codebook correction factor. All **18,766** partially observed gain pairs on four open development sources fell inside the predicted intervals. All 37,532 fully supplied control pairs matched the stock decoder exactly. [Stock comparison and RF counts](stock.json)

| IQ projection | One gain bit | Four gain bits | Additional bounded subframes | Previously complete gain indices |
| --- | ---: | ---: | ---: | ---: |
| 3,205 kHz | 4,548 | 1,591 | 6,139 | 4,549 |
| 6,140 kHz | 10,663 | 2,883 | 13,546 | 10,669 |

The public 64-row memoryless ACELP gain table returns two dimensionless linear values per row. The production reader computes componentwise extrema and equally weighted arithmetic means of this table for each visible bit pattern before examining any received words. Complete fields return the stock gain pair. At least one received field bit and the original mode byte are required for a partial observation. The two extrema can come from different rows. A table mean is an acoustic estimate. Converting the fixed-codebook correction to synthesis amplitude also requires the frame’s predicted innovation energy and its shaped-code energy. [Reader and sparse exporter](../../../../scripts/evs_direct_gain_bounds.py)

| Layout | Subframe 0 | Subframe 1 | Subframe 2 | Subframe 3 |
| --- | ---: | ---: | ---: | ---: |
| GENERIC, including unsharpened | 6 | 4 | 0 | 1 |
| VOICED | 6 | 6 | 1 | 1 |

The entries show bits retained from each six-bit field under the usual 22-octet projection. The GENERIC ranges begin at word bits 93, 134, 178 and 227. The VOICED ranges begin at 91, 139, 179 and 227. Four observed bits distinguish four public rows. The median interval width on both IQs was 0.8360 in pitch gain and 10.54 dB in correction factor. One observed bit distinguishes 32 rows and gives wider median intervals of 1.0870 and 28.44 dB.

The receiver writes `direct-gain-bounds.npz` on the native timeline. Each sparse row includes the tick, slot, subframe, mode octet, visible bit count, direct min/max bounds and columns explicitly marked as uniform mean estimates. Only newly bounded subframes enter this archive. The existing acoustic-field CSV carries complete gain indices and values. [Receiver entry point](../../../../scripts/receive_drm_iq.py)

## Acoustic validation

On subframes with four received bits, the donor-conditioned model produced more accurate acoustic gains than the previous same-frame hold on all four development sources. Median source error fell from **2.72 to 2.12 dB** for the correction and **0.286 to 0.234** for pitch gain. Simply clipping the old hold to the directly known interval reduced the correction error to 2.25 dB. The matching donor model with timing shuffled within each mode and subframe gave 2.54 dB. With only one bit, the aligned donor model’s correction error was 2.30 dB and its pooled acoustic prior already reached 2.32 dB. [Preregistered protocol](protocol.md) · [Gain and waveform scores](result.json)

| Open recording | Held gains | Clipped hold | Interval midpoint | Uniform conditional mean | Donor-conditioned | Donor prior | Shuffled estimates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hyun, Korean | 0.0833 | 0.0832 | 0.0729 | 0.0805 | 0.0826 | 0.0825 | 0.0823 |
| During Music | 0.2339 | 0.2356 | 0.2318 | 0.2324 | 0.2360 | 0.2357 | 0.2359 |
| With a Flower | 0.2222 | 0.2232 | 0.2211 | 0.2231 | 0.2240 | 0.2241 | 0.2240 |
| Anticipation | 0.2636 | 0.2650 | 0.2674 | 0.2665 | 0.2680 | 0.2682 | 0.2677 |

The table reports whole-recording eSTOI with the earlier pulse-driven LPC synthesizer, including its observed partial pulses and bounded VOICED pitch feedback. The median eSTOI moved from 0.22805 to 0.22998 with donor-conditioned gains. The paired median advantage was 0.00193 over held gains, 0.00002 over the pooled prior and 0.00021 over shuffled estimates. The clean-LPC diagnostic moved from a median 0.57086 to 0.57862. The development results missed the registered 0.02 gain and 0.60 intelligibility thresholds. [Underlying waveform experiment](../pulse-lpc-waveform/voiced/README.md)

## Reproduce

Use the local floating-point TS 26.443 source, the open A1 speech inputs and stock LPC traces from the parent pulse/LPC study, and the two native diversity projections. The first command builds a fresh observer which records the actual stock pitch gain and joint-table correction, checks stock PCM identity and saves acoustic donor labels to a new work directory. The second uses only the other three recordings for each target’s donor model.

```sh
python examples/dec01/direct-acoustics/gain-bounds/validate.py /tmp/evs-gain-observer /tmp/evs-gain-stock.json
cmp /tmp/evs-gain-stock.json examples/dec01/direct-acoustics/gain-bounds/stock.json
python examples/dec01/direct-acoustics/gain-bounds/evaluate.py /tmp/evs-gain-observer /tmp/evs-gain-wave.json
cmp /tmp/evs-gain-wave.json examples/dec01/direct-acoustics/gain-bounds/result.json
python examples/dec01/direct-acoustics/gain-bounds/test_reader.py
python scripts/test_evs_direct_gain_bounds.py
```
