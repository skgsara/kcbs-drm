# Can literal text or complete role-0 words supply the issue 4 speech control?

**The complete member recording and the two original IQ attachments supplied zero verified clear role-0 speech anchors.** A new read of the final transport packets recovered 20 additional literal text blocks, including five on the member recording. Across all 4,255 available blocks, the ordinary and extended public text parsers each found zero complete records with a valid transmitted text CRC. The individual packet CRCs, coordinates and literal tail bytes were checked against their cited native MSC observations. [Frozen test](protocol.md) · [Results for all three recordings](results.json)

| Native diversity assembly | Complete DU blocks → available terminal-packet blocks | Additional blocks | Rechecked terminal-packet observations | Role-0 words with all 22 direct octets | Verified complete role-0 words |
| --- | ---: | ---: | ---: | ---: | ---: |
| Member, 22:48.29 at 3205 kHz | 3,357 → 3,362 | 5 | 30,564 | 16,807 | 0 |
| Original 3205 kHz | 413 → 420 | 7 | 3,414 | 2,096 | 0 |
| Original 6140 kHz | 465 → 473 | 8 | 3,108 | 2,383 | 0 |

Each 716-byte data unit carries 16 text-channel bytes at offsets 698–713. They lie within the 179-byte payload of the fourth packet. The normal literal reader requires all four packets to form a CRC-verified unit. This study also read the fourth packet when an earlier packet was missing, provided that the fourth packet had its own valid wire CRC, independently supported phase/counter and identifying FAC signalling. Missing terminal packets break the parsing run. On the original 6140 input the longest uninterrupted run of literal tail blocks increased from 28 to 55. All extra native coordinates and block hashes are recorded. [Ordinary literal reader](../../../../scripts/direct_kcbs_text.py) · [Packet witness checker](../../reacquisition/check.py) · [New reader](verify.py)

An authored, single-pass fixture put the Korean text **오늘의 방송입니다** across the counter rollover. The complete-unit reader had two isolated usable blocks and returned zero records. The four terminal packets recovered the record and its transmitted CRC `C792`. Flipping one text CRC bit before transport encoding gave zero accepted records even though the wire CRCs were valid. Damaging the terminal packet of the incomplete unit also gave zero. [Matched controls](results.json)

## What the issue 4 speech experiment requires

The public control built from the issue 4 handoff supplied a correct 33-octet frame every fourth word. On intervening words with a received GENERIC or VOICED mode header, it also supplied the correct word octets 1, 4 and 7 from the local stock encoder. Those conditions contributed to the observed median 0.582 eSTOI in the adjusted control. In the real member recording, 10,756 intervening words had one of those mode families and all 22 direct octets. The original 3205 and 6140 recordings supplied 2,337 and 4,983 such words respectively. In every one, the native direct-evidence mask contained zero of the three required early octets. A mode header still identifies the coding family. The corresponding early values and complete reset frames remain unresolved. [Control implementation](../../../dec01/direct-acoustics/issue4-acelp/replay.py) · [Control scores](../../../dec01/direct-acoustics/issue4-acelp/README.md) · [Native octet and role census](results.json)

The normal KCBS receiver identifies the A00002 data service and keeps its verified codec-word count at zero. Its literal-text path can report recovered text, and its listening paths estimate audio from partial codec evidence. Three weather-text records previously supplied by the member were independently checked against their submitted record CRCs and the on-air changes at 13 adjacent pairs. That check starts with externally supplied literal bytes. Six submitted audio rows also had zero matches on the 22 directly received octets of any of 66,894 indexed slots in the earlier assembly. The contributor later reported that the text-verified group mapping never reached their original audio renderer. Those records and rows supply no independently received clear word in this source-only test. [Member handoff audit](../../../nov28/member-3205-20min/README.md) · [Normal receiver branch](../../../../scripts/receive_drm_iq.py)

## Reproduction

From the repository root, use the earlier checked narrow-line native deliveries under `work/dec02-spectrum/narrow-runtime`. The script uses only their radio observations and the same three original input files for hashing. Its authored controls are created in a temporary directory. The saved results occupy about 20 KB.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B examples/receiver-control/assembled-text/partial-tail/verify.py
```

A follow-up covered seven other real recordings with reception gaps. It checked 824 record starts made possible by 179 additional literal terminal packets. Neither public grammar accepted a complete record. [Seven additional field receptions](other-receptions/README.md)
