# Does re-encoding the November 15 stream identify its time in the 3205 kHz IQ?

**The encoder probe recovered the known November 28 broadcast timing within 15 ms. It could not establish a time for the November 15 stream in the original 3205 kHz IQ.** Discovery and held-out confirmation selected positions 22.90 seconds apart. At the discovery position, the average correlation on the held-out audio fell to −0.071. [Prespecified test](protocol.md) · [Source, projection and score receipts](results.json)

| Input query | Discovery offset | Discovery score | Held-out score at discovery offset | Independently best held-out offset | Best held-out score |
| --- | ---: | ---: | ---: | ---: | ---: |
| November 28 analogue programme | 55.30 s | 0.471 | 0.579 | 55.28 s | 0.590 |
| November 15 article stream | 48.58 s | 0.407 | −0.071 | 25.68 s | 0.432 |
| Unrelated Korean reading on November 15 IQ | 37.50 s | 0.399 | Insufficient feature pairs | 55.30 s | 0.389 |
| Unrelated music on November 15 IQ | 79.20 s | 0.444 | 0.279 | 119.46 s | 0.455 |

Offsets are measured from the first native 20 ms word. For the November 28 control, the query starts exactly 50 seconds into the independently demodulated AM. The previously established source start on the digital timeline is 55.28547 s. Across 14,731 eligible placements on each split, the search recovered that position using innovation energy, bandwidth-extension gain, pitch and mode. Their held-out correlations at the discovery clock were 0.740, 0.679, 0.558 and 0.339 respectively. The strongest held-out placement more than two seconds away scored 0.388. [Independent November 28 RF and timing study](../../../../../dec01/direct-acoustics/simulcast-validation/sideband-reference/README.md)

The article's clean stream yielded 80.065 s of decoded audio and 4,003 reference EVS words. On the original capture, 12,111 placements qualified for discovery and 11,603 for confirmation. At the candidate discovery clock, the held-out words had correlations of −0.227 in ACELP innovation energy, 0.161 in superhighband gain, −0.233 in the TCX gain-bound midpoint, and 0.014 in mode. Moving the held-out query by +2 s raised the score to 0.329. Reversing the time order of its encoder fields and searching again yielded 0.626. The data provide no verified article words or timing-based intelligibility score. [Original IQ receiver validation](../../../../fade-recovery/sample-clock/delivery/original-3205/README.md)

## Reproduction

The search re-encodes source audio with the public 13.2 kb/s EVS encoder. The primary run uses a previously verified transmitter-side change that fixes the bandwidth decision to SWB. Every field reader sees only the 22 octets physically carried by the KCBS word. The separate stock encoder run found no eligible held-out placement for either narrowband source because it supplied too few comparable SWB features. Both runs are included in the receipt. [Encoder build and bandwidth control](../../../../../dec01/direct-acoustics/korean-readback/bandwidth-control/README.md)

The scorer evaluates every frame on the native timeline and preserves the actual gaps. Each half requires at least ten seconds of observed mode headers and at least two eligible feature families. Five 20 ms frames on both sides of each split are excluded so the 200 ms smoothing neighborhoods do not cross between discovery and confirmation. The signed correlations at each selected placement are also calculated from the explicit sample pairs. Reference audio is used offline for this measurement. [Scorer](test_clock.py) · [Public article and file hashes](../../nov15-reference/README.md)

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B \
    examples/receiver-control/programme-listening/original-auditions/article/source-encoder-clock/test_clock.py
```
