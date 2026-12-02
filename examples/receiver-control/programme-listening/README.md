# Listen to one KCBS IQ recording

The optional `--recover-narrow-lines` mode includes pilot-centered fade recovery and adds two native demodulations when the IQ contains persistent off-grid carriers. On the supplied 3205 kHz and 6140 kHz WAVs it recovered **167.52 and 190.24 seconds** of supported estimates. [Exact results, isolated run and new audio](../fade-recovery/narrow-lines/listener/README.md)

Run one command to produce two time-aligned listening files. Use `speech-001.wav` for the pitch-synchronous Korean speech estimate and `music-001.wav` for the bass-enhanced music estimate with its 10 ms spectral correction. Both use the same received KCBS words. Choose the track to suit the passage. The receiver also retains its service report, directly observed data, Korean text when available and any verified clear-service audio.

## Setup

Use Python 3.11 or later on Linux or WSL, install the project requirements and build finite-input Dream. The verified member and original-IQ replays used Python 3.12. The default speech profile also needs a fixed Korean acoustic graph. The setup command downloads its pinned public parent and verifies both hashes. An existing parent can be supplied with `--source /path/to/model_int8.onnx`. Run these from the repository root. [Dream build instructions](../../../build/README.md) · [Public graph revision and hashes](../../dec01/direct-acoustics/contextual-speech/waveform-objective/headroom/prepare_model.py)

```sh
python -m pip install -r requirements.txt
python -m pip install onnx==1.18.0 onnxruntime==1.23.2 protobuf==5.29.5
python examples/dec01/direct-acoustics/contextual-speech/waveform-objective/headroom/prepare_model.py \
  --output models/kcbs-korean-acoustic-layer9.onnx
```

The default profile uses the observed VOICED and unambiguous GENERIC pitch to synthesize the low band of the contextual waveform. On the two independently timed November 28 intervals it scored 0.303 and 0.258 eSTOI. Use `--contextual-speech` to reproduce the preceding 0.270/0.215 profile and historical comparisons below. [Signed audio and independent replay](../../dec01/direct-acoustics/voiced-pitch/broadcast-prosody/README.md)

The installed graph is 164,902,521 bytes. The listening command verifies it before starting Dream and reads it locally. Supply `--graph PATH` for a different install location. For speech with only the bundled models and ordinary Python requirements, add `--bundled-pitch`. It uses the measured pitch with the bundled waveform and records the original speech WAV's digest and saturation count. It scored 0.300 and 0.256 on the two 19-second broadcast passages. Use `--released-speech` to reproduce the earlier bundled speech waveform. [Heard on November 28](../../dec01/direct-acoustics/voiced-pitch/broadcast-prosody/bundled-harmonics/nov28-95-114-bundled-harmonic.flac)

## Run

```sh
python scripts/listen_kcbs_iq.py \
  examples/nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac \
  work/listen-edogawa --recover-narrow-lines --bundled-pitch --station-speech --stable-music
```

Use `--recover-fades` for the extended pilot-centered reception. It includes reacquisition and only combines packets from additional identified, checked passes. The original 3205 kHz recording yielded 8,368 estimated words and the original 6140 kHz file yielded 9,512. [Pilot-centering measurements](../fade-recovery/README.md)

The optional `--station-speech` filter predicts fifteen speech-band gains from the received EVS fields and pitch-synchronous speech. Paired with `--bundled-pitch`, it scored **0.307 and 0.269** on the two November 28 primary passages, up from 0.300 and 0.256. With the installed acoustic graph, use `--station-speech` on its own or together with the music and RF options. That profile reached **0.312 and 0.271**, up from 0.303 and 0.258. The fixed coefficients were trained on different-day KCBS audio. Every listening run uses just its single IQ signal. The Edogawa quick start reproduced all 5,657,600 signed speech samples in an independent render. [Edogawa quick-start evidence](../fade-recovery/narrow-lines/listener/peer/bundled/station/README.md) [Station correction and held data](../../dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation/README.md) · [Hear the station profile on the original 6140 kHz attachment](original-auditions/station-6140/README.md)

