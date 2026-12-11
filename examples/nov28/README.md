# examples/nov28/

This folder holds the development work of 2026-11-28 (UTC). Two studies ran on to November 29 or 30. The label set whose seal manifest is in `release-sample-set/` was built on November 29. It has field receptions of KCBS-2 on 3205 and 6140 kHz from the public receivers JL1EDU in Yokohama and 7L4IOU in Edogawa. It has checks of EVS field rules on stock encoder output and on received words. It has the pre-registered mask-byte benchmark and its label sets. It also has a review of the KoryoFront receiver update, two audits and a note on two member-reported counters. The receiver work of the day is described in [docs/receiver-handoff-2026-11-28.md](../../docs/receiver-handoff-2026-11-28.md). The benchmark and the scoring of its four mask methods are described in [docs/mask-benchmark-handoff-2026-11-30.md](../../docs/mask-benchmark-handoff-2026-11-30.md).

## Status

This folder holds dated records of development work. Its files are not edited.

- No child folder is frozen, and none is part of the registered M1 pipeline.
- One file is hash-pinned: `blind-mask-benchmark/split.json`. Its sha256 is in [examples/dec01/a3t-v2-e1/MANIFEST.sha256](../dec01/a3t-v2-e1/MANIFEST.sha256) and [examples/dec01/b0-carousel/MANIFEST.sha256](../dec01/b0-carousel/MANIFEST.sha256).
- Many other files here have their sha256 recorded in another file, in the same child folder, in another child folder or elsewhere in the repository. Editing such a file breaks that record. Some of these records:
  - The eligibility census of 2026-11-30 in [examples/nov30/handoff-review/census/](../nov30/handoff-review/census/README.md) records, in its `README.md` and `tables.md`, the sha256 of 36 archives in 13 child folders here.
  - [service-signalling/broadcast.json](service-signalling/broadcast.json) records a sha256 for each of the ten signalling files it counts, in `standard-service-audit/`, `yokohama-1300/` and `edogawa-audio-branch/`.
  - [release-sample-set/README.md](release-sample-set/README.md) records the sha256 of `release-sample-set/seal.json`, and `release-sample-set/score/run_plan.sha256` records the sha256 of `score/run_plan.json`.
  - `prospective-acquisition/restore.py` has the same sha256 as the `restore.py` named in the registered M1 record [examples/dec05/m1-capture/results/session/block-20261208T204500Z-record.md](../dec05/m1-capture/results/session/block-20261208T204500Z-record.md).

## Contents

Rows are in date order. Rows with the same start date are in alphabetical order.

