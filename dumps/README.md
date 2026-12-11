# dumps/

This folder holds six MSC dumps and two mask tables. The MSC dumps carry the names of the three KiwiSDR recordings made on 2026-03-16 on 3,205 kHz, which are in [recordings/](../recordings/README.md). An MSC dump is the Main Service Channel output of the Dream receiver. Each record is a 4-byte length followed by 728 bytes, which are four 182-byte packets ([build/README.md](../build/README.md#check-the-receiver-on-a-bundled-capture)). The front page renders its 19 min 6 s March replay from these dumps ([March quickstart](../README.md#play-or-render-the-bundled-1906-recording)). The two mask tables are for the recordings of 2026-11-19 and 2026-11-27. The second is described in [docs/nov27-mask-validation.md](../docs/nov27-mask-validation.md).

## Status

This folder holds dated records: capture data of 2026-03-16 and mask tables for recordings of 2026-11-19 and 2026-11-27. Its eight data files are not edited. No commit has changed them since the first commit of the repository on 2026-11-27.

- The folder has no child folders. No file here is frozen, registered or pinned by a manifest.
- Other files record the sha256 of all six MSC dumps: the census of 2026-11-30 ([README.md](../examples/nov30/handoff-review/census/README.md), [tables.md](../examples/nov30/handoff-review/census/tables.md) and [census.json](../examples/nov30/handoff-review/census/census.json)) and the mask benchmark's [split.json](../examples/nov28/blind-mask-benchmark/split.json). [core/SPEC.md](../core/SPEC.md) gives their sha256 prefixes.
- The tests of the frozen `core/` folder read every `dumps/*.msc.bin` as input ([core/test_core.py](../core/test_core.py)).
- Other files record the sha256 of both mask tables. `nov27-measured-masks.json` is recorded in [freeze.json](../examples/nov15/validation/replay-43004924/freeze.json), [coverage.json](../examples/nov27/validation/jl1edu-43897717/coverage.json) and [split.json](../examples/nov28/blind-mask-benchmark/split.json). `nov19-measured-masks.json` is recorded in [freeze.json](../examples/nov15/validation/replay-43004924/freeze.json).
- **Do not read the MSC dumps in a mask benchmark method run.** They are the source of the benchmark's transfer split ([protocol.md](../examples/nov28/blind-mask-benchmark/protocol.md#splits)). Its [rule 1](../examples/nov28/blind-mask-benchmark/protocol.md#rules) says a method must not read `dumps/*.msc.bin` for any group it is scored on. [Amendment 1](../examples/nov28/blind-mask-benchmark/amendment-1.md#5-sealing-in-practice) closes `dumps/` (mode 000) while methods run in the one sealed TEST run.

## Contents

The group counts and counter spans of the MSC dumps are from the [eligibility census of 2026-11-30](../examples/nov30/handoff-review/census/README.md). The mask tables number the four positions of a cycle 1 to 4. Position p in a mask table is role p - 1.

| File | Date | What it holds |
|---|---|---|
| [hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin](hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin) | 2026-03-16 | Is the MSC dump for the 19:49:43 UTC recording (284,016 bytes). It has 69 complete groups, counters 25463783-25463852. |
| [hl5ntr.ddns.net_2026-03-16T19_51_14Z_3205.000__c000.msc.bin](hl5ntr.ddns.net_2026-03-16T19_51_14Z_3205.000__c000.msc.bin) | 2026-03-16 | Is the MSC dump for the 19:51:14 UTC recording (334,524 bytes). It has 88 complete groups, counters 25463859-25463947. |
| `hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c00N.msc.bin`: [c000](hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c000.msc.bin), [c001](hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c001.msc.bin), [c002](hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c002.msc.bin), [c003](hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c003.msc.bin) | 2026-03-16 | Are four MSC dumps for the 19:53:42 UTC recording (731,268, 730,536, 731,268 and 311,832 bytes). They have 240, 241, 215 and 80 complete groups and together span counters 25463983-25464737. The counter range of each file overlaps the next by 23 counters. |
| [nov19-measured-masks.json](nov19-measured-masks.json) | 2026-11-19 | Is a table of measured mask estimates for 85 groups (counters 43287532-43288699) of the November 19 recordings on 6140 kHz: 85 role-1, 20 role-2 and 17 role-3 masks, with the sha256 of each data unit. |
| [nov27-measured-masks.json](nov27-measured-masks.json) | 2026-11-27 | Is the mask table for the 30-second capture of November 27: 22 groups (counters 43854885-43854910) with 2 role-0, 20 role-1, 18 role-2 and 15 role-3 masks. |
