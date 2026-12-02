# The same duet on the station feed

The 40-second IQ estimate was 10.912 dB from a stock EVS decode of the independently archived KCBS playout of *Longing Is My Happiness*. The same codec losing 25% of its frames averaged 3.636 dB. Changing the reference from the CD performance to the station playout closed 0.283 dB of the 7.560 dB shortfall measured on received words. Both sources identify the same performance. The archive is a different playout on the same date, so its processing can only approximate what the DRM transmitter received. [IQ listening file](../longing-iq-40s.flac) · [Earlier CD comparison](../README.md)

| Timeline | Stock target source | IQ at known time (dB) | IQ vs. target 5 s later (dB) | Matched 25% loss (dB) | Above target (dB) |
| --- | --- | ---: | ---: | ---: | ---: |
| 1,899 received words | CD | 11.393 | 12.170 | 3.833 | 7.560 |
| 1,899 received words | Station | 10.912 | 11.686 | 3.636 | 7.276 |
| All 2,000 words | CD | 13.972 | 14.905 | 3.819 | 10.153 |
| All 2,000 words | Station | 13.557 | 14.468 | 3.617 | 9.939 |

Lower distances indicate a closer spectral match. The masks cover the same active music for each reference. All 1,899 received words were also active on the station reference. Of 20 consecutive two-second windows, 19 had at least 75 received words. None reached either reference's matched 25%-loss distance, and 12 beat the five-second displacement against the station reference. The station's smallest local shortfall was 6.063 dB at seconds 14–16 of the IQ excerpt. The CD and station masters themselves differed by 6.974 dB on received words, increasing to 14.656 dB after displacement. Their stock decodes differed by 8.284 dB, rising to 13.689 dB after displacement. [Scoring protocol](protocol.md) · [Draws, stock hashes and two-second results](results.json)

Four three-second clips drawn from the CD located the same recording in the station feed. Their broadband levels fixed one gain, and their 100–5,000 Hz waveforms fixed polarity and clock before the IQ listening file was read. The fitted archive origin was 3,433.740292 s, with a rate difference of −10.593 ppm. This placed the start of the IQ comparison at 3,437.700250 s. Three held CD clips had absolute correlations of 0.925–0.958, clock residuals below 0.028 ms and absolute wrong-lag correlations at most 0.162. [Registration and held controls](registration.json)

The cached eight-megabyte MP4 index located the AAC packets. The new transfer comprised 27,385 bytes of torrent metadata and 1,572,864 bytes of audio payload, covering exactly three complete authenticated pieces. The run discarded temporary station audio after recording its signed hashes. Both stock encodes used 2,549 chronological 20 ms frames from performance time zero and the same eight seeded packet-loss masks. On a checkout with the earlier study's local inputs and EVS tools, run the following from this directory. [Source archive](https://archive.org/details/kcbs2.2026-11-19) · [Reference acquisition and registration](register.py) · [IQ scorer](evaluate.py)

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B register.py
```
