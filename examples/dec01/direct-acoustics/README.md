# Which EVS speech and music parameters can be read directly from KCBS IQ?

The receiver uses the packet layout previously verified on both November 27 frequencies. The coverage table below uses two other recordings, the November 15 3205 kHz IQ and `6140you.wav`. Each complete projected word supplies the mode and 21 clear payload octets. Packet loss can further reduce that set. Each reported field requires receipts for the octets that determine it. The receiver reads no other recording, known bulletin, or clear audio stream to generate these outputs. [Packet mapping check](../../nov27/validation/iq-projection-score.json)

The same packet layout now gives four spectral controls from its final observed octet in supported GENERIC and VOICED TBE words. Another received bit determines the exact highest quantized line spectral frequency whenever the compatible stock filters agree. The five-minute November 28 6140 kHz recording supplied the controls on 8,018 words and the exact coefficient on 1,648. [Decoder fields and radio verification](tbe-spectral-tail/README.md)


| From the three reception passes combined | 3205 kHz | 6140 kHz |
| --- | ---: | ---: |
| Complete transport groups | 121 | 131 |
| Slots with a received mode octet | 7,902 | 9,332 |
| Slots with at least one CSV observation | 7,554 | 8,757 |
| Scaled innovation energy values | 3,072 | 7,287 |
| GENERIC mid-frame pitch indices | 1,591 | 2,883 |
| Unambiguous mid-frame pitch periods | 666 | 432 |
| Additional exact periods in GENERIC subframe 3 | 666 | 432 |
| Exact late period changes in GENERIC words | 1,560 | 2,832 |
| Of these, changes known with two distinct absolute period pairs | 894 | 2,400 |
| VOICED subframes with bounded pitch periods | 5,915 | 15,551 |
| Exact pitch-period changes within VOICED words | 2,954 | 7,773 |
| VOICED subframes with an acoustic pitch estimate from the run | 5,912 | 15,548 |
| Subframes with a directly observed gain pair | 4,549 | 10,669 |
| Additional subframes with directly bounded gain pairs | 6,139 | 13,546 |
| Slots with signed excitation pulse tracks | 3,070 | 6,776 |
| Complete pulse tracks | 20,010 | 43,533 |
| Additional signed nonzero samples on incomplete tracks | 1,083 | 2,725 |
| Slots with directly observed superhigh-band controls | 3,069 | 6,770 |
| Slots with complete relative 0–2.8 kHz GSC excitation shape | 0 | 511 |
| Noisy AUDIO frames with four pitch intervals, three gain pairs and three signed pulses | 0 | 511 |
| Slots with complete absolute 2.8–6.4 kHz GSC excitation targets | 1,281 | 1,264 |
| Frames with all 16 nominal speech-filter interpolation weights | 3,072 | 6,776 |
| Frames with bounds in Hz for all 16 speech-filter endpoint frequencies | 1,905 | 3,960 |
| GENERIC frames with a received concealment-class index | 1,591 | 2,886 |
| GENERIC frames whose concealment class follows from one word | 1,254 | 2,118 |
| Additional GENERIC classes determined from preceding good frames | 282 | 692 |
| Frames with a known scale of the first eight LSF residual coordinates | 2,715 | 5,747 |
| Frames with a known squared norm of those coordinates | 2,117 | 4,373 |
| Frames with a known lattice leader for those coordinates | 1,346 | 2,575 |
| Frames with at least one known residual coordinate sign | 466 | 868 |
| Individual residual coordinate signs | 986 | 1,770 |
| Subframes with an exact adaptive excitation filter selector | 9,210 | 20,330 |
| TCX20 frames with both possible initial gain indices | 2,704 | 4 |
| TCX20 frames with an exact long-term prediction flag | 1,721 | 1 |
| TCX20 frames with bounded long-term prediction periods | 1,072 | 0 |
| TCX20 frames with a relative music level estimate | 2,700 | 4 |
| TCX20 frames with the predictor frequency confined to octave 2 | 218 | 0 |
| HQ switching frames with two complete signed pulse tracks | 11 | 5 |
| TRANSITION speech frames with a complete first glottal impulse | 91 | 372 |
| Complete 264-bit words | 0 | 0 |

The report counts each slot once per assembly. Field rows can include CRC-valid packets from an incomplete unit. Primary reception and diversity overlap. The receipt includes both assemblies, the IQ hashes, the CSV and pulse-archive hashes, and counts recomputed from both exports. [Recording receipts](reception.json)

