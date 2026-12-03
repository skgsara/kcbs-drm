# Capture evaluation · amendment 2: alignment centre, KCBS-carrier reference, sessions 3–4 (2026-12-03)

**Registered before any session-2 recording exists.** Session 2's loops start at 19:58 UTC.
- **Registration commit.** The registration commit is the one that adds [`MANIFEST.sha256`](MANIFEST.sha256).
  It hashes this file, its scripts and every frozen file they call, and they are frozen from that commit.
- **Earlier drafts.** The draft commits before it, from `dbe02ff` on, are unregistered.
- **Review.** An independent review of the draft found the defects corrected here. The corrections
  are listed under Disclosures.

It changes how sessions 2, 3 and 4 are evaluated, for two reasons found on development data:
- the frozen alignment centre is wrong whenever reception starts late in a recording;
- the frozen envelope reference follows whichever 6100 kHz carrier is strongest, which in Japan is
  usually not KCBS's.

The listeners, the passage rule, the capture choice among candidates, the scorer, the success rule and
the 0.60 milestone are unchanged. Session 1 is final and is not re-evaluated.

## What the development data show

Sources, none of which decides anything:
- session M (opened);
- session 1 (its evaluation is final: no evaluation);
- November 28 (spent);
- two probes recorded today from 15:05 and 15:16 UTC.

### 1. The frozen alignment centre assumes reception starts at the recording's first sample

The keyed WAV's sample 0 is the start of group `first_counter`, the first group with data, not the
start of the 6140 kHz recording. `--centre-from` assumes they coincide.
- **Each recording bounds the first group's time.** The DRM group counter advances once per 1.2 s, so
  each recording bounds the station time of its first group:
  - no earlier than its start minus 1.2 s;
  - no later than its end plus 1.2 s minus the timeline length.
- **A fixed counter clock fits all development recordings.** Nine recordings were used: session M
  seg01, 02, 04, 05 and 06, and session 1's four JL1EDU segments. They span November 28 to
  December 3, and their bounds intersect in an interval 0.87 s wide. So a fixed counter clock
  `t(c) = T_REF + (c − 44,000,000) × 1.2 s` fits them all.
  - **Per-receiver accuracy.** Complete edge groups show that JL1EDU's and Edogawa's timing differ by
    at least 1.25 s, so the clock is good to about 1 s per receiver.
  - **Consequence for the search.** Either way it is far inside the ±30 s search.
- **Session 1 shows the defect.** Segment 20261203T130215Z's first group starts about 172 s after the
  recording, so the true alignment lies far outside the ±30 s search. Session 1's outcome is
  unaffected: it stopped at the capture choice, before any alignment.

### 2. Three carriers share 6100 kHz at the Japanese receivers, and only one is KCBS

Line census, in 1 Hz bins of each recording's mean spectrum. Offsets are from 6100.000 kHz; both
UberSDR receivers agree to within 1 Hz.

| recording | lines (dB over the median bin) |
|---|---|
| November 28 (sample release, ≈ 02:02 UTC by the counter clock) | −54 Hz, 54 dB; nothing else above −35 dB re the carrier within ±400 Hz |
| session 1 JL1EDU, 13:02–13:08 UTC | −57 Hz 48 dB, 0 Hz 46.5 dB |
| session 1 JL1EDU, from about 13:08 UTC | −89 Hz 43–48 dB, 0 Hz 37–39 dB; the −57 Hz line gone |
| session M Edogawa, 20:27–23:35 UTC (seg01, 02, 04, 05) | −87 Hz and +0/+1 Hz; no line near −55 Hz (≤ −40 dB re the strongest) |
| probe JL1EDU, 15:05 and 15:16 UTC | −88 Hz 46–53 dB, −1 Hz 40–47 dB |

- **November 28's reference.** Its single carrier, at −54 Hz in that file, carried the DRM programme.
  The same file set's 3250 kHz and 999 kHz channels carry other programmes: alignment peaks 0.12 and
  0.13, with no clear peak.
- **KCBS's own 6100 kHz transmitter is the line about 55 Hz low.**
  - With the centre corrected, session 1's 13:06–13:08 UTC minutes align with the DRM audio. Three
    windows with at least 6 keyed groups were used. The peak is at centre − 4.45 s, near November 28's
    −5.3 s.
  - Coherent detection on the −57 Hz line gives 0.32 against a runner-up of 0.18. Envelope detection
    gives 0.27 against 0.15.
