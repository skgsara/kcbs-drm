# Capture evaluation of hidden-role listener v3: result

**No evaluation.** All registered sessions were recorded and run, and none produced a scoreable
passage. So the prospective capture test neither supports nor refutes v3 on a live broadcast. No
hidden-role listener output was scored.

**Where the record is.**
- The protocol is [`protocol.md`](protocol.md).
- Its amendments are [`amend2/amendment.md`](amend2/amendment.md), registered at `f701e2b`, and
  [`amend3/amendment.md`](amend3/amendment.md), registered at `7dafd18`, for session 4 only.
- Every run, restart and decision is in [`addenda.md`](addenda.md).

## Runs

| session (UTC) | receiver | runner | exit | reason |
|---|---|---|---|---|
| 1 · Dec 3, 12:55–14:02 | JL1EDU | frozen | no valid segment | 0–2 eligible windows per segment |
| 1 | Edogawa | frozen | no valid segment | 0 eligible windows |
| 2 · Dec 3, 19:58–23:30 | JL1EDU | amendment 2 | 4 | the one screen-passing segment had 3 eligible windows |
| 2 | Edogawa | amendment 2 | 8 | reference check: coarse peak 0.093 < 0.45 |
| 3 · Dec 4, 00:25–04:05 | JL1EDU | amendment 2 | 3 | no usable segment: carrier at the noise or under another carrier; 5 of 15 unpaired after drops |
| 3 | Edogawa | amendment 2 | 3 | no usable segment: carrier at the noise or under another carrier; 8 of 12 unpaired after drops |
| 4 · Dec 4, 10:25–13:58 | JL1EDU | amendment 2, recorded under amendment 3 | 8 | reference check: coarse peak 0.058 |
| 4 | Edogawa | amendment 2, recorded under amendment 3 | 8 | reference check: coarse peak 0.098 |

By amendment 2's end clause, the evaluation ends with no evaluation. Any further session needs a new
registration, made before its data exist.

## What stopped it (descriptive, decides nothing)

- **Reception stopped five of the eight runs** before any reference check:
  - session 1 on eligible windows;
  - session 2 JL1EDU on a passage with 3 eligible windows;
  - session 3 on the carrier screen and on unpaired segments.
- **In the other three, the AM reference did not align with the keyed DRM audio.** The test aligns
  the decoded audio with KCBS's own 6100 kHz AM programme.
  - Each had that carrier isolated, 24–35 dB over every other carrier in its worst 60 s block, and a
    valid passage.
  - Yet the coarse alignment peak was 0.058–0.098, against a threshold of 0.45.
  - By amendment 2's noise calibration, a matching programme at those carrier levels (40.5–43.9 dB
    over the median) would give about 0.47–0.52.
  - The three cover two broadcast intervals:
    - Dec 3 22:20–22:40 UTC, a KST morning (Edogawa);
    - Dec 4 10:25–10:45 UTC, a KST evening (both receivers).
  - This fits the caution that the DRM service carries a different programme from 6100 kHz AM, at
    least at these hours. It does not prove it.
  - A later descriptive diagnosis on development data ([refdiag](../../dec04/refdiag/README.md))
    finds the three peaks at chance. Outside the ±30 s search, the DRM matched the AM in one
    recorded item in session 2 (AM first by 260 s) and probably in a shorter stretch in session 4
    (DRM first by 714 s, found post hoc). It changes no registered result.
- **The carrier was rarely usable.**
  - **Daytime (session 3).** From about 00:45 UTC, KCBS's carrier was at most 3.3 dB over the median
    in every screened segment.
  - **Evening (session 4).** From 10:45 UTC, every screened segment had at least one 60 s block in
    which another station on 6100 kHz was stronger than KCBS. KCBS's carrier itself fell below the
    median from 13:25 UTC.
- **Recording.**
  - Session 3's frozen loops lost pairs to stamp drift after single drops.
  - In session 4, amendment 3's grid loops limited a single drop to the rest of one 20-minute cell.
    JL1EDU paired 12 of 13 segments through four drops, and Edogawa 9 of its 12 segments of at least
    140 s.
  - One of Edogawa's losses was the simultaneous-connect case that amendment 3 disclosed.

## What a new test would need

- **A reference that carries the DRM programme itself.** For example, the same programme published
  elsewhere at a known time, or a simultaneous channel verified to share the DRM feed (as 6100 kHz
  did on November 28).
  - Among points a new protocol could weigh, the later diagnosis
    ([refdiag](../../dec04/refdiag/README.md)) lists a check of programme identity on development
    data before registering, with a wide lag search against same-AM nulls. The shared audio it found
    came at −260 s and +714 s, not at November 28's −5 s.
- **Receivers.** The December 3 evening handoff planned receivers nearer Pyongyang if this test gave
  no evaluation.
  - They would help the carrier screen, which stopped session 3 and most session-4 segments.
  - They are unlikely to fix the reference check if, as the three failed checks suggest, the AM
    programme itself differs from the DRM programme at these hours.
- **A registration before any data,** with fresh held-out material. Hidden-role listener v3 stays
  frozen as registered.
