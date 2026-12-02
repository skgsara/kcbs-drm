# Natural vowels in the 22 directly observed EVS octets

Six L2-ARCTIC speakers read English sentences. Human-timed vowel centres provide the observation times. Each fit withholds a speaker and the test sentence prompts, including identical normalized transcripts. The clean reference sees intact source audio. Every received-data comparison uses a single 20 ms word at each centre. [Protocol](protocol.md) · [Evaluation script](evaluate.py)

Across 3,585 vowel tokens from 886 utterances, the full direct-field classifier identified **22.78%** of vowels on the median held-out speaker, compared with **22.68%** for the first received octet alone, **20.09%** for the signalled codec mode and **17.95%** after shuffling within exact first-octet values. Chance was 16.67%. The intact source-spectrum reference reached **54.20%**, slightly below its predeclared 55% threshold. [Machine-readable results, confusion matrices and fold sizes](result.json)

| Held-out speaker | Vowel tokens | 22 direct octets | Mode only | Octet 0 only | Within-octet shuffle | Clean spectrum |
|---|---:|---:|---:|---:|---:|---:|
| MBMPS | 667 | 25.24% | 20.76% | 22.91% | 18.36% | 57.76% |
| NCC | 648 | 20.20% | 19.04% | 17.69% | 17.90% | 49.64% |
| SVBI | 484 | 25.03% | 20.93% | 26.25% | 17.32% | 56.64% |
| THV | 587 | 24.43% | 19.19% | 20.63% | 19.04% | 50.42% |
| YBAA | 542 | 19.86% | 20.40% | 22.45% | 17.22% | 51.76% |
| YDCK | 657 | 21.13% | 19.78% | 23.94% | 17.99% | 60.31% |

The full classifier beat the strongest matching control on three of six speakers. Its median paired difference was −0.035 percentage points, below the registered 10-point threshold. Shuffling moved 3,548 of 3,585 tokens (98.97%). Of those 3,585 tokens, the stock encoder signalled superwideband on 2,745. On this subset the median scores were 24.28% from all direct fields, 24.48% from octet 0 and 54.26% from the clean spectrum. A reliable gain from the remaining octets was not demonstrated with this model. Known vowel locations, six preselected labels, and English read speech limit what these scores establish about recovering words or audio from KCBS IQ.

The matched duration experiment measures the effect of averaging several complete EVS words within the longer natural vowels. [Duration comparison](duration/README.md)

## Reproduce

Use Python with NumPy, SciPy, scikit-learn, SoundFile and PyArrow (tested with PyArrow 21.0.0). The encoder is the repository’s stock 3GPP build at `work/evs_gcc_independent/EVS_cod`. The script checks both the data and encoder hashes before encoding. Run from the repository root.

```sh
data=work/dec01-iq/vowel-natural
mkdir -p "$data"
curl -fLsS 'https://huggingface.co/datasets/chikingsley/l2-arctic-manual-v5.0-16k/resolve/b7261545bc4e4a02910e9c85c659eb866e00db7a/data/validation-00000-of-00001.parquet?download=true' -o "$data/validation.parquet"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python examples/dec01/direct-acoustics/vowel-natural/evaluate.py "$data/validation.parquet" "$data/tokens.npz" "$data/repeat.json"
```

The 16 kHz audio and interval annotations come from the scripted validation split of the manual L2-ARCTIC v5.0 derivative, distributed under CC BY-NC 4.0. The original corpus authors are Guanlong Zhao, Sinem Sonsaat, Alif Silpachai, Ivana Lucic, Evgeny Chukharev-Hudilainen, John Levis and Ricardo Gutierrez-Osuna. The evaluation resamples the audio and selects annotated vowel centres. [Dataset card and attribution](https://huggingface.co/datasets/chikingsley/l2-arctic-manual-v5.0-16k/tree/b7261545bc4e4a02910e9c85c659eb866e00db7a) · [Corpus paper](https://doi.org/10.21437/Interspeech.2018-1110)
