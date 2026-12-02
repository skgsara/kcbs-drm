# How much speech quality is lost in INACTIVE words?

The public EVS coder marked 617 of the 3,950 received words in the six registered November 28 windows as INACTIVE. Only 17 of those 617 words (2.8%) had simultaneous upper- and lower-sideband energy above the existing programme-activity thresholds. The equivalent share among other received words was 2,876 of 3,333 (86.3%). Concentrating an independently measured 15-band correction on the INACTIVE spans recovered only 1.5–4.8% of the available whole-passage eSTOI gain in the two main passages. The missing INACTIVE examples in the original seven donors offer little leverage on the first passage under this intervention. [Archive mode mismatch](../README.md) · [Preregistered test](protocol.md) · [All per-passage results](results.json)

The station waveform was regenerated and matched its previously sealed signed digest. The DRM input is the November 28 6140 kHz recording. A separate 6100 kHz recording supplied the timing and band-energy guide for this offline test. The first direction took 15 measured band levels every 10 ms from the upper sideband and scored against the lower, then the roles were exchanged. Both sides came from the same AM capture. The independent check on the weighted AM signal and the established clock alignment were repeated. The earlier envelope oracle tested pitched words versus their complement. GSC studies decoded the physical energy fields on INACTIVE branches. Neither earlier experiment measured this particular conditional correction on the station waveform. [Station waveform and reference checks](../../../../quality-windows/station/README.md) · [Earlier envelope oracle](../../../README.md) · [GSC field study](../../../../../../gsc-inactive-spectrum/README.md)

All table entries after the baseline are **changes in whole-passage eSTOI**. The other-mode control has the identical number and distribution of contiguous 10 ms run lengths on each panel. A positive value in the 5 s column measures the effect of using the guide five seconds ahead at the same INACTIVE positions.

| DRM passage, s | Guide → score | Station baseline | INACTIVE gain | 5 s guide | Other-mode gain | All-supported gain |
|---|---|---:|---:|---:|---:|---:|
| 57–76 | Upper → lower | .31695 | +.00501 | −.00191 | +.05201 | +.34303 |
| 57–76 | Lower → upper | .31450 | +.00517 | +.00057 | +.05599 | +.34762 |
| 95–114 | Upper → lower | .27394 | +.01707 | −.00065 | +.03151 | +.36193 |
| 95–114 | Lower → upper | .27655 | +.01766 | −.00185 | +.02827 | +.36560 |

The aligned INACTIVE guide beat its displaced counterpart on both passages in both directions. The first passage missed the registered +.010 absolute gain. On the four secondary passages, the duration-weighted gains were +.01271 with the upper guide and +.00796 with the lower guide. Equal-count other-mode gains exceeded INACTIVE gains on all six passages in both directions. These fixed controls support the decision to leave a dedicated INACTIVE donor fit unevaluated. The experiment used the actual reference to assess potential headroom. It did not recover a new parameter from the DRM signal. [Numeric decision and shifted controls](results.json)

## Reference activity in received words

The activity threshold on each sideband was 25 dB below the 95th percentile of 20 ms RMS across these six windows, as in the existing quality-window study. Correlation measures mean-centred agreement of the independent sideband demodulations inside a word. The table's final column adds a correlation requirement above 0.70 to both level requirements. This detects shared modulation and cannot by itself identify speech or certify silence below threshold. [Previous threshold definition](../../../../quality-windows/station/measure.py) · [Per-mode levels, correlations and word counts](results.json)

| DRM time, s | INACTIVE words | Above both sideband thresholds | Above both and correlated |
|---|---:|---:|---:|
| 6–12 | 31 | 0 | 0 |
| 38–51 | 129 | 2 | 2 |
| 54–57 | 16 | 0 | 0 |
| 57–76 | 130 | 5 | 2 |
| 76–95 | 202 | 5 | 4 |
| 95–114 | 109 | 5 | 5 |
| Total | 617 | 17 | 13 |

All 3,950 native words were present and every baseline 10 ms halfword contained at least one nonzero sample. Median INACTIVE levels on each side lay 9–14 dB below its activity threshold across these windows. Non-INACTIVE medians lay at least 14.6 dB above. The independent sideband agreement check was met by 2,051 of 3,333 non-INACTIVE words after both activity tests. The experiment changed samples only within physically eligible halfwords and preserved each signed 32 kHz input sample outside them. No INACTIVE-only output sample required clipping. The evidence includes hashes and integer comparison counts for all 72 synthesized controls and candidates, and no reference-guided audio is retained. [Native projection and signed integrity receipts](results.json)

Run in the project's Python environment from the repository root with the archived station waveform inputs, the public EVS source, and the verified AM reference available.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation/encoder-mode-calibration/inactive-oracle
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python \
    /workspace/.venv/bin/python -B "$study/diagnostic.py"
```
