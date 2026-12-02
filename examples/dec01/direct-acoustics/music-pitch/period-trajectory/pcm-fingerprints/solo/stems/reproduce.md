# Reproduce the Mother’s Voice source test

Regenerate the IQ-only 17:31:39 receiver WAV and verify the previously sealed direct projection and estimated period release. The parent fingerprint study documents the raw receiver command. The original November 19 period study supplies the independent 17:31:39 estimate and the archive extraction. The previous performance-stem study documents the matching PyTorch/TorchAudio CPU dependencies, the Demucs weights and the eight MUSDB calibration excerpts. [Native release](../README.md) · [November 19 period and source receipts](../../../../../nov19-duet/received-period/README.md) · [PyTorch, extractor and control reproduction](../../../performance-stems/reproduce.md)

Run from the repository root with the project’s Python and FFmpeg. Set the existing dependency paths and preserve the stage order. The source-only paths beneath the ignored work directory contain the 132-second reference crop and its separated channels. Both signed native arrays are frozen before that archive is opened.

```sh
w=work/dec02-spectrum/music-period-trajectory/performance-stems
s=examples/dec01/direct-acoustics/music-pitch/period-trajectory/pcm-fingerprints/solo/stems
export PYTHONPATH="$w/deps:work/dec02-spectrum/acoustic-codec/deps/python"
export NUMBA_CACHE_DIR="$w/numba" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -B "$s/run.py" native
python -B "$s/run.py" query
python -B "$s/run.py" reference
python -B "$s/run.py" target
python -B "$s/run.py" score
python -B "$s/direction.py"
tone=work/dec02-spectrum/nov19-received-period/173139/estimated-repeat-rate/estimate-001.wav
ffmpeg -v error -nostdin -y -i "$tone" -t 110 -map_metadata -1 -c:a flac -compression_level 8 "$s/mothers-voice-repeat-rate-0-110s.flac"
python -B "$s/verify.py"
```

The time axis starts at native word 2,597,316,300. Frame zero of the studio performance comparison starts at 147.95 seconds. The fixed window and receiver mask place exactly the same observed words under each query arm. The pYIN routine operates on the 16 kHz versions of the entire signed receiver releases. Each section receives one second of surrounding waveform context. The control receipt reports absolute and octave pitch scores, the common-denominator displaced comparisons, independent two-second time shifts and 2,000 whole-second bootstrap resamples.

The default mixed waveform and actual oscillator are calibrated against full-scale signed PCM. The numeric repeat path can retain a value on a received word whose waveform produces no valid pYIN pitch. Its TCX-restricted arm admits only words with the frozen receiver’s TCX support flag. The signed oscillator is the existing production of the repeat-rate estimator. The offline reference channels appear only in the reference, target and score stages.

The adjacent 20 ms and half-second direction studies operate only on sealed pitch tracks and existing known-source probes. The longer horizon was selected on the earlier control recordings before performance stem features were inspected. Both use 25 cents as their minimum change. Each percentage direction table reports the source row (fall, rise) and native candidate column (fall, rise). A positive direction claim requires coverage of both signs and a fixed advantage over the two-second time shifts. [Adjacent-frame protocol](direction-protocol.md) · [Known-source calibration](direction-calibration.md) · [Half-second note-interval protocol](note-interval-protocol.md)
