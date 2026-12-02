# Can directly received EVS features locate the opening motif across recordings?

The matcher failed to retrieve three known repetitions of the domestic sign-on melody in an independent 473-second historical recording. The correct acoustic motif was already verified between the two recordings. After each recording was separately encoded with stock EVS, the strongest three-occurrence sequence in both calibration conditions began at **98.5, 113.8 and 129.9 seconds**. All three times were at least 4.6 seconds from a known occurrence. A different station’s tune scored higher in both conditions. The registered procedure stopped before reading the March projection. [Calibration scores](calibration.json) · [Registered method](protocol.md) · [Independent source waveforms](../reference/README.md)

| Full-recording search | Received words | Eligible phrase starts | Williams melody | Different FM melody | Shuffled maxima ≥ Williams | p |
|---|---:|---:|---:|---:|---:|---:|
| Intact Reiff recording | 23,651 | 4,627 | 0.01026 | 0.01074 | 2/199 | 0.015 |
| Seeded receiver group loss | 22,831 | 4,347 | 0.01074 | 0.01238 | 0/199 | 0.005 |

Each score is the lowest normalized correlation of the three ordered occurrences, maximized over the recording. The second and third occurrences had to meet the previously measured recurrence timing. The null preserved the features within each half-second block and applied the same full three-occurrence search to every shuffled query. The group-loss comparison exceeded the shuffled scores but missed the three known positions and lost to the different tune. The five known starts in the Reiff recording are 57.40, 72.05, 89.00, 103.10 and 120.45 seconds. [Source clocks and controls](../reference/working-controls.json)

The two historical signals caused the stock encoder to select different modes at the same audible motif. Of the 525 Williams template words, 401 used mode group `0x58` and 100 used `0x50`. At each known Reiff repetition, 448–464 of 525 words used group `0x08`. Twenty-four of the receiver’s 36 pitch columns varied across the Williams template. At all five Reiff positions the same columns supplied no varying pitch feature. Stock had the same 13.2 kb/s rate, 32 kHz input rate and SWB maximum bandwidth on both recordings. This cross-recording difference limits what these particular direct observations can match. [Mode and pitch coverage](mode-coverage.json)

The matcher used only 22 received-layout octets from each known archival stock word. It combined the six-bit mode group, the bits of the other 21 directly carried octets and the receiver’s existing public-codec pitch-class features. A separate brute-force implementation verified all the per-position cosines and the winning three-occurrence indices on synthetic data with gaps. Its maximum numerical difference was below 2×10⁻¹⁷. [Synthetic check](check.json)

## Reproduction

Run from the repository root with NumPy, SciPy, FFmpeg, the stock EVS encoder and the four files named in the [reference inventory](../reference/working-controls.json). Supply new scratch and output paths.

```sh
s=examples/dec01/direct-acoustics/march-signon/codec-motif
w=work/dec02-spectrum/march-signon/codec-motif
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$s/calibrate.py" "$w/replay" "$w/replay.json"
python -B "$s/mode_coverage.py" "$w/replay" "$w/coverage.json"
python -B "$s/check.py" "$w/check.json"
cmp "$w/replay.json" "$s/calibration.json"
cmp "$w/coverage.json" "$s/mode-coverage.json"
cmp "$w/check.json" "$s/check.json"
```

The same two broadcasts also supplied independent reference clocks for a direct narrow-tone test. [Signed innovation and the time pips](../hour-pips/direct/README.md)