The public EVS decoder confirmed 17,148 received pitch bounds, 8,567 exact lag changes and every reported signed sample in the four open speech controls. Driving a speech synthesizer with midpoint delays from the new bounds raised its agreement with the independently measured acoustic pitch from 5.8% to 41.6% on 2,813 periodic windows. The median whole-recording eSTOI rose from 0.218 to 0.231 and the Korean score from 0.056 to 0.085. Additional pulses alone had negligible effect on eSTOI. [Pitch bounds](voiced-pitch/README.md) · [Pulse energy and validation](partial-tracks/README.md) · [Waveform and shuffle comparisons](pulse-lpc-waveform/voiced/README.md)

The whole-file receiver now fits an acoustic pitch inside the received bounds on each continuous VOICED run. In the open speech test, using these estimates and the received pulse waveform as the carrier for an existing 32-band spectral model improved mean pitch agreement and whole-recording eSTOI. Median eSTOI rose from 0.275 to 0.307 and Korean from 0.221 to 0.238. The roadmap sets both targets at 0.60. [Period estimates on real IQ](voiced-pitch/trajectory/broadcast.png) · [Four-recording waveform comparison](voiced-pitch/trajectory/band-fusion/README.md)

## Reading the exports

In speech frames the transmitted midpoint index selects the weights with which EVS combines the current and previous endpoint frequencies. The receiver also reports intervals for all sixteen endpoint frequencies when the current and preceding received bits constrain the predictor. Stock comparisons checked 91,472 such coordinate intervals in four development recordings. In TCX20 music frames the two possible gain indices follow directly from the two overlap-dependent bit offsets. Exact values and flags carry separate columns in the CSV. A separate archive holds the directly read 5 ms excitation tracks on `FA` transitions. [Speech weights](lsf-visible/README.md) · [Endpoint bounds](lsf-trajectory/README.md) · [Adaptive excitation filters](acelp-observed-extra/README.md) · [TCX20 music](tcx-observed/README.md) · [HQ transitions](hq-observed/README.md)

The late GENERIC pitch archive carries all allowed period pairs and flags exact differences between the last two subframes. The partial-gain archive contains lower and upper bounds on both the pitch gain and the innovation correction factor. The stock decoder confirmed all 5,096 tested late pitch pairs and all 18,766 partially observed gain pairs. In a 60-second authored Korean transmission, speech synthesized from the directly received octets scored 0.233 eSTOI, against 0.218 with the baseline noise carrier. [GENERIC pitch](generic-pitch/README.md) · [Partial gains](gain-bounds/README.md) · [IQ-to-waveform test](partial-speech-rf/README.md)

In the two eligible GENERIC profiles, word octet 6 supplies the two-bit frame-erasure concealment class index. The CSV reports the final class immediately for indices 0 and 3. Indices 1 and 2 depend on the decoder’s previous good class. All 6,138 readings in the authored and development controls matched the stock decoder. [FEC class and history controls](fec-speech/README.md)

The receiver also writes `direct-lsf-residual.npz`. Its masks identify which properties of the endpoint line spectral frequency (LSF) correction follow from the received bits. The scale, squared norm, lattice leader and coordinate signs describe the first eight residual coordinates before adding the other quantizer and predictor terms. The final filter frequencies still depend on those terms. The stock decoder confirmed all 8,588 reported scales and 3,020 signs across four development recordings. [Residual field definitions and stock comparison](endpoint-acoustics/README.md)

The receiver now recognizes the unsharpened GENERIC layout as well as the sharpened version. Both carry the same ACELP core indices in the fields below. The pulse archive saves the original received mode. For three layout families, the CSV also exports four temporal gains, a frame gain and one quantized spectral coordinate for the superhigh-band extension. The values describe the extension before decoder history and synthesis filtering are applied. [Core-layout validation](unsharpened-generic/README.md) · [Extension replay test](../../../scripts/test_evs_direct_tbe.py)

The separate GSC NPZ preserves relative and absolute excitation targets with a mask for each band. On 6140 kHz the longest complete low-band shape ran for 79 consecutive frames. The frame mean required for its level was unavailable throughout. [Field definitions](gsc-bands/README.md) · [Plot of the 1.58-second run](gsc-bands/6140-low-band.png)

