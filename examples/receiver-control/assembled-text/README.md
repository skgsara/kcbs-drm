# Literal text in assembled data units

Reading the text tail from a separately verified fourth packet also works when an earlier packet in its data unit is missing. On ten independently recorded broadcasts this exposed 199 additional literal blocks. Neither public grammar recovered a full text record from the added bytes. [Member and original recording checks](partial-tail/README.md) · [Seven additional recordings](partial-tail/other-receptions/README.md)

Combining the same IQ recording’s CRC-valid packet observations extended the literal-text scan to 389 blocks at 3205 kHz and 453 at 6140 kHz. The two scans found zero records passing the scrolling-text CRC and framing checks. Each block is the 16 bytes at offsets 698–713 in one complete 716-byte data unit.

| Recording | Primary native triples, blocks | Primary complete assembled units, blocks | Three-pass complete assembled units, blocks | Extra blocks over native scan | Complete literal records |
| --- | ---: | ---: | ---: | ---: | ---: |
| November 15 Web888, 3205 kHz | 327 | 366 | 389 | 62 | 0 |
| 6140you.wav, 6140 kHz | 354 | 410 | 453 | 99 | 0 |

The native and assembled results are alternative scans of overlapping data. The right-hand coverage gain counts each complete counter/phase once. It includes both individual complete phases outside intact native triples and units that another channel-estimator pass completed. These scans leave the received tail bytes unchanged.

For assembled input, every contributing dump must identify the A00002 data service in its own FAC observations. The receiver checks the packet flags, counter/phase and DU CRC from the snapshot, then rechecks each cited packet’s wire CRC and body against its original native row. The assembler quarantines conflicting packet versions. A missing or incomplete data unit breaks the text scan. A record can cross consecutive phases, including the transition from counter 4294967295, phase 2, to counter 0, phase 0. The result includes the exact source ticks, transmitted text CRC, snapshot and provenance digests. To locate its tail in a native observation, look up each record tick’s counter, phase and packet ordinal 3 in the assembly’s provenance.json.

## Authored rollover control

The control puts a literal two-block Korean record across a counter rollover. Two complementary damaged packets prevent either native pass from supplying an intact group. Packet assembly restores the target phase 2, and the next counter supplies phase 0. An earlier phase 1 remains damaged on both passes. The resulting scan reads three complete block coordinates in two separate runs. It accepts the single text record **오늘의 방송입니다** with transmitted CRC `C792`. The supplied FAC observations are part of this authored packet-level test.

Run the control and its negative tests from the repository root.

```sh
python examples/receiver-control/assembled-text/assembled_text_control.py work/assembled-text-control
python -m unittest discover -s scripts -p test_direct_kcbs_text.py
```

The tests cover conflicting CRC-valid packet copies, a wrong data-unit CRC, a wrong text CRC, a missing block, a missing receipt flag, missing provenance, a mismatched native packet and an unidentified contributing pass. [Coverage receipt](receipt.json)
