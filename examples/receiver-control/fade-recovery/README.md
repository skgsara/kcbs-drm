# Additional CRC-checked reception from one IQ recording

The listening and receiver commands accept `--recover-fades`. It includes ordinary reacquisition and measures the common frequency error of three DRM reference pilots in that same IQ. Two extra complete Dream passes use the frequency-centered IQ when enough independent pilot measurements agree. The new receiver recovered **281 additional 20 ms slots** with all 22 directly carried octets on the original November 15 3205 kHz recording, **75** on `6140you.wav` and **119** on the separate November 28 Edogawa recording. The acquisition date of `6140you.wav` is unknown. Each result comes from a single recording. [Registered experiment](protocol.md) · [Portable correction selection](rotation-controls.md)

| Source | Accepted native packets, ordinary → corrected union | Complete CRC-valid units | Complete groups | Slots with 22 direct octets | Additional supported estimate | Longest uninterrupted estimate |
|---|---:|---:|---:|---:|---:|---:|
| Original 3205 kHz, 199.89 s | 1,619 → 1,675 | 399 → 413 | 125 → 129 | 8,087 → 8,368 | 5.62 s | 32.40 → 38.40 s |
| Original 6140 kHz, 316.53 s | 1,890 → 1,904 | 461 → 465 | 133 → 134 | 9,437 → 9,512 | 1.50 s | 11.40 → 11.40 s |
| Edogawa 6140 kHz, 180 s | 1,291 → 1,315 | 312 → 317 | 92 → 93 | 6,438 → 6,557 | 2.38 s | 42.60 → 42.60 s |

Each extra packet passed its native 182-byte wire CRC and had a witnessed counter, phase and position. The receiver separately checked every complete 716-byte unit. All existing packets, units, groups and directly received octets were retained byte-for-byte. The additional estimation time counts supported slots and omits gaps. None of these receptions furnished a complete EVS word or verified programme text. [Wire, coordinate, receiver and waveform checks](integrated.json)

The extra reception supplied 268, 62 and 110 additional frames with directly observed acoustic fields in the same source order, including 110, 53 and 88 frames with direct superhighband parameters. At 3205 it also extended the calibrated TCX relative-level estimate to 2,969 frames from 2,850. The two 6140 estimates remained at 4 and 388 such frames. These level values describe relative dynamics within runs of received TCX frames.

The centered member and Edogawa recordings agreed on **142,928 overlapping directly received octets**, up from 139,408. They independently corroborated 159 more complete 22-octet words, bringing their shared total to 6,478. The member receiver had previously lacked 40 of these and Edogawa 119. All 154 newly shared words measurable after displacing one recording by 20 ms differed when displaced. [Registered peer comparison](independent-pilots.md) · [Word coordinates and independent IQ hashes](peer-centered.json)

On the two full-length 3205 kHz recordings, pilot centering restored 44 and 745 further supported words. The strongest bracketed gap contained 60 consecutive newly received words. A separate attempt to target the remaining gaps with two additional short acquisitions added no words to either long recording. It did recover seven complete units across two shorter recordings. [Listen to the restored 1.20 seconds with context](nov27-restored-gap.flac) · [Full-length native CRC checks](long-results.md) · [Targeted restart results on five inputs](targeted/README.md)

## Measurement and controls

In each 2 s Hann window the receiver searches within 35 Hz of the +750, +2250 and +3000 Hz DRM frequency references. A pilot peak must exceed its local power median by 10 dB. At least two offsets must agree within 0.75 Hz. The median of the accepted common offsets across the recording supplies one constant rotation. At least five windows and 25% of the complete windows must qualify. Qualification was 43/99, 158/158 and 90/90 respectively, with input offsets −9.8495, −17.3686 and −15.2630 Hz. Derotation preserves the original centered IQ sample count, rate and sample-zero origin. Native Wiener/1 and linear-time/2 are the only extra demodulations. Of the 56 new 3205 packets, 11 were witnessed only by Wiener, 33 only by linear-time and 12 by both. On the original 6140 those counts were 2, 7 and 5. On Edogawa Wiener witnessed all 24 and linear-time also witnessed three.

We separately tested a locally smoothed, time-varying correction and a 4.5-times-median impulse limiter. The local correction produced some new units on all three recordings, but every packet it added on the original two WAVs was already in the constant-correction union. On Edogawa, combining both trajectories reached 1,324 packets, 319 units and 94 groups. The prespecified two-source criterion for the extra time-varying passes was missed. The impulse limiter altered zero samples in both original recordings; at Edogawa it limited 0.3903% of samples, adding two packets and zero complete units. [Research arms and native hashes](research.json)

Each candidate correction pass must independently identify the A00002 data service. If adding the new traces creates a conflicting assigned unit or a failed cross-pass unit CRC, the receiver quarantines that addition and publishes the ordinary reacquisition result. It records the outcome, correction in Hz, sample extent, corrected-IQ digest and individual native observations in `radio/report.json` under `diversity.fade_recovery`. Both opt-in and ordinary listening deliveries retain the physical MSC witnesses and keep the assembled-text receipt bound to the final packet ledger. The original external IQ and the transform needed to recreate a disposable centered channel are identified in the corresponding RF manifests.

The ordinary unflagged 30 s November 27 listener reproduced both signed WAVs and all 264 native packet witnesses. The 10 s silent-IQ control produced no output audio. A separate clear-service RF fixture with the switch supplied all 600 original verified words and identical clear decoded WAVs from 308 native packet witnesses, without mixing any KCBS fade observations. [Default, silence and foreign-service results](delivery-evidence.json)

## Reproduction

The normal command takes the IQ and a new output directory. Supply the supported model dependencies and finite-input Dream as for the standard listener. The receiver-only invocation uses `scripts/receive_drm_iq.py` with the same arguments.

```sh
python -B scripts/listen_kcbs_iq.py recording.wav output-directory --recover-fades
```

The independent research replay uses the three original IQ paths in the named ordinary-receiver reports. The bundled Edogawa input is the complete 180 s FLAC, SHA-256 `e04f6ff1cd41eb3cfe84046f04de425ee129268494667ce4e76246365445f9df`. The comparison requires the earlier standard re-acquisitions under `work/dec02-spectrum/receiver/{3205,6140}-transition` and `work/dec02-spectrum/edogawa-6140/receiver`, with physical MSC and FAC traces. Start with a fresh `work/dec02-spectrum/fade-recovery` for the following commands.

```sh
study=examples/receiver-control/fade-recovery
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/run.py" first --methods tracked limited constant
python -B "$study/run.py" repeat --methods tracked constant
python -B "$study/run.py" confirmation --methods constant --sources 3205 6140
python -B "$study/combine.py" repeat 3205 6140 edogawa
python -B "$study/research.py"
python -B "$study/listen.py" --nominal nominal 3205 6140 edogawa
python -B "$study/listen.py" delivered 3205 6140 edogawa
python -B "$study/verify.py"
```

On the full 22:48 member and 29:43 November 27 IQ recordings, pilot centering added 44 and 745 supported words respectively. The member's 656 transform-only groups matched the earlier ledger byte for byte. A 5.20-second excerpt on November 27 includes a complete previously silent group. [Full recordings, packet audit and excerpt](long-results.md)

An independent survey tested whether stable I/Q imbalance caused a mirror of the DRM pilots. None of 20 real recordings qualified for correction. The original 6140 kHz recording did detect a 20% injected image, while 16 real inputs lacked sufficient pilot observations for the full test. [Image measurements and planted controls](iq-image/README.md)
