# Unsharpened GENERIC receiver fields

The 13.2 kb/s primary EVS signalling indices for `0x50..0x53` and `0x98..0x9b` select the same GENERIC/SWB/TBE configuration and 11.6 kb/s core allocation. In TS 26.443, `decision_matrix_dec.c` extracts the formant sharpening flag. `inov_dec.c` passes it to `cb_shape()` after decoding the raw pulses. Shaping changes the excitation and can change the final fixed-codebook gain through excitation-energy normalization. The received pitch indices, pitch periods, gain-table indices and factors, raw pulses and scaled innovation energy share the same layout.

The receiver uses that equivalence only for field extraction. The CSV retains the received mode and names its unsharpened branch. The innovation archive carries the original mode in `mode_octets` alongside coordinates and signed tracks. The version identifier is `kcbs-receiver-acelp-layout/2`.

## Stock comparison

The replay encodes 84 seconds of generated audio with the stock encoder, then compares every selected field with the reference decoder. The original signal produced 81 unsharpened GENERIC words. A second authored control cycles the two LSF bits following the signalling field across those slots, exercising all four mode-octet values. The comparison uses both a fully observed word and the receiver's usual direct-octet mask. It checks final BER and BFI, both midframe pitch ranges, each decoded pulse sample, and PCM identity between the observer and stock decoder. The fixed-codebook correction factor is checked after undoing the reference decoder's floating-point normalization with relative tolerance `3e-6`. [Stock receipt](stock.json)

From the repository root, with the local EVS source and binaries installed, run

```sh
python examples/dec01/direct-acoustics/unsharpened-generic/verify.py /tmp/unsharpened-generic.json
```

The comparison on the two existing diversity projections records incremental counts with all other receiver logic held fixed. [Coverage receipt](diversity.json)
