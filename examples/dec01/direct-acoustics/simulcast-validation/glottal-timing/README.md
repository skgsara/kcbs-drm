# Timing the November 28 programme with signed glottal impulses

The signs of directly received glottal impulses confirmed the fixed DRM-to-AM timing in **four of eight eligible 12-second windows**. These used a different speech excitation field from the earlier timing study. The passing windows cover 48 seconds. Of those, 45 seconds overlap the previously established 57–114 s interval. The first passing window starts three seconds earlier, at 54 s. Its first three seconds contain five events with only one positive sign, too few to establish timing there independently. [Registered test](protocol.md) · [All 24 windows and radio checks](scores.json)

| DRM seconds | Events | Mean signed cosine | Wrong-delay 99th percentile | Adjusted p | Fixed eSTOI | Timing |
|---|---:|---:|---:|---:|---:|---|
| 54–66 | 26 | 0.159 | 0.115 | 0.002 | 0.253 | Confirmed |
| 66–78 | 22 | 0.171 | 0.105 | 0.166 | 0.259 | Unconfirmed |
| 78–90 | 20 | 0.254 | 0.118 | 0.002 | 0.223 | Confirmed |
| 90–102 | 25 | 0.273 | 0.106 | 0.001 | 0.222 | Confirmed |
| 102–114 | 32 | 0.171 | 0.087 | 0.001 | 0.190 | Confirmed |
| 186–198 | 6 | −0.023 | 0.183 | 1.000 | −0.004 | Unconfirmed |
| 198–210 | 14 | −0.130 | 0.134 | 1.000 | −0.020 | Unconfirmed |
| 210–222 | 6 | 0.025 | 0.240 | 0.950 | 0.008 | Unconfirmed |

The fixed grid covered 288 seconds of 6140 kHz DRM playback. Sixteen windows lacked sufficient transition events, both-signed support or adequate AM reception. For each of the other eight we compared the first 8 ms of observed transition excitation with separately received AM. Shuffling signs within each transmitted mode preserves event timing, shape and filter. The reported probabilities use the maximum null score across all eight windows at each of 999 shuffles. The timing test uses the same delay in every window. The reported eSTOI uses the entire 12-second output of the single-IQ command with `--glottal-onsets`. The highest eSTOI in the table belongs to a window that failed the timing test. [Single-IQ playback](../../../../receiver-control/estimated-speech/README.md) · [Earlier timing test](../extended/README.md)

An independent implementation reconstructed all 274 templates from the broadcast projection and the frozen model with a maximum absolute sample difference of 7.65 × 10⁻¹⁵. It reproduced every screening and timing decision, both eSTOI scores and every adjusted probability. [Radio-only freeze](manifest.json)

## Reproduction

Use the November 28 primary receiver output generated with `--glottal-onsets`, the archived 6100 kHz CF32 and the published AM WAV. The freeze command takes only the receiver output. The separate scorer checks both reference files against their published hashes. [IQ capture and AM provenance](../README.md)

```sh
p=work/dec02-spectrum/simulcast-validation
d=examples/dec01/direct-acoustics/simulcast-validation/glottal-timing
w=work/glottal-timing-replay
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/freeze.py" "$p/receiver-onsets" "$w"
cmp "$w/manifest.json" "$d/manifest.json"
python -B "$d/score.py" "$w" "$p/receiver-onsets" "$p/6100-12k.cf32" "$p/comparison/6100.wav" "$w/scores.json"
cmp "$w/scores.json" "$d/scores.json"
```
