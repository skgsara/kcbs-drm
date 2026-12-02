# The bundled listening command on the Edogawa IQ

The command in the repository's quick start read all 8,640,000 complex samples of the bundled 6140 kHz recording. Its 6,557 complete observations of 22 native octets supported **131.14 seconds** on a 176.80-second listening timeline. All 1,461,120 speech samples in reception gaps were silent.

```sh
python scripts/listen_kcbs_iq.py \
  examples/nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac \
  work/listen-edogawa --recover-narrow-lines --bundled-pitch --station-speech --stable-music
```

The packet, data-unit, group and directly received octet archives matched the earlier reception byte for byte. Applying the fixed station model separately to the earlier pitch waveform and its own native fields reproduced all **5,657,600 signed speech samples**. The speech peak magnitude was 16,246. The stable music WAV also reproduced the independent earlier result. The receiver verified zero complete 33-octet EVS words. [Complete WAV and model hashes](results.json) · [Verification script](verify.py) · [Earlier Edogawa reception and independent music render](../README.md)

## Comparison with the complete member recording

Applying the station speech stage to the [complete verified 3205 kHz member playback](../member-complete/README.md) produced the same 43,712,000 signed samples with processing blocks of 256 and 191 words. The peak was 13,394. All 688,640 samples in reception gaps were silent. The complete listening file is `work/original-iq-listening/member-3205-station-speech.flac`. Decoding that FLAC reproduced the entire signed waveform. The member's station treatment used the saved native packets and the full pitch WAV from its verified IQ run. [Complete hashes and clock comparisons](full-peer.json)

| Same broadcast on both radios | Shared time | Pitch speech | Station speech |
| --- | ---: | ---: | ---: |
| All overlapping complete words | 129.56 s | .84845 | .83757 |
| At least one second of common context on each side | 79.40 s | .83884 | .83466 |
| Fixed subset with a displacement control | 62.02 s | .83132 | .82875 |
| Same subset with Edogawa five seconds later | 62.02 s | −.00284 | −.00647 |

The columns give signed waveform correlation between receivers. On these windows the station filter slightly reduced agreement. The speech intelligibility tests used a different transmission and an independent analogue reference. [Before the station correction](../speech/README.md) · [Speech quality against AM](../../../../../../../dec01/direct-acoustics/voiced-pitch/broadcast-prosody/quality-windows/station/README.md) · [Reproduction](full_peer.py)
