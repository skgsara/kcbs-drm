# examples/jun16/

This folder holds one study, `transport/`. It uses Martyn's two MSC dumps of June 16, one received on 3205 kHz and one on 6140 kHz. The folder does not give the year; the collection notes it links are dated 2026-07-07. The study tests what a second frequency adds to transport: packets that pass their CRC on either frequency are combined by counter, phase and position. It is described on the front page under [Record and decode your own captures](../../README.md#record-and-decode-your-own-captures). [examples/receiver-control/packet-repair/README.md](../receiver-control/packet-repair/README.md) also cites the June 16 dumps.

## Status

This folder holds dated records of development work. Its files are not edited.

- No child folder is frozen, registered or hash-pinned.
- Records in other folders give the sha256 of 3 of the 5 files in [transport/](transport/README.md):
  - the two MSC excerpts, `june-3205.msc.bin` and `june-6140.msc.bin`, are named in [examples/nov28/group-boundary/row-continuity/inputs.json](../nov28/group-boundary/row-continuity/inputs.json) and in the eligibility census of 2026-11-30, [examples/nov30/handoff-review/census/census.json](../nov30/handoff-review/census/census.json);
  - `audit.json` is named in [examples/nov28/yokohama-1300/history-receipt.json](../nov28/yokohama-1300/history-receipt.json), under an older path that starts with `kcbs-milestone-public/`.
- `transport/receipt.json` also records the sha256 of both excerpts. [scripts/test_project_evs_group.py](../../scripts/test_project_evs_group.py) reads both excerpts as test input.

## Contents

| Folder | Date | What it holds |
|---|---|---|
| [transport/](transport/README.md) | June 16 (year not given) | Is a two-frequency transport test: combining packets raised complete groups from 412 to 415, and packets from both frequencies completed the phase-0 data unit at counter 32088106 (CRC `76CA`); has two MSC excerpts of 732 and 2,928 bytes. |
