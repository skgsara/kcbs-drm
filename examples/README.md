# examples/

This folder holds the studies, tests and registered runs of the project, with their notes,
inputs, scripts and results. Each sub-folder is named after a date: the day the work was done, or
the day of the recording it studies (`nov19` holds audio from the November 19 broadcast). The one
exception is `receiver-control`, a test transmission with known content and its child studies.
For the meaning of the project's terms, see the [glossary](../docs/glossary.md).

Most studies have a `README.md` that states the question and the result. Some, mostly
registrations, have only a `protocol.md`, with the result in a `results.md`, `test-results.md`,
`addenda.md` or JSON file beside it. Most studies also have JSON receipts and the scripts that
produced them. A few keep the receipts in a `results/` folder. A `protocol.md` written before a
run fixes the rule that run is judged by.

## What must not change

- The files here are dated records of development work and are not edited. Many have their sha256
  recorded in another file, and editing such a file breaks that record.
- `dec03/` is frozen. No file in it changes.
- `dec05/m1-capture/` is the registered M1 capture pipeline (352 files). No file in it changes.
  Its listen-session spec, [`LISTEN-SESSION-SPEC.md`](dec05/m1-capture/LISTEN-SESSION-SPEC.md),
  also hash-pins 13 files elsewhere in `examples/`: 11 in `dec03/` and 2 in `dec04/scheduler/`
  (`frame_policy.py` and `scheduler.py`).
- Several studies are registrations. Most have a `protocol.md` that fixes how the run is judged.
  Four registrations in `dec01/` and five in `dec03/` also have a `MANIFEST.sha256`. It records
  the sha256 of the protocol, the code and some input files at registration, and other records
  cite those hashes. The three registrations in `nov30/` have no `MANIFEST.sha256`.
- A file named in a manifest keeps its content. These `MANIFEST.sha256` files also pin 11 files in
  `examples/` outside `dec01/` and `dec03/`: `nov28/blind-mask-benchmark/split.json`, 7 files in
  `nov30/a3h/`, 2 in `nov30/byte-sensitivity/` and `dec02/keyed-speech/score_am.py`.
- The readability pass of 2026-12-11 added this file and a `README.md` in the nine dated folders
  that had none (`jun16`, `nov15`, `nov19`, `nov27`, `nov28`, `nov30`, `dec01`, `dec04`, `dec05`).
  It changed no other file here.

## Folders, oldest first

The dated folders are in date order. `receiver-control` comes last.

| Folder | Date | What is in it |
| --- | --- | --- |
| [jun16](jun16/README.md) | June 16 (year not given) | Has one study, `transport/`: combining 3205 kHz and 6140 kHz packets completed the damaged data unit of counter 32088106. It has two small MSC excerpts. |
| [nov15](nov15/README.md) | 2026-11-15 recording | Has one study, `validation/`: the blind four-position receiver milestone for held-out counter 43004924, from the 10:58 UTC 3205 kHz recording. |
| [nov19](nov19/README.md) | November 19 broadcast | Has three audio files (two MP3s and one WAV) from the November 19 broadcast. |
| [nov27](nov27/README.md) | 2026-11-27 to 11-28 | Is the November 27 programme example: a 30 s radio reconstruction with replay files and a frame ledger, the receiver's NPZ inputs, and 12 sub-folders of EVS field checks and IQ reception tests in `validation/`. |
| [nov28](nov28/README.md) | 2026-11-28 to 11-30 | Has 27 child folders (field receptions, checks of EVS field rules, the pre-registered mask-byte benchmark and its label sets, a review and two audits) and a note on two member-reported counters. |
| [nov30](nov30/README.md) | 2026-11-30 to 12-01 | Has the review of the HQ blind-recovery handoff, two rounds of follow-up studies (`a3h`, `a3h2`), and the registered A1 byte-sensitivity, A2 identifiability and C key-sweep studies. |
| [dec01](dec01/README.md) | 2026-12-01 to 12-03 | Has four registrations with a `MANIFEST.sha256` (`a3t-v2`, its E1 gate test `a3t-v2-e1`, `a3s-fill` and `b0-carousel`), three of them with a registered run. It also has a design note for roles 2-3, an A1 baseline replay, the direct-acoustics study (101 sub-studies), an audio control built on the directly observed octets and two decoder checks for issue 4. |
| [dec02](dec02/README.md) | 2026-12-02 to 12-03 | Has the sealed TEST run of the per-group text-tail key solver (`scripts/group_text_keys.py`). The solver recovered `ks[0..15]` for 93.8% of complete TEST groups. The folder has the speech and music scores of the keyed listener (`scripts/keyed_listen.py`), which decodes the exact role-0 words from one IQ recording. It also has three keystream rechecks. |
| [dec03](dec03/README.md) | 2026-12-03 to 12-04 | Is frozen. Has studies of which hidden ACELP bytes matter and of the recovery of the LSF, pitch and gain fields from codec structure. Has listeners v1 (`live`), v2 (`live-v2`, failed its held-out rule) and v3 (`live-v3`, passed), and the prospective capture test of v3, which ended on 2026-12-04 with no evaluation. |
| [dec04](dec04/README.md) | 2026-12-04 | Has the capture data packer, the reference-check diagnosis, the Koryo Front streams probe, the per-frame scheduler and its review, a descriptive study (`hq-beam`) and a stopped development round (`v4-k256-prep`). Two scheduler files are hash-pinned by the M1 pipeline. |
| [dec05](dec05/README.md) | 2026-12-05 to 12-11 | Has development studies and notes (keying, live map, music, reference labels, soft combining, the 02:12 UTC probe), tools for a paused probe (`stream-test`) and the registered M1 capture pipeline in `m1-capture/`. |
| [receiver-control](receiver-control/README.md) | 2026-11-28 to 12-02 | Has a 40-group authored DRM IQ test with known EVS words (2,113 exact words, zero wrong), its sender and receiver files, and child studies of single-IQ reception, packet recovery, input formats and estimated programme audio. |

The [front page](../README.md#where-the-project-stands-2026-12-11) says where the project stands.
The M1 result is in the [M1 Registered Report](../docs/M1-registered-report-2026-12-11.md). The
[docs index](../docs/README.md) lists the plans, handoffs and records that these studies come from.