You can hear both original attachments without rerunning Dream. The first excerpt is 12 seconds from the middle of the longest uninterrupted run of transform-coded words on 3205 kHz. The second is the full 8.86-second uninterrupted run of speech/audio-mode words on the original 6140 kHz file. Each lossless excerpt reproduces the corresponding signed samples in the listening WAV. Mode and timing determine the selections. The programme identity and words in these two passages have no independent verification. [Play 3205 kHz music estimate](original-auditions/3205-music.flac) · [Play 6140 kHz speech estimate](original-auditions/6140-speech.flac) · [Original IQ, WAV and PCM identities](original-auditions/excerpts.json)

Choose a new output directory. Stereo IQ WAV and FLAC carry their own sample rates. For headerless signed CS8 or little-endian CF32, set `--sample-rate` in complex pairs per second. Supply the signed `--offset-hz` if the service is away from the recording center. `--dream` selects a finite-input Dream installation. `--diversity` combines reception profiles on the same IQ, and `--reacquire` also tries later starts. Each run invokes the normal receiver once. Music synthesis reads the selected direct projection from that reception and applies the expanded spectral model, repeat-rate model and bass synthesis to each contiguous run. [Raw IQ formats](../cf32-entry/README.md) · [Normal receiver](../../../scripts/receive_drm_iq.py)

```sh
python scripts/listen_kcbs_iq.py 6140-12k.cf32 work/listen-native --sample-rate 12000
```

Both listening files contain mono signed 16-bit PCM at 32 kHz. Each received 20 ms word spans 640 samples. Unreceived intervals within a file contain digital silence. Longer gaps and file splits produce numbered files. In `report.json`, each WAV has a SHA-256 digest, a starting native tick and slot, and `received_ranges` containing offsets and lengths in words. The absolute word coordinate is 20 × tick + slot. A silent input produces empty listening lists. Other identified services retain their ordinary transport, including any verified clear WAVs under `radio/audio/`.

The music correction is bundled with the receiver. It brought the main November 27 error to 8.928 dB. Add `--prior-music` to reproduce the earlier bass-enhanced profile. The historical tables below cover the earlier profiles. The two updated original-IQ auditions use the same word coordinates and lossless excerpt lengths. [Hear original 3205 kHz music](original-auditions/current/3205-music.flac) · [Hear original 6140 kHz speech](original-auditions/current/6140-speech.flac) · [Whole-file checks](original-auditions/current/replays.json) · [New music scores](../../dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/README.md)

The optional `--stable-music` renderer estimates bass phase from the partially reconstructed sound around each word. Two independent radios produced a signed correlation of 0.971 over all 129.56 seconds of shared data and above 0.99999 inside the 62.02-second shift-test subset. Agreement drops near reception gaps. On the historical music benchmark it scored 8.922 dB. The calibrated target is 3.516 dB. [Paired recordings and gap measurements](../../dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/full-peer/README.md) · [Five music comparisons](../../dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/README.md)

The 40-second duet and 110-second solo still matched their songs at the expected positions. On the first 55 seconds of the solo, the stable profile selected another track while the default identified the solo. In the member recording, filling a 140 ms gap with newly received data left all 10,121,600 stable-profile samples at least one second from the fill identical. [Catalogue check](../../dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/catalogue/README.md) · [Hear the restored sound in context](../fade-recovery/narrow-lines/listener/member/stable-gap/README.md)

## Coverage and quality

| IQ input | Received words | Estimated time | Silence within playback |
| --- | ---: | ---: | ---: |
| Bundled Edogawa 6140 kHz FLAC, November 28, with reacquisition | 6,438 | 128.76 s | 48.04 s |
| Original attached November 15 3205 kHz IQ WAV, with reacquisition | 8,087 | 161.74 s | 35.06 s |
| Original attached `6140you.wav`, with reacquisition | 9,437 | 188.74 s | 124.86 s |
| November 28 member 3205 kHz IQ, 22:48.29 | 67,173 | 1,343.46 s | 22.54 s |
| November 27 3205 kHz IQ, 29:43.38 | 71,886 | 1,437.72 s | 339.88 s |
| November 27 3205 kHz IQ WAV | 1,320 | 26.40 s | 0 s |
| November 28 6140 kHz raw CF32 | 14,840 | 296.80 s | 0 s |

