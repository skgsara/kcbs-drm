# Which vowel information survives the IQ path in a controlled transmission?

The received octets identified **128 of 192 isolated vowel sounds (66.7%)** in a six-way test. The four artificial voice configurations were excluded from training. The same classifier scored 20.3% when the payloads were shuffled within each mode and voice. The mode byte alone scored 21.9%. A classifier given the clean stock decoder spectrum scored 91.7%. Chance was 16.7%. [Protocol](protocol.md) · [All scores, confusion matrices and hashes](result.json)

| Held-out voice fundamental | Directly received | Shuffled payload | Mode alone | Clean spectrum |
| --- | ---: | ---: | ---: | ---: |
| 100 Hz | 43.8% | 22.9% | 29.2% | 87.5% |
| 145 Hz | 75.0% | 25.0% | 18.8% | 97.9% |
| 182 Hz | 79.2% | 22.9% | 18.8% | 95.8% |
| 230 Hz | 68.8% | 10.4% | 20.8% | 85.4% |

The generator independently varied resonance frequencies, pitch and level between repetitions. The two lowest resonances were estimated with mean absolute errors of **85 Hz and 233 Hz** from the direct data. The templates centered at 750/1200 Hz and 610/1400 Hz were frequently confused. Every method used the same known timing, with ten central 20 ms frames per sound. The test measures discrimination among six steady-state resonator settings. Natural speech also contains transitions and much shorter vowels. [Confusion matrix](confusion.png) · [Natural speech comparison](../vowel-natural/README.md)

## RF evidence

The receiver took only the generated stereo IQ and required the file-only test service ID EF0201. Each test word used the measured public packet positions with independent filler in the eleven unavailable octets. All **126,720** expected direct octets matched across **5,760** EVS frames. Inverting every one of the 63,360 filler octets, recomputing the packet checksums and transmitting again produced a different IQ file and the identical projection in every test slot. The regression uses this projection as its only test signal. The sender supplies the score labels and scoring intervals. [Filler control](filler-control.json)

## Reproduction

Run from the repository root after building the stock EVS encoder/decoder and a Dream console build with finite-file input and signalling. Substitute the directory containing the compiled Dream Makefile in the first command. Use fresh output directories.

```sh
d=examples/dec01/direct-acoustics/vowel-rf
w=work/vowel-rf
python -B examples/receiver-control/transmitter/build.py --dream-build work/dream-clear-control --out work/vowel-modulator
python -B "$d/generate.py" "$w" --modulator work/vowel-modulator/msc_to_iq
python -B "$d/receive.py" "$w/challenge.wav" "$w/rx"
OPENBLAS_NUM_THREADS=1 python -B "$d/evaluate.py" "$w" "$w/rx" "$w/result.json"
python -B "$d/check_filler.py" "$w" work/vowel-filler-control --modulator work/vowel-modulator/msc_to_iq
```

The report includes the build-specific modulator digest. Running the scorer again on the same inputs reproduces the full report. The generated IQ, training waveforms and full stock bitstreams stay in the work directory.