- **Energy.** On super-wideband GENERIC and VOICED ACELP speech and the eligible noisy AUDIO branch, the CSV gives the stock quantizer’s predicted innovation energy in codec dB. On a generated signal, 899 of 899 GENERIC/VOICED readings matched the traced stock decoder. On eight public development clips, 559 of 559 eligible noisy AUDIO energies and 747 of 747 eligible INACTIVE mean gain indices matched. The GSC pitch-band edge marks a transition frequency in the codec. [GSC trace](gsc-trace.json)
- **Pitch.** The GENERIC mid-frame subframe begins 10 ms into the frame. Its nine-bit index is in word bits 140 through 148, with the mode MSB at bit zero. For some indices the two possible pitch tables yield the same period. Two directly received bits of the first pitch index can also establish which table applies. The CSV leaves an ambiguous period blank. The period is measured in 12.8 kHz samples and can include a quarter sample. The frequency column describes the codec’s adaptive excitation. On the authored control, all 671 pitch indices and all 524 reported periods matched the stock decoder. [Stock replay test](../../../scripts/test_evs_direct_acoustics.py)
- **Excitation pulses.** Each GENERIC/VOICED frame has four subframes. Each subframe interleaves four tracks of 16 signed samples. When the bits for a whole track arrive, every signed sample on that track is known. In the NPZ, `pulses[i,s,t::4]` is valid when `known_tracks[i,s,t]` is true. The generated signal yielded 6,065 complete tracks. All 97,040 track samples agreed with the reference decoder before filtering and gain. Neither IQ recording yielded a complete four-track subframe. [Stock replay test](../../../scripts/test_evs_direct_pulses.py)
- **Gains.** A six-bit index specifies the adaptive pitch gain and a correction factor for the fixed excitation. The CSV labels each 5 ms subframe separately. The ordinary projection can supply subframe 0 for GENERIC and subframes 0 and 1 for VOICED. On 899 authored speech frames, 1,127 observable pairs agreed with the stock decoder. Computing the final fixed excitation level also requires the energy of the shaped code vector. [Stock replay test](../../../scripts/test_evs_direct_gains.py)
- **Transform modes.** On TCX20 the receiver reads the coder class and its associated voice activity flag. On HQ F8 it reads the high bit of the class. On HQ FA it reads the high-band switch gain and the adaptive-excitation filter selection when their respective octets arrive. Both switch fields matched all 47 eligible frames of a 3,600-frame authored control. [Gain trace](hq-control.json) · [Filter trace](hq-filter.json)

On the published November 27 music excerpt, 1,005 previously supplied words overlapped the two fresh IQ projections. Each of the 810 TCX class and voice activity observations and each of the 195 HQ class bits agreed with the stock decoder. The trace reproduced the published PCM hash. The earlier programme reconstruction used comparison recordings for some words. This check validates the fields on real radio data. [Historical trace](nov27-trace.json) · [Programme provenance](../../../docs/november-2026.md)

## Music measured on broadcast IQ

The separate `estimated_tcx_music_level` report uses the two transmitted gain possibilities to estimate relative broadband level. Its prediction tracked historical PCM RMS across the 527 TCX slots at rank correlation 0.704. Using it to control the level of the 600-frame spectral estimate raised whole-passage RMS correlation from −0.011 to 0.488 on 3205 kHz and 0.487 on 6140 kHz. Spectral error increased to 11.68 dB. In a separate test, driving the renderer with the observed predictor-period intervals changed the spectral error by only 0.003 dB. [Level comparison and plot](on-air-level/README.md) · [Period-driven synthesis](tcx-harmonic-carrier/README.md)

The 3205 kHz diversity CSV gives two explicit frequency intervals per eligible TCX20 frame, one for each legal overlap length. In 218 frames both intervals fall in scientific pitch octave 2. On a separate November 27 passage, each frequency provided 236 bounds. The strongest local repeat period in the historical reference lay inside the transmitted bounds for 220 of 235 scored frames. The within-mode shuffle averaged 51.5%. Instrument notes and vocal fundamental frequencies can differ from this local waveform statistic. [Field definitions and stock replay](tcx-ltp-pitch/README.md) · [Broadcast comparison and plot](tcx-ltp-pitch/on-air/README.md)

Each November 27 recording independently supplied the received octets and prediction context for all 600 frames of the 5.20–17.20 s passage of *My Happy Country*. A spectral model trained on three unrelated music recordings gave byte-identical ordered estimates from the two frequencies. Its low-band spectral distance was **11.535 dB** on each, compared with 12.768 dB after shuffling at 3205 kHz and 12.743 dB at 6140 kHz. The ordered mean log-band level tracked the reference (rank correlation 0.547), while synthesized frame RMS had correlation −0.011. [On-air benchmark and IQ-only prediction method](on-air-music-quality/README.md)

