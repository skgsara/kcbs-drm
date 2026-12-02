# Speech modulation from received excitation changes

Changes in the directly received excitation fields improved 28 of 32 held KSS readings and all 24 FLEURS readings. Both independently timed November 28 broadcast passages scored lower. On the full AM reference, the current and experimental waveforms scored **0.3033 and 0.3010** at 57–76 s and **0.2578 and 0.2552** at 95–114 s. The lower sideband gave the same direction on both passages. The current receiver remains the better tested broadcast waveform. [Predeclared comparison](protocol.md) · [Complete numerical results](results.json)

Eight minutes of source-separated Seoul studio speech supplied paired IQ projections and stock reference audio. At each 10 ms step the model reads the gain constraints of two native 5 ms subframes, the transmitted innovation energy and the GENERIC error-concealment class when available. Three complex regressions estimate the movement of 15 speech-band levels at 2–4, 4–8 and 8–16 Hz. They first subtract the modulation predicted from the carrier alone from both field features and training targets. The remaining field changes predict a correction to the signed carrier. The fitted ridge projections allow a residual association with the carrier. The separate [carrier-only filter](../../../../contextual-speech/modulation-transfer/README.md) used no transmitted excitation measurements. [Training and synthesis](forecast_fields.py) · [Weights](model.npz)

| Held material | Ordered versus baseline, paired eSTOI | Ordered versus rotated | Scope |
| --- | ---: | ---: | --- |
| KSS | +0.00256 | +0.00500 | 32 readings, median |
| FLEURS | +0.00407 | +0.00562 | 24 readings, median |
| Full AM, 57–76 s | −0.00237 | −0.00199 | 19 s |
| Full AM, 95–114 s | −0.00258 | −0.00153 | 19 s |
| Lower AM sideband, 57–76 s | −0.00191 | −0.00142 | 19 s |
| Lower AM sideband, 95–114 s | −0.00209 | −0.00122 | 19 s |

None of the 56 readings reached 0.60 eSTOI. Across the four other November 28 passages the duration-weighted change was −0.00079 against full AM and −0.00087 against the lower sideband. All six experimental WAVs passed the headroom and silence checks. Rotating the physical field sequence on an authored recording changed its estimated gain schedule by a mean **1.083 dB**. Independently randomizing all 163,240 unreceived octets in the complete broadcast projection left the measured features identical. Inserting a one-word gap and processing the isolated 7,420-word neighboring segment reproduced its within-segment gain schedule. [Signed waveform seals](forecasts.json) · [Mask, gap and signed-unity checks](verification.json)

An additional analysis measured the change in the signed waveform's 2–16 Hz modulation. It correlated **0.973** with the requested per-band corrections on the two broadcast passages. The correlation between that realized change and the correction indicated by the independent reference was **0.018** for full AM and **0.010** for the lower sideband. The corresponding correlations on the two held studio corpora were **0.151** and **0.234**, where modulation error fell 2.15% and 3.68%. The complete synthesis transferred the requested movement into the broadcast waveform. The learned movement had little association with the movement needed on those passages. This follow-up used the known evaluation material after measuring eSTOI. [Diagnostic design](diagnostic-protocol.md) · [Band-modulation measurements](diagnostic.json)

From the repository root, prepare the [earlier pinned studio and held recordings](../estimator/README.md) and run the following in the project's scientific Python environment.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/modulation-transfer
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/forecast_fields.py"
python -B "$study/score_fields.py"
python -B "$study/verify.py"
python -B "$study/diagnose_transfer.py"
```
