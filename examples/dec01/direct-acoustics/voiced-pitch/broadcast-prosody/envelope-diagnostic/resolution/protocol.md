# Frequency and time resolution of the missing speech envelope

Use the frozen default November 28 IQ speech waveform and the six clocked broadcast intervals in the parent experiment. This is an offline measurement of which envelope details would help the receiver. It supplies no speech at inference time.

Compute the same fifteen clipped third-octave corrections at 10 ms as the parent. In increasing frequency order, split the fifteen centers into 1, 3, 5, 8 or 15 contiguous groups with NumPy array_split. Within each group share the arithmetic mean correction in dB. Independently test 10, 20, 40 and 80 ms clocks. In each consecutive block from the passage start, average each dB value and linearly interpolate between the actual block centers. At the end, use the actual final block length. Retain the parent synthesis window, gain clipping, band edges, taper, 32 kHz signed rounding and headroom rule.

Evaluate all configurations with each AM sideband as guide against the other as reference. Measure eSTOI on both fixed 19 s main passages and four fixed additional passages. Publish the entire grid. Use the two main passages in both directions to identify configurations reaching 0.60, then report their performance on each additional passage. For every configuration on the two main passages also repeat with the guide displaced five seconds. Check identity with a zero correction, headroom and exact reproduction of the parent fifteen-band, 10 ms case when guiding from the upper sideband.

If the sample and band resolution required by these measurements is reduced, a subsequent single-input estimator must still predict the corresponding corrections from the native EVS observations. Reference-guided scores do not count toward the IQ-only intelligibility goal.
