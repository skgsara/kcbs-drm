# Does more Korean speech and phonetic supervision improve IQ-only synthesis?

The model trained on 120 nominal minutes of Korean speech improved **21 of 24** forced-SWB FLEURS readings. Its paired median eSTOI gain was **0.00710** (95% bootstrap interval 0.00410–0.01015). KSS stayed level, and both real November 28 passages lost intelligibility score. The candidate scored **0.24879 and 0.19875** where the released receiver scored 0.26131 and 0.20726. The new training method fails the deployment criteria. [Study registration](protocol.md) · [Acoustic scores](results.json)

| Model and donor-selected strength | KSS, 32 readings | FLEURS, 24 readings | Seoul, 8 speakers | Nov 28, 57–76 s | Nov 28, 95–114 s |
|---|---:|---:|---:|---:|---:|
| Released receiver | 0.3972 | 0.3217 | 0.3116 | 0.2613 | 0.2073 |
| 16-minute phonetic supervision, 0.25 | 0.3979 | 0.3252 | 0.3142 | 0.2535 | 0.2031 |
| 120-minute spectral supervision, 0.25 | 0.3986 | 0.3251 | 0.3138 | 0.2560 | 0.2041 |
| **120-minute phonetic supervision, 0.50** | **0.3973** | **0.3258** | **0.3101** | **0.2488** | **0.1988** |
| 120-minute displaced phonetic supervision, 0.25 | 0.3976 | 0.3276 | 0.3127 | 0.2545 | 0.2035 |
| Fixed full-strength phonetic model, 1.00 | 0.3861 | 0.3126 | 0.2855 | 0.2297 | 0.1851 |

Each of the first three columns reports a median over each model's whole-reading or whole-speaker scores. For the same individual observations, paired differences against the released receiver were −0.00001 on KSS (16/32 improved, 95% interval −0.00568 to 0.00435), +0.00710 on FLEURS and −0.00217 on Seoul (3/8 improved, −0.00657 to 0.00363). Only FLEURS had positive paired differences against all three training controls. The two fixed passages exceeded their own five-second AM shifts of −0.00892 and −0.00938. None of the 64 authored observations or two broadcast passages reached 0.60. All eight Seoul levels stayed within ±6 dB, and the largest candidate preclipping fraction was 0.3223%. A fresh scoring run reproduced the entire result file byte for byte. [Full file and per-observation checks](results.json)

The large fits drew 205,844 distinct center positions and the small fit drew 47,369, each from 307,200 equal-rate optimization draws. The models' clean-spectrum acoustic probes were better than a fixed donor marginal on the independent calibration intervals. The mean three-family relative entropy was 0.8023 nats for the large probe against 1.0291 for its marginal, and 0.8576 against 1.0311 for the small. Donor-calibration eSTOI improved from 0.30823 for the released waveform to 0.31224 for the large candidate. Those calibration gains did not transfer to the two on-air comparisons. [Independent loss and gradient checks](numerical-check.json) · [Donor calibration and fit hashes](training.json)

## Compare models at the same playback strength

In an independently registered comparison after donor calibration and before the primary scores, all four models used strength 0.50. The full candidate then beat the 16-minute model and the displaced-teacher model in each authored cohort and both real passages. Against large spectral-only training the advantage was less consistent. The table shows the candidate minus each comparison, paired by observation. All 44 WAVs reproduced in a second pass after isolating the standalone scorer's imports. [Equal-strength registration](matched-dose.md) · [Paired scores](matched-dose.json)

| Candidate minus control at 0.50 | KSS | FLEURS | Seoul | Nov 28, 57–76 s | Nov 28, 95–114 s |
|---|---:|---:|---:|---:|---:|
| 16-minute phonetic model | +0.00559 | +0.00117 | +0.00091 | +0.00615 | +0.00252 |
| 120-minute spectral-only model | −0.00120 | +0.00128 | +0.00101 | +0.00092 | −0.00004 |
| 120-minute displaced-teacher model | +0.00254 | +0.00267 | +0.00318 | +0.00451 | +0.00147 |

The equal-strength comparison supports modest gains from a larger donor set and correct teacher timing within this model family. None of the four models surpassed the released receiver on either passage at that strength.

## Phonetic evidence in the delivered waveform

A separate pass of the frozen Korean recognizer measured onset, vowel and coda probabilities on each delivered 32 kHz track. The following values are mean three-family KL divergence in nats against the authored stock or correctly timed broadcast AM reference. Lower is better. Authored rows summarize the recording-wise scores. The last column moves the candidate two seconds inside each recording or passage. This test addresses the acoustic probabilities measured by the teacher, independently of waveform eSTOI.

