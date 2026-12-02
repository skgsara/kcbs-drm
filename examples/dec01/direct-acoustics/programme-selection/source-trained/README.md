# Source-trained speech and music routing

On a new continuous 93.6-second transmission, the source-trained selector detected **all seven** speech/music changes within −0.50 to +0.66 s of their true positions. Its maximum future lookahead was 0.86 s. It chose the correct profile on **89.72%** of the speech interior and **88.79%** of the music interior. Both figures missed the registered 90% requirement. It made 44 extra changes, compared with 25 for the original mode vote. The source-trained selector also reduced speech quality on one of the two fixed on-air speech passages. These results leave automatic programme mixing outside the production receiver. [Registered criteria](evaluation-protocol.md) · [Scores, transitions and intervals](result.json)

## What changed on the new mix

The quartet, djembe, choir, piano and four Korean speech recordings were absent from the classifier and both specialist models. Each file contributed one excerpt to the uninterrupted stock EVS encode. Both independent filler IQ variants produced identical direct words and candidate PCM. The 4,680-word outputs from both transmissions and ten A1/real inputs were sealed together before opening the second programme’s decoding reference. [Sources and boundaries](controls-protocol.md) · [Frozen forecast hashes](forecasts.json) · [Independent RF replay](controls-replay.json)

| Source | Correct trained routing | Correct mode vote | Trained / dedicated quality |
| --- | ---: | ---: | ---: |
| String quartet | 90.35% | 100.00% | 12.463 / 12.069 dB |
| Seoul s15 | 92.75% | 92.75% | 0.354 / 0.365 eSTOI |
| Djembe | 96.41% | 87.44% | 12.796 / 13.316 dB |
| Seoul s35 | 87.40% | 69.74% | 0.308 / 0.332 eSTOI |
| Choir | 100.00% | 100.00% | 9.806 / 9.833 dB |
| Seoul s30 | 90.91% | 22.42% | 0.077 / 0.074 eSTOI |
| Solo piano | 65.10% | 64.90% | 12.663 / 14.350 dB |
| Seoul s20 | 89.43% | 70.94% | 0.343 / 0.355 eSTOI |

Routing accuracy uses the segment interior at least 0.5 seconds from every boundary. Whole-segment speech quality uses eSTOI, where higher is better. Music quality uses 50 Hz–8 kHz spectral distance, where lower is better. A specialist can lose on a given metric even when it matches the labelled content, as the solo piano example illustrates.

The trained selector improved equally weighted class accuracy by **10.30 percentage points** over the original mode vote. On speech words above −45 dBFS, the original vote scored 91.6% and the trained selector 90.4%. Choir routing was correct throughout the interior for both approaches. Solo piano accounted for 171 of the 240 wrongly routed music words.

Median eSTOI loss against the dedicated speech specialist was **0.01194**, beyond the 0.010 allowance. Relative to the earlier mode vote on this same new mix, the trained selector lost a median 0.00959 eSTOI on speech and added 0.202 dB of error on music. Classification improved across quiet and active time together, while the earlier vote preserved more speech quality in the scored segments. [Full per-source and loudness-stratified results](result.json)

## Separate controls

The fixed November 27 passage still used the music specialist, scoring 10.041 dB on both independent RFs. On the first November 28 speech interval, automatic and specialist outputs scored 0.2613 eSTOI. On the second they scored **0.1867** and **0.2073** respectively. The trained selector assigned 131 of 950 words to music there. The five-second reference shifts gave −0.0095 and −0.0112 eSTOI for the automatic mixture. The four A1 speech and three A1 music source-excluded comparisons stayed within their median quality limits. [A1 and broadcast scores](result.json)

## Model and reproduction

The model uses 282 input features from observed coding-mode families, mode changes, available pitch estimates, excitation energy, gain, and band-envelope levels and changes. Training gave equal weight to speech and music and to each source within its content class. A fixed logistic classifier used 16 speech and seven music recordings. Four of the seven music recordings had supplied the earlier development montage. Leave-one-whole-recording-out accuracy averaged 96.57% on the speech sources and 82.21% on music. The global model served both new independent transmissions. Each original A1 recording excluded its own fit when it reappeared in evaluation. [Classifier specification](classifier-protocol.md) · [Donor results](fit.json) · [Frozen research coefficients](models.npz)

Run from the repository root using the receiver science environment and the first study's pinned specialist caches. The defaults use the named work directories. Use separate output paths for repeated runs. The stock scoring stage checks the digest of the combined forecast seal before opening the new programme reference.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
study=examples/dec01/direct-acoustics/programme-selection/source-trained
work=work/dec02-spectrum/programme-selection/source-trained
python -B "$study/controls.py" fetch
python -B "$study/controls.py" prepare
python -B "$study/controls.py" forecast
python -B "$study/classifier_fit.py"
python -B "$study/evaluate.py" freeze
python -B "$study/controls.py" stock --combined-seal "$work/forecasts/seal.json" --combined-sha256 c58fc5ae9c7dacf6c91241db0aba02c1e76be8fac82edae795bae301d5b897b5
python -B "$study/evaluate.py" score
```
