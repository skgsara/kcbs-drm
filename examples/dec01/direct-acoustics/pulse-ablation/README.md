# Speech contribution of directly received fixed-codebook pulses

On four development recordings, the directly observable pulse tracks carried 34.5–35.8% of the unshaped innovation energy in eligible EVS speech subframes. With full-word LPC and pitch and stock decoder gain scalars, keeping those tracks improved whole-clip extended STOI by 0.281–0.388 over zeroing the fixed-codebook innovation in the same subframes. The experiment measures what the pulses contribute when those other inputs are available. It does not establish the intelligibility of audio from broadcast IQ.

| A1 speech recording | Eligible / all frames | Direct / eligible tracks | Direct pulse energy fraction | eSTOI with direct tracks | eSTOI with zero fixed tracks | Difference |
|---|---:|---:|---:|---:|---:|---:|
| Hyun 01 (Korean) | 4,424 / 7,500 | 28,397 / 70,784 | 0.3448 | 0.851 | 0.569 | +0.281 |
| During Music | 1,423 / 2,284 | 9,426 / 22,768 | 0.3571 | 0.782 | 0.394 | +0.388 |
| With a Flower | 1,275 / 2,412 | 8,366 / 20,400 | 0.3535 | 0.808 | 0.479 | +0.328 |
| Anticipation | 1,736 / 2,422 | 11,530 / 27,776 | 0.3583 | 0.792 | 0.468 | +0.324 |

## What the decoder received

Each 20 ms, 13.2 kbps SWB/TBE GENERIC or VOICED frame has four subframes of 64 samples on the 12.8 kHz core grid. Each subframe has four interleaved tracks. The pulse extractor receives the 22 universally direct octets, with perfect packet reception. The energy fraction sums squared pulse amplitudes before shaping and divides by the corresponding sum over all tracks in the eligible subframes. Across 57,719 directly observed tracks, every one of the 923,504 unshaped sample values agreed with the stock decoder trace. [Protocol](protocol.md) · [Per-source results](result.json)

The pass-through run saves the native pitch gain, fixed-codebook gain, innovation normalization and normalized code gain at every eligible subframe. Both ablations shape the retained raw vector with the native filter. They preserve the stock bit parser, substitute the shaped vector before excitation synthesis, and replay the four saved scalars at the same frame and subframe. The complete encoded word supplies LPC, pitch indices and other parameters. Other modes follow the unmodified decoding path. Excitation, tilt and synthesis histories can react to the intervention and affect later frames.

Both conditions start independently from reset and use the stock decoder's usual delay compensation at 32 kHz. Each output has 640 signed 16-bit samples per encoded frame. Extended STOI uses the full recording and the stock decode at the same sample positions. PCM error-to-signal energy in dB is also reported. There is no lag search or level fit.

## Reproduce

Use Python with NumPy, SciPy and pystoi 0.4.1, plus FFmpeg, GCC, the floating-point TS 26.443 source and the stock encoder/decoder used by A1. The commands below use the reference source at `work/ref/evs/src/c-code` and binaries at `work/evs_gcc_independent`. Both output directories must be new. The preparer verifies the MP3 and encoded stream hashes for each recording.

~~~bash
study=examples/dec01/direct-acoustics/pulse-ablation
run=work/pulse-ablation-replay
(cd "$study" && sha256sum -c protocol.sha256)
python "$study/prepare.py" --source-dir work/dec01-iq/a1-baseline/sources --out "$run/inputs"
OPENBLAS_NUM_THREADS=1 python "$study/replay.py" --inputs "$run/inputs" --out "$run/results"
~~~

The source directory can also hold the four original public-domain MP3 files directly. Use the first 150 seconds of the Korean reading and the complete English recordings as in A1. [Hyun 01](https://archive.org/download/short_stories_hyun_1411_librivox/short_stories_01_hyun_128kb.mp3) · [During Music](https://archive.org/download/spc160_1610_librivox/spc160_duringmusic_el_128kb.mp3) · [With a Flower](https://archive.org/download/spc160_1610_librivox/spc160_withaflower_ljs_128kb.mp3) · [Anticipation](https://archive.org/download/spc160_1610_librivox/spc160_anticipation_ss_128kb.mp3)

The protocol hash was recorded before the first evaluation. An independent replay found that pystoi adds random numerical dither during normalization. The public replay fixes a seed per condition and source after that discovery. The original unseeded “During Music” zero condition scored 0.393490; an independent recomputation gave 0.393621. This revision affects the numerical scoring only. The four pass-through PCM hashes and all eight intervention PCM hashes match the original experiment. The receipt records the seeds, unrounded scores, sample counts, energy sums and PCM hashes. A rebuilt trace binary can have a different SHA-256 on a different compiler or build path.
