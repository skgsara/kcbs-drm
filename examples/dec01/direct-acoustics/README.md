# Which EVS speech and music parameters can be read directly from KCBS IQ?

The receiver uses the packet layout previously verified on both November 27 frequencies. Each complete projected word supplies the mode and 21 clear payload octets. Packet loss can further reduce that set. Each reported field requires receipts for the octets that determine it. The receiver reads no other recording, known bulletin, or clear audio stream to generate these outputs. [Packet mapping check](../../nov27/validation/iq-projection-score.json)

| From the three reception passes combined | 3205 kHz | 6140 kHz |
| --- | ---: | ---: |
| Complete transport groups | 121 | 131 |
| Slots with a received mode octet | 7,902 | 9,332 |
| Slots with at least one CSV observation | 7,444 | 8,498 |
| Scaled innovation energy values | 2,962 | 7,028 |
| GENERIC mid-frame pitch indices | 1,481 | 2,625 |
| Unambiguous mid-frame pitch periods | 638 | 343 |
| Additional exact periods in GENERIC subframe 3 | 638 | 343 |
| Subframes with a directly observed gain pair | 4,439 | 10,411 |
| Slots with signed excitation pulse tracks | 2,960 | 6,518 |
| Complete pulse tracks | 19,240 | 41,727 |
| Complete 264-bit words | 0 | 0 |

The report counts each slot once per assembly. Field rows can include CRC-valid packets from an incomplete unit. Primary reception and diversity overlap. The receipt includes both assemblies, the IQ hashes, the CSV and pulse-archive hashes, and counts recomputed from both exports. [Recording receipts](reception.json)

## Reading the exports

- **Energy.** On super-wideband GENERIC and VOICED ACELP speech and the eligible noisy AUDIO branch, the CSV gives the stock quantizer’s predicted innovation energy in codec dB. On a generated signal, 899 of 899 GENERIC/VOICED readings matched the traced stock decoder. On eight public development clips, 559 of 559 eligible noisy AUDIO energies and 747 of 747 eligible INACTIVE mean gain indices matched. The GSC pitch-band edge marks a transition frequency in the codec. [GSC trace](gsc-trace.json)
- **Pitch.** The GENERIC mid-frame subframe begins 10 ms into the frame. Its nine-bit index is in word bits 140 through 148, with the mode MSB at bit zero. For some indices the two possible pitch tables yield the same period. Two directly received bits of the first pitch index can also establish which table applies. The CSV leaves an ambiguous period blank. The period is measured in 12.8 kHz samples and can include a quarter sample. The frequency column describes the codec’s adaptive excitation. On the authored control, all 671 pitch indices and all 524 reported periods matched the stock decoder. [Stock replay test](../../../scripts/test_evs_direct_acoustics.py)
- **Excitation pulses.** Each GENERIC/VOICED frame has four subframes. Each subframe interleaves four tracks of 16 signed samples. When the bits for a whole track arrive, every signed sample on that track is known. In the NPZ, `pulses[i,s,t::4]` is valid when `known_tracks[i,s,t]` is true. The generated signal yielded 6,065 complete tracks. All 97,040 track samples agreed with the reference decoder before filtering and gain. Neither IQ recording yielded a complete four-track subframe. [Stock replay test](../../../scripts/test_evs_direct_pulses.py)
- **Gains.** A six-bit index specifies the adaptive pitch gain and a correction factor for the fixed excitation. The CSV labels each 5 ms subframe separately. The ordinary projection can supply subframe 0 for GENERIC and subframes 0 and 1 for VOICED. On 899 authored speech frames, 1,127 observable pairs agreed with the stock decoder. Computing the final fixed excitation level also requires the energy of the shaped code vector. [Stock replay test](../../../scripts/test_evs_direct_gains.py)
- **Transform modes.** On TCX20 the receiver reads the coder class and its associated voice activity flag. On HQ F8 it reads the high bit of the class. On HQ FA it reads the high-band switch gain and the adaptive-excitation filter selection when their respective octets arrive. Both switch fields matched all 47 eligible frames of a 3,600-frame authored control. [Gain trace](hq-control.json) · [Filter trace](hq-filter.json)

