# Where the harmonic HQ high-band noise comes from

On **78 F9 words** from the member’s 22:48.29 recording, two received lag bits identify the source MDCT bin for every one of the 312 entries in the stock decoder's upper-band noise template. The 312 entries copy **100 distinct lower-frequency values**. Each nonzero template places exactly half its energy in **6.4–10.3 kHz** and half in **10.3–14.2 kHz**. Band-energy scaling and tonal replacement occur later in the decoder. The receiver can recover this frequency structure even when the 100 signed values and the final band energies are unknown. [Map and original IQ coordinates](radio.npz) · [Radio verification](radio.json)

| High-frequency interval | Upper template bins | Low source index at position `j` within this row |
| --- | --- | --- |
| 6.4–7.8 kHz | 256–311 | `119 + lag0 + j`, j = 0…55 |
| 7.8–10.3 kHz | 312–411 | `211 − lag1 − j`, j = 0…99 |
| 10.3–12.8 kHz | 412–511 | `112 − lag1 + j`, j = 0…99 |
| 12.8–14.2 kHz | 512–567 | `174 + lag0 − j`, j = 0…55 |

The center frequency of transform bin `k` is `25 × (k + 0.5)` Hz. The last 156 entries repeat the first 156 in reverse, with their signs preserved. Of the 100 distinct source bins, 56 occur four times and 44 occur twice. This gives 212 independent equality constraints per word and 16,536 across the 78 member words. The final noise-amplitude index scales all 312 values together before additional energy-dependent operations. The four directly observed fine-gain selectors act on allocation ranks. Their physical band assignments remain unknown on the member IQ. [Public-code derivation and limits](protocol.md) · [Earlier ranked gains](../../hq-observed-shape/README.md) · [Observed suffix](../README.md)

## Full stock decoder check

A passive binary capture of TS 26.443 verified all **36,192 signed template entries** and **18,096 mirror pairs** on 116 authored F9 frames from the 36 s tonal bank. All 116 templates were nonzero. An independent instrumented call to the stock routine attached a unique alternating-sign tag to every source bin. All 36,192 tags reached the predicted absolute high destination. A second run across a stream containing all 16 possible visible lag-and-gain nibbles reproduced both checks. The signed PCM from each observer run matched its corresponding unmodified stock decoder byte for byte. [All stocks and hashes](stock.json) · [Observer](build.py) · [Stock check](stock.py)

After band energy adjustment and tonal insertion, the predicted source-floor sign still agreed in **30,348 of 30,856** jointly nonzero upper coefficients (98.35%) on the untouched tonal bank. Using the opposite two lag bits gave **12,942 of 26,413** (49.00%). The actual high vector retained same-sign symmetry on **14,929 of 15,431** jointly nonzero mirror pairs (96.75%). These measurements end immediately before stock's final four-bin taper. They do not determine the absolute signs or final signed waveform from the radio octets.

| Real broadcast IQ | F9 words with observed suffix | Map IDs 0, 1, 2, 3 |
| --- | ---: | --- |
| November 19 17:09:40, 6140 kHz | 73 | 18, 15, 23, 17 |
| November 19 17:31:39, 6140 kHz | 48 | 15, 12, 13, 8 |
| November 27 long, 3205 kHz | 159 | 39, 41, 33, 46 |
| November 28 member long, 3205 kHz | 78 | 22, 13, 24, 19 |

The full member listening command with narrow-line recovery reproduced the earlier member octets and native coordinates on every F9 word. The four captures supply 358 distinct received suffix instances. The compact export stores the four maps once. Each native word has its absolute counter coordinate, `map_id = 2 × lag0 + lag1` and directly observed final octet. [Export and reproduction code](radio.py)

## Signed listening test

A quarter-strength edit moved the upper-band coefficients of the current IQ-only music waveform toward their shared source means and preserved RMS within each of the four stock energy bands. On 77 eligible F9 words from six previously held artists, pooled high-band spectral error changed from **11.593 to 11.604 dB**. Three artists improved against both the incumbent and an equal-strength control with deliberately displaced source groups. The control's pooled error was 11.583 dB. The remaining ten artists supplied no F9 words. [Predictions frozen before scoring](listening-seal.json) · [Listening test design](listening-protocol.md) · [Full results](listening.json)

The matched November 19 duet segment had one eligible F9 word; error fell from 10.709 to 10.670 dB. The solo supplied four, where error fell from 11.658 to 11.624 dB. Both deltas are specific to 6.4–14.2 kHz and these few 20 ms observations. None of the partial projections required a level reduction after signed synthesis. The held-artist test did not qualify the edit for the listening command. [Signed lapped transform](listen.py) · [Independent reference scoring](score_listening.py)

## Reproduction

Use the repository's stock TS 26.443 source and compiler, the two authored streams from the [suffix study](../README.md), the original radio projections and the [half-hop listening fixtures](../../music-donor-spectrum/artist-diversity/half-hop/README.md). The full member delivery used by the radio verifier is in `work/dec02-spectrum/narrow-runtime/member`. Run from the repository root using the project's scientific Python environment.

```sh
study=examples/dec01/direct-acoustics/hq-harmonic-suffix/fold
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/build.py"
python -B "$study/stock.py"
python -B "$study/radio.py"
python -B "$study/listen.py"
python -B "$study/score_listening.py"
```
