# November 15 KCBS-2 reference recording

The Internet Archive catalogue lists a **22 h 42 min 34.24 s** recording as *Korean Central Broadcasting Station 2*, dated November 15, 2026, via koryofront.org. Four 400-second excerpts cover two possible clock conventions for the original 10:58 UTC recording and two origins suggested by the archive. These files supply candidate references for an independently timed signal comparison. The catalogue establishes the station description and date. A shared programme with the 3205 kHz IQ still requires acoustic evidence. [Catalogue](https://archive.org/details/kcbs2.2026-11-15) · [Item metadata](https://archive.org/metadata/kcbs2.2026-11-15) · [Source and signed-PCM receipt](reference.json)

## What the original IQ could verify

Across the complete archive, the previously proposed file time **56,563.75 s** ranked first of 1,631,885 placements by joint even/odd acoustic score for both signed listener outputs. Both still missed the registered full-day confirmation criteria. Four standard 40-second music fingerprints also failed to give a common specific clock; their whole-day winner was dominated by the fingerprint of digital silence. Six-to-eight-kilohertz levels transmitted by the original DRM supported the proposed clock on the **first 98.4 s** (384 words, p = 0.004). The remaining 98.4 s failed that test (918 words, p = 0.666). No programme title or intelligible original speech follows from these results. [Full-day acoustic search](full-day-acoustics/README.md) · [Full-day fingerprint search](full-day-fingerprint/README.md) · [High-band comparison](high-band/README.md)

The initial even-panel music search selected +84.75 s in the KST filename window. On 84.5 s of discovery support and 80.2 s of validation support, the correlations at that clock were 0.242 and 0.123. Validation alone favored a placement 5.75 s later. The known November 19 duet gave the correct 3.95 s position independently on both parities, but its validation correlation of 0.146 fell below the prospectively set 0.25. The other three candidate source windows showed no consistent timing. The full original had also supplied 697 exact late pitch periods and 1,321 high-frequency pulse positions. Neither passed its full-recording control. Conditional speech eSTOI on the twelve eligible eight-second tiles ranged from −0.030 to 0.233. [Two-window acoustic results](acoustic-results.json) · [Positive control](control.json) · [Original waveform seal](query.json) · [Pitch](pitch/README.md) · [Pulse frequencies](spectral-bins/README.md) · [Conditional quality](quality/README.md)

The other high-scoring location at archive time 64,551.35 s contains the same first 20 s of audio as 56,563.75 s. The two clear archive passages correlated 0.925 after a 27 ms shift. All 384 high-band observations and all 332 exact pitch observations from the first IQ half occur before 30 s. After that repeated opening, the original IQ supplied no eligible high-band or pitch observations through 98.4 s. In the second half, both alternate archive positions failed the physical-field tests. The candidate's strongest evidence is localized to its opening. [Independent archive-repeat check](archive-repeat/README.md) · [Predefined post-repeat comparison](archive-repeat/post-repeat/protocol.md)

A second search used only the 152 directly measured three-band vectors in the original IQ’s first 20 seconds. Both repeated archive positions showed local agreement. Across 4,086,712 full-day placements, 97 of 199 shuffled chronologies produced an equal or stronger maximum (p = 0.490). Separately, three Korean recognizers confirmed 13 distinct words in the second half of the clear archive excerpt. Neither original-IQ listening replay produced an exact timed word match against any archive recognizer. [Upper-band whole-day search](archive-repeat/upper-band-search/README.md) · [Timed speech and archive controls](readback/README.md)

## Catalogue clocks and extracts

| Excerpt prefix | Clock reading | Assumed media origin | Elapsed seconds in original M4A, start–stop |
| --- | --- | --- | ---: |
| `utc` | 10:58:00 | Filename 04:15:01 | 24,079–24,479 |
| `kst` | 19:58:00 | Filename 04:15:01 | 56,479–56,879 |
| `utc-hourly` | 10:58:00 | First listed TS 04:00:00.072 | 24,979.928–25,379.928 |
| `kst-hourly` | 19:58:00 | First listed TS 04:00:00.072 | 57,379.928–57,779.928 |

Each excerpt begins 100 seconds before its assumed query start. Adding the original 199.89-second query leaves approximately another 100 seconds afterward. The two origin hypotheses differ by 900.928 seconds. The original filename gives `04_15_01`. The MP4 comment identifies hourly transport-stream sources from `2026-11-15/04_00_00.072.ts` through `2026-11-16/02_00_00.271.ts`. It does not document the amount trimmed from the first transport stream or identify the time zone.

The timestamps favor the filename being Korean local time. Starting at 04:15:01 KST puts the nominal recording end at **17:57:35.24 UTC on November 15**. The catalogue records the original's `rclone-mtime` at 18:07:30.730586418 UTC and the archive publication at 18:22:14 UTC. Interpreting the filename as UTC instead would place the nominal end at 02:57:35.24 UTC on November 16, after publication. These comparisons assume that the filename marks the beginning of continuous programme time. [Original metadata and embedded transport-source list](reference.json)

The original is a 654,799,392-byte HE-AAC stereo file at 48 kHz, with an MP4 time base of 1/48,000. Its listed whole-file SHA-1 is `a21b03968841e09ff0b9260b2c47acc975ab8e51`. The range acquisition downloaded **20,602,281 bytes** (3.15% of the original), including the complete MP4 index, decoder preroll and all 9,540 AAC packets surrounding each excerpt. SHA-256 verifies each downloaded interval. A second decoding from those same verified bytes reproduced every delivered stereo and mono PCM sample. The receipt distinguishes the archive's published whole-file digest from the locally verified byte ranges. [Packet boundaries, source digests and four decoded pairs](reference.json)

## Reproduction

```sh
study=examples/receiver-control/programme-listening/original-auditions/nov15-reference
out=work/dec02-spectrum/original-nov15-reference
python -B "$study/acquire.py" "$out" --fetch
python -B "$study/audit_reference.py" "$out"
```

Each prefix produces `PREFIX-48000-stereo.flac` with 19,200,000 signed sample pairs and `PREFIX-12000-mono.wav` with 4,800,000 signed samples. Source media, excerpts and intermediate sparse MP4 stay in the working directory. `--fetch` retrieves and checks missing byte ranges. Omitting it repeats the packet-index check and decoding from the cached bytes. [Acquisition script](acquire.py) · [Independent AAC clock verification](audit_reference.py)

## Programme-clock continuity

The full MP4 sample index has one unit-speed edit from media time zero and one time-to-sample entry. All **1,916,115** AAC packets last **2,048 clock ticks at 48 kHz**. Every packet has a positive byte length. The sample-to-chunk and chunk-offset tables index 618 physically contiguous media chunks through the last byte of the source. There is no jump in the encoded MP4 presentation time, including the 400-second filename-KST candidate beginning at 56,479 s. The MP4 contains no original transport-stream packet counters or original programme timestamps. An upstream cut, dropout or splice could therefore be hidden by the continuous AAC output clock. [Full index and edit audit](container-clock.json) · [Independent parser](container_clock.py)

The 23 source filenames form an hourly sequence. On the filename-KST hypothesis the listed `20_00_00.013.ts` segment begins at elapsed **56,699.013 s**, 220.013 s into the reference excerpt and 120.013 s after its nominal query start. This is an inferred source-hour join, not a timestamp retained for that join in the MP4. The provider lists its radio broadcast hours in Pyongyang local time. Its radio page describes the primary and secondary programmes separately. [Archive source list and clock calculation](container-clock.json) · [Provider's radio service](https://koryofront.org/radio)

A second method started the AAC decoder two seconds earlier, then cropped by an integer 96,000 native sample frames. In every window the zero-sample alignment had lower squared error than either one-sample displacement. For the primary KST case, 99.970% of signed channel samples matched exactly and the RMS difference was 0.280 PCM counts. Changing decoder start can change some signed sample values. The published hashes specify the canonical seek and decode. [Preroll sensitivity](preroll-audit.json)

The catalogue item offers one original M4A and lists none of its hourly TS constituents for download. Three Internet Archive queries covering the source name, date and station description returned the daily KCBS-2 item and, in the broader queries, a separate Pyongyang FM item. We did not locate an independently clocked 30-minute KCBS-2 recording in these public results. [Catalogue queries and returned identifiers](catalogue-check.json)

## Complete original for full-day validation

The separately named file `work/dec02-spectrum/original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a` contains all **654,799,392 bytes**. Its SHA-1, MD5 and CRC32 agree with the original item catalogue. Its independently recomputed SHA-256 is `53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4`. The acquisition reused 20,602,281 previously verified bytes and fetched the other 634,197,111 bytes. A separate verifier read all 48 extents, compared the seven excerpt/index ranges directly with the complete file and confirmed its AAC stream duration, packet count, format and time base with FFprobe. These checks establish the identity of the archive recording for subsequent full-day programme comparisons. [Acquisition receipt](complete-original.json) · [Range hashes](full-download-ranges.jsonl) · [Independent full-file audit](reference-complete-audit.json)

To reproduce from the reference ranges acquired above, run the following commands with at least 1.5 GB free beyond the remaining download. The downloader resumes a partial download in the same directory and promotes it to the complete filename after verifying every byte against the catalogue SHA-1.

```sh
python -B "$study/container_clock.py" "$out"
python -B "$study/complete.py" "$out"
python -B "$study/check_complete.py" "$out"
```

[Complete archive downloader](complete.py) · [Offline byte and clock verification](check_complete.py)
