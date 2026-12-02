# Received spectral pulses in EVS INACTIVE frames

From the November 28 broadcast on 6140 kHz, the IQ-only receiver identified the frequency and sign of 3,326 high-band excitation pulses in 14,840 transmitted 20 ms words. The received frequency predicts which 25 Hz bin carries more energy in independent AM audio in both test passages. Pulse signs agree with the stock EVS decoder, but their agreement with the final broadcast waveform changes sign between passages. Adding the pulses to speech playback gave eSTOI of 0.270317 and 0.214625 against the roadmap target of 0.60. [AM frequency test](bin-control.json) · [Speech playback and listening examples](speech-overlay/README.md)

## What the receiver exports

In two 13.2 kb/s EVS superwideband INACTIVE layouts, the forward range state starts at bit 74 or 98. Its first vector has sixteen possible positions. When all completions of the received bits select the same position, the sign comes directly from bit 232. The observed spectral envelope identifies the physical group. Transform bin `k` in the 256-point DCT-IV has center frequency `(k + 0.5) × 25 Hz`. On November 28, 1,977 pulses fell in 2.8–3.2 kHz and 1,349 in 3.2–3.6 kHz. [Field reader](../../../../scripts/evs_direct_gsc_inactive.py) · [Derivation and frozen scoring rule](scoring.md)

Each row in `transport/direct-gsc-inactive-pulses.npz` identifies a word by `20 * ticks + slots`. `physical_bin` and `pulse` give its bin and unit sign. With `difference_bound_mask` set, `difference_bounds` encloses the signed gain-scaled difference coefficient in stock excitation units. Where the adaptive pitch contribution vanishes, `final_core_bound_mask` certifies the same bounds for the full mixed excitation at that bin before LPC synthesis. The interval midpoint can be rendered at its physical level. No other bins or samples of the speech waveform follow from that midpoint. [Gain derivation](gain-bounds.md) · [Stock verification](bounds-results.json)

| IQ capture and receiver mode | Signed pulses | Bounded mixed-core coefficients |
| --- | ---: | ---: |
| Nov 28 6140 kHz CF32 | 3,326 | 615 |
| Original 3205 kHz, default / diversity | 1,243 / 1,281 | 129 / 136 |
| Original 6140 kHz, default / diversity / fade recovery | 1,161 / 1,264 / 1,325 | 153 / 176 / 182 |
| Edogawa | 1,783 | 344 |
| Nov 27 short 3205 / 6140 kHz | 0 / 0 | 0 / 0 |

Passive stock-decoder traces matched all 9,283 eligible signs and positions across seven qualifying authored streams. All 9,268 applicable difference coefficients and 4,951 mixed-core coefficients lay within the derived bounds. An eighth stream supplied no eligible signs. [Authored controls](results.json) · [Coverage by source](bounds-results.json)

## Independent broadcast checks

At the frozen AM clock, the received bins had mean normalized magnitude 0.2684 and 0.2884 across 130 and 109 words. The other fifteen bins of the same word and group averaged 0.1957 and 0.1939. The received bin sequence ranked first among all 3,741 and 2,860 within-group cyclic permutations, respectively. Its signed unit-pulse scores, however, were +0.1154 and −0.1114. [Independent bin test and controls](bin-control.md) · [Original scores](results.json)

In 20 and 31 words with a mixed-core bound, the log midpoint magnitude correlated with the corresponding AM magnitude at +0.790 and +0.655. After conditioning on total local band magnitude, the correlations were +0.591 and +0.250. Signed midpoint cosine was +0.820 and −0.112. These two 19-second examples preserve physical scale and timing, with silence at unsupported words. The separate unit-pulse example normalizes the coefficient for listening. [57–76 s midpoints](nov28-57-76-core-midpoints.wav) · [95–114 s midpoints](nov28-95-114-core-midpoints.wav) · [57–76 s unit pulses](nov28-57-76-signed-innovation.wav)

## Reproduce from one IQ file

From the repository root, supply the 12 ksample/s complex-float recording and a fresh output directory. The command uses the project’s patched Dream build.

```sh
python -B scripts/receive_drm_iq.py work/dec02-spectrum/simulcast-validation/6140-12k.cf32 \
  work/nov28-inactive-fields --sample-rate 12000 --dream work/dream-clear-control/dream
```

An isolated 67-file receiver replay consumed all 3,600,000 complex samples and reproduced the archive byte for byte. The separately staged listening package also passed its short-capture replay. A second implementation reproduced all 729,600 published unit-pulse and midpoint waveform samples and the registered AM controls. [Sole-IQ replay](clean.json) · [Listening-package replay](listen-clean.json) · [Independent verification](check_bin.py)

The next vector provides a separate frequency constraint at 2.4–2.8 kHz. On November 28, that field certifies 10,327 empty pulse positions and its estimated band shape predicts AM energy in both passages. [Second-band archive and measurements](next-band/README.md)

Lower bands also carry the leading orientation and part of their vector rank. A test on a distinct 202-word passage measured signed AM cosine of +0.0015 using both fields and +0.0003 using the orientation alone. [Lower-band fields and held control](backward-residues/README.md)

Combining the deeper forward range prefix and trailer recovers an exact signed component of the 2.0–2.4 kHz unit excitation in 2,296 November 28 words. All 27,849 checked stock subvectors agreed. The signed AM comparison changed direction between the primary passages. [Forward-prefix fields, audio and reproducible IQ receiver](range-prefix/README.md)
