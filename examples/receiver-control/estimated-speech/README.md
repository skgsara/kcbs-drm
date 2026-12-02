# Listen to a speech estimate from one KCBS IQ recording

The receiver can render a mono 32 kHz PCM16 WAV from the 22 directly received octets per word. The speech model and the EVS tables ship with the receiver. From the project root, install the [Python requirements](../../../requirements.txt) and build [finite-input Dream](../../../build/README.md). Synthesis uses a C compiler for the time-varying speech filter. Use a new output directory for each run.

```sh
python scripts/receive_drm_iq.py recording.wav work/listen --reacquire --waveform-speech
```

For `.cs8`, also pass the original complex sample rate, for example `--sample-rate 912000`. The usual offset option applies. Open `work/listen/estimated-speech/estimate-001.wav`. The top-level `estimated_speech` entry lists all files. `audio.supplied_words` and `audio.pcm_samples` continue to count independently verified EVS audio. All four tested broadcasts have zero verified complete EVS words. The WAVs contain an acoustic estimate and their speech intelligibility remains below the roadmap target. [Model and source-disjoint tests](../../dec01/direct-acoustics/intelligibility-training/README.md) · [First real-broadcast comparison](../../dec01/direct-acoustics/simulcast-validation/pulse-envelope/README.md) · [Independent 19-second interval and unsuccessful intervals](../../dec01/direct-acoustics/simulcast-validation/extended/README.md)

| Original IQ | Complete transport groups | Slots with 22 direct octets | Estimated seconds | Gap silence in playback |
|---|---:|---:|---:|---:|
| Supplied 3205 kHz | 125 | 8,087 | 161.74 | 35.06 s |
| Supplied 6140 kHz | 133 | 9,437 | 188.74 | 124.86 s |
| November 19 raw CS8 | 238 | 14,794 | 295.88 | 29.72 s |
| November 28 6140 kHz primary replay | 247 | 14,840 | 296.80 | 0 s |

Of the complete direct projections, the signed excitation extractor found at least one known codebook track on **3,115/8,087** slots at 3205 kHz, **6,857/9,437** at 6140 kHz, **5,314/14,794** on November 19 and **8,018/14,840** on November 28. On other retained slots the speech estimator uses the inferred band energies with noise phase. Even within eligible slots, a band requires sufficient carrier energy before the renderer uses its phase.

The first three commands combined whole-file reception and overlapping acquisition windows. The last used the primary pass to match the independently studied November 28 projection. A separate checker verified every timeline coordinate and silence sample, the original IQ hashes, WAV sizes and hashes, and equality of each native projection to the earlier full-IQ replay. [Receipts](replays.json) · [Checker](verify.py)

## Listen to the waveform-trained estimate

The command above uses a fixed spectral correction trained on the synthesized waveform and a gain fitted on twelve training voices. On the November 28 6140 kHz broadcast, its 296.8-second WAV scored **0.2613** from 57–76 seconds and **0.2073** from 95–114 seconds. The earlier duration-trained model scored 0.2517 and 0.1994 at the same timings. Shifting the AM reference by five seconds gave −0.0095 and −0.0103 for the packaged receiver. Both passages fell short of the 0.60 speech criterion. The November 28 output saturated 1,945 of 9,497,600 samples, down from 9,568 at the original training gain. [Shipped-model scores](waveform-scores.json) · [Previous gain and matched spectral-training control](../../dec01/direct-acoustics/simulcast-validation/waveform-objective/README.md)

All four broadcast replays preserved the original reception times and every sample of gap silence. The supplementary coefficients are 214,217 bytes. Each report includes their SHA-256 alongside the base model fingerprint. On eight previously unused Korean interviewees, all eight estimates improved, with a paired median eSTOI gain of 0.0253 and a new median of 0.3116. Use `--estimate-speech` to reproduce the earlier bundled model and gain. [Full broadcast coverage](waveform-replays.json) · [Independent Korean transmissions](../../dec01/direct-acoustics/waveform-speech-objective/level-calibration/README.md) · [Model provenance](../../../models/README.md)

Each tick contains 20 words of 20 ms each. A retained word needs all 22 direct octets. The estimator uses the pitch, excitation and spectral observations available in that word and surrounding received words. It uses a noise carrier when the directly received speech excitation is unavailable. The 11 remaining octets never enter synthesis. Every missing slot inside a playback file contributes 640 zero samples, and synthesis restarts after a gap. The per-file `received_ranges` pairs give the start and length in 20 ms slots measured from `first_native_tick` and `first_slot`. Playback starts at the first retained native slot. It omits the acquisition time before that slot. The receiver starts another file for a discontinuity beyond 30 seconds or at a 30-minute partition. For runs longer than two minutes it renders in bounded blocks with one second of neighbouring context.

## Hear the directly received transition onsets

```sh
python scripts/receive_drm_iq.py recording.wav work/listen-onsets --reacquire --glottal-onsets
```

This option renders the speech estimate and uses the position, shape and sign of the EVS glottal impulse at eligible speech onsets. It changes up to 8 ms per received transition word. We verified every changed sample against the native slot masks, including words next to reception gaps and internal processing boundaries. The four original IQ files yielded **91, 377, 57 and 274 onsets** in the order listed above. `glottal_onset_slots` counts these words, `glottal_saturated_samples` counts clipped samples in the onset replacements, and `saturated_samples` counts sample positions that clipped at either quantization step. [Full-IQ replay verification](glottal-replays.json)

On the independently timed November 28 interval from 57 to 75 seconds, all 576,000 output samples matched the registered experiment. Against the separately received AM, median normalized waveform error over 40 onsets fell from 0.685 to 0.220 dB in the 200–4,000 Hz band. The 18-second eSTOI score moved from 0.2541 to 0.2530. The measured benefit concerns the short speech onsets. [Method, signed correlation and control recordings](../../dec01/direct-acoustics/transition-glottal/waveform/README.md)

On both complete 19-second validation intervals, this command scored **0.2501** at 57–76 seconds and **0.1971** at 95–114 seconds. The baseline scored 0.2510 and 0.1949. Shifting the reference by five seconds gave −0.0112 and −0.0127 for the onset version. [Fixed-delay and shifted scores](glottal-scores.json) · [Independent comparison script](score_onsets.py)

The packaged coefficient archive is 2,573,507 bytes. Its SHA-256 is `70cabf1f23699d4621f3e130a11bf43220d8ae3e1dea3d29cec5ddf4e15c434e`. Training evidence, the fixed amplitude calibration and steps for rebuilding the coefficients are in the [model provenance](../../dec01/direct-acoustics/intelligibility-training/receiver.md). The receiver checks this hash before estimating any audio.

Separate full replays used a fresh project directory containing 82 receiver files, the Dream binary and just the original November 28 DRM IQ recording. The receiver files include Python/C source, the EVS interval table and the frozen models. The earlier, onset and waveform-trained playback modes reproduced the 14,840 received slots, the transition innovation archive and every byte of their respective 296.8-second WAV. Adding `--glottal-onsets` to `--waveform-speech` changed 69,467 samples across the 274 eligible onsets on this recording. [Required files and fingerprints](runtime-files.json) · [Clean replay](standalone.py) · [Earlier model](standalone.json) · [Onset model](glottal-standalone.json) · [Waveform-trained model](waveform-standalone.json) · [Combined options](waveform-with-onsets.json)