The comparison waveform came from the historical multi-recording reconstruction. Of its 600 words, 150 were supported by checksummed broadcast text and 450 were inferred using codec checks and comparison recordings. The new predictions used one IQ recording each, and the scorer used that historical waveform afterward. On the same passage, stock decoding at 25% additional random frame erasure gave 3.516 dB, and at 75% it gave 10.488 dB. Both IQ estimates scored beyond the 75% calibration endpoint. [Historical programme provenance](../../../docs/november-2026.md) · [Per-capture scores and erasure calibration](on-air-music-quality/receipt.json)

On five development music recordings, all five directly predicted 32-band estimates likewise scored beyond 75% equivalent erasure. Even when the renderer received every reference spectral magnitude, 32 iterations of Griffin–Lim phase estimation reached a median 37.75% equivalent erasure. The roadmap target is 25%. [Development music spectra](music-spectrum/README.md) · [Phase-retrieval control](music-phase/README.md)

## From acoustic parameters to speech

On four development speech recordings, 8,858 of 14,618 frames exposed a GENERIC or VOICED energy value. Its within-source rank correlation with decoded frame level ranged from 0.43 to 0.75 when grouped by the two speech families. The individual mode results vary. On the Korean source, mode 0x52 had a correlation of −0.10 across 346 frames. Output loudness also depends on filtering, gain and decoder history. [Energy protocol](protocol.md) · [All strata and shuffle controls](envelope.json)

A separate experiment estimated 32 spectral bands from three adjacent frames of direct input and synthesized a waveform. Each of the four recordings was evaluated using a model trained on the other three. Median eSTOI was 0.245, with 0.086 on Korean speech. All four beat the shuffled-input control. The predeclared broadcast demonstration threshold was 0.60. In a subsequent diagnostic, giving the same synthesizer the reference recording’s actual band energies raised the median to 0.663. Obtaining a more accurate spectral envelope from the broadcast remains necessary for this method. [Protocol](synthesis/protocol.md) · [Predicted-band results](synthesis/receipt.json) · [Reference-band control](synthesis/oracle_bands_receipt.json)

The energy and speech synthesis scores use development audio only. A setup source-code search displayed held-out filenames.

A1 calibrates each speech recording by dropping a known percentage of whole EVS frames at random and decoding with stock concealment. The predicted-band scores correspond to 72.8% and 74.0% equivalent erasure on two recordings. The other two fell below the lowest measured score at 75% erasure. Even with the reference band energies, this noise vocoder corresponds to 32.4%–39.2% equivalent erasure across the four sources. The roadmap target is 25%. [Per-source calibration](speech-calibration.json)

Keeping the directly carried pulses in a stock decoder supplied with the clean LPC, pitch and gain information gave 0.782–0.851 eSTOI across the four development sources. That is 15.4%–23.1% equivalent erasure. Suppressing those pulses on the same eligible subframes gave 0.393–0.569. A practical follow-up used the observed pulse timing to drive the phase of the predicted-band synthesizer. It reached median 0.260, with a median gain of 0.002 over shuffling the pulse frames within each mode. The broadcast demonstration threshold remained 0.60. [Known-parameter experiment](pulse-ablation/README.md) · [Direct-input phase experiment](pulse-synthesis/receipt.json)

