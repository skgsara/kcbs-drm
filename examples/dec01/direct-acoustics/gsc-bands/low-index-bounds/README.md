# Low-band GSC excitation levels consistent with received INACTIVE words

In the five-minute November 28 6140 kHz recording, **3,326 received 20 ms words** constrain the stock decoder’s eight excitation levels from 0 to 2.8 kHz. Each word permits exactly **256 distinct eight-band vectors**, down from 2,048 at the same transmitted mean. Each individual band still permits 16 different levels. Combining the two partial selectors with the transmitted mean improves the hard bounds on the band levels. The centroid agrees with the model’s existing feature and gave 2.235 dB pooled point-estimation RMSE on stock controls. The corresponding estimate using only the frame mean gave 2.175 dB. These results support exporting uncertainty for research. They supply no new point estimate or measured speech improvement. [Protocol](protocol.md) · [RF geometry and coverage](radio.json) · [Stock replay](stock.json)

## Physical observations

Positions below use half-open intervals of zero-based MSB-first bits within the 33-octet EVS word. Both layouts require observed octets 0 and 5 and mode `(word[0] & 0xfc) == 0x74`. The no-pitch branch requires the low nibble of octet 5 to be zero. The two-adaptive branch requires that nibble in 1–10 and bit 43 clear. The standard projection carries octets whose zero-based index modulo three is zero or two. [Field extraction](support.py)

| Branch | Frame mean, all 6 bits received | Selector for bands 0–3 | Selector for bands 4–7 |
| --- | --- | --- | --- |
| No pitch | [48,54), octet 6 | [54,60), bits 54–55 received, bits 56–59 hidden | [60,65), bits 60–63 hidden, bit 64 received |
| Two adaptive | [72,78), octet 9 | [78,84), bits 78–79 received, bits 80–83 hidden | [84,89), bits 84–87 hidden, bit 88 received |

The missing byte is octet 7 or 10 respectively. Its two nibbles can vary independently. The high two bits of the first six-bit selector leave 16 possible four-band codebook rows. The low bit of the second five-bit selector leaves another 16. Each completion takes one four-coordinate vector from each codebook. Independent choices for the eight individual bands would admit physically impossible answers.

For band *i*, stock float32 dequantization first adds its codebook entry and the band offset. It then adds `mean − i × (3.5 / 20) / 16`, with a single mean shared across all eight bands. Targets are log10 excitation amplitude, so subtraction followed by multiplication by 20 gives a level difference in dB. If source octets are missing, the export enumerates each compatible mean and selector. Losing the mean octet also loses the high two bits of the first selector. Losing all three octets leaves 131,072 labeled triples. The explicit factors retain the common mean in every triple. [Exact support, covariance and moments](support.py)

All 512 combinations of the 64 complete means and eight observable selector patterns have full affine dimension eight. No band ordering is fixed and no nonconstant linear combination of the eight levels is determined exactly. Uniform weighting of compatible indices produces joint population moments. Under this convention the two four-band groups have independent choices conditional on the known mean. An unknown common mean couples the two groups. The actual encoder can prefer some completions. [Geometry for all selector patterns](radio.json)

## Hard widths and stock error

The middle two columns give averages over the 3,326 eligible words of the five-minute November 28 recording. The last two columns are pooled point-estimation errors across 9,283 eligible authored words. Both point estimates use the same exact transmitted mean and INACTIVE tilt. [Per-source and per-band errors](stock.json) · [RF widths](radio.json)

| Band (Hz) | Hard width with selector fragments (dB) | Reduction from mean alone (dB) | Centroid RMSE (dB) | Mean alone RMSE (dB) |
| --- | ---: | ---: | ---: | ---: |
| 0–200 | 14.05 | 1.78 | 3.61 | 3.50 |
| 200–400 | 13.26 | 1.17 | 2.66 | 2.68 |
| 400–800 | 7.62 | 1.76 | 2.01 | 1.98 |
| 800–1,200 | 7.72 | 2.66 | 2.10 | 1.96 |
| 1,200–1,600 | 8.35 | 1.56 | 1.79 | 1.77 |
| 1,600–2,000 | 9.34 | 1.55 | 1.66 | 1.67 |
| 2,000–2,400 | 8.01 | 2.45 | 1.73 | 1.53 |
| 2,400–2,800 | 9.67 | 0.34 | 1.57 | 1.55 |

