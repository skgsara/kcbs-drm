# Real-broadcast test of listener v3 on a new capture · frozen protocol (2026-12-03)

This is the prospective real-broadcast evaluation that the [v3 protocol](../live-v3/protocol.md)
deferred ("Evaluations", item 2). It fixes the capture, passages, alignment and lag rules before any
keyed decode of the new recordings. v3 itself is unchanged from its freeze at `d97961a`
(2026-12-03 09:28 UTC). Everything here was recorded after that freeze.

## Recordings

- **Source.** Public UberSDR receivers, through `scripts/record_ubersdr_iq.py` (iq48: 48 kHz stereo
  I/Q, station packet timestamps with `--packet-timing`). The user approved collection from online
  SDRs.
  - **Primary: JL1EDU, Yokohama.** Two VFOs on one receiver: 6140 kHz (KCBS DRM) and 6100 kHz (the
    KCBS AM simulcast).
  - **Backup: 7L4IOU, Edogawa.** The same two frequencies. Used only if no JL1EDU segment qualifies.
- **Session 1.** [`record_loop.sh`](record_loop.sh) loops, each started at 12:55 UTC on
  2026-12-03, ran until 14:02 UTC, with one WAV per connection (segments of at most 1,200 s,
  restarted after a drop). Output: `work/cap-dec03/raw/`, with each WAV's JSON receipt and timing
  file. DRM airs 20:00–14:00 UTC (05:00–23:00 KST), so session 1 ends at sign-off.
- **More sessions.** If session 1 gives no evaluation (below), the same loops record again from
  20:00 UTC. Each later session is evaluated by the same rules, the first valid one only.

## Capture choice (frozen)

[`run_capture_eval.sh`](run_capture_eval.sh) `RAW FROM TO OUT` does each step below, in order:
1. **Candidate segments.**
   - Every JL1EDU 6140 segment whose stamp lies in [FROM, TO].
   - Each needs a JL1EDU 6100 partner with a stamp within 10 s.
   - Both receipts must show at least 140 s of samples.
   - Each candidate goes through `scripts/keyed_listen.py` with default options.
2. **Choice.** The candidate whose passage rule (below) is valid with the most eligible windows. Ties
   go to the earlier candidate (`score_capture.py choose`). This uses the transport only: mode bytes
   and key acceptance, no audio.
3. **Reference.** The partner's 6100 kHz I/Q goes through [`am_envelope.py`](am_envelope.py). This is
   the November 28 envelope method (carrier offset from the strongest 1 Hz bin per second, then a
   4,400 Hz low-pass, magnitude, and a 70–3,500 Hz band-pass), after decimating to 12 kHz.
4. **Listeners**, once each:
   - v3: `hidden_listen_v2.py KEYED OUT --model work/dec03-rerank/model-v3-signed-nostatic.pkl`;
   - v1, for comparison: `hidden_listen.py KEYED OUT`.
5. **Score**, once: [`score_capture.py`](score_capture.py) `score`, with the rules below.

## Passage rule (frozen; transport only)

- **Windows.** 16 groups (19.2 s), tiled from relative group 25 of the keyed timeline in steps of
  16. Each window ends at least 25 groups (30 s) before the timeline's end.
- **Eligible window.** All three conditions hold:
  - over its received words, at least 0.90 of the mode bytes are speech-coder types:
    - GENERIC 0x50–53 and 0x98–9B;
    - VOICED 0x58–5B;
    - TRANSITION 0x60–63;
    - INACTIVE 0x74–77;
  - at least 0.60 are those types without INACTIVE;
  - at least 12 of its 16 groups have an accepted key.

  GSC/AUDIO (0x68–6B), HQ, TCX20 and every other mode byte count against a window.
- **Primary windows.** The two eligible windows with the most keyed slots (exact role 0 plus role-1
  fill). Ties go to the earlier window.
- **Secondary windows.** Every other eligible window.
- **Validity.** Two primary windows and at least two secondary windows are needed. Otherwise the
  segment cannot be chosen.

The thresholds were set on November 28, which is development data for this harness.
- November 28's speech windows have 0.74–0.86 active types and 0.92–1.00 with INACTIVE: pauses code
  as INACTIVE.
- Its music windows have 0.30–0.36 active types.
- Its hand-picked panels (57–76 s, 95–114 s) each contain 0.00 GSC words.

## Alignment and lag (frozen)

