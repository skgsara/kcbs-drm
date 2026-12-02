# A second Korean recognizer on the receiver waveform

A Korean Wav2Vec2 character recognizer recovered **4 of 345 exact reference words** from the receiver's calibrated estimate on a controlled RF transmission of FLEURS readings. The same recognizer recovered **181 of 345** with every EVS octet supplied. On the natural superwideband KSS transmission it recovered **1 of 181** from the receiver and **60** with complete EVS. Both IQ-only estimates fell below the registered 5% word-recall criterion. On the two timed November 28 broadcast passages the DRM and AM hypotheses had zero words in common. [Registered protocol](protocol.md) · [All utterance, rotation and radio scores](results.json)

| Cohort | Audio | Exact words | Character error rate | Utterances with a common run of ≥3 syllables |
| --- | --- | ---: | ---: | ---: |
| KSS, 32 utterances | Original | 66 / 181 | 42.9% | 30 |
| | Complete EVS | 60 / 181 | 42.3% | 30 |
| | Previous IQ estimate | 0 / 181 | 103.0% | 2 |
| | Calibrated IQ estimate | 1 / 181 | 100.2% | 2 |
| FLEURS, 24 utterances | Original | 182 / 345 | 33.6% | 24 |
| | Complete EVS | 181 / 345 | 35.1% | 23 |
| | Previous IQ estimate | 4 / 345 | 96.0% | 3 |
| | Calibrated IQ estimate | 4 / 345 | 94.0% | 3 |

Both FLEURS estimates produced more correctly ordered words than every incorrect cyclic transcript assignment (maximum two). After observing these results, we drew 9,999 new reference assignments within four strata of utterance duration. Each trial preserved every utterance and transcript and moved every reference. No assignment matched four FLEURS words. On KSS, 1,455 assignments matched the calibrated estimate's single correct word. The FLEURS result shows a small association with the transmitted words in this cohort. It covers 1.16% of its reference words. [Duration-controlled results](duration.json)

One FLEURS utterance contained **팔십 퍼센트가** (“eighty percent” with the Korean subject particle). The blind recognizer found those two consecutive words at the original position in the earlier full-track IQ estimate. In the calibrated full track it gave 탈십 퍼센트가. On the isolated original utterance both IQ profiles produced the correct two words. Muting 1.08 seconds removed both words in each profile. Swapping that acoustic segment four seconds later in the utterance moved both exact words in the earlier estimate, and moved 퍼센트가 in the calibrated estimate. The old position lost both words. We selected this check after seeing the initial results. It demonstrates one locally supported phrase on an authored RF transmission. [Selection and timing controls](localization-protocol.md) · [All eight observations](localization.json)

We recognized each 19-second DRM and timing-aligned AM passage independently with identical settings. Matched character distances were 73 edits for 75 AM characters at 57–76 seconds and 63 for 67 at 95–114 seconds. A half-passage rotation gave those same two distances. There were zero ordered or time-matched exact words in either comparison. The AM hypotheses are automatic transcriptions. [Independent AM timing](../simulcast-validation/sideband-reference/README.md)

## Reproduction

Prepare the original study's eight source-pinned WAVs and timeline receipts from the two controlled transmissions. Prepare the released November 28 waveforms and the separate 6100 kHz AM comparison. The scorer reuses the project's Hangul normalization and ordered word comparison. ONNX Runtime 1.23.2, NumPy, SciPy, SoundFile, threadpoolctl and the existing Vosk study environment were available. The second recognizer's inference uses ONNX Runtime and greedy character decoding. [KSS fixture](../kss-readback/README.md) · [FLEURS fixture](../korean-readback/bandwidth-control/README.md) · [Broadcast playback](../../../receiver-control/estimated-speech/waveform-scores.json) · [Model revision and license](https://huggingface.co/XDcobra/wav2vec2-large-xlsr-53-korean-ONNX/tree/a6162331bac7e12c609ffe34c0a641b3efa6df62)

In a fresh study workspace, prepare the model files and run from the repository root. Paths under `work` are local evaluation inputs and outputs. Full timed hypotheses are saved before the scorer opens any reference text.

```sh
study=examples/dec01/direct-acoustics/korean-ctc
out=work/dec02-spectrum/korean-ctc
rev=a6162331bac7e12c609ffe34c0a641b3efa6df62
base=https://huggingface.co/XDcobra/wav2vec2-large-xlsr-53-korean-ONNX/resolve/$rev
mkdir -p "$out"
for name in config.json preprocessor_config.json vocab.json; do
    curl -fL "$base/$name" -o "$out/$name"
done
curl -fL "$base/onnx/model_int8.onnx" -o "$out/model.onnx"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/recognize.py"
python -B "$study/score.py"
python -B "$study/duration_control.py" "$out/duration.json"
python -B "$study/localization.py" "$out/localization.json"
cmp "$out/localization.json" "$study/localization.json"
cmp "$out/results.json" "$study/results.json"
cmp "$out/duration.json" "$study/duration.json"
```
