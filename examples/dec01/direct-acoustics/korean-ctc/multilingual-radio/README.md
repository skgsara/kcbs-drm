# Independent language identification on the November 28 broadcast

Whisper base identified Korean on **all six** time-confirmed 6100 kHz AM passages, with model probabilities from 0.979 to 0.994. When given the packaged 6140 kHz IQ-only speech waveform it identified Korean on **zero of six**. Its leading language on the DRM estimates varied across the excerpts and had low probability (0.157–0.348). The two fixed 19-second AM passages yielded 27 timed Hangul words each under forced Korean decoding. The corresponding DRM passages yielded two and one. Each comparison had zero exact words with midpoints within one second, including the exchanged and reversed controls. Across all six passages the union of assessed airtime is 79 seconds. [Registration](protocol.md) · [Per-passage counts, language probabilities and controls](result.json)

The stock authored Korean control was identified as Korean (0.990). Its transcript included `80%가`, the digits-and-symbol rendering of the known spoken “eighty percent” phrase. The registered letters-only exact test for `퍼센트가` scored zero on both the full stock and the IQ-only control. The IQ-only control did not contain the numeric rendering either. Standalone automatic language labels on the 6140 audio and words inferred from forced Korean output do not identify the broadcast contents. [Independent controlled phrase localization](../README.md) · [AM sideband repeatability and listening comparison](../../simulcast-validation/sideband-reference/listening/README.md)

The waveform converter verifies the original signed DRM stream and the independent weighted AM reference. It extracts both on a common clock, normalizes each signal independently and runs each clip in a fresh decoder process. The small time-resolved word scorer uses upstream token boundaries, rejoins the underlying bytes and compares normalized Hangul with one-to-one assignment. Counts describe this model and these passages. [Readback and scoring code](readback.py)

## Reproduction

Place the v1.5.4 source tarball under `work/dec02-spectrum/multilingual-radio/whisper.cpp-v1.5.4.tar.gz` and unpack it in that directory. Build the CPU executable with `make -C work/dec02-spectrum/multilingual-radio/whisper.cpp-1.5.4 main`. Place the corresponding multilingual `ggml-base.bin` in its sibling `model` folder. Both artifact digests are checked by the script. With the archived 6140 receiver waveform, weighted AM and FLEURS controls in their source study paths, run from the repository root. [whisper.cpp v1.5.4](https://github.com/ggml-org/whisper.cpp/releases/tag/v1.5.4) · [Public GGML base model](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-base.bin)

```sh
study=examples/dec01/direct-acoustics/korean-ctc/multilingual-radio
OPENBLAS_NUM_THREADS=1 python -B "$study/readback.py" work/whisper-readback
```