- **The other two stations carry other programmes.** Session M's 21:55–23:35 UTC recordings show no
  alignment, in blocks of 8 windows, for envelope detection or for coherent detection on either line.
- **The DRM service** is 조선중앙제2라지오방송, KCBS's second programme. So 6100 kHz, the domestic
  first programme, matches the DRM audio only when the two carry the same feed.
- **KCBS's carrier comes and goes within a recording.** In session 1's 20261203T130215Z, the line was
  as follows, per 60 s block:
  - 48–49 dB over the median for the first 5 minutes;
  - 36–38 dB in minutes 6–7;
  - −9 to −12 dB from minute 8 (13:09 UTC) to the end.

### 3. What coherent detection removes, and what it does not

- **Removed.** Coherent detection on the KCBS line removes envelope detection's carrier capture and
  its beat products between carriers.
- **Not removed: the other stations' programmes.** A station whose carrier lies df Hz from KCBS's
  passes as its programme times cos(2π·df·t + φ). That is its programme shifted by df, at about its
  carrier level relative to KCBS's minus 3 dB. The 70–3,500 Hz band-pass does not remove it.
- **Two stations.** With equal modulation depth, two stations whose carriers both stand 10 dB below
  KCBS's leave a combined residue about 10 dB below KCBS's programme.
- **Effect.** A reference with such a residue compresses every render's eSTOI toward a floor. It biases
  the evaluation against v3, not toward a false success, but a run decided on it would be
  uninformative. Hence the screen's second condition, below.

### 4. Coherent detection on November 28 (spent; seen before this registration)

- **Input.** `work/nov28/6100-12k.cf32`, upsampled with `resample_poly(x, 4, 1)` to a 48 kHz
  float stereo I/Q WAV, then `am_coherent.py`.
- **Scoring.** The frozen scorer, on November 28's panels (primary 57–76 s and 95–114 s; secondary 6–12,
  38–51, 54–57 and 76–95 s, as for `score_am.py`), centre 0.

| reference | alignment peak (runner-up) | base | v3 `solver_p_g` | shuffled control |
|---|---|---|---|---|
| `am_envelope.py` (frozen) | 0.858 (0.227) at −5.30 s | 0.410 / 0.411 | 0.618 / 0.567 | 0.279 / 0.288 |
| `am_coherent.py` (registered version) | 0.860 (0.224) at −5.30 s | 0.419 / 0.427 | 0.639 / 0.604 | 0.290 / 0.300 |

- **The draft gave the same numbers.** The draft `am_coherent.py` decimated in independent 60 s
  blocks. It gave the same numbers to three decimals.
- **What the switch does on November 28.**
  - It raises v3 more than base: +0.021 / +0.037 against +0.009 / +0.016.
  - It widens v3 − base from 0.208 / 0.156 to 0.220 / 0.177.
  - It moves v3's second panel from 0.567 to 0.604, across the 0.60 milestone.
- **None of this is claimed.** November 28 is spent for v3, and no version can claim the milestone from it.

### 5. Noise in the reference, and the alignment peak (November 28, spent)

- **The screen's first condition only tests presence.** A reference can pass it and the frozen void
  rule while noise compresses every render's eSTOI.
- **How noise was measured.** White noise was added to November 28's AM before `am_coherent.py`. The
  frozen scorer then ran with the passage rule's own windows (primary 30–49.2 s and 68.4–87.6 s), as a
  capture run would. The noisy references are from the reviewer's test.

| worst block over the median (dB) | coarse peak | base | v3 `solver_p_g` | shuffled | v3 − base |
|---|---|---|---|---|---|
| 51.3 (clean) | 0.693 | 0.467 / 0.437 | 0.683 / 0.685 | 0.337 / 0.317 | 0.216 / 0.248 |
| 48.1 | 0.584 | 0.354 / 0.301 | 0.528 / 0.477 | 0.260 / 0.217 | 0.174 / 0.176 |
| 43.5 | 0.520 | 0.279 / 0.225 | 0.415 / 0.358 | 0.207 / 0.158 | 0.136 / 0.133 |
| 38.6 | 0.448 | 0.199 / 0.155 | 0.290 / 0.243 | 0.144 / 0.103 | 0.091 / 0.088 |
| 33.7 | 0.336 | 0.126 / 0.092 | 0.177 / 0.148 | 0.087 / 0.057 | 0.051 / 0.056 |
| 28.6 | 0.178 | void | | | |

