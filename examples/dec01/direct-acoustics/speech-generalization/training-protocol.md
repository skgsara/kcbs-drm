# Additional speech training cohort

Select every RAVDESS actor (01–24) and all eight emotions in the audio-only speech archive, at normal intensity. In each actor–emotion cell take repetition 1 of both statements and repetition 2 of statement 1 for odd actor-plus-emotion sums or statement 2 for even sums. This fixes 576 recordings before target scoring. RAVDESS records professional actors delivering two English statements for an audiovisual experiment. The LibriVox targets are distinct readings from another recording project, including a Korean story. RAVDESS publishes anonymized actor IDs, so identity-level disjointness from the LibriVox narrators cannot be independently proven. The cohort has repeated linguistic content and broad speaker and expression variation. [Corpus DOI](https://doi.org/10.5281/zenodo.1188976)

Use FFmpeg mono 32 kHz PCM16, A1 level normalization separately on each recording, stock 13.2 kbps primary EVS with maximum band SWB and stock 32 kHz decode with normal delay compensation. For each recording, retain only the directly observable mode octet plus 21 direct payload octets and the stock PCM waveform. Expose no values in the 11 opaque columns. Store arrays, audio downloads, codec temporary files and the generated manifest in the selected workspace output directory. Cross-recording temporal windows are excluded.

Livingstone, S.R. and Russo, F.A. (2018). The Ryerson Audio-Visual Database of Emotional Speech and Song. PLOS ONE 13(5), e0196391. The audio archive is distributed under CC BY-NC-SA 4.0. [Study](https://doi.org/10.1371/journal.pone.0196391) · [License](https://creativecommons.org/licenses/by-nc-sa/4.0/)

## Reproduce

Use the repository's Python environment, FFmpeg, and its stock EVS encoder and decoder. The script verifies the archive SHA-256 before reading a WAV and creates the array subdirectory in the destination. Every NPZ holds uint8 `direct_octets` of shape `(frames, 33)` and int16 `pcm` of length `640 * frames`. The mask is constant across this complete authored corpus and its 22 known columns are recorded in the manifest. Paths in `manifest.json` are relative to the output directory. The source audio, G.192 stream and NPZ each have a recorded SHA-256.

```sh
d=work/dec01-iq/speech-generalization/extra
mkdir -p "$d"
curl -fLsS -o "$d/Audio_Speech_Actors_01-24.zip" https://zenodo.org/records/1188976/files/Audio_Speech_Actors_01-24.zip
python examples/dec01/direct-acoustics/speech-generalization/prepare_training.py "$d/Audio_Speech_Actors_01-24.zip" "$d"
```

Reported native formats cover 574 mono and two stereo WAVs, all 48 kHz 16-bit PCM. FFmpeg downmixes to mono and resamples to 32 kHz. The training text consists of “Kids are talking by the door” and “Dogs are sitting by the door.” Each actor was recorded on both statements. No utterance shares the LibriVox recordings' texts, archive paths or digital recording sessions.

One pair of selected archive entries has identical source WAV and encoded G.192 bytes. The manifest retains both actor-labelled occurrences under the prespecified rule, giving 575 distinct recordings across 576 entries. The repeated IDs are `ravdess-03-01-03-01-02-01-07` and `ravdess-03-01-03-01-02-02-07`. [Training receipt](training-receipt.json)
