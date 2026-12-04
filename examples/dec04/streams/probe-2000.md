# Koryo Front probe, 2026-12-04 20:00–22:30 UTC: does a stream carry the DRM programme? (development)

**This is development work and decides nothing.**
- It follows [PLAN.md](PLAN.md). The recordings are development data in `work/streams/probe-2000/` and are not
  committed. None of them may be used in a later registered test.
- Several of the analyses below were chosen after the data were seen, and each one is marked. The plan fixed
  only the first: per-segment comparisons with its reading rules.
- KST = UTC + 9 h. Lags L are stream time (the segment's program date-time, PDT) minus reference time, as in
  the plan. The stream stamps run ahead of the local receive time: KCBS-3 and Pyongyang FM by about 147 s,
  KCBS by about 17 s.

## In short

- **Q-DRM: in stretches, not continuously.**
  - **22:01:32–22:26:00 UTC (07:01–07:26 KST): the DRM carried the KCBS-3 stream's programme at almost the
    same moment.**
    - In the stronger post-hoc matcher, 36 of the 37 received windows in this span match at
      L = 174.5–176.9 s, in five lag epochs.
    - The two receivers give the same lag to about 1 ms.
    - The permutation p is 0.001, the smallest that 1,000 draws allow.
  - **20:05–21:19 UTC (05:05–06:19 KST): the DRM matched neither KCBS-3 nor Pyongyang FM live.** Reception
    was comparable: 58 received windows, 11 of them with at least 40% good frames, and no window matched.
    The DRM did air single recorded items that Pyongyang FM or KCBS-3 aired at other times.
  - **19:59–20:04:** the opening of the broadcast day, which KCBS-3 and Pyongyang FM share; the DRM matches
    it too.
  - **21:19–22:01:** no DRM was decodable, so when the DRM joined the KCBS-3 programme is not known.
- **Q-AM: 6100 kHz matched no stream continuously.**
  - From 22:05:13 to 22:28:19 it carried the KCBS-3 programme about two minutes after KCBS-3 (L = 56.34,
    then 55.80 and 55.92 s).
  - At other times it shared shorter stretches (up to about 7 minutes) with KCBS-3 or Pyongyang FM, at lags
    from about −58 to +60 min.
  - **The KCBS stream carried no programme at all** (a constant −61 dBFS idle floor), so the expected
    KCBS match could not be tested.
- **The DRM against the 6100 kHz AM directly, with no stream involved:** the AM ran 118.69 s, then 120.95 s and
  120.98 s, behind the DRM. This closes with the two stream lags to within 3 ms.
- **On the report that the DRM carries the third programme.**
  - **It fits 22:01–22:26 UTC.** In that span the DRM aired the KCBS-3 programme within a few seconds of
    KCBS-3 itself; the lag moved over 2.4 s from item to item. 6100 kHz aired the same programme about two
    minutes later.
  - **It is not a full-time relay.** For about an hour (05:05–06:19 KST) the DRM carried a programme found on
    neither stream live.
  - **This does not contradict the DRM's label** (조선중앙제2라지오방송, the second programme): a channel can
    share a programme for part of the day.
  - This is one morning, and the network structure behind it is not known.

## What was recorded (UTC)

| source | JL1EDU | Edogawa | note |
|---|---|---|---|
| 6140 kHz I/Q (DRM) | 19:59:33–22:30:01, 9 files; the first is 80 s | 19:59:33–22:30:02, 16 files | Edogawa dropped or refused connections at 20:39–20:47 and at 21:07 |
| 6100 kHz I/Q (AM) | 19:59:33–22:30:01, 9 files | 19:59:34–22:30:02, 16 files | the same Edogawa drops; JL1EDU dropped at 22:10:33. Seven Edogawa files (both bands) hold no data |
| KCBS stream | PDT 19:58:54–22:30:24, 1,515 segments | | no programme (idle floor at −61 dBFS) |
| KCBS-3 stream | PDT 20:01:10–22:32:34, 1,514 segments | | programme in every minute |
| Pyongyang FM stream | PDT 20:01:22–22:32:34, 1,512 segments | | programme in every minute |

- **No stream has a gap.** None skips a sequence number. PDT steps equal EXTINF to within 1 ms, and the decoded
  length equals the PDT span.
- **DRM reception was poor for most of the session.** Good slots overall were 0.8–22% per file. Only 104
  windows of 19.2 s have at least 20% good slots (the "informative" rule of Addendum A). Most of them fall
  at 19:59–20:16, 20:37–20:59 and 22:01–22:26.

## Methods, and what was fixed when

1. **Per-segment comparison** (fixed in the plan, run live by `analyse_probe.py`):
   - log-envelope, 19.2 s windows, ±300 s;
   - common-shift mean against a time-reversed null;
   - the plan's readings: "carrying", "shared stretches" or "no match".
2. **Whole-session search** (named in the plan; the tool, `session_search.py`, was committed at 20:33 during
   the session):
   - every segment of one receiver on one time grid, ±9,000 s;
   - 24 searches: DRM, AM envelope and AM coherent on −55 Hz, against each stream; DRM against AM; and two
     receiver controls.
   - **Fixed after the run:** the DRM-against-DRM control first gave a correlation of 10,414. A silent
     stretch of a DRM render makes the target window flat, and the normalisation divided by about zero.
     Flat target windows are now unusable in `session_search.py` and in `compare_envelopes.py`. That control
     was rerun. No other stored value changes: no stored correlation anywhere exceeds 1.
3. **Addendum A** (post hoc, committed at 22:32 after one DRM segment was seen): `drm_lag_cluster.py`. A
   lag-cluster reading on windows with at least 20% good slots.
4. **Four independent checks** (post hoc, after the results above; `probe-2000/checks/`). Each wrote its own
   code and used its own features, and none imported the repository's comparison scripts:
   - `drm-kcbs3`: DRM against KCBS-3, 24-band log-mel on good frames only, with a permutation null;
   - `am-kcbs3-drm`: 6100 against KCBS-3, and DRM against 6100 directly;
   - `timing`: the DRM counter clock, the cross-receiver DRM, and the stream clocks around each lag step;
   - `streams`: the three streams against each other, and their levels.
5. **A session-wide sweep** (post hoc, `checks/session-wide/`) with the `drm-kcbs3` matcher, made
   non-circular:
   - every informative DRM window against all of KCBS-3 and all of Pyongyang FM;
   - for each window, its best lag anywhere, and its best r in the near-live band L = 172–180 s;
   - a per-window null: the best r in 8 s lag bands at 400 random positions at least 600 s away.

## Results

### The DRM against KCBS-3

**Lag epochs.** These are from the `drm-kcbs3` check, at fine resolution (1 ms hop), as medians.

| DRM UTC | L (s) | windows | receivers |
|---|---|---|---|
| 22:00:56–22:02:03 | 175.308 | 1 (and 2 of 10 s) | both |
| 22:02:22–22:03:01 | 174.539 | 2 | both |
| 22:03:14–22:14:08 | 175.025 | 8 | both |
| 22:15:03–22:21:34 | 176.748 | 13 | both |
| 22:21:44–22:26:14 | 176.905 | 10 | Edogawa (and JL1EDU from 22:23:56) |

- **Matched windows:**
  - In 19.2 s windows, 34 of 35 informative windows land on these lags (r 0.74–0.92, median 0.90). The
    exception is one window at an item junction (22:14:40).
  - In 10 s windows, 68 of 70 do.
- **Nulls:**
  - Against random circular shifts of the stream (1,000 draws), the largest cluster of best lags within
    0.2 s has a 99th percentile of 2–3 windows. The observed clusters are 6–46 windows (by receiver and
    window length), so p = 0.001 in all six groups.
  - Against the time-reversed stream, the best r has a median of 0.31.
- **Both receivers:** at the same UTC, the lags agree to a median of 0.15 ms. The two receivers' DRM payloads
  are identical at offset 0, and at no other offset within ±60 s.
- **The session-wide sweep** gives the same picture over the whole morning:

| UTC | informative windows | live (L 174.4–177.0 s, p ≤ 0.01) | median best r, near-live band | good slots (median, max) |
|---|---|---|---|---|
| 19:59–20:02:30 | 5 | 2 (176.39, 176.43) | 0.46 | 0.26, 0.33 |
| 20:02:30–20:05 | 2 | 0 | 0.33 | 0.23, 0.26 |
| 20:05–21:19 | 58 | **0** | 0.13 | 0.23, 0.50 |
| 21:19–22:01 | 1 | 0 | 0.12 | 0.20 |
| 22:01–22:26:30 | 37 | **36** | 0.90 | 0.31, 0.47 |
| 22:26:30–22:31 | 1 | 0 | 0.10 | 0.28 |

**At 20:02–20:04** two DRM windows match Pyongyang FM at L = 178.54 and 179.56 s (r 0.91 and 0.93). That is
the shared broadcast-day opening, where KCBS-3 and Pyongyang FM carry the same items at offsets of −4.0 to
+1.9 s from each other.

**At 20:05–21:19** the DRM carried something else. JL1EDU's eight windows at 20:05:30–20:07:44 had 40–50% good
slots, better than most matched windows later. Their best r against either stream, at any lag, was 0.18–0.55,
at scattered lags.

**Shared items in that hour, in stream-stamp lags.** Subtract about 177 s for the time on air.
- **Pyongyang FM:**
  - +2,210.26 s at 20:38, in one window on each receiver (r 0.92);
  - +5,805.50 s at 20:52–20:55, in five windows on both receivers (r 0.82–0.87);
  - +6,523.66 s at 20:15:32–20:15:52 (Edogawa, two windows, r 0.84–0.87).
- **KCBS-3:** −281.67 s at 20:56:12–20:56:31 (JL1EDU, two windows, r 0.92 and 0.60).
- **Unconfirmed single windows** reach r 0.90–0.93 at +2,814.79 s (20:46:36) and +3,628.63 s (21:18:02)
  against KCBS-3. The best r over a whole stream has no null of its own, and single windows with pauses can
  match by chance.

The confirmed ones repeat across windows or receivers. They look like recorded items reused across channels,
not a relay.

**The plan's own readings miss most of this.**
- Per segment, no DRM segment reads "carrying". Only the two segments at 22:01 and 22:08 read "shared
  stretches": JL1EDU has one stretch of 3 windows; Edogawa has five stretches at 175.01, 176.73 and 176.89.
- Over the whole session, Edogawa DRM against KCBS-3 has its common-shift peak at **L = 176.74 s** over
  ±9,000 s (0.055, against a reversed-null maximum of 0.041), with one stretch. JL1EDU reads "no match".
- **Addendum A** reads "DRM shares the stream programme" for Edogawa 22:08 only:
  - 8 of 22 informative windows lie within ±0.1 s of 176.73; the null has 1.
  - JL1EDU 22:01 has 3 of 13 (no lag cluster), and every other segment has at most 2.
- **Why they miss it.** A keyed render is silent where reception failed, so most windows are mostly silent.
  The single 300–3400 Hz log-envelope also tracks the gaps more than the speech. Masking to good frames and
  using a log-mel feature recovers r of about 0.9 in the same windows.

### 6100 kHz AM against the streams

**Matches.** Each row is a shared stretch: at least 3 consecutive windows at one lag, from the whole-session
search (envelope), with times as AM UTC.

| AM UTC | stream | L (s) | receivers | reading |
|---|---|---|---|---|
| about 20:00–20:05 | KCBS-3 and Pyongyang FM | KCBS-3 +179.0, then +185.2; Pyongyang FM +182.2 | both (stretches on JL1EDU) | the shared broadcast-day opening |
| 20:14–20:17 | KCBS-3 | +155.39 | Edogawa | one item |
| 20:41–20:47 | Pyongyang FM | +3,143.82, then +3,152.29 | both | an item Pyongyang FM aired about 49 min later |
| 21:18–21:25 | KCBS-3 | +38.86 | both | about 7 minutes, about 2.4 min after KCBS-3. JL1EDU's +39.81 is a 0.945 s clock fault, below |
| 21:22–21:24 | KCBS-3 | +3,593.1 | Edogawa | the same material, aired again by KCBS-3 3,554.24 s later |
| 21:29–21:33 | KCBS-3 | −2,603.68 | JL1EDU | one item |
| 21:50–21:57 | Pyongyang FM | +202.23 | both | about 7 minutes |
| **22:05:13–22:16:19** | **KCBS-3** | **+56.340** | both, 32 of 32 windows each | continuous |
| 22:16:19–22:17:04 | none | | | about 45 s found nowhere in KCBS-3 |
| **22:17:04–22:23:45** | **KCBS-3** | **+55.800** | both | continuous |
| 22:17–22:23 | KCBS-3 | −3,498.44 | both | the same material, aired by KCBS-3 3,554.24 s earlier |
| **22:23:45–22:28:19** | **KCBS-3** | **+55.925** | both | continuous, then the match ends |

- **The values** are those of the `am-kcbs3-drm` check (log band energies, both receivers). Within each segment
  the lag drifts by about −0.5 ms/min.
- **No KCBS-3 match** within ±300 s from 21:33 to 22:05.
- **KCBS-3 repeats material 3,554.24 s (59.2 min) apart.** The pairs of lags are:
  - AM at 21:22–21:24: +38.86 and +3,593.1 s;
  - AM at 22:17–22:23: +55.80 and −3,498.44 s;
  - DRM at 22:16–22:20: +176.74 and −3,377.49 s.

  After 22:28:19 the AM matches KCBS-3 only at lags that change from window to window, each paired with a peak
  3,554.24 s earlier.
- **The coherent detector on −55 Hz** gives the same stretches as the envelope. It cannot separate the
  carriers (see the [test window](test-1750.md)).

### The DRM against the 6100 kHz AM directly

The lag here is AM time minus DRM time (`am-kcbs3-drm` and `timing` checks).

| DRM UTC | AM − DRM (s) | stream lags it should equal |
|---|---|---|
| 22:03–22:13 | +118.687 | 175.025 − 56.340 = 118.685 |
| 22:15–22:21:31 | +120.947 | 176.748 − 55.800 = 120.948 |
| 22:21:50–22:26 | +120.982 | 176.905 − 55.925 = 120.980 |

- **Above chance:** the Edogawa DRM beats the reversed-AM null in 22 of 22 windows against either receiver's
  AM, and the JL1EDU DRM in 9 of 13.
- **The whole-session search** (envelope, ±9,000 s):
  - Edogawa's best common shift is +120.94 s, but only at the null level (0.035 against 0.036).
  - Its most common per-window best lag is the 121.0 s bin: 8 windows, or 10 with the −55 Hz detector.
  - It finds no DRM–AM lag anywhere else in the session.

### Timing

- **No recording or transport clock steps** at any lag change:
  - **DRM counter clock:** the minute ticks of the transmitter's own SDC time come 107.2–108.4 s after the
    counter-rule time, on both receivers all evening.
  - **I/Q timestamps:** clean, apart from the one fault below.
  - **Streams:** no PTS gap, a 1,920-tick packet step throughout, decoded samples equal to EXTINF, and a steady
    PDT-minus-receive offset.
- **Every lag step falls at a pause between programme items**, and at the same content time on all three
  paths:

| content time (KCBS-3 PDT) | DRM − stream step | AM − stream step | AM − DRM step |
|---|---|---|---|
| about 22:05 | −0.77 s (175.31 → 174.54) | (no AM match yet) | |
| about 22:06:00 | +0.48 s (174.54 → 175.03) | (the AM match begins) | |
| about 22:17:16–22:17:50 | +1.722 s | −0.54 s | +2.259 s |
| 22:24:39–22:24:45 (a 3–4 s silence) | +0.157 s | +0.127 s | +0.032 s |

- **So the three paths are not fixed-delay copies of one feed.** At least two of them change their timing at
  item junctions, by up to about 2 s. The relative lags cannot say which path moved.
- **One receiver fault.** JL1EDU's 6100 kHz file from 21:00:58 lost about 0.945 s of samples at 21:12:06–08:
  its timestamps jump by a net 0.945 s while the sample count runs on without a break (the receipt lists six
  jumps). For the rest of that file its AM time is 0.945 s early.
- **How the paths line up in time:**
  - The stream reaches us about 30 s after the DRM. Its stamps lead the receive time by about 146.8 s, and
    176.75 − 146.8 ≈ 30.
  - In the test window, 6100 kHz AM matched KCBS-3 at L = +181.19 s. If that AM was live, the DRM's
    174.5–176.9 s puts the DRM about 4–7 s later on air, which is in the range of DRM coding delay.
  - That anchor is rough. At the 20:00 opening the same AM matched KCBS-3 at +179.0 to +185.3 s and Pyongyang
    FM at +181.2 to +182.2 s.

### The streams against each other

- **KCBS:** idle all session (−61 dBFS, stationary, identical channels).
- **KCBS-3 and Pyongyang FM** share a segment clock (same PDT for the same sequence number) but carry different
  programmes. The exceptions:
  - the broadcast-day opening, KCBS-3 PDT 20:02:52–20:08:37, at offsets of −0.19, +1.86, −3.99 and −3.09 s
    that change at item boundaries;
  - a 5–10 s item at HH:02:53–HH:03:03 each hour.
- **Neither matches KCBS anywhere** in ±600 s.

## What this does and does not show

- **Shows, on one morning:**
  - The DRM carried the KCBS-3 stream's programme near-live for at least 25 minutes (07:01–07:26 KST).
  - For at least an hour before that (05:05–06:19 KST), with usable reception, it did not.
  - 6100 kHz carried the same programme two minutes behind KCBS-3, from 07:05 to 07:28 KST.
- **Does not show:**
  - **Whether the DRM is "the third programme".** The label says second programme. The DRM carries its own
    programme at some hours, and KCBS-3's at others. Whether this is a scheduled relay (for example, a morning
    programme carried by several networks) or a change of feed is not known.
  - **Anything about KCBS's own programme.** The KCBS stream was idle. 6100 kHz is taken as KCBS here, but two
    carriers were on 6100 kHz in the test window and the detectors cannot separate them.
  - **Whether Koryo Front's labels are right.** "KCBS-3" is the site's label, not checked here.
  - **When the DRM joined KCBS-3.** There was no usable DRM at 21:19–22:01.
