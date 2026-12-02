# The line near +5 kHz in the 6140 kHz IQ

The narrow line persisted in all seven confirmation windows, with measured frequency **+4995.0 to +4995.5 Hz** and local line strength **29.5–35.1 dB**. None of the four audio bands between 150 and 4000 Hz showed shared in-phase modulation between its sidebands. The recorded upper sideband was 65–78 dB weaker than the lower one. These data establish a carrier-like component at the edge of the recorded channel. They give no independently identifiable audio copy of the DRM programme.

![Carrier persistence and recorded channel-edge power](carrier-and-edges.png)

## Carrier and DRM channel

The 100 s exploratory sample was excluded. Seven disjoint 16-second windows in the 6140 IQ start at 16, 56, 136, 176, 216, 256 and 296 s. Four windows fit the shorter 3205 IQ. Frequency signs refer to the original stereo channel order interpreted as I + jQ.

| IQ and tested frequency | Windows ≥12 dB | Median line strength above local baseline |
|---|---:|---:|
| 6140 kHz, +4995 Hz | 7 / 7 | 32.6 dB |
| 6140 kHz, −4995 Hz | 0 / 7 | 5.1 dB |
| 6140 kHz, +3995 Hz | 0 / 7 | 3.4 dB |
| 6140 kHz, +5495 Hz | 0 / 7 | 2.7 dB |
| 3205 kHz, +4995 Hz | 0 / 4 | 6.7 dB |

In the 6140 recording the three standard DRM frequency references at nominal +750, +2250 and +3000 Hz were detected together in all seven windows. Their median displacement was −17.5 Hz on the nominal sample clock. The candidate lies 5012.0–5013.0 Hz above the resulting per-window center estimate. Occupancy code 3 gives outer carrier centers of 4750, 4828.125, about 4705 and about 4714 Hz for DRM modes A to D. The observed component is outside the standard occupied carrier grid. Those limits follow from the carrier bounds in Dream’s `tables/TableCarMap.cpp` and FFT lengths in `tables/TableDRMGlobal.h`. The receipt records a relative frequency measurement; it does not establish an absolute transmitter frequency. [Pilot and channel-edge measurements](edge.json)

## Modulation and usable bandwidth

A conventional AM audio signal generates conjugate sidebands with the same instantaneous source audio. The detector uses a narrow carrier phase tracker and compares matching upper and mirrored lower frequencies. A circular shift of the lower branch by about 4.25 s provides the asynchronous control. The table gives medians across the seven 6140 windows.

| Offsets from the line | Paired magnitude-squared coherence | Shifted coherence | Real coherency | Upper / lower power | Passing windows |
|---|---:|---:|---:|---:|---:|
| 150–750 Hz | 0.0119 | 0.0122 | 0.0015 | −64.6 dB | 0 / 7 |
| 750–1500 Hz | 0.0121 | 0.0129 | 0.0048 | −76.3 dB | 0 / 7 |
| 1500–2800 Hz | 0.0126 | 0.0124 | −0.0026 | −77.8 dB | 0 / 7 |
| 2800–4000 Hz | 0.0134 | 0.0125 | 0.0028 | −77.7 dB | 0 / 7 |

The recorded spectrum falls steeply at both channel edges. Power at absolute offsets 5250–5500 Hz was 75.9 dB below the positive-frequency in-band median and 76.5 dB below the negative-frequency median. Most of the candidate’s lower audio side overlaps the received DRM signal. Its upper audio side lies in the recorded roll-off. The data establish no coherent AM audio bandwidth over 150–4000 Hz. A filtered adjacent signal, receiver spur or other emission remains possible. The independent 3205 recording does not identify the line’s origin. No intelligible secondary programme or timing match was established.

In the synthetic controls, the amplitude-modulated carrier gave coherence 0.477 and real coherency +0.683 in the 150–750 Hz band. Phase modulation gave real coherency −0.609. An unmodulated carrier gave coherence 0.010. The initial weaker synthetic AM control gave coherence 0.128 and fell below the registered 0.15 threshold. Before reading the confirmation windows, we retained that weak control and added the same AM signal with half the synthetic noise amplitude as a positive control. The detector thresholds and observation windows stayed fixed. The negative RF result therefore leaves weak modulation unresolved. [Per-window and control measurements](result.json)

## Replay

Run with NumPy, SciPy and soundfile. Supply the two original IQs whose hashes are pinned in the [reception receipt](../reception.json). Set `iq6140` and `iq3205` to the respective WAV paths and use fresh output filenames.

```sh
study=examples/dec01/direct-acoustics/same-iq-sideband
out=work/dec01-iq/same-iq-sideband-replay
/workspace/.venv/bin/python "$study/check.py" --iq6140 "$iq6140" --iq3205 "$iq3205" --out "$out/result.json"
/workspace/.venv/bin/python "$study/edge.py" --iq6140 "$iq6140" --main-result "$out/result.json" --out "$out/edge.json"
cmp "$study/result.json" "$out/result.json"
cmp "$study/edge.json" "$out/edge.json"
```

The [primary protocol](protocol.md) was fixed before the confirmation windows were opened. The [supplementary protocol](edge-protocol.md) was frozen after observing sideband asymmetry and before measuring the pilot offsets or channel edges. The two result SHA-256 hashes are `c49d6a766b5e017cbd4c106f0ffdc656147e149b27bc4322bbdc20560ab1754d` and `8896f59e7bc8a3d6b2f051aa607e05b26783c70541d7d0d2615ab908cc1c6c4f`.
