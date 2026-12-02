# Listen to the estimated musical repeat rate from one IQ file

On a complete KCBS music reception, the normal receiver can play the strongest estimated repeating component as a tone and write its frequency on the 20 ms native word clock. Run from the repository root with the finite-input Dream receiver installed. The only signal input is the IQ recording.

```sh
python scripts/receive_drm_iq.py recording.wav output --music-repeat-rate
```

Listen to `output/estimated-repeat-rate/estimate-001.wav`. To hear both the broadband programme estimate and the repeating component, request both in the same receiver command. Each uses the same native transport projection.

```sh
python scripts/receive_drm_iq.py recording.wav both --refine-music --music-repeat-rate
```

The broadband WAV is under `both/estimated-music/` and the tone is under `both/estimated-repeat-rate/`. The top-level report lists each delivered file. Supply `--dream /path/to/dream` for a separately installed finite-input Dream. Raw CS8 and CF32 IQ use the normal `--sample-rate` and `--offset-hz` options. [Listen to the verified 26.4-second tone](../../../dec01/direct-acoustics/music-pitch/period-trajectory/receiver/3205-full-repeat-rate.wav)

The tone uses a donor-trained estimate of the strongest periodic component. In polyphonic music this component can be a fundamental, a harmonic or a subharmonic. On the registered 12-second November 27 passage, the estimate was within one semitone of the independent album measurement on 320 of 473 reliable frames (67.7%). It matched on 206 of 226 reliable frames with directly signalled TCX period support (91.2%). These figures measure repetition frequency. The tone has synthetic phase and timbre. [Benchmark and model](../../../dec01/direct-acoustics/music-pitch/period-trajectory/README.md) · [Model metadata](../../../../models/kcbs-music-repeat-rate-v1.json)

## Files and native timing

- `estimated-repeat-rate/periods.npz` contains `native_word`, `repeat_hz`, `grid_index`, `frame_grid_index` and `tcx_support`. Each row represents one complete observed word. The native coordinate is 20 × tick + slot. The Boolean flag identifies direct TCX pitch support. Received slots outside that mode still get a model estimate.
- `estimated-repeat-rate/report.json` maps WAV ranges to that clock, records sample and word counts, and pins the exact input projection, numerical model, frequency track and audio files.
- Each gap ends its sequence calculation. The next run restarts oscillator phase, short missing stretches receive digital silence, and a gap of at least 30 seconds starts a new file. Continuous runs retain their sequence history across 30-minute file boundaries. With no KCBS projection the report records zero estimated samples. A different identified service follows its ordinary receiver path. [Sparse-clock regression](../../../../scripts/test_kcbs_music_repeat_rate.py)
- For the exact 12-second registered excerpt, the research command still accepts `--start-native 2631293400 --seconds 12`. Its intentionally cropped sequence can differ from the same time span extracted after whole-programme inference. The ordinary command uses the complete received runs. [Cropped reception](../../../dec01/direct-acoustics/music-pitch/period-trajectory/receiver/README.md)

## Verified receptions

Both November 27 IQ recordings reproduced the earlier research receiver's complete frequency archive and every signed sample. At 3205 kHz the receiver delivered 1,320 words (26.4 s), including 369 with direct TCX support. At 6140 kHz it delivered 1,340 words (26.8 s), including 369 with that support. Both flags together reproduced the same 3205 tone and the earlier refined waveform. A ten-second silent IQ fixture produced zero estimates. On an authored EF0201 service the receiver decoded all 600 clear words and produced zero KCBS estimates. [RF replay receipts](replays.json)

A clean 65-file distribution reproduced both 3205 runs with one IQ recording, the packaged numerical model and finite-input Dream. Python reads of the original checkout and imports of scikit-learn were blocked for all staged processes. Playback requires NumPy and SciPy. The model can be regenerated offline from the seven pinned training donors. [Clean replay](standalone.json) · [Runtime hashes](runtime-files.json) · [Model export](../../../dec01/direct-acoustics/music-pitch/period-trajectory/receiver/export.py)

```sh
check=examples/receiver-control/estimated-music/repeat-rate
python "$check/standalone.py" nov27-3205.wav /path/to/dream new-check.json
```
