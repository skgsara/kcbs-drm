# Independent recordings of the Korean domestic radio opening

Two recordings made years apart reproduce the same 10.5-second interval melody. The three strongest sustained components of the opening are approximately 767, 647 and 1021 Hz. Williams describes repetitions of the tuning signal interspersed with Korean male and female station announcements, then the time signal and instrumental national anthem. Reiff describes the same sequence on a 2850 kHz domestic broadcast recorded in Daegu on November 16, 2016. Fahey identified the melody as the opening bars of the *Song of General Kim Il Sung*. An international Voice of Korea recording also contains the melody, so it cannot distinguish the services. [Williams’ monitoring and sign-on](https://www.nktechlab.org/2010/11/03/korean-central-broadcasting-station/) · [Reiff’s 2850 kHz recording and reception notes](https://shortwavearchive.com/archive/korean-central-broadcasting-service-kcbs-pyongyang-november-16-2016) · [Fahey’s October 2022 DRM airchecks](https://swling.com/blog/2022/10/mark-explores-north-korean-drm-broadcasts-over-shortwave/)

The domestic network monitored by Williams and by Udungpul through November 2025 opened at **05:00 Pyongyang time** and closed at 03:00 the next day. Under UTC+09:00 those times correspond to 20:00 and 18:00 UTC respectively. In the 2016 aircheck Korea was observing UTC+08:30. The recordist gives 20:27:36 UTC as the file start, approximately 57 seconds before the opening motif. The 05:00 time signal falls later than the first motif. These sources describe the historical main domestic service. In 2022 Fahey identified the programme on each DRM frequency as the 819 kHz domestic feed. That earlier relay does not independently establish the service identity, duration or sample clock of a March 2026 broadcast. [Domestic schedule and observed time-signal frequencies](https://99ml.netlify.app/archive/kcbs/) · [2016 reception clock](https://shortwavearchive.com/archive/korean-central-broadcasting-service-kcbs-pyongyang-november-16-2016)

## Files and acoustic controls

The four active original recordings were successfully fetched from the publishers. All times below are seconds from the start of the decoded source audio. Intervals cover 10.50 seconds. Their placement uses a 0.05-second hop without tuning the pitch or speed. This compares magnitude spectra and supplies no signed phase reference for a different recording. [Exact URLs, HTTP byte range, file hashes and times](working-controls.json) · [Fixed-slice spectral checks](working-check.json)

| Recording and role | Original sampling | First reference slice | Other independently located starts |
|---|---:|---:|---|
| Williams, main domestic opening, published 2010 | 44.1 kHz mono | 1.00–11.50 | 15.60, 31.90, 46.55, 63.90 |
| Reiff, independent domestic shortwave aircheck, 2016 | 22.05 kHz mono | 57.40–67.90 | 72.05, 89.00, 103.10, 120.45 |
| Fahey, Pyongyang FM, different domestic station and tune, August 16, 2011 | 48 kHz stereo | 491.65–502.15 | 511.35 |
| Prieto, Voice of Korea, different service using the domestic melody | 44.1 kHz stereo | 5.55–16.05 | 21.70, 36.25 |

Fahey’s 105.2 MHz Pyongyang FM file begins at about 05:50 local time and contains a different interval melody from the *Song of Kim Jong Il*. The working local file is the first 20,000,001 bytes of his freely downloadable 2.6-hour recording. The published FM prefix includes the entire selected opening. Prieto used a remote SDR on 11635 kHz. The SRAA page title dates the VOK recording to July 13, 2021 and the contributor’s notes date it to July 13, 2022. The recording date remains ambiguous. [Pyongyang FM audio and description](https://www.behindthecurtain-northkorea.com/audio-pyongyangfm) · [Fahey’s download permissions](https://www.behindthecurtain-northkorea.com/onlineresources) · [Published VOK recording and notes](https://shortwavearchive.com/archive/voice-of-korea-interval-signal-and-intro-july-13-2021)

Fahey’s 3205 and 6140 kHz October 4, 2022 MP3s were also downloaded and checked. Both are 16 kHz stereo. Their container durations are 245.664 and 348.768 seconds, respectively. He reports loss of digital lock. The 6140 file partially matches the motif near its beginning and contains a fragmented 1100 Hz tone near 74.4 seconds. The 3205 file has a different opening alignment and yielded no comparable strong motif match. This pair supplies ancillary historical reception evidence. [Publisher’s two DRM files](https://swling.com/blog/2022/10/mark-explores-north-korean-drm-broadcasts-over-shortwave/) · [Hashes and whole-file reference comparisons](templates.json)

The first reference survey measured the open players in the Interval Signals Online catalog. Its source-only results remain frozen. The **active controls** use alternative downloads published by Fahey and SRAA. The original MP3s are excluded from this repository. Reproduce the registered comparisons with the four files and hashes in the working manifest using NumPy, SciPy and FFmpeg. [Initial catalog](https://www.intervalsignals.net/Countries/korea_north.htm) · [Working manifest](working-controls.json) · [Separate hour-pip transfer test](../hour-pips/README.md)

```sh
s=examples/dec01/direct-acoustics/march-signon/reference
OPENBLAS_NUM_THREADS=1 python -B "$s/check_working.py" \
  work/dec02-spectrum/march-signon/references work/signon-reference-check.json
cmp work/signon-reference-check.json "$s/working-check.json"
```
