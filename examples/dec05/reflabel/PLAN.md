# Reference-assisted hidden-key labels · plan and analysis note (2026-12-05, development)

**Status: written before any hidden-role label was compared with the frozen listener v3.** Development
work on development data. It decides nothing, registers nothing and changes no registered result. The
labels may train or tune solvers; anything they train is a new version with its own freeze. v3 stays
frozen and is only measured. Consult memo: `docs/consult/mythos-reflabel.md` on branch
`claude/mythos-reflabel-consult`.

## Data

- The December 4 streams probe (`data-dec04-streams`), 21:47–22:30 UTC: the 6140 kHz I/Q of both receivers,
  re-run through `scripts/keyed_listen.py` unchanged (`keyed.192` and `keyed.wav` reproduce the packed hashes
  bit for bit), and the KCBS-3 HLS stream, which carried the DRM programme near-live at 22:00–22:26:18 UTC
  (`examples/dec04/streams/probe-2000.md`).
- These recordings are development data and may never serve a registered test.

## Method

1. `ref_audio.py`: the KCBS-3 segments decoded as one continuous file on the PDT clock.
2. `align.py`: per 9.6 s window, masked log-mel correlation of the keyed render against the stream,
   lag L = PDT − DRM time in [170, 182] s, parabolic peak. Windows with r >= 0.6 give a piecewise-constant
   lag; a slot is aligned only if every covering window agrees within 3 ms.
3. `enc_dump.py` / `reftrack.py`: the stock TS 26.443 encoder (13.2 kb/s SWB, DTX off) with a read-only
   hook in `pre_proc()` dumps the unquantised end-frame LSF, open-loop pitch, voicing and energy of every
   frame, at 20 sub-frame offsets (1 ms grid).
4. `calib.py`: the frame offset δ minimising the median LSF error against exact role-0 ACELP words.
   On jl1edu 22:00:59, δ = −1 ms (median mean-abs error 64 Hz; 117–138 Hz at ±50–60 ms).
5. `reflabel.py`: for each accepted, complete, aligned group and role, every (k0, k1) key is scored by
   the reference term alone: a per-dimension Laplace mixture of (decoded LSF − reference LSF − bias),
   bias and scale fitted on that recording's exact role-0 words, plus a log 1e-3 penalty for an LSF
   index the decoder flags invalid. Decoded LSFs come from the `lsf_sweep.py` tables (all 65,536
   plaintexts from the frame's real state). Two rounds per role. Order: v1, v0 (pseudo-hidden known
   keys: validation), then 2, 3, 2.
   - No codec-continuity term (anchors, inversion counts, priors) enters the label score, so the
     comparison with v3, whose re-ranker leans on those, is not circular.

## Label tiers (fixed now)

- **Standard:** nframes >= 4, margin (best − runner-up key) >= 10, both even/odd split-half picks equal
  the full pick, smax − (per-frame random-mask null max) >= 20.
- **Strict:** standard, and every per-bit flip margin >= 20, and nframes >= 6.
- Per (counter, role) the final labelling pass counts. Receivers are pooled; a counter whose two
  receivers give different accepted labels is dropped from both.

## Checks on the labels

- **Validation:** exact 16-bit recovery of pseudo-hidden role-1 and role-0 keys, by tier.
- **Shifted-reference null:** the same run with the reference moved by +3 groups (3.6 s), truth absent.
  Accepted hidden labels there are false; required under 1% at the standard tier.
- **Withheld codec evidence:** under the label key, the share of frames whose decoded LSF is invalid
  (BER flag) or pre-sort inverted. The label score never uses these. True keys should look like exact
  words (inversions about 0.05); wrong keys like the frame's base rate over all plaintexts.

## The v3 comparison (descriptive)

Frozen v3 (`examples/dec03/live-v2/hidden_listen_v2.py` with `work/dec03-rerank/model-v3-signed-nostatic.pkl`)
runs on the same keyed directories. Its `joint.npz` picks for roles 2 and 3 are joined to standard-tier
labels by counter and role. Tables, per role and pooled:

| quantity | definition |
|---|---|
| n | labelled roles with a v3 pick |
| v3 top-1 | v3's (k0, k1) equals the label |
| v3 j0 | v3's k0 equals the label's |
| v1 pick top-1 | lsf_joint's chain pick before the re-ranker |
| label in top 32 | the label is among v3's chain top 32 |
| gate coverage, precision | share with conf >= 0.7; top-1 among them |
| gated and contradicted | picks v3 accepts that the label contradicts |

Strata: the role's ACELP frame count (4–9, 10–14, 15) and its majority coder family (GENERIC
0x50–53/0x98–9b, VOICED 0x58–5b, TRANSITION 0x60–63, GSC/INACTIVE 0x70–77). The strict-tier subset is
reported beside the standard one. Roles that can be labelled are the easier ones (enough ACELP frames),
so the pooled figure flatters v3; label coverage is reported beside each figure.

## Hygiene

- No raw recordings or stream audio go into `main`.
- The consult session ran one recursive `grep` from the repository root over `*.md` and `*.py`, which
  traversed `contrib/kcbsdrm/reference/` and `keys/`; its output was filtered to drop those paths and
  nothing from them was shown (disclosed in the memo).
