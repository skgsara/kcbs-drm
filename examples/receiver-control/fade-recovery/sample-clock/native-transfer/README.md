# Does the independently measured March clock improve native reception?

The measured +74.810606 ppm correction recovered 47 additional complete 22-octet words on the March 16 Daegu broadcast. **The sign-reversed control recovered all 47 of the same words and another 40.** Both arms repeated the native MSC and FAC hashes of the contributing receiver profile. The native results support demodulation diversity on this file. They do not establish an advantage specific to the measured clock direction. [Frozen native comparison](protocol.md) · [Native source, packet and sample hashes](results.json) · [Independent RF transfer](../transfer/README.md)

| Same-IQ assembly | Packets | Complete DUs | Complete groups | Words with 22 received octets |
| --- | ---: | ---: | ---: | ---: |
| Strongest earlier combined receiver | 8,908 | 2,216 | 728 | 44,534 |
| Earlier receiver + measured positive rate | 8,918 | 2,217 | 728 | 44,581 |
| Earlier receiver + negative control | 8,926 | 2,219 | 728 | 44,621 |

The positive correction contributed ten packets and completed DU tick 76,393,831. The opposite arm reproduced the same bytes at all ten positions and additionally completed ticks 76,391,980 and 76,391,981. The two unions preserved all 979,988 prior direct octets. Each wire addition had its own transmitted packet CRC, counter/phase witness and A00002 FAC identification. Both shared nominal tuned inputs and signed rate conversions had zero clipped components. The counts refer to the same source's distinct native words. [Fixed-rate results](results.json) · [Previous narrow-line union](../../narrow-lines/transfer/README.md)

From the repository root, use the earlier checked narrow-line native receipts and the repository's original Daegu IQ:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TMPDIR=/dev/shm python -B examples/receiver-control/fade-recovery/sample-clock/native-transfer/replay.py
```
