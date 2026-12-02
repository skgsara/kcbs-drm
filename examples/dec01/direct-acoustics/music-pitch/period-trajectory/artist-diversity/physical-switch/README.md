# An experimental music estimate from the received TCX pitch flags

A single KCBS IQ recording produces a 32 kHz mono estimate of the musical programme. On thirteen newly enrolled public artists, the oscillator followed the source period more closely than the previous seven-recording model on eleven tracks. The improvement survived mixing into the complete signed audio on twelve tracks. The two November 27 passages and one November 19 passage that motivated this experiment also improved. In a separate prospective broadcast test the mixed waveform tied the previous estimator on both recordings. This remains an experimental listening profile. The measurements establish recoverable musical periodicity. The fidelity of the full tune, voices and words remains open. [Registration](protocol.md) · [Fresh recordings and licenses](artists.json) · [Prospective broadcast comparison](../broadcast-transfer/README.md)

## Listen or reproduce

The three WAVs come directly from the single-input receiver runs in this directory. They contain the broadband estimate and synthesized bass. No public recording enters playback. [November 27 primary, 12 s](nov27-primary.wav) · [November 27 second, 12 s](nov27-second.wav) · [November 19 duet, 6 s](nov19-duet.wav) · [IQ, WAV and native coordinate checksums](listening.json)

From the repository root, with the offline Dream receiver built and the repository’s Python dependencies installed, run the whole November 27 capture with the following command.

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/artist-diversity/physical-switch
python -B "$study/receive.py" input-iq.wav switch-output
```

Output goes to `switch-output/music/estimate-001.wav`. The receiver reports the timing of each WAV, its received intervals and the count of modeled samples in `switch-output/report.json`. Normal reception saves the native transport and service reports under `switch-output/radio/`. Actual gaps start a fresh model trajectory. The audio writer inserts silence on the native timeline for short gaps and opens a new WAV after a long gap. The optional `--dream PATH` selects an existing offline build. Specify an unused output directory.

The fixed November 19 duet starts at native word 2,597,253,360. This command consumes the complete 912 kHz signed-byte IQ file, combines reacquisition passes, then renders the registered 300-word run. Omitting the last two flags renders every recovered interval.

```sh
python -B "$study/receive.py" 170940.cs8 duet-output --sample-rate 912000 \
  --reacquire --start-native 2597253360 --words 300
```

Both commands were repeated in fresh directories. Each directory contained one original IQ recording, 77 checksum-verified runtime files, the offline Dream binary and its five project-linked shared libraries. A Python audit hook denied reads from the source checkout and imports of scikit-learn. The complete 3205 kHz playback and all 192,000 duet samples matched the signed forecasts byte for byte. The receiver consumed 360,000 and 62,746,880 original complex pairs respectively. It recovered 1,320 and 2,979 complete words across the two recordings. The two checked outputs had zero inserted silence and zero samples at the PCM rails. [Clean November 27 replay](clean-3205.json) · [Clean November 19 replay](clean-duet.json) · [Reproduction script](clean.py) · [Runtime hashes](runtime-files.json)

## Measured signal

The earlier seven-recording and 119-recording estimators each decode a complete run of 20 ms states. Where a received transform-coded EVS word supplies pitch in both possible layouts, playback uses the original state. This occurs when the received mode octet masked by `0xfc` equals `0xfc` and the received octet at zero-based position 6 has both `0x18` bits set. On other words it uses the 119-recording state. The oscillator and bass share that chosen sequence and carry phase continuously within each native run. Both estimators, the reference-independent rule, the bass amplitudes and the broadband estimate were fixed before enrolling the fresh comparison artists. [Implementation](hybrid.py) · [Prediction record](forecasts.json) · [Previous model and training](../README.md)

The table counts reliable reference words whose frequency was within one semitone. “States” measures the receiver's selected frequency. “Signed audio” measures the actual emitted broadband waveform by autocorrelation. “Shifted” displaces the hybrid state track by two seconds and rerenders the oscillator and bass.

| Previously evaluated broadcast interval | Reliable 20 ms words | Previous → hybrid states | Previous → hybrid signed audio | Shifted signed audio |
|---|---:|---:|---:|---:|
| Nov 27 primary CD comparison | 473 | 320 → 322 | 253 → 255 | 78 |
| Nov 27 second CD comparison | 553 | 101 → 119 | 81 → 97 | 27 |
| Nov 19 duet comparison | 217 | 37 → 70 | 32 → 61 | 11 |

The primary oscillator-only output held at 316/473. Full-waveform spectral distance for the hybrid was 10.695 dB on the first CD passage, 15.722 dB on the second and 9.532 dB on the duet. The previous profile scored 10.703, 15.749 and 9.537 dB under the same reference normalization. Independent time-domain dot products reproduced every period count in the three radio rows across the two component models, hybrid and displaced control. The November 27 secondary carrier and two authored packet-fill controls also reproduced identical predictions. [Source and comparator scores](results.json) · [Independent period recount](independent.json)

| Authored panel | Tracks | Median gain in states | Median gain in signed audio | Tracks with better signed audio |
|---|---:|---:|---:|---:|
| Fresh artists registered for this rule | 13 | +9.45 percentage points | +2.65 pp | 12/13 |
| Previously evaluated FMA tracks | 16 | +1.23 pp | +1.94 pp | 10/16 |
| Previously evaluated additional FMA tracks | 7 | 0.00 pp | +3.34 pp | 7/7 |
| Previously evaluated named performances | 8 | +4.03 pp | +1.47 pp | 6/8 |

The fresh-artist 95% recording-bootstrap intervals were +5.99 to +22.71 percentage points for ordered states and +1.18 to +8.78 points for the signed broadband audio. The median signed full-spectrum improvement was 0.007 dB with a 95% interval of −0.022 to +0.026 dB. These comparisons used public stock encodings and the masked receiver projection. The independent radio test measured the first 2.4 seconds of the November 27 reception and four further ten-second November 19 duet passages. Hybrid and previous signed-waveform counts tied at 2/69 and 630/1,491. Its predeclared requirement for improvement on at least one new broadcast interval failed. [Fresh cohort provenance](encoded.json) · [Complete results](results.json) · [Independent radio protocol and findings](../broadcast-transfer/README.md)
