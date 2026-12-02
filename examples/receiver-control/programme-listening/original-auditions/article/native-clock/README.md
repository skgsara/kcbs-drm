# The original IQ matches the publisher’s partial DRM recording

At 3205 kHz, the EVS excitation energy in the original IQ places the publisher’s partial DRM recording at **109.16 seconds on the receiver’s native audio clock**. An unrestricted search on alternating eight-second panels found that offset twice. The discovery panels supplied 883 observed energies and correlated 0.529 with the published recording. The other 918 observations independently selected the same 20 ms bin and correlated 0.563. Their two halves scored 0.416 and 0.667. The 99th percentile of displaced correlations was 0.069. Two independent 12-second local searches, at article seconds 38 and 50, also matched at 109.16 s. [Registered comparison](protocol.md) · [All offsets and controls](results.json) · [November 28 method controls](../../../nov29-common-clock/direct-energy/positive.json)

The published station-stream MP3 yielded different winners on discovery and validation, 80.60 and 74.72 s. At the discovery placement its held score was −0.177. Neither the whole-clip search nor any adjacent pair of local field matches established an IQ clock to this stream. Its audio has independently been identified in the November 15 station archive. The article calls the other MP3 a partial decode. Its agreement with the original establishes a clock for comparing two receiver estimates. [Separate source-to-source study](../reference-clock/README.md) · [Article](https://mediumwave.info/2026/11/15/north-korea-12/)

The 12-second listening file below starts at **159.16 s of the IQ-only speech WAV**, corresponding to 50.00 s of the publisher’s partial decode. All 600 words in this interval carried 22 observed octets. The excerpt preserves every signed sample and the gain of the standalone receiver. [Listen to the IQ estimate](3205-iq-speech-159s.flac) · [Publisher's partial decode](https://mediumwave.info/wp-content/uploads/2026/11/KCBS_1100UTC_DRM_EVS.mp3#t=50) · [Public source hashes](../../../nov29-common-clock/reference-access/nov15-publication.json)

Six of nine eight-second tiles had at least 90% received coverage. Their eSTOI against the other partial rendering ranged from 0.027 to 0.124. All six were lower than 0.60. These figures measure agreement between two reconstructions. Clean-programme intelligibility on the original still requires a corroborating programme recording or independent word readback. [Scores and reception per tile](quality.json)

From the repository root, use the two public MP3s and source receipt under `work/dec02-spectrum/original-nov15-article/`, the independently checked original receiver projection, and the two verified listening WAVs under `work/original-iq-listening/`. FFmpeg, NumPy, SciPy, SoundFile and pystoi are needed. All analyses run after reception.

```sh
study=examples/receiver-control/programme-listening/original-auditions/article/native-clock
python -B "$study/measure.py"
python -B "$study/quality.py"
python -B "$study/excerpt.py"
```
