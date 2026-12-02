# Drum timing in the received KCBS music

The default music output preserves measured drum timing in the 110-second November 19 solo *Mother’s Voice*. The trained detector matched **188 of 262 reference attacks** within 40 ms. Its 379 clicks yielded 49.6% precision, 71.8% recall and F1 of 0.587, against a displaced 95th percentile of 0.374. It caught 85 of 123 drum attacks that were at least 80 ms from another instrument's attack (69.1%, displaced 48.8%). It also caught 65 of 134 isolated non-drum attacks. Drum-strength correlation was 0.492 and remained 0.484 after accounting for the non-drum signal. In the excerpt the left channel is the signed IQ music, and the right channel contains only the detector's clicks. [Listen to 12 seconds](solo-revised-music-and-clicks.flac) · [Full learned click track](solo-revised-learned-onsets.flac) · [Native ranges and audio hashes](revised-listening.json)

The fixed detector on that same default WAV matched 170 of 265 attacks, with F1 0.556 against 0.376 displaced. Both detectors missed the full attribution criteria on the duet and on both November 27 instrumental windows. The production renderer reproduced the separately frozen study waveform samples across all three full selected native projections. [Transfer protocol](half-hop-protocol.md) · [Every performance and control](half-hop-results.json) · [Signed production replay hashes](production-replay.json)

## Earlier 119-source music profile

In the 110-second November 19 performance of *Mother’s Voice*, **169 of 265** independently timed drum attacks matched a click derived from the signed single-IQ music WAV within 40 ms. Precision was 49.7% across 340 clicks and recall was 63.8%. F1 was 0.559, above the 0.372 displaced 95th percentile. The drum-strength correlation was 0.475 and rose to 0.496 after controlling for the non-drum instruments. Corresponding displacement thresholds were 0.145 and 0.127. [All measurements](results.json)

Of 123 drum attacks with no other-instrument attack within 80 ms, 73 matched a click (59.3%). The displaced 95th percentile was 42.7%. The clicks also tracked 81 of 134 isolated non-drum attacks (60.4%, displaced 47.1%). The track therefore preserves part of the performed rhythm and includes attacks from several instruments. [Play 12 seconds with the IQ music on the left and clicks on the right](solo-music-and-clicks.flac) · [Full 110-second click track](solo-onsets.flac) · [Native time and lossless sample check](listening.json)

| Performance | Eligible native words | Matched / reference attacks | Drum F1 | Displaced F1, 95th | Isolated drum matches | Full test |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| November 19 solo, 110 s | 4,935 / 5,500 | 169 / 265 | 0.559 | 0.372 | 73 / 123 | Passed |
| November 19 duet, 40 s | 1,843 / 2,000 | 40 / 74 | 0.351 | 0.345 | 12 / 31 | Missed |
| November 27 first 12 s | 600 / 600 | 14 / 27 | 0.373 | 0.400 | 4 / 13 | Missed |
| November 27 second 12 s | 593 / 600 | 22 / 30 | 0.603 | 0.417 | 3 / 3 | Missed |
| November 27 pooled, 24 s | 1,193 / 1,200 | 36 / 57 | 0.486 | 0.365 | 7 / 16 | Missed |

The pooled instrumental passed the strength and F1 tests. Its isolated drum-hit recall of 43.8% fell below the 56.2% displacement threshold. In the second window only three drum hits occurred far enough from non-drum attacks to distinguish their source. A second implementation used maximum bipartite matching for attacks and least-squares residuals for partial correlations. It reproduced all 60 event tallies and 30 correlation checks over the five rows and three clocks. [Independent verification](verification.json)

We tested the normal receiver's signed music WAV from the November 19 solo and duet and the two November 27 instrumental windows. Each performance reference kept its previously established clock, with no lag search. Hybrid Demucs separated the independent reference performance into drum and non-drum signals for scoring. The listener consumed one broadcast IQ per run. [Frozen clocks, native sources and scoring rule](protocol.md) · [Solo clock](../period-trajectory/pcm-fingerprints/solo/stems/protocol.md) · [Duet and instrumental clocks](../period-trajectory/performance-stems/protocol.md)

