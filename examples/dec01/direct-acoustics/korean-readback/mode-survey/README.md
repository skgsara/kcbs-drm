# EVS bandwidth signalled by the received frames

Every one of the **45,565 directly received headers** in the four main broadcast recordings signals **superwideband (SWB)** at 13.2 kb/s. The two November 27 receptions also signal SWB on every received header. The original FLEURS Korean readback differs sharply. Its stock encoder selected **wideband (WB) on 15,533 of 15,660 frames**, despite its SWB maximum setting. [All header values, gaps and per-source counts](results.json)

| Broadcast recording | Received SWB headers | Unknown slots inside received phase span | ACELP | HQ | TCX20 |
|---|---:|---:|---:|---:|---:|
| November 15, 3205 kHz | 7,556 | 2,284 | 4,558 | 468 | 2,530 |
| `6140you.wav` | 8,453 | 7,207 | 8,257 | 192 | 4 |
| November 19 | 14,716 | 1,504 | 7,238 | 1,632 | 5,846 |
| November 28, 6140 kHz | 14,840 | 0 | 12,381 | 877 | 1,582 |
| November 27, 3205 kHz | 1,320 | 0 | 0 | 305 | 1,015 |
| November 27, 6140 kHz | 1,340 | 0 | 0 | 317 | 1,023 |

Unknown slots include missing phases and unavailable first octets within present phases. No classification was assigned outside the first-to-last received phase span. The two November 27 files record the same programme. Their complete first octets agree on all 1,320 shared slot coordinates, leaving 1,340 distinct received headers across the pair. [Direct projections and original cross-reception comparison](../../../../nov27/validation/iq-projection-score.json)

## Natural Korean controls

| Complete source | Frames | WB | SWB | Source-interval WB / SWB |
|---|---:|---:|---:|---:|
| FLEURS, 24 readings, stock bandwidth detection | 15,660 | 15,533 | 127 | 14,573 / 127 |
| Same FLEURS waveform, forced SWB detection | 15,660 | 0 | 15,660 | 0 / 14,700 |
| KSS, 32 readings by one speaker, stock detection | 7,560 | 0 | 7,560 | 0 / 6,265 |
| Seoul Corpus, eight one-minute recordings | 24,000 | 0 | 24,000 | 0 / 24,000 |
| LibriVox Hyun, one Korean recording | 7,500 | 0 | 7,500 | 0 / 7,500 |

Source-interval counts include a frame when its 20 ms center falls within an original recording's sample bounds. FLEURS and KSS also include 960 and 1,295 pause or padding centers, respectively. Only one of the 24 original FLEURS readings contained any SWB headers. The two independent placeholder transmissions of forced FLEURS gave identical first octets. All 32 KSS readings and all eight Seoul speakers yielded SWB throughout. Hyun was measured on the complete, known-source EVS stream. These are measurements of the registered excerpts. [Source-level counts](results.json) · [FLEURS intervention](../bandwidth-control/protocol.md) · [KSS source protocol](../../kss-readback/protocol.md)

## Reading the standard

The 13.2 kb/s primary-mode signalling table has 32 entries. Bits 0–4, in transmission order, index a **joint** table of coder type, signalled bandwidth, sharpening and channel-aware status. For the three low-rate transform entries, bit 5 further distinguishes HQ (zero) and TCX20 (one). At this bitrate both transform branches inherit bandwidth from the joint index. For example, the first octets `f8` and `fc` both carry SWB index 31, but select HQ and TCX20 respectively. The separate two-bit transform bandwidth field in the stock routine applies at rates above 16.4 kb/s. The channel-aware form follows its own header path in the decoder. No surveyed header used it or the invalid 13.2 kb/s narrowband audio entry. A missing masked first octet remains unknown even when a projected array stores a zero in that position. [Stock 3GPP floating-point source, ETSI TS 126 443 V19.0.0](https://www.etsi.org/deliver/etsi_ts/126400_126499/126443/19.00.00_60/ts_126443v190000p0.zip)

`-max_band SWB` caps the stock detector's choice. The transmitted category is observable from the joint header. The stock constants label WB as nominal 8 kHz and SWB as nominal 14 kHz. These labels do not measure programme energy, a physical cutoff, or speech intelligibility. For example the forced FLEURS input still comes from original 16 kHz sampled recordings and therefore contains no original frequencies above 8 kHz. KSS originated at 44.1 kHz. [Original FLEURS conditioning](../protocol.md) · [KSS source conditioning](../../kss-readback/channels.md)

## Verification and replay

`build_trace.py` matched the 406 local C sources and headers against the public ETSI archive after line-ending normalization. It built all 231 stock decoder translation units with one added post-decode diagnostic reporting bandwidth, core, bad-frame flag, channel-aware flag, codec mode and bitrate. The classification reads the 13.2 kb/s table from `lib_com/rom_com.c`. `lib_com/bitstream.c` selects the TCX switch in `decision_matrix_core_dec` and implements channel-aware signalling. `lib_dec/decision_matrix_dec.c` sets the ACELP/HQ bandwidth and applies the invalid-signalling check. `lib_dec/dec_prm.c` sets the switched TCX core. The trace does not enter the audio calculation. [Trace build](build_trace.py) · [Survey](survey.py)

All **70,380 complete known-source frames** matched the stock decoder on bandwidth, core, channel-aware flag, codec mode, good-frame status and bitrate. Every traced run generated PCM identical to the unmodified stock binary. These comparisons used complete authored streams. The four broadcast classifications rely on the directly received, CRC-backed header bits. [Known-source traces and output hashes](results.json)

On November 27 the published 30-second programme reconstruction also permitted a separate check. At both 16 and 32 kHz decoder output, stock state agreed on **990** overlapping supplied frames at 3205 kHz and **1,005** at 6140 kHz. The latter include 335 contributor-labelled text-supported frames and 670 inferred frames. The 16 kHz replay reproduced the published PCM byte for byte. This verifies the bandwidth interpretation on an archival reconstruction. The 11 opaque octets per broadcast word remain outside direct reception. [Archival two-rate trace](nov27.json) · [Published replay](../../../../nov27/replay.json)

Run from the project root with the archived benchmark inputs. The optional forced trace was included after its estimated outputs were sealed.

```sh
d=examples/dec01/direct-acoustics/korean-readback/mode-survey
w=work/dec02-spectrum/korean-readback/mode-survey
python -B "$d/build_trace.py"
python -B "$d/survey.py" --trace-forced "$w/survey-replay.json"
python -B "$d/nov27_trace.py" "$w/nov27-replay.json"
cmp "$d/results.json" "$w/survey-replay.json"
cmp "$d/nov27.json" "$w/nov27-replay.json"
```
