# Single-IQ playback across two full 3205 kHz broadcasts

The receiver wrote 22 minutes 23.46 seconds of estimated programme audio from the member's 22:48.29 recording and 23 minutes 57.72 seconds from the separate 29:43.38 November 27 capture. Each command consumed its complete IQ file, identified service `A00002`, and produced both speech and music estimates. The second waveform is a different rendering of the same directly observed slots. An independent audit checked the received packet CRCs, counter assignments, original data units, output coordinates, WAV digests and every silent sample in the reception gaps. Both captures yielded zero verified complete EVS words. [Protocol](protocol.md) · [Full-output and packet receipts](receptions.json)

| 3205 kHz capture | Primary → combined groups | Combined packets | Complete data units | Slots with all 22 direct octets | Estimated audio / capture | Silence inside WAV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Nov 27 13:17:09 UTC | 853 → 1,055 | 14,412 | 3,487 | 71,886 | 1,437.72 s / 1,783.38 s (80.6%) | 339.88 s |
| Nov 28 member recording | 1,103 → 1,110 | 13,436 | 3,353 | 67,173 | 1,343.46 s / 1,368.29 s (98.2%) | 22.54 s |

Each output occupies its received native clock from the first to the last eligible slot. Time outside that span accounts for the remaining difference between file duration and the sum of estimated audio and gaps. The CRC check found 64,909 native packet witnesses on November 27 and 68,982 on November 28, including repeated observations by independent receive passes.

## Comparison with issue 4

PWxDev reported 252 recovered groups from 284 selected music groups on a 22.5-minute capture. The November 28 member file has similar duration and frequency. Its nominal start is about 23:58 UTC on November 27 on the independently timestamped Edogawa receiver clock. Its earlier archived reception has 3,335 complete data units. This run independently recovered all 3,335 byte-for-byte and 18 more from the same file. The handoff does not identify a source digest, selection ledger or per-slot output for its 252 groups. [Issue 4](https://github.com/skgsara/kcbs-drm/issues/4) · [Original member recording analysis](../../nov28/member-3205-20min/README.md)

| Combined reception | All TCX20 | Mixed TCX20 + HQ | All HQ | All transform modes | Groups including ACELP |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nov 27 | 70 | 361 | 62 | 493 | 562 |
| Nov 28 | 202 | 374 | 80 | 656 | 454 |

Classification used all 60 received EVS signaling octets of each complete group. All 129,900 classified headers signaled superwideband. The November 28 primary pass alone contained 653 transform-only groups. Neither its primary nor its expanded count equals the contributor's denominator. A separate selection on the same IQ remains possible. A transform-only header class identifies the EVS core and does not supply its missing audio octets or a song label.

## Independent reception on 6140 kHz

A third single-file receiver processed the original 180-second IQ FLAC from Edogawa. Its 6140 kHz reception overlaps the member recording on 304 complete data units and 6,319 full direct projections, or 126.38 seconds. Every common unit and all 22 carried octets of every shared projection agreed. The earlier Edogawa archive contained 292 complete units. This run received every one byte-for-byte plus 20 more. [Comparison protocol](peer-protocol.md) · [Complete comparisons](peer.json) · [Peer IQ and original analysis](../../nov27/validation/swb-gsc/README.md)

With one second of uninterrupted joint coverage on either side, the independently rendered music estimates were **identical on all 2,487,680 signed PCM samples** (77.74 s). Corresponding speech estimates correlated at **0.8563** and differed in at least one PCM sample in every word. Shifting one receiver by five seconds brought the correlations to 0.0022 and 0.0013. This establishes cross-frequency repeatability of the estimates. Programme intelligibility requires a separate acoustic or listening comparison.

The same independent Edogawa IQ also produced both the calibrated speech estimate and the seven-donor music estimate in a single command. It supplied 6,438 usable words (128.76 seconds) across 92 complete groups and 312 complete data units; 48.04 seconds of reception gaps inside the output were digital silence. The repeated reception reproduced the entire packet, unit, group and direct-field archives and the standard speech waveform byte for byte. The separate adjacent-frequency survey found no qualified AM reference within either recording’s RF bandwidth. [Combined-command receipt](bundled-example.json) · [Adjacent AM survey](adjacent/README.md)

## Reproduction

Download the two original PCM16 stereo WAVs from the public November 28 sample release. Place them as `3205.wav` in the two directories below. The independent Edogawa IQ FLAC is available in the repository. Supply the project's finite-input Dream binary if it is outside the receiver's normal discovery path. Run each command with a fresh output directory. The audit verifies each input against its published digest. [Public source recordings](https://github.com/skgsara/kcbs-drm/releases/tag/samples-2026-11-28)

```sh
base=work/dec02-spectrum
release=https://github.com/skgsara/kcbs-drm/releases/download/samples-2026-11-28
mkdir -p "$base/long-broadcast" "$base/nov28-3205-long" "$base/edogawa-6140"
curl -fL "$release/30min-2026-11-27T13_17_09Z_3205.00_iq.wav" -o "$base/long-broadcast/3205.wav"
curl -fL "$release/IQ-3205khz-20261128.wav" -o "$base/nov28-3205-long/3205.wav"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for input in long-broadcast nov28-3205-long; do
    python -B scripts/receive_drm_iq.py "$base/$input/3205.wav" "$base/$input/receiver" --reacquire --waveform-speech --estimate-music
done
python -B scripts/receive_drm_iq.py examples/nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac "$base/edogawa-6140/receiver" --reacquire --waveform-speech --estimate-music
study=examples/receiver-control/long-broadcast
python -B "$study/verify.py" --out "$base/long-broadcast/receptions.json"
python -B "$study/peer.py" "$base/long-broadcast/peer.json"
python -B scripts/receive_drm_iq.py examples/nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac "$base/edogawa-6140/refined" --reacquire --waveform-speech --refine-music
python -B "$study/bundled_example.py" "$base/long-broadcast/bundled-example.json"
cmp "$base/long-broadcast/bundled-example.json" "$study/bundled-example.json"
cmp "$base/long-broadcast/receptions.json" "$study/receptions.json"
cmp "$base/long-broadcast/peer.json" "$study/peer.json"
```
