# Four transform-band fine gains in ordinary SWB HQ words

The original 3205 kHz recording certifies positive agreement between the programme transform and the encoder’s coded transform in **at least 391 band instances across 312 of 480 ordinary F8 words**. The original 6140 kHz recording certifies **73 band instances across 66 of 187 F8 words**. Each word lasts 20 ms. During the November 27 music passage, two independent receivers also produced identical gain bounds on all 73 HQ words. The measurements use the received mode and final octet. [Direct receiver inventory](radio.json) · [Registered analysis](protocol.md)

## What the bits measure

For each of its four most heavily allocated bands, the stock encoder compares an input transform vector `x` with its de-normalized, signed transform-quantizer output `y`. A one-bit fine gain scales `y` before subsequent noise filling and band extension. A high selector proves that the band contains energy and that the stock floating-point ratio `sum(x*y)/sum(y*y)` exceeds the midpoint below. In particular at least one coefficient pair in this band has the same nonzero sign. A low selector can also arise from zero energy or a nonpositive dot product. [3GPP TS 26.443 reference codec](https://www.3gpp.org/dynareport/26443.htm)

| Stock transform | Low amplitude multiplier | High amplitude multiplier | Midpoint | High vs low |
|---|---:|---:|---:|---:|
| Long | 0.94940186 | 1.05340576 | 1.00140381 | 0.903 dB |
| Short, transient | 0.77111816 | 1.29681396 | 1.03396606 | 4.515 dB |

The relevant public stock functions are `mdct_spectrum_fine_gain_enc` and `mdct_spectrum_fine_gain_dec` in `lib_enc/hq_lr_enc.c` and `lib_dec/hq_lr_dec.c`. `tcq_core_enc.c` and `tcq_core_dec.c` sort the bands by allocated bits. Rank zero in our export is the last entry of that ascending sort. The transform band and coefficient positions depend on the particular allocation, shortening and arithmetic-coded shape. Reversing the signs of both input and coded vectors leaves their dot product and the decision invariant. An absolute frequency, the polarity of an individual coefficient and a signed waveform therefore remain unresolved by these gains. The width of each F8 amplitude correction interval on the supplied files is at most 2.710 dB, down from 4.515 dB when only the mode is available. [Ranked interval reader](ranked.py)

In ordinary F9, the four bits at zero-based [256,260) give the four exact long-transform gains. Ranks are in ascending allocation order on the wire. The low nibble carries the separately established harmonic BWE suffix. In ordinary F8, a transient has zero following bits. A normal frame has 0–6 following bits, from the final upper-band P2A flags with costs 2, 2, 1 and 1. The allocation routine can change an upper flag to zero. We take all suffix lengths and permissible transform tables. A known final octet can narrow the correction even when the selector itself remains open. Computing the minimum number of high selectors *within each layout* and then across layouts also certifies distinct supported bands when their individual ranks are uncertain. [Earlier harmonic suffix](../hq-harmonic-suffix/README.md) · [Standalone export](radio.py)

| IQ source, combined where available | F8 / F9 with mode and tail | Exact rank selectors | Words certifying support | Minimum positive band instances |
|---|---:|---:|---:|---:|
| Original 3205 kHz | 480 / 0 | 74 | 312 | 391 |
| Original 6140 kHz | 187 / 0 | 9 | 66 | 73 |
| November 19 17:09:40 | 529 / 73 | 390 | 395 | 522 |
| November 19 17:31:39 | 1,561 / 48 | 493 | 990 | 1,221 |
| November 27 long 3205 kHz | 21,405 / 159 | 3,727 | 12,423 | 15,131 |
| November 28 long 3205 kHz | 16,720 / 78 | 3,240 | 10,130 | 12,419 |
| November 27 06:17:22 3205 kHz | 305 / 0 | 54 | 178 | 215 |
| November 27 06:17:22 6140 kHz | 317 / 0 | 60 | 184 | 224 |
| Edogawa 6140 kHz peer | 195 / 0 | 32 | 107 | 125 |

A word may contribute multiple rank observations. The denominator is the number of eligible received words. The inventory includes per-mode masks, raw IQ and direct export hashes. The 6140you.wav RF acquisition date remains unconfirmed. The simultaneous short November captures share 305 HQ words, with identical exported bounds at every common word. The counts in different rows overlap in programme time. [Radio receipt](radio.json) · [Peer check](historical.json)

## Validation

Two authored sources contained 1,103 ordinary F8 words and 116 ordinary F9 words. All 4,876 rank gain intervals, 719 exact selector claims, 464 exact gains and 1,219 word-level count intervals agreed with passive stock observations. Stock and observer output matched byte-for-byte at the encoder and decoder. On 116 harmonic words of the tonal bank, flipping only the four known fine-gain bits preserved all 464 pre-gain band energies. Every post-gain energy changed by the predicted squared amplitude ratio, with maximum relative error 3.3e−7. The intervention changed 218,280 of 1,152,000 signed output samples. Changing values in all masked octets left every prediction unchanged. Removing the known mode or final octet suppressed it. The two sources exercised normal suffix length six, harmonic length four and transient length zero. The other normal suffix lengths are included from the public syntax and did not occur in these two authored controls. [Authored tests and intervention](stock.json)

The native 12-second November 27 passage supplied 73 comparable ordinary F8 words on each frequency. All 14 exact rank selectors and 292 gain intervals agreed with the historical decoder. Their minimum positive-band count was 58 against 120 stock positives. The disjoint 10-second programme window supplied 100 ordinary HQ words per receiver, of which 52 had a historical supplied word, including 22 immediately following an erasure. All 12 exact selectors and 208 gain intervals agreed, with at least 39 positive bands against 87 stock positives. Inverting each exact selector gave 0/26 correct. These two comparisons use the historical reconstructed stream strictly after closing both direct exports. Its other 11 octets have no independent clear validation in this comparison. The external music recording provides no independently registered map from these four allocation ranks to physical bands. It therefore supplied no eligible signed or spectral target for this test. [Timed comparison](historical.json) · [Historical provenance](../../../nov27/validation/iq-projection-score.json)

## Reproduction

Run from the repository root with the stock TS 26.443 C source in `work/ref/evs/src/c-code`, the unchanged O0 stock executables in `work/evs_gcc_independent`, and the nine earlier receiver projections identified by the inventory. Use fresh paths for receipts and the direct exports.

```sh
study=examples/dec01/direct-acoustics/hq-observed-shape
out=work/dec02-spectrum/hq-shape-replay
mkdir -p "$out"
python -B "$study/build_observer.py" "$out/build" enc
python -B "$study/build_observer.py" "$out/build" dec
OPENBLAS_NUM_THREADS=1 python -B "$study/stock.py" "$out" "$out/stock.json"
OPENBLAS_NUM_THREADS=1 python -B "$study/radio.py" "$out/received" "$out/radio.json"
OPENBLAS_NUM_THREADS=1 python -B "$study/historical.py" "$out" "$out/radio.json" "$out/historical.json"
```

Each compressed receiver export contains `native_word = 20*tick + slot`, ordinary HQ `mode`, four ranked `selector` entries (−1 unresolved), four pairs of linear amplitude bounds, and lower/upper counts of high selectors. The outputs use the existing radio service A00002 and source-specific tick coordinates. [Code for stock comparison](stock.py) · [Comparison-only historical scorer](historical.py)

## Normal receiver export

Running the normal single-IQ receiver on a confirmed A00002 data service produces `transport/direct-hq-ranked-gains.npz` alongside its other transport evidence. When used, diversity has its own archive. The `direct_hq_ranked_gains` report entry gives the relative file path, eligibility counts and units. Each sparse row represents one received mode and last octet. Inputs with zero eligible words get an empty array of the same shape.

| Array | Meaning |
|---|---|
| `ticks`, `slots`, `mode_octets` | Received native unit index, slot within that unit (0–19), mode (0xF8 or 0xF9) |
| `allocation_rank_selector[N,4]` | High or low fine-gain selection for each rank. −1 marks an unresolved selector. |
| `allocation_rank_amplitude_bounds[N,4,2]` | Inclusive lower and upper linear amplitude multipliers, from the stock Q14 table. Equal endpoints are exact. |
| `positive_selector_count_bounds[N,2]` | Minimum and maximum count of **high selectors**. The minimum also certifies that many distinct bands with positive input and pre-gain coded energy. A low selector can coexist with positive energy. |

```sh
python -B scripts/receive_drm_iq.py "$IQ_3205" "$out/original-3205" --reacquire --dream work/dream-clear-control/dream
python -B "$study/receiver_check.py" "$out/original-3205" "$out/receiver.json"
PYTHONPATH=scripts python -B -m unittest test_received_hq_ranked_gains test_receive_drm_iq
```

The independent scalar check covers all 512 possible ordinary mode/tail combinations and compares all rank fields on both passes of the supplied 3205 recording. The protocol uses its pinned source hash. The focused tests exercise masks, unsupported services, empty observations and invalid clocks. [Runtime implementation](../../../../scripts/received_hq_ranked_gains.py) · [Replay verification](receiver_check.py)

The fresh full 3205 kHz replay consumed all 2,398,720 complex samples. Its primary file used 2,484 bytes for 458 HQ words and certified 367 positive band instances across 295 words. Reacquisition used 2,529 bytes for 480 HQ words and certified 391 across 312. Both direct-slot files and existing HQ-switch exports matched the earlier archived files, and every new rank field matched the frozen scalar reader. The older archived acoustic CSV predates additional TBE and FD-BWE columns. Regenerating the current CSV from each older pinned projection matched the new replay byte-for-byte. [Verified production receipt](receiver.json)
