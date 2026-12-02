# Receive interleaved float32 IQ directly

```sh
python -B scripts/receive_drm_iq.py 6140-12k.cf32 work/listen-6140 \
    --sample-rate 12000 --waveform-speech
```

A `.cf32` file contains little-endian IEEE float32 pairs, I first and Q second. Supply the rate in complex pairs per second. The receiver checks every sample for finiteness and rejects empty inputs and trailing bytes that do not form a complete eight-byte pair. Plain reception writes the signalling and transport products. The optional speech estimate in this example is at `work/listen-6140/estimated-speech/estimate-001.wav`.

For a channel away from the recording center, pass `--offset-hz` equal to the channel frequency minus the recording center. Centered CF32 at approximately 12 kHz (±3 Hz) or at 48 kHz retains its original sample values and timing. At these native rates a nonzero offset rotates the complex samples on that same clock. Other rates use the existing anti-alias filter and resampler to select a centered 12 kHz channel. The 10 kHz service must fit within the native input bandwidth, and the wideband filter needs an additional 950 Hz on each side. Conversion uses bounded chunks. The selected output rate, native source extent, tuning and filter parameters appear in `channel.json`.

## Five-minute off-air check

The original 6140 kHz November 28 CF32 supplied 3,600,000 complex pairs at 12 kHz. The receiver identified A00002 and reproduced the archived wrapper’s signalling, 744 native MSC rows, 742 CRC-valid units, 247 complete groups and the full direct-slot projection. The estimated speech WAV contained 9,497,600 samples (296.8 seconds) and had exactly the same hash as the prior WAV-input run. The verified-audio ledger counted zero complete EVS words. [Source and prior wrapper](../../dec01/direct-acoustics/simulcast-validation/README.md) · [Exact sample and transport comparisons](result.json)

```sh
q=work/dec02-spectrum/simulcast-validation
out=work/cf32-replay
python -B scripts/receive_drm_iq.py "$q/6140-12k.cf32" "$out" --sample-rate 12000 \
    --dream work/dream-clear-control/dream --waveform-speech
python -B examples/receiver-control/cf32-entry/verify.py "$out" "$q/receiver-waveform" "$out/verification.json"
PYTHONPATH=scripts python -m unittest test_receive_cf32 test_receive_cs8 test_resample_iq test_extract_iq_channel test_receive_drm_iq
```
