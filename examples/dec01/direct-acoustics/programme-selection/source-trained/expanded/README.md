# Selecting speech or music from the received codec words

On a new 96-second programme, the selector assigned all 2,200 music-interior words and 1,974 of 2,200 speech-interior words to the corresponding playback. It found six of seven changes within one second. Its three extra sustained switches included an early change from speech to music, 3.54 seconds before the start of the hip-hop excerpt. The actual November 28 broadcast exposed a larger failure. On two independently timed speech intervals the selector sent most words to the music playback, lowering eSTOI from **0.3033 to 0.1764** and **0.2578 to 0.1867**. The public listener continues to deliver its dedicated speech and music files. [Mixed-programme results](fresh-scores.json) · [Broadcast and A1 comparisons](transfer-scores.json) · [Decision and independently replayed counts](verification.json)

| Selector on fresh programme | Speech interior | Music interior | Changes within 1 s | Extra sustained changes | Median speech eSTOI loss | Median music LSD increase |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Expanded 112-artist, 16-speaker training | 89.73% | 100.00% | 6/7 | 3 | 0.0154 | 0.000 dB |
| Earlier source-trained selector | 73.18% | 95.45% | 7/7 | 32 | 0.0139 | 0.722 dB |
| Earlier 41-word codec-mode vote | 60.50% | 96.14% | 7/7 | 27 | 0.0134 | 0.048 dB |

The 90% per-class interior requirement counts silent passages. Restricting the calculation to reference-active interiors above −45 dBFS raised the proposed selector’s speech accuracy to 96.32%. Over complete untrimmed segments it routed 2,398/2,400 music words and 2,063/2,400 speech words correctly. Median paired gain over the mode vote was −0.0012 eSTOI for speech and 0.031 dB for music. The gain and the 0.010 eSTOI speech-loss requirements both failed. Transition timing uses five consecutive predictions in the new class and counts each unmatched sustained switch, including a return after a false change. The receipt also lists maximal wrong-class runs away from the true transition neighborhoods. [Registered evaluation](evaluate-protocol.md) · [All segment metrics and delays](fresh-scores.json)

## Broadcast and previous held-out sources

| Known material | Received interval | Expanded correct route | Dedicated specialist | Expanded routed audio |
| --- | ---: | ---: | ---: | ---: |
| Nov 27 3205 kHz, *My Happy Country* | 600/600 words | 100.00% music | 8.928 dB | 8.928 dB |
| Nov 27 6140 kHz, same historical excerpt | 600/600 words | 100.00% music | 8.928 dB | 8.928 dB |
| Nov 19 6140 kHz, *Mother’s Voice*, first 110 s | 5,054/5,500 words | 100.00% music | — | — |
| Nov 28 6140 kHz speech, 57–76 s | 950/950 words | 34.21% speech | 0.3033 eSTOI | 0.1764 eSTOI |
| Nov 28 6140 kHz speech, 95–114 s | 950/950 words | 27.79% speech | 0.2578 eSTOI | 0.1867 eSTOI |

The two November 27 radio inputs have 1,320 and 1,340 contiguous received words. Each classifier and renderer used its own complete recovered interval before the 600-word assessment. The November 28 estimates used all 14,840 words. Their signed specialist WAVs matched the separate clean standalone receiver. The November 19 study resets the classifier at every real RF gap and scores only the 5,054 received words on the previously identified 110-second timeline. On the seven original A1 folds we reused each recording’s genuine source-excluded specialist and excluded that recording from the earlier classifier. Median speech loss was **0.0487 eSTOI** over four sources. Median music loss was **0.000 dB** over three sources. [Sealed native clocks and model provenance](transfer-forecasts.json) · [Every signed arm, paired loss and shifted-AM score](transfer-scores.json) · [November 28 standalone](../../../voiced-pitch/broadcast-prosody/clean.json)

## Training and independent transmissions

A histogram gradient-boosted classifier used the established 282 directly observed features, including codec families, partial spectral envelopes, pitch and gain controls at radii of 10 and 40 words. Four held-out source folds gave mean per-source accuracies of 99.12% for music and 91.84% for speech. Eighteen switching rules were compared on the two older authored programmes. The selected rule needs eight consecutive words above a 0.70 opposite-class threshold on the smoothed probabilities and waits at least 25 words for another change. The five-word crossfade and sample interpolation bring the maximum future input requirement to 43 native words, or 0.86 seconds. [Training and source registration](protocol.md) · [All folds and development candidates](fit.json) · [Numeric model](model.npz)

Four other FMA artists and four other Seoul speakers supplied the eight excerpts. One stock 13.2 kb/s EVS encode spans the full 96 seconds. Two file-only transmitters carried the same 22 direct octets with independent filler. Each IQ recording contained 5,644,800 stereo sample pairs. Each reception recovered 960 valid programme packets and reproduced all 105,600 expected direct octets. All 3,072,000 signed output samples matched between the two selected waveforms, as did both dedicated waveforms, both older controls and all routing weights. The stock EVS decode entered the scorer after both fresh forecasts and all transfer forecasts were sealed. [Sender and source identities](transmission.json) · [Forecast seal](forecasts.json) · [Raw IQ and transport audit](two-rf-audit.json)

The file-only transmitter signals the existing research service EF0201. Its receiver calls the ordinary finite-input Dream demodulator, MSC assembler and direct-slot projector through the EF0201 front end. It discards the documented lead/trailer fixture counters, then runs the normal protected pitch-synchronous speech and corrected 10 ms music synthesis stages. This differs from the registered wording “ordinary listening receiver” at the service identification and fixture-counter steps. The authentic broadcast measurements use the normal KCBS A00002 path. [Fixture front end](../../../vowel-rf/receive.py) · [Specialist stage invocation](forecast.py)

## Reproduce

Use the named stock EVS tools, finite-input Dream receiver, FMA and Seoul source registries, two prior authored montages and earlier A1 and authentic reception receipts. The commands assume a fresh expanded study work directory and writable study receipts. Use the project’s scientific Python with the production Korean acoustic ONNX graph installed.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/programme-selection/source-trained/expanded
work=work/dec02-spectrum/programme-selection/source-trained/expanded
python -B "$study/author.py"
python -B "$study/fit.py"
for take in a b; do
  python -B examples/dec01/direct-acoustics/vowel-rf/receive.py "$work/authored/$take/challenge.wav" "$work/authored/$take/rx"
  python -B "$study/forecast.py" "$take"
done
python -B "$study/forecast.py" seal
python -B "$study/transfer.py"
python -B "$study/score_fresh.py"
python -B "$study/score_transfer.py"
python -B "$study/verify.py"
```
