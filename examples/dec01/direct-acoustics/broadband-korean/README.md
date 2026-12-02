# Training a Korean speech envelope predictor on actual broadband recordings

Common Voice 17 Korean supplied 167 archived MP3s from eight anonymous participant accounts, totaling 902.16 seconds. Their stored sampling rate is 32 kHz. A source-band measurement and the stock encoder's transmitted bandwidth distinguish microphones with usable upper-frequency content. Separate corpora supply the evaluation voices. Across anonymous public collections, an individual's identity cannot be matched independently. [Selection and license](source-protocol.md) · [Pinned source hashes and per-file power](sources.json)

Six of the eight accounts passed both predeclared broadband conditions, including measurable 8–15 kHz energy in active speech. Five of these participants' natural stock streams signalled SWB throughout; the sixth signalled SWB on 73.84% of words. The other two signalled SWB on 2.15% and 2.80%. Overall, 33,690 of 46,696 words (72.15%) signalled SWB. The earlier 16-speaker Seoul trajectory crop already signalled SWB on 90,982 of 96,000 words (94.77%). Across the entire 240 seconds of each of those original donors, the figure was 180,982 of 192,000 (94.26%). This experiment changes the corpus, measured input bandwidth, regression and synthesis method together; their individual effects cannot be separated. [Natural bandwidth and active-speech measurements](natural.json) · [Independent prior mode census](seoul-bandwidth.json)

The estimator starts from the calibrated shipping receiver. A bidirectional GRU predicts the movement of eleven smooth spectral-shape coefficients using the received mode, spectral, pitch, gain and innovation evidence and the spectrum of the existing IQ estimate. It applies the correction on the original complex phases and normalizes each window to its original power. Evaluation compares the ordered change to a static correction by transmitted mode and a correction shuffled within the same mode and half-word position. Stock speech is a training target and a post-inference scoring reference. The AM comparison uses its published offset and never enters synthesis. [Frozen protocol](protocol.md) · [Source and waveform preparation](study.py) · [Recurrent regression](recurrent.py)

The programme-level test comprises 32 natural superwideband KSS readings from a separate narrator, 24 forced-SWB FLEURS readings derived from 16 kHz recordings, eight other Seoul interviewees and the two fixed November 28 AM comparison intervals. The number of Korean speakers in the FLEURS test cohort is undocumented. Only complete, physically observed word intervals enter the predictor. The model scores estimates separately from complete programme decoding.

## Measured transfer

The ordered model reduced the delivered low-frequency spectral-envelope error on 62 of 64 authored evaluation items. Its eSTOI fell on all three cohorts and both real radio passages. The model missed the registered receiver-quality gate and remains a research result. [Primary acoustic scores](acoustic.json) · [Measured envelope errors](shape.json)

| Test | Released eSTOI | Candidate eSTOI | Median paired eSTOI change | Median paired spectral-shape error reduction |
|---|---:|---:|---:|---:|
| Natural KSS, 32 utterances | 0.3972 | 0.3765 | −0.0199 | 0.317 dB (30/32) |
| Forced-SWB FLEURS, 24 utterances | 0.3217 | 0.3197 | −0.0021 | 1.883 dB (24/24) |
| Seoul, eight other speakers | 0.3116 | 0.2992 | −0.0130 | 0.393 dB (8/8) |
| November 28 AM, 57–76 s | 0.2613 | 0.2385 | −0.0228 | — |
| November 28 AM, 95–114 s | 0.2073 | 0.1836 | −0.0236 | — |

Subtracting each utterance's temporal mean gave median movement-error reductions of 0.325, 0.348 and 0.397 dB in KSS, FLEURS and Seoul. Ordered changes also beat the per-mode shuffled correction on spectral shape by 0.297, 0.335 and 0.451 dB. The shuffled correction outscored the ordered correction on eSTOI in all three cohorts. Maximum full-programme saturation was 0.339%. Both radio comparisons stayed above the five-second wrong-time control; no released or candidate item reached 0.60. [Secondary registration](shape-check.md) · [All matched and wrong-time scores](acoustic.json)

A separate donor-only diagnostic supplied the exact smooth stock envelope to the same filter on seconds 30–50 of each training speaker. Median paired eSTOI rose by 0.185 across all eight accounts; six improved and two had no eligible SWB frames in that strip. The frozen learned correction gave −0.0011 and shuffled true information gave −0.0054. This identifies room for improvement in estimation while keeping the shipping phase, gain rule and filter fixed. [Diagnostic registration](donor-ceiling.md) · [Per-speaker diagnostic results](donor-ceiling.json)

A second training process reproduced every model weight from the donor features, and all 44 independent renderings matched the original signed WAV files byte-for-byte. The stock test references and matched AM were used only after the first complete forecast seal. [Training](training.json) · [Forecast seal](forecasts.json) · [Replay](replay.json)

For comparison-only studies, `donor_waveforms.py` exports each training speaker's released signed PCM, projected direct octets and exact clip sample intervals. The eight streams are authored EVS word projections. A fresh export produced [the source-only inventory](donor-waveforms.json).

## Reproduction

Run from the repository root with NumPy, SciPy, libsndfile, scikit-learn and the registered receiver/Dream/EVS artifacts. Use a new broadband-korean work tree or move an earlier result aside, since the scripts retain each seal. Donor preparation reads audio files, hashes and the published speaker IDs. Held-out inference reads only the pinned IQ-derived projections and the frozen model. The acoustic scorer checks every sealed receiver WAV before accessing the scoring references.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
s=examples/dec01/direct-acoustics/broadband-korean
w=work/dec02-spectrum/broadband-korean
python -B "$s/prepare_sources.py" --out "$w/donors"
python -B "$s/study.py" selfcheck
python -B "$s/study.py" prepare
python -B "$s/native.py"
python -B "$s/study.py" train
python -B "$s/study.py" forecast
python -B "$s/replay.py"
python -B "$s/score.py" --out "$w/acoustic.json"
python -B "$s/shape_score.py" --seal-sha256 6241dd8b02ac83ec1a52c3052c0d668157121e34ec083dd4aa5376c08c28076d --out "$w/shape.json"
python -B "$s/donor_ceiling.py" "$w/donor-ceiling.json"
python -B "$s/seoul_bandwidth.py" "$w/seoul-bandwidth.json"
```
