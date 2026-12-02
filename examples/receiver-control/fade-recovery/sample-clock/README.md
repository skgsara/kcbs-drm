# Measuring the KCBS clock from pilot spacing and OFDM guard timing

The public listener accepts `--recover-sample-clock` to try two signed changes of rate. On the original 6140 kHz capture, the early and late pilots agreed on a much larger frequency-spacing error even though its symbol repetition clock varied. The measured sign recovered 4.90 additional seconds. Independent interrupted-symbol fixtures reproduced this condition. On the member recording only the measured sign contributed new packet coordinates. On the March recording the inverted sign recovered every coordinate found by the measured one and 40 more complete words. [Original 6140 evidence and audio](guard-harmonics/README.md) · [Independent synthetic and radio controls](pilot-spacing-controls/README.md) · [Member direction check](member-direction/README.md) · [March direction check](native-transfer/README.md)

The complete November 28 member recording supports a reproducible **−13.26 ppm** clock correction on its nominal sample timeline. The first test also found a much larger pilot-spacing change on the original 6140 kHz IQ. Its guard timing did not support a single fixed rate under the registered check. The eight-second study and wider-range follow-up retain separate registrations and results. [First protocol](protocol.md) · [Four broadcast recordings](results.json) · [Wider-range protocol](wide/protocol.md) · [Independent two-source measurements](wide/results.json)

| Recording | Eight-second windows with all three pilots / measured | 750–3000 Hz spacing, early / late (ppm) | Independent guard slope, early / late (ppm) |
| --- | ---: | ---: | ---: |
| Original 6140 kHz | 9 / 39 | −395.28 / −363.32 | −6.94 / +3.47 |
| Edogawa 6140 kHz | 22 / 22 | −41.41 / −37.45 | −33.39 / −19.05 |
| Original 3205 kHz | 8 / 24 | −5.42 / −41.00 | −13.89 / −13.89 |
| Member 3205 kHz | 20 / 64 | −15.74 / −17.23 | −13.26 / −13.26 |

The initial test required all three pair estimates to agree in both halves and the two neighboring-pair intervals to exclude zero. None passed. The member’s held 2250–3000 Hz pair gave −29.95 ppm, outside the 8 ppm tolerance. On Edogawa, the wide-pair median was −39.43 ppm with a conditional block-bootstrap interval of −77.26 to −8.39 ppm. The individual neighboring-pair intervals were −56.15 to +26.47 and −159.34 to +161.25 ppm, so the independent frequency check remained unresolved. On the original 3205 kHz IQ the wide-pair interval was −49.21 to +12.95 ppm, with just four complete triplets per half. These intervals quantify variation within the available RF windows. [Per-pair counts, distributions and gates](results.json)

## Member packet recovery

One fixed correction of −13.2576 ppm recovered **40 additional consecutive 20 ms words**, spanning 0.80 seconds on the member IQ. Both missing phases of counter **43,908,104** passed their transmitted packet and data-unit CRCs. The strongest prior union increased from 13,446 to 13,454 packets, 3,357 to 3,359 complete data units, 1,113 to 1,114 complete groups, and 67,224 to **67,264 words with all 22 carried octets**. All previously received packet, unit, group and direct-octet values matched. The linear-time receiver supplied the eight new packets. A fresh run reproduced its complete MSC and FAC hashes. The sample-rate converter clipped 206 I/Q components over the complete 22:48 corrected file. The number of complete 33-octet broadcast words remained zero. [Fixed native test](wide/native-protocol.md) · [Native result](wide/native.json)

The later opposite-sign control added zero packets, units, groups or words over the same original member assembly. Group 43,908,104 appeared only at the measured sign. [Member opposite-sign study](member-direction/README.md)

The new group contains 57 HQ and three TCX20 words, bringing the count of transform-only complete groups from 657 to 658. The 12-second signed listening excerpt restores 0.80 seconds beginning 5.60 seconds into the clip. The following 1.20-second gap remains silent. The earlier estimate covered 500 of the 600 words; the updated one covers 540. Of 25,600 restored sample slots, 25,572 are nonzero, with peak 2,537 and no clipping in the audio excerpt. The research and production music renderers agreed on all 6,348,800 signed samples in the two full natural runs touching the excerpt. Restoring the run also changed 23,821 sample values in the surrounding previously supported portion of the clip. [Listen to the signed 12 seconds](wide/member-43908104-stable-12s.flac) · [Listening and native-group receipt](wide/restoration.json) · [Three CRC-checked received units](wide/member-43908104.du)

