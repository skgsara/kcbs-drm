# Recovering narrow-line-obscured programme packets from one IQ

Use the normal listening command with the following option. It includes pilot centering, diversity and fine reacquisition. When the IQ contains a persistent carrier away from the DRM subcarrier grid, the receiver subtracts the measured line and tries two additional reception passes. Only independently identified KCBS A00002 data passes enter the CRC-checked union. A conflict in a filtered trace discards that addition and retains previously accepted fade-recovery evidence.

```sh
python scripts/listen_kcbs_iq.py recording.wav work/listen-lines --recover-narrow-lines
```

| Broadcast input | Fully received 22-octet words, prior → new | Supported duration | New packets / units / groups | Checked wire witnesses |
| --- | ---: | ---: | ---: | ---: |
| November 27, 12:09 UTC 3205 kHz | 4,387 → 4,478 | 89.56 s | 18 / 6 / 3 | 6,012 |
| Original November 15, 3205 kHz | 8,368 → 8,376 | 167.52 s | 2 / 0 / 0 | 13,597 |
| Original 6140 kHz | 9,512 → 9,512 | 190.24 s | 0 / 0 / 0 | 12,461 |

Each restored word carries the 22 octets that were directly observed. The receiver verified zero complete 33-octet EVS words on these inputs. All six full listening WAVs passed the signed headroom check and preserved every missing word as digital silence. The 6140 kHz attachment had no qualifying line. Both of its complete WAVs reproduced the previous pilot-centered command byte for byte. Native transport, all individual packet payloads and their recorded witness paths were independently checked. [Coverage, hashes and comparisons](replays.json) · [Verifier](verify.py)

On the November 27 input, a single 3,097.5 Hz line qualified. The additional 91 complete direct words include 40 in group **43,872,481**, which previously had only its first 20 words. The 1.2 s signed excerpt contains 0.8 s of newly supported programme estimate. [Listen to the restored group](nov27-120909-group-43872481.flac) · [Independent transport survey on 17 real IQ files](../transfer/README.md)

A second process staged 115 runtime files, the fixed acoustic graph, finite-input Dream and its private libraries in a fresh directory with a single IQ WAV. Opening the original checkout was denied. The command produced the same entire speech and music PCM files and 4,478-word projection as the normal delivery. The extra RF operations and the matching spectral lines are recorded under `radio/report.json` → `diversity` → `fade_recovery` → `narrow_lines`. [Isolated replay](clean.json) · [Repeat the isolation test](isolate.py)

The full 22:48.29 member IQ supplied 67,224 words (1,344.48 seconds), including seven restored words in group 43,908,550. Its 122,300 wire witnesses and both full signed WAVs were verified. [Member reproduction and 12-second listening excerpt](member/README.md)

On the bundled three-minute Edogawa IQ, the same command recovered 131.14 seconds. The Edogawa and member recordings overlap for 129.56 seconds of fully received words. Every shared packet and all 142,928 shared native octets agreed. The real broadcast replay was also checked alongside all 532 tests in the Python scripts suite, including the stock EVS and long-IQ tests. [Independent receiver comparison and stereo excerpt](peer/README.md)

On the original November 15 IQ, two additional CRC packets supplied eight previously missing TCX20 words. In this stereo comparison the left channel is the earlier ordinary fade recovery and the right is the new narrow-line recovery of the same IQ. Listen at 2.00–2.10 s and 2.34–2.40 s. Both channels reproduce their respective signed music samples at the same gain and native times. [Original 3205 kHz comparison](original-3205-restored.flac) · [Coordinates and hashes](original-3205-restored.json)
