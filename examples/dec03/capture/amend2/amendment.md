# Capture evaluation · amendment 2: alignment centre, KCBS-carrier reference, sessions 3–4 (2026-12-03)

**Registered before any session-2 recording exists.** Session 2's loops start at 19:58 UTC. This file,
its scripts and the frozen files they call are hashed in [`MANIFEST.sha256`](MANIFEST.sha256), written
in the commit that adds them.

It changes how sessions 2, 3 and 4 are evaluated, for two reasons found on development data:
- the frozen alignment centre is wrong whenever reception starts late in a recording;
- the frozen envelope reference follows whichever 6100 kHz carrier is strongest, which in Japan is
  usually not KCBS's.

The listener, the passage rule, the capture choice, the scorer, the success rule and the 0.60
milestone are unchanged. Session 1 is final and is not re-evaluated.

## What the development data show

Sources: session M (opened), session 1 (its evaluation is final: no evaluation), November 28 (spent),
and two probes recorded today at 15:05 and 15:16 UTC. None of these decides anything.

### 1. The frozen alignment centre assumes reception starts at the recording's first sample

The keyed WAV's sample 0 is the start of group `first_counter`, the first group with data, not the
start of the 6140 kHz recording. `--centre-from` assumes they coincide.
- The DRM group counter advances once per 1.2 s. Each recording bounds the station time of its first
  group: no earlier than its start minus 1.2 s, no later than its end plus 1.2 s minus the timeline
  length.
- Nine development recordings were used: session M seg01, 02, 04, 05 and 06, and session 1's four
  JL1EDU segments. Their bounds intersect in an interval 0.87 s wide, spanning November 28 to
  December 3. So a fixed counter clock `t(c) = T_REF + (c − 44,000,000) × 1.2 s` is good to about
  1 s.
- In session 1, segment 20261203T130215Z's first group starts about 172 s after the recording. The
  true alignment there lies far outside the ±30 s search. Session 1's outcome is unaffected: it
  stopped at the capture choice, before any alignment.

### 2. Three carriers share 6100 kHz at the Japanese receivers, and only one is KCBS

Line census, in 1 Hz bins of each recording's mean spectrum. Offsets are from 6100.000 kHz; both
UberSDR receivers agree to within 1 Hz.

| recording | lines (dB over the median bin) |
|---|---|
| November 28 (sample release, ≈ 02:02 UTC by the counter clock) | −54 Hz, 54 dB; nothing else above −35 dB re the carrier within ±400 Hz |
| session 1 JL1EDU, 13:02–13:08 UTC | −57 Hz 48 dB, 0 Hz 46.5 dB |
| session 1 JL1EDU, from about 13:08 UTC | −89 Hz 43–48 dB, 0 Hz 37–39 dB; the −57 Hz line gone |
| session M Edogawa, 20:27 UTC to 00:00 UTC | −87 Hz and +0/+1 Hz; no line near −55 Hz (≤ −40 dB re the strongest) |
| probe JL1EDU, 15:05 UTC | −88 Hz 46–53 dB, −1 Hz 40–47 dB |

- **November 28's reference.** Its single carrier, at −54 Hz in that file, carried the DRM
  programme. The same file set's 3250 kHz and 999 kHz channels carry other programmes: alignment
  peaks 0.12 and 0.13, no clear peak.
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

### 3. Coherent detection on the KCBS line (November 28, spent; seen before this registration)

Frozen scorer, November 28 panels, centre 0:

| reference | alignment peak (runner-up) | base | v3 `solver_p_g` | shuffled control |
|---|---|---|---|---|
| `am_envelope.py` (frozen) | 0.858 (0.227) at −5.30 s | 0.410 / 0.411 | 0.618 / 0.567 | 0.279 / 0.288 |
| `am_coherent.py` (this amendment) | 0.860 (0.224) at −5.30 s | 0.419 / 0.427 | 0.639 / 0.604 | 0.290 / 0.300 |

- Coherent detection is linear in the KCBS sidebands and ignores the other carriers' modulation. On
  November 28's clean channel it raises every render's score slightly.
- These numbers are reported, not claimed. November 28 is spent for v3, and no version can claim the
  milestone from it.

## Changes (sessions 2, 3 and 4)

