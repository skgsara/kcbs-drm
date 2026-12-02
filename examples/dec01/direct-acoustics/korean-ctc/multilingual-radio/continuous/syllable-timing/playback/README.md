# Acoustic timing markers on the native KCBS speech clock

The six-second excerpt covers November 28 DRM seconds **57–63**. The left channel contains the exact signed speech samples produced from the 6140 kHz IQ. The right channel marks estimated syllable starts with lower, quieter 540 Hz pulses and vowel nuclei with 1,250 Hz pulses. Playback identifies event times only. [Stereo FLAC](timing-excerpt.flac) · [Every event in the recording](timing-001.csv) · [IQ and audio receipt](timing.json)

Run from the repository root with the normal listening receiver and its installed models. Supply a sample rate for raw complex files. A stereo IQ WAV or FLAC supplies its own sample rate.

```sh
study=examples/dec01/direct-acoustics/korean-ctc/multilingual-radio/continuous/syllable-timing
python -B "$study/export_timing.py" 6140-12k.cf32 work/timing --sample-rate 12000 --excerpt 57 6
```

The output contains a CSV per speech file, with landmark type, integer signed-PCM sample, native 20 ms word coordinate and sample within the word. The JSON identifies the IQ, receiver waveform, fixed model and exact received ranges. `--excerpt START_SECONDS DURATION_SECONDS` adds a reviewed stereo excerpt from the first speech file. `--from-listening` accepts a previously completed receiver directory, verifies the native receipt and each signed speech hash, and exports the same timing format. [Exporter](../export_timing.py) · [Donor calibration](../onset/README.md)

A fresh single-IQ run on the 300-second November 28 6140 kHz recording reproduced the registered pitch-driven waveform and all **1,075 onset and 1,075 nucleus sample coordinates** across 296.8 seconds. Every emitted coordinate reconstructs its 32 kHz sample from its native word and within-word offset. A second receiver output, the supplied 6140 kHz attachment, contained 63 separately received runs and 3,947,520 padded samples. The detector restarted on each run, all 1,562 events fell in received samples, and the marker channel stayed silent across all 25,600 gap samples in its six-second test excerpt. The complete example's left channel and that discontinuous example's left channel both matched the signed receiver samples bit for bit. [Independent sample and gap checks](export-audit.json)
