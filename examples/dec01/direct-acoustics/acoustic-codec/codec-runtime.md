# EnCodec runtime and training-speaker checks

The receiver experiment uses Meta's public mono 24 kHz EnCodec checkpoint at revision `c1dbe2ae3f1de713481a3b3e7c47f357092ee040`. Its official Git LFS object is 93,119,608 bytes and has SHA-256 `37a7cb100f71a29e6c1d815aca8666a1d7ea8885ebe44c306c751a5103559d57`. The model's JSON configuration has SHA-256 `cd7da7da3b3b34daee262e213e3daa24dc01b4fdc3aadd38ed760f0d6f955871`. The runtime checks both hashes and requires the frozen CPU model to load every weight. The upstream repository identifies its source license as MIT. The pinned Hugging Face model card supplies no separate license designation for the checkpoint. The setup fetches it directly from the publisher into ignored research storage. [Model and files](https://huggingface.co/facebook/encodec_24khz/tree/c1dbe2ae3f1de713481a3b3e7c47f357092ee040) · [Upstream license](https://github.com/facebookresearch/encodec/blob/0e2d0aed29362c8e8f52494baf3e6f99056b214f/LICENSE) · [License statement](https://github.com/facebookresearch/encodec/blob/0e2d0aed29362c8e8f52494baf3e6f99056b214f/README.md#license)

From the repository root, the following commands use the project's Python 3.12 environment with NumPy, SciPy, SoundFile, and pystoi already installed. The first command fetches the frozen public checkpoint, Transformers 4.48.3 and PyTorch 2.5.1+cpu with the versions listed in the script. A cache with all expected artifacts needs no network. Ordinary inference runs offline and outside the setup script.

```bash
/workspace/.venv/bin/python -B examples/dec01/direct-acoustics/acoustic-codec/codec_setup.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 /workspace/.venv/bin/python -Bu examples/dec01/direct-acoustics/acoustic-codec/codec_bench.py
```

`Codec().encode(pcm32)` consumes 32 kHz mono signed int16 PCM. The conversion to 24 kHz uses SciPy's default polyphase 3:4 resampler on the full input. The encoder produces a float32 array of 128 continuous values per 320-sample hop. For an integral number (N) of 20 ms words it produces `ceil(3*N/2)` hops. Latent hop (k) belongs to observed word `min(N-1, floor((2*k+1)/3))`. This index describes the hop centre on the sample grid. The model's causal convolutions and recurrent state can incorporate earlier sound.

`decode_float(z, samples, quantizers=0)` synthesizes 24 kHz samples from continuous states, trims to the exact 24 kHz input clock, converts 4:3 and returns the requested 32 kHz count in float32 signed-sample units. `decode_pcm` rounds to nearest even and clips to the signed int16 rails. Providing 2, 4, 8, 16 or 32 quantizers invokes the checkpoint's native residual vector quantizer, corresponding to 1.5, 3, 6, 12 or 24 kbit/s. The training experiment uses continuous states.

The encoder and decoder each process intervals of 600 hops (eight seconds), with up to 150 context hops (two seconds) on either side. Each output hop has a single owner. Resampling occurs once at the outer boundary of each complete recording. The memory bound applies to model activations; the implementation holds complete one-dimensional audio and 128-column latent arrays. The benchmark also runs one completely unchunked 30-second pass to quantify the effect of recurrent-state resets. The reproducible benchmark reads only the first 30 seconds of s01 part 0 from the registered donor set.

## Donor copy quality

The stock signal in the first 30 seconds of s01 part 0 had an RMS amplitude of 119.1 signed units and a peak of 1,195. Comparing PCM at its original clock gave the following results. These are single-excerpt codec checks; the prediction study has a separate sixteen-speaker calibration gate.

| Input and operation | Scoring reference | eSTOI | SNR, dB |
| --- | --- | ---: | ---: |
| Stock, sample-rate conversion only | Stock | 1.0000 | 56.11 |
| Stock, continuous-codec copy with windows | Stock | 0.5518 | 14.52 |
| Stock, continuous-codec copy in one pass | Stock | 0.5453 | 14.73 |
| Stock, native eight-stage 6 kbit/s quantized codec copy | Stock | 0.4400 | 9.38 |
| Released estimate, original | Stock | 0.0468 | −14.96 |
| Released estimate, continuous-codec copy | Stock | 0.0413 | −14.65 |
| Released estimate, continuous-codec copy | Released estimate | 0.9061 | 18.01 |

One-, two-, three-, four- and five-word inputs returned 2, 3, 5, 6 and 8 latent hops and exactly 640 samples for each native word. On a two-second control the eight-stage wrapper reproduced every floating-point sample of the independent official full-forward invocation. Repeating the same three-second input reproduced all signed samples. The absolute difference between the whole and windowed 30-second latent arrays had RMS 0.00184, corresponding to 0.0465% of the whole-array RMS. The resulting audio differed by 7.62 signed units RMS (6.20% of whole-copy RMS) with a maximum difference of 113.75 units. The three 40 ms windows centered at eight, sixteen and twenty-four seconds differed by 1.77, 5.24 and 22.88 units RMS. The finite recurrent history changes the output. All experimental arms use the same window boundaries. [Full numerical receipt](codec-runtime.json)

The original one-thread CPU encoder took 6.24 seconds for the 30-second stock recording in this shared four-core environment. The default decoder took 121.06 seconds on the first material with these lengths; a second 30-second signal with the same geometry took 10.41 seconds. A whole-span 30-second decode with a new input shape took 145.68 seconds. The first-use cost motivated a separate pinned dispatch that routes just the four transposed convolutions through PyTorch's native CPU path. All remaining layers, parameters and frame handling are shared with the default. The process runs each arm on one thread. [Timing and dispatch registration](decoder-dispatch.md)

On identical continuous states from s01's first 30 seconds, the native CPU upsamplers took 8.61 seconds and the default upsamplers took 130.65 seconds on their first 30-second pass in the comparison process. The float waveforms differed by at most 0.00165 signed units and by 0.000153 units RMS. Rounding produced at most one unit of signed PCM difference, with 99.9876% of samples equal. Stock-copy eSTOI was 0.55175643 with default dispatch and 0.55175630 with native dispatch. The corresponding three-second difference was at most one signed unit. [Matched CPU dispatch check](codec-dispatch.json)

A separate two-speaker timing check used the entire first 30 seconds of the first block of training speakers s01 and s03. The maximum signed waveform cross-correlation over ±100 ms occurred at exactly zero samples on both. s03 had stock RMS 1,009.97 and continuous stock-copy eSTOI 0.9451. Scoring a common 29.8-second interval gave identical zero-lag and optimal-lag values of 0.5465 on s01 and 0.9438 on s03. These clocks require no timing correction. [Two-speaker delay check](codec-latency.json)

Regenerate the two additional receipts with the same environment by invoking `codec_dispatch_bench.py` and `codec_latency.py` in place of `codec_bench.py`. Work receipts are written in `work/dec02-spectrum/acoustic-codec/benchmark`. The archived JSONs include source and implementation hashes. One-thread wall times depend on CPU load from other work.
