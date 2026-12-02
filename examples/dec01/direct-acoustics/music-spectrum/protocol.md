# Can the directly carried EVS octets reproduce a music spectrum?

Use all five named A1 development music sources, including its synthetic re-encode of the historical November 27 reconstruction. Train once per target on the other four recordings. Use the published 22-octet ridge features, 32 mel bands, 20 ms hop, 40 ms window, ridge penalty 50 and donor-only clipping from the speech experiment. Keep entire recordings together. No target labels, spectrum, phase, instrument identity, tune reference or lag adjustment enter the primary estimate. Assume perfect packet receipt. Do not open a sealed source.

Score the following waveforms against the clean stock decoder under the existing A1 active-frame 50–8,000 Hz log spectral distance (LSD) and each recording’s existing random-erasure calibration. Quantize to signed 16-bit with round-to-nearest and saturation before scoring, and report the fraction outside the representable range before saturation. Use identical seeded noise phase for the first three arms.

1. Use the estimated mel magnitudes with the published noise vocoder. This is the primary full-recording result.
2. Shuffle estimated spectra among frames of the same exact transmitted mode within each recording, with PCG64 seed `[20261211, ordinal]`.
3. Supply the clean target’s true mel magnitudes to the same vocoder, to measure the effect of spectral prediction error.
4. Supply all true FFT magnitudes and the same random phases. This measures the effect of mel averaging with phase held fixed.
5. Combine estimated mel magnitudes with true FFT phases to measure the effect of phase separately at the estimated spectrum.
6. Replay the true complex spectrum through the same overlap-add normalization and check every quantized sample against the reference.

Also report median within-frame dB shape error and rank correlation of mean log-band magnitude over time for the ordered and shuffled estimates. A receiver music demonstration requires median equivalent erasure below 25%, a positive ordered LSD benefit on every recording, and November 27 below 25%. Report equivalent erasure above the calibrated 75% limit as censored. Do not tune against these results or present the historical reconstruction as an IQ-only decode.
