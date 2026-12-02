# Prospective test on 16 excluded artists

Turning the locally estimated harmonic phase by +90° improved nine of 16 source-excluded artists. Its paired median gain over the current signed receiver was **0.0043 dB**, with a 95% artist-bootstrap interval of **−0.0021 to +0.0067 dB**. The largest single-artist deterioration was 0.0576 dB. The mean across artists worsened by 0.00016 dB. The separately frozen narrow quality margin passed. The directional improvement criterion failed. [Signed hashes frozen before stock evaluation](forecasts.json) · [Artist-level measurements](results.json)

The opposite quadrature sign performed better on ten artists. The candidate's median relative to that control was −0.0046 dB, with a 95% interval of −0.0070 to +0.0004 dB. The signed baseline reproduced the established receiver on all 16 pieces before reference comparisons. None of the test artists was used to fit the acoustic models. [Preregistered thresholds](protocol.md) · [Original artist selection](../../../protocol.md)

Run the complete two-stage experiment with the parent study's held artist inputs and verified stock files installed. The program stores all three signed forecasts in RAM until their hashes are sealed, then compares them with intact stock EVS at the native frame times. [Reproduction code](studio.py)

```sh
study=examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/quadrature-studio
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/studio.py"
```
