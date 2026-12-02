# Reproduce the signed GSC waveform test

Run from the repository root. The listening command takes one original IQ recording. It runs the finite-input Dream receiver in diversity mode, builds the contextual waveform from the same projection, then applies the two frozen scales carried in fit.json. It writes the full baseline and overlay WAVs, a 1.58-second pair on the original 6140 programme clock if available, and a report with IQ and output hashes. It requires the normal speech models and ONNX runtime used by scripts/listen_kcbs_iq.py. The source used in this experiment is the supplied 6140you.wav with SHA-256 b89fe1a2e518064c59fbd8fa4c97a8f297337ab8ac49044879d7d6d3c7c6718b.

```sh
S=examples/dec01/direct-acoustics/gsc-spectral-pulses/speech-overlay
python "$S/radio.py" work/captures/6140you.wav /tmp/kcbs-gsc-listening --dream work/dream-clear-control/dream
```

The research replay uses the previously prepared public training and evaluation corpus described in the parent GSC, Korean contrast ABX, northern narration and rank-one envelope archives. Native sample times and externally computed identities are in sealed.json. The scorer checks all four forecast arms over the 16 local transmissions before opening any evaluation stock. In this workspace Python is /workspace/.venv/bin/python and the staged ONNX packages are under work/dec02-spectrum/vocoder-tools.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/vocoder-tools
S=examples/dec01/direct-acoustics/gsc-spectral-pulses/speech-overlay
W=work/dec02-spectrum/gsc-spectral-pulses/speech-overlay
python "$S/exposure.py"
python "$S/verify.py"
python "$S/basis-check/verify.py"
python "$S/train.py"
python "$S/forecast.py"
python "$S/score.py" e7802abf46de68bda57dfd3a181efb356b3da4b6c5d5c289df7211e477a6c957 "$W/independent-score.json"
```

For a byte-level check of the receiver timeline, run the listening command on the original IQ with a new output folder named "$W/original-6140", then run `python "$S/audit_radio.py"`. That check compares its complete projection with the independent earlier diversity pass, checks every ineligible sample and every silent gap, and compares the exported excerpt endpoints with the parent's original preselected interval. Its durable outputs are radio.json, 6140-contextual.wav and 6140-overlay.wav.
