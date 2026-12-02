# Received EVS frame-erasure concealment class

For the primary 13.2 kb/s EVS SWB/TBE GENERIC profiles identified by first octet `0x50..0x53` or `0x98..0x9B`, the transmitter carries a two-bit concealment class at zero-based word bits 48 and 49, most significant bit first. Both profiles use the 11.6 kb/s ACELP core allocation. The reader returns the unsigned index 0–3 when word octets 0 and 6 were both received and returns `-1` otherwise. A received class describes one 20 ms frame. For example, the stock `UNVOICED_CLAS` label includes silence, noise and voiced offsets. [Reader](../../../../scripts/evs_direct_fec.py) · [Profile comparison](../unsharpened-generic/README.md)

| Wire index | Class on return from stock `FEC_pos_dec()` |
|---|---|
| 0 | `UNVOICED_CLAS` |
| 1 | `VOICED_TRANSITION` if the previous good decoder class is at least `VOICED_TRANSITION` (2), otherwise `UNVOICED_TRANSITION` |
| 2 | `SIN_ONSET` if the previous good decoder class is at most `UNVOICED_CLAS` (0) or is `INACTIVE_CLAS` (6), otherwise `VOICED_CLAS` |
| 3 | `ONSET` |

The two decisions occur in `lib_dec/FEC_clas_estim.c` in the TS 26.443 floating-point reference. `FEC_dec_class()` reads the index and resolves the code-1 transition. Its caller `FEC_pos_dec()` applies the code-2 onset rule. `last_good` is an input from decoder history. The standalone field reader preserves both class alternatives when that history is unavailable.

### Continuous reception

The acoustic CSV keeps `fec_class` for classes determined by the current word alone. A separate `fec_class_from_history` gives additional classes determined on a continuous run of successfully parsed GENERIC and VOICED frames. For each observed GENERIC index, the reader keeps every previous class compatible with the received fields. It emits a class when every remaining history implies it. In this profile a VOICED word sets the class to `VOICED_CLAS`. Missing fields, unsupported profiles and discontinuities discard the previous history.

On the supplied 3205/6140 kHz IQ, these rules added 282/692 classes to the 1,254/2,118 directly determined from one word. The stock decoder independently agreed with all 961 additional decisions over the four development recordings and the authored signal. To compare against its execution log, run `python examples/dec01/direct-acoustics/fec-speech/check_history.py /tmp/fec-speech` after the replay below. [Stock decisions per recording](history.json) · [Real receiver counts](../reception.json)

## Stock comparison

Four public A1 development speech excerpts and an 84-second authored stream supplied 6,138 matching GENERIC frames. The stock decoder read every reported index at bit 48. There were 5,523 sharpened and 615 unsharpened words. Natural-order playback produced 4,503 unvoiced frames, 559 onsets, 951 voiced frames and 125 transitions. All 125 transition indices were identical on the wire, while stock classified 106 as voiced transitions and 19 as unvoiced transitions. [Stock receipt](result.json)

In the public Korean excerpt, frames 94 and 1590 both have `0x68` in octet 6. Their previous good classes of 3 and 0 produce the two different transitions. Frame 103 has octet 6 equal to `0xA0`, giving index 2. In sequence its previous class was 3 and the decoder returned `VOICED_CLAS`. Replaying that same 264-bit word alone from reset produced `SIN_ONSET`. The receipt includes the encoded-stream hashes and zero-based frame coordinates.

## Received coverage

The counts below use the accepted same-recording diversity transport projection for each capture. A definite class counts code 0 or 3. The two-bit index is observed in all four columns.

| Capture | 0 | 1 | 2 | 3 | Complete indices | Definite class | History-dependent |
|---|---:|---:|---:|---:|---:|---:|---:|
| 3205 | 1,028 | 46 | 291 | 226 | 1,591 | 1,254 | 337 |
| 6140 | 1,658 | 140 | 628 | 460 | 2,886 | 2,118 | 768 |

From the repository root with the stock source, encoder, A1 sources and both transport projections present, point the checker to a fresh output directory. It builds a traced decoder in that directory, compares both history branches, poisons masked octets and tests withholding each required octet. The exhaustive selector test covers all 256 first-octet values. [Replay code](check.py)

```sh
python examples/dec01/direct-acoustics/fec-speech/check.py /tmp/fec-speech \
  --projection work/dec01-iq/issue4-3205/diversity/transport/direct-slots.npz \
               work/dec01-iq/issue4-6140/diversity/transport/direct-slots.npz
```
