# December 5 daytime probe, 02:12–02:31 UTC (11:12–11:31 KST): DRM on air, not decodable from Japan (development)

**Development data; decides nothing.** The December 4 handoff asked for streams recordings at other hours.
`examples/dec04/streams/start_probe.sh 02:12:30 05:15 work/streams/probe-0212` recorded 6140 and 6100 kHz
on JL1EDU and Edogawa and the three Koryo Front streams. `analyse_probe.py` ran per segment. The probe was
stopped at about 02:31 UTC, because no 6140 kHz segment gave any DRM data and the per-segment receiver runs
were taking the CPU the labelling work needed.

| 6140 kHz segment | FAC CRC passed / observed | SDC CRC passed / observed | KCBS data units |
|---|---|---|---|
| JL1EDU 02:12:34, 1,200 s | 81 / 512 | 0 / 194 | 0 |
| Edogawa 02:12:34, about 340 s before a drop | 6 / 97 | 0 / 38 | 0 |
| Edogawa 02:19:50, about 500 s | 69 / 342 | 0 / 126 | 0 |
| Edogawa, eight short files 02:18–02:19 (reconnects) | 0 / 0 | 0 / 0 | 0 |

- **The DRM was on air.** Service `A00002` is the one identifier repeated in every segment's passing FAC
  blocks. The other identifiers (`B9EEAA`, `5B8000`, `7B7095`, `F467B8`) each appear once and fit
  CRC false passes.
- **Reception was too weak to decode.** At most 16% of FAC blocks and no SDC block passed. No data unit
  passed its CRC, so there was nothing to key or to compare with the streams.
- **Reading.** Midday 6140 kHz reception in the Tokyo area is not usable with these receivers. Further
  streams probes should use the KST night and early morning, when sessions 2–4 and the December 4 probe
  had reception, or a receiver nearer the transmitter. The Korean KiwiSDR of the March recordings
  (`hl5ntr`) could not be reached from this container: plain HTTP on port 8073 is refused.
- The raw files stay in this container (`work/streams/probe-0212/`, 1.3 GB) and are not packed.
