# Original 6140 kHz recording with the station-trained speech profile

[Listen to 8.86 seconds from the original 6140 kHz attachment](6140-station-speech.flac). The excerpt starts at **83.94 seconds** on the receiver's native listening timeline. The same 443 consecutive frames were selected for the earlier original-IQ audition. This is the normal station-profile output at its delivered level.

The receiver processed all 6,979,584 complex sample pairs in `6140you.wav`. Its 12,461 packet observations reproduced the previous reception, including all 9,512 fully observed 22-octet frames. Those frames supported 190.24 seconds of speech and music. The speech correction changed 5,992,897 samples, reached a peak of 17,395 and preserved all 3,947,520 gap samples as digital silence. The independently rendered stable music reproduced its earlier complete WAV hash. The receiver recovered zero complete 33-octet EVS words. [Full output and wire hashes](results.json) · [Earlier bundled comparison](../bundled-stable/README.md)

The repository-only command with `--bundled-pitch --station-speech` reached the same 190.24 seconds of supported playback. The original 6140 kHz IQ was its only signal, and ONNX imports and graph file reads were disabled. In a separate calculation the earlier receiver's original packet evidence and bundled speech base reproduced every one of the new 10,035,200 signed samples. Both profiles also passed this full-waveform check using their own pitch inputs. [Hear the same 8.86 seconds with bundled models](bundled/6140-station-speech.flac) · [Bundled hashes and coverage](bundled/results.json)

The station model learned its spectral correction from November 15 archived broadcasts. This IQ was recorded around 08:47–08:53 UTC on November 26. There is no independently verified programme reference for the original 6140 kHz passage. The speech quality figures of 0.312 and 0.271 refer to independently timed passages on November 28. [Original clock and archive checks](../clock/README.md) · [November 28 speech metrics](../../../../dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation/README.md)

With the fixed speech graph and finite-input Dream installed, run from the repository root using a new output directory.

```sh
python scripts/listen_kcbs_iq.py work/captures/6140you.wav work/original-6140-station --recover-narrow-lines --station-speech --stable-music
python -B examples/receiver-control/programme-listening/original-auditions/station-6140/verify.py work/original-6140-station work/check-original-6140-station
```
