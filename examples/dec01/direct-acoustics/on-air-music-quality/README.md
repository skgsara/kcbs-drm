# Music spectral predictions from the November 27 broadcast IQ

The 3205 kHz recording independently supplied the directly observable EVS octets and the full prediction context for **all 600 frames** in the previously published 5.20–17.20 s passage of *My Happy Country*. The 6140 kHz recording did so independently as well. Native frame coordinates are 2,631,293,400 through 2,631,293,999 inclusive. The model learned from three unrelated music recordings (Brahms, Fishin and Vibeace). Neither the November 27 reconstruction nor a Wangjaesan recording entered training. [Protocol](protocol.md) · [Input and output hashes](receipt.json)

| IQ input | Primary spectral distance | Within-mode shuffle | Mean log-band level ρ, ordered / shuffled | PCM frame RMS ρ, ordered / shuffled |
|---|---:|---:|---:|---:|
| 3205 kHz | 11.535 dB | 12.768 dB | 0.547 / 0.027 | −0.011 / −0.048 |
| 6140 kHz | 11.535 dB | 12.743 dB | 0.547 / 0.001 | −0.011 / −0.089 |

The model followed some changes in the mean of the 32 log-band magnitudes. Its synthesized waveform showed essentially zero rank correlation with reference frame RMS. Both independent ordered estimates produced the same spectrum and waveform hashes on this passage. The shuffled controls use the available frames of each receiver's entire capture, including frames outside the passage, so their candidate pools differ.

The historical stock-decode calibration gave low-band spectral distances of **3.516 dB at 25%** and **10.488 dB at 75%** additional random erasure, with all preceding decoder history preserved. Both ordered estimates scored **above 75% equivalent erasure**. The audio quality target remains unmet. The comparison used the original programme reconstruction: 150 frames of this passage were text-supported and 450 historically inferred, with external recordings used during the original analysis. It provides a fixed comparison waveform for this passage. It does not independently certify the clear broadcast words. [Historical programme and frame evidence](../../../../docs/november-2026.md) · [Per-draw results](receipt.json)

## Reproduction

Use the three A1 music donors from the [registered music study](../music-spectrum/README.md), the stock EVS binaries under `work/evs_gcc_independent/`, and the two original 06:17:22 UTC IQ WAVs from the [public sample release](https://github.com/skgsara/kcbs-drm/releases/tag/samples-2026-11-28). Place the WAVs in `work/dec01-iq/nov27-research/` and generate each native projection in its own new directory with the project’s patched Dream build. The scoring command also works with the two existing single-frequency replay directories.

```sh
d=work/dec01-iq/nov27-research
python scripts/receive_drm_iq.py "$d/KCBS2_20261127T061722Z_3205kHz_IQ.wav" "$d/rf-3205"
python scripts/receive_drm_iq.py "$d/KCBS2_20261127T061722Z_6140kHz_IQ.wav" "$d/rf-6140"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B \
  examples/dec01/direct-acoustics/on-air-music-quality/evaluate.py \
  --native "$d" --output work/dec01-iq/nov27-on-air-music-replay.json
```

The predictor consumes one native projection at a time and holds its acoustic estimates in memory. It can emit a frame after the following two slots arrive. The separate scoring stage opens the published comparison stream only after both estimates are complete. It verifies the original 16 kHz PCM checksum with the historical decoder's delay compensation disabled. Spectral scoring and every calibration draw use the same ordinary 32 kHz decoder timeline as A1. Each 20 ms score uses a Hann-windowed FFT and the 50 Hz to below 8 kHz bins. All 600 reference frames passed A1's −60 dBFS activity threshold. The stock calibration uses Linux anonymous memory files; the scorer writes no candidate listening files. [IQ-only predictor](predict.py) · [Offline scorer](evaluate.py)