- **The coarse peak tracks how informative a run can be.** At peak 0.45, v3's margin over base is about
  0.09, against the success rule's 0.05. At 0.34 it is about 0.05, and a run there could not
  discriminate. The 0.60 milestone is out of reach below a peak of about 0.6.
- **Hence the reference check** (change 5 below).
- **These numbers are spent data,** and November 28 is spent for v3.
  - v3's clean-reference scores with these windows, 0.683 / 0.685, were first seen in this
    calibration.
  - The reviewer's own run, with the hand-picked panels, gave peak 0.86 → 0.61 → 0.49 for keyed
    eSTOI 0.42 → 0.15 → 0.09.

## Changes (sessions 2, 3 and 4)

[`run_capture_eval2.sh`](run_capture_eval2.sh) `RAW FROM TO OUT [RX]` replaces `run_capture_eval.sh`.
The frozen runner is not run on session 2 or later.

1. **Reference.** Each candidate's 6100 kHz partner goes through [`am_coherent.py`](am_coherent.py):
   - decimation to 12 kHz over the whole recording;
   - the KCBS line is the strongest 1 Hz bin within [−70, −40] Hz of the mean power spectrum;
   - coherent detection on that line;
   - the frozen reference's 4,400 Hz low-pass and 70–3,500 Hz band-pass.
2. **Partner coverage.** The partner must end no more than 10 s before the 6140 kHz segment ends.
   Otherwise late windows have no reference.
3. **Carrier screen.** This uses the AM channel alone, before any decode. A candidate is kept only if,
   in **every** 60 s block of its partner (a final block shorter than 30 s joins the one before it),
   the KCBS line, taken as the strongest of its bin and the two adjacent bins, stands both:
   - at least **20 dB** above the median bin within ±200 Hz. KCBS's carrier is then present for the
     whole recording, not just part of it (section 2, last point);
   - at least **10 dB** above the strongest bin within ±200 Hz that lies more than 3 Hz from the KCBS
     line. With equal modulation depth, each other station's programme is then at least about 13 dB
     below KCBS's in the reference, and two together about 10 dB below (section 3).

   A partner on which `am_coherent.py` fails is screened out.

   Development values, worst block, in dB over the median / dB over other carriers:

   | recording | worst block (dB) | result |
   |---|---|---|
   | November 28 | 51.3 / 35.1 | kept |
   | session 1, 20261203T125521Z | 31.2 / −8.3 | skipped: the 0 Hz station within 8 dB |
   | session 1, 20261203T130215Z | −11.9 / −59.5 | skipped: the carrier is lost after minute 7 |
   | session 1, 20261203T132221Z | −5.3 / −50.0 | skipped |
   | session 1, 20261203T134228Z | −3.0 / −49.3 | skipped |
   | session M seg01 | −7.8 / −59.4 | skipped |

   **Expected yield.** No development minute at JL1EDU or Edogawa meets the 10 dB condition: whenever
   KCBS's carrier was received, the 0 Hz station was within a few dB of it. Session 3's hours have not
   been observed at these receivers. The screen is expected to reject most segments, and the protocol
   may well end with no evaluation.
