# Spectral shape of synthesized broadcast audio

The synthesized PCM from the 6140 kHz DRM IQ tracked changes in relative spectral power in the separately received 6100 kHz AM. The speech-trained renderer with its received pulse carrier scored **0.336** across 190 consecutive 200 ms bins. The best of 39 controls preserving the entire transmitted mode sequence scored **0.256**. The seeded noise carrier achieved **0.323** using the same speech-band energy predictions. The three-donor music model scored **0.139**, below 36 of its 39 mode-preserving controls. [Registration](protocol.md) · [Frozen waveforms and control hashes](inference.json) · [Scores](result.json)

| Actual 32 kHz PCM | Mean band correlation | First / second half | Best exact-mode permutation | Best time displacement |
|---|---:|---:|---:|---:|
| Speech model, normalized received pulse carrier | 0.336 | 0.360 / 0.317 | 0.256 | 0.093 |
| Speech model, seeded noise phase | 0.323 | 0.345 / 0.308 | 0.247 | 0.085 |
| Music model, seeded noise phase | 0.139 | 0.146 / 0.148 | 0.201 | 0.113 |

The two speech arms passed the registered thresholds. Their within-pair difference of **0.012** was smaller than the paired control 99th percentile of **0.018**. Replacing noise phase with the directly driven carrier has no demonstrated independent advantage on this endpoint. The normalized carrier was eligible on 1,347 of 1,902 synthesized slots, including both context slots. The peak was 1.010 full scale, with one sample above full scale in the unclipped float output. The highest-scoring band for this renderer was 2,800–3,400 Hz (0.537). Agreement was weakest at 700–950 Hz (0.047). [Per-band and paired scores](result.json) · [Speech renderer receipt](speech.json) · [Music renderer receipt](music.json)

Each comparison measures the completed overlap-add waveform. It takes a symmetric 40 ms Hann-windowed FFT every 20 ms at the native 32 kHz synthesis rate and at the AM's native 12 kHz rate. The two grids have the same 25 Hz FFT spacing. Each score averages nine temporal correlations between the relative band powers in the actual sample streams, using the established 200–3,400 Hz range. The AM upper and lower sideband spectra agreed at 0.817. All six tested six-second reference intervals passed the published AM quality checks. [Scorer](evaluate.py) · [AM checks](../result.json)

This is a follow-on to the prior result on the same 38 seconds. The −5.26 s offset and the match in predicted spectral shape were known before this comparison. All three ordered waveforms and 117 controls were generated and hashed before waveform scoring. The independent capture supplies a reference for coarse changes in spectral shape. Speech intelligibility, programme identity and accurate sample-level phase remain unverified by this experiment. The difference between speech-trained and music-trained estimators does not classify the programme. [Prior study and file provenance](../README.md)

A second implementation measured both ordered speech WAVs directly at 32 kHz and the independent AM PCM at 12 kHz. It reproduced both half scores, both mode-control maxima and the pulse-minus-noise difference. All 80 speech sample hashes were distinct. For each ordered WAV, the independently calculated band matrix agreed with the stored one within 1.4 × 10⁻¹⁵.

## Reproduction

Prepare the previous study's native DRM receiver, its 6140 kHz CF32 file and the exported speech model. The secondary music renderer uses the published Brahms, Fishin and Vibeace donor preparations from the original music study. It verifies the originals, encoded streams and decoded donor PCM against all nine pinned digests. The renderers take the unchanged original IQ and its verified native projection as their only broadcast signal input. For each ordered arm the output includes its full 38.04-second WAV with 20 ms of context at either end. The scoring command opens the published AM reference after the freeze. It remeasures every ordered WAV and checks its sample bytes against the frozen control archive. [Speech renderer](speech.py) · [Music renderer](music.py) · [RF inputs and AM demodulation](../README.md)

```sh
d=examples/dec01/direct-acoustics/simulcast-validation/waveform-shape
p=work/dec02-spectrum/simulcast-validation
w=work/nov28-waveform-shape-replay
model=work/dec02-spectrum/partial-speech-rf/model.npz
mkdir -p "$w"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/speech.py" "$p" "$model" "$w/speech"
python -B "$d/music.py" "$p" "$w/music"
python -B "$d/freeze.py" "$w" "$w/inference.json"
cmp "$d/inference.json" "$w/inference.json"
python -B "$d/evaluate.py" "$w" "$w/inference.json" "$p/comparison/6100.wav" "$w/result.json"
cmp "$d/result.json" "$w/result.json"
```