On the published November 27 music excerpt, 1,005 previously supplied words overlapped the two fresh IQ projections. Each of the 810 TCX class and voice activity observations and each of the 195 HQ class bits agreed with the stock decoder. The trace reproduced the published PCM hash. The earlier programme reconstruction used comparison recordings for some words. This check validates the fields on real radio data. [Historical trace](nov27-trace.json) · [Programme provenance](../../../docs/november-2026.md)

## From acoustic parameters to speech

On four development speech recordings, 8,858 of 14,618 frames exposed a GENERIC or VOICED energy value. Its within-source rank correlation with decoded frame level ranged from 0.43 to 0.75 when grouped by the two speech families. The individual mode results vary. On the Korean source, mode 0x52 had a correlation of −0.10 across 346 frames. Output loudness also depends on filtering, gain and decoder history. [Energy protocol](protocol.md) · [All strata and shuffle controls](envelope.json)

A separate experiment estimated 32 spectral bands from three adjacent frames of direct input and synthesized a waveform. Each of the four recordings was evaluated using a model trained on the other three. Median eSTOI was 0.245, with 0.086 on Korean speech. All four beat the shuffled-input control. The predeclared broadcast demonstration threshold was 0.60. In a subsequent diagnostic, giving the same synthesizer the reference recording’s actual band energies raised the median to 0.663. Obtaining a more accurate spectral envelope from the broadcast remains necessary for this method. [Protocol](synthesis/protocol.md) · [Predicted-band results](synthesis/receipt.json) · [Reference-band control](synthesis/oracle_bands_receipt.json)

The energy and speech synthesis scores use development audio only. A setup source-code search displayed held-out filenames.

A1 calibrates each speech recording by dropping a known percentage of whole EVS frames at random and decoding with stock concealment. The predicted-band scores correspond to 72.8% and 74.0% equivalent erasure on two recordings. The other two fell below the lowest measured score at 75% erasure. Even with the reference band energies, this noise vocoder corresponds to 32.4%–39.2% equivalent erasure across the four sources. The roadmap target is 25%. [Per-source calibration](speech-calibration.json)

Keeping the directly carried pulses in a stock decoder supplied with the clean LPC, pitch and gain information gave 0.782–0.851 eSTOI across the four development sources. That is 15.4%–23.1% equivalent erasure. Suppressing those pulses on the same eligible subframes gave 0.393–0.569. A practical follow-up used the observed pulse timing to drive the phase of the predicted-band synthesizer. It reached median 0.260, with a median gain of 0.002 over shuffling the pulse frames within each mode. The broadcast demonstration threshold remained 0.60. [Known-parameter experiment](pulse-ablation/README.md) · [Direct-input phase experiment](pulse-synthesis/receipt.json)

Following the December 1 group handoff, the receiver also reports directly carried differential pitch indices for later speech subframes and an exact physical period where the possible decoder states agree. The handoff’s partial speech decoder was separately tested with known early spectral and pitch octets. [Issue #4 results](../../../docs/issue-4-handoff.md)

## Reproduction

With the project's finite-input Dream build, Python dependencies and stock EVS codec available, run the following from the repository root. The second command independently checks counts, slot coordinates and output hashes.

```sh
python scripts/receive_drm_iq.py recording.wav work/my-reception --diversity
python examples/dec01/direct-acoustics/check_reception.py work/my-reception
python examples/dec01/direct-acoustics/score.py --baseline work/dec01-iq/a1-baseline --output work/energy-score.json
EVS_DIRECT_STOCK=1 python -m unittest discover -s scripts -p test_evs_direct_acoustics.py
EVS_DIRECT_STOCK=1 python -m unittest discover -s scripts -p test_evs_direct_pulses.py
EVS_DIRECT_STOCK=1 python -m unittest discover -s scripts -p test_evs_direct_gains.py
EVS_DIRECT_STOCK=1 python -m unittest discover -s scripts -p test_evs_direct_subframe_pitch.py
```

To reproduce the spectral synthesis experiment, the research scorer also uses scikit-learn (1.8.0 in this run), and the four source files and A1 receipts used above. Run `python examples/dec01/direct-acoustics/synthesis/score.py --output work/synthesis-score.json`, followed by `python examples/dec01/direct-acoustics/synthesis/oracle_bands.py --registered work/synthesis-score.json --output work/synthesis-oracle.json`.
