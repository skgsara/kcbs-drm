# TCX20 LPC allocation and the first lattice subvector

At 13.2 kb/s the SWB TCX20 words FC–FF use the stock 12.8 kHz AUDIO endpoint LSF allocation. In the floating-point TS 26.443 implementation, `lsf_msvq_ma_decprm` requests AUDIO irrespective of the signalled TCX coder type. `find_pred_mode` selects mode 11 with a switch between safety-net and autoregressive quantization. The 31-bit block begins at bit 10 or 11 depending on overlap. Bit positions below are zero-based and inclusive.

| Branch | Short overlap | Long overlap |
|---|---|---|
| Branch selector | 10 | 11 |
| Safety-net, trained 4-bit AUWB_SN1 index | 11–14 | 12–15 |
| Safety-net, two lattice limbs (15 + 11 bits) | 15–29, 30–40 | 16–30, 31–41 |
| Autoregressive, two lattice limbs (15 + 15 bits) | 11–25, 26–40 | 12–26, 27–41 |

The trained codebook is present only on the safety-net branch. Its index and the branch selector are wholly in unavailable octet 1 on both layouts. Received octets 2 and 3 carry lattice bits on every layout. Octet 5 contributes bit 40 on short overlap and bits 40–41 on long overlap. The autoregressive branch combines its lattice residual with `AUWB_Ave + Predictor5 × (previous endpoint − AUWB_Ave)`. Safety-net combines its lattice residual with `AUWB_Ave` and the trained 16-dimensional offset. The stock decoder then sorts and reorders the LSFs. The 3GPP sources are `lib_dec/lsf_msvq_ma_dec.c`, `lib_com/lsf_tools.c`, `lib_com/rom_com.c`, `lib_com/mslvq_com.c` and `lib_dec/lsf_dec.c`. Their source hashes are in the [authored receipt](syntax-stock.json).

The observable bounds the Euclidean norm of the lowest eight lattice residual coordinates in Hz, before addition of a trained vector or prediction. The stock decoder divides its limb-ordered rank by the public second-subvector population, 1,617 for safety-net and 20,897 for autoregression. The quotient determines the first subvector. Received bits bound that quotient with finite integer arithmetic. Each intersected public region has a fixed scale and an eight-coordinate leader whose entries may be permuted and signed. Pairing sorted leader magnitudes with ascending or descending coordinate standard deviations bounds the norm over those permutations. The reported hull includes both overlap lengths, both predictor modes, reserved-index zero outputs and a relative rounding margin of one part per million. It can admit values in gaps left by unknown rank bits. A positive lower bound establishes lattice activity across all these possibilities. Converting that fact to a spectral tilt, individual endpoint frequency or final LPC filter requires orientation and prediction information that the norm does not provide. [Bound calculation](syntax_bounds.py)

The seeded 72-second control covered all four decoder paths and matched all 2,411 stock norms. On the two original November 27 projections, the unconditional range tightened on 266 of 527 TCX20 frames. Both projections matched the historical decoder's applicable interval on every frame. The historical PCM is the externally assisted comparison described in the [earlier on-air validation](../tcx-ltp-pitch/on-air/README.md). [On-air receipt](syntax-on-air.json)
