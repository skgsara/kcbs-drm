# Large-v3-turbo readback of the protected November 28 estimate

**Whisper large-v3-turbo recovered zero time-matched Korean words from the protected 6140 kHz IQ estimate across the two primary passages and the independent six-second passage.** A second parser enumerated every pair of exact Hangul words within one second. It found zero candidate pairs under fixed Korean or unrestricted decoding. The reversed, exchanged and half-duration-shift controls also yielded zero. [Scores](result.json) · [Independent pair count](verification.json)

| Receiver interval | Korean detection on aligned AM | Timed AM words | Base/large same-time AM matches | Timed DRM words, forced Korean | Same-time DRM/AM matches |
| --- | ---: | ---: | ---: | ---: | ---: |
| 57–76 s | 0.9975 | 30 | 17 | 110 | 0 |
| 95–114 s | 0.9994 | 25 | 6 | 3 | 0 |
| 6–12 s | 0.9964 | 12 | 2 | 0 | 0 |

The two generations of Whisper agreed on 25 timed AM words across the three passages. Rotating the earlier tokens by half the passage eliminated all 25. Independently trained Korean Wav2Vec2 CTC agreed with the large model on 1, 3 and 0 timed AM words respectively, and Vosk agreed on 1, 1 and 0. On the authored stock recording, fixed Korean and unconstrained decoding both returned the exact registered word **퍼센트가**. The same two runs on the protected IQ reconstruction of the known utterance missed it. [Scores and positive controls](result.json)

Unconstrained decoding picked Polish, Polish and English on the three protected DRM excerpts and emitted zero timed Hangul words. For the first passage, forcing Korean produced one string 109 times out of 110 occurrences. Neither distinct string matched the AM. These are model responses to the estimate. The radio comparison supplies no verified broadcast transcript. [Independent token repetition counts](verification.json)

The 6140 kHz input is the protected equalizer's previously verified single-IQ waveform. An independently demodulated 6100 kHz AM recording supplies the comparison at the previously established sample clock. The six-second auxiliary passage is separate from the two 19-second primary passages. The earlier Whisper base experiment used the original speech estimate. A direct comparison between recognizers therefore applies to AM and stock. The two DRM measurements describe their respective receiver waveforms. A stock FLEURS reading with a known percent expression checks recognition in clean speech. [Registered protocol](protocol.md) · [Single-IQ equalizer](../../../contextual-speech/waveform-objective/headroom/README.md)

## Reproduction

The two public inputs for building the recognizer are the whisper.cpp v1.7.6 source tar and the pinned Q5_0 GGML model. The study checks both hashes before recognition. Build the command-line executable with CMake, a C++ compiler and two threads. It runs on CPU. [whisper.cpp source](https://github.com/ggml-org/whisper.cpp/releases/tag/v1.7.6) · [Large-v3-turbo Q5_0](https://huggingface.co/ggerganov/whisper.cpp/blob/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-large-v3-turbo-q5_0.bin)

Run the following from the repository root. The archived signal and corpus paths are in the readback script. The two Python package directories in the scoring command supply the previously verified ONNX Runtime and Vosk. The reference recognizers run after all large-model hypotheses have been sealed.

```sh
study=examples/dec01/direct-acoustics/korean-ctc/multilingual-radio/strong-model
assets=work/dec02-spectrum/multilingual-radio/strong-model
mkdir -p "$assets"
curl -fL https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/refs/tags/v1.7.6 -o "$assets/whisper.cpp-v1.7.6.tar.gz"
curl -fL https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-large-v3-turbo-q5_0.bin -o "$assets/ggml-large-v3-turbo-q5_0.bin"
tar -xf "$assets/whisper.cpp-v1.7.6.tar.gz" -C "$assets"
cmake -S "$assets/whisper.cpp-1.7.6" -B "$assets/build" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_SERVER=OFF -DGGML_OPENMP=OFF
cmake --build "$assets/build" --target whisper-cli -j2
python -B "$study/readback.py" prepare --directory "$assets/fresh"
python -B "$study/readback.py" recognize --directory "$assets/fresh"
PYTHONPATH=work/dec02-spectrum/vocoder-tools:work/dec02-spectrum/open-speech/python OPENBLAS_NUM_THREADS=1 python -B "$study/score.py" --directory "$assets/fresh" --output "$assets/fresh/result.json"
```

The WAV checks include signed equality of each aligned AM input and the authored stock reading against the earlier base recognizer's corresponding files. Each language mode starts a new decoder for each clip. Full raw hypotheses stay in the local work directory. The result reports exact timed agreement and the three wrong controls. [Readback](readback.py) · [Temporal scorer](score.py)
