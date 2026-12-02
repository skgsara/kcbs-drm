# Korean sound contrasts from authored broadcast IQ

The protected speech waveform identified the matching Korean speech sound in **55.4%** of choices when the immediately preceding and following sounds were fixed. Its eight-speaker bootstrap interval of **49.3–61.8%** includes the 50% chance rate. The clear stock waveform scored **62.6%**, below the registered 65% positive-control criterion. This test could not reliably locate the loss of phonetic information between the received fields and the synthesized waveform. [Registered comparison](protocol.md) · [Results for every choice](result.json)

Each of 241 queries came from one of eight held-out Seoul interview recordings independently transmitted through authored IQ. The two exemplars for a query came from one of 16 other voices. They share the immediate left and right sounds with the query. Exactly one matches its central sound. All three examples have different written and spoken word forms, and their durations are matched. The 136 distinct written query words have no fixed test vocabulary. A listener or receiver would still need to locate those speech boundaries in an unknown programme. [Source and RF receipts](sources.json) · [Phone and word selection](annotation-method.md)

| Input for held-out query | Speaker-balanced accuracy | 95% speaker bootstrap | Two-second wrong time |
| --- | ---: | ---: | ---: |
| Clear stock waveform | 62.6% | 56.2–68.8% | 48.6% |
| Exact first received octet | 59.8% | 53.9–66.6% | 47.1% |
| All 22 directly received octets and their physical features | 57.9% | 49.6–66.7% | 46.3% |
| Protected waveform | 55.4% | 49.3–61.8% | 49.4% |
| Prior released waveform | 54.9% | 47.0–62.6% | 48.6% |
| Duration only | 54.5% | 47.1–61.8% | — |

The waveform rows use clear stock exemplars for both alternatives. The 22-octet comparison scored 1.86 percentage points below first-octet identity alone (paired interval −5.11 to +1.04). On 65 choices with identical mode distances to both exemplars, the physical-feature comparison selected the matching phone on 46.2%. The first octet carries some sound-timing information under this test. The outcome depends on the fixed distance measure used for each representation and does not establish an upper bound on the information in the transmitted bytes.

In a secondary set of 49 comparisons we could use protected waveforms for the query and both exemplars. Its speaker-balanced accuracy was 70.4%, with a 48.4–85.4% interval. All three sounds occurred in the same held-out voice on just 11 other eligible queries across four speakers. Five queries had a securely identified surface coda for all three phones. These smaller pools leave considerable uncertainty. Every result here concerns annotated Korean interviews. An independent implementation reproduced all 964 primary stock, protected, mode and duration decisions and the 1,928 distances behind them. [Independent numerical check](independent-audit.json)

## Reproduction

Use the prepared Seoul source manifest, 16 registered recording-2 donor streams, eight held-out authored RF captures, stock EVS decoder and protected waveform model in the project workspace. The following commands assume an empty scratch feature directory and result file. Frozen input inventories are included beside the scripts. Source preparation verifies the eight stock decoder outputs and RF projections. Regenerating features requires space for 120,000 rows.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/korean-contrast-abx
work=work/dec02-spectrum/korean-contrast-abx
mkdir -p "$work"
/workspace/.venv/bin/python -B "$study/sources.py" --output "$work/source-replay.json"
cmp "$work/source-replay.json" "$study/sources.json"
/workspace/.venv/bin/python -B "$study/annotations.py" --output "$work/annotation-replay.json"
cmp "$work/annotation-replay.json" "$study/annotations.json"
/workspace/.venv/bin/python -B "$study/features.py"
/workspace/.venv/bin/python -B "$study/score.py"
cmp "$work/result.json" "$study/result.json"
```

The corpus is the Seoul Corpus of Spontaneous Korean Speech, released under CC BY-NC 2.0. [OpenSLR 113](https://openslr.org/113/) · [License](https://creativecommons.org/licenses/by-nc/2.0/)