On the two original attachments, the combined command reproduced the native projections previously recovered by the ordinary receiver. Both output tracks preserve all 26 received ranges on 3205 kHz and all 65 on 6140 kHz. There were zero clipped samples in the four complete WAVs. These two recordings supply coverage and listening examples. The published speech and music quality scores use the independently timed November 27 and 28 broadcasts. [Original-input checks and WAV hashes](original-recordings.json)

The two long 3205 kHz runs used the same single listening command and consumed all 60,341,413 and 21,400,576 complex samples respectively. The member capture recovered 98.2% of recording time in 18 received ranges. The separate November 27 recording recovered 80.6% in 360 ranges. The two speech and two music WAVs had zero clipped samples. Each capture yielded zero verified complete EVS audio words. On 3,023 clock-matched words shared with the independently received Edogawa broadcast, the signed waveforms from the two radios correlated 0.856 for music and 0.860 for speech. Moving the Edogawa output forward five seconds gave −0.005 and 0.001. This tests repeatability of the receiver's estimates across radios. [Full-file and shared-time checks](long-replays.json) · [Member transform-group ledger with WAV sample ranges](member-transform-groups.csv)

The Edogawa and November 27 listening WAVs each reproduced separate full-context speech and music receptions byte for byte. The CF32 speech WAV reproduced the earlier raw-file replay. On the two fixed November 28 passages with independent AM audio, this speech estimator scored 0.270 and 0.215 eSTOI against the 0.60 intelligibility criterion. On the registered 12-second November 27 music excerpt, the full-context bass waveform scored 9.101 dB spectral distance against the aligned historical stock reference, down from 9.608 dB with the seven-source spectrum and the same bass synthesis. It also improved the distance against an independently matched CD recording from 11.234 to 10.703 dB. The roadmap criterion is 3.516 dB. These tracks provide acoustic estimates. The original KCBS speech words and complete programme waveform remain unverified. [Receptions](replays.json) · [Speech measurements and samples](../../dec01/direct-acoustics/contextual-speech/waveform-objective/headroom/README.md) · [Music measurements](../../dec01/direct-acoustics/music-donor-spectrum/artist-diversity/README.md)

A separate replay staged the runtime, fixed graph, and only the November 27 IQ recording. The check counts the listening and normal-receiver process entries, blocks Python reads of the original checkout, and compares both whole WAVs against independent reference hashes. To reproduce it with the original 3205 kHz IQ and the packages above, run the following command. [Clean replay receipt](standalone.json) · [Runtime hashes](runtime-files.json)

```sh
python examples/receiver-control/programme-listening/standalone.py \
  KCBS2_20261127T061722Z_3205kHz_IQ.wav /path/to/dream standalone-check.json
```

A fresh replay with the added harmonic HQ and FD-BWE acoustic fields reproduced both listening WAVs. The manifest history identifies the exact version used for each replay. [Current standalone receipt](../../dec01/direct-acoustics/hq-harmonic-suffix/programme-clean.json) · [Manifest history](../../dec01/direct-acoustics/hq-harmonic-suffix/runtime-manifests.json)

On the November 19 duet the same receiver consumed all 62,746,880 complex pairs. Across four consecutive ten-second intervals, the signed listening track tracked the public performance's repeat frequency within one semitone on 630 of 1,491 measurable words. Moving the reference ahead by two seconds gave 136 of 1,485. The excerpt preserves the 2.02 seconds lost to reception gaps. [Listen to the 40-second IQ estimate](../../dec01/direct-acoustics/music-pitch/period-trajectory/artist-diversity/broadcast-transfer/duet-native-20-60s.flac) · [Clock and waveform checks](../../dec01/direct-acoustics/music-pitch/period-trajectory/artist-diversity/broadcast-transfer/README.md)
