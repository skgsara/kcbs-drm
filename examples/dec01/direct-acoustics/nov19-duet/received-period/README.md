# Two November 19 performances on the received clock

A six-second interval of the 17:09:40 IQ recording independently located the Moranbong Band duet *Longing Is My Happiness* within 20 ms of the predicted point on the public performance. Its broadband waveform and estimated repeat-rate tone are playable below. Across the complete recordings a separate timing analysis linked four duet and eight solo intervals to two consistent performance clocks. These results measure the timing and some audible acoustic features of the IQ-only output. The sung words, the lead melody and most of the original musical texture remain unverified. [Listen to the six-second IQ broadband estimate](fixed-clock/170940-broadband.wav) · [Listen to the repeat-rate tone](fixed-clock/170940-repeat-rate.wav) · [Held-out interval and controls](fixed-clock/README.md)

Each raw 6140 kHz CS8 capture entered the receiver separately. Both used the full finite input at 912,000 complex sample pairs per second and zero channel offset. Native packet checksums and identity selected the directly observed EVS fields. Two fixed, donor-trained estimators generated their signed audio. The timeline begins at each source’s first complete native word and includes every intervening gap. The fresh packet-to-word projections matched the previous verified receiver archives byte for byte on both 6140 kHz recordings. Only offline validation read the public performances or historical KCBS excerpts. [Hashed native and acoustic observations](queries.json) · [Clock-source audit](time-sources.md)

| Capture | Native received / timeline words | Gaps inside timeline | TCX-supported words | Ten-second windows qualifying on two independent Nov 27 controls |
| --- | ---: | ---: | ---: | ---: |
| 17:09:40, duet | 2,979 / 3,300 | 6.42 s | 1,029 | 6/6 |
| 17:31:39, solo | 14,794 / 16,280 | 29.72 s | 3,066 | 29/32 |

## What the complete searches found

The first registered test searched every 20 ms placement on both complete performances for each nonoverlapping ten-second IQ query. It combined three log-power envelopes and an attack measurement with an estimate of absolute repeat frequency whenever enough directly constrained TCX words were available. Every included reception mask first had to locate both previously timed November 27 passages on a separate album. Among the 32 solo intervals, one had too few contiguous received words for scoring and two did not pass both November 27 controls. [Original registration](protocol.md) · [Complete controls](controls.json)

Four duet intervals starting at native-relative 20, 30, 40 and 50 s independently retrieved their named track at 3.96, 13.96, 23.96 and 33.94 s. Eight solo intervals across 0–110 s independently retrieved *Mother’s Voice* at a common track-minus-receiver offset of +147.94 to +147.96 s. When each interval had to beat the most extreme shuffled score over its whole capture, zero individual duet intervals and one solo interval passed. The solo’s 20–30 s interval located the public file at 167.94 s with a score of 0.728, against 0.379 for its best match to the other performance. **Neither capture met the first test’s two-window criterion.** [All initial windows and null distributions](result.json) · [Initial playback decision](audible.json)

The follow-on chronology statistic was registered after seeing that pattern. It searched all native-to-performance offsets on both named performances plus all 18 complete album tracks from the November 27 control. The duet’s common clock covered four of six tested windows; the solo clock covered eight of 29. Each wrong recording yielded at most two. The joint permutation probabilities were 0.0091 for the duet and 0.0001 for the solo, with whole ten-second acoustic windows preserved. Constraining retrieval to another location on the correct performance more than four seconds from the observed clock yielded one and five windows, respectively. This retrospective comparison uses the initial search windows. The duet’s final six seconds had been excluded from all those windows. [Multiple-window chronology, natural wrong tracks and controls](chronology/README.md) · [Prospective six-second follow-up](fixed-clock/README.md)

## Historical comparison

The 32.4 s historical duet MP3 preserved the original gaps and supplied 750 of 1,620 words. Three consecutive 10 s intervals all retrieved the external performance at precisely +13.94 s relative to the MP3. The 103.2 s historical solo MP3 supplied 2,583 of 5,160 words; six of its ten complete 10 s intervals returned a common offset near +158.74 s. The historical 8.4 s solo WAV, in which all frames were present, independently located the performance at 217.56 s. That agrees to within one 20 ms word with its previously published 58.80 s position inside the MP3. The full historical MP3s use concealment and have no published per-word availability map in this study. These reference-to-reference placements enter only after IQ inference. [Historical comparisons](historical.json) · [File hashes](references.json) · [Public duet performance](https://archive.org/details/moranbong-band-longing-is-my-happiness) · [Public solo performance](https://archive.org/details/moranbong-band-mothers-voice)

## Reproduce

Use the original CS8 files, finite-input Dream, Python with NumPy, SciPy and SoundFile, and FFmpeg. The hash-pinned November 27 album controls and runtime model assets come from the named prior studies. Create a fresh work directory for a full run. The native programmes and features stay in the ignored work directory. These commands run from the repository root. The two public archive downloads are validation inputs; neither download is needed to produce either IQ waveform.

```sh
study=examples/dec01/direct-acoustics/nov19-duet/received-period
out=work/dec02-spectrum/nov19-received-period
dream=work/dream-clear-control/dream
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$out"
python -B scripts/receive_drm_iq.py work/dec02-spectrum/nov19-duet/170940.cs8 "$out/170940" --sample-rate 912000 --dream "$dream" --reacquire --refine-music --music-repeat-rate
python -B scripts/receive_drm_iq.py work/dec01-iq/nov19-level/original.cs8 "$out/173139" --sample-rate 912000 --dream "$dream" --reacquire --refine-music --music-repeat-rate
python -B "$study/receive.py"
python -B "$study/controls.py"
python -B "$study/references.py" download
python -B "$study/references.py" extract
python -B "$study/score.py" windows --workers 2
python -B "$study/score.py" historical
python -B "$study/score.py" summarize
python -B "$study/listen.py"
```
