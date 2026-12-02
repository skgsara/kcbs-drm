# Exact bounds on the ten quantized superhigh-band line spectral frequencies

A single received bit fixes the **tenth quantized superhigh-band LSF** on 475 frames of the 3205 kHz primary reception and 1,015 frames of the 6140 kHz primary reception. On those frames the normal receiver can emit the same float32 value as the stock decoder. Across all qualifying primary frames the median interval width was 74 Hz on both captures. Among frames with a nonzero interval the medians were 74 Hz and 100 Hz, respectively. Frequencies here use the 16 kHz internal excitation clock. The quantizer feeds the subsequent time-dependent bandwidth-extension synthesis. [Receiver fields](../README.md) · [Results and hashes](result.json)

| Supplied single IQ | Reception | Slots with an applicable mode | Slots with complete bound inputs | Exact tenth LSF |
|---|---|---:|---:|---:|
| 3205 kHz | Primary | 2,973 | 2,969 | 475 |
| 3205 kHz | Diversity on the same IQ | 3,077 | 3,069 | 484 |
| 6140 kHz | Primary | 6,112 | 6,082 | 1,015 |
| 6140 kHz | Diversity on the same IQ | 6,802 | 6,770 | 1,102 |

The scope is ordinary 13.2 kb/s SWB/TBE GENERIC and VOICED with hexadecimal mode octets 50–53, 58–5B and 98–9B. The complete bounds require received octets 0, 30 and 32. The first lower-prototype index is known, together with the high bit of the second index, low bit of the fourth, full fifth index, mirror offset and smoothing grid. These controls leave 256 possible acoustic codebook shapes. The implementation applies the public TS 26.443 lower-prototype cumulative sums, nonlinear mapping, five-point smoothing grid, clipping, reversal and iterative minimum spacing to each shape, then takes componentwise extrema. The extrema describe the possible endpoint set on each axis. Codebook alternatives need never be selected to transmit these bounds. [Registered design](protocol.md) · [Physical calculation](bounds.c)

Across all 8,192 visible control combinations, exactly half fix component ten. This occurs precisely when word bit 247 is one, so the receiver requires only octets 0 and 30 for an exact observation. The first prototype index selects its value. For indices 1 through 15 the result is float32 0.5 minus the first prototype. At index zero the upper spacing guard gives **0.4764813184738159 cycles/sample**. For all other components every visible control combination leaves a nonzero interval. On the two primary IQ inputs components one through eight had median widths of 1.08–2.55 kHz and the ninth had a median width of 485 Hz. Widths use the internal filter grid and do not identify an acoustic tone frequency. [Exhaustive source check](verify_kernel.py)

## Verification on authored Korean speech

Two held-out programme transmissions supplied independent single-IQ projections for prediction. After freezing the bounds, a separately instrumented stock decoder read the original complete authored streams. Its complete 32 kHz signed PCM matched the original stock PCM byte for byte on both. All 14,410 eligible frames had the expected 31-bit section at bit 233, all visible controls matched their traced values, and all **144,100 component observations** lay inside the preregistered intervals. The 1,322 singletons matched bit for bit. A separate source-only comparison checked all 2,097,152 acoustic codebook responses and all 8,192 pairs of componentwise endpoint vectors against the original stock routines. Varying all unconsumed octets left the projections unchanged. [Reference observer](../../transition-tbe/observe.py) · [Scorer](compare.py)

| Held-out programme | Checked frames | Exact tenth LSF | Midpoint filter error | Same-mode rotation |
|---|---:|---:|---:|---:|
| KSS, 32 utterances | 4,964 | 1,273 | 5.791 dB | 6.827 dB |
| Forced-SWB FLEURS, 24 utterances | 9,446 | 49 | 12.687 dB | 12.745 dB |

For this diagnostic each dimension used its interval midpoint. Error is the mean per-frame RMS difference between the predicted and stock quantized all-pole log-magnitude responses, after removing each response’s mean over 128 frequencies. The control moves each predicted envelope to the next occurrence of the same mode, wrapping at the last occurrence. The improvement over that control was 1.036 dB for KSS and 0.057 dB for FLEURS. Excitation, gain and word recognition were outside this diagnostic. [Frame-level calculation and input fingerprints](result.json)

## Reproduce

Run from the repository root with its numerical Python environment and registered IQ projections. The forecast and exhaustive checks run without either complete authored stream. The independent stock observer is shared with the transition study. Its output files are created exclusively, so use either the earlier verified observer files or a fresh trace directory. The commands below use a fresh directory for derived results. [Observer source](../../transition-tbe/observe.c)

```sh
study=examples/dec01/direct-acoustics/tbe-spectral-tail/envelope
out=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/measure.py" forecast --out "$out"
python -B "$study/verify_kernel.py" --output "$out/exhaustive.json"
python -B examples/dec01/direct-acoustics/transition-tbe/observe.py
mkdir -p "$out/traces/build"
cp work/dec02-spectrum/transition-tbe/build/observer "$out/traces/build/observer"
KCBS_TBE_TSV="$out/traces/kss.tsv" "$out/traces/build/observer" -q 32 work/dec02-spectrum/kss-readback-labelled/speech.192 "$out/traces/kss.pcm"
KCBS_TBE_TSV="$out/traces/fleurs.tsv" "$out/traces/build/observer" -q 32 work/dec02-spectrum/korean-readback/bandwidth-control/forced/speech.192 "$out/traces/fleurs.pcm"
python -B "$study/compare.py" --frozen "$out" --traces "$out/traces" --result "$out/result.json"
```
