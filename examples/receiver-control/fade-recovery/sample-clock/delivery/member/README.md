# Listening to the KCBS 3205 kHz member recording

The original member recording contains 60,341,413 complex IQ sample pairs at 44.1 kHz. Run the public listener from the project root with the Dream receiver built as described in the [receiver setup](../../../../../../README.md).

```sh
python scripts/listen_kcbs_iq.py work/dec02-spectrum/nov28-3205-long/3205.wav \
    work/member-clock-listening --recover-narrow-lines --recover-sample-clock \
    --stable-music --bundled-pitch --station-speech
```

The single receiver command processed the entire IQ in **14 minutes 50 seconds**. Across 61 native MSC files, the audit checked 175,785 packet observations against their CRCs, payloads and counter-phase coordinates. All 1,479,042 previously received octets retained their values. The clock correction supplied another 880. [Single-command receipt](results.json)

Each complete 32 kHz FLAC contains 43,712,000 signed samples. The verifier checked each file against its independently reconstructed timeline. A second decode with FFmpeg reproduced the same signed hashes.

| Full output | FLAC bytes | Peak signed magnitude | Decoded PCM SHA-256 |
| --- | ---: | ---: | --- |
| [Stable music](../../../../../../work/original-iq-listening/member-3205-sample-clock-music.flac) | 41,479,901 | 8,722 | `49cc76030f535ee1c1153eb279f5681f823bb5f46f0a4f400905a405d52f150c` |
| [Station speech](../../../../../../work/original-iq-listening/member-3205-sample-clock-station-speech.flac) | 26,731,492 | 13,394 | `3c6a0ffa938afee3f34822617cec615b623ae5494e59eb9f2bc0d859ac2f2813` |

## Recovery and audio checks

The pilot observations gave a clock correction of −13.2576 ppm. This supplied all eight previously missing packets in phases one and two of group 43,908,104. Their packet and data-unit CRCs passed. The added group contributed 40 consecutive 20 ms words (0.80 seconds) with all 22 carried octets. Of the 25,600 newly supported samples, 25,572 were nonzero in music and 25,278 in speech. Applying the opposite correction to the same IQ contributed no new packets. [Measured clock](../../wide/native.json) · [Inverted clock](../../member-direction/results.json) · [12 seconds cut from the verified delivery](music-restored-12s.flac)

| Receiver output | Earlier reception | With clock recovery |
| --- | ---: | ---: |
| CRC-checked packets | 13,446 | 13,454 |
| Complete data units | 3,357 | 3,359 |
| Complete groups | 1,113 | 1,114 |
| Words carrying 22 directly observed octets | 67,224 | 67,264 |
| Supported estimated audio | 1,344.48 s | 1,345.28 s |

The 67,264 received words cover 98.32% of the 1,368.29-second recording. The longest continuous run spans 318.40 seconds. Both estimates share a 1,366-second native timeline. The remaining 20.72 seconds within that timeline contain 663,040 zero-valued samples per output. The transport supplied zero independently verified complete 33-octet EVS words. Exact reproduction of the estimated waveform checks the renderer and timing. Speech intelligibility still requires comparison against independently established words. [Transport study](../../README.md) · [Restoration measurements](../../wide/restoration.json)

The transmitted mode headers identify 658 complete transform-only groups. There are 80 all-HQ groups, 202 all-TCX20 groups and 376 mixed HQ/TCX20 groups. Group 43,908,104 contains 57 HQ and three TCX20 words. Matching these header classifications to the 252 groups reported as decoded by the issue #4 contributor would require the contributor's group counters or corresponding audio. [Issue #4 handoff](../../../../../../docs/issue-4-handoff.md)

The reference calculations reconstruct the complete packet archive from the prior IQ-derived packets and the two newly recovered data units. The music reference independently applies the quadrature phase calculation to each of the 16 complete natural runs. The speech reference uses the released base waveform estimator, an independent dense calculation of the bundled harmonic component, and the station research implementation. The complete speech file contains 5,882 pitch-bearing words. [Music reference implementation](music_reference.py) · [Music reference hashes](music-reference.json) · [Speech reference implementation](speech_reference.py) · [Speech reference hashes](speech-reference.json)

## Reproducing the audit

The wrapper stages 120 receiver files from the release at commit `36598a1`, the native receiver and its libraries, and the member IQ. The staged manifest SHA-256 is `33cc125a66e0cce619b1ba6c7494ce9a593dbbeffaab1dff30739a6a44ef2871`. Python and native file-open guards exclude the checkout, the reference audio, other radio recordings and the acoustic graph while the receiver runs. An external verifier examines the independent references after the receiver returns. A separate whole-IQ component check also reproduced both corrected IQ hashes and the complete MSC and FAC hashes from all four clock passes. [Replay wrapper](replay.py) · [Verifier](verify.py) · [Component replay](final_component.py) · [Component receipt](final-component.json)

The study uses the archived prior member reception and the sealed native clock study for its references. From the project root, with these materials available, run the audit in a scratch directory with room for the full IQ and receiver output.

```sh
study=examples/receiver-control/fade-recovery/sample-clock/delivery/member
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/speech_reference.py" /dev/shm/kcbs-member-study
python -B "$study/music_reference.py" /dev/shm/kcbs-member-study
python -B "$study/replay.py" /dev/shm/kcbs-member-study
```
