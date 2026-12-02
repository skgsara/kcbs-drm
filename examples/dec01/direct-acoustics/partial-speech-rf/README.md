# Held-out Korean speech through an authored DRM IQ file

The IQ-only research receiver reproduced the amplitude envelope of a 60-second Korean reading with a correlation of **0.927** and its pitch to within one semitone on **57.1%** of 652 periodic windows. Its waveform scored **0.233 eSTOI**, below the roadmap's 0.60 speech threshold. A second transmission with independent filler in all eleven unavailable octet positions produced a byte-identical waveform. [Protocol](protocol.md) · [Waveform and reference measurements](result.json)

| Score on the received 60 seconds | Ordered pulse carrier | Seeded noise phase |
| --- | ---: | ---: |
| eSTOI | 0.2332 | 0.2179 |
| eSTOI after a 20 s circular shift | −0.0006 | −0.0073 |
| Pitch within one semitone | 57.1% | 33.0% |
| 20 ms log-RMS envelope correlation | 0.927 | 0.930 |
| Median centered 32-band error | 6.75 dB | 6.74 dB |
| Peak amplitude, fraction of full scale | 0.558 | 0.372 |

The comparison uses the first 3,000 words of the public Hyun reading and the matching first 1,920,000 samples of its stock 32 kHz decode. Each word occupies exactly 20 ms. The waveforms were compared at sample zero, at native amplitude, with zero clipping or gain fitting. Swapping the carrier improved eSTOI by 0.0153 and pitch agreement by 24.1 percentage points. This measures a short passage from one held-out speaker. The full-recording Korean and English comparison is reported separately. [Four-source waveform study](../voiced-pitch/trajectory/band-fusion/README.md)

Each transmitter put the 22 available octets per word into the public packet layout. The independent pseudo-random sequences used for the other eleven octets differed at 32,875 of 33,000 positions. Each transmitter produced a distinct file containing 3,916,800 stereo IQ sample pairs at 48 kHz, including acquisition guards. Dream recovered all 600 speech packets and 66,000 corresponding source octets in both runs. The receiver obtained the service identity from FAC and SDC and the utterance boundaries from the received native counters. The output requires consecutive complete words between the test burst's guard namespaces. [RF comparison and IQ hashes](radio.json)

The model uses 31,118 spectral training frames from three English LibriVox readings and a fixed sample of English RAVDESS speech, plus 4,632 English frames with donor LPC filters. The model builder exports its coefficients, feature scalings, donor bounds and provenance. The receiver takes an authored EF0201 IQ file and these weights. It estimates 32 frequency-band energies and uses received pulses, pitch and gain observations to distribute those energies across low-frequency bins. After reception, 2,999 band predictions reproduced the corresponding rows of the earlier full-recording fit exactly. The last frame has a different input boundary because the transmitter stops at 60 seconds. [Donor identities and model hash](model.json) · [Receiver](receive.py) · [Renderer](render.py)

An independent replay regenerated the model byte for byte. During rendering, a Python file-access check blocked repository data reads outside the native signalling, projection, model and the post-write output hash checks. A separate overlap-add implementation reproduced all 1,920,000 output samples in both arms, and the independent scorer reproduced the nominal-time and shifted eSTOI values. The audit documents the process-level tracing limitation. [Independent audit, hashes and controls](independent-review.json)

## Replay

Use the project's Python environment, native finite-file Dream, test modulator, the three pinned English A1 development sources and the published RAVDESS preparation. Training needs the three donors' stock LPC traces. Transmission needs the public Korean stock bitstream. Only the final scoring command needs the Korean decoded PCM and earlier predicted spectrum matrix. To regenerate that matrix, use the 32-band study's prediction command. Choose fresh directories for the outputs. [Transmitter and native receiver setup](../vowel-rf/README.md) · [Training array preparation](../speech-generalization/README.md) · [Previous spectral prediction](../voiced-pitch/trajectory/band-fusion/README.md)

```sh
d=examples/dec01/direct-acoustics/partial-speech-rf
w=work/partial-speech-rf-replay
mkdir -p "$w/radio"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/prepare.py" "$w/model.npz" > "$w/model.json"
for side in a b
do
    python -B "$d/transmit.py" "$side" "$w/radio/$side" --modulator work/dec01-iq/vowel-rf-transmitter/msc_to_iq
    python -B "$d/receive.py" "$w/radio/$side/challenge.wav" "$w/model.npz" "$w/$side" --dream work/dream-clear-control/dream
done
python -B "$d/verification.py" "$w/radio" "$w/radio.json" --rx-a "$w/a/native" --rx-b "$w/b/native"
python -B "$d/evaluate.py" "$w/a" "$w/b" "$w/radio.json" \
    work/dec01-iq/issue4-acelp/run1/librivox-ko-hyun-01/clean.pcm \
    work/dec02-pitch/trajectory/band-fusion/bands/librivox-ko-hyun-01.npy "$w/result.json"
cmp "$w/a/rendered/ordered.wav" "$w/b/rendered/ordered.wav"
cmp "$w/result.json" "$d/result.json"
```

For a single authored IQ recording, `receive.py IQ.wav MODEL.npz NEW_DIRECTORY` produces the estimated speech in `rendered/ordered.wav` and the seeded control in `rendered/noise.wav`. Both are mono IEEE-float WAV files in full-scale units.
