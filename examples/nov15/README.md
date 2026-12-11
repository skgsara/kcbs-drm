# examples/nov15/

This folder holds one study, `validation/`, built on the IQ recording made on 2026-11-15 at 10:58 UTC on 3205 kHz. The recording is 199.89 s long at 12 kHz and has 109 complete groups. The recording itself is not in the folder; `validation/target-43004924.json` gives its sha256. The study sets the blind four-position receiver milestone: recover all 60 EVS words of an unseen, CRC-good counter from raw IQ alone. Its first target is counter 43004924. The milestone is described on the front page under [Receive a recording from IQ](../../README.md#receive-a-recording-from-iq) and in [docs/receiver-handoff-2026-11-28.md](../../docs/receiver-handoff-2026-11-28.md#starting-the-next-field-test).

## Status

This folder holds dated records of development work. Its files are not edited.

- No child folder is frozen, registered or hash-pinned.
- Records in other folders give the sha256 of 2 of the 16 files in [validation/](validation/README.md):
  - `field-check-43005013/data_units.npz` is named in the eligibility census of 2026-11-30 ([examples/nov30/handoff-review/census/README.md](../nov30/handoff-review/census/README.md), `tables.md` and `census.json`), in [examples/nov28/dual-iq-1228/history/sources.json](../nov28/dual-iq-1228/history/sources.json) and in [examples/nov28/nb-transition/public-census.json](../nov28/nb-transition/public-census.json);
  - `complete-counters.csv` is named in [examples/nov28/dual-iq-1228/history/sources.json](../nov28/dual-iq-1228/history/sources.json).
- Inside the study, `replay-43004924/freeze.json` and `origin-43004924.json` record the sha256 of `target-43004924.json`. `replay-43004924/prediction.json` records the sha256 of the other three files in `replay-43004924/`.

## Contents

| Folder | Date | What it holds |
|---|---|---|
| [validation/](validation/README.md) | 2026-11-15 (recording) | Has the receiver milestone for held-out counter 43004924 and its protocol; the frozen receiver at commit `792a808` supplied 0 of 60 complete EVS words, with 15 erasures at each position. |
