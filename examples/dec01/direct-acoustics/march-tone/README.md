# Stationary tone frequency from the March 16 Daegu IQ

A model trained on locally generated tones assigned the **1 kHz frequency bin to all 30 two-second intervals** between 20 and 80 seconds on the March broadcast's native timeline. The same model assigned the broadband background class to all 60 intervals between 100 and 220 seconds. An earlier, separately published reconstruction from the same capture reported a 1,000 Hz spectral peak in the first interval and little energy in the second. Its time origin is recoverable from the published mode edge at counter 25464052, phase 0, slot 1, 82.82 seconds into that timeline. The historical reconstruction and these estimates share an RF source. [Historical spectral comparison](../../../../README.md#play-or-render-the-bundled-1906-recording) · [Measurement receipt](result.json)

The ordinary single-IQ receiver consumed all 10,921,472 sample pairs and recovered 701 complete transport groups. For this experiment each window supplies the mean value of each directly received bit. The second model also measures how often a bit changes between consecutive physically received slots. Neither the historical audio nor its frequency enters those descriptors or the fitted classifiers. The training signals cover all 27 frequency classes from 250 to 3,500 Hz in equal 125 Hz steps, plus silence and broadband noise. A class centered on 1 kHz spans 937.5–1062.5 Hz.

The first model selected the correct frequency bin for 17 of 108 newly encoded synthetic tones. On the broadcast tone interval it selected 1,250 Hz in 29 of 30 windows. Expanding the training levels and adding background variation and bit change rates improved the second model's synthetic accuracy to 163/216 (75.5%). It identified seven of eight target-class test tones. The full descriptors gave 30/30 assignments to 1 kHz on the broadcast, while the mode octet alone gave 30/30 to 625 Hz. These unrestricted classifiers both missed their 90% synthetic threshold. [First protocol](protocol.md) · [Level and background protocol](level-protocol.md)

## Frequency ambiguity on unseen tones

A third test accepted a frequency estimate only when more than half the forest voted for it. On 648 independently encoded grid-tone trials at eight new levels, it accepted 180 (27.8%) and identified 172 of those correctly (95.6%). It accepted nine of 24 tones around 1 kHz and made zero false 1 kHz assignments on the other 624. On 242 two-second windows of natural Korean and English speech and three music recordings, it returned no frequency calls. It again accepted the 1 kHz bin on all 30 March tone windows and returned no call on all 60 quiet windows. [Selective-detection protocol](majority-protocol.md)

Seven of 624 off-grid probes belonging outside the 1 kHz bin also passed as 1 kHz (1.12%, above the registered 1% maximum). Those seven were tones at 1,082, 1,085 and 1,088 Hz. Across all off-grid frequencies, 25 of 64 accepted assignments landed in the nearest bin. The result supports a sustained, distinguishable signal in the March passage. The IQ-only classifier could not establish its frequency to the claimed bin resolution. The reported 1,000 Hz peak remains a measurement of the historical reconstruction. [Scoring code](majority.py) · [Counts by true frequency](result.json)

## Reproduction

Use the bundled March IQ, a finite-input Dream build, the stock floating-point encoder, scikit-learn and the named A1 development sources. The original March PCM and the earlier reconstruction are unnecessary. `check_reception.py` and the main receiver can also be run independently of these research dependencies. The scorers create the training waveforms locally and use fresh output paths.

```sh
d=examples/dec01/direct-acoustics/march-tone
w=work/march-tone-replay
mkdir -p "$w"
python scripts/receive_drm_iq.py recordings/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000_iq.wav "$w/receiver"
p="$w/receiver/transport/direct-slots.npz"
OPENBLAS_NUM_THREADS=1 python -B "$d/score.py" "$p" "$w/nearest.json"
OPENBLAS_NUM_THREADS=1 python -B "$d/levels.py" "$p" "$w/levels.json"
OPENBLAS_NUM_THREADS=1 python -B "$d/majority.py" "$p" "$w/majority.json"
python -B "$d/summarize.py" "$w/receiver" "$w/nearest.json" "$w/levels.json" "$w/majority.json" "$w/result.json"
cmp "$w/result.json" "$d/result.json"
```
