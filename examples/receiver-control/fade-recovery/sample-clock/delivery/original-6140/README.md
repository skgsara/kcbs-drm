# Listening to the original 6140 kHz IQ with sample-clock diversity

The normal single-command receiver consumed all **6,979,584** complex pairs of the original 22,050 Hz recording and recovered 9,757 complete 22-octet observations. This supplied **195.14 seconds** of estimated playback from 316.53 seconds of original IQ. The 245 newly supported words each signalled the 3GPP ACELP core. Open either version of the same 12-second passage to hear the 1.20-second restoration in context. [Speech estimate](6140-restored-speech-12s.flac) · [Music estimate](6140-restored-music-12s.flac)

```sh
python scripts/listen_kcbs_iq.py recording.wav work/listen-clock --recover-sample-clock --bundled-pitch --station-speech --stable-music
```

The isolated installation contained 120 published code and model files, the finite-input Dream binary with its local shared libraries, and the one input WAV. Native and Python open probes confirmed that the original checkout, an earlier listening WAV and the independently received AM reference were inaccessible. Python also rejected both graph packages. The normal listener completed in 187 seconds on this machine. Its final runtime manifest SHA-256 was `33cc125a66e0cce619b1ba6c7494ce9a593dbbeffaab1dff30739a6a44ef2871`. [Single-command receiver receipt](results.json)

The receiver identified A00002. Checking 19,338 native packet witnesses reproduced the independently assembled packet, unit, group and directly carried octet archives. Both rate-adjusted IQ digests and the complete signalling and MSC traces from all four extra passes matched the independent research experiment. Each output WAV contained 10,035,200 signed 32 kHz samples on the native clock. Both preserved all 3,790,720 silent samples in gaps. The original observation supplied no complete verified 33-octet EVS word. [Measured rate, previous data and new positions](../../guard-harmonics/README.md)

Independent synthesis reproduced all **10,035,200 music samples** from the research transport, including 155,549 nonzero samples at previously unsupported words. An independent build of the speech carrier and the station experiment's whole-file spectral correction reproduced all **10,035,200 speech samples**, including 155,066 nonzero samples in the restored intervals. The results verify reception, placement and synthesis. The November 26 recording has no independently timed reference for a speech-intelligibility score. [Full music comparison](reference.json) · [Full speech comparison](speech-reference.json) · [Original radio clock and reference search](../../../../programme-listening/original-auditions/clock/provenance.md)

From the repository root, reproduce the independent native projection, the signed music reference, the isolated release command and the signed speech reference in this order. The checkout contains the original research fixtures. The paths in the receiving process are restricted to the isolated installation and its input.

```sh
study=examples/receiver-control/fade-recovery/sample-clock/delivery/original-6140
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/reference.py"
python -B "$study/replay.py" /dev/shm/kcbs-6140
python -B "$study/speech_reference.py"
```
