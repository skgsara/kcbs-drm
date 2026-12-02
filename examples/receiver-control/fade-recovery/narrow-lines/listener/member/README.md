# The full 22:48 member recording from one IQ

The public November 28 recording on 3205 kHz contains 60,341,413 complex sample pairs at 44.1 kHz. The listening command read the complete recording and recovered KCBS service A00002. The source SHA-256 starts with `bda3f500aaab`. [Original recording and issue 4 context](../../../../../../docs/issue-4-handoff.md)

```sh
python scripts/listen_kcbs_iq.py work/dec02-spectrum/nov28-3205-long/3205.wav \
    work/dec02-spectrum/narrow-runtime/member --recover-narrow-lines
```

The command recovered 13,446 distinct packets, 3,357 complete data units and 1,113 complete groups. At 67,224 words of 20 ms each, the directly supported listening time is **1,344.48 seconds**, or 98.26% of the entire IQ recording. The longest uninterrupted stretch is 318.40 seconds. Each supported word supplies 22 of the 33 EVS octets. There are zero verified complete EVS words.

The wire verifier checked every one of the 122,300 recorded packet observations and compared every previously accepted packet, data unit and group. At native tick 131,725,650, the second line-filtered pass recovered packet index 2 with CRC-16 `bbbf`. The recovered packet completed group 43,908,550, including seven consecutive words at slots 10 through 16. The complete packet, data-unit, group and slot archives match the independent research replay byte for byte. The group archive contains 657 transform-only groups. [Independent group ledger](../../member-audio.json)

Each signed listening WAV contains 43,712,000 samples at 32 kHz. Both preserved all 688,640 missing samples as digital silence. The maximum absolute PCM values were 31,456 in speech and 9,013 in music. The completed group's 38,400 music samples match the independently rendered excerpt exactly. The 12-second excerpt starts 4.8 seconds before this group. The newly received 140 ms begins at 5.0 seconds in the excerpt, or 750.20 seconds on the listening WAV timeline. [Hear the surrounding passage](member-12s.flac) · [Hear the 1.2-second group](../../member-43908550.flac)

The seven newly supported words join a 6.20-second run to a 312.06-second run. The music estimator renders each uninterrupted run in context. Against the previous rendition made with the same music model, 9,905,289 signed samples changed across 15,656 word intervals, including many whose carried octets were already known. The seven words account for the entire increase in reception coverage. [Whole-file comparison](member.json)

An independent replay of the bundled Edogawa 6140 kHz recording agreed on all 311 shared complete data units. The radios recovered different runs of consecutive packets. Rendering the same eight-second passage with identical start and end coordinates reproduced all 256,000 music samples across receivers. [Whole-file comparison, common interval and stereo listening sample](../peer/README.md)

With `--stable-music`, restoring the seven words left all 10,121,600 samples at least one second away unchanged in the joined run. Changes outside the recovered gap fell from 9,900,810 to 52,916 PCM samples. [Before and after, with the restored sound at 5.00 s](stable-gap/README.md)

After preparing the [independent member reconstruction](../../README.md), run `python -B examples/receiver-control/fade-recovery/narrow-lines/listener/member/member_check.py` from the repository root. It verifies native CRC witnesses, received octets, both signed sample timelines, headroom and all reception gaps. It also compares the full music WAV with the preceding pilot-centered rendition made with the same music model. [Verifier](member_check.py) · [Measured results and hashes](member.json)
