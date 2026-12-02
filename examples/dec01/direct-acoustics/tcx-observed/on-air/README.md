# Direct TCX fields in the November 27 music broadcast

On the paired 3205 and 6140 kHz IQ recordings from 06:17:22 UTC, **all 810 comparable TCX20 frames agreed with the stock decoder** on the two directly readable gain and noise index endpoints. For each field the parser's index equalled one of the two endpoints. All **570 directly determined long-term prediction flags** matched, including 328 on and 242 off. None of the 810 frames supplied a complete gain or noise index independently of the overlap layout. [Per-receiver receipt](result.json)

| IQ projection | All received slots | Supplied reference words in overlap | Historical erasures in overlap | Received TCX slots | Comparable TCX slots | TCX immediately after erasure | Exact LTP flags compared | Mismatches |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 3205 kHz | 1,320 | 990 | 330 | 1,015 | 803 | 101 | 565 | 0 |
| 6140 kHz | 1,340 | 1,005 | 335 | 1,023 | 810 | 103 | 570 | 0 |
| Union | 1,340 | 1,005 | 335 | 1,023 | 810 | 103 | 570 | 0 |

The 6140 kHz projection covered every slot and octet present at 3205 kHz. The two receivers agreed on all 232,320 shared direct bits. The union yielded at least one invariant gain-index bit on 785 comparable TCX frames and at least one invariant noise-index bit on 413. Every such bit matched the parser. Another 213 observed TCX slots coincided with historical erasures and had no reference indices to score. The 810 compared modes were 27 FC, 13 FD, 163 FE and 607 FF.

## Timeline and controls

Each released ledger row identifies a counter, phase, cycle and one-based position. The reception arrays use tick = 3 × counter + phase and slot = 4 × cycle + position − 1. The scorer checks the two recording projection hashes, the matching A00002 identity, the compressed stream and ledger hashes, and every overlapping directly received octet against the supplied words. Scoring uses the archived reader for this mapping. [Prior IQ alignment](../../../../nov27/validation/iq-projection-score.json)

The stock and trace-only decoders replay the 30-second, 1,500-slot stream from the beginning, retaining all 350 explicit erasures in their original order. Both reproduce the released 16 kHz PCM SHA-256, `fd777a6aab598bbeedcb226078a551e46a2b065ecdb4f290a5a79455a9e96194`. All 810 comparable TCX frames had at least one previous erasure somewhere in this timeline. The stock trace locates the gain at bit 41 in this particular reference for all 810. The separate authored control exercises both bit 41 and bit 42. The IQ field reader preserves both layouts. [Stock field definitions and authored control](../README.md)

The reference ledger marks 255 of the 810 frames as text-supported and 555 as inferred. Archival FM and CD recordings contributed to the historical reconstruction. The field extractor receives only the radio projection. The full historical words and their stock decoder state enter the separate validation path. This checks the field observations against that reconstruction and leaves its unavailable broadcast octets independently unverified. [Historical audio provenance](../../../../../docs/november-2026.md)

For a negative control, the first comparable frame with an invariant LTP flag was frame 140, counter 43854888, phase 0, cycle 0, position 1. In a scratch copy, flipping both possible flag bits in directly observed octet 6 changed the reported flag from off to on. The stock parser still reported off. The flag comparison detected the change, and the other applicable field checks continued to pass.

## Replay

Build stock TS 26.443 under `work/evs_gcc_independent` with the corresponding source in `work/ref/evs/src/c-code`. Supply the November 27 IQ projection files at the two paths in the earlier [alignment receipt](../../../../nov27/validation/iq-projection-score.json). Run from the checkout root with a fresh work directory.

```sh
study=examples/dec01/direct-acoustics/tcx-observed/on-air
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 /workspace/.venv/bin/python \
  "$study/compare.py" --work work/dec01-iq/tcx-nov27-replay
```

The scorer rebuilds the trace-only stock decoder by default. Pass `--trace-decoder work/dec01-iq/tcx-observed/EVS_dec_trace` to reuse the executable from the adjacent authored control. A new build path can change the executable hash because C assertions include source paths. The PCM hashes, coordinates, field counts, mismatches and negative control can be compared directly with the [saved result](result.json).
