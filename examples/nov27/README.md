# examples/nov27/

This folder holds the November 27, 2026 programme example and the checks made on it. On that day paired 3205 and 6140 kHz recordings caught 30 s of *My Happy Country* by the Wangjaesan Light Music Band. The project rebuilt its 1,500 slots of 20 ms: 355 with mask bytes checked by CRCs of the broadcast text, 795 with mask bytes inferred experimentally from codec checks and comparison recordings, and 350 concealed by the stock decoder. The folder also has the receiver input data, a 3205 kHz reception from JL1EDU in Yokohama, and the checks in `validation/`. The results and replay steps are in [docs/november-2026.md](../../docs/november-2026.md). How the frames and masks were checked is in [docs/nov27-mask-validation.md](../../docs/nov27-mask-validation.md).

## Status

This folder holds dated records of development work. Its files are not edited.

- No child folder is frozen or registered, and no file here is hash-pinned.
- Many files here have their sha256 recorded in another file, in this folder or elsewhere in the repository. Editing such a file breaks that record. Some of these records:
  - [examples/dec01/direct-acoustics/tcx-ltp-pitch/on-air/result.json](../dec01/direct-acoustics/tcx-ltp-pitch/on-air/result.json) records the sha256 of `frames.csv`, `fully-supplied-12s.wav`, `programme.192.gz` and `validation/iq-projection-score.json`.
  - The eligibility census of 2026-11-30 in [examples/nov30/handoff-review/census/](../nov30/handoff-review/census/README.md) records, in its `README.md` and `tables.md`, the sha256 of 11 archives here: `jl1edu-3205-43897717.msc.bin`, `receiver/packets.npz` and nine files in `validation/`.
  - [replay.json](replay.json) records the sha256 of `frames.csv`, `fully-supplied-12s.wav` and both `.192.gz` files. It also holds the sha256 of the G.192 data in each stream and of its decoded PCM and WAV. [replay.py](replay.py) stops when one of the stream hashes differs.
  - Other files in `validation/` are recorded in receipts and protocols in their own sub-folders, in examples/nov28/ and in examples/receiver-control/. For example, [examples/nov28/evs-state-control/expected.json](../nov28/evs-state-control/expected.json) records the sha256 of `validation/swb-gsc/sender-pairs.json`.
- Later studies read some of these files by path. For example, [examples/dec02/keystream-recheck/fullkeys.py](../dec02/keystream-recheck/fullkeys.py) reads both files in `receiver/`.

## Contents

The loose top-level files are listed by kind, one row per kind. Rows are in date order; rows with the same date are in alphabetical order.

| Files or folder | Date | What it holds |
|---|---|---|
| [frames.csv](frames.csv), [reference-comparison.json](reference-comparison.json) | 2026-11-27 | `frames.csv` lists the 1,500 slots with time, counter, phase, cycle, position and source: 355 `text-supported`, 795 `inferred` and 350 `erasure`. `reference-comparison.json` scores the radio waveform against FM and CD recordings. |
| [fully-supplied-12s.wav](fully-supplied-12s.wav), [radio.mp3](radio.mp3) | 2026-11-27 | These are the listening files. `radio.mp3` is the whole 30 s rebuild, with the decoder's concealment. The WAV is the 12 s from 5.20 to 17.20 s, in which no slot is concealed. |
| [jl1edu-2028-reception.json](jl1edu-2028-reception.json), [jl1edu-3205-43897717-iq12.wav](jl1edu-3205-43897717-iq12.wav), [jl1edu-3205-43897717.msc.bin](jl1edu-3205-43897717.msc.bin), [jl1edu-43897469-p0-msc.bin](jl1edu-43897469-p0-msc.bin) | 2026-11-27 | These are files from a 3205 kHz reception by JL1EDU in Yokohama from 20:28 UTC. The JSON has the counts and hashes of this reception and of a simultaneous three-minute 6140 kHz recording. The WAV is a 24 s IQ sample. `jl1edu-3205-43897717.msc.bin` has three MSC records of counter 43897717. `jl1edu-43897469-p0-msc.bin` has one MSC record of counter 43897469. |
| [programme.192.gz](programme.192.gz), [text-supported.192.gz](text-supported.192.gz), [replay.py](replay.py), [replay.json](replay.json) | 2026-11-27 | These are the replay files. The two G.192 EVS streams are the full programme and the 355 text-checked words alone. `replay.py` runs the EVS reference decoder on either one to make 480,000 samples at 16 kHz. It checks that stream's compressed, G.192, PCM and WAV hashes in `replay.json`. |
| [receiver/](receiver/) | 2026-11-27 | Has `packets.npz` and `keys.npz`, the input from which `scripts/render_measured_evs.py` rebuilds the programme with `dumps/nov27-measured-masks.json`. The census lists 24 complete groups in `packets.npz`, counters 43854886 to 43854909. |
| [validation/](validation/) | 2026-11-27 to 11-28 | Has 12 sub-folders of EVS field checks and IQ reception tests (11 with their own README) and 12 loose files. `check.py` recomputes the ten weather-record CRCs and counts frames by evidence class. `evidence.json` is the evidence ledger. The other ten are seven scripts and three result files, among them `iq-projection-score.json`. |
