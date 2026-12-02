# Seoul donor audio and observed EVS words

The acoustic-posterior fit uses 16 Seoul Corpus recording-2 interviews. Each speaker contributes two consecutive four-minute blocks with independent encoder and decoder resets. The final 30 seconds of the second block are reserved for model calibration. The two blocks use the same gain calculated from the first four minutes of the source. Each input comes from the earlier, hash-pinned OpenSLR 113 archive. The corpus license is CC BY-NC 2.0. Interviewer turns can recur across participant accounts. [Source registry](../speaker-diversity/training-sources.json) · [Preparation protocol](donor-protocol.md)

Each block directory contains 12,000 EVS words. One row of `words.npy` holds the 22 observed octets in their native positions and zero in the 11 omitted columns. The fixed mask is `np.arange(33) % 3 != 1`. The PCM arrays share the 20 ms word clock, with 640 samples per word. `stock.pcm` is mono signed little-endian 16-bit 32 kHz output from the complete authored stream. `released.wav` is the calibrated receiver's signed 16-bit 32 kHz estimate from its visible projection. These recordings supply donor training targets and controls. Their projection uses the authored stream directly, without an RF simulation.

From the repository root, run the following commands with the earlier source cache and stock EVS binaries in place. The producer atomically publishes each completed block at `$out/$speaker/part-{0,1}/`. Its local `manifest.json` records the exact source span and gain, codec input and output hashes, mask and file names. Relative file names in the master registry refer to that block. Use fresh paths for the final registry and checker receipt.

```sh
study=examples/dec01/direct-acoustics/acoustic-posterior
out=work/dec02-spectrum/acoustic-posterior/donors
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
/workspace/.venv/bin/python -B "$study/donors.py" --out "$out" --workers 3
/workspace/.venv/bin/python -B "$study/donor_check.py" "$out" "$out/check.json"
```

The 32 exports contain 384,000 words, with 360,000 in the nominal training intervals and 24,000 reserved for calibration. The EVS mode indicates SWB in 340,662/360,000 training words (94.63%) and 22,500/24,000 calibration words (93.75%). The 22.05 kHz original FLAC sample rate limits natural input energy to 11.025 kHz. Across the 245,760,000 native sample positions per arm the fixed input gain clipped 102 samples; the released estimator exceeded its signed output limit on 11,551. [32-block file registry](donors.json) · [Numerical audit](donor-check.json)

A separate byte-weight parser reproduced 4,752,000 directly visible octets across all 16 archived second blocks and two freshly encoded first-block repeats. Those two independent runs, one source from each previous donor group, also reproduced the full G.192 stream and stock signed PCM hashes. All 16 released second-block WAVs matched the earlier 120-second prefixes, and all eight with earlier full-WAV hashes matched every byte.

Downstream fitting re-renders the first 60 or 210 seconds using only the observable words from its own prefix. An independent perturbation of subsequent words showed that using the full released carrier can affect 12 preceding network-input rows. The model study made this change before held-out scoring. [Fitting boundary and calibration procedure](fit-boundary.md)

On the untouched native FLAC, summed energy from 8 to 11.025 kHz relative to 0.1–4 kHz was −30.48 dB over all training audio and −28.84 dB in calibration. Across the 16 accounts, the first four-minute blocks ranged from −36.23 to −22.58 dB and the next 210-second training segments from −37.81 to −25.09 dB. These measures include ambient sound, speech and pauses. Reproduce them with `python -B "$study/donor_bandwidth.py" "$out/bandwidth.json"`. [Source-spectrum method](donor-band-method.md) · [Per-account and interval results](donor-bandwidth.json)
