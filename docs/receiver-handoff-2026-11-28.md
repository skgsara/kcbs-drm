# KCBS-2 receiver handoff · November 28, 2026

**The on-air blind-decoding milestone is blocked.** The target is a receiver that takes raw broadcast IQ and supplies all 60 complete EVS words, 15 at each of four positions, for a previously unseen counter. We can verify where those words belong. The field checks still admit multiple clear values for parts of the payload. [Field result and slot-level evidence](../examples/receiver-control/known-field-checks/field-1158/field.md)

## Where the evidence stands

| Recording | Verified result | What remains open |
|---|---|---|
| November 27, 11:58 UTC, 6140 kHz | Counter `43871935` was absent from the frozen local inventory. All 60 slots arrived, with 10,560 directly observed bits. | Of 5,280 bits with unknown clear values, codec checks conditionally fixed 37. The receiver supplied **0/60 complete words**. [Field score](../examples/receiver-control/known-field-checks/field-1158/field.md) |
| November 27 music demo, paired 3205 and 6140 kHz IQ | All 174,240 directly transmitted bits matched across the 990 supplied words in the overlapping interval. At `43854890`, the ledger lists 15 text-supported words and 45 inferred from audio. | The paired radio packets leave 11 octets per word outside the direct comparison. For PCM comparisons, replay the same preceding words and erasures in both decoders. [Music audit and playback checks](../examples/nov28/koryofront-review/README.md#which-music-demo-words-can-the-paired-recordings-verify) |
| November 28 scheduled Yokohama capture, 3205 kHz | The receiver identified service `A00002`. The frozen first-ten-minute run returned no CRC-valid MSC packets. A separate later pass received group `43947653`. | The blind run had no group to score. [Recording, timing and separate results](../examples/nov28/yokohama-1300/README.md) |
| File-only clear test service `EF0201` | From IQ alone, the frozen receiver discovered all 10 intact group occurrences. All **600/600 words** matched the sender across a counter rollover and a repeated counter. | This establishes counter discovery and word ordering for the authored test service. [IQ, receiver command and sender comparison](../examples/receiver-control/counter-discovery/README.md) |

## Starting the next field test

Use `43897717` as a development example and `43004924` to reproduce the earlier frozen receiver's 60 slot decisions. Both counters are already in the project history. Reserve a different counter for a new blind score. [Development IQ](../examples/nov27/jl1edu-3205-43897717-iq12.wav) · [Original milestone and acceptance criteria](../examples/nov15/validation/README.md)

The smallest result that would move the milestone is a rule that predicts one previously unresolved EVS bit on a held-out broadcast counter. Before opening the test interval, record the receiver revision, allowed IQ samples, bit and position to predict, competing values, and the observation that would distinguish them. Compare with a constant prediction on the same eligible slots. Record erasures and ambiguous outcomes explicitly. A matching clear-frame export can score a prediction independently if one becomes available. [Field calibration and baselines](../examples/receiver-control/known-field-checks/README.md)

Use the public release to obtain original IQ without Nextcloud access. Its machine-readable index gives filenames, direct download URLs, sizes and SHA-256 hashes. The 06:17 UTC companion ZIP contains capture metadata and the CRC-checked packet dump. [Sample release](https://github.com/skgsara/kcbs-drm/releases/tag/samples-2026-11-28) · [Recording index](https://github.com/skgsara/kcbs-drm/releases/download/samples-2026-11-28/samples.json) · [06:17 companions](https://github.com/skgsara/kcbs-drm/releases/download/samples-2026-11-28/KCBS2_20261127T061722Z_companions.zip)

From the repository root, these commands check the software and replay the archived counter-boundary audit. All 417 distinct checkable transitions advanced by one. On paired counter `43945659`, removing three rows at different points left 20, 40 or 60 slots correctly placed despite valid packet CRCs throughout. [Boundary evidence](../examples/nov28/group-boundary/row-continuity/README.md)

```sh
python -m unittest discover -s scripts -p 'test_*.py'
python examples/nov28/group-boundary/row-continuity/inventory.py
```
