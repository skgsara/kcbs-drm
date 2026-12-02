# Two additional single-IQ KCBS captures from November 19

The ordinary one-file receiver identified KCBS service **A00002** in both November 19 raw CS8 recordings. On the recording labelled 17:09:40 it produced 57.76 seconds of estimated music and speech, with 8.24 seconds of explicit gap silence. On the weaker 17:00:52 capture it produced 5.20 seconds of each estimate. Neither recording supplied a complete verified EVS audio word. [Coverage, sample grids and WAV hashes](receptions.json)

| 6140 kHz recording | Raw seconds | Accepted packets | Complete groups | Estimated seconds | Gap seconds in playback |
| --- | ---: | ---: | ---: | ---: | ---: |
| 17:09:40 | 68.80 | 578 | 45 | 57.76 | 8.24 |
| 17:00:52 | 53.70 | 52 | 2 | 5.20 | 44.40 |

Both runs processed the entire recording at 912,000 signed I/Q pairs per second. A second invocation from a fresh output directory reproduced every sample of both estimates and the native projection. An independent verifier followed the provenance of the accepted payloads to 2,614 and 97 native packet-wire observations respectively. It checked packet CRCs, data-unit CRCs, group assembly, every received waveform range and every sample of inserted gap silence. [Verifier](verify.py) · [Public source recordings](https://github.com/skgsara/kcbs-drm/releases/tag/samples-2026-11-28)

Run the following command with the original CS8 and a fresh output directory. Estimated speech and music appear separately as `estimated-speech/estimate-001.wav` and `estimated-music/estimate-001.wav` when playback is available.

```sh
python -B scripts/receive_drm_iq.py recording.cs8 work/nov19-listen \
  --sample-rate 912000 --reacquire --waveform-speech --estimate-music
```