On eight held-out MUSDB multitracks, the separator's estimated drum-onset strength correlated **0.930** at the median with the independently supplied drum stem. All eight favored the isolated drums over the sum of the other studio stems. This calibration tests the performance reference used for scoring.

The first detector isolates short-lived spectral energy in signed receiver PCM and identifies peaks on the 20 ms word clock. The test requires a received margin around each estimate. Each target hit can match one receiver hit within 40 ms. The analysis also tests hits with no non-drum attack within 80 ms, strength after controlling non-drum attacks, and circular time displacements. The second detector learns the drum-strength estimate from the signed output that the published renderer would make from a studio mixture's 22 transmitted octets per word. Training uses the original-speed mixtures of artists in the official training split. Predictions on all 50 held-out studio mixtures are sealed before the official test drum streams are opened. [Learning protocol](learned-protocol.md) · [Native context](learned-context.md)

### Learned detector

The 8.8 kB ridge model trained on 29,340 received-word simulations from 90 studio tracks. On all 50 artist-disjoint test mixtures its median correlation with true drum strength was 0.358. It matched 768 of 1,335 true drum hits from 1,392 clicks, with F1 0.563 against 0.404 for the stronger two-second displacement. The paired bootstrap 95% interval for its mean correlation advantage over the stronger displacement was 0.219–0.355. [Studio ground truth and song-by-song tests](studio-test.json) · [Frozen weights](onset-model.npz)

On the solo IQ, **187 of 262 reference drum attacks** matched within 40 ms. The learned detector produced 384 clicks, with 48.7% precision, 71.4% recall and F1 of 0.579 against a displaced 95th percentile of 0.375. Its drum-strength correlation was 0.516 and partial correlation was 0.503. It captured **86 of 123 isolated drum hits** (69.9%, displaced 48.8%) and 65 of 134 isolated non-drum hits (48.5%). The wider native margin leaves three fewer eligible drum attacks than the fixed detector. The duet captured 16 of 31 isolated drum attacks (51.6%), just below its 52.8% displacement threshold. Both instrumental windows missed the learned-detector gate. [Full learned solo click track](solo-learned-onsets.flac) · [All five programme comparisons](learned-performance.json)

## Reproduction

The click extractor works on a normal single-IQ listening delivery with either music profile. The original solo delivery shown below used the 119-source spectrum-plus-bass profile, now selected with `listen_kcbs_iq.py --prior-music`. This example reproduces its complete 340-click FLAC byte for byte. Add `--detector learned` to reproduce the 384-click FLAC with the bundled studio weights. On the current default solo music WAV those two choices produce 346 and 379 clicks. Each word is 20 ms. The optional `--start-word` selects a later position in that same WAV.

```sh
python -B examples/dec01/direct-acoustics/music-pitch/percussion/clicks_from_listening.py \
  work/dec02-spectrum/programme-listening/nov19-solo-reacquire solo-onsets.flac --words 5500
```

Run from the repository root after preparing the signed listening deliveries, official Hybrid Demucs model, SiSEC seven-second STEMS archive and three reference sources used in the earlier pitch study. The numerical scoring uses the project Python environment. Only the independent reference separator needs the pinned Torch and TorchAudio paths. The ordinary receiver command and signed output files are described in the listening guide. [Source and dependency setup](../period-trajectory/performance-stems/reproduce.md) · [Solo reference preparation](../period-trajectory/pcm-fingerprints/solo/stems/reproduce.md) · [IQ listening command](../../../../receiver-control/programme-listening/README.md)

```sh
p=examples/dec01/direct-acoustics/music-pitch/percussion
w=work/dec02-spectrum/music-period-trajectory/performance-stems
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B "$p/measure.py"
PYTHONPATH="$w/deps:work/dec02-spectrum/acoustic-codec/deps/python" python -B "$p/reference.py" calibration
PYTHONPATH="$w/deps:work/dec02-spectrum/acoustic-codec/deps/python" python -B "$p/reference.py" performance
python -B "$p/score.py"
python -B "$p/studio.py"
python -B "$p/learn.py" train
python -B "$p/learn.py" test
python -B "$p/learn.py" broadcast
python -B "$p/transfer.py" forecast
python -B "$p/transfer.py" score
python -B "$p/verify.py"
python -B "$p/listen.py"
```
