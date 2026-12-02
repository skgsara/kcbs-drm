# Continuous-frequency controls for the March signal

The detector assigned the 950–1,050 Hz band to 28 of 30 two-second windows in the March tone passage. Two independent stock encoders also assigned that band to a **1,081.163 Hz** control tone. All three tested bandwidths failed at least one predeclared requirement. The direct IQ observations distinguish the sustained passage from the quiet interval, but its frequency resolution remains unverified. [Protocol](protocol.md) · [Counts and false-positive frequencies](result.json)

| Band around 1 kHz | March calls in 30 tone windows | Continuous synthetic tones, in / out | Independent oscillator, float EVS, in / out | Independent oscillator, fixed EVS, in / out |
| --- | ---: | ---: | ---: | ---: |
| ±25 Hz | 0 | 26/80 · 2/656 | 13/42 · 0/78 | 8/42 · 1/78 |
| ±50 Hz | 28 | 55/160 · 3/576 | 36/73 · 2/47 | 37/73 · 2/47 |
| ±100 Hz | 28 | 125/320 · 4/416 | 50/92 · 1/28 | 52/92 · 0/28 |

Each cell gives detections per in-band trial and false detections per out-of-band trial. All three bands passed on the 736 continuous-frequency trials made with the training oscillator and new frequencies, levels and phases. The acceptance thresholds selected on a separate calibration set were 0.50, 0.50 and 0.75. None of the bands produced a call in the 60 March quiet windows, 242 natural development speech/music windows, or 24 test background windows.

The independent FFmpeg oscillator produced 120 further signals, including the previous 1,082/1,085/1,088 Hz aliases. The ±50 Hz detector rejected all three on both stock implementations. It accepted 1,081.163 Hz on both, 1,051.459 Hz on the floating-point implementation, and 1,107.866 Hz on the fixed-point implementation. The ±100 Hz detector accepted 883.887 Hz on floating point. The exact 1,000 Hz control at −16 dBFS with pink background at 27.7 dB signal-to-noise ratio produced no call in any band on either encoder. The 1% false-positive limit and 20% minimum in-band detection apply to each encoder separately.

Each encoder received precisely the same PCM for each of the 120 trials. Independent spectral peak measurements of those inputs were within 0.0081 Hz of their specified frequencies. The stock encoders nevertheless produced different received-word projections in 11,732 of 12,000 slots. These are 120 paired physical controls. The receiver-side detector uses the mean of each visible bit and its measured changes at four exact word separations. Calibration and training used synthesized signals throughout. [Independent signal generator](holdout.py) · [Paired encoder provenance](holdout-provenance.json)

## Reproduce

From the repository root, use the stock floating-point encoder, fixed-point encoder, FFmpeg, NumPy, SciPy and scikit-learn. Build the fixed encoder from the verified ETSI TS 26.442 V19.0.0 ANSI-C source archive with `make -j4 EVS_cod CC=gcc DEBUG=0 OPTIM=0`. The floating-point build and both source archive checksums are documented in the decoder control. The natural controls require the named public A1 inputs there and in the previous March study. [Stock source archives and build details](../../../issue4-decoder-control/README.md) · [March receiver and A1 inputs](../README.md)

```sh
d=examples/dec01/direct-acoustics/march-tone/continuous
w=work/march-continuous-replay
mkdir -p "$w"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
float=work/evs_gcc_independent/EVS_cod
fixed=work/dec02-spectrum/independent/fixed-src/EVS_cod
python -B scripts/receive_drm_iq.py recordings/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000_iq.wav "$w/receiver"
python -B "$d/bank.py" "$w/bank.npz" --encoder "$float"
python -B "$d/holdout.py" "$float" "$w/float.npz" --codec float
python -B "$d/holdout.py" "$fixed" "$w/fixed.npz" --codec fixed
python -B "$d/evaluate.py" "$w/receiver/transport/direct-slots.npz" "$w/bank.npz" "$w/float.npz" "$w/fixed.npz" "$w/result.json" --encoder "$float"
cmp "$w/result.json" "$d/result.json"
```
