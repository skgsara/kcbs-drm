# Listening to an authored transmission from IQ

The one-command research receiver reconstructed 60 seconds of held-out Korean speech from each of two independently modulated EF0201 IQ recordings. The calibrated 16-bit waveform scored **0.282 eSTOI**, compared with **0.233** for the preceding receiver on the same passage. Shifting the new waveform by 20 seconds reduced its score to −0.001. Its RMS level was 1.00 dB above the stock reference, and 404 of 1,920,000 samples reached a PCM rail. The roadmap's speech threshold is 0.60. [Waveform scores, reference hashes and level checks](receiver-verification.json) · [Earlier receiver on the same RF passage](../partial-speech-rf/README.md)

The two transmissions differed in 32,875 independently generated filler octets. Dream recovered every data packet at 150 consecutive native ticks on both recordings. The 66,000 directly observed octets, all 1,920,000 output samples and all three WAV files matched byte for byte. The corrected spectral estimates matched the full-source fold for the first 2,995 frames. The trailing five frames use the context available at the end of this particular recording. The reference PCM entered the validator after both IQ runs completed. [Independent waveform and transport checks](validate_receiver.py)

## Run the receiver

Use the repo's finite-input Dream build, Python dependencies and native compiler as in the earlier file-only RF study. The command takes one authored IQ recording and the frozen receiver weights. The output directory must be new. The control receiver checks EF0201 signalling, both guards and the complete packet receipts before synthesis. [Receiver](receiver.py) · [Source preparation and modulator](../partial-speech-rf/README.md)

```sh
d=examples/dec01/direct-acoustics/intelligibility-training
w=work/intelligibility-training-replay
radio=work/partial-speech-rf-replay/radio
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python -B "$d/receiver.py" "$radio/a/challenge.wav" "$w/received-a" --model "$w/receiver.npz"
```

Open `received-a/estimated.wav` for the mono, 32 kHz listening file. The two floating-point outputs preserve the estimated waveform before and after applying the donor-fitted gain. `report.json` records the mapping between native ticks, frame slots and PCM samples, the IQ and model hashes, the applied gain, and saturation counts. [Recorded output fingerprints](receiver-verification.json)

## Rebuild the bundled weights and verify both IQ inputs

The frozen model occupies **2,573,507 bytes**. It combines the original English-trained ridge and LPC parameters, the Korean fold's correction trained on three English donors and 12 separate Seoul speakers, and its fixed linear gain of 2.37478046. The packaging command reads donor-fit artifacts once. Follow the parent study's training commands to regenerate them. Two independent package builds from these inputs reproduced the same SHA-256, `70cabf1f23699d4621f3e130a11bf43220d8ae3e1dea3d29cec5ddf4e15c434e`. [Model contents and input hashes](receiver-model.json) · [Fold training and calibration](README.md)

```sh
python -B "$d/build_model.py" work/partial-speech-rf-replay/model.npz "$w" "$w/receiver.npz"
python -B "$d/receiver.py" "$radio/a/challenge.wav" "$w/replay-a" --model "$w/receiver.npz"
python -B "$d/receiver.py" "$radio/b/challenge.wav" "$w/replay-b" --model "$w/receiver.npz"
python -B "$d/validate_receiver.py" "$w/replay-a" "$w/replay-b" "$w/receiver.npz" "$w/radio-check.json" --work "$w" --radio "$radio"
```
