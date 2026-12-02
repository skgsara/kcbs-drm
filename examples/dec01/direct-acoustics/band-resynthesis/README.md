# Speech reconstruction from 32 spectral bands

Replacing the registered random-phase renderer with 32 iterations of Griffin–Lim lowered eSTOI on three of the four public A1 development recordings when both renderers received the same predicted spectral bands. The Korean excerpt, predicted using the three English donors, fell from 0.0860 to 0.0833. In a separate diagnostic, supplying both renderers with the true spectral bands from the stock EVS reference improved eSTOI on all four recordings.

| Development recording | Predicted bands, random phase | Predicted bands, Griffin–Lim | Change | True bands, random phase | True bands, Griffin–Lim | Change |
|---|---:|---:|---:|---:|---:|---:|
| Korean, Hyun (first 150 s) | 0.0860 | 0.0833 | −0.0027 | 0.6402 | 0.6972 | +0.0569 |
| English, During Music | 0.2594 | 0.2563 | −0.0032 | 0.6806 | 0.7197 | +0.0391 |
| English, With a Flower | 0.2300 | 0.2343 | +0.0043 | 0.6452 | 0.7035 | +0.0583 |
| English, Anticipation | 0.2590 | 0.2550 | −0.0041 | 0.6809 | 0.7408 | +0.0599 |
| Median across recordings | 0.2445 | 0.2446 | −0.0030 | 0.6629 | 0.7116 | +0.0576 |

Each change is a within-recording difference in eSTOI. Its median is computed from the four paired differences. Both renderers use the same per-bin magnitude matrix and fixed 32 kHz timeline. The iterative renderer starts with the registered random-phase waveform. All four predicted band arrays reproduced their previously recorded float32 hashes, and all eight random-phase scores reproduced their controls within 1e−7. These results measure synthesis on locally encoded speech. The true-band condition requires a clean reference waveform.

## Replay

Run from the checkout root with ffmpeg, NumPy, SciPy, scikit-learn, pystoi 0.4.1 and the stock `EVS_cod` and `EVS_dec` under `work/evs_gcc_independent/`. The scorer selects a single CPU and configures numerical libraries for one thread.

```sh
PYTHONDONTWRITEBYTECODE=1 /workspace/.venv/bin/python \
  examples/dec01/direct-acoustics/band-resynthesis/evaluate.py \
  --baseline work/dec01-iq/a1-baseline \
  --out work/dec01-iq/band-resynthesis/replay.json
cmp work/dec01-iq/band-resynthesis/replay.json \
  examples/dec01/direct-acoustics/band-resynthesis/result.json
```

Supply a fresh output filename for each replay. The baseline directory contains the four source MP3s under `sources/<target>/<filename>` and a `<target>.json` for each source. The source filenames and trim durations are in the [A1 source preparer](../score.py). The three required receipt fields are `input_sha256`, `encoder_stream_sha256` and `frames`, corresponding to `source_sha256`, `stream_sha256` and `frames` in the [original speech synthesis receipt](../synthesis/receipt.json).

The frozen transform, exclusions and controls are recorded in the [protocol](protocol.md). Per-source input, EVS stream, reference PCM, band and output waveform hashes are in the [full result](result.json), SHA-256 `0bb28a35cb82f39122731388f7577057774aa4e377c93455cf7598c4968015ac`.
