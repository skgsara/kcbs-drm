# How EVS bandwidth changes Korean speech recovery

The two packaged IQ-only speech estimates each recovered **zero of 345 reference words** on 24 previously unused FLEURS Korean readings. The unprompted recognizer recovered 102 words from the clean original and 87 from the complete EVS decode. The encoder selected wideband for 15,533 of the 15,660 frames. Forcing the same encoder to use the superwideband profile observed in KCBS raised median eSTOI from −0.010 to **0.322** for the calibrated estimate. It still yielded zero exact words, and none of the 24 passages reached 0.60 eSTOI. [Acoustic measurements](acoustics.json) · [Blind recognition](lexical.json) · [Matched bandwidth intervention](bandwidth-control/README.md)

| Original adaptive encoder | Median eSTOI against stock | Correct ordered words out of 345 | Character error rate |
| --- | ---: | ---: | ---: |
| Clean input | 0.926 | 102 | 40.96% |
| Complete stock EVS decode | 1 by definition | 87 | 45.07% |
| Earlier estimated speech | −0.018 | 0 | 100.00% |
| Calibrated waveform estimate | −0.010 | 0 | 99.81% |

The 24 readings contain 294 seconds of speech and 1,045 normalized Korean characters. Twelve recordings carried each source sex label. The dataset supplies no unique speaker identities. Selection excluded all 121 earlier training recordings and their prompts before inspecting the selected text. Stronger timing alone did not deliver words. Correct and rotated transcripts both gave the calibrated estimate 99.81% character error, with no matching run of three syllables. [Selection and scoring protocol](protocol.md) · [FLEURS](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/ko_kr)

The single 313.2-second programme used stock EVS at 13.2 kb/s. Its 16 kHz source recordings were resampled to 32 kHz. The stock encoder’s `-max_band SWB` option sets a ceiling and permits automatic bandwidth selection. Dream recovered all 3,132 native packets, including their CRCs, and the 344,520 directly carried speech octets. The receiver rendered both speech profiles independently of the complete EVS stream. A second build of the authored fixture reproduced the original sender manifest and IQ byte for byte. [Receiver and waveform fingerprints](rf.json) · [Header classification across broadcast and authored IQ](mode-survey/README.md)

## Reproduce

Use the pinned FLEURS archive, metadata and the project’s stock codec and file-only Dream transmitter. The default workspace expects the source archive at `work/dec01-iq/speech-generalization/fleurs/ko-dev.tar.gz`. Place the published `dev.tsv` in a fresh output directory. Use the Python environment from the receiver tests with `soundfile`, `pystoi` and the project’s Korean Vosk model.

```sh
study=examples/dec01/direct-acoustics/korean-readback
out=work/korean-readback-repeat
mkdir -p "$out"
curl -fL https://huggingface.co/datasets/google/fleurs/resolve/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/ko_kr/dev.tsv -o "$out/dev.tsv"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/transmission.py" --work "$out"
python -B "$study/receive.py" --work "$out"
python -B "$study/acoustics.py" --work "$out" --output "$out/acoustics.json"
python -B "$study/lexical.py" recognize "$out" "$out/tokens.json"
python -B "$study/lexical.py" score "$out" "$out/tokens.json" --output "$out/lexical.json"
```