- **Convention.** AM seconds = WAV seconds + D. Every WAV starts at slot 0 of the keyed timeline's
  first counter.
- **Coarse D.**
  - **Search.** Maximise the mean Pearson correlation, over the secondary windows, between 10 ms
    log-RMS envelopes (300–3,400 Hz) of `keyed.wav` and of the AM reference. The search runs on a
    10 ms grid within ±30 s of a centre.
  - **Centre.** The difference between the two recordings' sample-0 station times, t0(6140) − t0(6100),
    from their timing files.
  - **Refinement.** A parabola through the peak and its two neighbours, rounded to 1 ms.
- **Alignment check.** The alignment is void, and nothing is scored, if the peak correlation is below
  0.30, or if the best correlation more than 0.5 s from the peak is above 0.70 × the peak. A void
  alignment is reported as "no evaluation", not as a v3 result. It uses only `keyed.wav` and the AM,
  never a listener's output.
- **Lag.** Per WAV, a lag in whole 32 kHz samples, −40 to +40 ms in 1 ms steps. The lag with the
  highest mean eSTOI over the secondary windows is applied unchanged to the primary windows. This is
  `score_am.py`'s rule, with eSTOI seed 20261202.
- **Control.** Each primary window is also scored with the WAV rolled by 5 s.

## Harness check on November 28 (development data, before any decode of session 1)

- **Reproduction.** With November 28's panels and offset forced (`--primary 57-76,95-114 --secondary
  6-12,38-51,54-57,76-95 --offset -5.28546875`), `score_capture.py` reproduces `score_am.py`
  exactly, to every printed digit:
  - `base`: 0.41110048 / 0.41104149, lag 5 ms;
  - v3 `solver_p_g`: 0.61723875 / 0.56684106, lag 0 ms;
  - the shift controls also match.
- **Coarse search.** With the rule's own secondary windows, the coarse search finds D = −5.301 s.
  `score_am.py`'s fixed offset is −5.2855 s. The peak correlation is 0.686, and the runner-up beyond
  0.5 s is 0.202. The chosen lags (−15 ms for the listeners, −10 ms for `base`) bring the effective
  offset to −5.286 s.
- **Full rule on November 28.** This is descriptive only. November 28 is spent and cannot pass or
  fail v3. The rule chooses primary windows 30.0–49.2 s and 68.4–87.6 s:

  | WAV | 30.0–49.2 s | 68.4–87.6 s | 5 s shift control |
  |---|---|---|---|
  | `base` | 0.465 | 0.421 | −0.012 / 0.007 |
  | v3 `solver_p_g` | 0.677 | 0.651 | −0.003 / −0.007 |
  | v3 `shuffled_all_p_g` | 0.336 | 0.304 | 0.014 / −0.002 |
  | v1 `solver_p_g` | 0.655 | 0.613 | −0.001 / −0.004 |

## Success rule (v3's, unchanged)

On both primary windows of the chosen capture, all four conditions must hold:
- v3's primary (`solver_p_g`) is at least `base` + 0.05;
- `shuffled_all_p_g` is at least 0.05 below v3's primary;
- the 5 s shift control of v3's primary is at or below 0.05;
- v3's primary is at least v1's primary (v1's `solver_p_g`).

A failure is a failure of v3. Nothing is re-tuned on these data.

**Speech milestone.** The project goal is eSTOI ≥ 0.60 on the primary panels of a prospective real
broadcast. It is met if v3's primary reaches 0.60 on both primary windows and v3 passes the success
rule above.

## Disclosures before the freeze

- **Probe.** A 20 s JL1EDU 6140 probe (`work/cap-dec03/probe/ubersdr-6140-p2.wav`) went through
  `keyed_listen.py` to confirm DRM lock and keying. It gave 13 groups, 7 of them complete, all 7
  accepted. It is not part of any session.
- **Session 1, before the freeze.**
  - The receipts were read: durations, errors and timestamps.
  - `am_envelope.py` was run once on the first JL1EDU 6100 segment, to test the script. Its output
    was not listened to or compared with anything. Only its receipt was read: carrier offset −1 Hz
    median, carrier 51 dB above the sideband median.
  - No session-1 6140 recording has been decoded.
- **Hygiene slip.** While writing these scripts, one `find` ran inside `examples/dec03/capture/`, a
  directory new in this commit, to delete a `__pycache__` folder. It touched no other path.

File hashes: [`MANIFEST.sha256`](MANIFEST.sha256), written in the commit that adds this protocol.
