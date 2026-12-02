# Five-minute 3205 kHz raw float IQ

Both the original 12 kHz raw CF32 and its bit-identical stereo float WAV consumed all 3,600,000 complex pairs and returned zero native MSC rows, no service identity and no estimated audio. Conjugating I/Q, applying 32× input gain and combining the two also returned zero native rows. No sample clipped. The three expected DRM pilot tones passed together in **0 of 30** ten-second blocks in either orientation. On the independently receivable 6140 kHz control they passed in **30 of 30** at the normal orientation. At the expected cyclic-prefix lag, median correlation was 0.057 on 3205 and 0.968 on 6140. [Receiver and RF measurements](rf.json) · [Original selection](protocol.md) · [Raw-format receiver on successful 6140 IQ](../cf32-entry/README.md)

The separate 3250 kHz AM file had 68 seconds with a stable carrier and coherent speech-band sidebands. The 999 kHz file had none. Testing 3250 against the known 6100 kHz AM produced **zero held-out waveform matches** among ten eligible observations at the fitted delay, despite 200 seconds of qualified 6100 reception. The deliberately wrong medium-wave reference also failed. A known noisy, inverted and delayed waveform passed at the correct 1.76-second shift. The three filenames and their shared duration do not establish a common programme. [AM receiver and sideband evidence](analog.json) · [Timing protocol](field-protocol.md) · [Timed comparisons](am-timing.json)

## Reproduction

The three original CF32 files are in the public release. Download them into `work/dec02-spectrum/paired-cf32`, and prepare the separate 6100 and 6140 kHz originals in the existing simulcast study. From the root of the repository run the following in a fresh study workspace. Neither AM file is supplied to the DRM receiver. [Public sample ledger](https://github.com/skgsara/kcbs-drm/releases/download/samples-2026-11-28/samples.json) · [6100 and 6140 reference files](../../dec01/direct-acoustics/simulcast-validation/README.md)

```sh
w=work/dec02-spectrum/paired-cf32
study=examples/receiver-control/paired-cf32
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B scripts/receive_drm_iq.py "$w/3205000-12k.cf32" "$w/native" --sample-rate 12000 --reacquire --waveform-speech --refine-music
python -B "$study/rf.py"
python -B "$study/analog.py"
python -B "$study/am_timing.py"
cmp "$w/rf.json" "$study/rf.json"
cmp "$w/analog.json" "$study/analog.json"
cmp "$w/am-timing.json" "$study/am-timing.json"
```
