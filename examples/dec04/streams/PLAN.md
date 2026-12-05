# Which programme does the DRM service carry? A development probe with the Koryo Front streams

**Status: plan, written before the probe's recordings exist (2026-12-04).** This is development work. It
decides nothing, registers nothing, and changes no registered result. Every recording it makes is
development data. None of it may be used in a later registered test.

## Why

- **The diagnosis.** The reference-check diagnosis ([refdiag](../refdiag/README.md)) found that, for most
  of the tested time, the DRM service (SDC label 조선중앙제2라지오방송) carried a different programme from
  KCBS's 6100 kHz AM.
  - The two shared one recorded item in session 2 and probably a shorter stretch in session 4.
  - Which programme 6100 kHz carries was not measured.
- **The streams.** The site koryofront.org/radio is back online. Its live HLS streams are on
  `live.koryocdn.org`, as AAC at 48 kHz stereo, about 195 kb/s, in 6 s segments with
  `EXT-X-PROGRAM-DATE-TIME`:
  - **KCBS**, "Korean Central Broadcasting Station";
  - **KCBS-3**, "Third KCBS programme";
  - **Pyongyang FM**.

  The site gives the hours as 05:00–03:00 KST, with a break from 03:00 to 05:00 KST.
- **An unchecked report.** Listeners online report that the DRM service carries the **third** programme
  rather than the second. A web search found no written source for this.

No stream is labelled as the second programme. So the probe asks, for each stream, whether it carries
the DRM programme, live or at a delay. If one does, that stream would be a far cleaner reference than
the fading AM.

## Questions

1. **Q-AM.** Does the 6100 kHz AM programme match one of the streams? The KCBS stream is the expected
   one.
2. **Q-DRM.** Does the keyed DRM render match any stream?
   - Continuously at one lag, which is what a carried programme would show.
   - Or in stretches, as with shared items.
   - Or not at all.

## Recordings

### Test window

From 17:45 to 18:01 UTC, just before the streams' break:
- the three streams;
- 6100 kHz on JL1EDU and Edogawa;
- 6140 kHz on both receivers from 17:52, to check whether the DRM is on air then.

Folder: `work/streams/test-1750/`. This window was started before this plan was written. It is
reported as an exploratory test.

### Probe window

From 20:00 to 22:30 UTC (05:00–07:30 KST, the KST morning that gave session 2's best reception).
Folder: `work/streams/probe-2000/`.
- **6140 kHz IQ:** JL1EDU and Edogawa, with `examples/dec03/capture/record_loop.sh` in 1,200 s
  segments.
- **6100 kHz AM IQ:** JL1EDU and Edogawa, recorded the same way.
- **The three streams:** recorded with `hls_record.py`. It keeps each segment's program date-time and
  the local receive time.
- **Disk:** about 7 GB of I/Q and 0.7 GB of streams.

All jobs run under `nice`. All reception is passive: public web SDRs and public streams. Nothing is
transmitted.

## Analysis

- **DRM render.** Each 6140 kHz segment goes through `scripts/keyed_listen.py`, unchanged, to give
  `keyed.wav`, as in the capture runner.
- **AM reference.** Each 6100 kHz segment goes through `examples/dec03/capture/am_envelope.py`.
- **Comparison.** `compare_envelopes.py` (this folder):
  - **Envelope:** `score_capture.log_envelope`, at 100 Hz.
  - **Windows:** 19.2 s.
  - **Statistic:** the mean correlation at one common shift, the registered statistic of the capture
    test.
  - **Lag search:** ±300 s first, for a live relay. If nothing is found, a whole-session search.
  - **Chance level:** the same windows against the time-reversed stream.
- **Descriptive reading, fixed now.** A stream is read as **carrying** the DRM (or AM) programme over a
  segment when both of these hold:
  - the common-shift peak exceeds the reversed-null maximum over the same lag range by at least 0.15;
  - at least 75% of the windows usable at that lag have their own best lag within ±0.5 s of it.
- **Other readings.**
  - **Shared stretches:** at least 3 consecutive windows with best lags within ±0.5 s of each other and
    above the null maximum.
  - **No match:** anything else.
- **Report:** the lags, how stable they are across segments, and the streams' latency against the
  air time.

## If a stream carries the DRM programme

That stream becomes the candidate reference for a new capture test of hidden-role listener v3. The test
needs its own protocol, registered before any of its data are recorded, with fresh sessions after this
probe. Listener v3 stays frozen.

## Not touched

- `contrib/kcbsdrm/reference/` or `contrib/kcbsdrm/keys/`;
- session E;
- November 27/28.

No raw recording or stream audio is committed. The recordings stay in `work/` (gitignored). Packing
them to a data branch needs the user's go-ahead.

## Added after the probe (2026-12-05)

Nothing above this heading was changed after the probe's recordings began. The probe also used the following:
- **The whole-session search tool**, `session_search.py`, for the search beyond ±300 s named above. It was
  committed at `9078d25` (20:33 UTC), during the session. After the run, flat target windows were made unusable
  in it and in `compare_envelopes.py`.
- **Addendum A**, a lag-cluster reading for sparse DRM renders. It was written after one DRM segment had been
  seen, and committed at `e640ae9` (22:32 UTC). Its text is the docstring of `drm_lag_cluster.py`.
- **Later analyses**, all chosen after the data were seen: four independent checks, a session-wide sweep and
  the re-checks that followed a review. They are described and marked in [probe-2000.md](probe-2000.md).

Results: [probe-2000.md](probe-2000.md). They are development results and decide nothing.