| Folder or file | Date | What it holds |
|---|---|---|
| [airspy-150-gap/](airspy-150-gap/README.md) | 2026-11-28 | Is a test that counter 43288730 came from seconds 150 to 154 of the November 19 Airspy recording: from those 4 s alone, the three data units of that counter passed all 12 packet CRCs, and the receiver gave zero complete clear EVS words. |
| [bit-evidence/](bit-evidence/README.md) | 2026-11-28 | Is a bit-evidence reporter test on the last 7.34456 s of the November 19 6140 kHz recording labelled 17:31:39: 12 data units passed CRC, and primary counter 43288873 gave zero complete clear EVS words. |
| [blind-mask-benchmark/](blind-mask-benchmark/) | 2026-11-28 to 11-29 | Is the mask-byte recovery benchmark pre-registered in `protocol.md`, its panel of four methods, and the single sealed TEST run of November 29 in `test-results.md`: params top-1 0.426 over 9,015 items, rated "weakened". |
| [clear-evs-controls/](clear-evs-controls/README.md) | 2026-11-28 | Is a check of six public receiver field rules on 12,480 known words from nine official EVS streams: the rules excluded other values in 1,098 words and never rejected the actual value. |
| [common-clock-6122/](common-clock-6122/README.md) | 2026-11-28 | Has the receipts and checks for a 180 s Edogawa IQ recording centered on 6122 kHz, which holds 6100 kHz AM and 6140 kHz DRM on one clock; the DRM receiver pass gave zero MSC rows. The IQ file is on a data branch, not in this folder. |
| [dev-score-audit/](dev-score-audit/README.md) | 2026-11-28 | Is an audit of the benchmark's DEV score receipts: on 100 groups the acoustic method called 34 bits at its 99.5% precision cutoff, with byte top-1 0.168 against 0.024 for the mode prior. |
| [dual-diversity-field/](dual-diversity-field/README.md) | 2026-11-28 | Is a two-station 6140 kHz field test at 14:22 UTC: Edogawa and Yokohama each recorded 90 s of IQ, and the receiver gave zero MSC service rows at both, so nothing was scored. |
| [dual-iq-1228/](dual-iq-1228/README.md) | 2026-11-28 | Is a simultaneous reception at 12:28 UTC: Yokohama on 3205 kHz passed 0 of 1,152 packet CRCs, so the primary result is null; Edogawa on 6140 kHz gave 52 complete groups. |
| [edogawa-audio-branch/](edogawa-audio-branch/README.md) | 2026-11-28 | Is a pre-registered 6140 kHz reception at 13:47 UTC with no complete group: three packets at counter 43949404 passed CRC, and the bit-40 field rule had zero eligible slots. |
| [evs-state-control/](evs-state-control/README.md) | 2026-11-28 | Is a stock EVS decoder control: one changed bit at slot 205 changed the decoded PCM in 28 of the next 34 identical words at 16 kHz, and in 33 at 32 kHz. |
| [four-frequency/](four-frequency/README.md) | 2026-11-28 | Is a study of when 3250 and 6100 kHz AM can be a programme reference for 3205 and 6140 kHz DRM; the November 27 11:05 UTC handoff passes that test. |
| [group-boundary/](group-boundary/README.md) | 2026-11-28 | Is a two-receiver EVS field check: at counter 43908300 a rule on 3205 kHz predicted the high nibble `C` of a byte lost there, and 6140 kHz received that byte as `C1`. |
| [gsc-fields/](gsc-fields/README.md) | 2026-11-28 | Has three EVS GSC field checks on 3 min of 6140 kHz IQ from 00:28 UTC: 115 data units and 32 complete groups; the INACTIVE four-bit rule was right in 8 of 8 cases. |
| [hq-neighbors/](hq-neighbors/README.md) | 2026-11-28 | Is an HQ-class neighbor test fixed before demodulating a 120 s 6140 kHz recording from 01:25 UTC; 0 of 1,068 packets passed CRC, so nothing was compared. |
| [iq-holdout/](iq-holdout/README.md) | 2026-11-28 | Is a held-out receiver test on seconds 154 to 176 of the November 19 wideband recording: 49 data units passed CRC and 16 groups were complete; the first gave zero complete clear EVS words. |
| [koryofront-review/](koryofront-review/README.md) | 2026-11-28 | Is a review of the KoryoFront receiver update. Its authors report first-position audio in 817 of 884 groups and a rise from 1,114 to 1,268 text prefixes; the review checked the starting count of 1,114 prefixes, not the final counts. |
| [member-3205-20min/](member-3205-20min/README.md) | 2026-11-28 | Is the reception of a member's 22 min 48.286 s IQ recording on 3205 kHz, whose WAV is not in the folder: the receiver got 3,335 complete data units and 1,102 complete groups, and all 1,201 packets shared with Edogawa 6140 kHz agreed. |
| [member-text-leads.md](member-text-leads.md) | 2026-11-28 | Is a note on counters 43916890 and 43917329, which a member reported with proposed field values. Neither is in the 14,955-ID inventory; future held-out tests treat both as previously discussed. |
| [nb-transition/](nb-transition/README.md) | 2026-11-28 | Is a narrowband ACELP transition check: in three stock EVS words, payload octets 7 and 25 limit the low two bits of payload octet 24. No word in ten published data-unit archives had this mode. |
| [packet-bit-repair/](packet-bit-repair/README.md) | 2026-11-28 | Is a held-out test on one minute of 3205 kHz IQ: a rule predicting byte `C1` at payload offset 4 for mode `74` was exact on 11 of 30 bytes; all 30 had high nibble `C`. |
| [paired-3250-1657/](paired-3250-1657/README.md) | 2026-11-28 | Is a 16:57 UTC pairing of Yokohama 3205 kHz DRM, which gave zero MSC rows, and Edogawa 3250 kHz AM, with 92.4730215 s of timestamped overlap; the programme comparison produced no score. |
| [prospective-acquisition/](prospective-acquisition/README.md) | 2026-11-28 to 11-30 | Is a plan registered before recording for unattended IQ capture on November 28 and 29, and the mask-method scores on its two sessions: params top-1 0.468 (M) and 0.456 (E) on class A. |
| [same-6140-1232/](same-6140-1232/README.md) | 2026-11-28 | Is a two-site 6140 kHz comparison at 12:32 UTC: counter 43945659 arrived whole at both sites, all 10,560 directly observable bits agreed, and 0 of 60 clear words were verified. |
| [service-signalling/](service-signalling/) | 2026-11-28 | Has `ca_flags.py` and `broadcast.json`, a count of DRM conditional-access flags and SDC type-2 entries in 10 signalling files: 3,832 valid FAC blocks, none with a conditional-access flag set. |
| [standard-service-audit/](standard-service-audit/README.md) | 2026-11-28 | Is an audit of the FAC and SDC control channels in five IQ recordings: all 1,174 FAC blocks that passed CRC declare service `A00002` with one data service and no audio service. |
| [swb-transition/](swb-transition/README.md) | 2026-11-28 | Is a test of whether the stock SWB ACELP transition tag predicts word bits b8 and b9 (the two high bits of payload octet 0), on 120 s of the November 27 12:15 UTC 3205 kHz recording: 148 data units, 35 complete groups. |
| [yokohama-1300/](yokohama-1300/README.md) | 2026-11-28 | Is a scheduled Yokohama 3205 kHz reception from 13:00 to 13:20 UTC: 0 of 3,000 packets passed CRC in the first 10 min; a later pass received counter 43947653 whole. |
| [release-sample-set/](release-sample-set/README.md) | 2026-11-29 | Has the seal manifest (v4) of `s28-new`, a label set of 580 groups (163 labelled) from five recordings of the 2026-11-28 sample release; params scored top-1 0.292 on it. |