The independent Edogawa 6140 kHz receipt begins at counter 43,908,156, 52 counters after the restored group. Only the member input spanned the restored group in an inventory of 325 archived source-labelled reception snapshots. The encapsulating word and packet evidence comes from the member’s own IQ. [Edogawa source study](../../../nov27/validation/swb-gsc/README.md)

## Independent raw pilot spectra and guard timing

The second study tested the two specific leads using unaligned 16-second raw spectra and two-second guard-position measurements. On the member recording, both halves independently gave −13.2576 ppm from the guard. The adjacent pairs share the middle pilot. The three raw pilot-pair medians ranged from −12.33 to −8.66 ppm in the first half and −23.13 to −10.33 in the second. All six met the separately registered tolerance. On the original 6140 kHz IQ the early and late raw wide-pair medians were −450.94 and −452.70 ppm. Every two-second window identified mode B, but no sequence of accepted guard steps reached the frozen 24-second minimum. Consecutive apparent guard positions sometimes advanced by about 10 samples and sometimes by about 42. A single fixed correction for this file did not qualify. [Individual pair counts, guard coordinates and tests](wide/results.json)

## Independent transfer

Of 23 further real sources screened on metadata, nine supplied the minimum duration for the fixed raw-spectrum and guard test. One recording passed all five gates. On the March 16 Daegu 3205 kHz IQ the independent guard estimates were +74.81 and +75.00 ppm. Its measured correction recovered 47 additional complete 22-octet words. The exact opposite correction recovered all 47 with identical packet bytes and 40 more. Neither arm increased the earlier 728 complete groups. [Nine-capture RF report](transfer/README.md) · [March control and native outcomes](native-transfer/README.md)

## Receiver timing

The DRM A/B reference carriers are at 750, 2250 and 3000 Hz. A common tuning error moves all three by the same number of hertz. A clock-scale change stretches their spacing proportionally. The separate guard estimates come from repeated received samples in the OFDM cyclic prefix. All four captures identified mode B in every eight-second guard survey window. On the nominal 12 kHz clock its useful portion lasts 256 samples and its guard lasts 64. Propagation and recording discontinuities can affect either estimate. The measured sign is positive when carrier spacings appear too wide on the file clock. [Frequency-pilot tables](../../../../work/dec01-iq/dream-offline/src/dream/src/tables/TableCarMap.cpp) · [OFDM mode sizes](../../../../work/dec01-iq/dream-offline/src/dream/src/tables/TableDRMGlobal.h)

In the Dream build used here, the frequency-pilot sampling-rate tracker is explicitly disabled. The active timing tracker measures movement of the channel impulse-response peak, uses four seconds for acquisition and 30 seconds of history for tracking, and updates the resampler. A measurable clock-scale change therefore need not add received packet bytes. [Build switch](../../../../work/dec01-iq/dream-offline/src/dream/src/GlobalDefinitions.h) · [Active tracking code](../../../../work/dec01-iq/dream-offline/src/dream/src/sync/TimeSyncTrack.cpp) · [Tracking constants](../../../../work/dec01-iq/dream-offline/src/dream/src/sync/TimeSyncTrack.h)

The authored OFDM controls independently varied data, noise, common tuning and clock scale. Injected ±60 ppm produced early wide-pair estimates of +60.14 and −60.26 ppm. Both matched the guard measurements. The wider check reproduced ±400 ppm. Both studies rejected zero-rate/common-offset and single-shifted-pilot controls. [Initial controls](controls.json) · [Wider-range controls](wide/controls.json)

From the repository root, run the source measurements in order. The procedure reads the existing original IQ files and their native listening receipts and writes compact measurements.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/receiver-control/fade-recovery/sample-clock
python -B "$study/measure.py" controls
python -B "$study/measure.py" broadcast
python -B "$study/wide/measure_wide.py" controls
python -B "$study/wide/measure_wide.py" broadcast
TMPDIR=/dev/shm python -B "$study/wide/native.py"
TMPDIR=/dev/shm python -B "$study/wide/restore.py"
```
