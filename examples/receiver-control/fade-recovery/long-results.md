# Full-length 3205 kHz broadcasts

Pilot centering added 0.88 seconds of supported playback on the 22-minute member IQ and 14.90 seconds on the separate 29-minute November 27 IQ. One run of the normal listener consumed each complete recording. The test compared each run to the earlier reacquired reception of the same file. [Protocol](long-protocol.md) · [Earlier reception](../long-broadcast/README.md) · [Member handoff](https://github.com/skgsara/kcbs-drm/issues/4)

| Recording | Complete CRC-valid units | Complete 60-word groups | Words with all 22 carried octets | Supported time | Longest continuous run |
| --- | ---: | ---: | ---: | ---: | ---: |
| Member, November 28, 22:48.29 | 3,353 → 3,356 | 1,110 → 1,112 | 67,173 → 67,217 | 1,344.34 s | 312.06 s |
| November 27, 29:43.38 | 3,487 → 3,526 | 1,055 → 1,070 | 71,886 → 72,631 | 1,452.62 s | 93.76 → 97.38 s |

The member estimate covers 98.25% of the original IQ duration, with 21.66 seconds of digital silence between its received words. The November 27 estimate covers 81.45%, with 324.98 seconds of digital silence between received words. The tracks use the same native word clock. [Member speech](../../../work/dec02-spectrum/programme-listening/member-centered/speech-001.wav) · [Member music](../../../work/dec02-spectrum/programme-listening/member-centered/music-001.wav) · [November 27 speech](../../../work/dec02-spectrum/programme-listening/nov27-centered/speech-001.wav) · [November 27 music](../../../work/dec02-spectrum/programme-listening/nov27-centered/music-001.wav)

Three DRM pilots measured a median common offset of −8.7304 Hz in 322 of 684 two-second windows on the member IQ. On November 27 the offset was −8.3662 Hz in 371 of 891 windows. Replaying each correction from the original IQ reproduced the temporary demodulator input byte for byte. IQ rotation saturated 512 components in the member channel and zero on November 27. Both centered passes independently identified the A00002 service in both recordings. Each recording yielded zero complete EVS words. Playback uses the directly carried octets to estimate speech and music. All four signed WAVs had zero samples at either PCM limit. [Coverage, RF and waveform hashes](long-results.json)

### Member group comparison

The two newly complete member groups, counters 43908116 and 43908298, each contain 60 directly signalled ACELP words. The 656 complete transform-only groups comprise 202 all-TCX20, 374 mixed TCX20/HQ and 80 all-HQ. Their row-by-row ledger records the native counter, class, hash of the 1,320 directly carried octets and location in the music estimate. The two CSVs are byte-for-byte identical, including all listening offsets. Issue 4 reports recovery of 252 of 284 selected music groups. The correspondence between that selection and the counters in the ledger is unknown. [Centered group ledger](member-transform-groups.csv) · [Previous group ledger](../programme-listening/member-transform-groups.csv) · [Exact hashes](member-groups.json)

The separate November 27 run gained 15 complete groups, including ten containing ACELP, three mixed TCX20/HQ, one all-TCX20 and one all-HQ. Its transform-only total increased from 493 to 498.

The member run increased accepted packets from 13,436 to 13,445 across 95,738 native wire witnesses. The November 27 run increased packets from 14,412 to 14,560 across 90,609 witnesses. Every earlier accepted packet, complete data unit, group and directly received octet retained its value at the same native coordinates. All 157 additional packets had previously accepted coordinates on both sides in a contributing MSC trace. [Native comparisons](long-results.json)

These four primary and combined literal-text certificates originally bound the packet ledgers at their staging paths. We archived each staging ledger and certificate, checked that relocation preserved every wire path suffix and row index, and rebuilt the certificates from the delivered FAC and MSC data. Only the ledger digest changed in each certificate. The member primary and combined text readers checked 3,336 and 3,356 complete units. The November 27 readers checked 3,008 and 3,526. All returned zero text records. [Staging originals](../../../work/dec02-spectrum/programme-listening/pre-delivery-certificates/) · [Text evidence reader](long_text.py) · [Audit code](long_check.py)

### Hear a restored gap

The longest added interval bracketed by two seconds of previously received audio on each side spans all 60 ACELP words at counter 43876632. At MSC rows 2264–2266, the centered Wiener pass supplied all twelve previously missing packets across the three phases. Their 1,320 directly carried audio octets support 1.20 seconds of the music estimate. In the 5.20-second excerpt, listen from 2.00 to 3.20 seconds. The previous WAV contained digital silence throughout that span. The new one contains 38,159 nonzero samples out of 38,400. The FLAC reproduces the delivered WAV sample for sample. [Play the restored interval with context](nov27-restored-gap.flac) · [Native packet witnesses and signed samples](long-gap.json) · [Selection protocol](long-gap-protocol.md)

### Reproduction

Run from the repository root with the installed listener dependencies. Set `out` to a directory containing the ordinary `nov27-long` listening delivery for the gap comparison. The native audit also uses the ordinary receiver directories for both IQ sources under `work/dec02-spectrum`. Each `listen_kcbs_iq.py` invocation takes its named IQ as its sole programme input. [Listener setup](../programme-listening/README.md)

```sh
out=work/dec02-spectrum/programme-listening
study=examples/receiver-control/fade-recovery
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B scripts/listen_kcbs_iq.py work/dec02-spectrum/nov28-3205-long/3205.wav "$out/member-centered" --recover-fades --contextual-speech --prior-music
python -B scripts/listen_kcbs_iq.py work/dec02-spectrum/long-broadcast/3205.wav "$out/nov27-centered" --recover-fades --contextual-speech --prior-music
python -B "$study/long_check.py" "$out" "$study"
python -B "$study/long_gap.py" "$out" "$study"
```
