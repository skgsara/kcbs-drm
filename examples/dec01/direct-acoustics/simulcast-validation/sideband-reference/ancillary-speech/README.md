# Speech recognition on the other three timing-confirmed November 28 intervals

On **35 seconds** of additional 6140 kHz DRM with independently confirmed 6100 kHz AM timing, **neither Korean recognizer matched a word across the two channels within 0.5 seconds**. Vosk matched one word in sequence in the 76–95 second excerpt. The word count remained one after a half-passage rotation, and its original midpoints were too far apart. The pretrained CTC recognizer found no timing-aligned word on any excerpt. The four-way test produced zero corroborations. [Registered census](protocol.md) · [Timed, displaced and four-way counts](results.json) · [Independent CTC counts](ctc-result.json)

| DRM interval | Complete received 20 ms words | Vosk DRM / AM hypothesis words | Vosk ordered / timed matches | CTC DRM / AM hypothesis words | CTC timed matches |
|---|---:|---:|---:|---:|---:|
| 38–51 s | 650 | 21 / 14 | 0 / 0 | 15 / 15 | 0 |
| 54–57 s | 150 | 6 / 6 | 0 / 0 | 5 / 5 | 0 |
| 76–95 s | 950 | 28 / 24 | 1 / 0 | 24 / 27 | 0 |

Each interval passed the earlier pulse, RF health, wrong-lag and family-adjusted permutation checks. The first was inside the previous coarse timing fit, the second inside an earlier glottal timing interval and the third inside the earlier 38-second timing comparison. No HF frequency, delay, reference programme or passage was selected from recognition scores. The three target intervals are disjoint from the primary listening demonstration. The weighted AM reference was independently derived from the 6100 kHz carrier and both sidebands. Each DRM recognizer froze its own hypothesis file before its paired AM inference. No human transcript is available. [Original interval-level timing and RF evidence](../README.md)

The wrong-window reference starts at DRM seconds 114, 152 and 171 for matching durations. The within-passage control rotates the DRM hypothesis clock by 6.5, 1.5 and 9.5 seconds. The scripts check the original source fingerprints, found the 14,840 contiguous received DRM words and used the published AM-minus-DRM offset of −5.28546875 seconds. Count the native 20 ms words only as evidence of payload coverage; the recognizers' word counts use their own lexical segmentations.

Run after the named receiver and RF reference have been produced at the paths in the registered source studies. Use a fresh scratch directory in the documented work tree. Vosk uses the installed pinned Python bindings and Korean small 0.22 model; CTC requires the frozen Korean model and its ONNX Runtime from the parent recognition study. The published results contain aggregate counts and hashes only. [Vosk and timing scorer](measure.py) · [CTC scorer](ctc.py)

```sh
d=examples/dec01/direct-acoustics/simulcast-validation/sideband-reference/ancillary-speech
w=work/dec02-spectrum/simulcast-validation/sideband-reference/ancillary-repeat
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for action in drm am; do
  PYTHONPATH=work/dec02-spectrum/open-speech/python python -B "$d/measure.py" "$action" --out "$w"
done
for action in drm am score; do
  PYTHONPATH=work/dec02-spectrum/vocoder-tools python -B "$d/ctc.py" "$action" --out "$w"
done
python -B "$d/measure.py" score --out "$w"
cmp "$w/results.json" "$d/results.json"
cmp "$w/ctc-result.json" "$d/ctc-result.json"
```

Fresh independent reruns of each recognizer reproduced its DRM and AM token receipts byte-for-byte. The comparison also checked every mid-time word count from both recognizers.