- **Selection:**
  - The near-live band (172–180 s) and the matcher came after the 22:01–22:26 match had been seen.
  - The 20:05–21:19 "no match" reading uses the same matcher and band, which favours finding a match.
  - The per-window nulls and the permutation null are fixed only for this analysis. With 104 windows, a p
    floor of 0.0025 and r ≈ 0.9 against null 99th percentiles of 0.16–0.49, chance does not explain the
    22:01–22:26 run. It does not make the analysis confirmatory.

## What it changes

Nothing registered. Listener v3 stays frozen.

**KCBS-3 as a reference.** Under PLAN.md, a stream that carries the DRM programme becomes the candidate
reference for a new capture test. KCBS-3 carried it here, but only part of the time, and at a lag that steps
by up to 1.7 s at item junctions. A protocol that used it would need these, all fixed in advance:
- a per-window carriage check, with this matcher, its near-live band and its null;
- a local lag search of about ±2 s for each window;
- recording hours chosen before any data: here, 22:00–22:30 UTC worked.

The protocol would need to be registered before fresh sessions are recorded, as the plan says.

**More development recordings** at other hours would show:
- when the DRM carries KCBS-3 and when not, including 21:19–22:01 UTC;
- whether 07:00–07:30 KST repeats on other days.

## Files

- **This note:** `probe-2000.md`.
- **Outputs**, copied from `work/streams/probe-2000/`:
  - `probe-2000/cmp/`: per-segment comparisons, and `summary.jsonl`;
  - `probe-2000/session/`: whole-session searches;
  - `probe-2000/cluster/`: Addendum A readings.
- **Independent checks:** `probe-2000/checks/`. Scripts and small outputs from the four checks and the
  session-wide sweep. Feature files are not kept. The scripts' paths point at this folder; they were run from a
  scratch copy of it.
- **Scripts:** `analyse_probe.py`, `session_search.py` (flat-window guard added after the run) and
  `drm_lag_cluster.py`.
