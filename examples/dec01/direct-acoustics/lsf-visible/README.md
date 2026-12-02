# Directly received midpoint LSF interpolation weights

A 13.2 kbps EVS SWB/TBE GENERIC or VOICED speech word carries the entire midpoint codebook index in word octet 5. The receiver can read the nominal weight for each of the 16 core line spectral frequencies (LSFs) whenever the mode octet and octet 5 are directly observed. The 3205 kHz IQ yielded 3,072 such frames and the 6140 kHz IQ yielded 6,776 across their three-pass combinations. The interpretation applies the stock EVS syntax to those received values. [Coverage and projection hashes](coverage.json) · [Reader](../../../../scripts/evs_direct_lsf.py)

| Mode octets (hex) | Midpoint bits, MSB-first | Index in octet 5 | Stock table |
| --- | --- | --- | --- |
| 50–53 and 98–9B, GENERIC | [43,48) | low five bits | `tbl_mid_gen_wb_5b` |
| 58–5B, VOICED | [43,47) | bits 4 through 1 | `tbl_mid_voi_wb_4b` |

For component *j*, stock `lsf_mid_dec()` first mixes the old endpoint with coefficient 1 − *w[j]* and the current endpoint with coefficient *w[j]*. Some entries extend outside [0,1]. Stock then checks ordering and minimum spacing. After loss or a detected spacing failure in the loss-recovery path it substitutes 0.4 old + 0.6 new. Effective midpoint LSFs and formant frequencies require the endpoints and decoder state. The table weights are dimensionless.

## Endpoint and GSC scope

Five signalling bits and the bandwidth-extension bit precede the core LSF fields in these modes. At an 11.6 kbps core bitrate the GENERIC and VOICED endpoint budgets are 37 bits. The stock bit allocations are below. Within each allocation, the last width is a lattice index. Earlier widths select additive vector codebooks. A one-bit predictor selector precedes the stages where indicated.

| Mode | Prediction | Endpoint stage widths (bits) | Midpoint bits |
| --- | --- | --- | --- |
| GENERIC | MA | 5, 32 | [43,48) |
| VOICED | safety-net or AR, one selector | 4, 4, 28 or 3, 3, 30 | [43,47) |
| GSC AUDIO | safety-net or AR, one selector | 4, 26 or 30 | [37,39) |
| GSC INACTIVE | MA | 5, 26 | [37,39) |

Every regular endpoint stage and each full lattice index spans at least one unavailable octet (word octets 1 or 4) on these branches. The lattice's serialized 15-bit limbs and possible short tail comprise one integer; stock `decode_indexes()` uses quotient and remainder to derive two lattice subvectors. A visible limb or tail alone cannot be read as a complete stock codebook vector. The two GSC midpoint bits lie in unavailable octet 4. No endpoint vector or GSC midpoint weights are emitted by this reader.

The underlying stock routines are `lib_dec/lsf_dec.c` (bit reads, interpolation and loss override), `lib_com/lsf_tools.c` (prediction mode and bit allocation), `lib_com/mslvq_com.c` (lattice decoding), and `lib_com/rom_com.c` (allocation and ratio tables) in the TS 26.443 floating-point C reference.

## Independent stock readout

All 9,383 eligible word offsets and indices matched on four open A1 speech recordings. All 150,128 individual weights exactly matched the stock decoder's float32 table lookups. Each source exercised all 32 GENERIC and 16 VOICED index values. Repeating the Korean timeline with every fifth word erased gave another 3,804 exact indices and 60,864 exact nominal weights. In that repeat stock actually selected its fixed loss fallback in 970 of those eligible frames. The repeat uses the same underlying audio. [Stock comparison](stock.json)

Run locally from the repository root after preparing the A1 source cache and stock encoder. The script makes an instrumented copy of TS 26.443 in a fresh work directory and records the actual bit-reader position, selected table entry, sixteen lookup coefficients and loss-fallback indicator. It verifies the source and original encoder-stream hashes before comparing fields.

```sh
python examples/dec01/direct-acoustics/lsf-visible/replay.py work/lsf-visible-replay
python -m unittest discover -s scripts -p test_evs_direct_lsf.py
```
