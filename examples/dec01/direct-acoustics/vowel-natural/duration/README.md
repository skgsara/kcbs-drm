# Pooling interior observations on natural vowels

The two classifiers use the same vowel tokens, training speakers and sentence split. One uses a single central word and the other averages every 20 ms word with 10 ms clearance inside both boundaries. At least three words must fit. The shuffle preserves each token’s length and exact sequence of first octets. All six vowels contribute equally within each held-out speaker. [Predeclared protocol](protocol.md) · [Parent single-centre experiment and corpus](../README.md)

Pooling increased direct-field vowel accuracy on **all six held-out speakers**. Median speaker accuracy rose from 22.00% with the centre word to 29.86% after pooling. The median of the six paired gains was **6.52 percentage points**, above the registered 5-point exploratory threshold. The pooled first-octet-only model itself reached 27.77%. Across the six speakers the pooled direct model beat its strongest paired control by a median **1.83 points**, below the 10-point threshold. The pooled clean-spectrum reference reached 56.61%, clearing its 55% threshold. [Full scores, confusion matrices and receipt](result.json)

| Speaker | Vowels | Direct | Mode only | Octet 0 only | Within-octet shuffle | Clean spectrum |
|---|---:|---:|---:|---:|---:|---:|
| MBMPS | 579 | 22.3 → 31.2 | 21.2 → 23.3 | 25.3 → 29.3 | 18.6 → 21.3 | 56.6 → 58.3 |
| NCC | 530 | 19.3 → 30.1 | 21.3 → 20.8 | 17.7 → 21.0 | 18.3 → 19.7 | 50.3 → 50.5 |
| SVBI | 344 | 25.5 → 31.9 | 22.8 → 22.2 | 23.5 → 24.3 | 18.6 → 21.3 | 59.4 → 57.3 |
| THV | 480 | 23.6 → 29.6 | 19.3 → 21.5 | 23.2 → 27.8 | 17.8 → 21.1 | 51.3 → 50.7 |
| YBAA | 398 | 21.7 → 27.9 | 22.6 → 21.5 | 21.4 → 27.7 | 17.0 → 19.7 | 54.7 → 56.0 |
| YDCK | 539 | 21.5 → 28.1 | 22.0 → 20.5 | 23.6 → 29.4 | 17.7 → 20.2 | 58.7 → 60.8 |
| **Median** | | **22.00 → 29.86** | **21.64 → 21.49** | **23.35 → 27.77** | **18.05 → 20.62** | **55.62 → 56.61** |

Each cell gives balanced accuracy in percent for the centre word and pooled words, respectively. The matched population contains 2,870 of the original 3,585 tokens (80.1%), in 853 utterances. There were 14,903 qualifying words. The median token supplied four words, the middle 50% supplied three to six, and 205 supplied at least ten. All 2,870 centre words exactly matched the parent experiment. The largest difference in their clean spectral features was 1.8 × 10⁻¹⁵. Each speaker’s pooled shuffle moved over 99% of observations into a different token.

The earlier isolated synthetic configurations held one vowel steady across ten observations. Here longer natural vowels make averaging helpful. Most provide fewer than ten interior observations. These data measure six-class identification in already segmented English vowels.

Run the parent experiment first to prepare a verified centre-word cache. The duration experiment checks each new centre word and spectrum against that cache. Use the same packages, stock encoder and pinned L2-ARCTIC validation audio. Run from the repository root.

```sh
data=work/dec01-iq/vowel-natural
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python examples/dec01/direct-acoustics/vowel-natural/duration/evaluate_duration.py "$data/validation.parquet" "$data/duration.npz" "$data/duration-repeat.json" --centre-cache "$data/tokens.npz"
```
