# Reproduce the continuous readback

Use the project Python environment, the pinned whisper.cpp v1.7.6 executable and Q5_0 large-v3-turbo model, plus the independently trained Korean CTC and Vosk assets from the earlier readback. The three readback panels share a native time origin at the first complete received word in the November 28 recording. The sideband receiver supplies 12 kHz reference samples on the previously established 6100 kHz AM clock. The project prepares both signals at 16 kHz with the same resampling and level rule. [Model setup and identities](../strong-model/README.md) · [Independent timing evidence](../../../simulcast-validation/sideband-reference/README.md)

Run these commands from the repository root. The single-IQ speech WAV is the ordinary 6140 kHz contextual estimate in `work/dec02-spectrum/programme-listening/cf32/speech-001.wav`. Its expected stream has 14,840 received words, 9,497,600 signed samples at 32 kHz, and SHA-256 `43adb26e8f772e5fa78a66c8d050a097be3bde2dce1298e2aebf9a0e8de04bf9`. The aligned AM waveform is a validation input. The DRM stage completes both Korean and automatic decoding of all three matched and reversed signals and seals their hashes before the AM stage begins.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/korean-ctc/multilingual-radio/continuous
python -B "$study/read_continuous.py" drm
python -B "$study/read_continuous.py" am
PYTHONPATH=work/dec02-spectrum/open-speech/python python -B "$study/verify_continuous.py"
python -B "$study/waveform.py"
python -B "$study/coverage.py"
PYTHONPATH=work/dec02-spectrum/open-speech/python python -B "$study/audit_words.py"
```

For an interrupted trial, the recognizer resumes from the completed per-file checksums. The already tested six-second inputs can use the earlier raw decoder results when their serialized WAVs match byte-for-byte and the model digest matches. The earlier and continuous protocols use the same options, with one beam, a fixed greedy pass, no external text context and no translation. The full hypothesis, raw token and log files stay in the working directory. The compact report records each digest and summarizes time-checked results. Upstream raw JSON contains the absolute model path and CPU feature string. Those values can change the raw JSON digest when reproducing in another installation. The audit verifies the binary, model and input-WAV identities as well as the parsed timing results.

Each AM word is normalized to complete Hangul syllables. Matching uses each occurrence at most once per stream within a common one-second span. The independent check additionally enumerates every possible pair before this assignment, including repeats. The original timeline remains intact in the contiguous one-minute panel, including the 76–95 second portion between the two earlier 19-second checks. Extended STOI uses the signed 32 kHz waveforms directly, prior to normalization for recognition. The table includes overlapping sensitivity cuts to show the original timing, so adding the duration of every row would double-count observations. [Lexical registration](protocol.md) · [Waveform registration](waveform-protocol.md) · [Six-second coverage](coverage-protocol.md) · [Timing audit](word-timing-audit.md)
