# Reproduce the separated-stem melody test

Use the 141 MB SiSEC18 seven-second multitrack ZIP, stock EVS encoder, and CPU dependencies identified by the previous performance-stems study. The ZIP contains the public studio mixture and separate vocal, bass, drum and accompaniment streams. Training and scoring need no North Korean reference performance. A CPU run needs FFmpeg, NumPy, SciPy, librosa 0.11, Numba and CPU PyTorch 2.5.1. The project’s existing paths and setup commands are documented in the [performance-stems reproduction notes](../period-trajectory/performance-stems/reproduce.md). [SiSEC archive](https://zenodo.org/records/3270814)

Starting from the repository root, run the following commands in order. Corpus preparation writes only received word octets, derived features and stem F0 targets to the ignored work directory. Audio from the official studio stems stays in temporary files or memory. The test truth command uses the supplied studio vocals and bass after independent forecast hashes have been recorded.

```sh
p=examples/dec01/direct-acoustics/music-pitch/lead-singing
w=work/dec02-spectrum/music-period-trajectory/performance-stems
export PYTHONPATH="$w/deps:work/dec02-spectrum/acoustic-codec/deps/python"
export NUMBA_CACHE_DIR="$PWD/$w/numba"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -B "$p/corpus.py" data
python -B "$p/model.py" train
python -B "$p/model.py" freeze
python -B "$p/corpus.py" test-truth
python -B "$p/score.py"
```

The two task heads predict voicing and conditional semitone distributions. Training uses AdamW with learning rate 0.0015 and weight decay 0.004, ten sequences per minibatch, gradient norm clipping at three and seed 1447. The bass loss has weight 0.4. At inference, the vocal decoder caps the transition cost at 3.7, charges 0.7 per semitone and 0.9 for entering or leaving silence. The model uses up to 520 ms on either side in its three dilated convolution layers, plus the base descriptor’s ±100 ms context. Voicing calibration affects both silence and scoring denominators. Equal pitches separated by an octave count as distinct notes in the primary endpoint.

The studio listening example uses the first test filename in sorted archive order with at least 25 predicted voiced words. This choice is made using the forecast alone, before the studio pitch targets are joined. The waveform contains the estimated oscillation and silence only.
