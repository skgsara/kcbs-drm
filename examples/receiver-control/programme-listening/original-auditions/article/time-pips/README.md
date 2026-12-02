# Clock pips on the original November 15 IQ

A search of the entire IQ-derived timeline selected a four-event sequence beginning at **121.90 s**. Its strongest frequency pair was **525/1050 Hz**, with a score of 0.082 against the registered threshold of 0.12. The signed music WAV selected a different time and frequency and also fell below its threshold. The carried octets supplied evidence for the event timing. Their ability to resolve the tone frequencies failed the stock controls. [IQ-only search sealed before the MP3 measurements](iq-only.json) · [Procedure and cutoffs](protocol.md)

| Independently drawn stock controls | Correct time among 16 positives | Base within 40 Hz | Accepted at correct time and frequency | False calls among 16 wrong controls |
| --- | ---: | ---: | ---: | ---: |
| Carried octets, floating-point EVS | 16 | 8 | 1 | 0 |
| Carried octets, fixed-point EVS | 16 | 7 | 2 | 0 |
| Released music WAV, floating-point EVS | 6 | 1 | 0 | 1 |
| Released music WAV, fixed-point EVS | 8 | 1 | 0 | 1 |
| Authored PCM before either encoder | 16 | 16 | 16 | 0 |

The two encoders received the same 16 positive sequences, including independent base frequencies across 300–1075 Hz, starting phases, amplitudes, backgrounds and onset positions. Each sequence had three 0.2-second pips at one-second spacing followed by a two-second pip at twice their frequency. The wrong controls changed the spacing, retained the base frequency on the long event or contained only noise. The required pass rate was 13/16. The field detector used 720 separate training tones spread over 250–2250 Hz, 80 background examples, and five-word summaries of the 176 carried bits and their changes. The 2016 and 2010 domestic-aircheck projections selected the correct time to 0.11 and 0.06 s respectively. They estimated 575 and 475 Hz against the measured 550 Hz and both calls were below threshold. The earlier aircheck PCM and the new source PCM controls resolved both frequency and cadence. [Independent trials and aircheck results](calibration.json) · [Stock forward encoder, field estimator and WAV scan](scan.py)

The November detector scanned 4,910 eligible start times on the 196.8-second receiver timeline. There were six received 20 ms observations in the central portion of each short pip, all TCX20 mode FE. The 96 long-pip observations comprised 95 FE and one FF. Two had an LTP pitch field enabled under both overlap layouts. The strongest frequency bands when scored individually were **525, 550, 525 and 1100 Hz**. The released music estimate favored 250 Hz in every window, and none of its 114 corresponding central frames had a largest spectral peak within 25 Hz of the proposed 525/1050 Hz pair.

The publisher’s stream contains a single resolved four-pip sequence. Its spectrum measured **550.74, 550.18, 550.18 and 1101.08 Hz**, starting at file seconds 12.68, 13.68, 14.68 and 15.68. The last line remained resolved for 2.38 s. The receiver-labeled MP3 supplied seven short lines elsewhere and zero qualifying four-pip sequences. Applying the separately measured receiver-to-IQ offset of +109.16 s to the *stream* would place the first pip at native 121.84 s, 0.06 s from the blind IQ choice. That mapping assumes that the two MP3s also share a clock during the pips. Frequency and timing validation were insufficient to warrant synthesizing tones into the release. [All frequencies, timelines and mapped observations](reference.json) · [Published recordings](https://mediumwave.info/2026/11/15/north-korea-12/) · [Independent receiver-to-IQ clock](../native-clock/results.json)

From the repository root, use the public stock EVS float and fixed encoders, the verified 3205 kHz projection and music WAV, the prior two encoded aircheck prefixes, the independently measured receiver clock and the two hashed MP3s.

```sh
d=examples/receiver-control/programme-listening/original-auditions/article/time-pips
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/scan.py"
python -B "$d/reference.py"
```

The first command seals the IQ-only scan and saves its complete per-word frequency scores under `work/dec02-spectrum/original-nov15-article/time-pips`. The second measures the references. [Aircheck and encoder provenance](../../../../../dec01/direct-acoustics/march-signon/hour-pips/direct/README.md) · [Spectral comparison code](reference.py)
