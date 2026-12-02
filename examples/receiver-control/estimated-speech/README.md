# Listen to a speech estimate from one KCBS IQ recording

The receiver can render a mono 32 kHz PCM16 WAV from the 22 directly received octets per word. The speech model and the EVS tables ship with the receiver. From the project root, install the [Python requirements](../../../requirements.txt) and build [finite-input Dream](../../../build/README.md). Synthesis uses a C compiler for the time-varying speech filter. Use a new output directory for each run.

```sh
python scripts/receive_drm_iq.py recording.wav work/listen --reacquire --estimate-speech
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

Each tick contains 20 words of 20 ms each. A retained word needs all 22 direct octets. The estimator uses the pitch, excitation and spectral observations available in that word and surrounding received words. It uses a noise carrier when the directly received speech excitation is unavailable. The 11 remaining octets never enter synthesis. Every missing slot inside a playback file contributes 640 zero samples, and synthesis restarts after a gap. The per-file `received_ranges` pairs give the start and length in 20 ms slots measured from `first_native_tick` and `first_slot`. Playback starts at the first retained native slot. It omits the acquisition time before that slot. The receiver starts another file for a discontinuity beyond 30 seconds or at a 30-minute partition. For runs longer than two minutes it renders in bounded blocks with one second of neighbouring context.

The packaged coefficient archive is 2,573,507 bytes. Its SHA-256 is `70cabf1f23699d4621f3e130a11bf43220d8ae3e1dea3d29cec5ddf4e15c434e`. Training evidence, the fixed amplitude calibration and steps for rebuilding the coefficients are in the [model provenance](../../dec01/direct-acoustics/intelligibility-training/receiver.md). The receiver checks this hash before estimating any audio.

A second full replay used a temporary project directory containing 77 receiver files, the Dream binary and just the original November 28 DRM IQ recording. The 77 files comprise Python/C source, the EVS interval table and the frozen model. This clean-directory replay reproduced the 14,840 received slots and every byte of the 296.8-second playback WAV. The directory held no AM reception, donor audio, target reference, packet dump or training cache. [Required files and fingerprints](runtime-files.json) · [Reproduction command](standalone.py) · [Independent replay receipt](standalone.json)
