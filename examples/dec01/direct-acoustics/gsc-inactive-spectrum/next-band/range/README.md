# Observable rank of the second INACTIVE vector

The second sorted vector occupies physical group 6 (2.4–2.8 kHz). The two supported layouts place its leading sign at stream bit 231, in absent octet 28. All offsets below count MSB first from zero.

| Pitch layout | First forward bit | Second-vector pulses | Rank count | Uniform alphabet | Second range step | Backward suffix |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Absent | 74 | 3 | 2,736 | 172 | 1,560,671 | Bits 227–230, missing |
| Two subframes | 98 | 2 | 256 | 256 | 1,048,575 | None |

Let `X` be the 32-bit EVS range initialization word, `M` its received bit mask, and `P` its observed one bits. The usual mask at both offsets is `0xfc03fffc`. With additional erasures the reader derives a reduced mask from the octet receipts. The first rank has step `U = 268435455`. Its update leaves the range above the stock renormalization threshold of 2²⁴. Given first rank `r` and second high symbol `h` with the corresponding step `V`, the ordinary initial codes satisfy the following bounds.

```
rU + hV ≤ X ≤ min(rU + (h+1)V − 1, (r+1)U − 1)
```

The reader accepts this cell exactly when it contains an integer satisfying `X & M == P`. It takes the union across compatible first ranks. For the three-pulse layout it appends all raw suffixes compatible with the trailer mask. It includes rank zero whenever the stock per-frame PVQ error handling can substitute zero, including an overflow in the first vector. The next forward octet refills the range after the second symbol has been selected. Both leading signs must be admitted when assessing support or signed pulses on direct KCBS words. The equal-rank energy profile is a separate estimate. [Reader](ranks.py) · [Stock geometry](../layout.c)

The synthetic control calls the public decoder twice and intercepts its actual MPVQ rank after error handling. For 68 partial receipts, the exact unions across 523,904 compatible controls matched the reader. All 20,644 fully observed codes at or adjacent to range-cell boundaries also matched. Flipping the following forward octet and first leading sign together left those ranks unchanged. [Verification receipt](verified.json) · [Stock observer](stock_rank.c)

From the repository root, with NumPy, a C compiler and the project's public EVS source tree present, run

```sh
python -B examples/dec01/direct-acoustics/gsc-inactive-spectrum/next-band/range/verify.py
```
