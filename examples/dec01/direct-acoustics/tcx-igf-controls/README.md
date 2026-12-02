# Direct TCX harmonic-mapping and high-band envelope controls

Two November 27 receptions independently yield the same TCX control archive over the registered 12 seconds. Of the 527 TCX20 words, the received octets determine that **harmonic mapping was off in 188** and that **the high-band IGF envelope was transmitted in 46**. Both statements hold for either possible preceding core and either overlap layout. On the November 28 five-minute IQ those counts are 268 and 63 among 1,582 TCX20 words. These flags describe codec operations. They do not supply envelope values or original audio samples. [November 27 flags](nov27-controls.npz) · [November 28 flags](nov28-controls.npz) · [RF and stock results](results.json)

| Original RF interval | Native received words | TCX20 | Mapping definitely off | Envelope definitely sent | Joint pair restricted | Mapping off / on with recognized predecessor | Envelope sent with predecessor |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nov 27 3205 kHz, 12 s | 600 | 527 | 188 | 46 | 217 | 188 / 15 | 46 |
| Nov 27 6140 kHz, same 12 s | 600 | 527 | 188 | 46 | 217 | 188 / 15 | 46 |
| Nov 28 6140 kHz, full reception | 14,840 | 1,582 | 268 | 63 | 321 | 289 / 18 | 66 |

The optional predecessor check follows the public encoder's previous-core rule on consecutive words in a single stream. It accepts an observed FC–FF TCX20 predecessor or one of the explicitly supported SWB generic, voiced or transition ACELP mode octets. An uncertain or missing predecessor leaves both possibilities open. November 27 has 518 recognized TCX predecessors and nine uncertain cases. November 28 has 1,488 recognized TCX, 22 ACELP and 72 uncertain cases. This additional context restricts the joint pair on 343 and 812 TCX20 words respectively. No tested RF frame establishes the all-zero IGF flag. [Classification rules](fields.py) · [Per-subset counts](results.json)

## What the received bits establish

With bit zero at the full EVS word's most significant bit, the short and long overlap layouts place the LTP flag at 51 and 52. Inactive LTP puts the next syntax at 52 or 53. Active LTP adds an 11-bit index/gain block and moves it to 63 or 64. The previous-ACELP branch skips the mapping flag. The previous-TCX branch reads one flag, and enabled mapping adds an index before IGF. For active LTP, the checker conservatively retains the possible widths from both public ratio tables, 2 through 5, plus the eight-bit ordinary index. For inactive LTP the index takes eight bits. The following all-zero bit determines whether the encoder sent the IGF envelope. A set bit can change decoder-side envelope handling even when output energy remains in that band. [Registered protocol](protocol.md)

Exhausting all 32,768 relevant patterns in the ordinary 22-octet receipt gives two simple sufficient and necessary rules within this conservative calculation.

- Context harmonic mapping is definitely off exactly when bits 51, 52 and 53 are all zero.
- Transmission of the IGF envelope is definite exactly when bits 51 through 54 are all zero. Under both possible preceding cores, no direct pattern establishes that mapping was on or that the all-zero flag was set.

Other patterns still exclude individual *pairs*. For example, when short LTP is off, long LTP is on and bit 64 is one, each layout either sets mapping or sets all-zero. Thus the pair in which both flags are zero is excluded. This occurred on 15 November 27 words and 19 November 28 words. The unconditional results also exclude the two-on pair on 5 and 24 words, and exclude mapping-on/envelope-sent on 9 and 10 words, respectively. These restrictions retain the alternatives within each pair. [Exhaustive results and witness octets](check.json)

## How stock verification worked

A fresh observational build of the public TS 26.443 float decoder recorded the actual TCX header start, LTP flag, previous core, context position and flag, IGF position and returned all-zero flag. The study covered 60,685 authored words from three music recordings, a seeded chord/percussion fixture, KSS and FLEURS readbacks and eight Seoul speakers. Of these, 14,273 were eligible TCX20. Every decoder position and flag pair was admitted by the direct-only calculation. All fourteen signed PCM files matched stock byte for byte. The stock comparator observed 1,283 enabled mappings and 18 all-zero envelopes. Index widths of 2, 4, 5 and 8 occurred. All 13,740 recognized preceding core classifications agreed with the decoder, including 186 ACELP and 13,554 TCX. Sparse-mask tests covered individual missing octets, gaps and the first word of a cropped output. [Observer](observe.py) · [Comparison](verify.py) · [Mask and algebra checks](check.py)

## Read a receiver projection

Run the standalone exporter on a normal receiver's native projection. Both native time options are optional. The end coordinate is exclusive and the exporter retains a physically adjacent predecessor outside the selected output range.

```sh
study=examples/dec01/direct-acoustics/tcx-igf-controls
python "$study/export.py" output/transport/direct-slots.npz controls.npz \
  --start-native 2631293400 --end-native 2631294000
```

The archive includes the absolute `native_word` and unconditional and predecessor-conditioned domains. Bit `1 << (2 * context_enabled + igf_all_zero)` in a joint domain admits that pair. In `*_context` and `*_zero`, −1 means unresolved, 0 clear and 1 set. In `preceding_class`, −1 means unresolved, 0 ACELP and 1 TCX. Only words with an observed TCX20 mode get rows. A partially observed word may still supply exact flags. The exporter requires NumPy and the projection. The full verifier additionally uses the stock sources and registered authored corpus. [Exporter](export.py)