An exploratory aggregate illustrates the effect of keeping the eight levels jointly feasible. For each word, the bandwidth-weighted RMS of its eight excitation-amplitude targets has an average hard width of **4.49 dB**, versus 6.85 dB using only the frame mean. Combining the eight marginal lower bounds into one vector and the eight upper bounds into another would give an 8.93 dB width. The unweighted mean of the eight dB target levels has a 5.86 dB width, versus 7.83 dB with only the frame mean. Both aggregates summarize the codec’s targets. Audible band power also depends on excitation and synthesis. [Definitions and measured widths](aggregate.json)

The previous estimator already computed uniform averages of the raw codebook rows. Calling its original feature function directly and adding the corresponding band offsets, mean and tilt reproduced the enumerated centroids to within 0.000008 dB on every comparable authored and RF word. An earlier study had also bounded the sixth-index band (2,000–2,400 Hz) on the two-adaptive branch for a signed-excitation calculation. [Previous estimator](../../voiced-pitch/broadcast-prosody/envelope-diagnostic/estimator/estimate.py) · [Direct comparison](old-centroid.json) · [Earlier single-band bound](../../gsc-inactive-spectrum/range-prefix/gain/protocol.md)

## Field coverage

| IQ source | Duration (s) | Slots with any received octet | No pitch | Two adaptive | Words with 256 vectors | Other words |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Original November 15 3205 kHz | 199.89 | 7,907 | 134 | 1,147 | 1,281 | 0 |
| Original `6140you.wav` | 316.53 | 9,336 | 176 | 1,092 | 1,265 | 2 with 512 choices, 1 with 131,072 |
| November 28 6140 kHz | 300.00 | 14,840 | 578 | 2,748 | 3,326 | 0 |
| November 28 long 3205 kHz | 1,368.29 | 67,193 | 1,753 | 5,480 | 7,231 | 2 with 131,072 |

The stock observer saw 74,264 bit-identical band targets across 9,283 eligible unmodified encoder words, including 4,943 no-pitch and 4,340 two-adaptive words. The eight source streams contained 49,800 words in total. Seven contained an eligible frame. An independent decoder pass reproduced each stock PCM digest. A further 8,192 complete legal parameter words exhaustively covered every mean and first-selector pair and every mean and second-selector pair in both layouts. All 65,536 band targets matched the corresponding stock vectors exactly. Changing the values of unreadable octets left signatures invariant. Withholding either mode or branch evidence suppressed the result. [Stock replay and per-source controls](stock.json) · [Mask tests and projection hashes](radio.json)

## Reproduction

Use the project environment, the existing authored stock streams and the print-only TS 26.443 decoder built by the adjacent GSC replay. RF input paths and hashes are recorded for each source. Starting at the repository root, run the following commands.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
lab=examples/dec01/direct-acoustics/gsc-bands/low-index-bounds
python -B "$lab/stock.py"
python -B "$lab/radio.py"
python -B "$lab/old_centroid.py"
python -B "$lab/aggregate.py"
```

The research exports live in `work/dec02-spectrum/gsc-low-index-bounds/*-low-bands.npz`. Each record supplies a native word coordinate, mean-field start and support ID. Look up its six integers in `selector_mask_value` and pass them to `support.joint(tuple(key))` to enumerate feasible eight-vectors. The file stores the lower and upper bounds, centroid, full 8 × 8 covariance, discrete level counts and compatible index-triple count per support ID. These values use log10 amplitude or its square for covariance. [Radio exporter](radio.py) · [Stock validation](stock.py) · [Existing estimator comparison](old_centroid.py) · [Aggregate calculation](aggregate.py)
