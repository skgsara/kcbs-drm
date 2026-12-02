# Subband power and the timing of directly received speech onsets

The new correction met every level and clipping criterion. It improved eSTOI over the calibrated receiver for **8/8 Seoul interviews**, **25/32 natural KSS utterances** and both fixed November 28 broadcast passages. Its median paired gains were +0.00596 on Seoul and +0.00307 on KSS. The latter missed the registered +0.005 threshold. Direct onset timing contributed less than 0.001 over the matched shuffle in both cohorts. All 32 KSS utterances were spoken by one person. No evaluated item or broadcast passage reached 0.60. [Predeclared protocol](protocol.md) · [Six-arm per-item results](results.json)

| IQ-only postfilter | Median paired gain, 8 Seoul speakers | Median paired gain, 32 KSS sentences | 57–76 s AM eSTOI | 95–114 s AM eSTOI |
|---|---:|---:|---:|---:|
| Packaged waveform-speech receiver | 0 | 0 | 0.26131 | 0.20726 |
| Earlier 5 ms correction | +0.00472 | +0.00497 | 0.26445 | 0.20896 |
| Static smoothing in six bands | +0.00320 | +0.00459 | **0.26852** | **0.21251** |
| Smoothing conditioned on mode and spectrum | +0.00567 | +0.00272 | 0.26566 | 0.20917 |
| Onset-weighted physical candidate | **+0.00596** | +0.00307 | 0.26556 | 0.20951 |
| Matched shuffle of physical increment | +0.00542 | +0.00347 | 0.26511 | 0.20945 |

The unchanging six smoothing coefficients, fitted with equal weight per donor, exceeded the physical model on **both real passages and 23/32 KSS utterances**. Static smoothing still uses the estimated signal's time-varying six-band spectrum and direct mode eligibility. Its absolute five-second-shifted AM scores were −0.00486 and −0.01196. The candidate's fixed and shifted scores were 0.26556/−0.00333 and 0.20951/−0.01064. Its median paired advantage over the timing shuffle was +0.00044 on Seoul and +0.00038 on KSS. The registered minimum was +0.001. The results support suppressing excess fast modulation. They do not establish that preserving the precise timing of the extra physical onset features materially improves playback across these sources. The receiver remains an acoustic estimator. [Primary receipt](results.json) · [Earlier modulation-error measurement](../README.md)

## Level, locality and checks

The candidate changed whole-track RMS by −0.072 to −0.114 dB from the packaged waveform across ten source clocks. Its eight Seoul levels ranged from −5.87 to +1.65 dB relative to stock. Its 32 KSS levels ranged from −3.89 to +5.30 dB. The largest newly clipped fraction among any scored KSS utterance was 0.796%. The physical correction and its matched controls keep the sum of squared **analysis coefficients** within each eligible 80 ms group and frequency band. The largest relative error across all candidate recordings was 1.01 × 10⁻¹⁵. Coefficients retain their input phase. Overlap-add changes the final continuous waveform across the support of the affected 20 ms windows. The additional future-input requirement is at most 145 ms relative to already delivered PCM, including the centered deviation, grouped normalization and analysis/synthesis overlap. [Implementation](local_power.py)

An independent calculation used explicit Fourier sine and cosine matrices and scalar accumulation. All 44,160 signed output samples and the one clipped location matched. On a synthetic block transition, measuring the output spectrum again gave −1.249 to +0.239 dB changes in the locally normalized bands. The 1,808 changed PCM samples outside the selected 5 ms subframes were all within the overlapping analysis windows. These checks distinguish the exact coefficient-domain result from the delivered audio. [Verification](check_power.py) · [Numerical checks](checks.json)

The twelve original donor IQs supplied 91,292 eligible subframes. The trained filter, a mode-and-spectrum control, a physical increment shuffled among same-mode words and the two earlier baselines produced 60 complete sealed waveforms before scoring opened stock or AM references. All nine previously scored baseline and earlier candidate PCM files replayed byte for byte, and the packaged receiver's 32 published KSS scores reproduced at their original sample boundaries. [Source forecasts and donor regression](run.py) · [Stock and broadcast scorer](measure.py) · [KSS source protocol](../../kss-readback/protocol.md)

From the repository root, use the donor caches and replay fixtures described in the [previous stage](../README.md). The commands write to a fresh `work/dec02-spectrum/formant-speech/follow-up/` directory.

```sh
study=examples/dec01/direct-acoustics/formant-speech/follow-up
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/run.py" fit
python -B "$study/run.py" seal --workers 2
python -B "$study/measure.py"
cmp "$study/results.json" work/dec02-spectrum/formant-speech/follow-up/results.json
```
