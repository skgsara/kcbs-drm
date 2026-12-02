# Music playback trained on 119 recordings

The 3205 kHz IQ from November 27 produced 26.40 seconds of music estimates. A twelve-second passage from it matches the timing of *My Happy Country* on the Wangjaesan Light Music Band's 1991 CD. The programme identity and CD clock were established separately. The only signal supplied to the receiver was the original IQ. [Listen to the measured 12 seconds](bass/3205-augmented-bass.wav) · [Listen to all 26.40 received seconds](bass/3205-full.wav) · [Hear the same 12 seconds without bass synthesis](3205-broadband.wav) · [Independent performance identification](../../music-pitch/period-trajectory/album-acoustics/README.md)

## Run the receiver

From the repository root, with the project requirements installed and finite-input Dream built, run the listening command on a new output directory. It reads the IQ once per requested demodulation profile and writes separate speech and music WAVs. The example uses the speech model included in the repository. The same music waveform is available with the higher-scoring contextual speech model. [Receiver setup and commands](../../../../receiver-control/programme-listening/README.md) · [Dream build](../../../../../build/README.md)

```sh
python scripts/listen_kcbs_iq.py recording.wav work/listen --reacquire --released-speech
```

Open `work/listen/music-001.wav`. For music alone, use the dedicated command below. Omit `--bass` to hear the 119-source broadband estimate. Both commands support stereo IQ WAV/FLAC and raw CS8/CF32 with `--sample-rate`.

```sh
python examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/receive.py \
  recording.wav work/music --bass --reacquire
```

## What changed in the audio

The spectral regression learned from 112 additional Free Music Archive artists in eight genres. Each recording contributed equal training weight. The earlier seven source recordings, 26-component spectral representation, 159 frequency bins and phase reconstruction were retained. The expanded fit used 181,952 active frames. In the mixed waveform the existing bass renderer synthesizes a periodic component and residual sound below 450 Hz from the received codec fields. The expanded regression supplies the broadband waveform. [Artist attribution and licenses](artists.json) · [FMA dataset and paper](https://github.com/mdeff/fma) · [Broadband protocol](protocol.md) · [Bass protocol](bass/protocol.md)

Each result below uses the entire received context. Spectral distance is the mean over active 20 ms frames in the 50–8000 Hz band. A lower value indicates closer agreement. The historical comparison uses an EVS stream previously reconstructed with outside evidence. The independent CD comparisons use the same previously fixed clock and one gain shared by all four renderings within each interval. The receiver used neither reference during synthesis. [Broadband scores](results.json) · [All four waveforms and original-gain sensitivity](bass/results.json)

| Measurement | 7 sources | 119 sources | 7 with bass | 119 with bass |
| --- | ---: | ---: | ---: | ---: |
| Historical EVS comparison, 12 s, dB | 9.624 | 9.187 | 9.608 | **9.101** |
| Independent CD, first 12 s, dB | 11.308 | 10.875 | 11.234 | **10.703** |
| Independent CD, next 12 s, dB | 16.065 | 15.962 | 15.877 | **15.749** |
| Measured repeat rate within one semitone, first CD passage | 34/473 | 38/473 | 258/473 | 253/473 |
| Measured repeat rate within one semitone, next CD passage | 24/553 | 28/553 | 92/553 | 81/553 |
| Historical comparison, two additional spans totaling 1.92 s, dB | 10.388 | 10.296 | 10.292 | **10.104** |

The 9.101 dB result corresponds to **66.94% equivalent frame erasure** on the comparison's published stock-decoder curve. The roadmap requires 25%, or 3.516 dB on these 12 seconds. Resampling the twelve one-second blocks gives a 95% interval of 0.304–0.688 dB for the improvement over the earlier full-context bass waveform. This interval describes the measured passage. The two separately registered spans had 96 reference frames, including 23 supported by text and 73 inferred in the historical reconstruction. Their own calibrated 25% benchmark is 3.632 dB. [Per-span scores and uncertainty](additional.json) · [Historical reference and loss calibration](../../on-air-music-quality/README.md) · [Extra-span selection](../extended/README.md)

With bass enabled, the expanded model improved the median paired whole-band score by 0.410 dB on 16 withheld artists and 0.678 dB on eight other musical excerpts. Fifteen artists and all eight excerpts improved. On the first CD passage the expanded bass treatment reduced 50–350 Hz distance from 21.551 to 17.708 dB compared with the new broadband-only output. The earlier bass model led slightly on repeat-rate accuracy. Speech intelligibility, sung-word recovery and faithful full-band programme audio remain open. [Held-out artists and individual measurements](bass/results.json)

## Reproduction

A second 6140 kHz IQ independently produced the same 384,000 signed samples on the primary excerpt. Its 20 additional received words affected the end of the full-context waveform. An isolated receiver staged only the 3205 kHz IQ, the runtime and fixed models and reproduced each complete listening WAV byte for byte. Playback on the 180-second bundled Edogawa IQ yielded 6,438 complete words, 128.76 seconds of estimates and 48.04 seconds of gap silence. [Real-IQ replays](receptions.json) · [Clean staging and complete WAV hashes](clean.json) · [Runtime file hashes](runtime-files.json)

To reproduce training, run the following from the repository root after preparing the older seven-source study and the stock EVS tools. The research scripts use the scratch location below. The model contains numeric weights and the fixed frequency basis. The receiver loads no training audio or reference recordings.

```sh
study=examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity
scratch=work/dec02-spectrum/music-artist-diversity
mkdir -p "$scratch"
python "$study/fma_source.py" select "$scratch/registry.json"
python "$study/fma_source.py" download "$scratch/registry.json" --audio "$scratch/audio"
python "$study/prepare_artists.py" "$scratch/stock"
python "$study/fit_artists.py" "$scratch/fit"
python "$study/forecast_artists.py" stage
python "$study/forecast_artists.py" predict --out "$scratch/forecast"
python "$study/bass/combine.py" "$scratch/bass-forecast"
python "$study/score_artists.py" "$scratch/forecast" "$scratch/results.json"
python "$study/bass/check_mix.py" "$scratch/bass-result.json"
python "$study/additional.py" "$scratch/additional.json"
```

A fresh fit reproduced the 1,194,758-byte weights, fit receipt and independent rescoring byte for byte. [Repeat-run hashes](reproduction.json)

The MP3 archive and metadata identities, file CRCs and individual SHA-256 sums are checked before EVS encoding. The training/test split was fixed from metadata before opening the tracks. Pop and International had fewer eligible training artists and three held-out seats used the published validation split. All 128 artists are disjoint. [Input checksums](source-hashes.json) · [Authored stock streams](authored-streams.json) · [Fit and numeric weights](fit.json) · [Broadband forecast hashes](forecast.json) · [Bass forecast hashes](bass/forecast.json)
