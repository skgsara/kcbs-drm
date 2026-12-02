# Signed innovation pulses in transition speech

Across eight open speech recordings, the receiver obtained **159,652 exact fixed-codebook samples**, including 5,082 nonzeros, in 1,500 transition words. A separate stock decoder matched every value before pitch and formant shaping. All seven stock transition classes occurred. These pulses add a second observable excitation component to the glottal prototype already available in two transmitted modes. [Parser](../../../../scripts/evs_transition_innovation.py) · [Stock verification and radio coverage](result.json) · [Earlier adaptive prototype](../transition-glottal/README.md)

| IQ recording | Transition words observed | With at least one signed nonzero | Exact samples including zeros | Nonzero samples | Nonzeros in modes 60 or 61 |
|---|---:|---:|---:|---:|---:|
| 3205 kHz | 350 | 142 | 34,951 | 1,045 | 53 |
| 6140 kHz | 559 | 404 | 75,481 | 4,157 | 30 |
| November 19 | 606 | 130 | 52,678 | 702 | 79 |
| November 28, centred DRM | 1,037 | 386 | 105,806 | 3,113 | 119 |

Counts use every native slot with a received mode octet in the four published projections. A missing packet or octet can reduce sample coverage. A sample is one of the 64 signed algebraic codebook values in a 5 ms subframe at 12.8 kHz. Unknown samples carry a false evidence mask. The values precede LPC filtering, pitch sharpening, codec gain and mixing with the adaptive excitation. A nonzero can contain two coincident same-sign pulses. [Projection hashes](../../../receiver-control/estimated-speech/replays.json)

## Normal receiver export

For service A00002, `scripts/receive_drm_iq.py IQ NEW_DIRECTORY` writes the archive named in `report.json` under `direct_transition_innovation.file`. With diversity or reacquisition enabled, the combined result is named under `diversity.direct_transition_innovation.file`. Each row has at least one supported sample. Its native tick is three times the transmitted counter plus the phase, and its slot is four times the cycle plus the position within that cycle. `samples[row, subframe, sample]` is signed int8 on four 64-sample subframes. Use `np.unpackbits(known_samples_packed, axis=-1, bitorder="big")` to distinguish a measured zero from an unsupported sample. [Normal receiver](../../../../scripts/receive_drm_iq.py) · [Archive writer](../../../../scripts/received_transition_innovation.py)

The replay checker recomputes the stock-validated samples on the original projection grid, independently maps every tick and slot and checks every signed sample and individual packed evidence bit. It also verifies the original IQ SHA-256, the earlier projection and playback SHA-256, and the per-mode/subframe counts from this study. The receipt includes the primary archive on all four sources and the combined archive where reacquisition was enabled. [Replay checker](check_replays.py) · [Archive and playback hashes](replay-archives.json)

## What determines a signed sample

In 13.2 kb/s SWB transition speech with the 1.6 kb/s TBE extension, the core rate is 11.6 kb/s. The remaining selector bits for the adaptive transition class can occupy the first unreceived octet. TS 26.443 specifies the possible classes, the four FCB starting positions and the 28- or 36-bit algebraic index for each class. The parser gathers only received bits from each track. It reuses the earlier one- and two-pulse arithmetic tables to find sample values shared by all unresolved bits, then retains only samples that agree across every compatible class. Missing octets have no effect on its output, including when a caller supplies a fully populated authored word. [Public arithmetic-track method](../partial-tracks/README.md) · [Layout and sample extraction](../../../../scripts/evs_transition_innovation.py)

For example, both 62 and 63 hex signal TC_0_0. In subframe zero the stock decoder consumes six lag bits and a 13-bit prototype, then reads the 28-bit algebraic index at word bit 77. Track 0 occupies bits [93,102) in octets 11 and 12; track 3 occupies bits [88,93) in octet 11. Each supplies all 16 signed samples whenever its octets arrive. For 61 hex the index instead starts at 73 or 74. Even when the track as a whole differs between layouts, individual values can agree. Complete-track and partial-sample cases both use the same public codebook. [Stock observer](observer.py) · [Withheld-bit controls](test_direct.py)

## Limits on a second glottal impulse

- **60 hex.** The class prefix permits a first impulse at subframe 1, 2 or 3 (sample 64, 128 or 192). Its selector lies in unreceived octet 1. The first 64 adaptive samples are zero for all three classes. Their stochastic innovation can still be nonzero. For a given class the stock prototype would start at word bit 91, 128 or 171 respectively. The absolute onset subframe remains unresolved.
- **61 hex.** All compatible classes put the first impulse in subframe zero and give lag 64 there. The prototype starts at bit 60 or 61 and all three shape bits lie in unreceived octet 7. With octets 8–9 present, the possible centers are the upper five bits of octet 8, that value plus 32, and the upper six bits of octet 8. There are always two or three choices. The signed gain multiplier's sign bit or its three-bit magnitude index sometimes agrees across both layouts. The exact-sign counts were 65, 36, 160 and 167 in the four recordings above, and the exact-gain-index counts were 23, 2, 98 and 74. No 61 row gave a unique center.
- **62 or 63 hex.** The first prototype is known. The six-bit same-subframe lag field [58,64) lies wholly in unreceived octet 7. One legal value disables the second impulse. The shortest legal integer lag is 33, so the first 33 adaptive samples are unchanged by this prediction. For a center of 39 or later the condition `lag + position - 8 < 64` fails for every possible lag, certifying all 64 samples after prediction. There were 23, 127, 14 and 74 such fully certified subframes respectively. This bound uses the existing first prototype and creates no additional impulse. [Direct glottal constraints](impulses.py)

## Comparison with stock

The study used the four previously declared A1 recordings and the first 60 seconds of the four named Seoul recordings. The A1 inputs expose only the standard 22 columns of the authored serial stream, and the Seoul inputs come from the native IQ projection. The comparison-only stock decoder read the original full stream and reproduced the previously pinned uninstrumented PCM file byte for byte on all eight. The read-only probes captured each algebraic vector immediately before `cb_shape()` and each glottal vector immediately after `pred_lt4_tc()`. They checked all four algebraic index boundaries, every claimed vector sample, the 61 center/sign/gain assertions and the certified post-prediction samples against stock. All 6,000 stock subframes matched. Stock class counts were 453, 279, 72 and 36 for TC_0_0, TC_0_64, TC_0_128 and TC_0_192, followed by 138, 17 and 505 for later first onsets. [Per-source counts and hashes](result.json) · [Original stream and native projection identifiers](../transition-glottal/waveform/sources.py)

The separately registered acoustic comparison tested a new rendering of 919 five-millisecond late-subframe windows. Its median advantage over shuffling the same observed pulses within mode and subframe was 0.074 dB on A1 and 0.088 dB on Seoul. Both fell below the registered 0.20 dB threshold. This measured the usefulness of one estimated waveform renderer. The public sample equivalence test above is independent. [Waveform registration, matched controls and all source results](waveform/README.md)

Run from the repository root with the named open sources and public stock source tree in place.

```sh
d=examples/dec01/direct-acoustics/transition-innovation
w=work/transition-innovation-replay
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/test_direct.py"
python -B "$d/verify.py" "$w" "$w/result.json"
cmp "$d/result.json" "$w/result.json"
python -B "$d/check_replays.py" "$w/replay-archives.json"
cmp "$d/replay-archives.json" "$w/replay-archives.json"
```
