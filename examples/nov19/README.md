# examples/nov19/

This folder holds three audio excerpts from two KCBS-2 recordings made on 2026-11-19 on 6140 kHz. The recordings are labelled 17:09:40 and 17:31:39; these are capture filename times, likely UTC+8. Each excerpt comes from a recording that matched a released performance with the Moranbong Band. The excerpts keep the original time gaps. Standard EVS concealment fills the slots that have no supplied word. All three are mono 16 kHz renders, per [references.json](../dec01/direct-acoustics/nov19-duet/received-period/references.json). The recordings are described on the front page under [November 19 recordings on 6140 kHz](../../README.md#november-19-recordings-on-6140-khz) and in [docs/november-2026.md](../../docs/november-2026.md#november-19-comparison). The front page lists the excerpts with the [November 19 mask table](../../dumps/nov19-measured-masks.json).

## Status

This folder holds dated records of development work. Its files are not edited.

- The folder has no child folders. No file here is frozen, registered or hash-pinned.
- Results files in `examples/dec01/direct-acoustics/` record the sha256 of all three files:
  - [nov19-duet/received-period/references.json](../dec01/direct-acoustics/nov19-duet/received-period/references.json) records all three;
  - [on-air-level/nov19/receipt.json](../dec01/direct-acoustics/on-air-level/nov19/receipt.json) records `mothers-voice.mp3` and the WAV;
  - [nov19-same-iq-reference/matching.json](../dec01/direct-acoustics/nov19-same-iq-reference/matching.json) records both MP3s;
  - [on-air-level/nov19/alignment.json](../dec01/direct-acoustics/on-air-level/nov19/alignment.json) records `mothers-voice.mp3`.
- Scripts of those studies check the sha256 before they read a file, for example [nov19-duet/timing.py](../dec01/direct-acoustics/nov19-duet/timing.py). A changed file makes them stop.
- Because the files are 16 kHz renders, [scripts/build_mask_benchmark.py](../../scripts/build_mask_benchmark.py) lists all three as excluded sources.

## Contents

The three files have the same date, so they are in alphabetical order.

| File | Date | What it holds |
|---|---|---|
| [longing-is-my-happiness.mp3](longing-is-my-happiness.mp3) | 2026-11-19 | Is a 32.4 s MP3 (390,270 bytes) from the 17:09:40 recording, which carried the duet *Longing Is My Happiness*; 750 of its 1,620 slots of 20 ms have a supplied word. |
| [mothers-voice-fully-supplied-8s4.wav](mothers-voice-fully-supplied-8s4.wav) | 2026-11-19 | Is an 8.4 s WAV (268,844 bytes) from the 17:31:39 recording; all 420 of its consecutive slots of 20 ms have a supplied word, for a comparison without gaps. |
| [mothers-voice.mp3](mothers-voice.mp3) | 2026-11-19 | Is a 103.2 s MP3 (1,240,004 bytes) from the 17:31:39 recording, which carried the solo *Mother's Voice*; 2,583 of its 5,160 slots of 20 ms have a supplied word. |
