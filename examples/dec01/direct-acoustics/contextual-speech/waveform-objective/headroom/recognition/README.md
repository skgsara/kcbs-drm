# Unprompted Korean recognition after the headroom replication

The protected equalizer recovered **two exact reference words in two separate KSS readings**. The unprotected filter recovered one and the released receiver recovered zero. The protected result also had fewer syllable edits than both comparators. Every one of the 31 wrong cyclic transcript assignments matched at most one word and made at least 501 edits. KSS contains one narrator. [Acoustic trigger](gate.json) · [Registration](protocol.md) · [Authored counts and all rotations](authored-result.json)

| Input and arm | Exact ordered words | Syllable edits | Utterances with ≥3 consecutive matching syllables |
|---|---:|---:|---:|
| KSS, released IQ estimate | 0 / 181 | 477 / 501 | 2 / 32 |
| KSS, previous unprotected FIR | 1 / 181 | 473 / 501 | 2 / 32 |
| KSS, protected candidate | **2 / 181** | **472 / 501** | 3 / 32 |
| Forced-SWB FLEURS, released IQ estimate | 0 / 345 | 991 / 1,045 | 1 / 24 |
| Forced-SWB FLEURS, unprotected FIR | 0 / 345 | 985 / 1,045 | 1 / 24 |
| Forced-SWB FLEURS, protected candidate | 0 / 345 | 987 / 1,045 | 1 / 24 |

Clean and complete-stock controls recovered 55/181 words apiece on KSS. On FLEURS they recovered 102/345 and 96/345. Candidate FLEURS spellings beat the wrong assignments on edit count; their exact word count of zero missed the registration. The 167 Common Voice training clips of the companion broadband study were the separate, held-out acoustic replication of this headroom model. Their publisher reference words were unavailable locally for a lexical test.

On the packaged November 28 DRM receiver's two original matched 19-second intervals, the protected output agreed automatically on **one of 37** and **one of 32** AM words. Each interval still matched one after rotating the DRM hypotheses by 9.5 seconds. The published receiver matched zero in both intervals; the unprotected filter matched one and zero. The registered test establishes no verified broadcast word. The AM recognized strings are independent machine references. [Broadcast counts and controls](broadcast-result.json)

Each receiver arm was recognized in a fresh process before any target was opened. The KSS/FLEURS listening conditions were entire continuous tracks with no utterance boundary hints; on radio the two passage boundaries were fixed by independent receiver timing. Two private token files were closed in one joint seal before any scorer read KSS, FLEURS or AM words. Public receipts preserve hashes, all cyclic or displaced counts and source/candidate controls. [Joint seal](combined-seal.json) · [Coordinator](run.py)

Run from repository root after reproducing the full 19-source acoustic and forecast receipts, the pinned Korean Vosk model/bindings and earlier benchmark references. Use a new scratch output directory. The coordinator independently checks the physical/duration guard and recomputes the registered acoustic trigger before loading the recognizer.

```sh
s=examples/dec01/direct-acoustics/contextual-speech/waveform-objective/headroom/recognition
w=work/dec02-spectrum/contextual-speech/waveform-objective/headroom
export PYTHONPATH=work/dec02-spectrum/open-speech/python OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$s/run.py" run --out "$w/recognition-replay"
```
