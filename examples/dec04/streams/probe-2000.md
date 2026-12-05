# Koryo Front probe, 2026-12-04 20:00–22:30 UTC: does a stream carry the DRM programme? (development)

**This is development work and decides nothing.**
- It follows [PLAN.md](PLAN.md). The recordings are development data. They are not in the code tree; part of
  them is on the data branch `data-dec04-streams` (see Files). None of them may be used in a later registered
  test.
- Several of the analyses below were chosen after the data were seen, and each one is marked. The plan fixed
  only the first: per-segment comparisons with its reading rules.
- An adversarial review (three fact-checkers, three critics) was applied. The re-checks it prompted are
  marked "after the review".
- KST = UTC + 9 h. Lags L are stream time (the segment's program date-time, PDT) minus reference time, as in
  the plan. The stream stamps run ahead of the local receive time: KCBS-3 and Pyongyang FM by about 147 s,
  KCBS by about 17 s.

## In short

- **Q-DRM: in stretches, not continuously.**
  - **22:00–22:26:18 UTC (07:00–07:26 KST): the DRM aired the KCBS-3 stream's programme near-live**, at
    L = 174.5–176.9 s. That is about 30 s before the KCBS-3 stream reached us. If 6100 kHz was live at the 20:00
    opening (about 3 s) or in the test window (4–7 s), the DRM ran a few seconds after KCBS-3 on air; that is
    not shown.
    - In the stronger post-hoc matcher, 36 of the 37 informative windows (at least 20% good slots) match. They
      come from both receivers and cover 10.1 min of distinct air time, with gaps of at most 3.4 min. In 13 of
      the 15 gaps the lag is the same on both sides; the other two hold lag steps.
    - 29 of those windows have their best lag over the whole stream (about 9,065 s of lags) within the same
      2.4 s (174.54–176.90 s), and 7 more 3,554.24 s from it. That is far beyond chance wherever such a band
      falls.
    - After the review, 35 of 36 weaker windows (10–20% good slots) also match, with none against Pyongyang FM.
      They move the first matched window back to 22:00:02–22:00:41 (07:00 KST). The join itself lies between
      21:51:24, a window that matched nothing, and 22:00:41.
    - The lag ranged over 2.4 s (174.54–176.91 s), stepping by up to 1.7 s at item junctions. At one junction
      (22:14:24–22:14:56) the DRM, with good reception, carried neither KCBS-3's material nor 6100 kHz's for
      about 30 s.
    - The match ends at 22:26:18 UTC with good reception. That is the point in the programme (stream time
      about 22:29:15) where 6100 kHz's match also ends, two minutes later.
    - The two receivers decode the same signal, so their agreement (within 3 ms, median 0.6 ms) is a timing
      check, not a second sample.
  - **21:17:50–21:24 UTC (06:17–06:24 KST): the DRM aired a recorded item that KCBS-3 also aired, at
    L = 74.40 s.**
    - The match is in five windows on both receivers (r 0.67–0.90). It was found after a reviewer pointed at it.
    - The item lasts about 7 minutes. KCBS-3 aired it twice, 3,554.24 s apart; 6100 kHz and the DRM aired it
      twice as well. The second airings fall in the near-live span (22:15–22:22 on the DRM).
    - Here the KCBS-3 stream reached us about 72 s before the DRM aired the item. So against KCBS-3, the DRM
      ran about 102 s later than at 22:00.
  - **20:05–21:17 UTC (05:05–06:17 KST): no near-live match wherever reception allowed a test.**
    - There are about 17 minutes of informative windows (20:05–20:16 and 20:38–20:59, and one window at
      21:17:05), and 31 more weak windows.
    - None matched either stream at the 22:00 lags, and none matched like 22:00 (r ≈ 0.9 at a stable lag)
      anywhere within ±300 s, apart from one weakly supported shared item (at 20:56).
    - 20:16–20:38 and 20:59–21:17 have no informative window.
    - The DRM aired single recorded items that Pyongyang FM or KCBS-3 aired at other times. Each one repeats
      in consecutive windows at one lag.
  - **19:59–20:05:30:** the opening of the broadcast day, which KCBS-3 and Pyongyang FM share. The DRM matches
    it too.
  - **21:24–22:00:** one informative window (21:44:53) and nine weak ones. None matched.
- **Q-AM: 6100 kHz matched no stream continuously.**
  - From 22:05:13 to 22:28:19 it carried the KCBS-3 programme about two minutes after KCBS-3 (L = 56.34, then
    55.80 and 55.92 s), apart from 45 s at 22:16:19–22:17:04. This includes the plan's only "carrying" reading
    (Edogawa's AM segment at 22:10:23).
  - At other times it shared shorter stretches (up to about 7 minutes) with KCBS-3 or Pyongyang FM, at
    stream-stamp lags from about −43 to +60 min. The −55 Hz detector adds one more, on Edogawa only, at +102 min
    (unconfirmed: JL1EDU's windows then do not show it).
  - **The KCBS stream carried no programme at all** (a constant −61 dBFS idle floor), so the expected KCBS
    match could not be tested.
- **The DRM against the 6100 kHz AM directly, with no stream involved:** at 22:03–22:26 the AM ran 118.69 s,
  then 120.95 s and 120.98 s, behind the DRM. This closes with the two stream lags to within 3 ms. At 21:18 the
  stream lags imply about 35.5 s.
- **On the report that the DRM carries the third programme.**
  - **It is consistent with 22:00–22:26 UTC, but that span does not single out the third programme.**
    - The DRM aired the same programme as the KCBS-3 stream, item by item, within a few seconds.
    - 6100 kHz (taken as KCBS) aired it too, two minutes later.
    - At one junction the DRM did not carry KCBS-3's material for about 30 s. At 07:26:18 KST it left KCBS-3 at
      the same point in the programme where 6100 kHz left it.
    - 6100 kHz did not carry the first three minutes: its match begins at the content junction near 22:06
      (AM 22:05:13), while the DRM's begins by content 22:03.
    - KCBS-3 and Pyongyang FM show the same kind of offsets during the broadcast-day opening they share.
    - So a programme that several channels air in this half hour, each joining or leaving at item boundaries,
      fits at least as well as a relay of the third programme.
  - **None of the three paths is a fixed-delay copy of another.** Between the two airings of the repeated
    item, the DRM's lag against KCBS-3 changed by about 102 s and 6100 kHz's by about 17 s. So the AM − DRM
    offset changed by about 85 s: 35.5 s at 21:18, from two lags against the same KCBS-3 airing (so the
    stream's own timing cancels), and 120.9 s measured directly at 22:15.
  - **It is not a full-time relay.** In the tested windows of 05:05–06:17 KST the DRM carried a programme
    found on neither the KCBS-3 nor the Pyongyang FM stream live. Whether that was its own programme or KCBS's
    could not be tested.
  - **This does not contradict the DRM's label** (조선중앙제2라지오방송, the second programme): a channel can
    share a programme for part of the day.
  - **The day before was different.** On December 3 at 22:21–22:30 UTC, the DRM aired a recorded item that
    6100 kHz had aired 260 s earlier ([capture results](../../dec03/capture/results.md)). At the same clock time
    on December 4, 6100 kHz ran 121 s behind the DRM.
  - This is one morning. "KCBS-3" is the stream site's label, not checked here, and the network structure is
    not known.

## What was recorded (UTC)

| source | JL1EDU | Edogawa | note |
|---|---|---|---|
| 6140 kHz I/Q (DRM) | 19:59:33–22:30:01, 9 files; the first is 80 s | 19:59:33–22:30:02, 16 files | Edogawa dropped at 20:44:45 and lost about 75 s up to 20:47:21; a reconnect timed out at 21:07 (21 s lost) |
| 6100 kHz I/Q (AM) | 19:59:33–22:30:01, 9 files | 19:59:34–22:30:02, 16 files | Edogawa: the same 20:44–20:47 drops, and drops of about 5 s at 20:49:55 and 22:12:13; no 21:07 drop. JL1EDU: also at 22:10:34. Seven Edogawa files (both bands) hold no data |
| KCBS stream | PDT 19:58:54–22:30:24, 1,515 segments | | no programme (idle floor at −61 dBFS) |
| KCBS-3 stream | PDT 20:01:10–22:32:34, 1,514 segments | | programme in every minute |
| Pyongyang FM stream | PDT 20:01:22–22:32:34, 1,512 segments | | programme in every minute |

- **No stream has a gap.** None skips a sequence number. PDT steps equal EXTINF to within 1 ms, and the decoded
  length equals the PDT span.
- **JL1EDU's connection closed** at 20:00:53, 21:00:54 and 22:00:55 on both bands. Each lost about 4 s, like an
  ordinary file change.
- **DRM reception was poor for most of the session.** Good slots were 0.8–22% of each file's decoded span
  (0.5–16% of its recorded time). Only 104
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
   - **The rerun control still fails.**
     - Its common-shift peak over ±9,000 s is at 0 s, the right offset. But at 0.060 it does not clear the
       reversed-null maximum (0.061), and only 1 of 204 windows has its own best lag there.
     - It reports stretches at −1,084 to −3,812 s with r up to 0.997. All 19 windows in them have no good slots
       on either receiver. They match the renderer's low-level fill (about −64 dBFS), which is the same in both
       renders and repeats. The fill is not digital silence, so the flat guard keeps it. Fill cannot match a
       stream in this way.
     - So this control says little about the DRM-against-stream searches. Their weakness is shown by the
       log-mel check below.
     - The `timing` check (payload comparison) is the working control.
3. **Addendum A** (post hoc, committed at 22:32 after one DRM segment was seen): `drm_lag_cluster.py`. A
   lag-cluster reading on windows with at least 20% good slots.
4. **Four independent checks** (post hoc, after the results above; `probe-2000/checks/`). Each wrote its own
   code and used its own features, and none imported the repository's comparison scripts:
   - `drm-kcbs3`: DRM against KCBS-3, 24-band log-mel on good frames only, with a permutation null;
   - `am-kcbs3-drm`: 6100 against KCBS-3, and DRM against 6100 directly;
   - `timing`: the DRM counter clock, the cross-receiver DRM, and the stream clocks around each lag step;
   - `streams`: the three streams against each other, and their levels.
5. **A session-wide sweep** (post hoc, `checks/session-wide/sweep.py`) with the `drm-kcbs3` matcher, using
   linear (non-wrapping) correlation:
   - every informative DRM window against all of KCBS-3 and all of Pyongyang FM;
   - for each window, its best lag anywhere, and its best r in the near-live band L = 172–180 s;
   - a per-window null: the best r in 8 s lag bands at 400 random positions at least 600 s away.
6. **Re-checks after the review** (post hoc, `checks/session-wide/sweep300.py`, `sweep10.py`, `pick300.py`):
   - the same matcher on the 85 windows with 10–20% good slots, which the 20% rule had left out;
   - for every window, its best r within ±300 s (the plan's live-relay range), with a null from the best r in
     600 s lag bands at 400 random positions at least 600 s outside that range;
   - its best r in 8 s bands at 70–78 s and 3,624–3,632 s, the lags a reviewer pointed at, with the 8 s null.

## Results

### The DRM against KCBS-3

**Lag epochs.** These are from the `drm-kcbs3` check, at fine resolution (1 ms hop), as medians.
- **Windows:** the 19.2 s windows counted in the check's two segments (JL1EDU from 22:01, Edogawa from 22:08).
- **Receivers and spans:** from its 2 s lag track over all four segments that cover 21:49–22:30.

| DRM UTC | L (s) | windows | receivers |
|---|---|---|---|
| 22:00:02–about 22:00:30 | 176.05 | weak windows only (after the review) | Edogawa; JL1EDU's weak window at 22:00:14 gives 175.77 |
| 22:00:56–22:02:03 | 175.308 | 1 (and 2 of 10 s) | both |
| 22:02:22–22:03:01 | 174.539 | 2 | both |
| 22:03:14–22:14:08 | 175.025 | 8 | both |
| 22:15:03–22:21:44 | 176.748 | 13 | both |
| 22:21:45–22:26:19 | 176.905 | 10 | Edogawa (and JL1EDU from 22:23:56) |

- **Matched windows:**
  - In 19.2 s windows of the check's two segments, 34 of 35 informative windows land on these lags (r 0.74–0.92,
    median 0.90). The exception is one window at an item junction (22:14:40). For about 30 s there
    (22:14:24–22:14:56) the DRM, with reception like that of the matched windows, carried neither KCBS-3's
    material nor 6100 kHz's.
  - The sweep below adds two more segments and finds 36 of 37.
  - In 10 s windows, 68 of 70 do.
- **Nulls:**
  - Against random circular shifts of the stream (1,000 draws), the largest cluster of best lags within
    0.2 s reached at most 2–3 windows. The observed clusters are 6–46 windows (by receiver and window
    length). No draw reached 4 windows in any group (p < 0.001), but the six groups overlap, and the two
    segments were chosen after the match was seen.
  - A statistic that does not rest on the band's null: 29 of the 37 informative windows at 22:01–22:26 have
    their best lag over the whole stream (about 9,065 s of lags per window) within the same 2.4 s
    (174.54–176.90 s), and 7 more 3,554.24 s from it. An 8 s band fixed in advance would catch a uniformly
    spread best lag with chance about 0.001 per window. This band was set from these lags, but 29 of 37 inside
    2.4 s is far beyond chance wherever the band falls.
  - Against the time-reversed stream, the best r has a median of 0.31.
- **Both receivers, at the same UTC.** Both decode the same signal, so their agreement is a timing check, not a
  second sample.
  - In 22 common 10 s windows (22:08–22:20, leaving out the 22:14 junction), the lags differ by a median of
    0.6 ms and at most 2.9 ms. There is no systematic offset (median signed difference +0.15 ms).
  - The DRM payloads match at offset 0 (`timing` check): in 12 of 13 overlapping segment pairs every slot good
    on both is identical, and in the 13th 634 of 649 are. No payload matches at any other offset within
    ±60 s.
- **The session-wide sweep** gives the same picture over the whole morning:

| UTC | informative windows | live (L 174.4–177.0 s, p ≤ 0.01)* | median best r, near-live band | good slots (median, max) |
|---|---|---|---|---|
| 19:59–20:02:30 | 5 | 2 (176.39, 176.43) | 0.46 | 0.26, 0.33 |
| 20:02:30–20:05 | 2 | 0 | 0.33 | 0.23, 0.26 |
| 20:05–21:19 | 58 | **0** | 0.13 | 0.23, 0.50 |
| 21:19–22:01 | 1 | 0 | 0.12 | 0.20 |
| 22:01–22:26:30 | 37 | **36** | 0.90 | 0.31, 0.47 |
| 22:26:30–22:31 | 1 | 0 | 0.10 | 0.28 |

\* The live column's filter (L 174.4–177.0 s) was taken from the 22:01–22:26 lags after they were seen. One
window in the 20:05–21:19 row (21:18:02) matches KCBS-3 at 74.40 s, outside the band: the repeated item below.
- In the sweep's own near-live band (172–180 s), 3 of the 116 window–stream tests at 20:05–21:19 reach
  p ≤ 0.01, about the 1.2 expected by chance. None repeats in a neighbouring window.
  - Pyongyang FM at 179.09 s (20:05:30, r 0.51), the lag of the opening's Pyongyang FM matches;
  - Pyongyang FM at 172.05 s (20:07:44, r 0.21);
  - KCBS-3 at 179.69 s (20:45:58, r 0.57), whose best lag is about −2,577 s on both streams (−2,577.78 and
    −2,576.11 s).
- Calls with r below about 0.6 are not evidence of identity: the 8 s-band null also passes material that is
  merely similar.

**Weaker windows (after the review).** These are the same matcher on the 85 windows with 10–20% good slots,
with "near-live" meaning p ≤ 0.01 in the 172–180 s band:

| UTC | windows | near-live, KCBS-3 | near-live, Pyongyang FM | other matches |
|---|---|---|---|---|
| 19:59–20:05:30 | 3 | 1 (176.34 s, r 0.72) | 3 (178.19 and 179.57 s, r 0.72–0.87) | the opening |
| 20:05:30–21:17 | 31 | 1 (r 0.30) | 0 | four of the shared items below |
| 21:17–21:26 | 8 | 0 | 0 | the repeated item at 74.40 s, in 4 windows |
| 21:26–22:00 | 5 | 0 | 0 | none |
| 22:00–22:26:30 | 36 | **35** (r 0.50–0.94, median 0.87) | 0 | |
| 22:26:30–22:32 | 2 (one testable) | 0 | 0 | |

- **The matcher works at 10–20% good slots.** At 22:00–22:26 it finds 35 of 36 such windows against KCBS-3,
  and none against Pyongyang FM. The exception is the 22:14 junction.
- **They move the start of the near-live match back to 22:00.**
  - Edogawa 22:00:02: L 176.04 s, r 0.83. This window partly covers the hourly item that KCBS-3 and Pyongyang
    FM share (stream time 22:02:52–22:03:07). Against Pyongyang FM it gives r 0.59 (p 0.04).
  - JL1EDU 22:00:14: L 175.77 s, r 0.50.
  - From Edogawa 22:00:41 (175.30 s, r 0.67) the match is KCBS-3's alone.
  - The last earlier window, at 21:51:24, matched nothing; 21:51:43–22:00:02 has no window.

**At 20:02–20:05:30** DRM windows match Pyongyang FM at L = 178.54 and 179.56 s (r 0.91 and 0.93) and, in two
weak windows at 20:04:52–20:05:30, KCBS-3 at 182.67 s and Pyongyang FM at 179.57 s (r 0.86–0.87). That is the
shared broadcast-day opening, where KCBS-3 and Pyongyang FM carry the same items at offsets of −4.0 to +1.9 s
from each other.

**In the tested windows of 20:05–21:17** the DRM carried something else.
- **Reception was no worse where it counts.**
  - 15 of the 57 informative windows had at least the matched span's median of 31% good slots.
  - In the matched span, 8 of the 9 informative windows with under 26% good slots matched, and so did 35 of
    the 36 weaker ones.
  - In this hour the same matcher found the shared items below at r 0.78–0.93 in all but one window (0.60),
    so the renders here can be matched.
- **The windows cover about 17 of the 72 minutes** (20:05–20:16 and 20:38–20:59, and one window at 21:17:05),
  with 31 weaker windows in the same stretches. 20:16–20:38 and 20:59–21:17 have no informative window.
- **The first minutes are the tail of the opening.** JL1EDU's eight windows at 20:05:30–20:07:44 had 40–50%
  good slots. Their best r against either stream, at any lag, was 0.18–0.55, at lags that change from window
  to window. Against Pyongyang FM, six of them fall in the stream's PDT 20:04–20:11, the end of the shared
  opening (shared until KCBS-3 PDT 20:08:37), at r 0.18–0.23: similar material, not a relay.

**Relays at other delays (after the review).** The near-live band favours finding a relay at the 22:00–22:26
delay only. So each informative window also got its best r within ±300 s, with a null from 600 s bands far
away.
- **Against KCBS-3,** 12 of the 59 windows at 20:05:30–22:00 reach p ≤ 0.01, but only three have r ≥ 0.6:
  −281.67 s at 20:56:12 and 20:56:31 (a shared item below), and 251.0 s at 20:38:04 (r 0.62, a single window).
  The other nine have r 0.22–0.57, at lags that differ from window to window.
- **Against Pyongyang FM,** 11 reach p ≤ 0.01, all at r 0.18–0.51. Seven of them are in the tail of the
  opening.
- **Limits.** Nearby material is similar, so at low r this null is lenient. It is diluted where KCBS-3
  repeats an item an hour apart, as at 21:18 (p about 0.1 there).

**Shared items before 22:00, in stream-stamp lags.** Subtract about 177 s for the time on air. Each one repeats
in consecutive windows at one lag. A repeat on the other receiver at the same air time does not count, because
both receivers decode the same signal.
- **Pyongyang FM:**
  - +2,210.26 s at 20:37:42–20:38:20 (two consecutive windows on each receiver, r 0.81–0.92);
  - +5,805.50 s at 20:51:05 and 20:52:22–20:55:33 (13 windows: ten consecutive on JL1EDU, two on Edogawa and
    one at 20:51:05; r 0.78–0.92);
  - +6,523.66 s at 20:14:35–20:16:30 (Edogawa, five windows, r 0.84–0.87).
- **KCBS-3:**
  - −281.67 s at 20:56:12–20:56:50 (JL1EDU, two windows, r 0.92 and 0.60; weakly supported, since the second
    window is at r 0.60);
  - +2,814.79 s at 20:46:36–20:47:14 and 20:48:12 (JL1EDU, three windows, r 0.81–0.93);
  - +74.40 s at 21:17:50–21:24:14, the repeated item below.
- **Single windows with no neighbour at the same lag are not listed.** The best r over a whole stream has no
  null of its own, and single windows can reach about 0.84 by chance: JL1EDU 20:56:12 reaches 0.84 against
  Pyongyang FM at +4,994.93 s, a lag no other window shares.

They look like recorded items reused across channels.

**The repeated item at 21:18 (after the review).**
- **The match.** The DRM matched KCBS-3 at L = 74.40 s in five windows: Edogawa 21:17:50, 21:23:17, 21:23:36
  and 21:23:55, and JL1EDU 21:18:02.
  - r is 0.67–0.90, with 12–28% good slots, so four of the windows are below the 20% rule.
  - In an 8 s band at that lag, p ≤ 0.005 in all five. The band was chosen after a reviewer pointed at one
    window.
- **KCBS-3 aired the same material again 3,554.24 s later.** Each window's best lag over the whole stream is
  that repeat (+3,628.63 s, r 0.78–0.90).
- **6100 kHz aired it twice too:** at 21:18–21:25 (L = +38.86 s) and at 22:17:04–22:23:45 (55.80 s).
- **The DRM aired it again** at 22:15–22:22, inside the near-live span (176.75 s). The −3,377.49 s best lags
  there are the same repeat.
- **Its extent.** From the lags, the item lasts about 7 minutes. The 22:17 and 22:24 junctions in Timing
  appear to be its start and end in the second airing.
- **The three paths spaced the two airings differently:** KCBS-3 3,554.24 s, 6100 kHz about 3,537.3 s and the
  DRM about 3,451.9 s.
- **The DRM's lead changed.** At the first airing the KCBS-3 stream reached us about 72 s before the DRM aired
  the item (146.8 − 74.40 s). At the second it reached us about 30 s after.

**The plan's own readings miss most of this.**
- Per segment, no DRM segment reads "carrying". Only the two segments at 22:01 and 22:08 read "shared
  stretches": JL1EDU has one stretch of 3 windows; Edogawa has five stretches at 175.01, 176.73 and 176.89.
- Over the whole session, Edogawa DRM against KCBS-3 has its common-shift peak at **L = 176.74 s** over
  ±9,000 s (0.055, against a reversed-null maximum of 0.041), with one stretch. JL1EDU reads "no match".
- **Addendum A** reads "DRM shares the stream programme" for Edogawa 22:08 only:
  - 8 of 22 informative windows lie within ±0.1 s of 176.73; the null has 1.
  - JL1EDU 22:01 has 3 of 13 (no lag cluster), and every other segment has at most 2.
- **Why they miss it.** A keyed render is near-silent where reception failed (a low-level fill, not digital
  silence), so most windows are mostly fill. The single 300–3400 Hz log-envelope also tracks the gaps more than
  the speech. Masking to good frames and using a log-mel feature recovers r of about 0.9 in the same windows.

### 6100 kHz AM against the streams

**Matches.** Each row is a shared stretch: at least 3 consecutive windows at one lag, from the whole-session
search (envelope; 12 searches: two receivers, two detectors, three streams), with times as AM UTC. Both
receivers record the same AM, so a stretch seen on one receiver counts as confirmed only if the other
receiver's usable windows at the same time show the lag at least once. Rows that fail this are marked.

| AM UTC | stream | L (s) | receivers | reading |
|---|---|---|---|---|
| about 20:00–20:05 | KCBS-3 and Pyongyang FM | KCBS-3 +180.0 and +179.0, then +185.2 and +185.3; Pyongyang FM +179.9, +180.9, +181.2, then +182.2 (per-window best lags; stretches on JL1EDU at +185.32 and +182.21) | both | the shared broadcast-day opening |
| 20:14–20:17 | KCBS-3 | +155.39 | Edogawa | one item; **unconfirmed** (JL1EDU's 14 windows then do not show it) |
| 20:41–20:47 | Pyongyang FM | +3,143.82, then +3,152.29 | both | an item Pyongyang FM aired about 49 min later |
| 21:18–21:25 | KCBS-3 | +38.86 | both | about 7 minutes, about 2.3 min after KCBS-3. JL1EDU's +39.81 is a 0.945 s clock fault, below |
| 21:22–21:24 | KCBS-3 | +3,593.1 | Edogawa | the same material, aired again by KCBS-3 3,554.24 s later |
| 21:25–21:27 | Pyongyang FM | −1,083.95 | JL1EDU (one supporting window on Edogawa) | an item Pyongyang FM aired about 21 min earlier |
| 21:29–21:32 | KCBS-3 | −2,603.68 | JL1EDU (one supporting window on Edogawa) | one item |
| 21:50–21:57 | Pyongyang FM | +202.23 | both | about 7 minutes |
| **22:05:13–22:16:19** | **KCBS-3** | **+56.340** | both, 32 of 32 windows each | continuous |
| 22:16:19–22:17:04 | none | | | about 45 s found nowhere in KCBS-3 |
| **22:17:04–22:23:45** | **KCBS-3** | **+55.800** | both | continuous |
| 22:17–22:23 | KCBS-3 | −3,498.44 | both | the same material, aired by KCBS-3 3,554.24 s earlier |
| **22:23:45–22:28:19** | **KCBS-3** | **+55.925** | both | continuous, then the match ends |

- **Where the values come from:**
  - The bold rows' three-decimal lags and window counts come from the `am-kcbs3-drm` check (log band energies,
    ±300 s). Within each segment the lag drifts by about −0.5 ms/min.
  - All other lags come from the whole-session envelope search.
  - Edogawa's 21:18–21:25 match at +38.86 s is a stretch in the per-segment comparison and the
    `am-kcbs3-drm` check. In the whole-session search those windows prefer the repeat lag, +3,593.1 s.
- **The plan's fixed per-segment rules** give one "carrying" reading in the whole probe: Edogawa's 110 s AM
  segment at 22:10:23 against KCBS-3, at L = 56.34 s, with all four detectors (peak 0.85–0.87 against a
  reversed-null maximum of 0.15–0.16). Every other AM segment reads "shared stretches" or "no match".
- **No KCBS-3 match** within ±300 s from 21:33 to 22:05.
- **KCBS-3 repeats material 3,554.24 s (59.2 min) apart.** The pairs of lags are:
  - AM at 21:22–21:24: +38.86 and +3,593.1 s;
  - AM at 22:17–22:23: +55.80 and −3,498.44 s;
  - DRM at 22:16–22:20: +176.74 and −3,377.49 s;
  - DRM at 21:18–21:24: +74.40 and +3,628.63 s.

  All four pairs are the same item (see "The repeated item at 21:18" above).

  After 22:28:19 the AM matches KCBS-3 only in single windows or short runs, at lags that change: about
  −296 s, then about −43 s, within ±300 s.
- **The coherent detector on −55 Hz** finds the same stretches, some of them longer, and two more on Edogawa:
  - Pyongyang FM at +6,097.18 s (AM 20:21–20:23, 4 windows), an item Pyongyang FM aired about 99 min later;
    **unconfirmed** (JL1EDU's windows then do not show it);
  - KCBS-3 at +38.86 s (21:21:39, 3 windows).

  It cannot separate the carriers (see the [test window](test-1750.md)).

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
  - It finds no DRM–AM lag anywhere else in the session. But it barely finds this one, and the stronger
    features compared the DRM with the AM only from 22:00, so a DRM–AM match earlier in the morning is not
    excluded.
- **At 21:18–21:24** the stream lags imply that the AM ran about 35.5 s behind the DRM (74.40 − 38.86 s), for
  the repeated item described above. This was not measured directly.

### Timing

- **No recording or transport clock steps** at any lag change:
  - **DRM counter clock:** the minute ticks of the transmitter's own SDC time come 107.2 or 108.4 s after the
    counter-rule time (1.2 s granularity).
    - This holds in the eight files in which the receiver kept frame sync, so that record index and counter
      stay locked (`checks/timing/t1b_records.json`). They span JL1EDU 19:59–20:10, 20:41–20:58 and
      22:01–22:30, and Edogawa 19:59–20:16, 20:39–20:44 and 22:08–22:27.
    - Every lag change from 22:02 to 22:21:45 DRM UTC (content 22:05–22:24) falls inside them; the one at about
      22:00:30 does not.
    - Counter jumps come only in whole 1.2 s groups, so this rules them out.
    - The other files lost frame sync and give no usable value (`checks/timing/t1d_sdc_out.txt`).
  - **I/Q timestamps:** clean, apart from the one fault below.
  - **Streams,** checked over PDT 21:50–22:32, which spans every lag change: no PTS gap, a 1,920-tick packet
    step, decoded samples equal to EXTINF, and a steady PDT-minus-receive offset.
- **The two later steps fall at junctions between programme items, at the same content time on the DRM and
  the AM.** From the lags, they appear to be the start and end of the repeated item.
  - At 22:24:39–45 (stream time) the junction is a 3–4 s silence.
  - At 22:17 it is longer. For about 30 s (DRM 22:14:24–22:14:56, content 22:17:19–22:17:51) the DRM did not
    carry KCBS-3's material, and for about 45 s (AM 22:16:19–22:17:04, content 22:17:15–22:18:00) neither did
    the AM. KCBS-3 had sound throughout.
- **The three early DRM steps** (content about 22:03, 22:05 and 22:06) were found from the lag tracks, and only
  the DRM is matched then.
  - The first falls near the end of the hourly item that KCBS-3 and Pyongyang FM share (stream time
    22:02:52–22:03:07).
  - No stored output documents a junction at the other two.

  In the table, each column is a step in a lag: the DRM lag (stream − DRM), the AM lag (stream − AM), and AM − DRM
  (the DRM lag step minus the AM lag step).

| content time (KCBS-3 PDT) | DRM lag step | AM lag step | AM − DRM step |
|---|---|---|---|
| about 22:03 | −0.74 s (176.05 → 175.31) | (no AM match yet) | |
| about 22:05 | −0.77 s (175.31 → 174.54) | (no AM match yet) | |
| about 22:06:00 | +0.49 s (174.54 → 175.03) | (the AM match begins) | |
| about 22:17:16–22:17:50 | +1.722 s | −0.54 s | +2.259 s |
| 22:24:39–22:24:45 (a 3–4 s silence) | +0.157 s | +0.127 s | +0.032 s |

- **The DRM's match ends at 22:26:18.5 UTC** (Edogawa: r 0.93 → 0.17 between 2 s windows with 75 good frames
  each), at stream time about 22:29:15. 6100 kHz's match ends at 22:28:19, at the same point in the programme
  (22:28:19 + 55.925 s ≈ 22:29:15). The DRM did not follow KCBS-3 past it.
- **So the three paths are not fixed-delay copies of one feed.** At least two of them change their timing at
  item junctions, by up to about 2 s. The relative lags cannot say which path moved.
  - KCBS-3 and Pyongyang FM, which are different channels, show the same pattern during the broadcast-day
    opening they share: offsets that change by seconds at item boundaries. So these steps fit separate
    channels airing a common programme as well as one channel relaying another. They do not show that the
    DRM took the KCBS-3 feed.
  - Between the two airings of the repeated item (21:18 and 22:15), the DRM's lag against KCBS-3 changed by
    about 102 s and 6100 kHz's by about 17 s. The DRM aired the item 3,451.9 s apart, 6100 kHz 3,537.3 s and
    KCBS-3 3,554.24 s (from the lags).
  - The AM − DRM offset changed by about 85 s between the airings. The 35.5 s at 21:18 comes from two lags
    against the same KCBS-3 airing, so the stream's own timing cancels in it, and the 120.9 s at 22:15 was
    measured with no stream. A step in the stream's delay cannot explain the change.
- **One receiver fault.** JL1EDU's 6100 kHz file from 21:00:58 lost about 0.945 s of samples at 21:12:06–08:
  its timestamps jump by a net 0.945 s while the sample count runs on without a break (the receipt lists six
  jumps). For the rest of that file its AM time is 0.945 s early.
- **How the paths line up in time:**
  - The stream reaches us about 30 s after the DRM. Its stamps lead the receive time by about 146.8 s, and
    176.75 − 146.8 ≈ 30.
  - If 6100 kHz was live, the DRM ran about 3 s behind it at the 20:00 opening. Two pairs of windows covering
    the same moments give 2.7 s (KCBS-3 185.21 − 182.54 s and Pyongyang FM 181.22 − 178.54 s, at about
    20:02:35). A third gives 3.6 s, but its DRM window matched at only r 0.52 (KCBS-3 180.03 − 176.39 s, at
    19:59:52).
  - The test-window anchor (6100 kHz against KCBS-3 at +181.19 s, four hours earlier) gives 4–7 s. Either is in
    the range of DRM coding delay.
  - Neither shows that the AM was live: it ran 119–121 s behind the DRM at 22:05–22:28, and about 35 s behind
    at 21:18.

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
  - The DRM aired the KCBS-3 stream's programme near-live from 07:00 KST at the latest (first matched windows
    22:00:02 and 22:00:41 UTC; there is no window at 21:51:43–22:00:02, so it may have started earlier) until
    07:26:18 KST. Its match then ended, with good reception, at the same point in the programme (stream time
    about 22:29:15) where 6100 kHz's match ended two minutes later. The DRM did not follow KCBS-3 past it.
  - At 06:17–06:24 KST the DRM aired a recorded item that KCBS-3 aired twice, at a lag about 102 s different
    from 07:00.
  - In the tested windows of 05:05–06:17 KST, the DRM aired neither stream's programme near-live.
    - The informative windows cover about 17 minutes: 05:05–05:16 and 05:38–05:59 KST, and one window at
      06:17:05. There are 31 weaker windows as well.
    - 05:16–05:38 and 05:59–06:17 KST have no informative window.
  - 6100 kHz carried the same programme as KCBS-3, two minutes behind it, from 07:05 to 07:28 KST, apart from
    45 s.
- **Does not show:**
  - **Whether the DRM is "the third programme".** The label says second programme.
    - At some hours the DRM carries a programme found on neither stream, and at others the KCBS-3 programme.
    - Whether the first is its own programme or KCBS's could not be tested. The KCBS stream was idle, and
      before 22:00 only the weak envelope search compared the DRM with 6100 kHz.
    - Two readings remain open. The DRM may have taken the third programme's feed for this half hour, or the
      DRM, the third programme and 6100 kHz may each have aired a common programme.
    - Four observations fit the second reading at least as well: the junction at 07:14 KST, 6100 kHz's later
      start, the common end at 07:26 KST, and the repeated item's different spacings.
  - **Anything about KCBS's own programme.** The KCBS stream was idle. 6100 kHz is taken as KCBS here, but two
    carriers were on 6100 kHz in the test window and the detectors cannot separate them.
  - **Whether Koryo Front's labels are right.** "KCBS-3" is the site's label, not checked here.
  - **When exactly the DRM joined KCBS-3.** It was between 21:51:24 and 22:00:41, and 21:51:43–22:00:02 has no
    window.
- **Selection:**
  - The near-live band (172–180 s), the matcher, the 20% rule and the re-checks all came after the
    22:01–22:26 match had been seen. The 74.40 s band came after a reviewer pointed at one window.
  - Not every statistic depends on the band's null. 29 of the 37 informative windows at 22:01–22:26 have their
    best lag over the whole stream within the same 2.4 s, and 7 more 3,554.24 s from it, far beyond chance
    wherever such a band falls. The weak windows repeat this: 27 of 36 within 174.53–176.90 s and 8 more at the
    repeat.
  - The 20:05–21:17 "no match" reading uses the same band, which favours finding a relay at the 22:00–22:26
    delay only. The ±300 s re-check found no relay-like match at another delay there, apart from the repeated
    item at 21:18. Its null, though, is lenient at low r and diluted where KCBS-3 repeats material.
  - None of this makes the analysis confirmatory.

## What it changes

Nothing registered. Listener v3 stays frozen.

**KCBS-3 as a reference.** Under PLAN.md, a stream that carries the DRM programme becomes the candidate
reference for a new capture test. KCBS-3 carried it here, but only part of the time, at a lag that steps by up
to 1.7 s at item junctions; an hour earlier the two shared only one recorded item, at a lag about 102 s
different. A protocol that used it would
need these, all fixed in advance:
- a per-window carriage check, with this matcher, its near-live band and its null;
- a local lag search of about ±2 s for each window;
- recording hours chosen before any data: here, 22:00–22:26 UTC (07:00–07:26 KST) worked.

The protocol would need to be registered before fresh sessions are recorded, as the plan says.

**More development recordings** at other hours would show:
- when the DRM carries KCBS-3 and when not, including 21:24–22:00 UTC;
- whether 07:00–07:26 KST repeats on other days;
- whether the DRM follows KCBS-3 through item junctions and past the end of that programme (a relay), or
  leaves it where 6100 kHz does (a shared programme).

## Files

- **This note:** `probe-2000.md`.
- **Outputs**, copied from `work/streams/probe-2000/`:
  - `probe-2000/cmp/`: per-segment comparisons, and `summary.jsonl`;
  - `probe-2000/session/`: whole-session searches;
  - `probe-2000/cluster/`: Addendum A readings.
- **Independent checks:** `probe-2000/checks/`. Scripts and small outputs from the four checks, the
  session-wide sweep and the re-checks after the review. Feature files are not kept. The scripts' paths point
  at this folder; they were run from a scratch copy of it.
- **Scripts:** `start_probe.sh` (with `hls_record.py`) recorded the probe; `analyse_probe.py` (with
  `am_line.py` and `compare_envelopes.py`), `session_search.py` (flat-window guard added after the run) and
  `drm_lag_cluster.py` analysed it.
- **Data:** the data branch `data-dec04-streams` holds the keyed DRM renders, the line0 and −55 Hz AM audio,
  the KCBS-3 and Pyongyang FM captures, every receipt, and the I/Q of the 10 recordings that overlap
  22:00–22:30 UTC (packed by `pack_streams.py`; its `restore_probe.py` rebuilds this probe's directory).
  The rest of the I/Q was not kept.