[`run_capture_eval2.sh`](run_capture_eval2.sh) `RAW FROM TO OUT [RX]` replaces `run_capture_eval.sh`.
The frozen runner is not run on session 2 or later.

1. **Reference.** Each candidate's 6100 kHz partner goes through [`am_coherent.py`](am_coherent.py):
   - the KCBS line is the strongest 1 Hz bin within [−70, −40] Hz;
   - coherent detection on it, then the frozen reference's 4,400 Hz low-pass and 70–3,500 Hz band-pass.
2. **Carrier screen.** A candidate is kept only if its partner's KCBS line stands at least **20 dB**
   above the median bin within ±200 Hz. This uses the AM channel alone, before any decode.
   - November 28: 54 dB.
   - Session 1's two early JL1EDU segments: 35 dB each.
   - Its two later segments: −3.3 and +0.6 dB.
   - Session M seg01: −2.9 dB.
3. **Centre.** [`counter_centre.py`](counter_centre.py):
   - `t(first_counter) − station_t0(AM timing file)`;
   - `T_REF = 1795934381.232` (unix seconds at which group 44,000,000 starts).
4. **Unchanged.** These all keep their frozen form:
   - the candidate rule (same receiver, stamps within 10 s, both at least 140 s);
   - `keyed_listen.py` with default options;
   - the capture choice;
   - the passage rule;
   - the listeners;
   - the ±30 s search;
   - the void rule (peak < 0.30, or runner-up > 0.7 × peak);
   - the per-WAV lag;
   - the 5 s shift control;
   - the v3 success rule and the 0.60 milestone.

## Sessions and the order of evaluation

| session | recording (UTC) | directory | evaluation window |
|---|---|---|---|
| 2 (as registered) | 2026-12-03 19:58–23:30 | `work/cap-dec03/raw-s2` | 20261203T195500Z–20261203T233500Z |
| 3 | 2026-12-04 00:25–04:05 | `work/cap-dec03/raw-s3` | 20261204T002000Z–20261204T041000Z |
| 4 | 2026-12-04 10:25–13:58 | `work/cap-dec03/raw-s4` | 20261204T102000Z–20261204T140000Z |

- **The loops.** [`start_session.sh`](start_session.sh) starts the same four frozen
  `record_loop.sh` loops: JL1EDU and Edogawa, each on 6140 and 6100 kHz.
- **Why sessions 3 and 4.**
  - Session 3 covers the hours of November 28's working reference.
  - Session 4 covers the evening hours when session 1 received KCBS's carrier.
  - Session 2's hours match session M's, when Edogawa received no KCBS carrier. So session 2 may give
    no evaluation.
- **Order.** Evaluations run in this order:
  1. session 2 JL1EDU;
  2. session 2 Edogawa (`RX=edo`);
  3. session 3 JL1EDU;
  4. session 3 Edogawa;
  5. session 4 JL1EDU;
  6. session 4 Edogawa.

  The first run that scores, with an alignment that is not void, decides. Each run before it gives no
  evaluation: no candidate, no valid passage, or a void alignment. Once one run decides, no later
  session is decoded for this protocol, and its recordings may be stopped.
- **Output directories:** `work/cap-dec03/eval-sN` for JL1EDU and `work/cap-dec03/eval-sN-edo` for
  Edogawa.
- **Carousel-v1 arm P** keeps its registration: sessions 1 and 2. It reuses `keyed_listen.py`
  outputs from these directories where they exist. Otherwise it runs the same default call itself.

## Disclosures

- **Before registering, I looked at the following development data:**
  - session M's 6100 kHz channels (seg01, 02, 04, 05);
  - session 1's 6100 kHz channels and keyed outputs, beyond the frozen evaluation;
  - November 28's 3250, 999 and 3205 kHz sample files;
  - the two probes. At 15:05 and 15:16 UTC the DRM was off air: no MSC output.
  - `../am_sync.py` and `../../sessM-desc/notch.py` were exploratory and are not used.
- **The coherent detector was tried on November 28 before this registration.** The table above gives
  every number seen. The choice of detector rests on the co-channel census (section 2), not on those
  scores.
- **A dry run of `run_capture_eval2.sh` on session 1** (`work/amend2-dryrun-s1`, development) checked
  the carrier screen and the chain. Its result is in [`dryrun-s1.md`](dryrun-s1.md).
