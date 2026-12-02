# The same broadcast on two independent IQ recordings

The bundled three-minute Edogawa 6140 kHz IQ produced **131.14 seconds** of supported estimates. The command read all 8,640,000 complex sample pairs, found KCBS service A00002, checked 8,487 packet observations and recovered 6,557 complete 22-octet words. Pilot centering recovered the same four transport archives as the preceding centered run. No narrow line qualified. Both 32 kHz WAVs preserved 1,461,120 missing samples as silence. [Bundled IQ](../../../../../nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac) · [Receiver and output hashes](results.json)

```sh
python scripts/listen_kcbs_iq.py \
    examples/nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac \
    work/dec02-spectrum/narrow-runtime/edogawa --recover-narrow-lines
```

The separately decoded 3205 kHz member recording and Edogawa agree on **all 142,928 directly received octets** at shared positions, including the partial words. They agree on all 1,300 shared packets, 311 complete data units and 89 complete groups. The 6,478 fully supported shared words amount to **129.56 seconds** across reception gaps. Both radios recovered zero verified complete 33-octet EVS words. Each also independently reproduced all the data units in its own previously published archive. [Member run](../member/README.md) · [Original comparison protocol](../../../../long-broadcast/peer-protocol.md)

| Signed waveform comparison | Duration | Speech correlation | Music correlation |
| --- | ---: | ---: | ---: |
| Every shared complete word | 129.56 s | 0.8553 | 0.5340 |
| At least one shared second either side | 79.40 s | 0.8508 | 0.5602 |
| Same times on the displacement-test subset | 62.02 s | 0.8444 | 0.5681 |
| Same subset with Edogawa displaced five seconds | 62.02 s | −0.0013 | 0.0039 |

Three of the 6,478 simultaneous music words had identical signed PCM, including three in the one-second interior. Zero of the 3,101 words on the displacement-test subset were identical. Speech had zero whole-word signed matches throughout. Under the earlier pair of renderers, all 2,487,680 music samples on the earlier 77.74-second interior were identical. The current renderer's music remains correlated at the correct time, with substantially lower signed reproducibility across independent reception histories. [Earlier profiles and results](../../../../long-broadcast/README.md)

**What changes the sound.** On the fixed 62.02-second subset, the two music WAVs' RMS levels differ by 0.11%. Signed spectral agreement was 0.452 at 50–450 Hz, 0.9988 at 450–4,000 Hz and 0.9998 at 4–12 kHz. Low-band magnitude agreement was 0.936. All 3,101 shared words had different uninterrupted-run starting coordinates on the two radios. For words one to two, two to five, five to ten and at least ten seconds from the nearest run boundary on either radio, signed music correlations were 0.521, 0.260, 0.644 and 0.976, respectively. The speech files used recorded gains of 0.58046 and 0.96098. Matching these levels in evaluation reduced relative waveform RMS error from 0.964 to 0.556 and left correlation at 0.8444. [Measurements](results.json) · [Diagnostic implementation](disagreement.py)

The longest shared uninterrupted run spans **42.60 seconds**, including 40.60 seconds with at least one shared second on either side. Eight seconds from its center were selected using only the native coordinates. In the signed stereo music excerpt, the left channel is the unaltered member output and the right channel is the unaltered Edogawa output. Their signed music correlation is 0.9754. Re-rendering those same eight seconds independently with identical start and end coordinates produced all 256,000 samples identically on the two radios. Those reset renditions correlated 0.748 and 0.619 with their respective whole-file segments. This directly measures sensitivity to supplied rendering context. [Listen to the two radios](common-8s.flac)

With both complete single-input deliveries present, run `python -B examples/receiver-control/fade-recovery/narrow-lines/listener/peer/check_peer.py` from the repository root. The verifier rechecks the native wire CRCs, rebuilds the carried octets, validates both signed timelines and runs the earlier comparison's interior and displacement rules. [Verifier](check_peer.py)
