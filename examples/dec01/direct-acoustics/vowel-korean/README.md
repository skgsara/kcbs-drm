# Six Korean vowels in spontaneous Seoul speech

Using known vowel boundaries, a classifier identified six Korean vowels with **34.1% median balanced accuracy** from the directly carried EVS fields averaged across the interior of each vowel. The same classifier reached 32.4% with only the first octet of each word. Across the 16 held-out speakers, the median paired advantage over the strongest control was **2.2 percentage points**, below the predeclared 10-point threshold. [Protocol](protocol.md) · [Results and confusion matrices](result.json)

| Input | Centre frame | All interior frames |
|---|---:|---:|
| Direct EVS fields and received-octet identities | 27.4% | 34.1% |
| Coarse mode | 18.0% | 21.1% |
| Exact first octet | 24.2% | 32.4% |
| Direct fields shuffled within exact first octet | 19.1% | 21.5% |
| Original recording, 32-band log-mel spectrum | 55.6% | 54.1% |

Each entry is the median of 16 speaker-level six-class balanced accuracies. Chance is 16.7%. The centre arm beat each speaker's strongest control for 13 of 16 speakers, with a median advantage of 2.9 points. The interior arm beat it for 9 of 16 and fell below the 55% clean-reference threshold. Pooling raised the direct score for 15 of 16 speakers, with a median paired gain of 6.5 points. The paired differences compare scores within each speaker before taking their median.

The two speaker-disjoint folds covered the first four minutes of 16 interviews, totaling 64 minutes. Both arms scored the same 2,612 manually labeled intervals, covering 915 `aa`, 560 `vv`, 315 `oo`, 147 `uu`, 320 `xx` and 355 `ii`. Every speaker contributed every vowel. The 17,197 interior 20 ms words all signalled superwideband EVS modes. Each token contributed 3–78 interior words with a median of 4. Fold-level direct scores were 26.1% and 27.8% at the centre, and 35.0% and 34.6% in the interior arm. Labels and class boundaries were supplied to the experiment. This measures vowel discrimination under those conditions in spontaneous Seoul speech. KCBS programme audio and its intelligibility require separate evaluation.

## Reproduce

Yun, W., Yoon, K., Park, S., Lee, J., Cho, S., Kang, D., Byun, K., Hahn, H. and Kim, J. (2015), “The Korean Corpus of Spontaneous Speech,” *Journal of the Korean Society of Speech Sciences*, 7(2), 103–109. The authors distribute the FLAC files and Praat TextGrids through OpenSLR under CC BY-NC 2.0. Download `sound.tgz` and `label.tgz` into the local corpus directory. The complete sound archive passed its gzip integrity check. The ZIP CRC and SHA-256 were checked for each selected source recording. The result includes both archive fingerprints, each recording's FLAC and TextGrid hashes, the stock encoder fingerprint, and the per-speaker derived-file hashes. [OpenSLR 113](https://www.openslr.org/113/) · [License](https://creativecommons.org/licenses/by-nc/2.0/)

Run from the repository root with the project Python environment and pinned stock encoder installed. The `work/` directory holds the audio, bitstreams and token arrays.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python examples/dec01/direct-acoustics/vowel-korean/prepare.py work/dec01-iq/seoul-speech
python examples/dec01/direct-acoustics/vowel-korean/evaluate_korean.py \
  work/dec01-iq/seoul-speech /tmp/seoul-vowels.json
```
