# Dating the original 6140 kHz IQ recording

Search for the original `6140you.wav` programme on **November 26, 2026, around 08:47–08:53 UTC**. The date and minute have two independent lines of support. Six other UTC-labelled IQ captures place its first native word near 08:47. Inside the actual attachment, Adobe Audition records document creation at 08:47:03 UTC that day and saving at 08:52:38 UTC. These are editor events. The recording contains no GPS or receiver timestamp for sample zero. [Original WAV and metadata checks](provenance.md) · [Counter results](results.json)

| Event in the 316.534 s attachment | UTC search interval, rounded outward to seconds |
| --- | --- |
| First IQ sample | 08:46:56–08:47:22 |
| First recovered word, coordinate 2,627,422,500 | 08:47:00–08:47:21 |
| End of IQ | 08:52:12–08:52:38 |

These bounds enclose every fit obtained by dropping one complete anchor date. They assume a continuous transmission counter with instantaneous rate within 50 parts per million of nominal, the stated source timestamp tolerances and up to 1.2 s uncertainty at each recording edge. They have no unconditional civil-clock guarantee. The first and last accepted ticks are 783 ticks apart. Including the last tick gives a span of 313.6 s, with gaps in reception. The remaining 2.934 s can fall before acquisition or after the last accepted tick. [Input geometry and held-date predictions](results.json)

## Calibration

Each timed capture supplies the first and last native 400 ms units with all four packet checks accepted, or the first and last complete CRC-accepted units in the published station archive. A tick equals three times the service counter plus the phase. Twenty 20 ms words share one tick. No payload fields or audio samples enter the clock calculation. Named source WAVs use a one-second filename tolerance. Edogawa station packet timestamps use 1 ms rounding and sample-clock tolerance conditional on the station's reported civil time. Two frequencies in the same November 27 session count once. The member 3205 kHz file in issue 4 has its own time inferred from the Edogawa capture and adds no independent anchor. [Anchor paths, hashes, timestamps and coordinates](anchors.json) · [Member-clock derivation](../../../../nov28/member-3205-20min/timing.json)

| Independently timed IQ session | First complete tick | Last complete tick | Capture time outside native span |
| --- | ---: | ---: | ---: |
| March 16 19:53:42 UTC, 3205 kHz | 76,391,949 | 76,394,214 | 3.723 s |
| November 15 10:58:00 UTC, 3205 kHz | 129,014,772 | 129,015,263 | 3.093 s |
| November 27 06:17:22 UTC, 3205 kHz | 131,564,664 | 131,564,729 | 3.600 s |
| November 27 13:17:09 UTC, 3205 kHz | 131,627,640 | 131,632,079 | 7.381 s |
| November 28 00:02:45.823 UTC, Edogawa 6140 kHz | 131,724,468 | 131,724,909 | 3.200 s |
| November 28 13:00:02.407 UTC, Edogawa 6140 kHz | 131,841,057 | 131,841,348 | 3.200 s |

At nominal rate the observed span is 0.4 seconds times the inclusive tick count. For each anchor, its first tick can start anywhere in the unused recording duration allowing for edge latency, label precision and local rate error. Propagating this interval in either direction allows the rate to vary within the selected limit. Every pair of source intervals has to be mutually reachable. The minimum compatible limit was **15.23 ppm**. Using all dates, the 50 ppm fit gave 08:47:00.355–08:47:16.072 UTC for the target word. A 20 ppm limit gave 08:47:04.646–08:47:13.748 UTC and 250 ppm widened it to 08:46:44.846–08:47:31.560 UTC. The 50 ppm choice is an engineering allowance. The transmitter oscillator specification is unknown. These six observations cannot distinguish oscillator drift from receiver clock offsets or bound station delays that vary outside the assumed edge allowance. [Interval calculation and sensitivity](date_counter.py) · [Measurements](results.json)

In four leave-one-date-out folds, all six predictions intersected their respective held capture intervals. Predicting March from November alone gave a 35-minute window. A single fixed nominal counter epoch extrapolated from March misses the November recording by roughly 5½ minutes. Two more original March IQs confirmed the within-date clock but share the March receiver and date. The November 19 CS8 labels have no established UTC offset. The November 25–26 contributor dumps carry minute-resolution KST labels but are outside the UTC-labelled IQ set. These sources contributed no votes. [Independent three-capture March check](extra-march.json) · [November 19 time provenance](../../../../dec01/direct-acoustics/nov19-duet/received-period/time-sources.md)

Cold decoder starts and changes in carrier frequency do not change received counter identities. The November 28 13:00 Edogawa peer has a continuous timestamped acquisition. The simultaneous Yokohama recorder reconnected with a 3.56 s gap between files. Concatenating the latter files would introduce a false timing measurement. None of the observed November anchors requires a counter reset. A reset, a counter reuse, an edited IQ gap, or a larger unknown receiver-clock offset during unobserved time would prevent interpreting these intervals as absolute bounds. [Yokohama gap ledger](../../../../nov28/yokohama-1300/results/sample-ledger.json) · [Edogawa capture seal](../../../../nov28/yokohama-1300/results/peer/capture-seal.json)

## Independent reference search

The public Internet Archive catalogue returned 15 daily KCBS-2 items dated November 9 through 23. A direct metadata lookup for November 26 returned no item. The same lookup for November 19 returned its broadcast entry. The November 15 archive exists for the other user attachment. The original 6140 kHz release WAV is the same file as the attachment, the alternate `6140.wav` has different Adobe document identifiers and a November 27 creation date, and the known 6100/6140 kHz simultaneous pair carries different native coordinates. No independently recorded audio covering this November 26 window has been established. [Exact catalogue query](https://archive.org/advancedsearch.php?q=identifier%3Akcbs2.2026-11%2A&output=json) · [November 26 metadata](https://archive.org/metadata/kcbs2.2026-11-26) · [November 19 control](https://archive.org/metadata/kcbs2.2026-11-19) · [Catalogue and source audit](provenance.md)

Run `python -B date_counter.py` here to reproduce the fit from the included metadata. To regenerate that metadata, run `collect.py` in the project Python environment with the published WAVs, station archives and existing native receiver receipts listed in `anchors.json`. The timing calculation and catalogue check are offline work. Single-IQ playback uses neither.