| Speech group | Released receiver | Large spectral-only model | Large phonetic model | Phonetic model, wrong time |
|---|---:|---:|---:|---:|
| KSS | 1.96791 | 1.92161 | 1.96831 | 2.43503 |
| Forced-SWB FLEURS | 1.89456 | 1.84980 | 1.81871 | 2.23696 |
| Nov 28, 57–76 s | 2.06173 | 2.01242 | 1.98916 | 2.10709 |
| Nov 28, 95–114 s | 2.10997 | 2.07107 | 1.96252 | 2.15431 |

The received waveform's phonetic probabilities more closely tracked the reference on FLEURS and both real passages, including improvement over the large spectral-only model. KSS missed that criterion. Neither prespecified route to a new unprompted word-recognition test opened. The study identifies specific changes in acoustic probabilities and does not assign any broadcast words. An independent formula check reproduced 1,044 category scores to within 3.25 × 10⁻¹⁴. [Phonetic measurement and controls](phonetic-results.md) · [Recognition decision](recognition/README.md)

Two independent November 28 IQ demodulations identified service A00002 and produced the same 14,840 consecutive 20 ms words. All six WAVs, including the 9,497,600 signed samples of the full candidate, reproduced byte for byte. The isolated receiver accessed one IQ recording and fixed runtime files. Its access check denied other recordings, stock PCM, teacher files and donor features. The two independently repeated fits also reproduced every filter and probe weight. [Verification and waveform fingerprints](verification.json)

## Training and timing

Sixteen speakers from the OpenSLR 113 Seoul Corpus supplied 128 minutes across 32 independently reset four-minute EVS streams. The large fit could draw from 120 nominal minutes and the small fit from 16. Both used the same speakers, receiver architecture, initialization, optimizer and number of updates. A different 30 seconds per speaker supplied calibration. No KSS, FLEURS, Seoul validation or broadcast example entered model selection. Training used stock audio and the 22 observed codec octets. Test-time inputs come from received octets and the waveform synthesized from them. [Source recordings and encodings](donor-protocol.md) · [Data verification](donor-streams.md)

The complete stock waveform served as the input to a fixed public Korean CTC speech recognizer. The teacher returned probabilities over 19 onset, 21 vowel and 28 final-consonant categories on a 20 ms grid. A small differentiable model learned to approximate those probabilities from local stock spectral envelopes. During equalizer training it supplied a loss on the corrected spectrum. Each training batch also matched the true spectral shape and changes between successive words. No word sequences were used for synthesis. The equalizer has 402 input features, one hidden layer of 96 units and 23 outputs that shape the broad spectral envelope. A matched large model used only the spectral objective. A second control shifted the teacher targets by two seconds within each donor block. [Teacher and independent calibration](teacher.md) · [Network and objective](network.py) · [Training](train.py)

A donor-only audit showed that changing words immediately after a fitting segment changed two feature rows beyond the original ten-word guard. The small and large internal training boundaries were therefore rerendered from physically truncated input. The teacher also reset at the fit/calibration boundary and at the end of the small model's minute. An already queued preliminary small fit finished during the repair. It was set aside before any held-out synthesis, and the receiver checks the revised registration hash before it will load weights. [Boundary amendment](fit-boundary.md) · [Prefix construction](boundary.py)

Score all 32 KSS and 24 FLEURS recordings against their exact signed stock waveform on the original clock, and each of the eight unseen Seoul speakers over the complete 60-second programme. KSS contains native 44.1 kHz Korean from one reader. The FLEURS recordings originated at 16 kHz and used the prior controlled change forcing the encoder to select SWB. The two real 19-second November 28 passages use the fixed historical AM alignment and five-second wrong-time control. The source WAV for all eleven programmes had to reproduce the published released hash. [Acoustic scorer](score.py) · [Post-seal phonetic scoring registration](phonetic-metric.md)

## Replay

Run from the repository root with the pinned receiver and project Python. With the fitted weights present, the following runs the research receiver on real broadcast IQ and a new destination. It expects an uninterrupted set of recovered 20 ms slots.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
PYTHONPATH=work/dec02-spectrum/vocoder-tools \
/workspace/.venv/bin/python -B examples/dec01/direct-acoustics/acoustic-posterior/receiver.py iq \
  work/dec02-spectrum/simulcast-validation/6140-iq.wav \
  work/dec02-spectrum/acoustic-posterior/new-radio-run
```

The study starts from the local archive and earlier open encoder fixtures used in the source study. Prepare donors via `donors.py`, then extract `features.py --wait` and `boundary.py`. The acoustic categories used for training are prepared separately by `teacher.py benchmark`, `teacher.py part-0`, `teacher.py part-1`, `teacher.py small` and `teacher.py seal` using the pinned local ONNX environment. Fit `train.py small` and `train.py large` before `receiver.py forecast`. Each script uses fresh destinations for its outputs. The verification harness uses the normal IQ command while denying access to teacher, stock, AM and other recordings in the Python process, with offline Dream demodulating the named IQ. [Receiver](receiver.py) · [Isolated IQ replay](replay_check.py) · [Fit and RF verifier](verify.py)
