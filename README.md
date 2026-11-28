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
| `session-M/7l4iou-3205-20261128T195906Z` | 7l4iou | 3205000 | +0 | 2026-11-28T19:59:06.340397+00:00 | 277.6 | 1 | `4b5b9effd60d44ba…` |
| `session-M/7l4iou-3205-20261128T200422Z` | 7l4iou | 3205000 | +0 | 2026-11-28T20:04:22.001970+00:00 | 6.9 | 1 | `f626df4378ec41fc…` |
| `session-M/7l4iou-3205-20261128T200515Z` | 7l4iou | 3205000 | +0 | 2026-11-28T20:05:15.342093+00:00 | 2.1 | 1 | `dd25bd75d4ce3158…` |
| `session-M/7l4iou-3205-20261128T200609Z` | 7l4iou | 3205000 | +0 | 2026-11-28T20:06:09.865356+00:00 | 1.3 | 1 | `6c121bb1b6aea938…` |
| `session-M/7l4iou-3205-20261128T200703Z` | 7l4iou | 3205000 | +0 | 2026-11-28T20:07:03.226362+00:00 | 1.1 | 1 | `31d9c510007d69ab…` |
| `session-M/7l4iou-3205-20261128T200759Z` | 7l4iou | 3205000 | +0 | 2026-11-28T20:07:59.497717+00:00 | 0.9 | 1 | `d2b8c1ac27b2b259…` |
| `session-M/7l4iou-3205-20261128T200855Z` | 7l4iou | 3205000 | +0 | 2026-11-28T20:08:55.671212+00:00 | 0.9 | 1 | `10e292a5668886eb…` |
| `session-M/7l4iou-3205-20261128T200953Z` | 7l4iou | 3205000 | +0 | 2026-11-28T20:09:53.478158+00:00 | 0.8 | 1 | `0d1829498f2397be…` |
| `session-M/7l4iou-3205-20261128T201557Z` | 7l4iou | 3205000 | +0 | 2026-11-28T20:15:57.698346+00:00 | 348.4 | 2 | `5693aaecce590f49…` |
| `session-M/jl1edu-3205-20261128T195830Z` | jl1edu | 3205000 | +0 | 2026-11-28T19:58:30+00:00 (from file name) | 1000.1 | 4 | `80102f483163e6bc…` |
| `session-M/jl1edu-3205-20261128T201601Z` | jl1edu | 3205000 | +0 | 2026-11-28T20:16:01.657826+00:00 | 191.0 | 1 | `5b19d45aef273657…` |
