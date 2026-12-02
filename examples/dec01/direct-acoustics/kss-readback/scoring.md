# Korean speech readback scoring

On 32 sentences from one KSS speaker, the baseline IQ estimate recovered one of the 181 reference words exactly. The waveform-trained estimate recovered zero. With the correct prompts, the waveform-trained estimate made 477 edits in 501 Korean syllables, compared with 509 after moving each prompt to the preceding utterance. The clean and stock controls each recovered 55 whole words and made 176 syllable edits. [Per-utterance scores and fingerprints](scores.json)

| Full-track signal | Syllable edits, correct / rotated | Correct CER | Exact words, correct / rotated | Utterances with ≥3 consecutive syllables, correct / rotated | Median eSTOI vs stock |
| --- | ---: | ---: | ---: | ---: | ---: |
| Clean source | 176 / 554 | 35.1% | 55 / 2 | 30 / 0 | 0.956 |
| Stock EVS decode | 176 / 549 | 35.1% | 55 / 2 | 31 / 0 | 1.000 |
| Baseline IQ estimate | 476 / 521 | 95.0% | 1 / 0 | 1 / 0 | 0.380 |
| Waveform-trained IQ estimate | 477 / 509 | 95.2% | 0 / 0 | 2 / 0 | 0.397 |

The waveform-trained estimate improved eSTOI on 28 of 32 utterances, with a median paired gain of 0.0167. Both IQ estimates remained below 0.60 on every utterance. Their longest contiguous matches were three syllables for the baseline and four for the waveform-trained estimate. The correct and rotated evaluations use the same 501 syllables, 181 words and 32 utterances. Two separate sets of four blind recognizer runs produced identical timed hypotheses.

The 151.2-second programme contains 125.312 seconds of source speech intervals. Over those intervals, pooled RMS levels were −20.11 dBFS for clean audio, −20.44 for stock, −17.99 for baseline and −19.55 for waveform-trained audio. Of the 4,009,982 scored samples in each arm, the baseline reached a signed PCM16 rail on 2,608 samples and the waveform-trained estimate on 2,823. Clean and stock reached neither rail.

## Measurement and reproduction

The receiver estimates, clean source and stock decode share a continuous 32 kHz clock. Each complete sealed WAV is recognized in a fresh process using the public Vosk small Korean 0.22 model and its default vocabulary. Each worker receives only the waveform path, length and fingerprint. The second command checks all four frozen hypotheses and WAVs before opening the mapping of filenames to expanded reference strings. [Study protocol](protocol.md) · [Scorer](score.py)

Each timed token belongs to the utterance containing its midpoint. The silent gap after each utterance stays with that utterance. The last one includes the final padding. Endpoints are compared in decimal time against integer sample origins. Each reference word comprises one whitespace-delimited item, and each recognized word comprises one Vosk token. Both use NFC normalization and retain the precomposed Hangul syllables U+AC00 through U+D7A3. Empty normalized words are omitted. Character error rate pools Levenshtein edit counts over all reference syllables. Exact words use the longest common subsequence of whole words with their order and multiplicity preserved. The three-syllable metric counts utterances whose normalized reference and hypothesis share a contiguous substring of at least three syllables, including across word spaces. The control compares each unchanged hypothesis with the next reference in enrollment order and wraps the last to the first.

For eSTOI, each interval comprises precisely the 32 kHz samples from its original resampled source utterance. The evaluator uses the stock decode as reference, casts the signed PCM16 amplitudes to float64, and initializes the PySTOI dither to 20261202 plus the utterance index before each arm. The reported paired gain is the median of the 32 within-utterance differences. The level is RMS in dBFS relative to 32,768. The receipt counts both signed PCM16 rails and separately counts samples reaching the receiver's symmetric limit of magnitude 32,767. These are delivered sample values. All 32 utterances come from one speaker.

From the repository root, use the project Python environment with the previously installed Vosk module. Supply the fingerprint printed by the KSS reference export for the second command.

```sh
d=examples/dec01/direct-acoustics/kss-readback
kss_work=work/dec02-spectrum/kss-readback-labelled
kss_reference_sha256=86186c04d5e3580ee53d578e4ae6f5481a9c0f292af83b6fac8ff99e4a62bc72
export PYTHONPATH=work/dec02-spectrum/open-speech/python
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/score.py" recognize --work "$kss_work" --tokens /tmp/kss-hypotheses.json --workers 4
python -B "$d/score.py" score --work "$kss_work" --tokens /tmp/kss-hypotheses.json --references-sha256 "$kss_reference_sha256" --output /tmp/kss-scores.json
cmp /tmp/kss-scores.json "$d/scores.json"
```
