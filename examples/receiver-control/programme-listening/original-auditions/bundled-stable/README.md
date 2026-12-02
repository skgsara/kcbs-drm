# The original IQ attachments with bundled speech and stable music

The normal receiver accepts both options together. Run it separately on each original stereo IQ WAV. Each command uses that recording as its only signal input and delivers separate signed `speech-001.wav` and `music-001.wav` files on the native clock.

```sh
python scripts/listen_kcbs_iq.py work/captures/web888.web-sdr.net_2026-11-15T10_58_00Z_3205.00_iq.wav work/listen-original-3205 --recover-narrow-lines --bundled-pitch --stable-music
python scripts/listen_kcbs_iq.py work/captures/6140you.wav work/listen-original-6140 --recover-narrow-lines --bundled-pitch --stable-music
```

**The two original user attachments supplied 167.52 and 190.24 seconds of fully received 22-octet words, respectively.** Every such word had signed speech and music estimates on the original native clock. All reception gaps remained exactly silent. Both receipts report zero complete 33-octet EVS words. These listening excerpts contain estimates of broadcast audio. Intelligible speech and the exact programme waveform remain unverified on both originals. [3205 kHz result](3205.json) · [6140 kHz result](6140.json)

| Original input | Native timeline | Fully received words | Supported audio | Received ranges | Gap samples per WAV | Signed audition |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 3205 kHz | 196.80 s | 8,376 | 167.52 s | 26 | 936,960 | [Music, 45.00–57.00 s](3205-music.flac) |
| 6140 kHz | 313.60 s | 9,512 | 190.24 s | 63 | 3,947,520 | [Speech, 83.94–92.80 s](6140-speech.flac) |

On 3205 kHz the bundled speech stage applied observed pitch on 1,568 words, with a whole-file gain of 0.531955. On 6140 kHz it applied pitch on 4,017 words, with a gain of 0.520269. Both final speech peaks were 31,456. The released inputs to that final stage recorded 763 and 609 saturation events respectively. Final music peaks were 7,578 and 4,655. All four delivered WAVs had zero rail samples. The listening excerpts preserve the signed samples at the originally registered coordinates. [Original audition clocks](../excerpts.json)

| Full WAV | SHA-256 |
| --- | --- |
| 3205 speech | `b50b404a0a87280b1ffc1a42d87d27b57f19a13a20051c681eef0582a20b6cd9` |
| 3205 music | `d1dc538a8c9d19102525f18e088dec759f2b5327e20ea756e2b96e2b08591b61` |
| 6140 speech | `8118e837b557f4bf5534960f1ca9d0d157a9b9b5813f2352dbe1e56692e010a8` |
| 6140 music | `4fc6c034dfe4d7e3452203bf8d88cbe324ee64c5740b330e1abd9ce810f1696a` |

## Native evidence

| Input | Accepted packets / units / groups in diversity union | CRC wire observations | Contributing MSC files | Complete EVS words |
| --- | ---: | ---: | ---: | ---: |
| 3205 kHz | 1,677 / 413 / 129 | 13,597 | 15 | 0 |
| 6140 kHz | 1,904 / 465 / 134 | 12,461 | 17 | 0 |

Four narrow lines qualified for subtraction in the 3205 kHz recording. The 6140 kHz recording had no qualifying line. For both inputs, the packet, unit, group and projection archives reproduced the previous narrow-line reception byte for byte. Each delivery's native text reader reproduced its own path-bound witness certificate. The 413 and 465 complete units in the respective final unions produced zero literal text records.

The replay checks each accepted packet against every reported 182-byte MSC wire witness, including CRC, service identity, original row number and counter/phase assignment. It reassembles units and groups and projects all directly received octets onto their 20 ms native word coordinates. It also re-reads the assembled-text certificate with the public packet reader. Both the primary demodulator and the combined diversity ledger are checked. The temporary and retained deliveries have different absolute paths, so each certificate must authenticate its own ledger. A second digest establishes equality after replacing only the delivery root. The receipts include the SHA-256 of each MSC file, signalling file, packet archive, projection and text certificate. [Method](protocol.md) · [Verifier](verify.py)

Rendering directly from the retained earlier native receptions independently reproduced all four new full WAVs byte for byte. Each receipt pins the old receiver report and its projection. The second render uses the earlier bundled speech base and its received pitch for speech, and the earlier projection with the stable bass model for music. [3205 kHz rerender](3205-rerender.json) · [6140 kHz rerender](6140-rerender.json)

## Reproduction

The audit harness loads the capture location and finite-input Dream path from the existing narrow-line replay. It verifies the original IQ hash and the runtime manifest. A Python audit hook rejects ONNX and ONNX Runtime imports and opening any ONNX file. Both the listener and its receiver subprocesses inherit that hook. The direct WAV-render check uses the previously retained native receiver evidence. The harness removes the temporary full-size outputs once their hashes and excerpts are verified. [CLI harness](replay.py) · [Graph guard](no_graph/sitecustomize.py) · [Prior native rerender](rerender.py)

```sh
study=examples/receiver-control/programme-listening/original-auditions/bundled-stable
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/replay.py" 3205
python -B "$study/replay.py" 6140
```
