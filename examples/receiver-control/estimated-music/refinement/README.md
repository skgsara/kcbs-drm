# Experimental seven-donor music estimate

```sh
python scripts/receive_drm_iq.py capture.wav work/listen-refined --refine-music
```

Play `work/listen-refined/estimated-music/estimate-001.wav`. This option estimates a 32 kHz mono waveform from one recording of service A00002. Either WAV IQ or signed CS8 with its declared sample rate can supply the signal. The receiver reports the model hashes, complete received ranges and silent gaps. Plain `--estimate-music` selects the published three-donor model. Adding `--waveform-speech` writes a separate speech estimate.

The seven-donor profile reduced the low-band log spectral distance from **10.041 to 9.624 dB** on the 12-second November 27 passage. The 0.417 dB reduction fell short of the study’s predeclared 0.50 dB promotion threshold. Two disjoint, previously unscored passages of 1.00 and 0.92 seconds improved from **10.989 to 10.388 dB** pooled. Both independent IQ captures reproduced every scored sample. The historical reconstruction supplied only an external spectral comparison and contains both inferred and text-supported labels. These results establish closer coarse spectral agreement. Melody and original waveform phase remain unverified. The roadmap’s 25%-additional-erasure comparator is 3.516 dB on the original 12 seconds. [Original registration and scores](../../../dec01/direct-acoustics/music-donor-spectrum/results.json) · [Independent passage scores](../../../dec01/direct-acoustics/music-donor-spectrum/extended/README.md)

Four further public music recordings withheld from the donor fit each improved under the same correction. Their individual reductions ranged from 0.053 to 0.491 dB. [Independent music calibration](../../../dec01/direct-acoustics/music-donor-spectrum/calibration/README.md)

## Runtime and verification

The extra 1.18 MB bundle contains six frozen coefficient arrays and their 159-bin spectral basis. The estimator reads only the native coordinates and the 22 available octets of each complete word. The mode, visible nibbles, and directly interpretable pitch, gain and transform fields predict 26 coarse spectral components. Donors were Brahms, Fishin, Vibeace, Choice, Trumpet, DRESE and Choir. The estimator applies the registered 0.65-strength bounded correction before the existing twelve phase-consistency iterations. Phase initialization uses the native word coordinate. Runtime requires the shipped Python scripts, two coefficient bundles and the ordinary receiver dependencies. [Runtime manifest](runtime-files.json) · [Model metadata](../../../../models/kcbs-music-refinement-v1.json) · [Coefficient provenance](../../../dec01/direct-acoustics/music-donor-spectrum/forecasts.json)

Each gap starts a new acoustic run. Missing words within a playback file have exactly 640 signed zero samples each. Gaps of 1,500 words or greater start a new WAV. A 30-minute WAV file boundary preserves the acoustic context of a run. Spectral inference stores 26 float64 numbers per consecutive word and computes the larger feature and waveform arrays in bounded blocks.

| Native replay | Complete words | Estimated samples | Inserted zero samples |
|---|---:|---:|---:|
| November 27 3205 kHz | 1,320 | 844,800 | 0 |
| November 27 6140 kHz | 1,340 | 857,600 | 0 |
| November 19 17:00:52 CS8 with three-profile diversity and ten short restart passes | 260 | 166,400 | 1,420,800 |

All 844,800 and 857,600 samples across the November 27 timelines matched the corresponding frozen research forecast. The two native availability maps shared 1,320 words and covered 1,340 in union. On the November 19 CS8 each gap sample was zero in both estimated music and simultaneously requested speech. The received coordinate set and playback range declarations matched for each output. The verified audio ledger remained at zero supplied words on all three files. [Whole-capture and gap receipt](replays.json)

Two clean temporary installs independently replayed the original 3205 kHz IQ. The default reproduced its prior complete WAV hash `52b4f156…` and its registered 12-second PCM. The experimental install added just the refinement module and its coefficients, and reproduced its own full PCM and all three published excerpts. Neither stage contained research scripts, a source recording other than the input IQ, a training set, or a reference decoder. [Clean install receipt](standalone.json)

To reproduce the three native checks from the repository root, choose fresh output directories. Verification reads the sealed forecasts after the receivers finish.

```sh
study=examples/receiver-control/estimated-music/refinement
out=work/refined-replay
dream=work/dream-clear-control/dream
for freq in 3205 6140; do
    iq="work/dec01-iq/nov27-research/KCBS2_20261127T061722Z_${freq}kHz_IQ.wav"
    python -B scripts/receive_drm_iq.py "$iq" "$out/$freq" --dream "$dream" --refine-music
done
python -B scripts/receive_drm_iq.py work/dec02-spectrum/nov19-170052/170052.cs8 "$out/170052" \
    --dream "$dream" --sample-rate 912000 --diversity --reacquire --waveform-speech --refine-music
python -B "$study/check_replays.py" "$out" work/dec02-spectrum/music-donor-spectrum/forecasts "$out/replays.json"
python -B "$study/standalone_check.py" work/dec01-iq/nov27-research/KCBS2_20261127T061722Z_3205kHz_IQ.wav \
    "$dream" "$out/standalone.json"
PYTHONPATH=scripts python -m unittest test_estimate_kcbs_music test_kcbs_music_refinement test_receive_drm_iq
```

The optional packager accepts the original fitted weights and writes a new bundle. It checks the fitted file’s digest and the spectral projection against the shipping model.

```sh
OPENBLAS_NUM_THREADS=1 python "$study/package.py" work/dec02-spectrum/music-donor-spectrum/models/3-candidate.npz \
    "$out/kcbs-music-refinement-v1.npz"
```
