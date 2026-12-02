# Are the 550 Hz and 1100 Hz clock pips audible in the released music estimate?

The detector recognized the four-pip signal on two independent domestic airchecks. On the original input to the stock codec, all 12 synthetic trials passed the frequency, cadence and time controls. On the IQ listener’s released 119-source music model with bass, **zero of 12** corresponding projected trials passed. The eligibility rule therefore stopped the study before a search of the March recording. This result limits the use of the existing listening waveform to identify these narrow tones. [Registered test](protocol.md) · [Trial scores and hashes](transfer.json)

| Signal | Fixed 550/1100 Hz trials passing | Other base frequencies passing |
|---|---:|---:|
| Authored signed PCM with noise and randomized starting phase | 4/4 | 8/8 |
| Released music waveform from the 22 directly visible octets per stock word | 0/4 | 0/8 |
| Required receiver performance | ≥3/4 | ≥6/8 |

Four nominal tones showed −1.77 to −0.79 dB spectral concentration in the released waveform. All four favored the 275/550 Hz alternative. Across the other eight trials the receiver never selected 550 Hz. The criterion required detecting the expected tones and rejecting alternatives, at the correct time and cadence, on the 20 ms grid. It tested the exact 119-source broadband, repeat-rate and bass models used by the combined listener. The synthetic 120-second signal produced 6,000 scored words. The authors’ clean PCM supplied the stock encoder, and the renderer read only the received-layout projection of those words.

The 2010 signal measured 29.36 dB at the expected clock, against a maximum 8.23 dB at the wrong times and 9.76 dB for the alternative cadences. The independent 2016 aircheck measured 30.00 dB, the registered clipping ceiling, versus 8.34 and 10.53 dB. The 2010 recording contains three approximately 0.2-second pips at one-second spacing near 550 Hz and a roughly two-second final pip near 1101 Hz. The 2016 signal has measured central frequencies of 550, 550, 550 and 1101 Hz. These are file-local measurements with no cross-recording electrical phase alignment. [Historical file clocks and measurements](../reference/templates.json) · [Source descriptions](../reference/README.md)

With the four frozen receiver model files, stock encoder and two historical references available, reproduce both calibration steps from the repository root. The command takes a fresh temporary output directory and a new JSON filename.

```sh
s=examples/dec01/direct-acoustics/march-signon/hour-pips
w=work/dec02-spectrum/march-signon
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$s/transfer.py" \
  "$w/hour-pips/replay" "$w/references" "$w/hour-pips/replay.json"
cmp "$w/hour-pips/replay.json" "$s/transfer.json"
```

A separate experiment measured the signed innovation samples directly at the native codec clock. It also failed the independent reference controls. [Direct innovation test](direct/README.md)
