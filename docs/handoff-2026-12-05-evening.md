# Handoff — 2026-12-05 evening (music policy: EA killed, E3 hybrid adopted; roadmap recentred)

Development session on `claude/jolly-johnson-bzatfi`. Sealed `contrib/kcbsdrm/reference|keys` untouched; v3
frozen; no registered result changed. Three units landed and pushed; the exact-music blocker is unchanged and
is the fork for next session.

## Done this session

1. **Erasure-aware TCX20 decode — built, validated, killed** ([`examples/dec05/music/ea/`](../examples/dec05/music/ea/README.md)).
   `tcx_ea` is the TCX20 probe with a per-frame control byte that zeros spectral lines whose magnitude depends on
   an unknown masked byte, handles the then-unknowable sign positions, and concealing frames whose pre-spectrum
   fields are unknown. `validate_ea.py` proves it correct (`all_ok`): EA-off = `EVS_dec -no_delay_cmp`, and
   `k=5..10` are bit-identical however the unknown bytes are filled. `pricetcx.py` priced it as free truth on
   five syn-dev music sources: **EA is not worth keeping for TCX20.** At the reachable `j0..j8` state random-fill
   costs 27.6% equivalent erasure vs EA's best 34.3%; at the real `j0..j4` state nothing beats concealment.
   Decided policy: conceal until the `j5..j8` solver commits, then random-fill `j9/j10` (no EA).

2. **E3 coverage floor with the real bursty gap patterns** ([`examples/dec05/music/E3.md`](../examples/dec05/music/E3.md)).
   Four arms, word-aligned through `tcx_ea`, real keyed/received-unkeyed/missing group patterns imposed.
   **Control passes** (zero-gap arm a = 64.3% ≈ A1 64%). The hybrid's win is the **received-unkeyed group**:
   estimator LSD ~10 vs conceal ~55, cutting DEV end-to-end LSD ~15 → ~10.4. In **missing** gaps nothing fills
   (estimator is silent, loses to PLC), so the December-4 single-receiver floor (coverage 0.23–0.24, bursts to
   187 groups) is bounded by **reception** — the lever is multi-receiver merge, not fill. Arm d (estimator in
   hidden roles of keyed groups) killed; arm b (estimator everywhere) dominated. Adopted gap policy: estimator
   for received-unkeyed, PLC for missing, exact role 0 where keyed.

3. **Roadmap recentred** ([`docs/roadmap.md`](roadmap.md)) on the owner's stated goal — decode KCBS-2 from raw
   IQ alone with good audio for music (TCX20, HQ) and speech, and contribute upstream to Dream, DecDRM,
   OpenWebRX/OpenWebRX+, KiwiSDR and onair — with a quality bar and current standing per content class, the
   end-to-end IQ-only pipeline status, the remaining work in priority order, and the upstream order from the
   desk study. README pointer updated.

## Honest state of "good audio from IQ"

- **Speech:** in good shape. Real-broadcast listener v3 eSTOI 0.70–0.75 (keyed 0.455, ceiling 0.92), above the
  0.60 intelligibility bar; needs the fixed-codebook (`j2`) bits and a registered capture.
- **Music TCX20:** the cheap path tops out at ~27.6% equivalent erasure and needs the `j5..j8` solver to clear
  its wrong-commit bar; `j9` is barred, `j10` blind; EA ruled out.
- **Music HQ:** the one unexploited exact-music route (no barred byte), but exact *envelopes* close only 3–5% of
  the gap (fine structure is 7.6 of 8.6 dB/frame), and the whole-role Stage-2 pipeline is known-broken.
- **Coverage:** 22–33% complete groups; reception-bound in bursts — multi-receiver merge is the lever.

Exact music from codec redundancy remains **the** blocker (gate A2 retired per-group bit-exact; milestone is
perceptual).

## The fork for next session

- **A — Exact-music push (HQ).** Rebuild `hq_enum_probe`, measure the envelope-beam + TCQ-termination
  false-accept rate, attempt whole-role HQ recovery (fix the broken byte-wise Stage 2). Highest payoff for music
  quality, highest research risk.
- **B — TCX20 `j5..j8` solver to the wrong-commit bar**, on real geometry via the free-truth role-0 pose. This
  is the path to the 25% music bar; needs the A3.1-T solver code rebuilt and re-run with its gate.
- **C — Resume the paused probe / registered-capture prep** (task #2; tools `examples/dec05/stream-test/`
  `ref_runs.py`, `align_fast.py` validated, not yet committed).

## Standing rules (unchanged)

Never open/list/hash `contrib/kcbsdrm/reference|keys`. Session E reserved; Nov 27/28 spent (descriptive only);
v3 frozen. No raw/stream audio in `main`. Data branches only with the owner's go-ahead. Never a plain
`git fetch origin`; fetch branches by name. Develop/commit/push on `claude/jolly-johnson-bzatfi`; no PR unless
asked. Commit trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` and the `Claude-Session` line.
