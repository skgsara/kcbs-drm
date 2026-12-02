# Two lag selectors and a noise gain from ordinary harmonic HQ words

Four distinct KCBS receptions supplied **358 complete harmonic bandwidth-extension suffixes**. Each directly gives two one-bit lag selectors and the two-bit noise-amplitude gain index of an ordinary 13.2 kb/s SWB `F9` HQ frame. The class and all three parameters fit in the received mode octet and the low nibble of the last word octet. The receiver needs only those two octets to establish the class and read the three transmitted parameters. [Receiver extraction function](../../../../scripts/evs_direct_hq_harmonic.py) · [Per-source counts and verification](validated.json)

| Combined receiver | Directly observed modes | F9 modes | Exact suffixes | Gain index 2 | Gain index 3 |
|---|---:|---:|---:|---:|---:|
| November 19 17:09:40, 6140 kHz | 2,892 | 75 | 73 | 0 | 73 |
| November 19 17:31:39, 6140 kHz | 14,812 | 48 | 48 | 6 | 42 |
| November 27 long 3205 kHz | 72,290 | 161 | 159 | 10 | 149 |
| November 28 member long 3205 kHz | 67,190 | 78 | 78 | 2 | 76 |

Each source exhibited all four possible lag pairs. Four observed F9 modes lacked the final octet. Both original attached 3205 and 6140 IQs, the November 28 five-minute 6140 recording, November 19 17:00:52, both short November 27 music recordings and the Edogawa peer supplied zero F9 words on the measured passes. The ancillary 3205 CF32 primary exposed no identified service and contributed zero projections. The simultaneous Edogawa 6140 and member long 3205 recordings agreed on all 6,368 shared mode octets. The 78 member F9 words fell outside that shared set. [Peer overlap](peer.json)

Repeated recordings and primary/combined observations are accounted for separately in the census. [Input, waveform and projection hashes and all F9 coordinates](census.json) · [Fixed inventory](protocol.md)

## Geometry in the stock codec

The ordinary low-rate SWB HQ sender writes one of NORMAL (0), TRANSIENT (1) or HARMONIC (2). The low-rate nontransient classifier `peak_avrg_ratio()` can return only 0 or 2. Thus the known first class bit of 1 in an ordinary `F9` word establishes HARMONIC for the stock sender. In this branch `get_usebit_npswb()` reserves two harmonic search bits (one for each of two bands) and two noise-gain bits. `swb_bwe_dec_lr()` reads both lag selectors first. Its harmonic subband branch then reads the gain and multiplies the synthesized nontonal high-frequency component by that factor before estimating the residual tonal energy. The subsequent high-frequency reconstruction still depends on the decoded lower spectrum, band energies and prior frame state. The two lag selectors alone cannot be converted to an absolute pitch or frequency. Stock files are `lib_enc/hq_lr_enc.c`, `lib_enc/hq_classifier_enc.c`, `lib_com/swb_bwe_com_lr.c`, `lib_dec/swb_bwe_dec_lr.c` and `lib_com/rom_com.c`. [3GPP TS 26.443](https://www.3gpp.org/dynareport/26443.htm)

| Field | Absolute 264-bit word, MSB first | From final octet |
|---|---|---|
| First lag selector | bit 260 | bit 3 |
| Second lag selector | bit 261 | bit 2 |
| Noise-amplitude gain index | bits 262–263 | low two bits |

Stock maps gain indices 0, 1, 2 and 3 respectively to float32 amplitude factors 0.39810717, 1.25892544, 3.98107195 and 12.58925438. These scale a synthesized high-band component. They do not describe the total frame loudness.

The stock encoder produced 116 ordinary F9 words among 1,800 words in the existing 36-second synthetic tonal bank. The instrumented decoder recorded exactly those 116 harmonic-bandwidth-extension events. Every observed bit position and every lag and gain index matched the authored word. Its signed PCM was byte-identical to the unmodified decoder. The natural bank used gain index 3 throughout. A separate test varied only the four directly visible suffix bits of its synthetic F9 words to exercise all 16 nibbles. Each index and float gain matched stock. Perturbing all hidden filler bytes left each result unchanged, while removing receipt of either required octet suppressed every result. [Untouched authored stock stream](stock.json) · [All visible-nibble tests](validated.json) · [Prior tonal bank](../../../nov28/hq-neighbors/stock/README.md)

## Reproduction

From the repository root with the published receiver projections, authored tonal generator, GCC, stock encoder/decoder and public C code present, use a fresh work directory.

```sh
s=examples/dec01/direct-acoustics/hq-harmonic-suffix
w=work/hq-harmonic-check
mkdir -p "$w"
python -B "$s/census.py" "$w/census.json"
python -B "$s/peer.py" "$w/census.json" "$w/peer.json"
python -B "$s/stock.py" "$w/stock"
python -B "$s/validate.py" "$w/stock" "$w/grid" "$w/census.json"
cmp "$w/census.json" "$s/census.json"
cmp "$w/stock/stock.json" "$s/stock.json"
cmp "$w/grid/validated.json" "$s/validated.json"
```

## Verification in the standalone receiver

A clean run of the standard receiver on the November 19 17:09:40 recording used only its original raw IQ and the 63-file estimated-music distribution. On the primary demodulator pass, 73 native coordinates supplied all four harmonic HQ fields and ten supplied FD-BWE fields. The ten classes comprised one noise, two transient and seven normal. An independent extraction from the received octets matched all 332 populated CSV cells at the 83 coordinates, and checked absent cells across all eleven appended columns. The CSV SHA-256 is `e7a57c746d4291674fb19c53fcd64a08352315e92e8b2ad6f639dc00572eda0f`. [Clean receiver receipt](fields-clean.json) · [Field comparison](clean.py)

A second clean run staged the 106-file combined programme listener with the November 27 3205 kHz IQ. One normal receiver invocation recovered 1,320 words (26.40 s). Both full-length WAVs matched their previous SHA-256 values. The eight current distributions include both extraction modules and the FD-BWE lookup table. The manifest ledger records each preceding and current identity so that earlier standalone checks can be reproduced from the preceding Git tree. [Clean listener receipt](programme-clean.json) · [Manifest identities and source pins](runtime-manifests.json)

From the repository root, with NumPy, SciPy, the pinned Dream build, the original IQs and the programme listener dependencies installed, run the two independent checks. Each JSON output must be a new path. [Programme listener requirements](../../../receiver-control/programme-listening/README.md)

```sh
s=examples/dec01/direct-acoustics/hq-harmonic-suffix
w=work/hq-standalone-check
mkdir -p "$w"
python -B "$s/clean.py" work/dec02-spectrum/nov19-duet/170940.cs8 \
  work/dream-clear-control/dream "$w/fields-clean.json"
python -B examples/receiver-control/programme-listening/standalone.py \
  work/dec01-iq/nov27-research/KCBS2_20261127T061722Z_3205kHz_IQ.wav \
  work/dream-clear-control/dream "$w/programme-clean.json" \
  --graph work/dec02-spectrum/contextual-speech/xlsr9.onnx
cmp "$w/fields-clean.json" "$s/fields-clean.json"
cmp "$w/programme-clean.json" "$s/programme-clean.json"
```
