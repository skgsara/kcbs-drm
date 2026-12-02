# Complete graph-free reception of the 22:48 member IQ

The input is the original 44.1 kHz stereo IQ recording of KCBS on 3205 kHz. Each supported 20 ms word carries 22 directly measured octets. The speech and music outputs are estimates of those words on the native clock. [Member transport study](../../../member/README.md) · [Issue 4 handoff](../../../../../../../../docs/issue-4-handoff.md)

The verified command read all **60,341,413 complex sample pairs** and took **10 minutes 50 seconds**. It recovered 13,446 packets, 3,357 data units, 1,113 complete groups and **1,344.48 seconds** of supported estimates, 98.26% of the IQ duration. Both completed 32 kHz WAVs span 1,366.00 seconds and contain 43,712,000 signed samples each. Every sample in each file matched its separately calculated reference. Both files preserved all 688,640 gap samples as digital silence. No complete 33-octet EVS word was verified.

| Whole-file output | Maximum absolute signed PCM | Independent complete WAV SHA-256 |
| --- | ---: | --- |
| Bundled-pitch speech | 31,456 | `84114263dedf1136c8aa867902fa6296e07a759817db971e099fa66dd669ddc6` |
| Stable music | 8,722 | `59e2d7dba3fead6b86f23aa6cf1374dac2e905631434e05178e5c9a29276b94c` |

The speech calculation used 5,882 pitch-bearing words and whole-file gain 0.440097. The retained full speech WAV is `work/original-iq-listening/member-3205-bundled-speech.wav`. The full music was also retained at `work/original-iq-listening/member-3205-music.flac`. This 41,451,472-byte FLAC decodes to every signed sample of the verified music WAV.

```sh
python scripts/listen_kcbs_iq.py work/dec02-spectrum/nov28-3205-long/3205.wav \
    work/listen-member --recover-narrow-lines --stable-music --bundled-pitch
```

The verification wrapper runs the same single command in a temporary directory, with the original member IQ as its sole recording argument. The sampled peak increase on the RAM filesystem was 558,903,296 bytes. Python imports of ONNX, ONNX Runtime and protobuf, opens of the ONNX graph, and opens of the previous stored member listening file are denied during reception. Signed references and prior wire archives are read by a separate verifier after the ordinary receiver returns. All 122,300 packet observations passed their native CRC and coordinate checks, and all 57 native MSC files matched their corresponding earlier receiver files by SHA-256. The receipt retains every relative witness path and digest.

The music excerpt covers the 12 seconds around restored group 43,908,550. The speech excerpt is the earliest fully received 12-second interval containing the greatest number of words with a received pitch field over the complete recording. Both excerpts are exact signed samples cut from the two complete WAVs. [Music](music-12s.flac) · [Speech](speech-12s.flac) · [Counts, timing and signed hashes](results.json)

Independent checks reconstruct both output timelines from the previously verified native reception. The speech check streams the original sample order using its measured whole-file gain. The music check uses the separate quadrature research implementation and each complete natural run. The [two-radio speech check](../speech/README.md) and [music comparison](../../../../../../../dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/full-peer/README.md) cover the separate 176.80-second interval overlapping Edogawa. [Verifier](verify.py) · [Speech reference](full_speech.py) · [Music reference](music_reference.py)

To repeat the audit with these reference deliveries prepared, pin the checked renderer before running the [replay wrapper](replay.py). The temporary parent can be any writable location with sufficient free space.

```sh
study=examples/receiver-control/fade-recovery/narrow-lines/listener/peer/bundled/member-complete
printf '%s\n' 06649081f21d016e12f373995e7258f41586246c8a17d93e35e813a1e01115ad \
    > work/dec02-spectrum/narrow-runtime/member-final-renderer.sha256
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/replay.py" /dev/shm/kcbs-member-listen
```
