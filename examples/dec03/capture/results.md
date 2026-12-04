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
| 1 · Dec 3, 12:55–14:03 | JL1EDU | frozen | no valid segment | 0–2 eligible windows per segment |
| 1 | Edogawa | frozen | no valid segment | 0 eligible windows |
| 2 · Dec 3, 19:58–23:30 | JL1EDU | amendment 2 | 4 | the one screen-passing segment had 3 eligible windows |
| 2 | Edogawa | amendment 2 | 8 | reference check: coarse peak 0.093 < 0.45 |
| 3 · Dec 4, 00:25–04:05 | JL1EDU | amendment 2 | 3 | no segment passed the carrier screen |
| 3 | Edogawa | amendment 2 | 3 | no segment passed the carrier screen |
| 4 · Dec 4, 10:25–13:58 | JL1EDU | amendment 2, recorded under amendment 3 | 8 | reference check: coarse peak 0.058 |
| 4 | Edogawa | amendment 2, recorded under amendment 3 | 8 | reference check: coarse peak 0.098 |

By amendment 2's end clause, the evaluation ends with no evaluation. Any further session needs a new
registration, made before its data exist.

## What stopped it (descriptive, decides nothing)

- **The AM reference did not carry the DRM programme.** The test aligns the decoded audio with KCBS's
  own 6100 kHz AM programme.
  - Three segments had that carrier isolated, 24–35 dB over every other carrier in their worst
    60 s block, and a valid passage.
  - Yet the AM programme did not follow the keyed DRM audio. The coarse alignment peak was 0.058–0.098,
    against a threshold of 0.45.
  - The three cover two receivers, a KST morning (session 2) and a KST evening (session 4).
  - This fits the caution that the DRM service carries a different programme from 6100 kHz AM, at
    least at these hours.
- **The carrier was rarely usable.**
  - In daytime (session 3) it was at the noise.
  - In the evening another station on 6100 kHz was stronger than KCBS for most of the session.
- **Recording.** Session 3's frozen loops lost pairs to stamp drift after single drops. Amendment 3's
  grid loops fixed this for session 4: JL1EDU paired 12 of 13 segments through four drops.

## What a new test would need

- **A reference that carries the DRM programme itself.** For example, the same programme published
  elsewhere at a known time, or a simultaneous channel verified to share the DRM feed. A nearer
  receiver alone would not help, since the AM programme differed even where the carrier was clean.
- **A registration before any data,** with fresh held-out material. Hidden-role listener v3 stays
  frozen as registered.
