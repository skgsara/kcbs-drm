# Estimating low speech-band energy from similar received frames

Matching received frames against 57,480 donor frames reduced the mean squared error of the 19 bands below 4 kHz on all four held-out Seoul interviews. The median reduction was **11.02%**, compared with 3.53% when the same neighbours carried shuffled residuals. Speech intelligibility on these four interviews moved from 0.2369 to 0.2365 median eSTOI. On the full Korean reading, low-band error fell 6.19% and eSTOI fell from 0.3026 to 0.2981. The method failed its criterion for testing on broadcast IQ. [Protocol](protocol.md) · [Per-source scores, control WAV hashes and fit provenance](results.json)

| Recording | Baseline eSTOI | Neighbour correction | Same-mode shuffle | Low-band error reduction |
|---|---:|---:|---:|---:|
| Korean reading | 0.3026 | 0.2981 | 0.2983 | 6.19% |
| During Music | 0.3551 | 0.3526 | 0.3563 | −0.14% |
| With a Flower | 0.3509 | 0.3583 | 0.3518 | 2.90% |
| Anticipation | 0.3680 | 0.3664 | 0.3662 | −2.27% |
| Seoul s02 | 0.1984 | 0.1967 | 0.1965 | 12.94% |
| Seoul s11 | 0.1909 | 0.1983 | 0.1918 | 11.90% |
| Seoul s27 | 0.2753 | 0.2748 | 0.2742 | 10.13% |
| Seoul s36 | 0.3056 | 0.3059 | 0.3044 | 10.10% |

Each of twelve training voices supplied 4,790 frames from previously unused speech. The search locates 32 donor frames whose acoustic features resemble the target frame. Their mean error estimates a correction to the predicted spectrum. All arms use the same target excitation, high bands and calibrated playback gain. Median within-recording eSTOI changes were −0.00205 on the four A1 recordings and −0.00014 on the four Seoul interviews. All eight baseline playback files reproduced the earlier PCM16 hashes. A complete repeat of the Korean fold reproduced its donor table and all five sets of target predictions byte for byte. [Starting model and source preparation](../speech-donor-duration/README.md)

## Reproduction

Prepare the original four-minute Seoul donor encodings, feature archives, held-out authored IQ and longer-donor weights using the linked study. Run from the project root with fresh output directories.

```sh
d=examples/dec01/direct-acoustics/low-band-neighbors
w=work/low-band-neighbor-replay
mkdir -p "$w/scores"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for fold in 0 1 2 3; do
    python -B "$d/predict.py" "$fold" "$w/run" || exit 1
done
for source in librivox-ko-hyun-01 librivox-en-spc160-{duringmusic,withaflower,anticipation} s02 s11 s27 s36; do
    python -B "$d/measure.py" "$w/run" "$source" "$w/scores/$source.json" || exit 1
done
python -B "$d/summarize.py" "$w/run" "$w/scores" "$w/results.json"
cmp "$d/results.json" "$w/results.json"
```
