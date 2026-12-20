# KCBS-2 DRM roadmap — raw IQ to good audio, and upstream

**The goal.** Decode North Korea's KCBS-2 DRM service from a raw I/Q recording alone, produce good-quality
audio for every content class it carries — music (EVS TCX20 and HQ transform frames) and speech (EVS ACELP)
— and contribute the decoder to the open receiver projects so anyone can listen: Dream, DecDRM, OpenWebRX /
OpenWebRX+, KiwiSDR, and onair.

Nothing in the broadcast is decoded with a key from a receiver: the whole chain runs from the I/Q. Role-0 EVS
words (one slot in four) come out exact wherever a group's text tail is recovered; the other 27 masked bytes
per group are the research frontier. The records below describe the work behind this plan.

- [Next-session brief for maintainer outreach, 2026-12-20 UTC](next-session-outreach-2026-12-20.md) — current. The
  owner decided on 2026-12-20 UTC to start maintainer outreach one by one under D8 (KiwiSDR first, then DecDRM) before
  building additional local offline host integrations, to defer the milestone M1 follow-up to a dedicated session, and to
  keep `STATUS-JSON.md`, `kcbs-receiver`, `upstream/adapters/openwebrx-plus/kcbs.py`, intra-epoch `seq` counting, and
  the `KCBS_ENABLE_KEYS=1` plus `KCBS_ENABLE_DEMOD=1` guard unchanged.
- The [owner confirmed offline Dream demodulation](owner-decisions-dream-2026-12-20.md) at `021ee37` (merged into `main`
  at `df7ad90`; [`upstream/kcbs-dream/`](../upstream/kcbs-dream/README.md),
  [brief](next-session-dream-2026-12-14.md)). The [owner accepted the six step 8 proposals](owner-decisions-step8-2026-12-14.md)
  at `41af022` (recorded at `3a41717`). All six messages remain unsent; each maintainer contact needs separate owner
  approval under D8.
