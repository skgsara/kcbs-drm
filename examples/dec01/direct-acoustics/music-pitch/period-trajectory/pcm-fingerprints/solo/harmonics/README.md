# Testing for weaker vocal harmonics

This test looked for a possible second pitch in the normal signed listening waveform. It sampled energy around the vocal and bass harmonics predicted from the independent performance, excluded harmonics that could belong to the other role, and compared the remaining energy with nearby frequencies and wrong times. The preselected tests provided insufficient evidence to identify harmonics from the sung lead. [Signed IQ excerpt](../mothers-voice-native-0-110s.flac) · [Registered spectrum measurement](protocol.md)

At fixed ±2-second control shifts, requiring both role pitches and two separate harmonics to be measurable at all three times left zero usable words in the eight independent short calibration clips. On the solo there were zero vocal words and three bass words. [All 16 known-role probe results](controls.json) · [Solo results](results.json)

Before scoring the solo, we also registered a control that rotates both reference pitch tracks together through their jointly measurable times. In the calibration, bass harmonics passed on five of eight known bass stems. The pooled correct-time bass contrast was 17.45 dB on 194 words, compared with −0.97 dB when the opposite-role isolated stems were presented. For voice, 27 common words remained across eight held-out vocal stems. One of eight probes met the coverage and effect thresholds. The vocal calibration missed its minimum of four passes. [Eligible-note rotation](eligible-clock.md) · [Independent source calibration](eligible-controls.json)

The signed solo had 678 eligible bass words across both halves. Its harmonic contrast was 0.746 dB at the correct timing and 0.759 dB at the stronger wrong timing. The difference was −0.013 dB, with a whole-second bootstrap interval of −0.424 to +0.440 dB. The vocal test again had zero jointly usable words. This measurement cannot distinguish a weaker lead from overlapping harmonics and cannot resolve whether the singer is audible. The separate dominant-pitch and oscillator measurements have their own calibrated support. [Radio results](eligible-results.json) · [Source pitch study](../stems/README.md)

To reproduce, first finish the normal solo fingerprint and source pitch studies. Both harmonic control stages require the original known-role probes from the earlier performance-stem study. Use an empty directory for the new receipts.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/pcm-fingerprints/solo/harmonics
dest=work/dec02-spectrum/music-period-trajectory/pcm-fingerprints/solo/harmonics-replay
python -B "$study/harmonics.py" controls --out "$dest"
python -B "$study/harmonics.py" controls --eligible --out "$dest"
python -B "$study/harmonics.py" radio --out "$dest"
python -B "$study/harmonics.py" radio --eligible --out "$dest"
```
