# Receiver playback models

`received-speech-v1.npz` contains the frozen numeric coefficients used by `receive_drm_iq.py --estimate-speech`. The two fitting stages estimate speech-band energy and its temporal changes. A separate donor-only scalar sets the fixed playback level. Model size, hash, exact donor list and rebuild instructions are recorded with the study. [Coefficient provenance](../examples/dec01/direct-acoustics/intelligibility-training/receiver-model.json) · [Rebuild and calibration](../examples/dec01/direct-acoustics/intelligibility-training/receiver.md)

The English component uses three public LibriVox readings and the RAVDESS speech corpus by Steven R. Livingstone and Frank A. Russo, distributed under CC BY-NC-SA 4.0. The spectral correction also uses 12 speakers from the Korean Corpus of Spontaneous Speech by Yun et al. (2015), distributed under CC BY-NC 2.0. The package contains fitted coefficients and donor identities. [LibriVox and RAVDESS selections, source hashes and attribution](../examples/dec01/direct-acoustics/speech-generalization/README.md) · [Korean source, full attribution and license](../examples/dec01/direct-acoustics/vowel-korean/README.md)

`received-waveform-speech-v1.npz` supplies the additional coefficients used by `--waveform-speech`. It contains the longer-trained spectral predictor, a waveform-trained correction for the 19 bands below 4 kHz, and the fixed donor gain of 1.6060805360296355. It uses the same base archive, ordered excitation and source categories. The 214,217-byte supplement is sufficient for inference together with the base model. The training recordings and AM reference enter only the offline experiments. [Model fingerprint and parents](received-waveform-speech-v1.json) · [Longer-donor training](../examples/dec01/direct-acoustics/speech-donor-duration/README.md) · [Waveform objective](../examples/dec01/direct-acoustics/waveform-speech-objective/README.md) · [Fixed-gain training](../examples/dec01/direct-acoustics/waveform-speech-objective/level-calibration/README.md)

To recreate the coefficient file after reproducing both training studies, run from the repository root and compare its SHA-256 to the published fingerprint.

```sh
python -B models/build_waveform_speech.py \
    work/dec02-spectrum/speech-donor-duration/out/weights-0.npz \
    work/dec02-spectrum/waveform-speech-objective/out/weights-0.npz \
    work/received-waveform-speech-v1.npz
```

The music option uses `kcbs-music-estimator-v1.npz`. Its 1,649,363 bytes contain a spectrum predictor fitted on the Brahms, Fishin and Vibeace excerpts and the subsequent waveform-trained correction. The runtime assigns initial phase from the received frame coordinate, then applies twelve iterations of phase reconstruction. Rebuilding the archive from the preserved donor inputs reproduces its SHA-256. [Coefficients and source fingerprints](kcbs-music-estimator-v1.json) · [Builder](build_music_renderer.py) · [Playback and independent IQ tests](../examples/receiver-control/estimated-music/README.md)
