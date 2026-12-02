# Fixed-delay test across the rest of the November 28 recording

The single-command 6140 kHz receiver's estimated audio scored **0.251 eSTOI** against independently received 6100 kHz AM over DRM seconds **57–76**. Shifting the AM by five seconds gave **−0.011**. Directly received signed excitation pulses confirmed the fixed timing in this additional 19-second interval. Their score was **0.0663**. The highest of 995 matched shuffle scores across five eligible intervals was **0.0160**. The strongest wrong delay in the passing interval scored **0.0130**. [Registration](protocol.md) · [Frozen DRM reception and PCM provenance](manifest.json) · [All interval results](result.json)

The traversal covered 252.8 seconds outside the previously confirmed interval. All 12,640 slots had the complete 22 directly carried octets. Twelve of 14 windows (222 seconds) had sufficient pulse coverage. Five (95 seconds) also passed the registered AM RF quality checks. Only the first of those five confirmed the fixed delay. The other four yielded fixed-delay eSTOI values from −0.022 to 0.031. This single positive interval is inside the radio group's previously reported first 126 seconds and outside both the earlier 12–51 second coarse timing fit and the earlier 76–114 second validation. It yields no programme-switch time or verified words.

| DRM seconds | AM RF checks passed | Pulse score at fixed delay | Highest wrong-delay score | eSTOI fixed / shifted | Outcome |
|---|---:|---:|---:|---|---|
| 6–19 | 1/2 | 0.0293 | 0.0147 | — | AM quality |
| 19–38 | 0/3 | 0.0150 | 0.0130 | — | AM quality |
| 38–57 | 1/3 | 0.0363 | 0.0128 | — | AM quality |
| 57–76 | 3/3 | **0.0663** | 0.0130 | **0.251 / −0.011** | Timing confirmed |
| 76–114 | — | — | — | — | Earlier calibration passage, excluded |
| 114–133 | 3/3 | 0.0045 | 0.0137 | 0.006 / 0.009 | Fixed timing unconfirmed |
| 133–152 | 1/3 | 0.0097 | 0.0233 | — | AM quality |
| 152–171 | 3/3 | 0.0097 | 0.0193 | 0.010 / 0.013 | Fixed timing unconfirmed |
| 171–190 | 3/3 | 0.0081 | 0.0215 | 0.031 / 0.002 | Fixed timing unconfirmed |
| 190–209 | 3/3 | 0.0088 | 0.0171 | −0.022 / 0.001 | Fixed timing unconfirmed |
| 209–228 | 3/3 | — | — | — | Pulse support |
| 228–247 | 0/3 | 0.0055 | 0.0138 | — | AM quality |
| 247–266 | 0/3 | 0.0121 | 0.0149 | — | AM quality |
| 266–285 | 1/3 | 0.0069 | 0.0179 | — | AM quality |
| 285–296.8 | 1/1 | — | — | — | Pulse support |

The original file contains 300 seconds of IQ. DRM time zero is the first recovered group, 43914151. The 296.8-second received timeline is complete at that origin. The first six seconds lack suitable matching AM extent and correlation guards, and no further received slots extend beyond 296.8 seconds. Each scored estimate uses the same full-file PCM produced from 6140 IQ and static model weights, with no gaps or inserted silence. The 6100 reference is evaluated offline. The [older coarse study](../../../../nov28/four-frequency/member-100239/README.md) had already examined DRM windows 138–201 and 225–287 seconds with a mode-based test. Those windows had unconfirmed timing there. Absolute file times and earlier overlaps are listed for every evaluated interval. [Manifest](manifest.json)

## Checking the shared boundary

The nominal pulse words and scored PCM samples on seconds 57–76 are disjoint from 76–114. The ±0.5 s guard for wrong-delay correlations and full-file AM filtering can use neighbouring AM samples. A separately registered sensitivity removed an extra second from each adjacent candidate and demodulated two disjoint parts of the original AM capture with fresh filter state. It read only raw AM seconds [0,70.5) for the early comparison and [109,300) for the late comparison. All samples from the old coarse and refined reference interval, including its processing margin, were absent from those reads.

On DRM seconds **57–75**, the fixed pulse score was **0.0641**, compared with **0.0140** at the strongest displaced delay and **0.0109** for the strongest of 199 matched shuffles. The production estimate scored **0.254 eSTOI** against that separately demodulated AM reference and **0.004** after a five-second shift. Seconds 115–133 failed the same check. That comparison yielded eSTOI **0.008 / 0.020**, fixed / shifted. All six six-second RF quality tests across the two intervals passed. This verifies the earlier interval's association with strictly separate AM samples. The additional sensitivity uses the same broadcast and was registered after identifying the adjacent passing interval. [Boundary registration](boundary-protocol.md) · [Raw segment hashes and scores](boundaries.json)

An independent implementation reassembled all 14,840 pulse rows from the receiver's signed innovation archive. Separate 64-bit DSP reproduced the fixed-delay and wrong-delay scores for the 57–76 and 114–133 second intervals, both sets of 199 shuffles, and each eSTOI. A synthetic control verified the AM-to-32 kHz scoring grid for 13-, 19- and 11.8-second windows. A fresh single-command IQ reception reproduced the production waveform hash. Re-running the fixed-delay analysis reproduced the manifests, full traversal receipt and strict boundary receipt byte for byte.

## Reproduction

Use the original 6140 CF32, sample-exact 12 kHz stereo wrapper, original 6100 CF32 and its published 12 kHz envelope WAV. The normal receiver requires finite-input Dream and the static speech model shipped by this project. Receiver estimate and reference are independently hashed. The freeze step does not open the AM. All eSTOI comparisons share the fixed coarse offset −5.26 s plus −326 samples at 12.8 kHz, equivalent to −5.28546875 s. The comparison uses the same lag in every window. [Original release and sample-exact wrapper](../README.md) · [Delay calibration](../pulse-envelope/README.md) · [Scorer](evaluate.py)

```sh
d=examples/dec01/direct-acoustics/simulcast-validation/extended
p=work/dec02-spectrum/simulcast-validation
w=work/nov28-extended-replay
mkdir -p "$w"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B scripts/receive_drm_iq.py "$p/6140-iq.wav" "$w/receiver" --dream work/dream-clear-control/dream --estimate-speech
python -B "$d/freeze.py" "$w/receiver" "$w/frozen"
cmp "$d/manifest.json" "$w/frozen/manifest.json"
python -B "$d/evaluate.py" "$w/frozen" "$w/receiver" "$p/6100-12k.cf32" "$p/comparison/6100.wav" "$w/result.json"
cmp "$d/result.json" "$w/result.json"
python -B "$d/boundaries.py" "$w/frozen" "$w/receiver" "$p/6100-12k.cf32" "$w/result.json" "$w/boundaries.json"
cmp "$d/boundaries.json" "$w/boundaries.json"
```
