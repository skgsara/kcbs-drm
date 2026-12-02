# Noisy AUDIO fields through authored DRM IQ

Two file-only DRM transmissions independently recovered every one of 3,180 submitted noisy AUDIO slots. The source was 3,144 distinct stock-encoded Seoul Corpus frames and 36 prefix repeats to complete the final application group. Thirteen of the sixteen registered speakers contributed frames. Both transmissions used exactly the same 22 direct octets per slot and different seeded filler in the other eleven. Native Dream received each resulting IQ file using only that file as its input. [Frozen protocol](protocol.md) · [Receipt](receipt.json) · [Registered Seoul controls](../../../seoul-spectrum/)

| Measured on each transmission | Result |
| --- | ---: |
| 48 kHz complex sample pairs, including guards | 4,089,600 |
| Submitted native ticks recovered | 159 / 159 |
| Direct octets matching the sender at native tick and slot | 69,960 / 69,960 |
| Extra guard ticks | 46 |
| Guard slots producing noisy AUDIO excitation or all eight low targets | 0 |

For each distinct source frame the independent stock C observer ran on its original, intact speech recording, with its original decoder history. Every one of 12,576 stock pitch lags fell inside its IQ-derived interval. All 9,432 joint gain pairs, 9,432 pre-shaping signed pulses, and 25,152 low relative log-amplitude values matched stock. The instrumented stock decoder produced the established clean PCM digest on all thirteen complete recordings. The recovered arrays were identical for both filler seeds. [Per-speaker and per-IQ checksums](receipt.json)

The selected source frames occupy 1,082 disjoint natural intervals. The longest lasts 42 frames, or 0.84 s, in recording `s16`. The packed RF timeline contains artificial joins between those intervals. Waveform and intelligibility measurements must follow the original source coordinates. The local `source-slots.npz` records the source speaker ordinal, original zero-based frame and padding flag at every transmitted slot.

From the repository root, provide the sixteen prepared Seoul encodings, the stock floating-point TS 26.443 source, the existing file-only modulator and a finite-input Dream build. The reproduction command writes IQ and diagnostic copies to a new local directory.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B \
  examples/dec01/direct-acoustics/gsc-excitation/waveform/rf/control.py \
  work/gsc-rf-replay --receipt /tmp/gsc-rf-replay.json
cmp /tmp/gsc-rf-replay.json examples/dec01/direct-acoustics/gsc-excitation/waveform/rf/receipt.json
```

The local source corpus is distributed by OpenSLR under CC BY-NC 2.0. This directory contains the reproduction program and numeric receipt. [Source and license](https://www.openslr.org/113/)
