# Predicting broad speech-spectrum trajectories from received EVS fields

The model reduced error in the first 24 mel cepstral coefficients on three independent Korean speech cohorts. **Speech intelligibility scores fell on all three and on both fixed November 28 broadcast passages.** The two broadcast eSTOI scores were 0.249 and 0.201. The released receiver scored 0.261 and 0.207. The model stays in the research directory. [Registered criteria](protocol.md) · [Acoustic results](acoustic.json)

## Test on received audio

All numbers are eSTOI against the reference. The first three columns of observations contain the median of the per-reading or per-speaker scores. The two fixed broadcast passages use the previously published AM alignment for offline scoring. The final row uses the median of the paired differences in the first three columns.

| Audio estimate | KSS, 32 readings | Forced-SWB FLEURS, 24 readings | Seoul, 8 speakers | Nov 28, 57–76 s | Nov 28, 95–114 s |
|---|---:|---:|---:|---:|---:|
| Released speech model | 0.3972 | 0.3217 | 0.3116 | 0.2613 | 0.2073 |
| Uncorrected Vocos | 0.3985 | 0.3184 | 0.3125 | 0.2609 | 0.2074 |
| Fitted local regression, static terms only | 0.3819 | 0.3012 | 0.2866 | 0.2497 | 0.2071 |
| **Fitted trajectory** | **0.3854** | **0.3047** | **0.2866** | **0.2486** | **0.2012** |
| Within-mode shuffled trajectory | 0.3726 | 0.2932 | 0.2781 | 0.2494 | 0.1939 |
| Trajectory minus release, paired | −0.0137 | −0.0161 | −0.0221 | −0.0128 | −0.0060 |

None of the 64 authored comparisons reached 0.60. Seven of eight Seoul voices met the registered ±6 dB level criterion. Speaker s40 measured −6.132 dB against stock. The largest preclipping fraction over the eleven complete candidate WAVs was 0.1901%, below the 1% limit. The time-dependent regression exceeded its matched static and shuffled controls on paired medians in all three authored cohorts. It missed the required gain over the released receiver in every cohort and passage. That outcome closed the preregistered recognition gate, so this trial assigns no new Korean words. A full independent replay of the acoustic scorer, including eight new stock decodes, reproduced the score file byte for byte. [Recognition decision](lexical/gate.json) · [Verification](verification.json)

## Which part of the target improved?

The [stock-informed experiment](../vocoder-spectrum/information/README.md) found that supplying the first 24 true mel cepstral coefficients at the right time restored 40 KSS and 68 FLEURS words. Here the target-error check used the actual predicted, strength-limited mel input to the vocoder. The complete stock decode was available only to the scorer. Each table entry gives the uncorrected IQ-derived error followed by trajectory error. Lower values indicate closer agreement with stock. Seoul entries are the median of the eight per-speaker RMS errors.

| Root mean square error on active hops | KSS | Forced-SWB FLEURS | Independent Seoul |
|---|---:|---:|---:|
| Coefficient 0, overall log level | 8.084 → 4.300 | 10.153 → 7.062 | 6.599 → 5.137 |
| Coefficients 1–23, spectral shape | 2.077 → 1.878 | 2.558 → 2.261 | 1.756 → 1.538 |
| One-hop change of coefficients 1–23 | 1.011 → 0.963 | 0.928 → 0.892 | 0.867 → 0.816 |

This aggregate coefficient-error reduction did not reproduce the intelligibility benefit of the true envelope. The target metric precedes waveform synthesis and final level anchoring. The observed difference does not identify which stage limits further gains. [Target definition and active-hop rule](cepstral-check.md) · [Per-source target error](cepstral.json)

## Training and inference

Training used minutes 4–6 of the 16 OpenSLR 113 recording-2 donors previously reserved for method development. Each supplied 100 seconds for fitting and 20 seconds for donor-only uncertainty estimation. Boundary exclusions and subsampling left 49,760 fit hops and 7,312 calibration hops. The 96,000 donor codec frames included 90,982 SWB and 5,018 WB frames. The model fit excluded the KSS narrator, FLEURS, all eight evaluation speakers and both broadcast passages. These established test sets have appeared in earlier experiments. KSS contains natural 44.1 kHz recordings by one narrator, downsampled to the 32 kHz EVS input rate. The FLEURS source had a 16 kHz sample rate before the public local encoder was forced to select SWB. [Donor register](donor-protocol.md) · [Source inventory](../speaker-diversity/training-sources.json)

The predictor takes 308 quantities derived from the physically received 22 octets and the released receiver waveform. They describe the current broad spectrum, its changes, the EVS mode, neighboring acoustic fields and the mel hop's position in the 20 ms word. The 20-component Gaussian mixture of local linear regressions predicts 24 static errors and 48 first- and second-difference terms. It converged in 27 EM iterations. Maximum-likelihood parameter generation then solves a banded least-squares problem over the sequence. A check against a dense solution measured a maximum absolute difference of 6.0 × 10⁻¹⁵. The synthesizer uses the frozen IQ-derived Vocos phase and tracks the original estimate's power over 129 hops. Only received octets and fixed receiver/model resources enter the stand-alone inference path. [Fit](fit.py) · [Projection and inference](predict.py)

## Reproduce from November 28 IQ

From the repository root, with the study's donor weights and pinned offline Dream and Vocos resources present, this command recreates the complete output from the 6140 kHz IQ WAV. Pass a fresh output directory. The research replay requires a contiguous received run. It emits a reception report, the released WAV and the four registered synthesis arms.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
PYTHONPATH=work/dec02-spectrum/vocoder-tools \
/workspace/.venv/bin/python -B examples/dec01/direct-acoustics/spectrum-trajectory/replay_iq.py \
  work/dec02-spectrum/simulcast-validation/6140-iq.wav \
  work/dec02-spectrum/spectrum-trajectory/another-radio-replay
```

The fresh demodulation found service A00002 and received 744 MSC rows, 2,976 CRC-valid packets, 742 assigned units and 247 complete counters. It rendered 14,840 consecutive native 20 ms speech words, or 296.8 seconds. All five WAVs matched the frozen forecast byte for byte. The candidate emitted 9,497,600 mono samples at 32 kHz, with 393 samples clipped. The AM recording was opened only by the offline scorer. [Standalone IQ replay](replay_iq.py) · [RF, model, forecast and independent score hashes](verification.json)

For a fresh full study with the existing source and stock archives, use the project Python, the same thread settings and the same ONNX environment. Run `prepare.py`, `fit.py`, then `predict.py solver-check` and `predict.py forecast` in this directory from the repository root. Each creates new work files and requires an unused destination for its outputs. Run `evaluate.py --output <new-score.json>` on the frozen forecast and `lexical/validate.py --acoustic <new-score.json> gate <new-decision.json>`. The independent rerun reproduced the model and fit manifest byte for byte. A full second forecast reproduced all 55 WAVs after a missing import in manifest writing was corrected. No target was opened before that second forecast was sealed. The compact verification receipt covers each WAV hash, the independently rendered signed donor samples, and the repeat fit and scoring digests. [Donor preparation](prepare.py) · [Offline acoustic scoring](evaluate.py) · [Receipt verifier](verify.py)
