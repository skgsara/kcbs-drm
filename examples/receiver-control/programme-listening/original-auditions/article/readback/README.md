# Blind Korean readback of the original 3205 kHz speech output

The original IQ produced **zero corroborated Korean words** on the 76-second interval that the publisher’s receiver MP3 shared with it. The two readers of that MP3 also agreed on zero qualifying words in all nine eight-second quality tiles. The publisher’s separate stream MP3 yielded seven corroborated spellings across four ten-second blocks, with zero in every displaced control. That stream lacked an independently qualified direct clock to the IQ. [All scores and false clocks](results.json) · [Independent clock result](../native-clock/results.json) · [Article reference tiles](tiles.json)

The query was the complete 196.8-second signed speech WAV produced by the single-command receiver from the original November 15 IQ. Its 26 received runs contain 167.52 seconds of programme words. Previous Korean readbacks had used two different signed waveforms. This study ran both readers again and sealed all eight intervals of the released bundled speech before opening the two article MP3s. The IQ raw output contains 164 CTC and 205 Vosk word hypotheses before context, gap and lexical filtering. [Signed receiver audit](../../bundled-stable/3205.json) · [Readback protocol](protocol.md) · [IQ hypothesis seal](iq.json)

The character CTC and Vosk small Korean models used their open vocabularies. Each reader processed the article stream and receiver MP3 from the beginning of each file. The public seals identify all model and audio hashes and the complete raw transcriptions kept in local research storage. The comparison accepts only exact spellings of two or more Korean syllables. It requires both IQ and both article readers to agree within half a second, in at least two different ten-second blocks, with more matches than all six displaced clocks. Three mutually corroborated article spellings are required for a usable reference. [Matcher and lexical filters](lexical.py)

On the receiver MP3’s qualified clock, article 2–78 s corresponds to IQ 111.16–187.16 s, with 63.44 s of received native words. All four combinations of an IQ reader and an article reader returned zero same-time agreements. Both halves and the independently identified local 38–62 s article interval also had zero strict matches. The IQ’s two readers returned zero corroborated spellings over its entire 196.8 s. [Interval counts and coverage](overlap.json) · [Full stream seal](article-1.json) · [Full publisher receiver seal](article-2.json)

| Shared clock | Received IQ audio | Eligible IQ words, CTC / Vosk | Eligible article words, CTC / Vosk | Four-reader matches |
| --- | ---: | ---: | ---: | ---: |
| 111.16–149.16 s IQ | 26.28 s | 14 / 7 | 12 / 3 | 0 |
| 149.16–187.16 s IQ | 37.16 s | 45 / 15 | 25 / 17 | 0 |
| Local 147.16–171.16 s IQ | 22.00 s | 28 / 9 | 21 / 12 | 0 |

Both published MP3s decode to 3,530,880 samples at 44.1 kHz (80.0653 s). The 2–78 s comparison lies inside that decoded span. Neither the fixed-clock receiver recording nor its nine eight-second tiles provide a positive word reference for a speech-intelligibility claim. [Tile eligibility and displaced controls](tiles.md)

## Reproduce the measurements

From the repository root, use the pinned project recognizer models and locally held source files.

```sh
study=examples/receiver-control/programme-listening/original-auditions/article/readback
source_dir=work/dec02-spectrum/original-nov15-article
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/recognize_article.py" iq
python -B "$study/recognize_article.py" article-1 --source "$source_dir/stream.mp3" --sha256 0ffa880723b59caa49154f4c604416c481501ce89eb544b6d0d896a5f9f9dca4
python -B "$study/recognize_article.py" article-2 --source "$source_dir/receiver.mp3" --sha256 95c1bb39e60dfef082b43e578e30f340e561e4a2cd0ecee098b73b2db56523a9
python -B "$study/score.py" "$study/clock.json"
python -B "$study/tiles.py"
python -B "$study/overlap.py"
```
