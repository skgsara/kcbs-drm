# Removing persistent RF carriers completed one member group

The same detector subsequently recovered additional complete data units on three more recordings in a 17-IQ transfer study. The normal receiver now offers `--recover-narrow-lines` following this independent test. [All 17 results](transfer/README.md) · [One-command receiver and signed output](listener/README.md)

Four narrow carriers in the public 22:48 member IQ obscured a packet at native tick **131,725,650**, packet index 2. Subtracting them and demodulating the same IQ recovered its CRC-valid bytes. This completed phase zero and group **43,908,550**, whose 60 received signaling octets identify 39 TCX20 and 21 HQ words. The 1.2-second music estimate now plays through a seven-word gap at positions 10–16. Those 140 ms account for 4,480 restored signed samples at 32 kHz. [Listen to the completed group](member-43908550.flac) · [Native coordinates, octet hash and PCM hash](member-audio.json)

The member receiver advanced from **1,112 to 1,113 complete transport groups**. Its transform-only count rose from **656 to 657**, comprising 202 all-TCX20, 375 mixed TCX20/HQ and 80 all-HQ. The verifier reclassified all complete groups with the public EVS signaling table, matched all 656 prior ledger rows and their received-octet hashes, and checked the single additional counter. It rendered the new group in its full contiguous 15,920-word context. Each of the 60 words supplies 22 of 33 octets. The signed audition uses the project's existing music estimator. No complete broadcast EVS word was verified. The contributor’s 284 selected music groups and 252 reported recoveries still lack a counter-by-counter match on this IQ. [Earlier group ledger](../member-transform-groups.csv) · [Verifier](member_audio.py) · [Issue 4 handoff](../../../../docs/issue-4-handoff.md)

| IQ recording | Extra checked packets | Extra complete data units | Extra complete groups | Extra words with all 22 carried octets |
| --- | ---: | ---: | ---: | ---: |
| Original November 15 3205 kHz | 2 | 0 | 0 | 8 |
| Original 6140 kHz | 0 | 0 | 0 | 0 |
| Edogawa 6140 kHz | 0 | 0 | 0 | 0 |
| Member 3205 kHz | 1 | 1 | 1 | 7 |
| November 27 long 3205 kHz | 0 | 0 | 0 | 0 |

The fixed detector selected positive-frequency lines at 1,597.5, 2,347.5, 3,097.5 and 3,660 Hz on both qualifying inputs. It selected none on the other three. Two native profiles then demodulated each qualifying IQ after narrow complex subtraction. Writing the filtered IQ in signed 16-bit format clipped 380 components on the member IQ and zero on the original 3205 kHz IQ. All 13,445 prior member packets, 3,356 data units and 1,112 complete groups matched byte for byte in the new union. Its 122,300 packet-witness entries checked against native received data. The new packet had one native wire witness. The registered adoption criterion required extra complete data units on two recordings. One of five passed. [Detector and synthetic control](survey.json) · [Original recordings](replay.json) · [Member comparison](member-receipt.json) · [November 27 comparison](nov27-receipt.json)

On the original 3205 kHz recording the two new packets were indices 0 and 3 of tick 129,014,970. Earlier short restarts recovered the same packet indices at a different tick, 129,015,012. The joint union held 1,679 verified packets and 8,384 words with all 22 carried octets. Its 413 complete data units and 129 complete groups matched the baseline counts. [Chronological packet union](union.json)

To reproduce, prepare the existing [pilot-centered native receiver outputs](../README.md), [complete long runs](../long-results.md) and [gap-restart result](../targeted/README.md). Run the study on the original recording for each row, using the project Python environment. The first four commands create their scratch output directories under `work/dec02-spectrum/fade-recovery/narrow-lines`; the final verifier can be repeated on those outputs. [Initial protocol](protocol.md) · [Long-recording protocol](held.md)

```sh
export OPENBLAS_NUM_THREADS=1
python -B survey.py
python -B replay.py
python -B merge.py
python -B held.py
python -B member_audio.py
```
