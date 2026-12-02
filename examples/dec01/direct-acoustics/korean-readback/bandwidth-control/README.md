# Forcing EVS superwideband on the same Korean read-speech transmission

Changing one decision in the **transmitter** raised median eSTOI on the calibrated IQ estimate from **−0.010 to 0.322**. All 24 utterances improved. The unprompted Korean recognizer matched **0 of 345 reference words** on that estimate and **96 of 345** on the complete stock decode. No utterance reached the roadmap’s 0.60 threshold. This isolates a large bandwidth-dependent failure in the existing speech estimator. The 16 kHz FLEURS originals contain no source frequencies above 8 kHz, and this authored test establishes no words in a broadcast. [Registration](protocol.md) · [Paired measurements](result.json) · [Original readback](../protocol.md)

| Playback | Adaptive bandwidth median eSTOI vs stock | Forced SWB median eSTOI vs stock | Forced vs same clean source | Adaptive → forced exact words | Forced Hangul character error |
|---|---:|---:|---:|---:|---:|
| Bundled original speech estimate | −0.0184 | 0.2903 | 0.2862 | 0 → 1 | 96.36% |
| Calibrated waveform-trained estimate | −0.0101 | 0.3217 | 0.3065 | 0 → 0 | 94.83% |
| Full EVS decoder, offline | — | — | 0.9117 | 87 → 96 | 44.21% |
| Identical normalized clean source, offline | — | — | — | 102 → 102 | 40.96% |

For the calibrated estimate, the median within-utterance eSTOI gain was +0.308, with a 95% paired bootstrap interval of +0.274 to +0.399. Against the identical clean reference the gain was +0.292 (+0.274 to +0.376). Forced scores against the stock decode ranged from 0.183 to 0.419. Full stock-decoded speech scored 0.9154 with adaptive bandwidth and 0.9117 with forced SWB against the same clean input. The bootstrap resamples 24 utterances from one continuous transmission. The data supply no cross-project speaker identities. [Levels, 24 utterances and acoustic controls](audio.json)

The calibrated recognition changed from four hypothesized words on two utterances to 306 across all 24. None of the 345 reference words matched in order. Pairing with the following utterance instead yielded one exact word. One correctly paired utterance contained a common three-syllable run. The original estimate gave one exact word with the correct pairing and one after rotation. The secondary check compared all 23 wrong cyclic shifts. Sixteen gave at least the original estimate’s one exact word, and all gave at least the calibrated estimate’s zero. Correct pairing did have fewer syllable edits for the calibrated estimate (991) than any shift (1,008–1,078). The correct pairing also matches the original utterance durations, which can reduce the edit count even when the words differ. Both full-decoder and clean controls made more exact word matches at the correct pairing than at every shift. [Primary lexical counts](lexical.json) · [Secondary registration](rotation-control.md) · [All cyclic comparisons](rotation.json)

## What changed in transmission

Both encoders used the same 20,044,800 input bytes and identical 32 kHz, normal-delay, continuous 13.2 kb/s encoding, with a superwideband ceiling. Compilation of all 257 public encoder translation units with GCC 14.2 reproduced the earlier encoder binary and all 8,331,120 bytes of its G.192 output. In a separate copy of the source, one assignment set the detected input bandwidth to SWB immediately before the original maximum-bandwidth clamp. The stock decoder binary remained intact. The two transmissions used 15,660 words covering 313.2 seconds, including 294.0 seconds inside utterance boundaries. Two independently filled forced-SWB IQs each reproduced all 3,132 CRC-accepted packets and all 344,520 directly observable octets. Both produced identical IQ-derived WAVs for each estimator. The frozen receiver inputs contained only the original 22 observed octets per word. A separate build, modulation and reception replay reproduced 23 artifacts byte for byte, including both IQ recordings, full encoder streams and native projections. [One-line patch](encoder_patch.diff) · [Archive, build, source, stream and RF receipts](transmitter.json) · [Second fresh build and RF replay](transmitter-replay.json)

| Signalled category or distribution | Adaptive FLEURS | Forced FLEURS | November 28 KCBS 6140 kHz |
|---|---:|---:|---:|
| SWB words / complete words | 127 / 15,660 | 15,660 / 15,660 | 14,840 / 14,840 |
| Six-bit mode total variation from November 28 | 0.993 | 0.236 | 0.000 |

The bandwidth labels use the public 13.2 kb/s five-bit signalling table, read from the archived encoder sources. The six-bit census retains one more coding decision. Forced FLEURS used 3,384 words in family 0xF8 versus 877 in the slightly shorter broadcast, and 1,628 in 0x74 versus 3,326. The existing speech carrier could use its directly received pulse modes on 59 words of adaptive FLEURS and 9,446 of forced FLEURS. The encoder intervention changes many transmitted parameters together, so the pulse count cannot isolate which caused the score increase. No November 28 audio or text participated in this test. [Direct mode counts, table and reception fingerprints](modes.json) · [November 28 reception](../../simulcast-validation/waveform-objective/protocol.md)

The calibrated model used the same fixed gain in both cases. Median delivered RMS relative to each stock decode changed from −22.24 dB to +5.34 dB. On the full forced programme 0.689% of its raw samples exceeded full scale. Eight of the 24 utterances individually exceeded 1%, with a maximum of 2.02%. Reference-dependent gain adjustment was excluded. [Absolute levels and clipping](audio.json)

## Reproduce

Start from the completed original Korean readback and its pinned Korean Vosk model. The original work directory supplies the enrolled input PCM, unchanged clean WAV, first transmission, metadata and seals. The project also supplies the finite Dream transmitter/receiver and independent unmodified EVS decoder. The transmitter compares its official source archive with the existing reference tree. The published score files are immutable, so this example writes the replay into a new sibling directory. Run from the repository root with the project Python. [Original readback](../README.md) · [Korean recognizer setup](../../open-korean-recognition/README.md) · [Encoder source archive](https://www.etsi.org/deliver/etsi_ts/126400_126499/126443/19.00.00_60/ts_126443v190000p0.zip)

```sh
study=examples/dec01/direct-acoustics/korean-readback/bandwidth-control
trial=work/dec02-spectrum/korean-readback/bandwidth-replay
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/transmitter.py" --work "$trial" --fetch-archive
python -B "$study/audio_render.py" prior --work "$trial"
python -B "$study/audio_render.py" predict --work "$trial"
python -B "$study/audio_render.py" controls --work "$trial"
python -B "$study/modes.py" --work "$trial" --output "$trial/modes.json"
python -B "$study/readback_asr.py" recognize --work "$trial"
python -B "$study/readback_asr.py" score --work "$trial" --output "$trial/lexical.json"
python -B "$study/audio_evaluate.py" --work "$trial" --output "$trial/audio.json"
python -B "$study/rotation_control.py" --work "$trial" --primary "$trial/lexical.json" --output "$trial/rotation.json"
python -B "$study/compare.py" --work "$trial" --receipts "$trial" --output "$trial/result.json"
cmp "$trial/result.json" "$study/result.json"
cmp "$trial/rotation.json" "$study/rotation.json"
```
