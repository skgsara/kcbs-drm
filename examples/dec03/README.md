# December 3: which hidden ACELP bytes matter, and whether they can be identified

With exact role-0 words from one IQ ([December 2](../dec02/README.md)), the next lever is the 27
hidden key bytes per group. This directory has three kinds of work:
- measurements on the real November 28 broadcast of what each masked byte is worth;
- development probes on the two DEV captures of whether the bytes can be identified from codec
  structure;
- the bit layouts these rest on.

Nothing here is registered or frozen. All of it is development work.

## 1. Bit layouts at 13.2 kb/s SWB ([acelp-fields](acelp-fields/), [pitch-byte](pitch-byte/))

A masked byte j covers frame bits 8+24j … 15+24j. The params decoder's field log on exact role-0
words gives:

| mode | LSF | pitch sf0 | sf1 | sf2 | sf3 |
|---|---|---|---|---|---|
| GENERIC 0x50–53 | 6–10, 11–25, 26–40, 41–42 | 10 b @54, lag 20 + i/4 | 6 b rel @99 | 9 b abs @140 | 6 b rel @184 |
| VOICED 0x58–5b | 6, 7–9, 10–12, 13–27, 28–42 | 10 b @52, lag 17 + i/4 | 5 b rel @97 | 5 b rel @145 | 5 b rel @185 |

Relative lags are `round(previous) − d + i/4`, with d = 8 (6 b) or 4 (5 b), and the window clamped to
the lag range. This reproduces the decoder for 95–100% of frames, and every mismatch is at the range
edges.

Consequences:
- Byte j2 is GENERIC sf0 index bits 7..0, or VOICED sf0 index bits 5..0 followed by two non-pitch bits.
- GENERIC sf2 and sf3 lie in clear bits, so every GENERIC frame's last-subframe lag is known, even in
  a hidden role.
- In VOICED frames, sf1–sf3 are clear deltas from sf0, so j2 fixes the whole contour.

## 2. What a byte is worth on air ([byte-value](byte-value/))

Every ACELP role-0 word of the keyed November 28 stream (2,840 words) is degraded in one masked byte
class. Scores are primary-panel eSTOI against the 6100 kHz AM simulcast, with the lag chosen on the
secondary panels. The baseline is 0.411 / 0.411.

| degradation | neighbour fill (the role-1 word's byte) | one random XOR per group and byte (3 seeds, mean) |
|---|---|---|
| j0 | 0.301 / 0.321 | 0.271 / 0.296 |
| j1 | 0.358 / 0.359 | 0.355 / 0.359 |
| j2 | 0.373 / 0.392 | 0.371 / 0.374 |
| j3 | 0.410 / 0.404 | |
| j4 | 0.404 / 0.408 | |
| j0 + j1 | 0.282 / 0.301 | 0.257 / 0.275 |
| j0–j2 | | 0.228 / 0.247 |
| j0–j4 | 0.257 / 0.285 | |
| all ACELP role-0 words erased | 0.257 / 0.283 | |

The random-XOR column is what a falsely accepted key byte does: one fixed wrong XOR across the
group's words.
- A wrong j0, or a wrong j0 + j1, is no better than concealing the words.
- A wrong j0–j2 is worse than concealing them.
- A wrong j2 alone costs only about 0.04. eSTOI barely sees pitch errors, so for this target the
  decode gate belongs on the LSF bytes. A wrong pitch is still audible, which is why A1's
  energy-based map ranks j2 first.

The intelligibility value sits in j0 and j1, in that order.

## 3. Pitch byte identification on DEV ([pitch-byte](pitch-byte/))

[`pitch_dev2.py`](pitch-byte/pitch_dev2.py) builds the exact candidate contour for each of the 256 key
values and scores three terms:
- the transition from the previous frame's sf3, where it is known;
- the transition into the next frame's sf0;
- for GENERIC, the in-frame step to the clear sf2.

Densities are trained on the other capture's exact role-0 → role-1 pairs. Two pseudo-hidden contexts
are tested:
- role 1 (key byte `ks[13]`; exact role 0 on the left), standing in for role 2;
- role 0 (`ks[2]`; exact role 1 on the right, and on the left only a GENERIC role 3's clear sf3),
  standing in for role 3.

Whole-byte top-1 is only 6–14%. The low key bits move the lag by ¼–1 sample, which is less than the
natural frame-to-frame pitch movement. Per bit, across both captures and both contexts:

| key bit | correct at margin ≥ 0 | correct / coverage at flip margin ≥ 4 |
|---|---|---|
| 7 | 0.95–0.98 | 0.98–1.00 / 0.82–0.91 |
| 6 | 0.92–0.95 | 0.99–1.00 / 0.66–0.82 |
| 5 | 0.87–0.94 | 0.99–1.00 / 0.57–0.67 |
| 4 | 0.77–0.83 | 0.96–1.00 / 0.25–0.43 |
| 3 | 0.72–0.75 | 0.95–1.00 / 0.06–0.26 |
| 2–0 | about 0.5 | no coverage |

The coarse lag is identifiable and the fine lag is not. Since a wrong j2 costs little eSTOI, the
fine bits can take their best-scoring value.

([`pitch_dev.py`](pitch-byte/pitch_dev.py) was the first, index-only version.)

## 4. LSF bytes on DEV ([lsf-pair](lsf-pair/))

[`lsf_scan.py`](lsf-pair/lsf_scan.py) runs the params decoder over DEV groups. At each pseudo-hidden
frame it evaluates all 256 values of one masked byte and keeps each candidate's decoded end-frame
LSF vector and decoder flags. [`lsf_score.py`](lsf-pair/lsf_score.py) scores four terms:
- decoder validity;
- LSF transitions to the received ACELP neighbours;
- the number of gaps at the 70 Hz reorder clamp, which fires on about 13% of exact frames.

Results are pending.
