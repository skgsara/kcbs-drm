# Does the order of received transition pulses improve speech?

Mixing the signed fixed-codebook pulses into the production waveform reduced error against the baseline on seven of eight recordings. Shuffling the pulses among matching transition modes and subframes produced a similar result. The ordered pulses improved the median source error over that control by **0.074 dB on A1** and **0.088 dB on Seoul**. Both fell below the registered 0.20 dB threshold. Whole-recording eSTOI changed by less than 0.001 in either cohort. [Protocol](protocol.md) · [Results](result.json)

| Recording | Eligible 5 ms regions | Production error (dB) | Ordered error (dB) | Shuffled error (dB) |
|---|---:|---:|---:|---:|
| Hyun, Korean | 547 | 1.428 | 1.386 | 1.533 |
| During Music, English | 11 | 1.421 | 1.076 | 1.076 |
| With a Flower, English | 61 | 2.079 | 1.825 | 1.698 |
| Anticipation, English | 65 | 4.648 | 4.363 | 4.993 |
| Seoul s02 | 25 | 4.605 | 4.218 | 4.205 |
| Seoul s11 | 9 | 4.794 | 4.307 | 4.398 |
| Seoul s27 | 110 | 2.052 | 2.362 | 2.447 |
| Seoul s36 | 91 | 1.835 | 1.545 | 1.902 |

The errors are source medians of squared 200–4,000 Hz waveform differences normalized by the stock signal energy in each eligible region. Lower values indicate closer sample-level agreement. The study covered 2,271 directly transmitted nonzero innovation samples across 919 regions, all in the third and fourth 5 ms subframes of their words. The first glottal impulse remained in the production baseline. The smallest groups provide little discrimination: in Seoul s11, only two of nine rows moved under the prespecified shuffle. Full source-wise median cosines, waveform scores and clipping counts are recorded. [Frozen waveforms, input hashes, counts and clipping](manifest.json) · [Prior first-glottal study](../../transition-glottal/waveform/README.md)

The added signal used the signed observations, the pre-existing 32 predicted band magnitudes and the production low-frequency level. Its mixing weight depended on the number of observed pulses. Other excitation terms and the true gain and synthesis filter remain unavailable. The delivered audio and normal-delay 32 kHz stock reference were compared at the nominal native slot clock. These eight sources were used in earlier waveform research. The experiment establishes neither an intelligibility benefit nor a production use for this mixing rule. The exact pre-shaping pulse observations retain their separate stock validation. [Public field reader](../../../../../scripts/evs_transition_innovation.py)

## Replay

Prepare the calibrated A1 and Seoul data and frozen first-glottal waveform archives using the linked earlier study. The first command takes the hashed received observations, existing predicted bands and earlier production waveform. It saves only the changed 5 ms regions and hashes each entire PCM16 result. The second command opens the eight normal stock references and checks every restored waveform hash before scoring. Use a fresh output directory. [Scorer and deterministic intervention](study.py)

```sh
d=examples/dec01/direct-acoustics/transition-innovation/waveform
w=work/transition-innovation-waveform-replay
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B "$d/study.py" freeze "$w/frozen"
cmp "$d/manifest.json" "$w/frozen/manifest.json"
python -B "$d/study.py" score "$w/frozen" "$w/result.json" 04546f8ff55b4666b03fc13685e6d7be66aae2f4bdbc00ab4e3f4f3316ddf9cb
cmp "$d/result.json" "$w/result.json"
```
