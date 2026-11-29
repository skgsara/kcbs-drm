# Prospective KCBS-2 IQ, November 28–29 UTC

The original `iq48` recordings from the acquisition registered in
`examples/nov28/prospective-acquisition/` on branch `claude/focused-faraday-4nhtp3`
(registration commit `a889a32`, committed before recording began). Each
recording comes from a public UberSDR receiver. Yokohama is `jl1edu`; Edogawa
is `7l4iou`.

A recording tuned to 6122 kHz holds two channels on one sample clock: the
6140 kHz DRM channel at +18 kHz and the 6100 kHz AM carrier at −22 kHz.

Each recording folder holds:

- `part-NN.flac`: playable 300-second parts of the original signed 16-bit
  stereo I/Q at 48 kHz.
- `parts.json`: per-part SHA-256 and sample ranges.
- `receipt.json`: the recorder's receipt, including the PCM SHA-256 of the
  whole recording.
- `timing.csv.gz`: received packet sample offsets and receiver timestamps.

`session-*/log.jsonl` records every carrier probe, assignment and segment.

To rebuild and verify the recorder's original WAV (requires the Python
SoundFile package):

```sh
python restore.py session-M/<recording> original.wav
```

| recording | receiver | tuned Hz | DRM offset Hz | started (UTC) | seconds | parts | PCM SHA-256 |
|---|---|---:|---:|---|---:|---:|---|
| `session-E/7l4iou-6122-20261129T122127Z` | 7l4iou | 6122000 | +18000 | 2026-11-29T12:21:27.160091+00:00 | 3370.4 | 12 | `83c307dd9422756b…` |
| `session-E/7l4iou-6122-20261129T131758Z` | 7l4iou | 6122000 | +18000 | 2026-11-29T13:17:58.563023+00:00 | 121.0 | 1 | `8c749f9ece3f27b0…` |
| `session-E/jl1edu-6122-20261129T122127Z` | jl1edu | 6122000 | +18000 | 2026-11-29T12:21:27.732646+00:00 | 2395.5 | 8 | `30c322e4f559f5d2…` |
| `session-E/jl1edu-6122-20261129T130141Z` | jl1edu | 6122000 | +18000 | 2026-11-29T13:01:41.081762+00:00 | 941.6 | 4 | `106f39aec2899e70…` |
| `session-E/jl1edu-6122-20261129T131737Z` | jl1edu | 6122000 | +18000 | 2026-11-29T13:17:37.792141+00:00 | 142.0 | 1 | `4e9e2726d21ba8c5…` |
| `session-M/7l4iou-3205-20261128T195906Z` | 7l4iou | 3205000 | +0 | 2026-11-28T19:59:06.340397+00:00 | 277.6 | 1 | `4b5b9effd60d44ba…` |
| `session-M/7l4iou-3205-20261128T201557Z` | 7l4iou | 3205000 | +0 | 2026-11-28T20:15:57.698346+00:00 | 348.4 | 2 | `5693aaecce590f49…` |
| `session-M/7l4iou-6122-20261128T202715Z` | 7l4iou | 6122000 | +18000 | 2026-11-28T20:27:15.507837+00:00 | 672.7 | 3 | `000c7d00058b3925…` |
| `session-M/7l4iou-6122-20261128T203843Z` | 7l4iou | 6122000 | +18000 | 2026-11-28T20:38:43.095528+00:00 | 239.2 | 1 | `a2ac34f6826f5821…` |
| `session-M/7l4iou-6122-20261128T204255Z` | 7l4iou | 6122000 | +18000 | 2026-11-28T20:42:55.344159+00:00 | 3500.0 | 12 | `551ba60bb3987d57…` |
| `session-M/7l4iou-6122-20261128T214132Z` | 7l4iou | 6122000 | +18000 | 2026-11-28T21:41:32.832992+00:00 | 799.2 | 3 | `98b9149668dff7c3…` |
| `session-M/7l4iou-6122-20261128T215507Z` | 7l4iou | 6122000 | +18000 | 2026-11-28T21:55:07.883484+00:00 | 3500.0 | 12 | `0242245ce07a5036…` |
| `session-M/7l4iou-6122-20261128T225343Z` | 7l4iou | 6122000 | +18000 | 2026-11-28T22:53:43.611597+00:00 | 2490.9 | 9 | `b75563ad9604a124…` |
| `session-M/7l4iou-6122-20261128T233536Z` | 7l4iou | 6122000 | +18000 | 2026-11-28T23:35:36.748611+00:00 | 261.7 | 1 | `d2cb7b7d034da4eb…` |
| `session-M/7l4iou-6122-20261128T234012Z` | 7l4iou | 6122000 | +18000 | 2026-11-28T23:40:12.464277+00:00 | 1187.0 | 4 | `7223e2e91b8ff970…` |
| `session-M/jl1edu-3205-20261128T195830Z` | jl1edu | 3205000 | +0 | 2026-11-28T19:58:30+00:00 (from file name) | 1000.1 | 4 | `80102f483163e6bc…` |
| `session-M/jl1edu-3205-20261128T201601Z` | jl1edu | 3205000 | +0 | 2026-11-28T20:16:01.657826+00:00 | 191.0 | 1 | `5b19d45aef273657…` |
| `session-M/jl1edu-3205-20261128T202716Z` | jl1edu | 3205000 | +0 | 2026-11-28T20:27:16.315902+00:00 | 499.0 | 2 | `6784e1f5b93909e1…` |
| `session-M/jl1edu-3205-20261128T203549Z` | jl1edu | 3205000 | +0 | 2026-11-28T20:35:49.692124+00:00 | 502.8 | 2 | `3d4b985661a6d3a1…` |
| `session-M/jl1edu-3205-20261128T204426Z` | jl1edu | 3205000 | +0 | 2026-11-28T20:44:26.524052+00:00 | 2089.9 | 7 | `aaa1cb0ab97255cb…` |
| `session-M/jl1edu-3205-20261128T211936Z` | jl1edu | 3205000 | +0 | 2026-11-28T21:19:36.637346+00:00 | 2127.8 | 8 | `56bf103090fc2474…` |
| `session-M/jl1edu-3205-20261128T215523Z` | jl1edu | 3205000 | +0 | 2026-11-28T21:55:23.784248+00:00 | 254.3 | 1 | `9dac0c424236dce1…` |
| `session-M/jl1edu-3205-20261128T215950Z` | jl1edu | 3205000 | +0 | 2026-11-28T21:59:50.582404+00:00 | 560.5 | 2 | `746237c41814ce06…` |
| `session-M/jl1edu-3205-20261128T220924Z` | jl1edu | 3205000 | +0 | 2026-11-28T22:09:24.876651+00:00 | 591.7 | 2 | `b757f59362b1c609…` |
| `session-M/jl1edu-3205-20261128T221930Z` | jl1edu | 3205000 | +0 | 2026-11-28T22:19:30.279574+00:00 | 2076.3 | 7 | `6483f1c84d6ec7fa…` |
| `session-M/jl1edu-3205-20261128T225425Z` | jl1edu | 3205000 | +0 | 2026-11-28T22:54:25.648037+00:00 | 93.8 | 1 | `7e44b2d9eaf9ba0a…` |
| `session-M/jl1edu-3205-20261128T225611Z` | jl1edu | 3205000 | +0 | 2026-11-28T22:56:11.215037+00:00 | 283.9 | 1 | `d825764fcf2184e3…` |
| `session-M/jl1edu-3205-20261128T230107Z` | jl1edu | 3205000 | +0 | 2026-11-28T23:01:07.670785+00:00 | 1633.9 | 6 | `0a67cf63d1ff4430…` |
| `session-M/jl1edu-3205-20261128T232839Z` | jl1edu | 3205000 | +0 | 2026-11-28T23:28:39.092597+00:00 | 608.0 | 3 | `ff3d2248e851518f…` |
| `session-M/jl1edu-3205-20261128T233900Z` | jl1edu | 3205000 | +0 | 2026-11-28T23:39:00.760911+00:00 | 1259.0 | 5 | `eb7cde23a815356a…` |
