# Replay

Run the research receiver from the repository root with a new output directory. Its recording input is a single IQ file. Use the packaged contextual speech graph and the ordinary finite-input Dream binary. In the experimental workspace, /workspace/.venv/bin/python and the staged ONNX packages in work/dec02-spectrum/vocoder-tools are available.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/vocoder-tools
S=examples/dec01/direct-acoustics/gsc-inactive-spectrum/speech-overlay
python "$S/radio.py" work/dec02-spectrum/simulcast-validation/6140-12k.cf32 /tmp/nov28-inactive-speech --sample-rate 12000 --dream work/dream-clear-control/dream
```

The matched playback is inactive-speech-001.wav. The original contextual estimate and receiver artifacts are inside received/. The report has the input and output identities, native reception ranges, rail counts and number of physically certified words. A WAV IQ container supplies its rate through the file header.

To repeat model selection and the registered references run the commands below. Donor [240,292) second intervals, the 16 authored EF0201 transmissions and November 28 IQ are those already prepared in the linked source registries. Only the last scoring command reads evaluation stock and AM PCM. The checked seal includes all 68 waveform identities and all 17 direction arrays.

```sh
S=examples/dec01/direct-acoustics/gsc-inactive-spectrum/speech-overlay
python "$S/fit.py"
python "$S/verify.py"
python "$S/seal.py"
python "$S/score.py" 65e4f497363db8c54f51a3679d6565514eb4003ea770ad35fb8898c89bd1b137
```

The full single-IQ playback audit uses the original CF32 input and the same listening command with the new output directory work/dec02-spectrum/gsc-inactive-spectrum/speech-overlay/replay. Then `python "$S/verify.py" --with-replay` checks every output sample, untouched words, hashes and the two excerpt clocks.

The direct-cosine AM audit independently calculates fixed and displaced signed cosines and eSTOI for all three radio intervals. The error audit reads the sealed PCM and physical bins, projects the native waveform on an explicit orthonormal cosine basis, and independently verifies every available authored intervention error and each reported bootstrap interval. Both operate on the frozen forecasts.

```sh
python "$S/check_am.py"
python "$S/verify_effect.py"
```
