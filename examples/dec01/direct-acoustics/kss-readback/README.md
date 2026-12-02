# Korean read speech with the bandwidth observed on KCBS

The calibrated estimate reached **0.397 median eSTOI** on 32 readings by one professional Korean speaker. It improved on 28 of the 32 readings against the earlier estimate, which scored 0.380. The unprompted Korean recognizer found **zero exact reference words out of 181** in the calibrated output, one in the earlier estimate and 55 in both the clean and complete EVS controls. No delivered estimate reached 0.60 eSTOI. [Acoustic and lexical scores](scoring.md)

The source is Kyubyong Park’s Korean Single Speaker Speech Dataset (KSS), distributed by Bingsu under CC BY-NC-SA 4.0. A preregistered row sequence in the first published Parquet shard selected 32 original 44.1 kHz WAVs before their text or scores were read. The 31 mono files and one stereo file were averaged across channels before resampling. This independent speaker was absent from all packaged-model training. The new programme ran for 151.2 seconds, with 125.312 seconds of original readings. All 7,560 stock EVS frames signalled SWB. The receiver checked 1,512 native data packets including their CRCs, and reproduced all 166,320 directly carried octets from one authored IQ. The six natural broadcast recordings also signalled SWB in every directly readable header. [Fixture and waveform fingerprints](rf.json) · [Bandwidth survey](../korean-readback/mode-survey/README.md) · [KSS source shard](https://huggingface.co/datasets/Bingsu/KSS_Dataset/tree/48fdfd7ab1dbc1a62e4e8a8b9f4c360259d51d3c)

The dataset’s embedded WAVs omit filenames. Each selected source is identified by the immutable shard SHA-256, its zero-based row number and its original audio SHA-256. An independent transmission with these row identifiers reproduced the first waveform, packet stream, visible projection, all four WAVs and every timed ASR output byte for byte. [Registration](protocol.md) · [Source channel handling](channels.md)

## Reproduce

Use the stock EVS and Dream tools from the authored speech fixture, install PyArrow 22.0.0 in the research Python environment, and download the pinned original shard to a fresh work directory. The RF and receiver commands read audio only. Reference export reads a separate table column after the receiver outputs are sealed. The complete scoring commands are in the [scorer notes](scoring.md).

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/kss-readback
out=work/kss-readback-repeat
mkdir -p "$out"
curl -fL https://huggingface.co/datasets/Bingsu/KSS_Dataset/resolve/48fdfd7ab1dbc1a62e4e8a8b9f4c360259d51d3c/data/train-00000-of-00007.parquet -o "$out/original.parquet"
python -B "$study/run.py" transmit --work "$out"
python -B "$study/run.py" receive --work "$out"
python -B "$study/run.py" references --work "$out"
```
