# Local and continuous broadcast speech after station correction

Across a continuous minute of the November 28 broadcast, the station receiver scored **0.3010 eSTOI** against the independently received AM with the acoustic graph and **0.2958** with the bundled models. Advancing the AM by either five or ten seconds put both scores below zero. The signed receiver waveforms had been independently reproduced from the single 6140 kHz IQ before evaluation. [Isolated replays](../../envelope-diagnostic/station-adaptation/isolated/README.md) · [Protocol](protocol.md)

| November 28 DRM time 54–114 s | Weighted AM | Lower sideband | Upper sideband | Weighted AM +5 s | Weighted AM +10 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Graph-assisted station speech | .3010 | .2936 | .2995 | −.0136 | −.0056 |
| Bundled station speech | .2958 | .2876 | .2938 | −.0111 | −.0070 |

The same [37 predefined two-second windows](../README.md) covered 74 seconds of the 79 independently timed seconds. Across all 37, neither receiver reached **0.60** against either AM sideband. Window 42–44 s had the highest smaller-side score in both. The graph profile reached .4072 on the lower sideband and .4104 on the upper. The bundled profile reached .4087 and .4105. Thirteen graph-profile windows and fifteen bundled windows met the joint activity and reference-agreement criteria. On all 37 windows for each receiver, the smaller of the two in-time sideband scores exceeded its displaced values at both +5 s and +10 s. These timing comparisons and the five positive AM word checks use the same independently recorded 6100 kHz signal. [Per-window scores and controls](results.json) · [Blind Korean word checks](../../bundled-harmonics/station-transfer/README.md)

Run from the repository root with the two original broadcast IQs, the registered previous receivers and the frozen bundled prediction available in their documented work directories.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python \
  python -B examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/quality-windows/station/measure.py
```
