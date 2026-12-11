# examples/

This folder holds the studies, tests and registered runs of the project, with their notes, small
inputs, scripts and results. Each sub-folder is named after a date: the day the work was done, or
the day of the recording it studies (`nov19` holds audio from the November 19 broadcast). The one
exception is `receiver-control`, a test transmission with known content and its child studies.
For the meaning of the project's terms, see the [glossary](../docs/glossary.md).

Most studies follow one layout: a `README.md` or `protocol.md` that states the question and the
result, a `results/` folder of JSON receipts, and the scripts that produced them. A `protocol.md`
written before a run fixes the rule that run is judged by.

## What may be changed

- `dec03/` is frozen. No file in it changes.
- `dec05/m1-capture/` is the registered M1 capture pipeline (352 files). No file in it changes.
- Several studies are registrations. Their `MANIFEST.sha256` records the hash of the protocol and
  the code before the run, and other records cite those hashes. A file named in a manifest keeps
  its content.
- The readability pass of 2026-12-11 added `README.md` files to folders that had none. It changed
  no other file here.

## Folders, oldest first

| Folder | Date | What is in it |
| --- | --- | --- |
| [jun16](jun16/README.md) | June 16 recordings | One study, `transport/`: combining 3205 kHz and 6140 kHz packets completed the damaged data unit of counter 32088106. Holds two small MSC excerpts. |
| [nov15](nov15/README.md) | 2026-11-15 recording | One study, `validation/`: the blind four-position receiver milestone for held-out counter 43004924, from the 10:58 UTC 3205 kHz recording. |
| [nov19](nov19/README.md) | November 19 broadcast | Three audio files (two MP3s and one WAV) from the November 19 broadcast. |
| [nov27](nov27/README.md) | 2026-11-27 | The November 27 programme example: a 30 s radio reconstruction with replay files and a frame ledger, the receiver's NPZ inputs, and 12 codec-field and IQ checks in `validation/`. |
| [nov28](nov28/README.md) | 2026-11-28 | 27 studies (field receptions, codec-rule checks, the blind mask-byte benchmark and its label sets, reviews) and a note on two member-reported counters. |
| [nov30](nov30/README.md) | 2026-11-30 | The review of the HQ blind-recovery handoff and two rounds of follow-up studies (`a3h`, `a3h2`), the registered A1 byte-sensitivity and A2 identifiability studies, and the C key sweep. |
| [dec01](dec01/README.md) | 2026-12-01 to 12-03 | Three frozen registrations and their runs (A3.1-T v2 with its E1 gate test, `a3s-fill`, B0 carousel), a design note for roles 2-3, an A1 baseline replay, the direct-acoustics study (101 sub-studies) and decoder and audio controls for issue 4. |
| [dec02](dec02/README.md) | 2026-12-02 to 12-03 | The per-group text-tail key solver, which recovers `ks[0..15]` for 93.8 % of complete TEST groups, and a keyed listener that decodes the exact role-0 words from one IQ recording. |
| [dec03](dec03/README.md) | 2026-12-03 | Frozen. Which hidden ACELP bytes matter, and the recovery of the LSF, pitch and gain fields from codec structure. Holds listeners v1 (`live`), v2 (failed its held-out rule) and v3 (`live-v3`, passed), and the prospective capture test of v3. |
| [dec04](dec04/README.md) | 2026-12-04 | The capture data packer, the reference-check diagnosis, the Koryo Front streams probe, the per-frame scheduler and its review, and two stopped or descriptive studies (`hq-beam`, `v4-k256-prep`). |
| [dec05](dec05/README.md) | 2026-12-05 to 12-11 | Development notes (keying, live map, music, reference labels, soft combining, stream test, the 02:12 UTC probe) and the registered M1 capture pipeline in `m1-capture/`. |
| [receiver-control](receiver-control/README.md) | 2026-11-28 to 12-02 | A 40-group authored DRM IQ test with known EVS words (2,113 exact words, zero wrong), its sender and receiver files, and child studies of single-IQ reception, packet recovery, input formats and estimated programme audio. |

Where the project stands, and what the M1 capture found, is on the [front page](../README.md).
The [docs index](../docs/README.md) lists the plans, handoffs and records that these studies come
from.