Following the December 1 group handoff, the receiver also reports directly carried differential pitch indices for later speech subframes and an exact physical period where the possible decoder states agree. The handoff’s partial speech decoder was separately tested with known early spectral and pitch octets. [Issue #4 results](../../../docs/issue-4-handoff.md)

With 24 additional English-speaking actors, the original estimator reached median eSTOI 0.275 and Korean eSTOI 0.221. A separate neural estimator trained on English and Korean speech scored 0.268 and 0.190 respectively. An iterative phase estimator improved synthesis from reference bands, with no consistent gain on directly predicted bands. Supplying an independently known low-band LPC shape raised the original estimator from 0.245 to 0.567 median eSTOI. Learning that shape from directly received fields reached 0.237. All waveform experiments in this comparison used four development sources. [Speaker and language comparison](speech-generalization/README.md) · [Phase experiment](band-resynthesis/README.md) · [Reference LPC control](lpc-envelope/README.md) · [Predicted LPC](predicted-lpc/README.md)

On the same four development recordings, the following controls measured how different sources of speech information affected whole-recording eSTOI.

| Speech control | Measured result |
| --- | --- |
| Known speech filters | Median eSTOI rose from 0.245 to 0.447 with the previous stock LSF endpoint, 0.472 with the current endpoint and 0.484 with all four stock subframe filters. A model estimating filter response from the direct data reached 0.235. [Stock filter controls](speech-endpoint-control/README.md) |
| Received endpoint and midpoint bits | Adding acoustic corrections learned from visible endpoint categories raised median eSTOI from 0.2373 to 0.2411. The median paired gain was 0.0034. Adding dequantized midpoint interpolation weights in a separate experiment gave 0.2375. [Endpoint categories](endpoint-acoustics/README.md) · [Midpoint weights](lsf-speech-check/README.md) |
| Adaptive pitch feedback | Exact pitch and filter observations with a gain held from earlier in the frame were available in 1,964 of 58,472 subframes. Feedback moved median eSTOI from 0.26017 to 0.26056. [Adaptive feedback and shuffle](adaptive-carrier/README.md) |
| Changes in the speech spectrum over time | Predicting both band levels and their changes gave median eSTOI 0.277, with 0.196 on Korean. The paired median change against the earlier ridge estimator was −0.004. [Temporal modulation study](speech-modulation/README.md) |
| Decoder timing and phase | On all 48 six-second windows, the predicted band changes aligned best at the nominal frame timing among the three offsets tested. Giving the augmented ridge model the reference phase raised median eSTOI from 0.275 to 0.436. [Timing and phase controls](speech-alignment/README.md) |

## Vowel identification at known times

In 64 minutes of spontaneous Seoul speech, 2,612 manually segmented tokens covered the same six Korean vowels across 16 held-out speakers. Direct fields gave 27.4% balanced accuracy for one central word and 34.1% when pooled across the token. Using only each word’s first octet gave 24.2% and 32.4%. The median speaker-paired advantage from the pooled direct features over the strongest control was 2.2 percentage points. A separate estimator trained on 64,000 frames from these interviews scored 0.151 eSTOI on the Korean reading and 0.263 median on all four readings. The speech demonstration gate remains 0.60 on both. [Korean vowel study](vowel-korean/README.md) · [Speech spectrum experiment](seoul-spectrum/README.md)

In a file-only DRM transmission, ten central frames per isolated synthetic vowel identified 128 of 192 six-way test items (66.7%) across four withheld artificial voice configurations. First-octet information alone gave 21.9%, the within-mode shuffle 20.3%, and clean stock spectra 91.7%. Inverting every filler octet in the transmitter left all 126,720 received octets identical. [Controlled IQ transmission](vowel-rf/README.md)

In natural English read speech, a single central received word gave **22.78%** median balanced accuracy on 3,585 manually timed vowels from six held-out speakers. Sentence prompts were also withheld. The first octet alone gave 22.68% and the intact source spectrum gave 54.20%. Among the 2,870 longer vowels with at least three interior words, pooling improved the direct score on every speaker, from a median 22.00% to 29.86%. Pooling the first octet alone reached 27.77%, the within-octet shuffle reached 20.62%, and the clean spectrum reached 56.61%. This comparison measures six known labels at supplied vowel boundaries. [Natural vowel identification](vowel-natural/README.md) · [Duration-matched controls](vowel-natural/duration/README.md)

## Reproduction

With the project's finite-input Dream build, Python dependencies and stock EVS codec available, run the following from the repository root. The second command independently checks counts, slot coordinates and output hashes.

```sh
python scripts/receive_drm_iq.py recording.wav work/my-reception --diversity
python scripts/receive_drm_iq.py recording.wav work/my-default-reception
python examples/dec01/direct-acoustics/check_reception.py work/my-reception --default-runs work/my-default-reception
python examples/dec01/direct-acoustics/score.py --baseline work/dec01-iq/a1-baseline --output work/energy-score.json
EVS_DIRECT_STOCK=1 python -m unittest discover -s scripts -p test_evs_direct_acoustics.py
EVS_DIRECT_STOCK=1 python -m unittest discover -s scripts -p test_evs_direct_pulses.py
EVS_DIRECT_STOCK=1 python -m unittest discover -s scripts -p test_evs_direct_gains.py
EVS_DIRECT_STOCK=1 python -m unittest discover -s scripts -p test_evs_direct_subframe_pitch.py
```

To reproduce the spectral synthesis experiment, the research scorer also uses scikit-learn (1.8.0 in this run), and the four source files and A1 receipts used above. Run `python examples/dec01/direct-acoustics/synthesis/score.py --output work/synthesis-score.json`, followed by `python examples/dec01/direct-acoustics/synthesis/oracle_bands.py --registered work/synthesis-score.json --output work/synthesis-oracle.json`.