- The [owner accepted step 7](owner-decisions-step7-2026-12-14.md) at `b9e2aaa`.
  The [independent checks](upstream-adapter-checks.md#independent-results) used selected host
  interfaces and simulations. The [step 7 brief](next-session-adapters-2026-12-14.md) records the scope.
- The [owner confirmed step 6](owner-decisions-step6-2026-12-14.md) on 2026-12-14 UTC. The
  [receiver](../upstream/kcbsd/README.md) and [local EVS wrapper](../upstream/evs-plugin/README.md) passed
  independent verification. The [step 6 brief](next-session-kcbsd-2026-12-13.md) records their scope.
  The step 6 merge into `main` is `3bb0208`.
- [Next-session brief: libkcbs-keys implementation and parity, 2026-12-13](next-session-libkcbs-keys-2026-12-13.md)
  -- superseded (step 5 `libkcbs-keys` confirmed by the owner on 2026-12-13 and merged into `main` at `9484ed6`).
- [Next-session brief: libkcbs-core implementation and parity, 2026-12-13](next-session-libkcbs-core-2026-12-13.md)
  -- superseded (step 3 `libkcbs-core` merged at `eaf1daf`; step 4 layer-L2 spec and vectors confirmed in
  [L2 owner decisions of 2026-12-13](owner-decisions-l2-2026-12-13.md) at commit `d639b0f`).
- [Next-session brief: upstream preparation, spec side, continued, 2026-12-13](next-session-upstream-prep-2026-12-13.md)
  — superseded (spec rounds 29 and 30 accepted, WIP labels dropped, and confirmed in
  [owner decisions of 2026-12-13](owner-decisions-2026-12-13.md) at commit `4339b80`).
- [Next-session brief: upstream preparation, spec side, 2026-12-11](next-session-upstream-prep-2026-12-11.md) —
  superseded as the prompt; its sections on what the spec side may read, "Do not change", "Checks" and "Fresh
  container" still apply.
- [Next-session brief: readability pass, 2026-12-11](next-session-readability-2026-12-11.md) — superseded; the brief
  for the readability pass, whose record is [readability-review-2026-12-11.md](readability-review-2026-12-11.md).
- [Upstream work plan, 2026-12-11](upstream-prep-plan-draft-2026-12-11.md) — reviewed by the upstream-preparation
  session and decided by the owner on 2026-12-11.
- [Next-session brief, 2026-12-11](next-session-2026-12-11.md) — superseded; the brief for the session that wrote
  the M1 Registered Report.
- [Next-session brief, 2026-12-06](next-session-2026-12-06.md) — archived pre-freeze build brief (kept for its detailed
  fresh-container rebuild recipe).
- [December 5 M1 build handoff](handoff-2026-12-05-m1-build.md) — the working log, with dated addenda up to
  2026-12-06 night: two-receiver merge and soft
  combining measured, gap-only listen (estimator retired as an M1 gap fill), clean-room core, scout rounds 1–2,
  what is built and what is not. Addendum (later the same day): the three analysis specs were revised twice and
  independently re-reviewed (still WIP, not frozen), Mythos answered five questions on them
  ([`consult/mythos-specs-reply-2026-12-05.md`](consult/mythos-specs-reply-2026-12-05.md)), and the one wrong
  reflabel key was traced to a batch-audit effect ([`KEY-44406886.md`](../examples/dec05/reflabel/KEY-44406886.md)).
- [December 5 night handoff](handoff-2026-12-05-night.md) — keying correction, blind re-listen,
  M1 freeze draft. Supersedes the evening handoff on the gap policy.
- [December 5 evening handoff](handoff-2026-12-05-evening.md) — the music policy decisions (EA killed, E3 hybrid
  adopted — note the hybrid/estimator was later dropped; see the night handoff) and the fork for the next session.
- [IQ-only roadmap and decision gates](iq-only-roadmap.md) — the hidden-byte research, its registered gates,
  and the per-day measurements.
- [Upstream hosts desk study](upstream-hosts-2026-12-05.md) — per-project integration, licence and reach
  analysis for KiwiSDR, OpenWebRX+, Dream and DecDRM, with the recommended architecture (one decoder, many
  thin adapters) and order of work.

## M1 status and the way to the report (2026-12-11)

M1 is the shippable bar: music covered deliberately, safely and measured, with the registered numbers coming from
whole pre-fixed capture blocks that were analysed only after the analysis pieces were frozen
([plan](M1-capture-plan-2026-12-05.md), [protocol](M1-protocol-2026-12-05.md),
[amendments](M1-amendments-2026-12-06.md), [owner decisions](M1-owner-decisions-2026-12-06.md)).

| step | status |
|---|---|
| Protocol, capture plan, three analysis specs (`ANALYSIS`, `ROLE1-TRUTH`, `LISTEN-SESSION`) | **frozen** at commit `dba4e55` (`ANALYSIS-SPEC.md` `f36e243b...`, `ROLE1-TRUTH-SPEC.md` `b7dca063...`, `LISTEN-SESSION-SPEC.md` `56d44837...`) |
| Scout (4 rounds, 40 minutes, development data) | **done**: round 3 (08:30 UTC) and round 2 (20:40 UTC) open on 6140 kHz, rounds 1 and 4 (18:00 and 15:45 UTC) closed; placement notes in `examples/dec05/m1-capture/results/` |
| Registered block 1 (`20261206T085500Z`, 08:55–14:55 UTC) | **recorded & analysed** (`data-dec06-m1-block1`, 308 cells, manifest `22e8cf4`; `3205`: `N1=38.32%`, `N2=88.16%`; `6140`: `N1=44.63%`, `N2=88.09%`; `C9` within all tolerances) |
| Registered block 2 (`20261206T204500Z`, 20:45–23:55 UTC) | **recorded & analysed** (`data-dec06-m1-block2`, 56 cells, manifest `6d938cf`; `3205`: `N1=20.93%`, `N2=90.39%`; `6140`: `N1=42.06%`, `N2=91.09%`; record `examples/dec05/m1-capture/results/session/block-20261206T204500Z-record.md`) |
| Replacement block 3 (`20261208T204500Z`, 20:45–23:55 UTC) | **recorded & analysed** (`data-dec08-m1-block3`, 122 staged cells + 2 early pre-native open cells, manifest `13137c8` 124 cells; `3205`: `N1=5.24%`, `N2=89.76%`; `6140`: `N1=13.58%`, `N2=93.02%`; provides night 2 alongside night `2026-12-06`; record `examples/dec05/m1-capture/results/session/block-20261208T204500Z-record.md`) |
| Stage 2: analysis pieces & freeze commit | **done**: units 1–4c, 5a (`a40b843`), 5b (`b85a63b`), 6, 7, 8a, 8b (`171b7ae`), 8c (`43c983c`), 8d (`c1e4387`), `update_pins.py` (`e5f6b5a`), and freeze commit F2 (`dba4e55`, pinning `receiver_m8.py`) all verified and committed |
| Pilot (development material, owner) | **done** (`320c6b4`, `answers-pilot.csv` `COMPLETE`, No Amendment 1; `LISTEN-SESSION-SPEC.md` §17 remains `None.`) |
| Stage 3: replay aggregate, `ROLE1` audit, Step 7 (`X1a`–`X1c`) | **done & archived** under `examples/dec05/m1-capture/results/{analysis,role1,step7}/`: Condition 5 `meets=True` on both `3205 kHz` (`N1=25.36%`, `N2=88.71%`, 8 progs, 43.92% HQ share) and `6140 kHz` (`N1=36.00%`, `N2=89.47%`, 9 progs, 45.40% HQ share), with qualified-music `label_caveat`; `ROLE1` `--rf-gate gated` `tier=partial`, `RR1 (F_ge_1)` fired on both bands (policy row unchanged); `X1a` `0` unnamed/inconsistent in every one of the 6 frequency-blocks (`1,693,740` decided slots on 3205 kHz, `2,047,500` on 6140 kHz) |
| Stage 3: registered listening session (owner) | **done (`status: VALID`)** (`e937902`, `dfc628b` in `examples/dec05/m1-capture/results/listen/`): `G1`–`G3` passed (`0` voids); `20/20` excerpts (`6/6` programmes) PASS E-half (`0` alt preferences); `CONDITION2_LISTEN = NOT_MEASURED (conceal-only half under-sampled: 0 informative of 20)` (`C_TESTED=0`); single informed listener; 63 s inter-sitting gap preserved verbatim in `answers-m1.csv` |
| M1 Registered Report | **written; owner decisions taken 2026-12-11** ([report](M1-registered-report-2026-12-11.md), [decisions](owner-decisions-2026-12-11.md)). **M1 is recorded as not met on this capture**: conditions 1, 3, 5 and 6 met (6 on the owner's sign-off of the label; its revised wording confirmed 2026-12-11), 4 met vacuously (committer off), condition 2 `NOT_MEASURED` (estimator-alone half PASS, single listener aware of the hypotheses; conceal-only half not tested, because no listened programme had 3 excerpts with at least 12 role-1 fill slots). An independent verifier accepted revision 3 on 2026-12-11 |

Decided by the owner on 2026-12-11 (report section 10): M1 not met on this capture (D1a); the music path goes on
through a prospective amendment that turns role-1 fill and solved role-2/3 slots off inside music, plus the
listening-rule amendment it needs, both frozen before a fresh registered capture (D1b (i)); meanwhile the codec-free
and key-free upstream preparation goes ahead (D1b (iii), D7), after a readability pass over the docs and code that the
owner put first on 2026-12-11 (done the same day: [record](readability-review-2026-12-11.md), followed by
[upstream preparation](../upstream/README.md)); the role-1 fill row stays unchanged for this
registration, and role-1 fill is never called "supported" (D2, RR1); the VALID session stands with the sitting gap
recorded (D3); the honest label is signed off, its revised wording confirmed (D5); shared-core licence
GPL-2.0-or-later with MIT at the EVS wrapper and KCBX (D6); no maintainer contact before `libkcbs-core` and `kcbsd`
are tested, then each contact approved one by one (D8). Still open: whether the two open block-3 cells (and
`work/m1-out/`) still exist on the recording machine (D4), and, later, the text of the two D1b (i) amendments and any
new capture blocks, each approved separately.

## Quality bars, per content class

"Good audio" is not one number. Each content class has its own bar and its own current standing. All figures
below are **development** measurements unless marked registered; the sealed TEST data decides nothing here.
Equivalent i.i.d. frame erasure (lower is better) is the music scale from the A1 harness; eSTOI (higher is
better, 1.0 = clean) is the speech scale.

> **Ship-bar decision (owner, 2026-12-05).** Good IQ-only *music* (M2 = 25% equivalent erasure) is not reachable
> this winter for either family (TCX20 `j9` unverifiable + roles 2–3 stopped; HQ whole-role acceptance broken;
> Mythos Q0, [`consult/mythos-evening-reply-2026-12-05.md`](consult/mythos-evening-reply-2026-12-05.md)). The
> **shippable bar is M1** — music handled deliberately, safely and measured (the six M1 conditions), *not* "music
> sounds good." **M2 stays an ongoing research goal**, and dedicated M2 solver spend (further TCX20 solver work,
> roles 2–3, the two-signal mode) is **on hold**. Speech and the codec-free/key-free layers are unaffected by this.

> **M1 Stage 2 frozen + Stage 3 registered analysis and listening COMPLETE (2026-12-11).** Under the frozen M1
> protocol ([`M1-protocol-2026-12-05.md`](M1-protocol-2026-12-05.md), owner signed off 2026-12-05) and freeze commit F2
> (`dba4e55`), all three registered capture blocks (`20261206T085500Z`, `20261206T204500Z`, and replacement block 3
> `20261208T204500Z`), cross-block aggregation (`Condition 5 meets=True` on both `3205` and `6140 kHz`), `ROLE1` audit
> (`RR1 (F_ge_1)` fired on both bands; role-1 fill policy unchanged), Step 7 (`X1a`: `0` unnamed / `0` inconsistent
> in every frequency-block; `1,693,740` decided slots on 3205 kHz, `2,047,500` on 6140 kHz), and the owner's registered listening session (`status: VALID`, `20/20` shipped preferred on
> the E half across all 6 listened programmes, `CONDITION2_LISTEN = NOT_MEASURED (C_TESTED=0)`, single informed
> listener, 63 s inter-sitting gap recorded verbatim) are complete and committed under
> `examples/dec05/m1-capture/results/`. The [M1 Registered Report](M1-registered-report-2026-12-11.md) records **M1 as
> not met on this capture** (owner decision D1a, 2026-12-11): condition 2's conceal-only half was not measured. The
> music path waits for a fresh registration under a prospective amendment; the codec-free and key-free upstream work
> goes ahead now that the readability pass is done ([status above](#m1-status-and-the-way-to-the-report-2026-12-11)).

| class | share of frames | bar | where it stands today |
|---|---|---|---|
| **Role 0 (any class)** | 25% (1 slot in 4) | exact wherever the group is keyed | **met** where keyed: text-tail solver keys 93.8% of complete groups on sealed TEST, 0 adjudicated errors |
| **Speech, hidden roles** (ACELP) | ~35% × ¾ | intelligible: eSTOI ≥ 0.60, and never worse than concealment | listener v3 scored 0.699 / 0.750 eSTOI on two receivers' recordings of the real Dec-4 broadcast (dev; conceal 0.455/0.485, clean 0.922/0.942); LSF keys matched 98.3% of reference labels. Needs a registered capture and the fixed-codebook (`j2`) bits |
| **Music, TCX20** (transform) | ~35% | M2: 25% equivalent erasure inside keyed groups | **not reachable IQ-only** (Mythos Q0): the only solver is role-1 `j5..j8`, roles 2–3 are stopped (E2), and `j9` is unverifiable with today's evidence (`j10` blind). Priced as music ([`TCX20-POLICY.md`](../examples/dec05/music/ea/TCX20-POLICY.md), corrected): the role-1-only committer at broadcast eligibility is worth **~62% equivalent erasure — ≈2–3 points off concealment (64.6%)**, not a halving. Keep it only as an opportunistic **M1** committer, off by default; erasure-aware decode was built, validated and **killed** (random-fill wins on LSD) |
| **Music, HQ** (transform) | ~27% | whole-role exact commits with a bounded false-accept rate | best IQ-only bet for exact music: on DEV out-of-fold the `j0..j3` envelope beam is top-1 **99.4%** at ≥9 frames and a per-role margin gate commits ~33% at **0 wrong** (in-sample) ([`Q1-DEV-2026-12-05.md`](../examples/dec04/hq-beam/Q1-DEV-2026-12-05.md)); late bytes cheap (`randomfill_9` 8.7%). But this is **envelope-only** (fine structure is ~7.6 of 8.6 dB/frame); whole-role decode + the G264 gate (needs `work/h3`) and a held-out threshold are the next step |
| **Coverage** | — | the audio above, for most of the airtime | complete groups cover **22%** of the time on one Japanese receiver, **33%** merged across two; the larger limit for a live receiver |

Two cross-cutting bars from the music-strategy consult, both required before any music claim ships upstream
([M1 definition](consult/mythos-music-strategy.md)): a **complete policy table** — every (role, family, key
state, gap) cell has a named rule, no decoder default — and **never worse than the simple alternatives**
(conceal-only, estimator-alone) on real-broadcast audio. The full conditions, folded with Mythos's keying
reply and the owner's blind re-listen, are drafted for freeze in [`M1-protocol-2026-12-05.md`](M1-protocol-2026-12-05.md);
note the "never worse" clause for fallback arms is judged by a blind listening check (hidden reference +
floor anchor, tie = pass), not the metrics, which the re-listen showed rank the fallback arms opposite to the ear.

## The IQ-only pipeline, end to end

| stage | status |
|---|---|
| RF → MSC packets (DRM demod, CRC, reassembly) | works; yield depends on the receiver and on multi-receiver merge |
| Transport (counter, phase, 60-word groups) | solved; two receivers agree on all 10,560 directly carried bits |
| Text tail → role-0 keys `ks[0..15]` | solved per group (Dec 3): 93.8% of complete groups, 0 adjudicated errors |
| Role-0 audio (15 of 60 words) | exact wherever `ks[0..15]` is known |
| Keystream itself | no weak construction (gate C **closed**); the 27 hidden bytes are not derivable from the counter |
| The 27 hidden bytes | **the blocker.** Speech LSF/pitch/gain bytes largely solved (listener v3); TCX20 `j5..j8` solver commits 132/170 syn-dev role-1 roles with 0 wrong; HQ whole-role promising; `j9` barred, several bytes open |

Per-group bit-exact recovery of all 60 words from codec redundancy was **retired** (gate A2) and the milestone
moved from bit-exact to **perceptual** — listenable audio measured as above. The hidden-byte work now aims at
exact commits that clear a wrong-commit bar (0 wrong in ≥300 commits on fresh truth, 0 accepts in ≥300
truth-deleted pools, per frequency), with everything else concealed or filled by a named policy.

## Work remaining to "good audio from IQ"

In priority order; the research detail and gates are in the [IQ-only roadmap](iq-only-roadmap.md).

1. **Free-truth measurement on real captures — done.** Role 0 posed as hidden on the keyed Dec-4 recordings
   gives exact-truth per-class prefix curves with real on-air geometry
   ([`FREETRUTH.md`](../examples/dec05/music/ea/FREETRUTH.md)): TCX20 usable from `j8` (29.8%), good at `j9`
   (18.6%); HQ degrades gracefully (`randomfill_9` 8.7%); ACELP hinges on `j2`. The EA-kill holds on real content.
   These are the per-class bars the rest of the list works toward. (Syn-dev pricing: [`README.md`](../examples/dec05/music/ea/README.md).)
2. **TCX20 `j5..j8` solver — hold as an M1 committer, no further M2 spend.** Correctness is settled on syn-dev
   (0 wrong, bound 1.75% at `n_gate ≥ 4`) and **also measured on real DEV** via the role-0-posed-as-role-1 adapter
   (738/738 exact at `m = 5–7`); the registered on-air bound needs only a fresh capture + a frozen protocol. The
   solver's music value, corrected ([`TCX20-POLICY.md`](../examples/dec05/music/ea/TCX20-POLICY.md)), is **~2–3
   points** off concealment at broadcast eligibility (role-1-only; roles 2–3 stopped; `j9` unverifiable), so this
   is **not** an M2 path. Per Mythos Q0, stop further TCX20 solver work; keep the committer off by default as an
   opportunistic M1 commit, and move the barred-byte question to the Q8 listen + second metric. **Q8 listen done
(blind, owner, 2026-12-05):** the deployable committer gave **no reliable audible benefit over conceal**
([`RELISTEN.md`](../examples/dec05/music/listen/RELISTEN.md)), so it stays **off by default** in M1.
3. **HQ whole-role recovery**: the `j0..j3` envelope beam is reliable (DEV out-of-fold top-1 99.4% at ≥9
   frames, margin gate ~33% at 0 wrong in-sample; [`Q1-DEV-2026-12-05.md`](../examples/dec04/hq-beam/Q1-DEV-2026-12-05.md)),
   but envelopes close only ~2–5% of the music gap. Next: build the G264 TCQ-termination gate (rebuild `work/h3`),
   re-price the committer with a held-out threshold, then the whole-role fine-structure decode (`j5..j10`, the
   known-broken Stage 2). HQ is the cleanest exact-music target — its late bytes are cheap and nothing is barred.
4. **Speech**: the fixed-codebook bits, then a registered capture under a frozen protocol to turn the 0.70–0.75
   eSTOI development result into a confirmed one.
5. **Coverage is the December-4 floor, and it is a reception problem.** E3
   ([`examples/dec05/music/E3.md`](../examples/dec05/music/E3.md)) imposed the real bursty gap patterns and
   found that a *missing* group has no bits to work with, so no fill (estimator or PLC) moves the single-receiver
   end-to-end figure (coverage 0.23–0.24, bursts to 187 groups). The lever is packet-level multi-receiver merge
   to turn missing groups into received ones (+51% complete groups with two receivers), plus wider text-key
   coverage (archive templates, carousel handling). **Done 2026-12-05:** the shared group store and merge are in
   (`scripts/group_store.py`); on the Dec-4 pair the two receivers lose independently and the union gives +54.2%
   complete groups over the best single receiver ([handoff](handoff-2026-12-05-m1-build.md)). Soft combining adds
   +9.7% data units over the union under the published alignment (+55.7% with an added alignment fill, A1, that has
   no direct hard-packet check); M1 stays on the union and soft combining is a post-M1 offline candidate.
6. **Gaps that *are* received — estimator dropped as default (owner listen, 2026-12-05).** E3's metric case
   for the estimator (LSD ~55 concealed → ~10) **did not survive the ear**: the owner ranked `conceal`
   **above** both estimator arms (`hybrid` bad, `estimator` worst), while the *idealized* committed arms
   (f0.5/f1) were good. Both metrics mis-ranked the fallbacks; per Mythos's Q8 rule the ear wins. Mythos
   adds: drop as default but do **not** retire — the proper test is estimator vs conceal on *real* content,
   gap stretches only, blind; and the *deployable* committer (role-1-only, f ≈ 0.10–0.15) is still unheard
   ([`consult/mythos-keying-reply-2026-12-05.md`](consult/mythos-keying-reply-2026-12-05.md)). The default
   is **conceal, not estimate**
   ([`gap-strategy-2026-12-05.md`](gap-strategy-2026-12-05.md)): a received-unkeyed group is **concealed**;
   missing groups → PLC. Keying reality that sizes this: the frozen per-group solver already keys ~90 % of
   *received* groups live, in seconds, no carousel (history-independent → ~flat, no warm-up ramp); carousel
   rescue is a small top-up (measured XOR-link 2–7 %, already deprioritized). So **coverage — never-received
   groups — is the real limiter, and item 5's multi-receiver merge is the lever, not single-receiver dwell.**
   **Real-content gap-only listen done (owner, 2026-12-05):** conceal above the estimator in 4 of 4 valid excerpts,
   the metrics the other way; the estimator is **retired as an M1 gap fill** (protocol section 4,
   [`GAPONLY-RESULTS.md`](../examples/dec05/music/listen/GAPONLY-RESULTS.md)). It stays in the repository as research code.

## Upstream contribution

The music path waits for [milestone M1](M1-registered-report-2026-12-11.md). Recognition, export and
salvage can proceed under D1b (iii) and D7. The [step 7 record](upstream-adapter-checks.md)
gives the pinned revisions, owner-selected licences, test results and limits.
The [owner accepted step 8](owner-decisions-step8-2026-12-14.md) at `41af022` after independent review
of the [six local proposals](upstream-proposal-checks.md). OpenWebRX+ and OnAir have equal priority.
Nothing has been sent. Each maintainer contact still needs separate owner approval.

The [shared core](../upstream/libkcbs-core/README.md) pools packets from multiple sources.
[`kcbsd`](../upstream/kcbsd/README.md) reads dumps and KCBX streams and writes status, groups and frames.
[Key recovery](../upstream/libkcbs-keys/README.md) is optional. The [EVS wrapper](../upstream/evs-plugin/README.md)
stays here. The optional local offline Dream demodulator in [`upstream/kcbs-dream/`](../upstream/kcbs-dream/README.md)
is confirmed at `021ee37` (`KCBS_ENABLE_KEYS=0`, codec-free, merged at `df7ad90`); live radio frequency (RF) reception
and audio synthesis remain separate work.

| Local draft | Scope and limits |
|---|---|
| [KiwiSDR](../upstream/adapters/kiwisdr/README.md) | Recognise the service from signalling and simulate a panel notice. The glue licence is unresolved. The station list stays separate. |
| [DecDRM](../upstream/adapters/decdrm/README.md) | Observe raw frames before packet filtering. The optional exporter preserves the packet bytes and marks unreliable sequence numbers. |
| [Dream](../upstream/adapters/dream/README.md) | Export an unsupported packet stream only when requested. Retain the raw application bytes. |
| [OpenWebRX+](../upstream/adapters/openwebrx-plus/README.md) | Add a separate mode with a 48 kHz stereo process interface and a status socket. |
| [OnAir](../upstream/adapters/onair/README.md) | Use raw domain 1 for recognition and opt-in logical frame export. Callback order cannot establish a reliable frame sequence. |
| [Original OpenWebRX](../upstream/adapters/openwebrx/README.md) | Use its own mode and mono conversion after the stereo process. The draft omits the optional status socket. |

Both OpenWebRX modes stay unavailable with the default `demod: no` receiver and select `Kcbs` only against the optional
local `demod: yes` Dream build; ordinary DRM keeps Dream. OpenWebRX+ indicator remapping waits for OpenWebRX+ outreach.
The [host study](upstream-hosts-2026-12-05.md) and [OnAir study](upstream-onair-2026-12-11.md)
also discuss longer-term options. SDRangel and UberSDR are outside this batch.

For each host, report the service identifier, text-checksum results and number of frames sent to the audio decoder.
Mark any stage that did not run. The November examples provide reference packets, frame counts and audio for comparison.
[Reference decodes](november-2026.md)

Owner decisions of 2026-12-11 ([record](owner-decisions-2026-12-11.md); M1 report D6 to D8): the shared core
(`libkcbs-core`, `libkcbs-keys`, `kcbsd`) is new code under GPL-2.0-or-later (a two-person clean room that keeps
out `contrib/kcbsdrm` and anything derived from KoryoFront is recommended, report D6, and is followed); the EVS plug-in wrapper and the KCBX wire
format are MIT; the existing research code stays GPL-3.0-only, except that `scripts/group_text_keys.py` is also
offered under GPL-2.0-or-later. The first upstream contributions are codec-free and key-free. No maintainer is
contacted, and no external issue or PR is opened, until the core and `kcbsd` are tested here and a short proposal
per host is drafted. The owner then approves each contact separately. See the
[decisions and remaining limits](upstream-adapter-checks.md#decisions-and-test-scope).