4. **Centre.** [`counter_centre.py`](counter_centre.py) computes:
   - `t(first_counter) − station_t0(AM timing file)`;
   - with `T_REF = 1795934381.232` (unix seconds at which group 44,000,000 starts).

   This centre uses absolute receiver time, so it is checked against the chosen 6140 kHz recording.
   `t(first_counter)` must lie within that recording's bound (section 1) to within 1 s. If it does not
   (a receiver clock step, or a reset of the station's counter), the run gives no evaluation (exit 5).
   All nine development recordings satisfy the check.
5. **Reference check.** [`ref_check.py`](ref_check.py) runs after the capture choice and before any
   listener. It uses only `keyed.wav` and the coherent reference. It computes the scorer's coarse
   alignment exactly as the scorer will, and the run gives no evaluation (exit 8) unless all of these
   hold:
   - the coarse peak is at least **0.45**, instead of the frozen 0.30 (section 5);
   - the runner-up beyond 0.5 s is at most 0.7 × the peak (frozen);
   - every primary window's own envelope correlation at that offset is at least **0.5 × the peak**.
     The frozen void rule looks only at the secondary windows. This catches a primary window in a
     carrier outage, or one where 6100 kHz carries another feed.

   Clean November 28 passes with peak 0.693 and primary windows at 0.855 and 0.824. Its noisy versions
   pass down to peak 0.52 and fail from 0.448. A wrong reference (session M seg01) fails every
   condition.
6. **Decoding.** At most 3 `keyed_listen.py` jobs run at once. This changes scheduling only.
7. **Descriptive envelope figure.** After a scored run, the same scorer, centre and windows are also run
   against the frozen `am_envelope.py` reference, into `scores-envelope.json`. This figure decides
   nothing. It shows how far the result depends on the detector.
8. **Edogawa backup.**
   - **Frozen rule.** The frozen protocol ran Edogawa only if no JL1EDU segment qualified.
   - **New rule.** The Edogawa run of a session now follows whenever that session's JL1EDU run gives no
     evaluation for any reason: no candidate after the screen, no valid passage, an inconsistent clock,
     a failed reference check, or a void alignment.
   - **Reason.** The screen and the alignment depend on each receiver's reception of KCBS's 6100 kHz
     carrier, which differs between Yokohama and Edogawa.
9. **Unchanged.** These all keep their frozen form:
   - the candidate rule (same receiver, stamps within 10 s, both at least 140 s);
   - `keyed_listen.py` with default options;
   - the capture choice among candidates;
   - the passage rule;
   - the listeners;
   - the ±30 s search;
   - the scorer's own void rule (peak < 0.30, or runner-up > 0.7 × peak), which still runs after the
     stricter reference check;
   - the per-WAV lag;
   - the 5 s shift control;
   - the v3 success rule and the 0.60 milestone.

## Sessions, operation and the order of evaluation

| session | recording (UTC) | directory | evaluation window |
|---|---|---|---|
| 2 (as registered) | 2026-12-03 19:58–23:30 | `work/cap-dec03/raw-s2` | 20261203T195500Z–20261203T233500Z |
| 3 | 2026-12-04 00:25–04:05 | `work/cap-dec03/raw-s3` | 20261204T002000Z–20261204T041000Z |
| 4 | 2026-12-04 10:25–13:58 | `work/cap-dec03/raw-s4` | 20261204T102000Z–20261204T140000Z |

- **Why sessions 3 and 4.**
  - Session 3 covers the hours of November 28's working reference.
  - Session 4 covers the evening hours when session 1 received KCBS's carrier.
  - Session 2's hours match session M's, when Edogawa received no KCBS carrier, so session 2 may give
    no evaluation.
- **Recording.** [`start_session.sh`](start_session.sh) starts the same four frozen `record_loop.sh`
  loops: JL1EDU and Edogawa, each on 6140 and 6100 kHz. It checks its arguments and refuses a session
  that would start on another date or record less than 10 minutes.
  - **Commands.** Each is launched detached:

    ```
    setsid nohup bash examples/dec03/capture/amend2/start_session.sh 2026-12-03T19:58:00Z 23:30 work/cap-dec03/raw-s2 > work/cap-dec03/start-s2.log 2>&1 < /dev/null &
    setsid nohup bash examples/dec03/capture/amend2/start_session.sh 2026-12-04T00:25:00Z 04:05 work/cap-dec03/raw-s3 > work/cap-dec03/start-s3.log 2>&1 < /dev/null &
    setsid nohup bash examples/dec03/capture/amend2/start_session.sh 2026-12-04T10:25:00Z 13:58 work/cap-dec03/raw-s4 > work/cap-dec03/start-s4.log 2>&1 < /dev/null &
    ```

  - **Which container records.** The working session that registered this amendment ends before
    19:58 UTC, and the next working session's container records. Session 1's
    `work/cap-dec03/start-s2.sh` is not used.
  - **If the loops stop early.** If the loops stop before a session's end, for example because the
    container restarts, they are restarted as soon as this is noticed. The restart uses the same
    command with the current time as START, and no recording is looked at first.
  - **What a session is evaluated on.** A session is evaluated on whatever files exist in its window. A
    session that was never recorded gives no candidate, which counts as no evaluation.
- **When a run starts.** A session's runs start only after all of its `record_loop.sh` processes have
  exited.
- **Outcomes.** Each run ends in one of three ways:
  - **scored (exit 0).** The run decides.
  - **no evaluation:**
    - no candidate (exit 3);
    - no valid passage (exit 4);
    - inconsistent clock (exit 5);
    - failed reference check (exit 8);
    - void alignment (exit 7).
  - **infrastructure failure:** any other non-zero exit. This includes exit 6, a `keyed_listen.py` job
    killed by a signal, for example out of memory. An infrastructure failure never counts as no
    evaluation. Only its cause is repaired, with no change to any rule, threshold or input. The same
    run is then repeated in full into `OUT-r2` (then `-r3`), and the failed directory is kept.
- **Segments that fail to decode.** A `keyed_listen.py` job that exits with an error of its own drops its
  segment, as in the frozen runner. For example, it finds no DRM data units when the service is off
  air.
- **Order.** Evaluations run in this order:
  1. session 2 JL1EDU (`work/cap-dec03/eval-s2`);
  2. session 2 Edogawa (`eval-s2-edo`, `RX=edo`);
  3. session 3 JL1EDU (`eval-s3`);
  4. session 3 Edogawa (`eval-s3-edo`);
  5. session 4 JL1EDU (`eval-s4`);
  6. session 4 Edogawa (`eval-s4-edo`).

  For example: `bash examples/dec03/capture/amend2/run_capture_eval2.sh work/cap-dec03/raw-s2
  20261203T195500Z 20261203T233500Z work/cap-dec03/eval-s2`.
- **The first scored run decides.** Once one run decides, no later session is decoded for this
  protocol, and its recordings may be stopped.
- **End.** If all six runs give no evaluation, the capture evaluation ends with **no evaluation**.
  - Sessions 2–4 replace the frozen clause that recorded again from 20:00 UTC each day.
  - Any further session needs a new registration, made before that session's data exist.
- **Carousel-v1 arm P** keeps its registration: sessions 1 and 2. It reuses `keyed_listen.py` outputs
  from these directories where they exist. Otherwise it runs the same default call itself.

## Disclosures

- **Development data looked at before registering:**
  - session M's 6100 kHz channels (seg01, 02, 04, 05). For seg01, these alignment peaks were seen,
    and none aligns:
    - coherent detection on its four strongest lines: −87 Hz 0.14, 0 Hz 0.13, +185 Hz 0.11 and
      −175 Hz 0.12. The last two lines are about 41 dB down.
    - envelope detection: 0.14.
  - session 1's 6100 kHz channels and keyed outputs, beyond the frozen evaluation;
  - November 28's 3250, 999 and 3205 kHz sample files;
  - the probes, at 15:05 and 15:16 UTC (JL1EDU):
    - The 15:05 probe recorded 6140 kHz (60 s), 6100 kHz (600 s), 3250 kHz (600 s), 3959 kHz (600 s,
      no carrier) and 11680 kHz (57 s). Only carrier censuses were taken: 6100 kHz as in the table,
      and 3250 kHz a single carrier at +1 Hz, carrier-to-noise 44–50 dB.
    - The 15:16 probe recorded 6140 and 6100 kHz for 600 s. Its 6140 kHz recording gave no DRM data
      units: the service was off air.
  - `../am_sync.py` and `../../sessM-desc/notch.py` were exploratory and are not used.
- **Detector comparisons seen before choosing the coherent detector:**
  - **November 28** (section 4). The switch moved v3's second panel across 0.60 and widened v3's margin
    over base.
  - **Session 1, 13:06–13:08 UTC,** on three ad hoc windows: envelope 0.27, which would be void under
    the 0.30 rule, against coherent 0.32.
  - **Session M seg01:** the four lines above.

  The choice rests on the co-channel census (section 2) and on section 3's arithmetic. These scores
  are disclosed because they favour the chosen detector at both registered thresholds. Hence the
  descriptive envelope figure (change 7).
- **Corrections after an independent review of the draft (`dbe02ff` and later drafts):**
  - The draft's screen used one whole-file figure. It would have kept 20261203T130215Z, whose carrier
    is absent for 65% of the recording, and it did not limit other carriers. It is replaced by the
    per-block screen.
  - The draft said coherent detection ignores the other stations' modulation. That is wrong (section 3).
  - The draft decimated in 60 s blocks, which put a click in the reference every 60 s.
  - The draft had no centre check, no rule for crashes, reruns, when a run starts, or the end of the
    protocol, did not state the change to the Edogawa trigger, and its `start_session.sh` started
    at once on an unparseable START.
- **A second review round** checked the revised draft.
  - It found that noise in the reference was unbounded and that primary windows were never checked
    against the AM. Hence the reference check, calibrated in section 5.
  - It also found that the clock's precision is per receiver, and that the screen's 13 dB figure holds
    per station.
- **A dry run of `run_capture_eval2.sh` on session 1** (development) checked the chain. Its result is in
  [`dryrun-s1.md`](dryrun-s1.md).
