# Where transition frames carry the superwideband extension

The TS 26.443 decoder begins its 31-bit superwideband time-domain bandwidth extension at **five different absolute offsets** across the seven 13.2 kb/s transition classes. Across ten public authored streams, all 3,071 transition words occupied the class-specific offsets in the table. All nine quantizer indices matched an independent read of the clear authored serial bits. Every complete instrumented decoder waveform matched its original, uninstrumented signed 32 kHz reference. [Stock trace and ten PCM hashes](stock.json) · [Registered scope](protocol.md)

| True stock class | Received first octet | Start bit | Padding after TBE | Words |
| --- | --- | ---: | ---: | ---: |
| TC_0_0 | 0x62 or 0x63 | 233 | 0 | 830 |
| TC_0_64 | 0x61 | 232 | 1 | 457 |
| TC_0_128 | 0x61 | 230 | 3 | 282 |
| TC_0_192 | 0x61 | 227 | 6 | 59 |
| TC64 | 0x60 | 231 | 2 | 371 |
| TC128 | 0x60 | 227 | 6 | 37 |
| TC192 | 0x60 | 233 | 0 | 1,035 |

Bit zero is the most significant bit of the first octet of the 264-bit primary EVS word. The 31 bits are shape gain (5), frame gain (5), five LSF indices (4, 4, 3, 3, 3), mirror (2) and grid (2). The ten streams included all 32 KSS and 24 forced-superwideband FLEURS readings and eight separate 60-second Seoul programmes, totaling 47,220 native words. Each test used its own authored DRM projection to select the physical octets, and its complete G.192 stream solely to obtain the reference. The trace also checked all nine index boundaries for 29,326 further SWB TBE words at offset 233. [Probe implementation](observe.py) · [Original stock call sites and input identifiers](stock.json)

## Receiver output

The standard IQ receiver now writes `transport/direct-transition-tbe.npz` and describes it in `report.json` under `direct_transition_tbe`. The archive stores native `ticks`, zero-based `slots` and received `mode_octets` for each physically observed transition. The arrays `field_names` and `field_widths` define its nine columns. [Receiver exporter](../../../../scripts/received_transition_tbe.py) · [Stock and on-air receiver checks](receiver.json)

For each word and quantizer, `index_domains` is an unsigned 32-bit integer. A set bit at position v admits the raw index v. A zero bitset denotes an **unconstrained field**. A singleton bitset certifies the index. For example, unsigned `0x80000000` certifies index 31 and `0x00000001` certifies index 0. A restricted set such as {1, 2} can carry information without any common one-bit in its two low positions. `known_bit_masks` and `known_bit_values` provide the intersection of the bits common to every possible index. In a mode-only row all nine domains and masks are zero.

| Normal single-IQ replay | Transition words | With a restricted field | With a complete index | Certified index bits |
| --- | ---: | ---: | ---: | ---: |
| Supplied 3205 kHz WAV | 336 | 335 | 97 | 2,724 |
| Supplied 6140 kHz WAV | 502 | 497 | 349 | 8,268 |
| November 28 6140 kHz raw CF32 | 1,037 | 1,037 | 288 | 8,657 |

The normal receiver's sparse vectorized decoder agreed with the independent scalar test on every domain, value and mask in these three archives and all ten authored stock comparisons. Existing packet and direct-projection archives matched their previous bytes on all three broadcasts. The missing-packet test drives the actual KCBS unit-to-octet projection, checks native coordinates and preserves uncertainty for lost extension bits. Five additional independently staged runs exercised the standard speech and music profiles. They preserved the previous WAV fingerprints and the three November 28 speech profiles agreed on the transition archive SHA-256 `7451d3e0a4bed363108d0aa11688f5ad11a49440ea1998c8431a2365fbcf7827`. [Stock and broadcast receipt](receiver.json) · [Packet-loss and independent index tests](../../../../scripts/test_received_transition_tbe.py) · [Isolated speech replay](../../../receiver-control/estimated-speech/waveform-standalone.json)

## What the receiver can certify

Octets 0x62 and 0x63 uniquely identify TC_0_0. Every one of the 830 received words exposed the full shape, frame gain, first LSF index, fifth LSF index, mirror index and grid. The most significant bit of the second LSF index and least significant bit of the fourth were also visible. The third LSF index had no observed bits at this offset.

For 0x60 the allowed starts are 227, 231 and 233. For 0x61 they are 227, 230 and 232. For each field the reader enumerates the index values consistent with every physically possible start and returns their union. A complete index is certified when that union has one member. Bits common to all members can still be certified for a partially observed index. Across all possible starts only the frame gain, first LSF index and grid can be read as complete indices. Their values can differ with the start. [Direct field-domain reader](fields.py)

| First octet | Words | Exact frame gains | Exact first LSF indices | Exact grids |
| --- | ---: | ---: | ---: | ---: |
| 0x60 | 1,443 | 1 | 1 | 144 |
| 0x61 | 798 | 0 | 0 | 29 |
| 0x62 | 469 | 469 | 469 | 469 |
| 0x63 | 361 | 361 | 361 | 361 |

Every returned domain contained the original decoder's index, and every reported bit agreed with stock. Replacing all unreceived octets with independent pseudorandom values produced identical domains. The frequencies in these tables reflect the authored samples. This register constrains a high-band generator; it does not establish broadcast words or intelligible programme audio. [Per-mode partial and complete counts](stock.json)

## Reproduction

Place the reference TS 26.443 floating-point C decoder and registered authored inputs in the repository's established work paths. From the root run the following with GCC, NumPy and SciPy installed. Use a fresh output directory at `work/dec02-spectrum/transition-tbe` for a full rerun.

```sh
study=examples/dec01/direct-acoustics/transition-tbe
work=work/dec02-spectrum/transition-tbe
python -B "$study/verify.py" run --out "$work/check.json"
cmp "$work/check.json" "$study/stock.json"
```

The build inserts read-only probes in two source files of a separate decoder. It records the true class following `tc_classif`, the bit counter before the shape gain and after the grid, the integer indices, and the final ten spaced LSFs and dequantized gains in exact hexadecimal floating-point format. The original sources and reference decode are fingerprinted. The `check` action revalidates an existing set of ten traces without recompiling. [C observer](observe.c) · [Independent field and signed-PCM checks](verify.py)
