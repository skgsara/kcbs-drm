# Reproduce the separate-performance pitch comparison

This study uses FFmpeg, the receiver’s two previously published single-IQ listening WAVs and ordered repeat-rate tracks, the commercial performers’ public archival audio, and SiSEC’s seven-second multitrack excerpts. Local derived audio and model weights stay in the ignored work directory. The final scores and manifests contain no reference PCM. All clock origins are in the [registration](protocol.md).

From the repository root, use Python 3.12 with the project’s SciPy, soundfile and scikit-learn. The two CPU PyTorch packages must match. The acoustic-codec study already supplies the official CPU torch 2.5.1 wheel at the second location in PYTHONPATH below.

```sh
w=work/dec02-spectrum/music-period-trajectory/performance-stems
p=examples/dec01/direct-acoustics/music-pitch/period-trajectory/performance-stems
mkdir -p "$w/deps"
python -m pip install --target "$w/deps" --no-deps --index-url https://download.pytorch.org/whl/cpu torchaudio==2.5.1+cpu
python -m pip install --target "$w/deps" --no-deps numpy==2.2.6 librosa==0.11.0 numba==0.61.2 llvmlite==0.44.0 soxr==1.0.0 audioread==3.0.1 decorator==5.2.1 lazy-loader==0.4 pooch==1.8.2 networkx==3.4.2 fsspec==2024.12.0 jinja2==3.1.6 platformdirs==4.4.0 requests==2.32.5 charset-normalizer==3.4.3 urllib3==2.5.0 certifi==2025.8.3 idna==3.10
curl -fLsS https://download.pytorch.org/torchaudio/models/hdemucs_high_musdbhq_only.pt -o "$w/demucs.pt"
curl -fLsS https://zenodo.org/records/3270814/files/MUSDB18-7-STEMS.zip -o "$w/controls.zip"
export PYTHONPATH="$w/deps:work/dec02-spectrum/acoustic-codec/deps/python"
export NUMBA_CACHE_DIR="$w/numba" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -B "$p/pitches.py" received
python -B "$p/separate.py" performance
python -B "$p/separate.py" controls
python -B "$p/pitches.py" performance
python -B "$p/pitches.py" controls
python -B "$p/pitches.py" probes
python -B "$p/score.py"
```

The trained separator is TorchAudio’s MUSDB-HQ training-only Hybrid Demucs, with SHA-256 `85ce4420e0852344b816487b4c4bb821bd406376b93bf684b2b76aa56404c46a`. The studio controls use the independent test split from Stöter, Liutkus and Ito’s SiSEC18-MUS 7s Excerpts, SHA-256 `365f66acffc57282e474a4c24b32afec3678258c50b8d45646ac849b0a287df3`. The archive's actual eight selected excerpts are each 6.80 s. In the standard STEM multistream order, audio stream 0 supplies the mix, 2 supplies bass, and 4 supplies vocals. [TorchAudio model definitions](https://pytorch.org/audio/2.5.0/pipelines.html) · [SiSEC download and provenance](https://zenodo.org/records/3270814) · [MUSDB multistream order](https://sigsep.github.io/datasets/musdb.html)

The archived comparison performances are the separately recorded Moranbong Band duet and Wangjaesan Light Music Band CD WJS-C-101. Their download instructions and exact clock derivations are in the earlier studies. [Duet source manifest](../../../nov19-duet/received-period/references.json) · [November 19 relative clock](../../../nov19-duet/received-period/chronology/README.md) · [CD and November 27 fixed clock](../performance/README.md)
