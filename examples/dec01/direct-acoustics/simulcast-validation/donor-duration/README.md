# Longer speech training on the two confirmed KCBS passages

The candidate trained with 48 additional minutes of Korean speech improved eSTOI against the independent AM reception by **0.0007 and 0.0045** on the two fixed 19-second passages. A control that continued training for the same number of updates on the original data scored lower than both models. Each model received the same 296.8 seconds of DRM data in the same order. The frozen waveform from the deployed model reproduced the output of the single-IQ receiver byte for byte. [Protocol](protocol.md) · [Frozen PCM hashes](frozen.json) · [Independent AM scores](result.json)

| DRM seconds | Deployed | Same updates on earlier donors | Additional donor minutes | Additional donor minutes, AM shifted 5 s |
|---|---:|---:|---:|---:|
| 57–76 | 0.2510 | 0.2416 | **0.2517** | −0.0114 |
| 95–114 | 0.1949 | 0.1921 | **0.1994** | −0.0161 |

The programme data, amplitude calibration, phase carrier and timing are identical across the comparisons. The gain on the actual broadcast was smaller than the median gain on the controlled speech recordings. There were 2,994, 1,138 and 1,297 saturated samples respectively out of 9,497,600 over the complete capture. A repeat using an independent training run reproduced all three playback WAV hashes and both sets of waveform scores. [Controlled source-disjoint speech results](../../speech-donor-duration/README.md)

The unrestricted offline Korean recognizer still produced no reliable transcript. Matching the candidate's recognition to the separate AM recognition required 70 edits for 74 AM characters and 67 edits for 72. Comparing to the AM from the other interval took 69 and 70 edits. The deployed model's distances reproduced the earlier independent recognizer study exactly. [Recognition protocol](recognition-protocol.md) · [All recognizer arms](recognition.json)

## Reproduce

Prepare the two fold-0 training runs as described in the donor-duration study, and perform the November 28 primary reception as described in the [timing study](../pulse-envelope/README.md). Choose fresh output paths. The renderer takes the received DRM projection and program coefficients. Only the scoring step uses the AM reference.

```sh
w=work/dec02-spectrum
p=examples/dec01/direct-acoustics/simulcast-validation/donor-duration
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$p/freeze_pcm.py" "$w/simulcast-validation/receiver-estimated/transport/direct-slots.npz" "$w/speech-donor-duration/out/weights-0.npz" work/replay-longer-speech
python -B "$p/score.py" work/replay-longer-speech "$w/simulcast-validation/comparison/6100.wav" work/replay-longer-speech-scores.json
cmp work/replay-longer-speech/frozen.json "$p/frozen.json"
cmp work/replay-longer-speech-scores.json "$p/result.json"
```
