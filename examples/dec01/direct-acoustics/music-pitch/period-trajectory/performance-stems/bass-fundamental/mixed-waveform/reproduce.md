# Reproduce the signed broadband bass-overlay comparisons

Prepare the parent studio-bass note study, the normal 10 ms music receiver baseline, the published A1 history and the independently timed November 19 and 27 performance-master comparisons. Use the fixed source registry supplied in the sealed receipts. The first 16 studio test artists serve as calibration. The following 16 enter only the prospective comparison. [Parent studio note training and dependencies](../reproduce.md) · [Signed reference clock and level conventions](../../../../../music-donor-spectrum/artist-diversity/half-hop/README.md)

```sh
p=examples/dec01/direct-acoustics/music-pitch/period-trajectory/performance-stems/bass-fundamental/mixed-waveform
ref=work/dec02-spectrum/music-period-trajectory/performance-stems
export PYTHONPATH="$ref/deps"
export NUMBA_CACHE_DIR="$PWD/$ref/numba"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B "$p/prepare.py"
python -B "$p/fit.py"
python -B "$p/additive/partial.py"
python -B "$p/forecast_mix.py"
python -B "$p/additive/forecast.py"
python -B "$p/prepare.py" --targets
python -B "$p/score_spectra.py"
python -B "$p/score_pitch.py"
python -B "$p/additive/score_additive.py"
python -B "$p/additive/score_pitch_added.py"
python -B "$p/verify_mix.py"
```

All non-training IQ and studio targets are absent from both fitted models. The source registry stages each signed baseline from the same visible EVS word projection. Real November 19 signed WAVs come from normal single-IQ receivers with reacquisition. The two November 27 carriers each use their own 1,320 or 1,340 recovered words and dedicated normal 32 kHz signed waveform. The source recordings used for metrics enter the offline scorers. The signed comparisons include every native gap and preserve the fixed baseline PCM gain.

The additive archives use compressed int32 differences. Their loader requires both the complete separately hashed baseline archive and the additive forecast, verifies the baseline PCM hash, then restores each signed sample and checks its range. The matched shelf needs only the filtered native baseline. It equalizes total added component energy within each real received run. The note, wrong-time and rounded-incumbent arms all use the same studio-fitted amplitude mapping, overlap-add renderer, filter, native reset policy and calibrated dose.

## Receive directly from IQ

Use a fresh destination. The command first runs the ordinary receiver on the supplied IQ and then adds the frozen studio partials to each available native signed music segment. The original broadband WAVs and reception reports are under `normal/`. The experimental PCM16 WAVs and their hashes are listed in the top-level `report.json`. For raw signed CS8 captures, give the intake its sample rate with `--sample-rate`. Use `--reacquire` for the longer recordings with interrupted reception.

```sh
out="$ref/bass-fundamental/mixed-waveform/additive/fresh-3205"
python -B "$p/additive/receive.py" work/dec01-iq/nov27-research/KCBS2_20261127T061722Z_3205kHz_IQ.wav "$out"
python -B "$p/additive/verify_iq.py"
```

The verifier checks every sample of the resulting 26.4 s signed study WAV against the sealed mixed-waveform forecast, including native first slot, recovered word count, IQ and projection hashes. [Fresh replay receipt](additive/fresh-iq.json)

## Independent-performance bass-note diagnostic

These separate offline commands load confident bass notes measured from the corresponding performance masters. They rerender all received words in the fixed additive configuration, verify the two ordinary arms against their saved scores and measure what changes when externally supplied notes replace the estimates. The diagnostic uses the already prepared reference stems and fixed clocks.

```sh
python -B "$p/additive/reference_cd.py"
python -B "$p/additive/reference_notes.py"
```

[Diagnostic design](additive/reference-note-protocol.md)
