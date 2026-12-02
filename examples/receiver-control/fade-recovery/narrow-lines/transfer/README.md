# Narrow-line subtraction on 16 more 3205 kHz receiver sessions

A fixed narrow-carrier subtraction recovered **40 additional CRC-valid packets, 13 complete data units, seven complete groups and 204 more 20 ms slots with all 22 carried EVS octets** across three recordings. Each gain survived comparison against the comprehensive fade-recovery receiver on the identical input. All previously received packet, unit, group and carried-octet bytes agreed at their transmitter coordinates. The 13 units came from Daegu on March 16 and two separate November 27 recordings. These three recordings satisfy the predeclared two-recording criterion even without the [earlier member recording](../README.md). A carried slot still lacks 11 octets of a 33-octet EVS word. The experiment verified zero complete EVS words and did not test programme intelligibility. [Protocol](protocol.md) · [Full recording and wire-witness receipts](results.json)

Seventeen physical files represent sixteen acquisition sessions. The two November 28 13:00 Yokohama files are disjoint parts of one session. They were processed separately across their physical recording gap. Eleven files qualified for pilot centering, five had adequate pilots but no qualifying off-grid line, and six qualified for subtraction and produced service A00002 native packets in both comparison arms. Six other files had insufficient pilot evidence. The simultaneous JL1EDU and 7L4IOU recordings at group 43,900,392 share an air interval, with separate receivers and IQ. Earlier recordings, aliases and authored signals were excluded under the [source selection](protocol.md). [Paths, original URLs and expected SHA-256 digests](sources.json)

## What each demodulation added

Each entry gives additional **packets / complete data units / complete groups / slots with all 22 carried octets**. The first comparison starts with two pilot-centered native passes. The second starts with the complete existing receiver and includes all its accepted short reacquisitions. The protocol required that second comparison for each centered pair that gained a complete unit.

| Recording | Removed line frequencies in Hz | Added beyond two centered passes | Added beyond complete receiver |
| --- | --- | ---: | ---: |
| March 16 Daegu 19:53:42 UTC | 1552.5, 2025, 617.375 | 28 / 10 / 5 / 144 | 14 / 5 / 3 / 73 |
| November 27 12:09:09 UTC | 3097.5 | 19 / 7 / 3 / 97 | 18 / 6 / 3 / 91 |
| November 27 12:11:22 UTC | 1597.5 | 39 / 10 / 4 / 197 | 8 / 2 / 1 / 40 |
| November 27 7L4IOU, group 43,900,392 | 3660, 1597.375, −3647.375, −3744.875 | 1 / 1 / 1 / 6 | 0 / 0 / 0 / 0 |
| November 27 JL1EDU, group 43,897,717 | 1597.625, 3097.625 | 0 / 0 / 0 / 0 | No additional unit to test |
| November 27 06:17:22 UTC, 3205 kHz channel | 3097.375, 667.5, −3745, 1602.5 | 0 / 0 / 0 / 0 | No additional unit to test |

The March result advanced the comprehensive receiver from 8,894 to 8,908 packets, 2,211 to 2,216 units and 725 to 728 groups. At 12:09:09 the corresponding counts rose from 883 to 901, 202 to 208 and 51 to 54. At 12:11:22 they rose from 1,302 to 1,310, 309 to 311 and 86 to 87. These three unions gained 1,558, 1,962 and 880 individually received octets respectively. The 7L4IOU control retained 152 packets, 37 units and 11 groups against the complete receiver. Each added packet has a wire witness and physical CRC. The 06:17 filtered WAV clipped 152 I/Q components. The other five filtered WAVs and all eleven centered WAVs had zero clipped components. [Per-input results](results.json)

The five line-free files were Daegu 19:49:43 and 19:51:14, November 27 12:15:02, November 28 Yokohama 12:28 dual-IQ and the first Yokohama 13:00 segment. The six pilot abstentions were November 27 13:58:03, the undated 12 kHz CF32, 7L4IOU group 43,903,388, JL1EDU group 43,900,392, the four-frequency Yokohama capture and the second Yokohama 13:00 segment. The bounded-memory DSP replay reproduced all eleven whole-file line surveys and all six filtered WAVs byte for byte. [Independent bounded-memory replay](runtime_replay.py) · [Replay hashes](runtime-replay.json)

## Reproduce

Use the project Python environment, a built native Dream receiver and the independent EVS binary described in the [parent study](../README.md). The comprehensive comparison used the receiver at baseline commit `4d2dc1e`, with script SHA-256 `ad8ff6f2281f5f505afc9d8a0356da82fcc2d5c089d00f531b4b21c1feafb2be`. Preserve that receiver baseline when reproducing historical counts. Resolve repository recordings at the paths in the source manifest and place release originals and the two data-branch originals under `work/dec02-spectrum/fade-recovery/narrow-lines/transfer/inputs/` with their manifest names. The survey checks the input and protocol hashes before use. The results receipt also records the detector and filter code hashes. Run from the repository root. [Source manifest](sources.json) · [Research demodulation](transfer.py) · [Independent receiver and packet comparisons](verify.py)

```sh
study=examples/receiver-control/fade-recovery/narrow-lines/transfer
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/transfer.py" list
python -B "$study/transfer.py" survey
python -B "$study/transfer.py" test
python -B "$study/verify.py"
python -B "$study/transfer.py" summary
python -B "$study/runtime_replay.py"
```
